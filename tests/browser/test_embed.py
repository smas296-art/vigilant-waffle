"""The builder page in stand-alone and embedded mode. Needs Playwright:  python tests/browser/test_embed.py"""
import hashlib
import json
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from serve import serve  # noqa: E402

# last.plain of the worked example in docs/index.html. The page composes wording 2 since the redesign's Task 2:
# the three fields are separated by blank lines. With single newlines it is still the text from before embedded
# mode existed (commit 8d070df), which test_standalone_unchanged checks through OLD_STANDALONE_SHA.
STANDALONE_SHA = "389c362a4643daa3cead3a589fa4788cd55ee6d54196619e767b779928efee06"
OLD_STANDALONE_SHA = "59b9a76ae6deeda0b2fcff242a6c8bb7d7560291d47316f1dbb03eb0267af8f1"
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
    assert hashlib.sha256(page.evaluate("last.plain").replace("\n\n", "\n").encode()).hexdigest() == OLD_STANDALONE_SHA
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


REF = {"v": 1, "ui": {"mode": "ref2va", "len": 124, "lenMode": "preset", "shots": 1}, "vary": [],
       "vals": {"subj1_identity": "human \u00b7 woman", "subj1_source": "Picture 1", "pic1_role": "subject definition"}}


def card_text(fr, sel):
    return fr.evaluate(f"(()=>{{const e=document.querySelector({json.dumps(sel)});return e&&!e.closest('[hidden]')?e.innerText:null}})()")


def test_references_counts_and_sockets(page, base):
    frame, fr = open_embedded(page, base, {"state": REF, "embeddings": []})
    fr.evaluate("setRefCount('pics',3);setRefCount('videos',1);setRefCount('audios',1);"
                "$('video1_soundtrack').value='reference';render()")
    assert "<Picture 3>" in card_text(fr, "#picCard3") and "ref_image_2" in card_text(fr, "#picCard3")
    v = card_text(fr, "#vidRow1")
    assert "<Video 1>" in v and "ref_video_0" in v and "ref_video_audio_0" in v and "<Audio 1>" in v, v
    a = card_text(fr, "#audRow1")
    assert "<Audio 2>" in a and "ref_audio_0" in a, a
    assert card_text(fr, "#picCard4") is None and card_text(fr, "#vidRow2") is None


def test_labels_follow_node_numbering(page, base):
    frame, fr = open_embedded(page, base, {"state": REF, "embeddings": []})
    fr.evaluate("setRefCount('videos',1);setRefCount('audios',1);render()")
    assert "<Audio 1>" in card_text(fr, "#audRow1")
    fr.evaluate("$('video1_soundtrack').value='fully_copy';render()")
    assert "<Audio 2>" in card_text(fr, "#audRow1") and "<Audio 1>" in card_text(fr, "#vidRow1")


def test_lowering_count_unuses_slots(page, base):
    frame, fr = open_embedded(page, base, {"state": REF, "embeddings": []})
    fr.evaluate("setRefCount('pics',3);$('subj1_source').value='Picture 3';render()")
    assert fr.evaluate("$('pic3_role').value") != "(unused)"
    fr.evaluate("setRefCount('pics',1);render()")
    assert fr.evaluate("[$('pic2_role').value,$('pic3_role').value]") == ["(unused)", "(unused)"]
    assert 'comes from <Picture 3>, but that picture\'s role is still "unused"' in frame.locator("#warns").inner_text()


