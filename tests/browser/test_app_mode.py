"""The builder inside the REAL ComfyUI frontend: in an app (App Mode), and on a node in the classic view and under Nodes 2.0.

tests/browser/test_extension.py checks the extension against a stand-in page, which is quick and covers every corner.
This file checks what only the real frontend can show: that App Mode lists the card, calls it "Prompt" and puts it where
the card knows it is in an app; the room the classic view and Nodes 2.0 really give the card; and that an edit made in an
app is what Run queues. The server behind it is a stand-in (tests/browser/real_comfy.py): no models, nothing is generated.

Needs Playwright, aiohttp and the frontend that ComfyUI v0.47.0 ships with:

    pip install playwright aiohttp comfyui-frontend-package==1.59.15
    python tests/browser/test_app_mode.py

Without aiohttp or the frontend it says so and is skipped. Where the checks run by themselves (the CI variable is set, as
GitHub Actions does) that is a failure instead: a test that did not run must not look like one that passed."""
import copy
import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import real_comfy  # noqa: E402

# a returning user: ComfyUI's own first-run tours are not what is tested here
SETTINGS = {"Comfy.TutorialCompleted": True, "Comfy.OnboardingCoachmarks.Seen": ["appMode", "firstRun"]}
CARD = """() => { const f = document.querySelector('.h3pb-face'); if (!f) return null;
  const x = f.querySelector('.h3pb-p .h3pb-x'), b = f.querySelector('.h3pb-btn'), cs = getComputedStyle(f), fr = f.getBoundingClientRect();
  const xr = x.getBoundingClientRect(), line = parseFloat(getComputedStyle(x).lineHeight), shown = e => !!e && e.getClientRects().length > 0;
  return {ctx: f.dataset.ctx, height: fr.height, lines: xr.height / line, below: xr.bottom - (fr.bottom - parseFloat(cs.paddingBottom)),
          button: shown(b) ? b.innerText.trim() : null, sections: [...f.querySelectorAll('.h3pb-k')].filter(shown).length,
          head: f.querySelector('.h3pb-s').textContent, sources: shown(f.querySelector('.h3pb-l')) ? f.querySelector('.h3pb-l').textContent : null}; }"""
# light or dark, as the card's page is: the same reading the extension takes (js/h3_builder.js: hostTheme)
PAGE_THEME = """() => { const [r, g, b] = getComputedStyle(document.body).backgroundColor.match(/[\\d.]+/g).map(Number);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b < 128 ? 'dark' : 'light'; }"""


def workflow(app=False, source=False):
    """The builder node as the repository's example saves it, feeding a Preview as Text node.
    app: saved as an app, with the prompt card as its input and the preview as its output (the form
    tools/make_example_workflow.py writes). source: an Int node named "Frames" feeds the builder's length socket."""
    with open(os.path.join(REPO, "examples", "ref2va_builder.json"), encoding="utf-8") as f:
        builder = copy.deepcopy(next(n for n in json.load(f)["nodes"] if n["type"] == "H3PromptBuilderUI"))
    builder.update(id=1, pos=[60, 90], order=0)
    for i in builder["inputs"]:
        i["link"] = None
    for o in builder["outputs"]:
        o["links"] = [1] if o["name"] == "prompt" else []
    nodes = [builder, {"id": 2, "type": "PreviewAny", "pos": [600, 90], "size": [320, 220], "flags": {}, "order": 1, "mode": 0,
                       "inputs": [{"name": "source", "type": "*", "link": 1}], "outputs": [],
                       "properties": {"Node name for S&R": "PreviewAny"}, "widgets_values": []}]
    links = [[1, 1, 0, 2, 0, "STRING"]]
    if source:
        assert builder["inputs"][0]["name"] == "length"
        builder["inputs"][0]["link"] = 2
        nodes.append({"id": 3, "type": "PrimitiveInt", "pos": [600, 380], "size": [320, 110], "flags": {}, "order": 2, "mode": 0, "title": "Frames",
                      "inputs": [], "outputs": [{"name": "INT", "type": "INT", "links": [2]}],
                      "properties": {"Node name for S&R": "PrimitiveInt"}, "widgets_values": [124, "fixed"]})
        links.append([2, 3, 0, 1, 0, "INT"])
    extra = {"ds": {"scale": 1, "offset": [0, 0]}}
    if app:
        extra.update(linearMode=True, linearData={"inputs": [[1, "h3pb_summary"]], "outputs": [2]})
    return {"id": "8f3c6f1e-7a52-4c1b-9d3e-a3b0000000aa", "revision": 0, "last_node_id": 3, "last_link_id": 2, "nodes": nodes,
            "links": links, "groups": [], "config": {}, "extra": extra, "version": 0.4}


