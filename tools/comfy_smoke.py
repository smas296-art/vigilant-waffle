"""Check the builder inside a real, running ComfyUI and write one row for docs/COMPATIBILITY.md.

    python tools/comfy_smoke.py                          ComfyUI at http://127.0.0.1:8188
    python tools/comfy_smoke.py --url http://host:8188 --out report.json

Needs only the standard library, and the node installed in that ComfyUI (custom_nodes/<this folder>). It does what the
stand-in in tests/browser cannot prove:

1. ComfyUI's version, its frontend's version and its Python, from /system_stats.
2. Both nodes are registered (/object_info) with the inputs and outputs this repository declares, in the same order
   (saved workflows link by slot).
3. The routes the editor reads answer: /h3pb/config, /h3pb/packs and one category of the library pack.
4. Which H3 nodes this ComfyUI has (listed, not failed: their names differ between versions).
5. Real runs: a few saved builder states are queued through ComfyUI's own queue with a "Preview Any" node on the prompt
   output, and the text ComfyUI's executor gives must equal what this repository's Python gives for the same state.

Exit code 1 if any of 2, 3 or 5 fails. Nothing is changed in ComfyUI except a few queued runs (no model is loaded: the
builder only writes text)."""
import argparse
import json
import os
import platform
import sys
import time
import urllib.error
import urllib.request
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from _load import load_core, load_package, PKG  # noqa: E402

import importlib  # noqa: E402

core = load_core()
pkg = load_package()
UI = importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI
SEP = core.SEP

def states():
    """(name, saved builder state) for the real runs: the example workflow's own node, and a few small ones."""
    with open(os.path.join(ROOT, "examples", "ref2va_builder.json"), encoding="utf-8") as f:
        wf = json.load(f)
    node = next(n for n in wf["nodes"] if n["type"] == "H3PromptBuilderUI")
    out = [("example workflow (full reference)", json.loads(node["widgets_values"][0]))]

    def st(mode, shots, vals):
        return {"v": 1, "wording": 2, "ui": {"mode": mode, "len": 243, "lenMode": "preset", "shots": shots}, "vals": vals, "vary": []}
    out.append(("text only, two people talking", st("t2va", 2, {
        "subj1_identity": "human" + SEP + "woman", "subj2_identity": "human" + SEP + "man", "s1_setting": "in a cozy cafe",
        "s1_subj1_here": True, "s1_subj2_here": True, "s1_l1_who": "1", "s1_l1_text": "Did you see that?", "s1_l1_verb": "asks",
        "s1_l1_lang": "English", "s2_l1_who": "2", "s2_l1_text": "I did.", "s2_l1_verb": "replies", "s2_l1_lang": "English"})))
    out.append(("first frame, one person, the library pack", dict(st("i2va", 1, {
        "subj1_identity": "human" + SEP + "woman", "s1_subj1_here": True, "s1_setting": "(as in the picture)"}), packs=["library"])))
    return out


