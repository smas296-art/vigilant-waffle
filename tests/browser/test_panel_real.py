"""The H3 Prompt node's card and its app inside the REAL ComfyUI frontend (1.59.15, as ComfyUI 0.47.0 ships it), served
by a stand-in for ComfyUI's server (real_comfy.py: no models). Checks what a person sees and what a run sends: the card
on the node (the reel as frames, the size, the prompt as it runs), the app it opens (clip, cast, the scene as a
sentence, the storyboard and the selected shot, the live result), the Subject card, a queued prompt, and the example
opened as a workflow and as a ComfyUI app.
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
    page.wait_for_selector(".vwma .vwma-frame")
    page.wait_for_selector(".vwma .vwl-open")
    if page.locator(".vwma.director").count():
        page.get_by_role("button", name="Advanced", exact=True).click()


def tok(page, key):
    return page.locator(f".vwma .vw-tok[data-k='{key}']")


def pick(page, key, words=None, item=None, action=None):
    """Open a phrase's list and choose: type words and Enter, click an item by its text, or press one of its buttons."""
    tok(page, key).click()
    page.wait_for_selector(".vwm-pop")
    if action:
        page.locator(".vwm-pop .acts .vw-btn", has_text=action).click()
    elif item:
        page.locator(".vwm-pop li .t", has_text=item).first.dispatch_event("mousedown")
    else:
        page.keyboard.type(words)
        page.keyboard.press("Enter")
    page.wait_for_function("() => !document.querySelector('.vwm-pop')")


def frames(page, n):
    page.wait_for_function("n => document.querySelectorAll('.vwma-frame:not(.add)').length === n", arg=n)


def test_the_card_on_the_node(page):
    shot(page, "1-card")
    hidden = page.evaluate("() => Object.fromEntries(window.vwmNode.widgets.filter(w => w.name).map(w => [w.name, !!w.hidden]))")
    assert all(hidden[k] for k in ("light", "light_text", "beats", "fill", "sections", "weights", "ban", "move_speed", "reel", "subject_kind", "pace"))
    assert not any(hidden[k] for k in ("mode", "seconds", "aspect_ratio", "megapixels", "seed"))
    assert page.evaluate("document.querySelector('.vwm-size').textContent") == "864 × 480 · 10.1 s · 243 frames"
    assert "S1main subject · Picture 1" in page.evaluate("document.querySelector('.vwm-who').textContent")
    # the reel, one frame a shot, drawn (no pictures, no emoji)
    assert page.locator(".vwm-strip .f").count() == 5
    assert page.locator(".vwm-strip .f svg .figure").count() == 5
    assert "trailer, steady pace: 5 shots" in page.locator(".vwm-strip").get_attribute("title")
    # the default is a trailer of Subject 1 as Picture 1 shows them
    assert text(page).startswith("subject_definitions:\n<Subject 1> is the main subject in <Picture 1>.")
    opts = page.evaluate("() => Object.fromEntries(['seconds', 'megapixels'].map(n => { const o = window.vwmNode.widgets.find(w => w.name === n).options; return [n, [o.min, o.max]]; }))")
    assert opts == {"seconds": [1, 15], "megapixels": [0.1, 1]}
    assert widget(page, "aspect_ratio") == "16:9 (Widescreen)"
    assert widget(page, "beats") == "" and widget(page, "reel") == "trailer"  # the web plans the reel
    # the seed stays put after a run, so the preview is the take that runs
    assert page.evaluate("() => window.vwmNode.widgets.find(w => w.name === 'control_after_generate')?.value") == "fixed"


def test_preview_equals_what_runs(page):
    vals = page.evaluate("() => Object.fromEntries(window.vwmNode.widgets.filter(w => w.name && w.serialize !== false).map(w => [w.name, w.value]))")
    from vwm import node as N
    assert text(page).strip() == N.preview({"prompt": vals})["prompt"].strip()


def test_new_take_on_the_card(page):
    seed, before = widget(page, "seed"), text(page)
    page.click(".vwm .vwm-take")
    page.wait_for_function("s => window.vwmNode.widgets.find(w => w.name === 'seed').value === s + 1", arg=seed)
    page.wait_for_function("t => document.querySelector('.vwm-out').textContent !== t", arg=before)
    # a new take plans the shots again too: the camera and sound motif can differ, not the shot order
    page.evaluate("s => { const w = window.vwmNode.widgets.find(w => w.name === 'seed'); w.value = s; w.callback?.(s); }", seed)
    page.wait_for_function("t => document.querySelector('.vwm-out').textContent === t", arg=before)