def test_old_state_opens_unchanged(page, base):
    import importlib
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from _load import load_core, load_package, PKG
    core = load_core(); load_package()
    UI = importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI
    old = {"v": 1, "ui": {"mode": "ref2va", "len": 124, "lenMode": "preset", "shots": 1}, "vary": [],
           "vals": {"subj1_identity": "human \u00b7 woman", "subj1_source": "Picture 2", "pic1_role": "frame anchor",
                    "pic2_role": "reference sheet (multi-panel)", "video1_role": "editing source", "audio1_role": "reference",
                    "s1_anchor": "Picture 1"}}
    frame, fr = open_embedded(page, base, {"state": old, "embeddings": []})
    assert fr.evaluate("[refCount('pics'),refCount('videos'),refCount('audios')]") == [2, 1, 1]
    frame.locator("#bSave").click()
    st = wait_msg(page, "h3pb:save")["state"]
    assert UI().run(json.dumps(st), 0, core.PICK_MODES[0], core.CHECKS[0])[0] == fr.evaluate("last.plain")
    # the editor shows the new wording of an old state; the old node keeps its old text only until it is saved
    assert UI().run(json.dumps(dict(old, wording=2)), 0, core.PICK_MODES[0], core.CHECKS[0])[0] == fr.evaluate("last.plain")


def test_sources_list_all_slots(page, base):
    frame, fr = open_embedded(page, base, {"state": REF, "embeddings": []})
    assert fr.evaluate("$('subj1_source').options.length") == 13  # (none), Picture 1-9, Video 1-3
    assert fr.evaluate("$('s1_anchor').options.length") == 10
    assert fr.evaluate("[$('cnt_pics').options.length,$('cnt_videos').options.length,$('cnt_audios').options.length]") == [10, 4, 4]
    assert fr.evaluate("[!!$('pic10_role'),!!$('video4_role'),!!$('audio4_role')]") == [False, False, False]
    assert fr.evaluate("'cnt_pics' in getState().vals") is False


NEW_KEYS = ("pic5_role","pic6_role","pic7_role","pic8_role","pic9_role","video2_role","video3_role",
       "video1_soundtrack","video2_soundtrack","video3_soundtrack","audio3_role")


def test_old_preset_reproduces_its_prompt(page, base):
    """A preset or history entry saved before this branch has none of the new reference fields. Loading it must
    give its own prompt, not keep whatever the session had in those fields."""
    import importlib
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from _load import load_core, load_package, PKG
    core = load_core(); load_package()
    UI = importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI
    page.goto(base + "/docs/index.html")
    page.wait_for_function("typeof last==='object'&&last.plain")
    old = page.evaluate("""(newKeys)=>{const s=getState();for(const k of newKeys)delete s.vals[k];
      s.ui.mode='ref2va';s.vals.subj1_source='Picture 1';s.vals.pic1_role='subject definition';s.locks=[];return s}""", list(NEW_KEYS))
    page.evaluate("""()=>{setMode('ref2va');setRefCount('pics',6);$('pic6_role').value='style reference';
      setRefCount('videos',2);$('video2_soundtrack').value='fully_copy';render()}""")
    assert "<Picture 6>" in page.evaluate("last.plain")
    page.evaluate("s=>setState(s)", old)
    want = UI().run(json.dumps({"v": 1, "wording": 2, "ui": old["ui"], "vals": old["vals"], "vary": []}), 0, core.PICK_MODES[0], core.CHECKS[0])[0]
    assert page.evaluate("last.plain") == want
    assert page.evaluate("[refCount('pics'),refCount('videos'),refCount('audios')]") == [1, 0, 0]


def test_undo_and_reset_restore_counts(page, base):
    frame, fr = open_embedded(page, base, {"state": REF, "embeddings": []})
    assert fr.evaluate("refCount('videos')") == 0
    fr.evaluate("setRefCount('videos',2);render()")
    fr.wait_for_function("hi>0")  # the change reached the undo history
    fr.evaluate("undo()")
    assert fr.evaluate("[refCount('videos'),$('video1_role').value]") == [0, "(unused)"]
    fr.evaluate("setRefCount('pics',3);render()")
    fr.wait_for_function("hi>0")
    frame.locator("#reset").click()
    assert fr.evaluate("refCount('pics')") == 1


def test_inactive_shot_anchor_opens_no_cards(page, base):
    st = json.loads(json.dumps(REF))
    st["vals"]["s3_anchor"] = "Picture 6"  # shots = 1, so shot 3 isn't used and the node ignores its anchor
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    assert fr.evaluate("refCount('pics')") == 1


