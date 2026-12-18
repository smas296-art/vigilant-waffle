"""A stand-in for ComfyUI's server, for running this node pack inside the REAL ComfyUI frontend.

It serves the frontend build ComfyUI itself would serve (the comfyui-frontend-package wheel) and this repository's node
pack: its web folder, its own routes (registered by the pack's own __init__.py) and the definitions of its nodes. It
answers just enough of ComfyUI's API (as v0.47.0 has it) for the frontend to start, keep its settings and queue a
prompt. It runs no models and is not ComfyUI: what a test sees through it is how the real frontend treats the pack's
nodes and extension. Brought over from legacy-v1 (load_pack and CORE changed). tests/browser/test_panel_real.py uses it.

Needs aiohttp and the frontend:  pip install aiohttp comfyui-frontend-package==1.59.15"""
import asyncio
import concurrent.futures
import contextlib
import json
import os
import socket
import sys
import threading
import types
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
PACK = os.path.basename(REPO)  # the folder the pack has in custom_nodes, which is its name under /extensions/
BIG = 2 ** 63 - 1


def missing():
    """What this stand-in needs and is not installed: [] when it can run."""
    out = []
    for module, package in (("aiohttp", "aiohttp"), ("comfyui_frontend_package", "comfyui-frontend-package")):
        try:
            __import__(module)
        except ImportError:
            out.append(package)
    return out


def frontend():
    """(folder of the frontend build, its version)."""
    import importlib.metadata
    import comfyui_frontend_package
    try:
        version = importlib.metadata.version("comfyui-frontend-package")
    except importlib.metadata.PackageNotFoundError:
        version = "unknown"
    return os.path.join(os.path.dirname(os.path.abspath(comfyui_frontend_package.__file__)), "static"), version


def load_pack():
    """The node pack, imported the way ComfyUI imports it: with a `server` module to register its routes on."""
    import importlib.util
    from aiohttp import web
    routes = web.RouteTableDef()
    server = types.ModuleType("server")
    server.PromptServer = types.SimpleNamespace(instance=types.SimpleNamespace(routes=routes))
    before = sys.modules.get("server")
    sys.modules["server"] = server
    try:
        name = "vwm_pack_under_test"
        for k in [k for k in sys.modules if k == name or k.startswith(name + ".")]:
            del sys.modules[k]
        spec = importlib.util.spec_from_file_location(name, os.path.join(REPO, "__init__.py"), submodule_search_locations=[REPO])
        pack = importlib.util.module_from_spec(spec)
        sys.modules[name] = pack
        spec.loader.exec_module(pack)
    finally:
        if before is None:
            sys.modules.pop("server", None)
        else:
            sys.modules["server"] = before
    return pack, routes


def node_info(pack, name):
    """ComfyUI's server.node_info for a classic node class (v0.47.0), field for field."""
    c = pack.NODE_CLASS_MAPPINGS[name]
    it = c.INPUT_TYPES()
    return {"input": it, "input_order": {k: list(v) for k, v in it.items()}, "is_input_list": getattr(c, "INPUT_IS_LIST", False),
            "output": c.RETURN_TYPES, "output_is_list": getattr(c, "OUTPUT_IS_LIST", [False] * len(c.RETURN_TYPES)),
            "output_name": getattr(c, "RETURN_NAMES", c.RETURN_TYPES), "name": name,
            "display_name": pack.NODE_DISPLAY_NAME_MAPPINGS.get(name, name), "description": getattr(c, "DESCRIPTION", ""),
            "python_module": "custom_nodes." + PACK, "category": getattr(c, "CATEGORY", "sd"),
            "output_node": getattr(c, "OUTPUT_NODE", False) is True, "has_intermediate_output": False,
            "search_aliases": getattr(c, "SEARCH_ALIASES", [])}


def core(name, display, required, outputs=(), output_node=False):
    return {"input": {"required": required}, "input_order": {"required": list(required)}, "is_input_list": False,
            "output": list(outputs), "output_is_list": [False] * len(outputs), "output_name": list(outputs), "name": name,
            "display_name": display, "description": "", "python_module": "comfy_extras", "category": "utils",
            "output_node": output_node, "has_intermediate_output": False, "search_aliases": []}


# Two of ComfyUI's own nodes, written out by hand, so that a small workflow has something to run into and to be fed by.
CORE = {
    "PreviewAny": core("PreviewAny", "Preview as Text", {"source": ["*", {}]}, output_node=True),
    "PrimitiveInt": core("PrimitiveInt", "Int", {"value": ["INT", {"default": 0, "min": -BIG, "max": BIG, "control_after_generate": True}]}, ["INT"]),
}


