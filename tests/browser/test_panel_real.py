"""The H3 Prompt node's panel inside the REAL ComfyUI frontend (1.59.15, as ComfyUI 0.47.0 ships it), served by a
stand-in for ComfyUI's server (real_comfy.py: no models). Checks what a person sees and what a run sends:
the field lists are folded into the panel, the preview is live and equals the run, the picker ranks and takes your own
words, the state buttons and take buttons work, a chained Subject updates the preview, the Subject card keeps and changes a look, and a queued prompt carries every
field. Needs:  pip install pytest playwright aiohttp comfyui-frontend-package==1.59.15  (skipped without them)."""
import os
import sys

import pytest

pw = pytest.importorskip("playwright.sync_api")
pytest.importorskip("aiohttp")
pytest.importorskip("comfyui_frontend_package")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import real_comfy  # noqa: E402

SETTINGS = {"Comfy.TutorialCompleted": True, "Comfy.OnboardingCoachmarks.Seen": ["appMode", "firstRun"]}
SHOTS = os.environ.get("VWM_SHOTS")  # a folder: save screenshots there to look at


def chromium(p):
    exe = os.environ.get("CHROMIUM_PATH") or ("/opt/pw-browsers/chromium" if os.path.exists("/opt/pw-browsers/chromium") else None)
    return p.chromium.launch(executable_path=exe, args=["--no-sandbox"])


@pytest.fixture(scope="module")
def page():
    with real_comfy.real_comfy(SETTINGS) as comfy, pw.sync_playwright() as p:
        b = chromium(p)
        pg = b.new_page(viewport={"width": 1600, "height": 1100})
        pg.comfy = comfy
        pg.goto(comfy.base + "/", wait_until="domcontentloaded")
        pg.wait_for_function("() => !!(window.app && window.app.canvas && window.app.extensionManager?.workflow?.activeWorkflow)", timeout=90000)
        pg.wait_for_timeout(500)
        pg.evaluate("""async () => { await window.app.loadGraphData({nodes: [], links: [], groups: [], config: {}, extra: {}, version: 0.4});
            const n = LiteGraph.createNode('VWMPrompt'); n.pos = [40, 40]; window.app.graph.add(n); window.vwmNode = n;
            window.app.canvas.ds.scale = 1; window.app.canvas.ds.offset = [0, 0]; window.app.graph.setDirtyCanvas(true, true); }""")
        pg.wait_for_selector(".vwm .vwm-rows", timeout=20000)
        pg.wait_for_function("() => document.querySelector('.vwm-out')?.textContent.includes('integrated_multimodal_description')", timeout=20000)
        yield pg
        b.close()


def text(page):
    return page.evaluate("document.querySelector('.vwm-out').textContent")


def widget(page, name):
    return page.evaluate("n => window.vwmNode.widgets.find(w => w.name === n).value", name)


def shot(page, name):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        page.screenshot(path=os.path.join(SHOTS, name + ".png"))


def test_lists_are_folded_into_the_panel(page):
    shot(page, "1-new-node")
    hidden = page.evaluate("""() => window.vwmNode.widgets.filter(w => w.name === 'light' || w.name === 'light_text').map(w => !!w.hidden)""")
    assert hidden == [True, True]
    assert page.locator(".vwm-rows .vwm-v").count() == 13
    assert page.evaluate("document.querySelector('.vwm-size').textContent").startswith("864×480")
    # the seed stays put after a run, so the preview is the take that runs
    assert page.evaluate("() => window.vwmNode.widgets.find(w => w.name === 'control_after_generate')?.value") == "fixed"
    # the rarely used inputs are folded into More
    assert page.evaluate("() => window.vwmNode.widgets.filter(w => ['weights','ban','sections','move_speed'].includes(w.name)).every(w => w.hidden)")


def test_preview_equals_what_runs(page):
    vals = page.evaluate("() => Object.fromEntries(window.vwmNode.widgets.filter(w => w.name && w.serialize !== false).map(w => [w.name, w.value]))")
    from vwm import node as N
    assert text(page).strip() == N.preview({"prompt": vals})["prompt"].strip()


def test_picker_ranks_and_locks(page):
    page.locator(".vwm-rows .vwm-v").nth(1).click()  # time
    page.wait_for_selector(".vwm-pop input")
    page.keyboard.type("night")
    shot(page, "2-picker")
    page.keyboard.press("Enter")
    page.wait_for_function("() => !document.querySelector('.vwm-pop')")
    assert widget(page, "time") == "at night"
    page.wait_for_function("() => document.querySelector('.vwm-out').textContent.includes('at night')")
    # the light picker now puts night lights first and greys golden hour
    page.locator(".vwm-rows .vwm-v").nth(3).click()
    items = page.evaluate("() => [...document.querySelectorAll('.vwm-pop li')].map(li => [li.firstChild.textContent, li.className])")
    shot(page, "3-light-after-night")
    page.keyboard.press("Escape")
    names = [t for t, _ in items]
    assert names[:2] == ["(auto)", "(off)"] and ["with warm golden-hour light", "x"] in [list(i) for i in items]
    assert names.index("with cold moonlight") < names.index("with warm golden-hour light")