POSITION_OPTS = ["(none)", "on the left", "on the right", "in the center", "in the foreground", "in the background"]


def opts(fr, sid):
    return fr.evaluate(f"[...$({json.dumps(sid)}).options].map(o=>o.value)")


def test_subject_card_has_position_and_voice(page, base):
    frame, fr = open_embedded(page, base, {"state": REF, "embeddings": []})
    assert opts(fr, "subj1_position") == POSITION_OPTS
    voices = opts(fr, "subj2_voice")
    assert voices[0] == "(none)" and "casual young male" in voices


def test_shot_has_target_per_subject(page, base):
    frame, fr = open_embedded(page, base, {"state": REF, "embeddings": []})
    assert opts(fr, "s1_subj3_target") == ["(auto)", "Subject 1", "Subject 2", "Subject 3"]


def test_multi_subject_warnings_show(page, base):
    frame, fr = open_embedded(page, base, {"state": REF, "embeddings": []})
    fr.evaluate("setMode('i2va');$('subj2_identity').value='human \u00b7 woman';filterSubj(2);"
                "$('subj2_source').value='Picture 1';render()")
    assert "can't tell them apart" in frame.locator("#warns").inner_text()
    fr.evaluate("$('subj1_position').value='on the left';$('subj2_position').value='on the right';$('subj3_identity').value='human \u00b7 child';filterSubj(3);"
                "$('s1_subj1_action').value=[...$('s1_subj1_action').options].find(o=>o.value.includes('hands an object')).value;"
                "render()")
    w = frame.locator("#warns").inner_text()
    assert "can't tell them apart" not in w and "Pick who it's toward." in w, w


def test_multi_subject_notes_match_the_node(page, base):
    """An old i2va state with two people and no new keys: the editor shows the same new notes as the node."""
    import importlib
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from _load import load_core, load_package, PKG
    core = load_core(); load_package()
    UI = importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI
    old = {"v": 1, "ui": {"mode": "i2va", "len": 124, "lenMode": "preset", "shots": 1}, "vary": [],
           "vals": {"subj1_identity": "human \u00b7 woman", "subj1_source": "Picture 2", "subj2_identity": "human \u00b7 woman",
                    "s1_spk": "S2", "s1_line": "Over here."}}
    frame, fr = open_embedded(page, base, {"state": old, "embeddings": []})
    out = UI().run(json.dumps(dict(old, wording=2)), 0, core.PICK_MODES[0], core.CHECKS[0])
    assert out[0] == fr.evaluate("last.plain")
    assert out[0] != UI().run(json.dumps(old), 0, core.PICK_MODES[0], core.CHECKS[0])[0]  # i2va: the layout differs
    w = frame.locator("#warns").inner_text()
    for part in ("has no source, so it's written as someone new", "stay tied to <Picture 1>"):
        assert part in w and part in out[6], (part, w, out[6])
    fr.evaluate("$('subj1_position').value='on the left';render()")
    assert "only one has a position" in frame.locator("#warns").inner_text()


def test_source_is_live_in_image_modes(page, base):
    frame, fr = open_embedded(page, base, {"state": REF, "embeddings": []})
    dim = "[$('f_subj2_source').classList.contains('dim'),$('f_subj2_retention').classList.contains('dim')]"
    fr.evaluate("setMode('i2va');render()")
    assert fr.evaluate(dim) == [False, True]  # source ties a subject to the picture; retention is Full reference only
    fr.evaluate("setMode('t2va');render()")
    assert fr.evaluate(dim) == [True, True]


def test_old_state_gets_new_defaults(page, base):
    import importlib
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from _load import load_core, load_package, PKG
    core = load_core(); load_package()
    UI = importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI
    frame, fr = open_embedded(page, base, {"state": REF, "embeddings": []})
    assert fr.evaluate("[$('subj1_position').value,$('subj1_voice').value,$('s1_subj1_target').value]") == \
        ["(none)", "(none)", "(auto)"]
    assert UI().run(json.dumps(dict(REF, wording=2)), 0, core.PICK_MODES[0], core.CHECKS[0])[0] == fr.evaluate("last.plain")


