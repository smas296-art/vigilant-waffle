"""The H3 Prompt node's card and its app inside the REAL ComfyUI frontend (1.59.15, as ComfyUI 0.47.0 ships it), served
by a stand-in for ComfyUI's server (real_comfy.py: no models). Checks what a person sees and what a run sends: the card
on the node (size, length, shots, the prompt as it runs), the app it opens (clip, cast, scene chips, shots and beats,
the live result), the Subject card, a queued prompt, and the example opened as a workflow and as a ComfyUI app.
Needs:  pip install pytest playwright aiohttp comfyui-frontend-package==1.59.15  (skipped without them)."""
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
        pg.on("dialog", lambda d: d.accept())
        pg.wait_for_selector(".vwm .vwm-out", timeout=20000)
        pg.wait_for_function("() => document.querySelector('.vwm-out')?.textContent.includes('subject_definitions')", timeout=20000)
        yield pg
        b.close()


def text(page):
    """The prompt on the node's card."""
    return page.evaluate("document.querySelector('.vwm-out').textContent")


def out(page):
    """The result pane of the app."""
    return page.evaluate("document.querySelector('.vwma-out').textContent")


def widget(page, name):
    return page.evaluate("n => window.vwmNode.widgets.find(w => w.name === n).value", name)


def shown(page, words, where=".vwma-out"):
    page.wait_for_function("([sel, t]) => document.querySelector(sel)?.textContent.includes(t)", arg=[where, words], timeout=10000)


def shot(page, name):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        page.screenshot(path=os.path.join(SHOTS, name + ".png"))


def open_app(page):
    if not page.locator(".vwma").count():
        page.click(".vwm-edit")
    page.wait_for_selector(".vwma .vwma-row")


def test_the_card_on_the_node(page):
    shot(page, "1-card")
    hidden = page.evaluate("() => Object.fromEntries(window.vwmNode.widgets.filter(w => w.name).map(w => [w.name, !!w.hidden]))")
    assert all(hidden[k] for k in ("light", "light_text", "beats", "fill", "sections", "weights", "ban", "move_speed"))
    assert not any(hidden[k] for k in ("mode", "seconds", "aspect_ratio", "megapixels", "seed"))
    assert page.evaluate("document.querySelector('.vwm-size').textContent") == "864×480 · 10.1 s · 243 f · 5 shots"
    assert "S1 main subject (Picture 1)" in page.evaluate("document.querySelector('.vwm-who').textContent")
    # the default is a showcase of Subject 1 as Picture 1 shows them
    assert text(page).startswith("subject_definitions:\n<Subject 1> is the main subject in <Picture 1>.")
    opts = page.evaluate("() => Object.fromEntries(['seconds', 'megapixels'].map(n => { const o = window.vwmNode.widgets.find(w => w.name === n).options; return [n, [o.min, o.max]]; }))")
    assert opts == {"seconds": [1, 15], "megapixels": [0.1, 1]}
    assert widget(page, "aspect_ratio") == "16:9 (Widescreen)"
    # the seed stays put after a run, so the preview is the take that runs
    assert page.evaluate("() => window.vwmNode.widgets.find(w => w.name === 'control_after_generate')?.value") == "fixed"


def test_preview_equals_what_runs(page):
    vals = page.evaluate("() => Object.fromEntries(window.vwmNode.widgets.filter(w => w.name && w.serialize !== false).map(w => [w.name, w.value]))")
    from vwm import node as N
    assert text(page).strip() == N.preview({"prompt": vals})["prompt"].strip()


def test_new_take_on_the_card(page):
    seed, before = widget(page, "seed"), text(page)
    page.click(".vwm >> text=🎲 New take")
    page.wait_for_function("s => window.vwmNode.widgets.find(w => w.name === 'seed').value === s + 1", arg=seed)
    page.wait_for_function("t => document.querySelector('.vwm-out').textContent !== t", arg=before)


