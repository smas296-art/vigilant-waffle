"""web/picks.js in a browser, against a stand-in for ComfyUI's app: picking an option re-ranks the other lists, takes
clashing options out and labels the field. Needs Playwright with Chromium (skipped without)."""
import functools
import http.server
import os
import shutil
import tempfile
import threading

import pytest

pw = pytest.importorskip("playwright.sync_api")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

APP = "export const app = { exts: [], registerExtension(e) { this.exts.push(e); } }; window.app = app;"
PAGE = """<!doctype html><script type="module">
import { app } from "/scripts/app.js";
await import("/extensions/vwm/picks.js");
const g = await (await fetch("/extensions/vwm/graph.json")).json();
const widgets = [];
for (const f of g.order) {
  widgets.push({ name: f, value: "(auto)", options: { values: ["(auto)", "(off)", ...g.lists[f].map((o) => o.t)] } });
  widgets.push({ name: f + "_text", value: "" });
}
const node = { comfyClass: "VWMPrompt", widgets };
await app.exts[0].nodeCreated(node);
window.node = node; window.ready = true;
</script>"""


@pytest.fixture()
def site():
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "scripts"))
    shutil.copytree(os.path.join(ROOT, "web"), os.path.join(d, "extensions", "vwm"))
    with open(os.path.join(d, "scripts", "app.js"), "w") as f:
        f.write(APP)
    with open(os.path.join(d, "index.html"), "w") as f:
        f.write(PAGE)
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=d)
    h.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/index.html"
    srv.shutdown()
    shutil.rmtree(d)


def test_picking_reranks_and_hides(site):
    with pw.sync_playwright() as p:
        exe = os.environ.get("CHROMIUM_PATH") or ("/opt/pw-browsers/chromium" if os.path.exists("/opt/pw-browsers/chromium") else None)
        b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
        page = b.new_page()
        page.goto(site)
        page.wait_for_function("window.ready")
        light = page.evaluate("node.widgets.find(w => w.name === 'light').options.values")
        assert "with warm golden-hour light" in light
        page.evaluate("""() => { const w = node.widgets.find(w => w.name === 'time'); w.value = 'at night'; w.callback(w.value); }""")
        light = page.evaluate("node.widgets.find(w => w.name === 'light').options.values")
        label = page.evaluate("node.widgets.find(w => w.name === 'light').label")
        assert "with warm golden-hour light" not in light and light[:2] == ["(auto)", "(off)"]
        assert light[2] in ("lit by neon signs", "with cold moonlight", "with flickering streetlights", "in dim candlelight")
        assert "clash" in label
        # a value already chosen stays, even when it clashes
        page.evaluate("""() => { const w = node.widgets.find(w => w.name === 'weather'); w.value = 'under clear skies'; w.callback(w.value); }""")
        page.evaluate("""() => { const w = node.widgets.find(w => w.name === 'place'); w.value = 'in a cozy cafe'; w.callback(w.value); }""")
        weather = page.evaluate("node.widgets.find(w => w.name === 'weather').options.values")
        assert "under clear skies" in weather and "in heavy rain" not in weather
        b.close()