OLD_NOTE = ("Saved with the earlier wording. Save to node switches this node to the new format; "
            "Cancel leaves it as it is.")
NOTE_SHOWN = "(()=>{const e=document.getElementById('oldNote');return !!e&&!e.hidden&&e.getClientRects().length>0})()"


def test_save_writes_wording_2(page, base):
    for init in (STATE, dict(STATE, wording=1), dict(STATE, wording=2), dict(STATE, wording=5), {}):
        frame, fr = open_embedded(page, base, {"state": init, "embeddings": []})
        assert fr.evaluate("stateForSave().wording") == 2
        frame.locator("#bSave").click()
        st = wait_msg(page, "h3pb:save")["state"]
        assert st["wording"] == 2 and st["v"] == 1, (init.get("wording"), st.get("wording"), st.get("v"))
        assert list(st)[:5] == ["v", "wording", "ui", "vals", "vary"], list(st)


def test_old_state_shows_upgrade_note(page, base):
    frame, fr = open_embedded(page, base, {"state": STATE, "embeddings": []})
    assert fr.evaluate(NOTE_SHOWN) is True
    assert frame.locator("#oldNote").inner_text().strip() == OLD_NOTE
    assert fr.evaluate("document.getElementById('oldNote').classList.contains('note')")
    # above the tabs
    assert fr.evaluate("!!(document.getElementById('oldNote').compareDocumentPosition(document.getElementById('tabs'))"
                       "&Node.DOCUMENT_POSITION_FOLLOWING)")
    frame.locator("#bSave").click()  # saved: the node now has the new format, so the note has nothing left to say
    wait_msg(page, "h3pb:save")
    assert fr.evaluate(NOTE_SHOWN) is False
    for old in (dict(STATE, wording=1), dict(STATE, wording="x"), dict(STATE, wording=None), dict(STATE, wording=[2])):
        frame, fr = open_embedded(page, base, {"state": old, "embeddings": []})
        assert fr.evaluate(NOTE_SHOWN) is True, old["wording"]
    # nothing to upgrade: saved by this editor, by a newer one, or a node that was never set up
    for new in (dict(STATE, wording=2), dict(STATE, wording="2"), dict(STATE, wording=3), {}, {"v": 1, "vals": {}}, None):
        frame, fr = open_embedded(page, base, {"state": new, "embeddings": []})
        assert fr.evaluate(NOTE_SHOWN) is False, new
    page.goto(base + "/docs/index.html")  # the stand-alone page edits no node
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    assert page.evaluate(NOTE_SHOWN) is False


def test_cancel_on_old_state_does_not_ask(page, base):
    frame, fr = open_embedded(page, base, {"state": STATE, "embeddings": []})
    dialogs = []
    page.on("dialog", lambda d: (dialogs.append(d.message), d.accept()))
    assert fr.evaluate(NOTE_SHOWN) is True  # it is an old state, and the editor has upgraded it in memory
    assert fr.evaluate("JSON.parse(LOADED).wording") == 2
    frame.locator("h1").click()
    page.keyboard.press("Escape")
    wait_msg(page, "h3pb:cancel")
    assert dialogs == [], dialogs
    assert page.evaluate("window.msgs.filter(m=>m.type==='h3pb:save').length") == 0  # Cancel leaves the node as it is
    fr.evaluate("document.getElementById('s1_weather').value='in light rain';render()")
    frame.locator("h1").click()
    page.keyboard.press("Escape")
    wait_msg(page, "h3pb:cancel", 2)
    assert dialogs == ["Discard your changes?"], dialogs


def node_run(state, level=0):
    import importlib
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from _load import load_core, load_package, PKG
    core = load_core(); load_package()
    UI = importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI
    return UI().run(json.dumps(state), 0, core.PICK_MODES[0], core.CHECKS[level])


