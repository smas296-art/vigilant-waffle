"""Director view: a reference-based timing study, never a render."""
import os
from pathlib import Path
from base64 import b64encode
from .test_panel_real import page, shot, widget  # noqa: F401


def test_director(page):
    page.click(".vwm-edit")
    page.wait_for_selector(".vwma-frame")
    assert page.locator(".vwma.director").count() == 1
    assert page.locator(".vwma-beats").is_visible()
    assert not page.locator(".vwma-out").is_visible()
    shot(page, "no-source")
    page.click(".vd-play")
    page.wait_for_selector('.vwma-frame[data-i="1"][aria-pressed=true]', timeout=6000)
    page.click(".vd-play")
    assert not widget(page, "beats")
    page.locator(".vd-seek").press("End")
    assert page.locator('.vwma-frame[data-i="4"]').get_attribute("aria-pressed") == "true"
    assert page.locator(".vd-camera").count() == 1
    page.locator(".vd-seek").press("Home")
    page.get_by_role("button", name="Script", exact=True).click()
    assert page.locator(".vwma-out").is_visible()
    page.get_by_role("button", name="Setup", exact=True).click()
    assert page.locator(".vwma-setting").first.is_visible()
    page.get_by_role("button", name="Shot", exact=True).click()
    page.click('.vwma-frame[data-i="0"]')
    page.keyboard.press("Escape")


def test_source(page):
    src = 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="80" height="45"/>'
    if os.getenv("VWM_DEMO_PNG"):
        src = "data:image/png;base64," + b64encode(Path(os.environ["VWM_DEMO_PNG"]).read_bytes()).decode()
    page.evaluate("""url => {
        const n = window.vwmNode, source = LiteGraph.createNode('VWMReference');
        n.graph.add(source);
        source.addOutput('image', 'IMAGE');
        n.addInput('ref_image_0', 'IMAGE');
        source.connect(source.outputs.length - 1, n, n.inputs.length - 1);
        const image = new Image(); image.src = url; source.imgs = [image];
    }""", src)
    page.click(".vwm-edit")
    page.wait_for_selector(".vd-plate", timeout=4000)
    assert page.locator(".vwma-strip .vd-photo").count() == 5
    for w, h in [(1600, 1000), (1280, 800), (390, 820)]:
        page.set_viewport_size({"width": w, "height": h})
        page.wait_for_function("document.querySelector('.vd-plate').naturalWidth > 0")
        assert page.locator(".vwma-main").evaluate("e => e.scrollWidth <= e.clientWidth")
        if w > 1000:
            box = page.locator(".vwma-beats").bounding_box()
            assert box["y"] + box["height"] <= h
        shot(page, f"director-{w}")
    page.set_viewport_size({"width": 1280, "height": 800})
    page.click('.vwma-frame[data-i="1"]')
    assert page.locator(".vd-plate").evaluate("e => +e.style.getPropertyValue('--crop') > 1")
    shot(page, "director-close")
    page.get_by_role("button", name="Presets", exact=True).click(timeout=2000)
    page.wait_for_selector(".vp-card:nth-child(4) .vp-apply", timeout=4000)
    assert page.locator(".vp-card").count() == 4
    assert widget(page, "reel") == "trailer" and not widget(page, "beats")
    page.get_by_role("button", name="Play all").click()
    page.wait_for_function("document.querySelector('.vp-label').innerText.startsWith('2 /')", timeout=5000)
    page.get_by_role("button", name="Stop", exact=True).click()
    shot(page, "cinema-presets")
    page.locator(".vp-card", has_text="Pursuit").locator(".vp-apply").click()
    page.wait_for_function("document.querySelector('.vd-reel .vwma-say').innerText.includes('Pursuit')", timeout=3000)
    assert widget(page, "reel") == "pursuit"
    page.click(".vwl-undo")
    page.wait_for_function("document.querySelector('.vd-reel .vwma-say').innerText.includes('Trailer')", timeout=3000)
    page.click('.vwma-frame[data-i="1"]')
    before = page.locator(".vd-plate").evaluate("e => e.style.translate")
    page.locator(".vd-seek").fill("3.5")
    assert page.locator(".vd-plate").evaluate("e => e.style.translate") != before
    page.get_by_role("button", name="Advanced", exact=True).click()
    assert not page.locator(".vd-plate").count()