def test_the_app_opens_with_the_scene_as_chips(page):
    open_app(page)
    page.wait_for_timeout(300)
    shot(page, "2-app")
    assert page.locator(".vwma-row").count() == 13
    assert out(page).strip() == text(page).strip()  # the same prompt as on the card
    # a chip locks its field
    chip = page.locator(".vwma-row[data-f=place] .vwma-chip:not([data-s]):not(.more)").first
    place = chip.inner_text().split("●")[0].strip()
    chip.click()
    page.wait_for_function("p => window.vwmNode.widgets.find(w => w.name === 'place').value === p", arg=place)
    shown(page, place)
    assert page.locator(".vwma-row[data-f=place] .vwma-chip[data-s=locked]").inner_text().strip() == place
    # search, with clashes greyed and the reason
    page.locator(".vwma-row[data-f=time] .vwma-chip.more").click()
    page.wait_for_selector(".vwm-pop input")
    page.keyboard.type("night")
    page.keyboard.press("Enter")
    page.wait_for_function("() => window.vwmNode.widgets.find(w => w.name === 'time').value === 'at night'")
    page.locator(".vwma-row[data-f=light] .vwma-chip.more").click()
    page.wait_for_selector(".vwm-pop li.x")
    assert any("clashes" in t for t in page.locator(".vwm-pop li.x .d").all_inner_texts())
    shot(page, "3-picker")
    page.keyboard.press("Escape")
    assert page.locator(".vwma").count() == 1  # Esc closed the picker, not the app
    # your own words
    page.locator(".vwma-row[data-f=place] .vwma-chip.more").click()
    page.wait_for_selector(".vwm-pop input")
    page.keyboard.type("a flooded subway tunnel")
    page.keyboard.press("Enter")
    shown(page, "a flooded subway tunnel")
    assert widget(page, "place_text") == "a flooded subway tunnel"
    # a field the beats settle is not picked, and says why
    assert "not written: Shot 1 sets its own framing" in page.locator(".vwma-row[data-f=framing] .why").inner_text()


def test_state_buttons_and_takes(page):
    open_app(page)
    seed = widget(page, "seed")
    page.click(".vwma >> text=🎲 New take")
    page.wait_for_function("s => window.vwmNode.widgets.find(w => w.name === 'seed').value === s + 1", arg=seed)
    page.locator(".vwma-row[data-f=music] .vwma-st").click()  # auto -> locked to what it shows
    page.wait_for_function("() => window.vwmNode.widgets.find(w => w.name === 'music').value !== '(auto)'")
    page.locator(".vwma-row[data-f=music] .vwma-st").click()  # locked -> off
    shown(page, "non_diegetic_music:\nN/A")
    page.click("text=🔒 Keep take")
    # everything that showed an option of its list is locked now; who Picture 1 shows is not an option, so it stays auto
    page.wait_for_function("""() => ['place', 'time', 'light', 'style', 'ambience'].every(f => document.querySelector(`.vwma-row[data-f=${f}]`).dataset.s === 'locked')""")
    assert page.locator(".vwma-row[data-f=subject]").get_attribute("data-s") == "auto"
    page.click("text=✦ Free all")
    page.wait_for_function("() => [...document.querySelectorAll('.vwma-row')].every(r => r.dataset.s === 'auto')")
    assert widget(page, "place_text") == ""


def test_clip_seconds_ratio_megapixels(page):
    open_app(page)
    slide = "([i, v]) => { const r = document.querySelectorAll('.vwma-clip input[type=range]')[i]; r.value = v; r.dispatchEvent(new Event('input')); }"
    page.evaluate(slide, [1, 1])  # megapixels to the top of the dial: H3's native size
    shown(page, "1344×768", ".vwma-stat")
    assert widget(page, "megapixels") == 1
    page.locator(".vwma-clip .vwma-chip", has_text="9:16").click()
    shown(page, "768×1376", ".vwma-stat")
    assert widget(page, "aspect_ratio") == "9:16 (Portrait Widescreen)"
    page.evaluate(slide, [0, 5])  # seconds
    shown(page, "124 frames", ".vwma-stat")
    assert "5 s → 124 frames (5.2 s)" in page.locator(".vwma-clip output").first.inner_text()
    shown(page, "768×1376 · 5.2 s · 124 f", ".vwm-size")  # the card on the node follows
    page.locator(".vwma-clip .vwma-chip", has_text="16:9").click()
    page.evaluate(slide, [1, 0.4])
    page.evaluate(slide, [0, 10])
    shown(page, "864×480 · 10.1 s · 243 f", ".vwm-size")