TALK = {"v": 1, "wording": 2, "ui": {"mode": "fl2va", "len": 243, "lenMode": "preset", "shots": 2}, "vary": [],
        "vals": {"subj1_identity": "human \u00b7 woman", "subj2_identity": "human \u00b7 man", "s1_spk": "S1",
                 "s1_line": "Over here.", "s2_cut": "4.0", "s1_subj1_action": "", "s1_subj2_action": ""}}


def talk(mode="fl2va", **vals):
    s = json.loads(json.dumps(TALK))
    s["ui"]["mode"] = mode
    s["vals"].update(vals)
    return s


def test_dollar_signs_survive(page, base):
    """Typed text never goes through a String.replace replacement string, where $& $1 $' $` mean something."""
    line, lang = "It costs $& and $1, or $$ and $` {lang} {line}.", "$'"
    frame, fr = open_embedded(page, base, {"state": talk("i2va", s1_line=line, s1_lang=lang), "embeddings": []})
    plain = fr.evaluate("last.plain")
    assert f"<d>[{lang}] {line}</d>" in plain, plain
    assert plain == node_run(talk("i2va", s1_line=line, s1_lang=lang))[0]
    frame.locator("#bSave").click()
    assert node_run(wait_msg(page, "h3pb:save")["state"])[0] == plain
    # the same for a name put into an action, and for templates from the options file
    odd = {"dialogue_format": "<d>{[{lang}] {line} {oops} $& {} }{</d>",
           "headers_v2": {"fl2va": "Ends {end_time} at {last_shot} {x} $& { {}"}}
    page.goto(base + "/docs/index.html")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    plain = page.evaluate("""([s,odd])=>{cfg=Object.assign(JSON.parse(JSON.stringify(DEF)),odd);build();setState(s);
      const acts=[...$('s1_subj1_action').options].map(o=>o.value);
      cfg.subjects.identity.human=["wo$&man","man"];build();
      s.vals.subj2_identity='human \u00b7 wo$&man';s.vals.s1_subj1_action=acts.find(a=>a.includes('the other subject'));
      setState(s);return last.plain}""", [dict(talk(s1_line=line, s1_lang="{line}"), locks=[]), odd])
    assert plain.split("\n")[0] == "Ends 10.13 at 2 {x} $& { {}", plain
    assert "<d>{[{line}] " + line + " {oops} $& {} }{</d>" in plain, plain
    assert "hands an object to a wo$&man. The wo$&man is present" in plain, plain


def test_editor_writes_official_layout(page, base):
    for mode in ("t2va", "i2va", "fl2va", "l2va"):
        frame, fr = open_embedded(page, base, {"state": talk(mode), "embeddings": []})
        plain = fr.evaluate("last.plain")
        assert plain == node_run(talk(mode))[0], mode
        assert len(plain.split("\n\n")) == (3 if mode == "t2va" else 4) and "\n" not in plain.replace("\n\n", ""), plain
        if mode == "fl2va":
            assert plain.split("\n")[0].startswith("How the reference pictures align with the target video \u2014 Picture 1 (from Shot 1)")
            assert plain.split("\n\n")[1].endswith("The final frame matches <Picture 2>.")
        # "Copy this section" and the formatted view keep the same pieces
        assert fr.evaluate("last.blocks.map(b=>b.raw?b.t:b.k+': '+b.t).join('\\n\\n')") == plain
    # an options file from before headers_v2: the built-in lines are used, as in the node
    cfg = json.loads(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "prompt_options.json"), encoding="utf-8").read())
    with_key = dict(cfg)
    del cfg["headers_v2"]
    for mode in ("i2va", "fl2va", "l2va"):
        frame, fr = open_embedded(page, base, {"state": talk(mode), "embeddings": [], "config": cfg})
        assert fr.evaluate("'headers_v2' in cfg") is False
        assert fr.evaluate("last.plain") == node_run(talk(mode))[0], mode
    # ...and the key is read when it is there
    with_key["headers_v2"] = dict(with_key["headers_v2"], l2va="Custom {end_time} / {last_shot}")
    frame, fr = open_embedded(page, base, {"state": talk("l2va"), "embeddings": [], "config": with_key})
    assert fr.evaluate("last.plain").split("\n")[0] == "Custom 10.13 / 2"


