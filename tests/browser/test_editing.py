"""Real mouse selections and edits inside the ComfyUI workspace."""
from .test_panel_real import open_app, page, pick, shot, shown, tok, widget  # noqa: F401


def test_select_shot(page):
    open_app(page)
    target = page.locator(".vwma-text .shot").nth(1)
    target.scroll_into_view_if_needed()
    x, y = target.locator("b").evaluate("e=>{const r=e.getBoundingClientRect();return [r.x+1,r.y+r.height/2]}")
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 62, y, steps=12)
    assert "Shot" in page.evaluate("String(window.getSelection())")
    page.mouse.up()
    assert "Shot" in page.evaluate("String(window.getSelection())")


def test_edit_custom_words(page):
    open_app(page)
    pick(page, "place", "a submerged theatre")
    shown(page, "submerged theatre")
    tok(page, "place").click()
    field = page.locator(".vwm-pop input")
    assert field.input_value() == "a submerged theatre"
    page.get_by_role("button", name="Edit wording").click(timeout=2000)
    assert field.evaluate("e => e.selectionStart === e.value.length")
    field.press_sequentially(" at low tide")
    field.press("Enter")
    assert widget(page, "place_text") == "a submerged theatre at low tide"
    shown(page, "submerged theatre at low tide")
    tok(page, "place").click()
    field.fill("not applied")
    field.press("Escape")
    assert widget(page, "place_text") == "a submerged theatre at low tide"


def test_laptop_workspace(page):
    open_app(page)
    page.set_viewport_size({"width": 1280, "height": 800})
    box = page.locator(".vwma-beats").bounding_box()
    assert box["y"] + box["height"] <= 800
    assert page.locator(".vwma-desk").bounding_box()["width"] >= 600
    shot(page, "workspace")