def test_shots_and_beats(page):
    open_app(page)
    page.wait_for_function("() => document.querySelectorAll('.vwma-shot').length === 5")
    page.locator(".vwma-shot").nth(1).scroll_into_view_if_needed()
    shot(page, "4-shots")
    framing = page.locator(".vwma-shot").nth(1).locator("input").first
    assert framing.input_value() == "close-up of S1"
    framing.fill("medium shot of S1")
    shown(page, "[Shot 2] At 00:02.000, the camera cuts to a medium shot of <Subject 1>.")
    assert "cut: medium shot of S1, push in, slow, small" in widget(page, "beats")
    # what happens in a shot: its own lines
    beats = page.locator(".vwma-shot").nth(1).locator("textarea")
    beats.fill("S1 waves at the camera")
    shown(page, "<Subject 1> waves at the camera.")
    # a new shot: the web picks its framing and camera until you do
    page.locator(".vwma-out").click()
    page.click("text=+ Add a shot")
    page.wait_for_function("() => document.querySelectorAll('.vwma-shot').length === 6")
    shown(page, "[Shot 6] At 00:08.400, the camera cuts to a")
    shown(page, "across 6 shots.")
    assert widget(page, "beats").rstrip().endswith("\ncut")
    page.locator(".vwma-shot").nth(5).locator("button", has_text="🗑").click()
    page.wait_for_function("() => document.querySelectorAll('.vwma-shot').length === 5")
    # the same beats as one text
    page.click("text=Edit as text")
    assert page.locator(".vwma-sec textarea").first.input_value() == widget(page, "beats")
    page.click("text=Edit as cards")
    # back to the showcase reel
    page.click("text=★ Showcase reel")
    shown(page, "[Shot 2] At 00:02.000, the camera cuts to a close-up of <Subject 1>.")
    assert widget(page, "beats").startswith("shot: full shot of S1, arc shot, slow\n")


def test_cast_cards_in_the_app(page):
    open_app(page)
    count = page.evaluate("() => window.app.graph.nodes.length")
    page.click("text=+ Give S1 a card")
    page.wait_for_selector(".vwma .vwms-look")
    assert page.evaluate("() => window.app.graph.nodes.length") == count + 1
    sub = "() => window.app.graph.nodes.find(n => n.type === 'VWMSubject')"
    assert page.evaluate(f"() => ({sub})().widgets.find(w => w.name === 'source').value") == "Picture 1"
    assert page.evaluate(f"() => ({sub})().widgets.filter(w => w.name && w.name !== 'vwm_subject').every(w => w.hidden)")
    shown(page, "<Subject 1> is the main subject in <Picture 1>.")
    # kept from the picture: empty parts read "kept", words write a change
    assert page.locator(".vwma .vwms-look input").first.get_attribute("placeholder") == "kept"
    page.locator(".vwma .vwms-look input").nth(1).fill("a yellow raincoat")  # outfit
    shown(page, "<Subject 1> is the main subject in <Picture 1>, now in a yellow raincoat.")
    shown(page, "now in a yellow raincoat", ".vwma .vwms-out")
    assert page.locator(".vwma .vwms-badge").inner_text() == "partially_preserved"
    shot(page, "5-cast")
    # fully_preserved with a change: the on-change choice shows, and dropping the change keeps the marker
    page.locator(".vwma .vwms-grid.three select").nth(3).select_option("drop changes (full)")
    page.wait_for_function("() => document.querySelector('.vwma .vwms-badge').textContent === 'fully_preserved'", timeout=10000)
    # ✕ keeps the outfit as the picture shows it again
    page.locator(".vwma .vwms-x").nth(1).click()
    page.wait_for_function(f"() => ({sub})().widgets.find(w => w.name === 'outfit').value === ''")
    # who, from the web's list
    page.click(".vwma .vwms-who")
    page.wait_for_selector(".vwm-pop input")
    page.keyboard.type("fox")
    page.keyboard.press("Enter")
    shown(page, "<Subject 1> is the red fox in <Picture 1>.")
    # the card on the Subject node itself shows the same
    page.wait_for_function("() => [...document.querySelectorAll('.vwms-who')].every(w => w.textContent === 'red fox')", timeout=10000)
    # references: added and removed as nodes of the chain
    page.click("text=+ Add a reference")
    page.wait_for_selector(".vwma-refs select")
    assert page.locator(".vwma-refs b").inner_text() == "Picture 1"
    page.locator(".vwma-refs button").click()
    page.wait_for_function("() => !window.app.graph.nodes.some(n => n.type === 'VWMReference')")