def test_bad_speaker_is_left_out_like_the_node(page, base):
    """An old speaker value the editor never wrote is migrated to "no speaker", the same as in the node."""
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    for value in ("banana", "S9", "S1,S1", "S0", "", "S3"):
        st = talk("i2va", s1_spk=value)
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        plain, out = fr.evaluate("last.plain"), node_run(st)
        assert plain == out[0] and "<d>" not in plain and "says" not in plain, (value, plain)
        notes = [n[2:] for n in out[6].split("\n") if "left out" in n]
        assert len(notes) == 1, out[6]
        assert fr.evaluate("last.W.map(w=>w[1]).filter(m=>m.includes('left out'))") == notes, (value, notes)
        assert notes[0] == ("Shot 1, line 1: its speaker has no identity, so it is left out." if value == "S3"
                            else "Shot 1, line 1 has no speaker, so it is left out.")
        assert "NaN" not in frame.locator("#warns").inner_text()
        assert fr.evaluate("$('s1_l1_who').value") == ("3" if value == "S3" else "")
        frame.locator("#bSave").click()
        assert node_run(wait_msg(page, "h3pb:save")["state"])[0] == plain, value
    assert errors == [], errors


SHOWN = "[1,2,3,4].filter(k=>!$('line1_'+k).hidden&&$('line1_'+k).getClientRects().length>0)"


def test_dialogue_rows_add_and_remove(page, base):
    frame, fr = open_embedded(page, base, {"state": talk("i2va"), "embeddings": []})
    # the old single-line fields have left the page
    assert fr.evaluate("['s1_spk','s1_line','s1_lang'].filter(id=>$(id))") == []
    assert fr.evaluate("[MAX_LINES,Object.keys(VERBS).join()]") == [4, "says,asks,replies,whispers,shouts,murmurs,calls out,sings"]
    # the speaker list shows names, not numbers
    assert fr.evaluate("[...$('s1_l1_who').options].map(o=>[o.value,o.textContent])") == [
        ["", "(nobody)"], ["1", "Woman"], ["2", "Man"], ["3", "Subject 3 (not set)"], ["1,2", "Woman + Man"],
        ["1,3", "Woman + Subject 3 (not set)"], ["2,3", "Man + Subject 3 (not set)"], ["1,2,3", "Everyone"]]
    assert fr.evaluate("[...$('s1_l1_verb').options].map(o=>o.value)") == \
        ["says", "asks", "replies", "whispers", "shouts", "murmurs", "calls out", "sings"]
    assert fr.evaluate(SHOWN) == []  # another tab is open
    frame.locator("#tabs button[data-t=shots]").click()
    assert fr.evaluate(SHOWN) == [1]  # lines 1..n, n = the last line with text
    frame.locator("#addLine1").click()
    assert fr.evaluate(SHOWN) == [1, 2]
    frame.locator("#s1_l2_text").fill("Hello")
    frame.locator("#s1_l2_who").select_option("2")
    frame.locator("#s1_l2_verb").select_option("replies")
    plain = fr.evaluate("last.plain")
    assert "The woman (S1) says: <d>[English] Over here.</d> The man (S2) replies: <d>[English] Hello.</d>" in plain, plain
    frame.locator("#addLine1").click()
    frame.locator("#addLine1").click()
    assert fr.evaluate(SHOWN) == [1, 2, 3, 4]
    assert not frame.locator("#addLine1").is_visible()  # four lines at most
    frame.locator("#s1_l3_text").fill("Three.")
    frame.locator("#s1_l3_who").select_option("1,2")
    frame.locator("#s1_l3_lang").fill("Japanese")
    frame.locator("#line1_3 .tg").click()  # off-screen voiceover: the verb is not used, so its select is dimmed
    assert fr.evaluate("[$('s1_l3_off').checked,$('f_s1_l3_verb').classList.contains('dim'),$('f_s1_l1_verb').classList.contains('dim')]") \
        == [True, True, False]
    plain = fr.evaluate("last.plain")
    assert ("The woman and the man (S1,S2) say together in an off-screen voiceover, <d>[Japanese] Three.</d> "
            "while their lips remain completely closed.") in plain, plain
    frame.locator("#bSave").click()
    saved = wait_msg(page, "h3pb:save")["state"]
    assert node_run(saved)[0] == plain
    assert not [k for k in saved["vals"] if k.endswith(("_spk", "_line", "_lang")) and "_l" not in k[2:5]], saved["vals"]
    # the bin on line 1 moves the later lines up: the man now speaks first, so he is S1
    page.wait_for_timeout(400)  # the undo history takes its snapshot a moment after the last change
    frame.locator("#line1_1 .rm").click()
    assert fr.evaluate(SHOWN) == [1, 2, 3]
    assert fr.evaluate("['who','verb','lang','text','off'].map(a=>v('s1_l1_'+a))") == ["2", "replies", "English", "Hello", False]
    assert fr.evaluate("['who','verb','lang','text','off'].map(a=>v('s1_l2_'+a))") == ["1,2", "says", "Japanese", "Three.", True]
    assert fr.evaluate("[3,4].map(k=>['who','verb','lang','text','off'].map(a=>v('s1_l'+k+'_'+a)))") == [["", "says", "English", "", False]] * 2
    assert fr.evaluate("[$('f_s1_l1_verb').classList.contains('dim'),$('f_s1_l2_verb').classList.contains('dim')]") == [False, True]
    plain = fr.evaluate("last.plain")
    assert "The man (S1) replies: <d>[English] Hello.</d> The man and the woman (S1,S2) say together in an off-screen voiceover," in plain, plain
    frame.locator("#bSave").click()
    saved = wait_msg(page, "h3pb:save", 2)["state"]
    assert node_run(saved)[0] == plain
    # one undo step brings the removed line back
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("[v('s1_l1_text'),v('s1_l3_text')]") == ["Over here.", "Three."] and fr.evaluate(SHOWN) == [1, 2, 3]
    # reopened: the rows are counted again from the saved lines
    frame, fr = open_embedded(page, base, {"state": saved, "embeddings": []})
    frame.locator("#tabs button[data-t=shots]").click()
    assert fr.evaluate(SHOWN) == [1, 2]
    assert fr.evaluate("last.plain") == plain
    assert fr.evaluate("JSON.stringify(stateForSave())===LOADED")
    # shot 2 has rows of its own
    assert fr.evaluate("!!$('line2_1')&&!!$('addLine2')&&!!$('s2_l4_text')")