def test_the_app_opens_on_one_screen_with_the_scene_as_a_sentence(page):
    open_app(page)
    page.wait_for_timeout(400)
    shot(page, "2-app")
    assert out(page).replace("\n", "").replace(" ", "") .endswith(text(page).split("non_diegetic_music:")[1].replace("\n", "").replace(" ", ""))
    # the clip, the cast, the scene and the storyboard are in view without scrolling
    box = page.evaluate("""() => { const r = (s) => document.querySelector(s).getBoundingClientRect();
        return {strip: r('.vwma-strip').bottom, view: innerHeight, page: document.querySelector('.vwma-page').scrollHeight,
                controls: document.querySelectorAll('.vwma-page button, .vwma-page input, .vwma-page select, .vwma-page textarea, .vwma-page .vw-tok').length}; }""")
    assert box["strip"] < box["view"] and box["page"] < 1300 and box["controls"] < 70, box
    # every phrase of the scene is the web's pick, said in sentences; what the reel settles is not asked
    states = page.evaluate("() => Object.fromEntries([...document.querySelectorAll('.vwma .vw-tok[data-k]')].map(t => [t.dataset.k, t.dataset.s]))")
    assert all(states[f] == "auto" for f in ("place", "time", "light", "lens", "music")), states
    assert states["style"] == states["ambience"] == "ghost"
    assert not any(f in states for f in ("framing", "move", "action"))
    assert "The reel set the framing, camera move and action." in page.locator(".vwma-hint").inner_text()
    # a phrase opens its list, best fit first, with why; choosing locks the field
    tok(page, "place").click()
    page.wait_for_selector(".vwm-pop li")
    assert page.locator(".vwm-pop .hd").inner_text().lower() == "place"
    assert "The web's pick" in page.locator(".vwm-pop .note").inner_text()
    assert page.locator(".vwm-pop input").input_value() == page.locator(".vwm-pop li.on .t").inner_text()
    place = page.locator(".vwm-pop li:not(.on):not(.x) .t").first.inner_text()
    shot(page, "3-picker")
    page.locator(".vwm-pop li:not(.on):not(.x) .t").first.dispatch_event("mousedown")
    page.wait_for_function("p => window.vwmNode.widgets.find(w => w.name === 'place').value === p", arg=place)
    shown(page, place)
    page.wait_for_function("() => document.querySelector(\".vwma .vw-tok[data-k='place']\").dataset.s === 'locked'")
    # search; clashes are greyed and say why
    pick(page, "time", "night")
    page.wait_for_function("() => window.vwmNode.widgets.find(w => w.name === 'time').value === 'at night'")
    tok(page, "light").click()
    page.wait_for_selector(".vwm-pop li.x")
    assert any("clashes" in t for t in page.locator(".vwm-pop li.x .d").all_inner_texts())
    page.keyboard.press("Escape")
    assert page.locator(".vwma").count() == 1 and not page.locator(".vwm-pop").count()  # Esc closed the list, not the app
    # your own words
    pick(page, "place", "a flooded subway tunnel")
    shown(page, "a flooded subway tunnel")
    assert widget(page, "place_text") == "a flooded subway tunnel"
    # leave a phrase out, bring it back, ask for another
    pick(page, "music", action="Leave out")
    shown(page, "non_diegetic_music:N/A")
    assert tok(page, "music").get_attribute("data-s") == "ghost" and widget(page, "music") == "(off)"
    pick(page, "music", action="Let the web pick")
    page.wait_for_function("() => window.vwmNode.widgets.find(w => w.name === 'music').value === '(auto)'")
    page.wait_for_function("() => document.querySelector(\".vwma .vw-tok[data-k='music']\").dataset.s === 'auto'")
    before = tok(page, "mood").inner_text()
    pick(page, "mood", action="Another")
    page.wait_for_function("t => document.querySelector(\".vwma .vw-tok[data-k='mood']\").textContent !== t", arg=before)
    assert widget(page, "mood") not in ("(auto)", "(off)")


