"""Take Lab in the shipped frontend. No render or model required."""
import pytest
pytest.importorskip("playwright.sync_api")
from .test_panel_real import open_app, page, shot, widget  # noqa: F401


def test_history(page):
    open_app(page)
    seed = widget(page, "seed")
    page.locator(".vwma-take").get_by_text("New take").click()
    assert widget(page, "seed") == seed + 1
    assert page.locator(".vwl-undo").count() == 1
    page.click(".vwl-undo", timeout=3000)
    assert widget(page, "seed") == seed
    page.click(".vwl-redo")
    assert widget(page, "seed") == seed + 1

def test_compare_without_mutating_then_apply(page):
    open_app(page)
    seed = widget(page, "seed")
    assert page.locator(".vwl-open").count() == 1
    page.click(".vwl-open")
    page.locator(".vwl-locks button").first.click(timeout=4000)
    page.locator('.vwl-fields button', has_text='place').first.click(timeout=3000)
    page.click(".vwl-roll")
    page.wait_for_selector(".vwl-card", timeout=6000)
    assert page.locator(".vwl-card").count() == 4
    assert len(set(page.locator(".vwl-card b").all_text_contents())) == 4
    assert widget(page, "seed") == seed
    assert not widget(page, "beats")
    card = page.locator(".vwl-card").first
    assert card.locator(".vwl-mix").first.is_disabled()
    assert page.locator(".vwl-card mark").count()
    shot(page, "take-lab")
    expected = card.locator("pre").text_content()
    card.locator(".vwl-save").click()
    card.locator(".vwl-use").click()
    page.wait_for_function("t => document.querySelector('.vwm-out').textContent.trim() === t.trim()", arg=expected, timeout=4000)
    page.click(".vwl-undo")
    assert widget(page, "seed") == seed
    assert not widget(page, "beats")
    page.click(".vwl-open")
    page.wait_for_selector(".vwl-solo", timeout=4000)
    page.click(".vwl-saved")
    assert page.locator(".vwl-card pre").text_content() == expected
    page.keyboard.press("Escape")
    assert page.locator(".vwma").is_visible()

def test_single_shot_shuffle(page):
    open_app(page)
    seed = widget(page, "seed")
    page.click(".vwl-open")
    page.wait_for_selector(".vwl-solo", timeout=4000)
    page.click(".vwl-solo", timeout=4000)
    page.wait_for_selector(".vwl-card", timeout=6000)
    card = page.locator(".vwl-card").first
    assert card.locator(".vwl-mix:enabled").count() == 1
    card.locator(".vwl-mix:enabled").click()
    page.click(".vwl-finish")
    assert widget(page, "seed") == seed
    assert widget(page, "beats")
    page.click(".vwl-undo")
    assert not widget(page, "beats")