def test_warnings_esc_and_queue(page):
    open_app(page)
    page.click("text=Edit as text")
    page.locator(".vwma-sec textarea").first.fill("S1 does not move")
    page.wait_for_selector(".vwma-tab.warn")
    page.click(".vwma-tab.warn")
    shown(page, "negative prompt")
    shot(page, "6-warnings")
    page.locator(".vwma-out").click()
    page.keyboard.press("Escape")
    page.wait_for_function("() => !document.querySelector('.vwma')")
    shown(page, "⚠", ".vwm-warn")
    shot(page, "7-card-after")
    page.evaluate("() => window.app.queuePrompt(0)")
    for _ in range(100):
        if page.comfy.prompts:
            break
        page.wait_for_timeout(100)
    sent = next(v for v in page.comfy.prompts[-1]["prompt"].values() if v["class_type"] == "VWMPrompt")["inputs"]
    assert "light" in sent and "light_text" in sent and "vwm_card" not in sent and "length" not in sent
    assert sent["beats"] == "S1 does not move" and sent["seconds"] == 10 and sent["aspect_ratio"] == "16:9 (Widescreen)"
    sub = next(v for v in page.comfy.prompts[-1]["prompt"].values() if v["class_type"] == "VWMSubject")["inputs"]
    assert sub["noun"] == "red fox" and sub["source"] == "Picture 1" and "vwm_subject" not in sub
    # the warning count on the card opens the app on its warnings
    page.click(".vwm-warn")
    shown(page, "negative prompt")
    page.keyboard.press("Escape")


def fresh(page, wf, size=(1700, 1250)):
    pg = page.context.browser.new_page(viewport={"width": size[0], "height": size[1]})
    pg.goto(page.comfy.base + "/", wait_until="domcontentloaded")
    pg.wait_for_function("() => !!(window.app && window.app.canvas && window.app.extensionManager?.workflow?.activeWorkflow)", timeout=90000)
    pg.wait_for_timeout(500)
    pg.evaluate("async wf => { await window.app.loadGraphData(wf); }", wf)
    return pg


def example(name):
    import json
    return json.load(open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "examples", name)))


def test_example_workflow_opens_with_a_live_preview(page):
    """The example as you would drag it in: the card shows the showcase of its chain without a run.
    (The stand-in has no models, so ComfyUI's own H3 and loader nodes show as missing here; ours must not.)"""
    pg = fresh(page, example("visual-word-magic_ref2va.json"))
    try:
        pg.wait_for_function("() => document.querySelector('.vwm-out')?.textContent.includes('across 5 shots')", timeout=20000)
        pg.keyboard.press("Escape")  # the missing-nodes dialog of the stand-in
        pg.evaluate("() => { const c = window.app.canvas; c.ds.scale = 0.62; c.ds.offset = [30, 70]; c.setDirty(true, true); }")
        pg.wait_for_timeout(400)
        shot(pg, "8-example")
        out = pg.evaluate("document.querySelector('.vwm-out').textContent")
        assert out.startswith("subject_definitions:\n<Subject 1> is the main subject in <Picture 1>.")
        assert "864×480 · 10.1 s · 243 f · 5 shots" in pg.evaluate("document.querySelector('.vwm-size').textContent")
        assert pg.locator(".vwms").count() == 1  # the Subject card of S1
        types = pg.evaluate("() => window.app.rootGraph.nodes.filter(n => n.type.startsWith('VWM')).map(n => !!n.has_errors)")
        assert types and not any(types)
    finally:
        pg.close()


def test_example_app_opens_in_app_mode(page):
    """The .app.json opens as a ComfyUI app: the graph is hidden, and the Prompt card is one of its inputs, with the
    button that opens our app over it."""
    pg = fresh(page, example("visual-word-magic_ref2va.app.json"), (1500, 1000))
    try:
        pg.wait_for_function("() => document.querySelector('.vwm-out')?.textContent.includes('across 5 shots')", timeout=20000)
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(1500)
        shot(pg, "9-app-mode")
        box = pg.locator(".vwm").bounding_box()
        assert box and box["width"] > 200 and box["x"] > 700  # the card sits in the app's controls, on the right
        pg.click(".vwm-edit")
        pg.wait_for_selector(".vwma .vwma-row")
        assert pg.locator(".vwma-shot").count() == 5
        shot(pg, "10-app-over-app-mode")
    finally:
        pg.close()