def test_takes_keep_and_free(page):
    open_app(page)
    seed = widget(page, "seed")
    page.locator(".vwma-take .vw-btn", has_text="New take").click()
    page.wait_for_function("s => window.vwmNode.widgets.find(w => w.name === 'seed').value === s + 1", arg=seed)
    page.wait_for_function("s => Number(document.querySelector('.vwma-seed').value) === s + 1", arg=seed)
    # keep the take: the scene is locked and the reel is written down, so the next take changes nothing
    page.wait_for_timeout(500)
    page.locator(".vwma-top .vw-btn", has_text="Keep take").click()
    page.wait_for_function("""() => ['place', 'time', 'light'].every(f => document.querySelector(`.vwma .vw-tok[data-k='${f}']`)?.dataset.s === 'locked')""")
    page.wait_for_function("() => window.vwmNode.widgets.find(w => w.name === 'beats').value.startsWith('shot: ')")
    shown(page, "Your own beats", ".vwma-page")
    page.wait_for_timeout(500)
    kept = out(page)
    page.locator(".vwma-take .vw-btn", has_text="New take").click()
    page.wait_for_function("s => window.vwmNode.widgets.find(w => w.name === 'seed').value === s + 2", arg=seed)
    page.wait_for_timeout(700)
    assert out(page) == kept
    # hand it all back
    tok(page, "replan").click()  # the confirm is accepted by the fixture
    page.wait_for_function("() => window.vwmNode.widgets.find(w => w.name === 'beats').value === ''")
    shown(page, "planned by the web", ".vwma-page")
    page.locator(".vwma-top .vw-btn", has_text="Free all").click()
    page.wait_for_function("""() => ['place', 'time', 'light', 'mood'].every(f => document.querySelector(`.vwma .vw-tok[data-k='${f}']`)?.dataset.s === 'auto')""")
    assert widget(page, "place_text") == "" and widget(page, "place") == "(auto)"


def test_clip_seconds_ratio_megapixels(page):
    open_app(page)
    pick(page, "pace", item="steady")  # the scene of this take could ask for more or fewer shots; say it
    frames(page, 5)
    slide = "([n, v]) => { const r = document.querySelector(`.vwma input[type=range][data-n=${n}]`); r.value = v; r.dispatchEvent(new Event('input')); }"
    page.evaluate(slide, ["megapixels", 1])  # the top of the dial: H3's native size
    shown(page, "1344 × 768", ".vwma-meta")
    assert widget(page, "megapixels") == 1
    page.click(".vwma-ratio[data-v^='9:16']")
    shown(page, "768 × 1376", ".vwma-meta")
    assert widget(page, "aspect_ratio") == "9:16 (Portrait Widescreen)"
    assert page.locator(".vwma-ratio[aria-pressed=true]").get_attribute("data-v").startswith("9:16")
    # the frames of the storyboard take the clip's shape
    assert page.evaluate("() => { const r = document.querySelector('.vwma-frame .pic').getBoundingClientRect(); return r.height > r.width * 1.5; }")
    # fewer seconds, fewer shots: the reel is planned for the length
    page.evaluate(slide, ["seconds", 5])
    shown(page, "124 frames", ".vwma-meta")
    frames(page, 3)
    shown(page, "768 × 1376 · 5.2 s · 124 frames", ".vwm-size")  # the card on the node follows
    assert page.locator(".vwm-strip .f").count() == 3
    page.evaluate(slide, ["seconds", 15])
    frames(page, 7)
    page.click(".vwma-ratio[data-v^='16:9']")
    page.evaluate(slide, ["megapixels", 0.4])
    page.evaluate(slide, ["seconds", 10])
    shown(page, "864 × 480 · 10.1 s · 243 frames", ".vwm-size")
    frames(page, 5)


