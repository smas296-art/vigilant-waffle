"""The builder page in stand-alone and embedded mode. Needs Playwright:  python tests/browser/test_embed.py"""
import hashlib
import json
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from serve import serve  # noqa: E402

# last.plain of the worked example in docs/index.html before embedded mode existed (commit 8d070df)
STANDALONE_SHA = "59b9a76ae6deeda0b2fcff242a6c8bb7d7560291d47316f1dbb03eb0267af8f1"
STATE = {"v": 1, "ui": {"mode": "t2va", "len": 124, "lenMode": "preset", "shots": 1},
         "vals": {"s1_weather": "in thick fog"}, "vary": []}


def wait_msg(page, kind, n=1, timeout=5000):
    page.wait_for_function(f"window.msgs.filter(m=>m.type==={json.dumps(kind)}).length>={n}", timeout=timeout)
    return page.evaluate(f"window.msgs.filter(m=>m.type==={json.dumps(kind)})[{n - 1}]")


def open_embedded(page, base, init):
    page.goto(base + "/tests/browser/harness_embed.html")
    page.evaluate("openBuilder()")
    wait_msg(page, "h3pb:ready")
    page.evaluate(f"sendInit({json.dumps(init)})")
    frame = page.frame_locator("#f")
    frame.locator("#bSave").wait_for(state="visible")
    fr = next(f for f in page.frames if "builder.html" in f.url)
    fr.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    return frame, fr


def test_standalone_unchanged(page, base):
    page.goto(base + "/docs/index.html")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    assert hashlib.sha256(page.evaluate("last.plain").encode()).hexdigest() == STANDALONE_SHA
    assert page.is_visible("#bBatch") and page.is_visible("#bHist")
    assert not page.is_visible("#bSave")


def test_embedded_handshake_and_save(page, base):
    frame, fr = open_embedded(page, base, {"state": STATE, "embeddings": []})
    assert not frame.locator("#bBatch").is_visible() and not frame.locator("#bHist").is_visible()
    frame.locator("#bSave").click()
    st = wait_msg(page, "h3pb:save")["state"]
    assert st["v"] == 1 and st["vals"]["s1_weather"] == "in thick fog", st["vals"].get("s1_weather")
    assert st["summary"].startswith("t2va · 5.17s · 1 shot(s)"), st["summary"]
    assert isinstance(st["warnings"], int) and st["preview"] == fr.evaluate("last.plain")[:240]


def test_vary_toggles_saved(page, base):
    frame, fr = open_embedded(page, base, {"state": STATE, "embeddings": []})
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#f_s1_weather .lock").click()
    before = fr.evaluate("getState().vals")
    changed = set()
    for _ in range(8):
        frame.locator("#shuf").click()
        after = fr.evaluate("getState().vals")
        changed |= {k for k in after if after[k] != before[k]}
    assert changed == {"s1_weather"}, changed
    assert "Preview a run" in frame.locator("#shuf").inner_text()
    frame.locator("#bSave").click()
    assert wait_msg(page, "h3pb:save")["state"]["vary"] == ["s1_weather"]


def test_cancel_asks_only_when_changed(page, base):
    frame, fr = open_embedded(page, base, {"state": STATE, "embeddings": []})
    dialogs = []
    page.on("dialog", lambda d: (dialogs.append(d.message), d.accept()))
    frame.locator("h1").click()
    page.keyboard.press("Escape")
    wait_msg(page, "h3pb:cancel")
    assert dialogs == []
    fr.evaluate("document.getElementById('s1_weather').value='in light rain';render()")
    frame.locator("h1").click()
    page.keyboard.press("Escape")
    wait_msg(page, "h3pb:cancel", 2)
    assert dialogs == ["Discard your changes?"], dialogs
    page.evaluate("send({type:'h3pb:requestClose'})")
    wait_msg(page, "h3pb:cancel", 3)


def test_stale_values_are_reported(page, base):
    st = dict(STATE, vals={"s1_weather": "in acid rain"})
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    assert "s1_weather" in frame.locator("#warns").inner_text()
    assert "not in config" in fr.evaluate("document.getElementById('s1_weather').selectedOptions[0].textContent")
    frame.locator("#bSave").click()
    assert wait_msg(page, "h3pb:save")["state"]["vals"]["s1_weather"] == "in acid rain"


def test_embeddings_suggested(page, base):
    frame, fr = open_embedded(page, base, {"state": STATE, "embeddings": ["film_grain"]})
    assert fr.evaluate("document.getElementById('emb').getAttribute('list')") == "embList"
    assert fr.evaluate("[...document.querySelectorAll('#embList option')].map(o=>o.value)") == ["film_grain"]


def test_wrong_shape_state_still_opens(page, base):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    bad = {"v": 1, "ui": {"mode": "zzz", "len": "abc", "shots": "two"}, "vals": {"s1_weather": "in thick fog"}, "vary": "abc"}
    frame, fr = open_embedded(page, base, {"state": bad, "embeddings": []})
    assert errors == [], errors
    assert fr.evaluate("document.getElementById('s1_weather').value") == "in thick fog"
    assert fr.evaluate("[ui.mode, ui.len, ui.shots]") == ["t2va", 124, 1]
    frame.locator("#bSave").click()
    st = wait_msg(page, "h3pb:save")["state"]
    assert st["vary"] == [] and st["ui"]["mode"] == "t2va"
    # a list where an object belongs: start from the worked example instead of a blank editor
    frame2, fr2 = open_embedded(page, base, {"state": {"vals": [1], "ui": [2], "vary": {}}, "embeddings": []})
    assert "woman" in fr2.evaluate("document.getElementById('subj1_identity').value")
    assert errors == [], errors


if __name__ == "__main__":
    n, errors = 0, []
    with serve() as base, sync_playwright() as p:
        browser = p.chromium.launch()
        for name, fn in list(globals().items()):
            if name.startswith("test_") and callable(fn):
                page = browser.new_page(viewport={"width": 1340, "height": 920})
                page.on("pageerror", lambda e: errors.append(str(e)))
                fn(page, base)
                page.close()
                n += 1
                print("ok ", name)
        browser.close()
    assert not errors, errors
    print(f"\n{n} tests passed")
