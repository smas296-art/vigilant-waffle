"""Node registration, web folder and the /h3pb/config, /h3pb/packs and /h3pb/pack routes. Runs without ComfyUI:  python tests/test_register.py"""
import asyncio
import sys
import types

from _load import load_package


def fake_comfy_server():
    """Stand-ins for ComfyUI's `server` module and aiohttp's `web`, recording routes."""
    recorded = {}

    class Routes:
        def get(self, path):
            def deco(fn):
                recorded[path] = fn
                return fn
            return deco

    server = types.ModuleType("server")
    server.PromptServer = type("PromptServer", (), {"instance": type("I", (), {"routes": Routes()})()})
    web = types.ModuleType("aiohttp.web")
    web.json_response = lambda data, status=200: data if status == 200 else {"status": status, **data}
    aiohttp = types.ModuleType("aiohttp")
    aiohttp.web = web
    return {"server": server, "aiohttp": aiohttp, "aiohttp.web": web}, recorded


def with_modules(mods):
    saved = {k: sys.modules.get(k) for k in mods}
    sys.modules.update(mods)
    try:
        return load_package(fresh=True)
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


def test_mappings_and_web_dir():
    pkg = load_package(fresh=True)
    assert set(pkg.NODE_CLASS_MAPPINGS) == {"H3PromptBuilder", "H3PromptBuilderUI"}
    assert pkg.NODE_DISPLAY_NAME_MAPPINGS == {
        "H3PromptBuilder": "MiniMax H3 Prompt Builder (classic dropdowns)",
        "H3PromptBuilderUI": "MiniMax H3 Prompt Builder"}
    assert pkg.WEB_DIRECTORY == "./js"
    assert set(pkg.__all__) >= {"NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"}


def test_route_registered_when_server_present():
    mods, recorded = fake_comfy_server()
    pkg = with_modules(mods)
    assert "/h3pb/config" in recorded, recorded
    payload = asyncio.run(recorded["/h3pb/config"](None))
    assert payload == pkg.config_payload()
    assert "subjects" in payload and "fields" in payload


def test_pack_routes_registered_when_server_present():
    """The editor reads the small index of the extra option packs first, then each category when it needs it."""
    mods, recorded = fake_comfy_server()
    pkg = with_modules(mods)
    index = asyncio.run(recorded["/h3pb/packs"](None))
    assert index == pkg.h3_core.packs_mod.index() and index["format"] == 2
    lib = next(p for p in index["packs"] if p["id"] == "library")
    assert lib["count"] == sum(lib["categories"].values()) > 500
    req = type("R", (), {"match_info": {"pack": "library", "category": "fields.setting"}})()
    cat = asyncio.run(recorded["/h3pb/pack/{pack}/{category}"](req))
    assert cat["category"] == "fields.setting" and not cat["grouped"] and len(cat["options"]) == lib["categories"]["fields.setting"]
    words, w, key = cat["options"][0]
    assert isinstance(words, str) and w == 1 and key.startswith(" ".join(words.lower().split()).split()[0])
    req.match_info = {"pack": "library", "category": "no.such"}
    assert asyncio.run(recorded["/h3pb/pack/{pack}/{category}"](req))["status"] == 404


def without_server():
    """Load the package as if ComfyUI's `server` module were absent, whatever this Python has installed:
    a None entry in sys.modules makes `import server` raise ImportError."""
    saved = {k: sys.modules.get(k) for k in ("server",)}
    sys.modules["server"] = None
    try:
        return load_package(fresh=True)
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


def test_loads_without_server():
    pkg = without_server()
    assert "H3PromptBuilderUI" in pkg.NODE_CLASS_MAPPINGS


def test_loads_without_server_when_aiohttp_is_installed():
    """Audit finding 5: the test above failed whenever the real aiohttp was already imported."""
    web = types.ModuleType("aiohttp.web")
    saved = {k: sys.modules.get(k) for k in ("aiohttp", "aiohttp.web")}
    sys.modules.update({"aiohttp": types.ModuleType("aiohttp"), "aiohttp.web": web})
    try:
        test_loads_without_server()
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