def test_old_dialogue_is_migrated(page, base):
    old = {"v": 1, "ui": {"mode": "i2va", "len": 243, "lenMode": "preset", "shots": 2}, "vary": [],
           "vals": {"subj1_identity": "human \u00b7 woman", "subj2_identity": "human \u00b7 man", "subj2_voice": "deep, steady",
                    "s1_spk": "S1,S2", "s1_line": "Wait for us", "s1_lang": "Japanese", "s2_spk": "S2", "s2_line": "Okay.",
                    "s2_cut": "4.0"}}
    frame, fr = open_embedded(page, base, {"state": old, "embeddings": []})
    assert fr.evaluate(NOTE_SHOWN) is True
    assert fr.evaluate("['who','verb','lang','text','off'].map(a=>v('s1_l1_'+a))") == ["1,2", "says", "Japanese", "Wait for us", False]
    assert fr.evaluate("$('s1_l1_who').selectedOptions[0].textContent") == "Woman + Man"
    assert fr.evaluate("['who','verb','lang','text','off'].map(a=>v('s2_l1_'+a))") == ["2", "says", "English", "Okay.", False]
    assert fr.evaluate("$('s2_l1_who').selectedOptions[0].textContent") == "Man"
    plain = fr.evaluate("last.plain")
    assert "The woman and the man (S1,S2) say together, <d>[Japanese] Wait for us.</d>" in plain, plain
    assert "The man with a deep, steady voice (S2) says: <d>[English] Okay.</d>" in plain, plain
    # the node upgrades the old fields by the same rule, once the state says wording 2
    out = node_run(dict(old, wording=2))
    assert out[0] == plain
    assert fr.evaluate("last.W.map(w=>w[1]).filter(m=>/^Shot \\d, line/.test(m))") == \
        [n[2:] for n in out[6].split("\n") if n.startswith("- Shot") and ", line" in n]
    assert node_run(old)[0] != plain and "say together: <d>" in node_run(old)[0]  # until it is saved, the node keeps the old text
    assert fr.evaluate("JSON.stringify(stateForSave())===LOADED")  # LOADED is taken after migrate: Cancel does not ask
    frame.locator("#bSave").click()
    saved = wait_msg(page, "h3pb:save")["state"]
    assert saved["wording"] == 2 and saved["vals"]["s1_l1_who"] == "1,2" and saved["vals"]["s1_l1_text"] == "Wait for us"
    assert not {"s1_spk", "s1_line", "s1_lang", "s2_spk", "s2_line"} & set(saved["vals"])
    assert node_run(saved)[0] == plain
    # the same rule for a preset or history entry loaded later (setState), and a new field that is there wins
    plain2 = fr.evaluate("""s=>{setState(s);return [last.plain,v('s1_l1_text'),v('s1_l1_who')]}""",
                         {"ui": old["ui"], "locks": [], "vals": dict(old["vals"], s1_l1_text="New text.", s1_spk="S2")})
    assert plain2[1:] == ["New text.", "2"] and "The man with a deep, steady voice (S1) says: <d>[Japanese] New text.</d>" in plain2[0], plain2
    assert plain2[0] == node_run({"v": 1, "wording": 2, "ui": old["ui"], "vary": [],
                                  "vals": dict(old["vals"], s1_l1_text="New text.", s1_spk="S2")})[0]


