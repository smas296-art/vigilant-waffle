"""tools/comfy_smoke.py against a tiny stand-in for ComfyUI's HTTP API (the real check needs a real ComfyUI; this only proves
the script reads the answers right and catches a wrong one). Runs without ComfyUI:  python tests/test_comfy_smoke.py"""
import contextlib
import io
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from _load import load_core, load_package, ROOT

core = load_core()
pkg = load_package()
sys.path.insert(0, os.path.join(ROOT, "tools"))
import comfy_smoke as S  # noqa: E402


def fake(break_=None):
    """A server that answers like ComfyUI with this package loaded. break_: what to get wrong."""
    hist = {}

    def object_info():
        out = {}
        for name, cls in pkg.NODE_CLASS_MAPPINGS.items():
            ins = {k: {n: list(v) for n, v in d.items()} for k, d in cls.INPUT_TYPES().items()}
            out[name] = {"input": ins, "output_name": list(cls.RETURN_NAMES)}
        out["PreviewAny"] = {"input": {"required": {"source": ["*"]}}, "output_name": []}
        out["MiniMaxH3ReferenceToVideo"] = {"input": {}, "output_name": []}
        if break_ == "outputs":
            out["H3PromptBuilderUI"]["output_name"] = out["H3PromptBuilderUI"]["output_name"][:-1]
        return out

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, d, code=200):
            b = json.dumps(d).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            p = self.path
            if p == "/system_stats":
                return self.send({"system": {"comfyui_version": "0.47.0", "required_frontend_version": "1.59.15", "python_version": "3.12.7 (main)"},
                                  "devices": [{"name": "cpu"}]})
            if p == "/object_info":
                return self.send(object_info())
            if p == "/h3pb/config":
                return self.send(pkg.config_payload())
            if p == "/h3pb/packs":
                return self.send(core.packs_mod.index())
            if p.startswith("/h3pb/pack/"):
                _, _, _, pack, cat = p.split("/")
                d = core.packs_mod.category_payload(pack, cat)
                return self.send(d or {"error": "no such pack"}, 200 if d else 404)
            if p.startswith("/history/"):
                pid = p.rsplit("/", 1)[1]
                return self.send({pid: hist[pid]} if pid in hist else {})
            self.send({"error": "?"}, 404)

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            n = body["prompt"]["1"]["inputs"]
            pid = str(len(hist) + 1)
            text = pkg.NODE_CLASS_MAPPINGS["H3PromptBuilderUI"]().run(n["builder_state"], n["seed"], n["pick_mode"], n["check_level"])[0]
            if break_ == "text":
                text += " (changed)"
            hist[pid] = {"status": {"status_str": "success"}, "outputs": {"2": {"text": [text]}}}
            self.send({"prompt_id": pid})

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def run_against(srv, *extra):
    old = sys.argv
    sys.argv = ["comfy_smoke.py", "--url", f"http://127.0.0.1:{srv.server_address[1]}", *extra]
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            code = S.main()
    finally:
        sys.argv = old
        srv.shutdown()
    return code, buf.getvalue()


def test_a_sound_install_passes_and_prints_a_matrix_row():
    code, out = run_against(fake())
    assert code == 0, out
    assert "ComfyUI 0.47.0, frontend 1.59.15, Python 3.12.7" in out, out
    assert out.count("PASS run: ") == len(S.states()) == 3, out
    assert "| 0.47.0 | 1.59.15 | 3.12.7 |" in out and "| pass |" in out, out


def test_a_missing_output_fails():
    code, out = run_against(fake("outputs"))
    assert code == 1 and "FAIL H3PromptBuilderUI outputs" in out, out


def test_a_different_queued_text_fails():
    code, out = run_against(fake("text"))
    assert code == 1 and "FAIL run: " in out, out


def test_an_unreachable_comfyui_says_so():
    old = sys.argv
    sys.argv = ["comfy_smoke.py", "--url", "http://127.0.0.1:9"]
    try:
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            assert S.main() == 2
    finally:
        sys.argv = old
    assert "Can't reach ComfyUI" in buf.getvalue()


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