def test_cast_kind_hold_and_look(page):
    open_app(page)
    count = page.evaluate("() => window.app.graph.nodes.length")
    # what kind of thing Subject 1 is: the reel is worded for it, and a vehicle stays outdoors
    assert tok(page, "kind").inner_text() == "a person" and tok(page, "kind").get_attribute("data-s") == "auto"
    pick(page, "kind", item="a vehicle")
    shown(page, "sits parked at a slight angle")
    assert widget(page, "subject_kind") == "vehicle"
    page.wait_for_timeout(300)
    shot(page, "4-vehicle")
    pick(page, "kind", item="read it from the words")
    shown(page, "stands at ease")
    # an unusual build or posture is said in subject_definitions; the first use gives S1 its Subject node
    page.click(".vwma-pill[data-hold=build]")
    page.wait_for_function("c => window.app.graph.nodes.length === c + 1", arg=count)
    sub = "() => window.app.graph.nodes.find(n => n.type === 'VWMSubject')"
    assert page.evaluate(f"() => ({sub})().widgets.find(w => w.name === 'source').value") == "Picture 1"
    shown(page, "<Subject 1> is the main subject in <Picture 1>, with the exact build and proportions shown there.")
    shown(page, "<Subject 1> holds its build and proportions as <Picture 1> shows them, in every shot.")
    page.wait_for_selector(".vwma-hold input")
    page.fill(".vwma-hold input", "very long arms, a short torso")
    shown(page, "with the exact build and proportions shown there: very long arms, a short torso.")
    page.click(".vwma-pill[data-hold=posture]")
    shown(page, "with the exact build, proportions and posture shown there: very long arms, a short torso.")
    shown(page, "keeps its own posture")  # and the reel stops naming a posture
    assert "fully_preserved" in out(page) and "No notes" in page.locator(".vwma-tab[data-tab=warn]").inner_text()
    shot(page, "5-hold")
    page.click(".vwma-pill[data-hold=build]")
    page.click(".vwma-pill[data-hold=posture]")
    page.wait_for_function(f"() => ({sub})().widgets.find(w => w.name === 'hold').value === '(none)'")
    page.fill(".vwma-hold input", "")
    # the look, part by part: empty parts read "kept", words write a change
    page.locator(".vwma-who .vw-btn", has_text="Change the look").click()
    page.wait_for_selector(".vwma .vwms-look")
    assert page.evaluate(f"() => ({sub})().widgets.filter(w => w.name && w.name !== 'vwm_subject').every(w => w.hidden)")
    assert page.locator(".vwma .vwms-look input").first.get_attribute("placeholder") == "kept"
    page.locator(".vwma .vwms-look input").nth(1).fill("a yellow raincoat")  # outfit
    shown(page, "<Subject 1> is the main subject in <Picture 1>, now in a yellow raincoat.")
    shown(page, "now in a yellow raincoat", ".vwma .vwms-out")
    assert page.locator(".vwma .vwms-badge").inner_text() == "partially_preserved"
    shot(page, "6-look")
    page.locator(".vwma .vwms-x").nth(1).click()  # keeps the outfit as the picture shows it again
    page.wait_for_function(f"() => ({sub})().widgets.find(w => w.name === 'outfit').value === ''")
    # who, from the web's list; the sentence, the card in the app and the card on the node agree
    pick(page, "who1", "fox")
    shown(page, "<Subject 1> is the red fox in <Picture 1>.")
    page.wait_for_function("() => [...document.querySelectorAll('.vwms-who')].every(w => w.textContent === 'red fox')", timeout=10000)
    assert tok(page, "kind").inner_text() == "an animal"
    shown(page, "pauses in profile, alert")
    # how firmly the reference is kept, and where it is shown
    pick(page, "ret1", item="in part")
    page.wait_for_function(f"() => ({sub})().widgets.find(w => w.name === 'retention').value === 'partially_preserved'")
    pick(page, "ret1", item="whole")
    # a second subject and a reference: nodes of the chain, added and removed here
    page.locator(".vwma-tools .vw-btn", has_text="Subject 2").click()
    page.wait_for_selector(".vwma-who[data-n='2']")
    assert page.evaluate("() => window.app.graph.nodes.filter(n => n.type === 'VWMSubject').length") == 2
    page.locator(".vwma-who[data-n='2'] .vw-btn", has_text="Remove").click()
    page.wait_for_function("() => window.app.graph.nodes.filter(n => n.type === 'VWMSubject').length === 1")
    page.locator(".vwma-sec > div > .vwma-tools .vw-btn", has_text="Reference").click()
    page.wait_for_selector(".vwma-refs select")
    assert page.locator(".vwma-refs b").inner_text() == "Picture 1"
    page.locator(".vwma-refs .vw-btn").click()
    page.wait_for_function("() => !window.app.graph.nodes.some(n => n.type === 'VWMReference')")
    page.locator(".vwma-who .vw-btn", has_text="Hide the look").click()