def get(base, path, timeout=20):
    with urllib.request.urlopen(base + path, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def post(base, path, body, timeout=20):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def texts_in(x):
    """Every string in a history entry's outputs (Preview Any's ui shape differs between versions)."""
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from texts_in(v)
    elif isinstance(x, list):
        for v in x:
            yield from texts_in(v)


def queue_and_read(base, state, seed=0, wait=60):
    prompt = {
        "1": {"class_type": "H3PromptBuilderUI", "inputs": {"builder_state": json.dumps(state), "seed": seed,
                                                            "pick_mode": core.PICK_MODES[0], "check_level": core.CHECKS[0]}},
        "2": {"class_type": "PreviewAny", "inputs": {"source": ["1", 0]}},
    }
    pid = post(base, "/prompt", {"prompt": prompt, "client_id": str(uuid.uuid4())})["prompt_id"]
    end = time.time() + wait
    while time.time() < end:
        h = get(base, f"/history/{pid}")
        if pid in h:
            entry = h[pid]
            status = entry.get("status", {})
            if status.get("status_str") == "error":
                return None, json.dumps(status.get("messages", []))[:600]
            return list(texts_in(entry.get("outputs", {}))), None
        time.sleep(0.5)
    return None, "no result after %ds" % wait


def main():
    ap = argparse.ArgumentParser(description="Check the builder in a running ComfyUI")
    ap.add_argument("--url", default="http://127.0.0.1:8188")
    ap.add_argument("--out", default="", help="write the report as JSON here too")
    a = ap.parse_args()
    base = a.url.rstrip("/")
    rep = {"date": time.strftime("%Y-%m-%d"), "builder": getattr(pkg, "__version__", "?"), "checks": [], "os": platform.platform()}
    fails = []

    def check(name, ok, detail=""):
        rep["checks"].append({"check": name, "ok": ok, "detail": detail})
        print(("PASS " if ok else ("FAIL " if ok is False else "NOTE ")) + name + (f": {detail}" if detail else ""))
        if ok is False:
            fails.append(name)

    try:
        stats = get(base, "/system_stats")
    except (urllib.error.URLError, OSError) as e:
        print(f"Can't reach ComfyUI at {base}: {e}")
        return 2
    sysi = stats.get("system", {})
    rep.update(comfyui=sysi.get("comfyui_version", "?"), frontend=sysi.get("required_frontend_version", "?"),
               python=(sysi.get("python_version") or "?").split()[0], devices=[d.get("name") for d in stats.get("devices", [])])
    print(f"ComfyUI {rep['comfyui']}, frontend {rep['frontend']}, Python {rep['python']}, builder {rep['builder']}")

    # 2. registration, inputs and outputs in this repository's order
    info = get(base, "/object_info")
    for cls_name, cls in (("H3PromptBuilderUI", UI), ("H3PromptBuilder", core.H3PromptBuilder)):
        n = info.get(cls_name)
        if not n:
            check(f"{cls_name} is registered", False, "not in /object_info: is the folder in custom_nodes, and did it load?")
            continue
        want_in = {k: list(v) for k, v in cls.INPUT_TYPES().items()}
        got_in = {k: list(n.get("input", {}).get(k, {})) for k in want_in}
        check(f"{cls_name} inputs", got_in == want_in, "" if got_in == want_in else f"ComfyUI {got_in} / here {want_in}")
        got_out = list(n.get("output_name") or [])
        check(f"{cls_name} outputs", got_out == list(cls.RETURN_NAMES), "" if got_out == list(cls.RETURN_NAMES) else f"ComfyUI {got_out}")

    # 3. the editor's routes
    try:
        cfg = get(base, "/h3pb/config")
        check("/h3pb/config", cfg == core.cfg(), "" if cfg == core.cfg() else "differs from this folder's options (another copy installed?)")
        idx = get(base, "/h3pb/packs")
        lib = next((x for x in idx.get("packs", []) if x.get("id") == "library"), None)
        check("/h3pb/packs lists the library pack", bool(lib), "" if lib else json.dumps(idx)[:160])
        cat = next(iter((lib or {}).get("categories") or {"fields.setting": 0}))
        d = get(base, f"/h3pb/pack/library/{cat}")
        check(f"/h3pb/pack/library/{cat}", "error" not in d)
    except (urllib.error.URLError, OSError, ValueError, AttributeError) as e:
        check("the editor's routes answer", False, str(e))

    # 4. the H3 nodes
    h3 = sorted(k for k in info if "H3" in k and not k.startswith("H3Prompt"))
    check("H3 nodes in this ComfyUI", None, ", ".join(h3) or "none found")
    rep["h3_nodes"] = h3
    check("PreviewAny (needed for the real runs)", "PreviewAny" in info or False)

    # 5. real runs through ComfyUI's executor
    if "PreviewAny" in info:
        for name, state in states():
            want = UI().run(json.dumps(state), 0, core.PICK_MODES[0], core.CHECKS[0])[0]
            got, err = queue_and_read(base, state)
            if err:
                check(f"run: {name}", False, err)
            else:
                check(f"run: {name}", want in got, "" if want in got else "ComfyUI's text differs from this repository's")
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=1)
    print("\nRow for docs/COMPATIBILITY.md:")
    print(f"| {rep['comfyui']} | {rep['frontend']} | {rep['python']} | {rep['os'].split('-')[0]} | {rep['builder']} | "
          f"{'pass' if not fails else 'FAIL: ' + '; '.join(fails)} | {rep['date']} |")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
