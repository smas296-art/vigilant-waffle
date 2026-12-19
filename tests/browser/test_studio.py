"""Studio interactions in the real frontend."""
from .test_panel_real import open_app, page, shot, shown, widget  # noqa: F401


def test_studio_layout(page):
    open_app(page)
    assert page.get_by_role("button", name="Simple", exact=True).is_visible()
    page.get_by_role("button", name="Simple", exact=True).click()
    assert not page.locator(".vwma-more").is_visible()
    page.get_by_role("button", name="Advanced", exact=True).click()
    assert page.locator(".vwma-more").is_visible()
    assert page.locator(".vwma-setting [data-k=place]").count() == 1
    assert page.locator(".vwma-screen .landscape").count() == 1
    assert page.locator(".vwma-strip .landscape").count() == 5
    page.evaluate("document.documentElement.dataset.vwmTheme = 'light'")
    page.wait_for_function("""() => {
        const b = document.querySelector('.vwma-beat-tools button');
        return getComputedStyle(b).backgroundColor === 'rgb(250, 249, 245)';
    }""", timeout=3000)
    # one palette for every view: nothing under the app redefines the shared tokens, and the frames follow the scene
    assert page.evaluate("""() => [...document.querySelectorAll('.vwma, .vwma *')].every((e) =>
        getComputedStyle(e).getPropertyValue('--vw-web') === getComputedStyle(document.documentElement).getPropertyValue('--vw-web'))""")
    assert page.locator(".vwma-strip svg.vw-plate[data-sky]").count() == 5
    shot(page, "studio-light")
    page.evaluate("document.documentElement.dataset.vwmTheme = 'dark'")
    output = page.locator(".vwma-out")
    width = output.bounding_box()["width"]
    page.get_by_role("separator", name="Prompt width").press("ArrowLeft")
    assert output.bounding_box()["width"] > width
    for w in (1280, 820, 390):
        page.set_viewport_size({"width": w, "height": 800})
        assert page.locator(".vwma").evaluate("e => [e, ...e.querySelectorAll('.vwma-main,.vwma-top,.vwma-page')].every(x => x.scrollWidth <= x.clientWidth)")
        shot(page, f"studio-{w}")
    page.set_viewport_size({"width": 1600, "height": 1100})


def test_selected_motion(page):
    open_app(page)
    view = page.locator(".vwma-monitor")
    assert view.is_visible()
    page.click(".vwma-frame[data-i='1']")
    assert "Shot 2" in view.inner_text()
    assert view.locator("svg").first.evaluate("s => s.getAnimations().length")
    view.get_by_text("Pause").click()
    assert view.locator("svg").first.evaluate("s => s.getAnimations()[0].playState") == "paused"
    view.get_by_text("Fullscreen").click()
    assert view.bounding_box()["width"] == page.viewport_size["width"]
    page.keyboard.press("Escape")
    assert view.is_visible() and view.bounding_box()["width"] < page.viewport_size["width"]
    shot(page, "studio-motion")


def test_drag_shot(page):
    open_app(page)
    frames = page.locator(".vwma-frame[data-i]")
    assert frames.first.get_attribute("draggable") == "true"
    captions = frames.locator(".cap").all_inner_texts()
    frames.first.drag_to(frames.nth(2))
    shown(page, "Your own beats", ".vwma-page")
    assert frames.locator(".cap").all_inner_texts()[:3] == captions[1:3] + captions[:1]
    assert frames.nth(2).get_attribute("aria-pressed") == "true"
    assert widget(page, "beats").startswith("shot: close-up")


def test_reference_thumbnail(page):
    open_app(page)
    page.evaluate("""() => {
        const n = window.vwmNode;
        const source = LiteGraph.createNode('VWMReference');
        n.graph.add(source);
        source.addOutput('image', 'IMAGE');
        n.addInput('ref_image_0', 'IMAGE');
        source.connect(source.outputs.length - 1, n, n.inputs.length - 1);
        const image = new Image();
        image.src = 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12"/>';
        source.imgs = [image];
    }""")
    page.locator(".vwma-tools .vw-btn", has_text="Reference").click()
    page.wait_for_selector(".vwma-refs select")
    assert page.locator(".vwma-refs img").is_visible()
    page.wait_for_function("document.querySelector('.vwma-refs img')?.naturalWidth === 12")
    page.get_by_role("button", name="View reference", exact=True).click(timeout=3000)
    assert page.locator(".vwma-stage img").is_visible()
    page.get_by_role("button", name="View storyboard", exact=True).click()
    assert page.locator(".vwma-screen").is_visible()