def test_own_words(page):
    page.locator(".vwm-rows .vwm-v").nth(0).click()  # place
    page.wait_for_selector(".vwm-pop input")
    page.keyboard.type("a flooded subway tunnel")
    page.keyboard.press("Enter")
    page.wait_for_function("() => document.querySelector('.vwm-out').textContent.includes('a flooded subway tunnel')")
    assert widget(page, "place_text") == "a flooded subway tunnel"


def test_state_button_and_takes(page):
    seed = widget(page, "seed")
    page.click("text=🎲 New take")
    page.wait_for_function("s => window.vwmNode.widgets.find(w => w.name === 'seed').value === s + 1", arg=seed)
    page.locator(".vwm-rows .vwm-st").nth(12).click()  # music: auto -> locked to what it shows
    page.wait_for_function("() => window.vwmNode.widgets.find(w => w.name === 'music').value !== '(auto)'")
    page.locator(".vwm-rows .vwm-st").nth(12).click()  # locked -> off
    page.wait_for_function("() => document.querySelector('.vwm-out').textContent.includes('non_diegetic_music: N/A')")
    page.click("text=🔒 Keep this take")
    # everything that showed a value is locked now; a field the web left empty stays auto
    page.wait_for_function("""() => [...document.querySelectorAll('.vwm-rows .vwm-v')].every(v => v.dataset.s !== 'auto' || v.textContent.startsWith('— '))""")
    shot(page, "4-kept-take")
    page.click("text=✦ Free all")
    page.wait_for_function("() => [...document.querySelectorAll('.vwm-rows .vwm-st')].every(b => b.dataset.s === 'auto')")


def test_chained_subject_updates_the_preview(page):
    page.evaluate("""() => { const s = LiteGraph.createNode('VWMSubject'); s.pos = [520, 40]; window.app.graph.add(s);
        window.vwmSub = s; s.widgets.find(w => w.name === 'noun_text').value = 'lighthouse keeper';
        s.connect(0, window.vwmNode, window.vwmNode.inputs.findIndex(i => i.name === 'subjects')); }""")
    page.wait_for_function("() => document.querySelector('.vwm-out').textContent.toLowerCase().includes('lighthouse keeper')", timeout=10000)
    shot(page, "5-with-subject")


def sub_out(page):
    return page.evaluate("document.querySelector('.vwms-out').textContent")


def test_subject_card(page):
    """The Subject node folds its 17 inputs into a card: who, where, kept from, look; and says how it is written."""
    page.wait_for_selector(".vwms .vwms-look", timeout=10000)
    assert page.evaluate("() => window.vwmSub.widgets.filter(w => w.name && w.name !== 'vwm_subject').every(w => w.hidden)")
    page.wait_for_function("() => document.querySelector('.vwms-who').textContent === 'lighthouse keeper'", timeout=10000)
    assert page.evaluate("document.querySelector('.vwms-tag').textContent") == "S1"
    assert "a lighthouse keeper" in sub_out(page).lower()
    # a picture keeps their look: empty parts read "kept", words write a change
    page.locator(".vwms-grid.three select").nth(0).select_option("Picture 1")
    page.wait_for_function("() => document.querySelector('.vwms-look input').placeholder === 'kept'")
    page.locator(".vwms-look input").nth(1).fill("a yellow raincoat")  # outfit
    page.wait_for_function("() => document.querySelector('.vwms-out').textContent.includes('now in a yellow raincoat')", timeout=10000)
    assert page.evaluate("document.querySelector('.vwms-badge').textContent") == "partially_preserved"
    assert page.evaluate("() => window.vwmSub.widgets.find(w => w.name === 'outfit').value") == "a yellow raincoat"
    page.wait_for_function("() => document.querySelector('.vwm-out').textContent.includes('yellow raincoat')", timeout=10000)
    shot(page, "9-subject-card")
    # the card fits on its node: the written line ends above the node's bottom edge
    assert page.evaluate("""() => { const r = document.querySelector('.vwms-out').getBoundingClientRect(), n = window.vwmSub;
        const s = window.app.canvas.ds.scale, o = window.app.canvas.ds.offset;
        return r.bottom <= (n.pos[1] + n.size[1] + o[1]) * s + window.app.canvas.canvas.getBoundingClientRect().top + 2; }""")
    # fully_preserved with a change: the on-change choice shows, and dropping the change keeps the marker
    assert page.locator(".vwms-grid.three select").nth(3).is_visible()
    page.locator(".vwms-grid.three select").nth(3).select_option("drop changes (full)")
    page.wait_for_function("() => document.querySelector('.vwms-badge').textContent === 'fully_preserved'", timeout=10000)
    assert "now in" not in sub_out(page)
    # ✕ keeps the outfit as the picture shows it again
    page.locator(".vwms-x").nth(1).click()
    page.wait_for_function("() => window.vwmSub.widgets.find(w => w.name === 'outfit').value === ''")
    page.wait_for_function("() => !document.querySelector('.vwms-out').textContent.includes('raincoat')", timeout=10000)
    # who from the web's list
    page.click(".vwms-who")
    page.wait_for_selector(".vwm-pop input")
    page.keyboard.type("fox")
    page.keyboard.press("Enter")
    page.wait_for_function("() => window.vwmSub.widgets.find(w => w.name === 'noun').value === 'red fox'")
    assert page.evaluate("() => window.vwmSub.widgets.find(w => w.name === 'noun_text').value") == ""