def make_app(state):
    from aiohttp import web, WSMsgType
    static, _ = frontend()
    static = os.path.realpath(static)
    pack, pack_routes = load_pack()
    web_dir = os.path.realpath(os.path.join(REPO, pack.WEB_DIRECTORY))
    info = {**CORE, **{name: node_info(pack, name) for name in pack.NODE_CLASS_MAPPINGS}}
    features = {"supports_preview_metadata": True, "max_upload_size": 100 * 1024 * 1024, "node_replacements": False, "assets": False,
                "server_boot_id": uuid.uuid4().hex}

    def fixed(value):
        async def handler(request):
            return web.json_response(value)
        return handler

    async def ok(request):
        return web.Response(status=200)

    async def get_setting(request):
        return web.json_response(state.settings.get(request.match_info["id"]))

    async def post_settings(request):
        state.settings.update(await request.json())
        return web.Response(status=200)

    async def post_setting(request):
        state.settings[request.match_info["id"]] = await request.json()
        return web.Response(status=200)

    async def get_userdata(request):
        rel = request.match_info["file"]
        if rel not in state.files:
            return web.Response(text="", content_type="text/css") if rel == "user.css" else web.Response(status=404)
        return web.Response(body=state.files[rel], headers={"Content-Type": "application/json", "X-Content-Type-Options": "nosniff",
                                                            "Content-Disposition": "attachment"})

    async def post_userdata(request):
        rel = request.match_info["file"]
        if request.rel_url.query.get("overwrite", "true") == "false" and rel in state.files:
            return web.Response(status=409, text="File already exists")
        state.files[rel] = await request.read()
        return web.json_response(rel)

    async def get_extensions(request):
        """Every .js of the frontend's own extensions and of the pack's web folder: the frontend imports each one."""
        found = []
        for root, prefix in ((os.path.join(static, "extensions"), "/extensions/"), (web_dir, f"/extensions/{PACK}/")):
            for base, _dirs, names in os.walk(root):
                found += [prefix + os.path.relpath(os.path.join(base, n), root).replace(os.sep, "/") for n in sorted(names) if n.endswith(".js")]
        return web.json_response(found)

    async def get_pack_file(request):
        path = os.path.realpath(os.path.join(web_dir, request.match_info["tail"]))
        if not path.startswith(web_dir + os.sep) or not os.path.isfile(path):
            return web.Response(status=404)
        return web.FileResponse(path, headers={"Cache-Control": "no-store"} if path.endswith((".js", ".css")) else {})

    async def get_object_info_node(request):
        name = request.match_info["node_class"]
        return web.json_response({name: info[name]} if name in info else {})

    async def get_system_stats(request):
        gb = 2 ** 30
        return web.json_response({
            "system": {"os": sys.platform, "ram_total": 16 * gb, "ram_free": 8 * gb, "comfyui_version": "0.47.0",
                       "required_frontend_version": frontend()[1], "installed_templates_version": "0", "required_templates_version": "0",
                       "comfy_package_versions": [], "python_version": sys.version, "pytorch_version": "stand-in", "embedded_python": False,
                       "deploy_environment": "local-git", "argv": ["main.py"]},
            "devices": [{"name": "cpu", "type": "cpu", "index": None, "vram_total": 16 * gb, "vram_free": 8 * gb,
                         "torch_vram_total": 16 * gb, "torch_vram_free": 8 * gb}]})

    async def post_prompt(request):
        state.prompts.append(await request.json())
        return web.json_response({"prompt_id": uuid.uuid4().hex, "number": len(state.prompts), "node_errors": {}})

    sockets = set()

    async def websocket(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        sockets.add(ws)
        try:
            sid = request.rel_url.query.get("clientId", "") or uuid.uuid4().hex
            await ws.send_json({"type": "status", "data": {"status": {"exec_info": {"queue_remaining": 0}}, "sid": sid}})
            first = True
            async for msg in ws:
                if msg.type == WSMsgType.TEXT and first:
                    first = False
                    with contextlib.suppress(ValueError):
                        if json.loads(msg.data).get("type") == "feature_flags":
                            await ws.send_json({"type": "feature_flags", "data": features})
        finally:
            sockets.discard(ws)
        return ws

    async def close_sockets(_app):  # a page still open must not hold the stand-in up when it stops
        for ws in list(sockets):
            await ws.close(code=1001, message=b"the stand-in is stopping")

    async def index(request):
        return web.FileResponse(os.path.join(static, "index.html"), headers={"Cache-Control": "no-store, must-revalidate"})

    async def static_or_404(request):
        rel = request.match_info["tail"]
        if rel == "user.css":
            return web.Response(text="", content_type="text/css")
        if rel in ("templates/index.json", "templates/index_logo.json"):
            return web.json_response([])
        path = os.path.realpath(os.path.join(static, rel))
        if path.startswith(static + os.sep) and os.path.isfile(path):
            return web.FileResponse(path)
        state.unanswered.append(f"{request.method} {request.rel_url}")
        return web.json_response({"error": "not found in the stand-in"}, status=404)

    api = [
        ("GET", "/users", fixed({"storage": "server", "migrated": True})),
        ("GET", "/settings", fixed(state.settings)), ("GET", "/settings/{id}", get_setting),
        ("POST", "/settings", post_settings), ("POST", "/settings/{id}", post_setting),
        ("GET", "/userdata", fixed([])), ("GET", "/v2/userdata", fixed([])),
        ("GET", "/userdata/{file}", get_userdata), ("POST", "/userdata/{file}", post_userdata),
        ("GET", "/extensions", get_extensions),
        ("GET", "/object_info", fixed(info)), ("GET", "/object_info/{node_class}", get_object_info_node),
        ("GET", "/system_stats", get_system_stats), ("GET", "/features", fixed(features)),
        ("GET", "/embeddings", fixed([])), ("GET", "/models", fixed([])), ("GET", "/models/{folder}", fixed([])),
        ("GET", "/experiment/models", fixed([])),
        ("GET", "/queue", fixed({"queue_running": [], "queue_pending": []})),
        ("GET", "/history", fixed({})), ("GET", "/history/{prompt_id}", fixed({})),
        ("GET", "/jobs", fixed({"jobs": [], "pagination": {"offset": 0, "limit": 0, "total": 0, "has_more": False}})),
        ("GET", "/prompt", fixed({"exec_info": {"queue_remaining": 0}})),
        ("GET", "/i18n", fixed({})), ("GET", "/workflow_templates", fixed({})),
        ("GET", "/global_subgraphs", fixed({})), ("GET", "/node_replacements", fixed({})),
        ("POST", "/prompt", post_prompt), ("POST", "/queue", ok), ("POST", "/interrupt", ok), ("POST", "/free", ok), ("POST", "/history", ok),
        ("GET", "/ws", websocket),
    ]
    app = web.Application(client_max_size=64 * 1024 * 1024)
    app.on_shutdown.append(close_sockets)
    for method, path, handler in api:  # ComfyUI serves its API with and without /api
        app.router.add_route(method, path, handler)
        app.router.add_route(method, "/api" + path, handler)
    for route in pack_routes:  # the pack's own routes (/vwm/preview)
        app.router.add_route(route.method, route.path, route.handler)
        app.router.add_route(route.method, "/api" + route.path, route.handler)
    app.router.add_get(f"/extensions/{PACK}/{{tail:.*}}", get_pack_file)
    app.router.add_get(f"/api/extensions/{PACK}/{{tail:.*}}", get_pack_file)
    app.router.add_get("/", index)
    app.router.add_route("*", "/{tail:.*}", static_or_404)
    return app


@contextlib.contextmanager
def real_comfy(settings=None):
    """Runs the stand-in for the length of the `with`. Yields its state: .base (the address), .settings (ComfyUI's settings, as
    the frontend reads and writes them), .prompts (every prompt queued), .files (user data), .unanswered (requests it had no
    answer for)."""
    from aiohttp import web
    state = types.SimpleNamespace(base="", settings=dict(settings or {}), prompts=[], files={}, unanswered=[])
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    state.base = f"http://127.0.0.1:{sock.getsockname()[1]}"
    loop = asyncio.new_event_loop()
    runner = web.AppRunner(make_app(state), access_log=None)
    started = threading.Event()

    def serve():
        asyncio.set_event_loop(loop)
        loop.run_until_complete(runner.setup())
        loop.run_until_complete(web.SockSite(runner, sock).start())
        started.set()
        loop.run_forever()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    if not started.wait(20):
        raise RuntimeError("the stand-in for ComfyUI's server did not start")
    try:
        yield state
    finally:  # a slow stop must not hide what a test found: the thread is a daemon and ends with the process
        with contextlib.suppress(concurrent.futures.TimeoutError):
            asyncio.run_coroutine_threadsafe(runner.cleanup(), loop).result(20)
        loop.call_soon_threadsafe(loop.stop)
        thread.join(20)
        if not thread.is_alive():
            loop.close()


if __name__ == "__main__":  # to look at the pack in the real frontend by hand
    if missing():
        sys.exit("needs: pip install " + " ".join(missing()))
    with real_comfy({"Comfy.TutorialCompleted": True}) as comfy:
        print(f"the real ComfyUI frontend {frontend()[1]} with this node pack, no models: {comfy.base}   (Ctrl+C stops it)")
        with contextlib.suppress(KeyboardInterrupt):
            threading.Event().wait()