def test_the_reel_and_its_shots(page):
    open_app(page)
    frames(page, 5)
    # another reel, another pace: planned for this subject and this length
    pick(page, "reel", item="portrait")
    shown(page, "A portrait at", ".vwma-page")
    page.wait_for_function("() => window.vwmNode.widgets.find(w => w.name === 'reel').value === 'portrait'")
    pick(page, "reel", item="showcase")
    frames(page, 5)
    pick(page, "pace", item="brisk")
    frames(page, 7)
    shown(page, "across 7 shots.")
    pick(page, "pace", item="take it from the scene")
    page.wait_for_function("() => window.vwmNode.widgets.find(w => w.name === 'pace').value === '(auto)'")
    pick(page, "pace", item="steady")
    frames(page, 5)
    # a frame selects its shot: its sentence, its beats, and its place in the prompt
    page.click(".vwma-frame[data-i='1']")
    page.wait_for_function("() => document.querySelector('.vwma-text .shot[aria-current=true]')?.dataset.i === '1'")
    assert page.locator(".vwma-sec h3", has_text="Shot 2").count() == 1
    assert "close-up" in tok(page, "framing1").inner_text() and tok(page, "framing1").get_attribute("data-s") == "auto"
    assert page.locator(".vwma-note", has_text="The web planned this reel").count() == 1
    page.locator(".vwma-frame").nth(1).scroll_into_view_if_needed()
    shot(page, "7-shot")
    # change it and the reel is yours: the plan is written into the beats, with your change
    pick(page, "framing1", "medium shot of S1")
    shown(page, "[Shot 2] At 00:02.000, the camera cuts to a medium shot of <Subject 1>.")
    assert "\ncut: medium shot of S1, " in widget(page, "beats")
    shown(page, "Your own beats: 5 shots.", ".vwma-page")
    assert tok(page, "framing1").get_attribute("data-s") == "locked"
    assert "medium" in page.locator(".vwma-frame[data-i='1'] .cap").inner_text()
    pick(page, "move1", item="tilt up")
    pick(page, "speed1", item="quickly")
    shown(page, "The camera quickly tilts up")
    # what happens in the shot: its own lines
    page.fill(".vwma-beats", "S1 waves at the camera")
    shown(page, "<Subject 1> waves at the camera.")
    # a new shot at the end: the web picks its framing and camera until you do
    page.locator(".vwma-out").click()
    page.click(".vwma-frame.add")
    frames(page, 6)
    shown(page, "[Shot 6] At 00:08.400, the camera cuts to a")
    shown(page, "across 6 shots.")
    assert widget(page, "beats").rstrip().endswith("\ncut")
    assert page.locator(".vwma-sec h3", has_text="Shot 6").count() == 1
    page.locator(".vwma-tools .vw-btn", has_text="Delete").click()
    frames(page, 5)
    # a cut is dragged along the ruler; its time is then written
    shown(page, "across 5 shots.")  # the result is in, so the ruler is not about to be drawn again
    page.wait_for_timeout(400)
    h, bar = page.evaluate("""() => ['.vwma-ruler .cutat[data-i="2"]', '.vwma-ruler .bar'].map(s => {
        const r = document.querySelector(s).getBoundingClientRect(); return {x: r.x, y: r.y, width: r.width, height: r.height}; })""")
    page.mouse.move(h["x"] + h["width"] / 2, h["y"] + h["height"] / 2)
    page.mouse.down()
    page.mouse.move(bar["x"] + bar["width"] * 0.5, h["y"] + h["height"] / 2, steps=4)
    page.mouse.up()
    shown(page, "[Shot 3] At 00:05.", ".vwma-out")
    assert "\ncut 2: " in widget(page, "beats") and "\ncut 5" in widget(page, "beats")
    # the cut's time by hand, and the shot moved earlier
    page.click(".vwma-frame[data-i='2']")
    page.fill(".vwma-at", "4.5")
    page.locator(".vwma-at").blur()
    shown(page, "[Shot 3] At 00:04.500")
    # the same beats as one text
    page.locator(".vwma-tools .vw-btn", has_text="All shots as text").click()
    assert page.locator(".vwma-beats[data-raw]").input_value() == widget(page, "beats")
    page.locator(".vwma-tools .vw-btn", has_text="Back to shots").click()
    frames(page, 5)
    # and back to a reel the web plans
    tok(page, "replan").click()
    page.wait_for_function("() => window.vwmNode.widgets.find(w => w.name === 'beats').value === ''")
    shown(page, "[Shot 2] At 00:02.000, the camera cuts to a close-up of <Subject 1>.")
    # a shot in the prompt selects it too
    page.click(".vwma-text .shot[data-i='3']")
    page.wait_for_function("() => document.querySelector('.vwma-frame[aria-pressed=true]')?.dataset.i === '3'")