def start(page, comfy, wf):
    """The frontend up, its own first workflow in, and then `wf` loaded as a dropped file would be."""
    page.goto(comfy.base + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => !!(window.app && window.app.canvas && window.app.extensionManager?.workflow?.activeWorkflow)", timeout=90000)
    page.wait_for_timeout(500)
    page.evaluate("async wf => { await window.app.loadGraphData(wf); }", wf)
    page.wait_for_function("() => (window.app.rootGraph?.nodes ?? []).some(n => n.type === 'H3PromptBuilderUI')")
    page.wait_for_selector(".h3pb-face", timeout=20000)
    page.wait_for_timeout(500)


def builder_frame(page):
    """The editor's iframe once it is ready: the test tests/browser/test_extension.py uses."""
    page.wait_for_selector("#h3pb-overlay iframe")
    for _ in range(400):
        fr = next((f for f in page.frames if "builder.html" in f.url), None)
        if fr:
            fr.wait_for_function("typeof last!=='undefined' && last.plain.length>0 && !document.getElementById('bSave').hidden")
            return fr
        page.wait_for_timeout(50)
    raise AssertionError("builder iframe never loaded")


def test_app_lists_the_card_as_prompt_and_runs_what_was_edited(page, comfy):
    start(page, comfy, workflow(app=True))
    item = page.locator('[data-testid="app-mode-widget-item"]')
    item.locator(".h3pb-face").wait_for()
    assert item.count() == 1 and item.locator('[data-testid="builder-widget-label"]').inner_text().strip() == "Prompt"
    card = page.evaluate(CARD)
    assert card["ctx"] == "app" and card["button"] == "Edit prompt" and card["sections"] >= 2 and card["sources"] is None, card
    assert card["head"] == "Full reference · 5.17 s · 1 shot · 1 subject", card
    # the card's own button opens the editor: in ComfyUI's theme, and speaking of the app
    page.click(".h3pb-face .h3pb-btn")
    fr = builder_frame(page)
    assert fr.evaluate("document.documentElement.dataset.theme") == page.evaluate(PAGE_THEME)
    assert fr.inner_text("#bSave").strip() == "Save" and fr.inner_text(".hdr .sub") == "MiniMax H3 · ComfyUI app"
    fr.evaluate("document.getElementById('s1_weather').value='in heavy rain';render()")
    fr.click("#bSave")
    page.wait_for_function("() => !document.getElementById('h3pb-overlay')")
    assert page.evaluate("() => document.querySelector('.h3pb-face').dataset.ctx") == "app"  # App Mode is still up, with the card in it
    # Run queues the prompt with the edit in it
    page.locator('button:has([data-testid="linear-run-button-icon"]):visible').click()
    for _ in range(100):
        if comfy.prompts:
            break
        page.wait_for_timeout(100)
    assert len(comfy.prompts) == 1, len(comfy.prompts)
    sent = comfy.prompts[0]["prompt"]["1"]
    assert sent["class_type"] == "H3PromptBuilderUI" and json.loads(sent["inputs"]["builder_state"])["vals"]["s1_weather"] == "in heavy rain"
    assert sorted(sent["inputs"]) == ["builder_state", "check_level", "pick_mode", "seed"], sorted(sent["inputs"])  # the card and its button send nothing


def test_classic_node_shows_whole_lines_in_the_room_it_gets(page, comfy):
    comfy.settings["Comfy.VueNodes.Enabled"] = False
    start(page, comfy, workflow())
    card = page.evaluate(CARD)
    assert card["ctx"] == "node" and card["button"] is None and card["sections"] == 0, card
    assert card["sources"] == "length: this node · size: this node", card
    # the classic view gives the card a fixed slot: two whole lines of the prompt, none of them sliced
    assert round(card["lines"]) == 2 and abs(card["lines"] - 2) < 0.02 and card["below"] <= 0.5, card
    # a click on the card opens the editor, which speaks of the node
    box = page.locator(".h3pb-face").bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    fr = builder_frame(page)
    assert fr.inner_text("#bSave").strip() == "Save to node"
    fr.click("#bCancel")
    page.wait_for_function("() => !document.getElementById('h3pb-overlay')")


def test_nodes_2_card_keeps_its_height_and_its_sources_line(page, comfy):
    comfy.settings["Comfy.VueNodes.Enabled"] = True
    start(page, comfy, workflow(source=True))
    page.wait_for_function("() => !!document.querySelector('[data-node-id] .h3pb-face')")  # drawn by Nodes 2.0, inside the node's own element
    card = page.evaluate(CARD)
    assert card["ctx"] == "node" and card["button"] is None, card
    assert abs(card["lines"] - 3) < 0.02 and card["below"] <= 0.5, card  # three whole lines of the example's prompt
    assert card["sources"] == "length: 'Frames' (length input) · size: this node", card
    # Nodes 2.0 never draws the node on the canvas, so nothing tells the card that its source was renamed: it looks for itself
    page.evaluate("() => { window.app.rootGraph.getNodeById(3).title = 'Clip frames'; }")
    page.wait_for_function("() => document.querySelector('.h3pb-face .h3pb-l').textContent.includes(\"'Clip frames' (length input)\")", timeout=6000)
    # Nodes 2.0 gives the card the height it asks for, so the card must not ask for more as the prompt gets longer:
    # the node is as tall with the longest excerpt the editor saves (240 characters) as with a single line
    seen = []
    for chars in (40, 240):
        page.evaluate("""text => { const n = window.app.rootGraph.getNodeById(1), w = n.widgets.find(x => x.name === 'builder_state');
          const s = JSON.parse(w.value); s.preview = text; w.value = JSON.stringify(s); n.onConfigure?.({}); }""",
                      ("A slow walk through the pines at dawn, mist between the trunks. " * 4)[:chars])
        page.wait_for_timeout(500)
        seen.append(dict(page.evaluate(CARD), node=page.evaluate("() => document.querySelector('.h3pb-face').closest('[data-node-id]').getBoundingClientRect().height")))
    short, long = seen
    assert abs(short["lines"] - 1) < 0.02 and abs(long["lines"] - 3) < 0.02 and long["below"] <= 0.5, seen
    assert abs(long["node"] - short["node"]) < 0.5 and abs(long["height"] - short["height"]) < 0.5, seen


if __name__ == "__main__":
    lacking = real_comfy.missing()
    if lacking:
        needs = f"needs {' and '.join(lacking)}  (pip install aiohttp comfyui-frontend-package==1.59.15)"
        if os.environ.get("CI"):
            sys.exit("not run: " + needs)
        print("skipped: " + needs)
        sys.exit(0)
    print("the real ComfyUI frontend", real_comfy.frontend()[1])
    n, errors = 0, []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, fn in list(globals().items()):
            if name.startswith("test_") and callable(fn) and (len(sys.argv) < 2 or any(a in name for a in sys.argv[1:])):
                with real_comfy.real_comfy(SETTINGS) as comfy:
                    context = browser.new_context(viewport={"width": 1400, "height": 950})
                    # nothing leaves this machine: the frontend's own calls to outside services stop here
                    context.route(re.compile(r"^https?://(?!" + re.escape(comfy.base.split("//")[1]) + r"/)"), lambda route: route.abort())
                    page = context.new_page()
                    page.set_default_timeout(30000)
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.on("dialog", lambda d: d.accept())
                    fn(page, comfy)
                    context.close()
                n += 1
                print("ok ", name)
        browser.close()
    assert not errors, errors
    print(f"\n{n} tests passed")