def test_line_notes_match_the_node(page, base):
    """Every note about a spoken line is worded the same in the editor and in the node."""
    vals = {"subj3_identity": "", "s1_subj2_here": False,
            "s1_l1_who": "2", "s1_l1_text": '"Wait for me"', "s1_l2_who": "", "s1_l2_text": "Nobody says this.",
            "s1_l3_who": "1,3", "s1_l3_text": "Hmm...", "s1_l4_who": "3", "s1_l4_text": "No identity.",
            "s2_l1_who": "2", "s2_l1_text": "Far away \U0001F600!", "s2_l1_off": True, "s2_l2_who": "9", "s2_l2_text": "Who?",
            "s2_l3_who": "1,2", "s2_l3_text": "Together", "s2_l3_verb": "shouts", "s2_subj2_here": False}
    for mode in ("i2va", "ref2va"):
        st = talk(mode, **vals)
        del st["vals"]["s1_spk"], st["vals"]["s1_line"]
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        out = node_run(st)
        assert fr.evaluate("last.plain") == out[0], mode
        mine = fr.evaluate("last.W.map(w=>w[1]).filter(m=>/^Shot \\d, line/.test(m))")
        theirs = [n[2:] for n in out[6].split("\n") if n.startswith("- Shot") and ", line" in n]
        assert mine == theirs, (mine, theirs)
        assert len(mine) == 11, mine
        # left-out lines and missing people are problems (a dot on the tab); tidied text is only a note
        kinds = fr.evaluate("Object.fromEntries(last.W.filter(w=>/^Shot \\d, line/.test(w[1])).map(w=>[w[1],w[2]||'']))")
        blocking = set()
        try:
            node_run(st, 1)
        except ValueError as e:
            blocking = {m[2:] for m in str(e).split("\n") if ", line" in m}
        shown = {m for m, k in kinds.items() if k != "fix"}
        assert blocking and blocking <= shown, (kinds, blocking)
        assert {m.split(": ")[1][:28] for m in shown - blocking} == {"Subject 2 speaks but isn't i"}, shown - blocking
        assert all(("removed the quotation" in m or "added a full stop" in m) for m, k in kinds.items() if k == "fix")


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