def test_notes_esc_and_queue(page):
    open_app(page)
    page.locator(".vwma-tools .vw-btn", has_text="All shots as text").click()
    page.fill(".vwma-beats[data-raw]", "S1 does not move")
    page.wait_for_selector(".vwma-tab.warn")
    page.click(".vwma-tab.warn")
    shown(page, "negative prompt")
    shot(page, "8-notes")
    page.click(".vwma-tab[data-tab=why]")
    shown(page, "place: ")
    page.click(".vwma-tab[data-tab=prompt]")
    page.locator(".vwma-tools .vw-btn", has_text="Back to shots").click()
    page.locator(".vwma-out").click()
    page.keyboard.press("Escape")
    page.wait_for_function("() => !document.querySelector('.vwma')")
    shown(page, "note", ".vwm-warn")
    shot(page, "9-card-after")
    page.evaluate("() => window.app.queuePrompt(0)")
    for _ in range(100):
        if page.comfy.prompts:
            break
        page.wait_for_timeout(100)
    sent = next(v for v in page.comfy.prompts[-1]["prompt"].values() if v["class_type"] == "VWMPrompt")["inputs"]
    assert "light" in sent and "light_text" in sent and "vwm_card" not in sent and "length" not in sent
    assert sent["beats"] == "S1 does not move" and sent["seconds"] == 10 and sent["aspect_ratio"] == "16:9 (Widescreen)"
    assert sent["reel"] == "showcase" and sent["subject_kind"] == "(auto)" and sent["pace"] == "steady"
    sub = next(v for v in page.comfy.prompts[-1]["prompt"].values() if v["class_type"] == "VWMSubject")["inputs"]
    assert sub["noun"] == "red fox" and sub["source"] == "Picture 1" and sub["hold"] == "(none)" and "vwm_subject" not in sub
    # the note count on the card opens the app on its notes
    page.click(".vwm-warn")
    shown(page, "negative prompt")
    page.keyboard.press("Escape")
    page.wait_for_function("() => !document.querySelector('.vwma')")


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
    """The example as you would drag it in: the card shows the trailer of its chain without a run.
    (The stand-in has no models, so ComfyUI's own H3 and loader nodes show as missing here; ours must not.)"""
    pg = fresh(page, example("visual-word-magic_ref2va.json"))
    try:
        pg.wait_for_function("() => document.querySelector('.vwm-out')?.textContent.includes('across 5 shots')", timeout=20000)
        pg.keyboard.press("Escape")  # the missing-nodes dialog of the stand-in
        pg.evaluate("() => { const c = window.app.canvas; c.ds.scale = 0.62; c.ds.offset = [30, 70]; c.setDirty(true, true); }")
        pg.wait_for_timeout(400)
        shot(pg, "10-example")
        out = pg.evaluate("document.querySelector('.vwm-out').textContent")
        assert out.startswith("subject_definitions:\n<Subject 1> is the main subject in <Picture 1>.")
        assert "864 × 480 · 10.1 s · 243 frames" in pg.evaluate("document.querySelector('.vwm-size').textContent")
        assert pg.locator(".vwm-strip .f").count() == 5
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
        shot(pg, "11-app-mode")
        box = pg.locator(".vwm").bounding_box()
        assert box and box["width"] > 200 and box["x"] > 700  # the card sits in the app's controls, on the right
        pg.click(".vwm-edit")
        pg.wait_for_selector(".vwma .vwma-frame")
        assert pg.locator(".vwma-frame:not(.add)").count() == 5
        shot(pg, "12-app-over-app-mode")
    finally:
        pg.close()