def test_more_edits_reach_the_preview(page):
    before = page.evaluate("() => window.vwmNode.size[1]")
    page.click(".vwm-more summary")
    page.wait_for_function("h => window.vwmNode.size[1] > h + 100", arg=before)
    page.evaluate("() => window.app.graph.setDirtyCanvas(true, true)")
    page.wait_for_function("() => document.querySelector('.vwm-out').getBoundingClientRect().height > 100", timeout=5000)  # the preview keeps its room
    box = page.locator(".vwm-mgrid textarea")
    box.click()
    page.keyboard.type("+soundscape: A door creaks.")
    page.wait_for_function("() => document.querySelector('.vwm-out').textContent.includes('A door creaks.')")
    page.locator(".vwm-out").click()
    assert widget(page, "sections") == "+soundscape: A door creaks."
    shot(page, "7-more")


def test_warnings_tab_and_queue(page):
    page.evaluate("() => { const w = window.vwmNode.widgets.find(w => w.name === 'beats'); w.value = 'S1 does not move'; w.callback(w.value); }")
    page.wait_for_function("() => document.querySelector('.vwm-tab.warn')")
    page.click(".vwm-tab.warn")
    page.wait_for_function("() => document.querySelector('.vwm-out').textContent.includes('negative prompt')", timeout=10000)
    shot(page, "6-warnings")
    page.evaluate("() => window.app.queuePrompt(0)")
    for _ in range(100):
        if page.comfy.prompts:
            break
        page.wait_for_timeout(100)
    sent = next(v for v in page.comfy.prompts[-1]["prompt"].values() if v["class_type"] == "VWMPrompt")["inputs"]
    assert "light" in sent and "light_text" in sent and "vwm_panel" not in sent
    assert sent["beats"] == "S1 does not move"
    sub = next(v for v in page.comfy.prompts[-1]["prompt"].values() if v["class_type"] == "VWMSubject")["inputs"]
    assert sub["noun"] == "red fox" and sub["source"] == "Picture 1" and "vwm_subject" not in sub


def test_example_workflow_opens_with_a_live_preview(page):
    """The example as you would drag it in: the panel shows the ref2va prompt of its chain without a run.
    (The stand-in has no models, so ComfyUI's own H3 and loader nodes show as missing here; ours must not.)"""
    import json
    wf = json.load(open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "examples", "visual-word-magic_ref2va.json")))
    pg = page.context.browser.new_page(viewport={"width": 1700, "height": 1250})
    try:
        pg.goto(page.comfy.base + "/", wait_until="domcontentloaded")
        pg.wait_for_function("() => !!(window.app && window.app.canvas && window.app.extensionManager?.workflow?.activeWorkflow)", timeout=90000)
        pg.wait_for_timeout(500)
        pg.evaluate("async wf => { await window.app.loadGraphData(wf); }", wf)
        pg.wait_for_function("() => document.querySelector('.vwm-out')?.textContent.includes('yellow raincoat')", timeout=20000)
        pg.keyboard.press("Escape")  # the missing-nodes dialog of the stand-in
        pg.evaluate("() => { const c = window.app.canvas; c.ds.scale = 0.62; c.ds.offset = [30, 70]; c.setDirty(true, true); }")
        pg.wait_for_timeout(400)
        shot(pg, "8-example")
        out = pg.evaluate("document.querySelector('.vwm-out').textContent")
        assert out.startswith("subject_definitions:") and "<Subject 2> is a" in out
        assert "864×480" in pg.evaluate("document.querySelector('.vwm-size').textContent")
        types = pg.evaluate("() => window.app.rootGraph.nodes.filter(n => n.type.startsWith('VWM')).map(n => !!n.has_errors)")
        assert types and not any(types)
    finally:
        pg.close()
