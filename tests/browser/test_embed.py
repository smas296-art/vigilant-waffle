"""The builder page in stand-alone and embedded mode. Needs Playwright:  python tests/browser/test_embed.py"""
import base64
import hashlib
import json
import re
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from serve import serve  # noqa: E402

# Exact standalone subject introduction, with current and legacy field separators.
STANDALONE_SHA = "f1297ab4e180c35227417ff34f82802267cae44e8e61cb6b3f0a45afc2943b59"
OLD_STANDALONE_SHA = "6bb569e2c6fa6539573713c2ac925b063e471721fb3a593b3a4ec75d48728548"
STATE = {"v": 1, "ui": {"mode": "t2va", "len": 124, "lenMode": "preset", "shots": 1},
         "vals": {"s1_weather": "in thick fog"}, "vary": []}


def wait_msg(page, kind, n=1, timeout=5000):
    page.wait_for_function(f"window.msgs.filter(m=>m.type==={json.dumps(kind)}).length>={n}", timeout=timeout)
    return page.evaluate(f"window.msgs.filter(m=>m.type==={json.dumps(kind)})[{n - 1}]")


def open_embedded(page, base, init, chars=None):
    """chars: {"text": the saved-characters file or None, "fail": bool}: the harness then plays ComfyUI's user data."""
    page.goto(base + "/tests/browser/harness_embed.html")
    if chars is not None:
        page.evaluate("s=>{window.charStore=s}", chars)
    page.evaluate("openBuilder()")
    wait_msg(page, "h3pb:ready")
    page.evaluate(f"sendInit({json.dumps(init)})")
    frame = page.frame_locator("#f")
    frame.locator("#bSave").wait_for(state="visible")
    fr = next(f for f in page.frames if "builder.html" in f.url)
    fr.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    return frame, fr


def test_standalone_unchanged(page, base):
    page.goto(base + "/docs/index.html")  # the library on, as the page opens: nothing of it is fetched or written until asked for
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    assert hashlib.sha256(page.evaluate("last.plain").encode()).hexdigest() == STANDALONE_SHA
    assert hashlib.sha256(page.evaluate("last.plain").replace("\n\n", "\n").encode()).hexdigest() == OLD_STANDALONE_SHA
    assert page.is_visible("#bBatch") and page.is_visible("#bHist")
    assert not page.is_visible("#bSave")


def test_subject_intro_and_shot_presets(page, base):
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    intro = fr.evaluate("last.plain")
    assert "A person faces the camera." in intro and "against a plain backdrop" in intro
    assert "Quiet room tone." in intro and intro.endswith("non_diegetic_music: N/A")
    assert fr.evaluate("stateForSave().vary") == []
    state, output = saved_run(page, frame)
    assert output[0] == intro
    frame, fr = open_embedded(page, base, {"state": state, "embeddings": []})
    assert fr.evaluate("last.plain") == intro and fr.evaluate("getState().own") == []
    frame.locator("[data-m=i2va]").click()
    assert "plain backdrop" not in fr.evaluate("last.plain") and "<Picture 1>" in fr.evaluate("last.plain")
    frame.locator("[data-m=t2va]").click()
    frame.locator("#toShotPresets").click()
    assert frame.locator("#preset_exchange").is_disabled()
    for preset, phrase in (("portrait", "Close-up"), ("profile", "turns slowly into profile"),
                           ("walk", "walks slowly forward"), ("wide", "Wide establishing shot"), ("intro", "faces the camera")):
        frame.locator("#preset_" + preset).click()
        current = fr.evaluate("last.plain")
        assert phrase in current and node_run(fr.evaluate("stateForSave()"))[0] == current
    assert fr.evaluate("last.plain") == intro


def test_direct_one_subject_in_a_reference_shot(page, base):
    st = {"v": 1, "wording": 4, "ui": {"mode": "ref2va", "shots": 2, "len": 243},
          "vals": {"subj1_identity": "human · woman", "subj2_identity": "human · man", "subj3_identity": "human · dancer",
                   "subj1_source": "Picture 1", "pic1_role": "subject definition", "s2_extra": "Leave this in place.",
                   "s2_subj1_action": "stillness · sits and watches", "s2_subj3_action": "emotive · smiles faintly",
                   "s2_setting": "in a cozy cafe"}, "vary": ["s2_motion", "s2_subj2_action", "s1_setting"]}
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    frame.locator("#toShotPresets").click()
    frame.locator("#shotTab2").click()
    frame.locator("#presetLead").select_option("2")
    frame.locator("#presetPartner").select_option("3")
    before = fr.evaluate("stateForSave()")
    frame.locator("#preset_exchange").click()
    after = fr.evaluate("stateForSave()")
    assert after["vals"]["s2_subj2_target"] == "Subject 3" and after["vary"] == ["s1_setting"]
    assert after["vals"]["s2_subj2_action"] == "interaction · looks at the other subject"
    assert {k for k, x in after["vals"].items() if before["vals"][k] != x} == {
        "s2_composition", "s2_motion", "s2_subj2_action", "s2_subj2_target"}
    assert "presetLead" not in after["vals"] and "presetPartner" not in after["vals"]
    frame.locator("#undo").click()
    assert fr.evaluate("stateForSave()") == before
    frame.locator("#redo").click()
    assert fr.evaluate("stateForSave()") == after
    preview = fr.evaluate("last.plain")
    state, _ = saved_run(page, frame)
    assert node_run(dict(state, vary=[]))[0] == preview
    frame, fr = open_embedded(page, base, {"state": state, "embeddings": []})
    assert fr.evaluate("last.plain") == preview


def test_studio_navigation_preserves_prompt_and_state(page, base):
    frame, fr = open_embedded(page, base, {"state": STATE, "embeddings": []})
    frame.locator("#tabs [data-t=shots]").click()
    frame.locator("#shotAdd").click()
    before = fr.evaluate("[stateForSave(), last.plain]")
    assert frame.locator("#shotLinks button").count() == 2
    frame.locator("#tabs [data-t=clip]").click()
    fr.evaluate("$('editor').scrollTop = 500")
    assert fr.evaluate("$('editor').scrollTop > 0")
    frame.locator("#shotLinks button").first.click()
    assert fr.evaluate("ui.shotTab === 1 && $('editor').scrollTop === 0 && !$('shot1').hidden")
    frame.locator("#ob .ok", has_text="overall_soundscape").click()
    assert frame.locator("#p_audio").is_visible()
    assert fr.evaluate("[stateForSave(), last.plain]") == before


def test_studio_compact_preview(page, base):
    page.set_viewport_size({"width": 390, "height": 780})
    page.goto(base + "/docs/index.html")
    assert "nullnull" not in page.locator("#p_clip").inner_text()
    assert page.evaluate("document.querySelector('.app').scrollWidth <= innerWidth")
    before = page.evaluate("last.plain")
    page.click("#mOut")
    assert page.is_visible("#outCard") and not page.is_visible("#editor")
    page.locator("#ob .ok").first.click()
    assert page.is_visible("#p_shots") and not page.is_visible("#outCard")
    page.click("#mOut")
    page.set_viewport_size({"width": 1280, "height": 800})
    page.wait_for_function("!document.querySelector('.app').classList.contains('preview')")
    assert page.is_visible("#editor") and page.is_visible("#outCard")
    assert page.evaluate("last.plain") == before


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
    # a list where an object belongs: start from the subject intro instead of a blank editor
    frame2, fr2 = open_embedded(page, base, {"state": {"vals": [1], "ui": [2], "vary": {}}, "embeddings": []})
    assert "person" in fr2.evaluate("document.getElementById('subj1_identity').value")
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
    assert UI().run(json.dumps(dict(old, wording=4)), 0, core.PICK_MODES[0], core.CHECKS[0])[0] == fr.evaluate("last.plain")
    # wording 2 differs where the reference leads (wording 4): the retention line's last clause, and a shot names <Subject 1> alone
    assert UI().run(json.dumps(dict(old, wording=2)), 0, core.PICK_MODES[0], core.CHECKS[0])[0] == \
        fr.evaluate("last.plain").replace(" Where the words and <Picture 2> differ, follow <Picture 2>.", "").replace(
            "<Subject 1> is present", "<Subject 1>, the woman, is present")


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
    page.goto(base + "/docs/index.html?packs=")
    page.wait_for_function("typeof last==='object'&&last.plain")
    old = page.evaluate("""(newKeys)=>{const s=getState();for(const k of newKeys)delete s.vals[k];
      s.ui.mode='ref2va';s.vals.subj1_source='Picture 1';s.vals.pic1_role='subject definition';s.locks=[];return s}""", list(NEW_KEYS))
    page.evaluate("""()=>{setMode('ref2va');setRefCount('pics',6);$('pic6_role').value='style reference';
      setRefCount('videos',2);$('video2_soundtrack').value='fully_copy';render()}""")
    assert "<Picture 6>" in page.evaluate("last.plain")
    page.evaluate("s=>setState(s)", old)
    want = UI().run(json.dumps({"v": 1, "wording": 4, "ui": old["ui"], "vals": old["vals"], "vary": []}), 0, core.PICK_MODES[0], core.CHECKS[0])[0]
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


def cchips(fr, sid):
    """The labels of a field's chips, as shown."""
    return fr.evaluate(f"[...$({json.dumps('ch_' + sid)}).querySelectorAll('button')].map(b=>b.textContent)")


def cchip(frame, sid, label):
    return frame.locator(f"#ch_{sid} button:text-is({json.dumps(label)})")


def test_subject_card_has_position_and_voice(page, base):
    """Cast & stage: position is a chip row of the selected person; the voice is under More details. The fields
    under the chips keep their ids and options."""
    frame, fr = open_embedded(page, base, {"state": REF, "embeddings": []})
    frame.locator("#tabs button[data-t=subjects]").click()
    assert opts(fr, "subj1_position") == POSITION_OPTS
    assert cchips(fr, "subj1_position") == POSITION_OPTS[1:]
    voices = opts(fr, "subj2_voice")
    assert voices[0] == "(none)" and "casual young male" in voices
    assert shown(fr, ["ch_subj1_position"]) == ["ch_subj1_position"] and fr.evaluate("$('more1').open") is False
    assert not frame.locator("#ch_subj1_voice").is_visible()
    frame.locator("#more1 summary").click()
    assert frame.locator("#ch_subj1_voice").is_visible() and cchips(fr, "subj1_voice") == voices[1:]


def test_shot_has_target_per_subject(page, base):
    frame, fr = open_embedded(page, base, {"state": REF, "embeddings": []})
    assert opts(fr, "s1_subj3_target") == ["(auto)", "Subject 1", "Subject 2", "Subject 3"]


def test_multi_subject_warnings_show(page, base):
    frame, fr = open_embedded(page, base, {"state": REF, "embeddings": []})
    fr.evaluate("setMode('i2va');$('subj2_identity').value='human \u00b7 woman';filterSubj(2);"
                "$('subj2_source').value='Picture 1';render()")
    assert 'Subject 1 and Subject 2 would both read "the woman".' in frame.locator("#warns").inner_text()
    fr.evaluate("$('subj1_position').value='on the left';$('subj2_position').value='on the right';$('subj3_identity').value='human \u00b7 child';filterSubj(3);"
                "$('s1_subj1_action').value=[...$('s1_subj1_action').options].find(o=>o.value.includes('hands an object')).value;"
                "render()")
    w = frame.locator("#warns").inner_text()
    assert "would both read" not in w and "can't tell them apart" not in w and "Pick who it's toward." in w, w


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
    assert 'Subject 2 reads "the woman", and Subject 1 is a woman too.' in frame.locator("#warns").inner_text()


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
    assert UI().run(json.dumps(dict(REF, wording=4)), 0, core.PICK_MODES[0], core.CHECKS[0])[0] == fr.evaluate("last.plain")


OLD_NOTE = ("Saved with the earlier wording. Save to node switches this node to the new format; "
            "Cancel leaves it as it is.")
NOTE_SHOWN = "(()=>{const e=document.getElementById('oldNote');return !!e&&!e.hidden&&e.getClientRects().length>0})()"


def test_save_writes_wording_4(page, base):
    for init in (STATE, dict(STATE, wording=1), dict(STATE, wording=2), dict(STATE, wording=3), dict(STATE, wording=5), {}):
        frame, fr = open_embedded(page, base, {"state": init, "embeddings": []})
        assert fr.evaluate("stateForSave().wording") == 4
        frame.locator("#bSave").click()
        st = wait_msg(page, "h3pb:save")["state"]
        assert st["wording"] == 4 and st["v"] == 1, (init.get("wording"), st.get("wording"), st.get("v"))
        assert list(st)[:5] == ["v", "wording", "ui", "vals", "vary"], list(st)


OLD2_NOTE = ("Saved before builds were written first. The node keeps its earlier text for people with a build until Save; "
             "Save switches it to the text shown here.")


def test_wording_2_with_a_build_shows_its_note(page, base):
    """A node saved with wording 2 runs with it until Save. Only a person with a build reads differently in wording 3, so only
    then does the note say so; Save hands the node the text the preview shows."""
    two = {"v": 1, "wording": 2, "ui": {"mode": "t2va", "len": 243, "lenMode": "preset", "shots": 2}, "vary": [],
           "vals": {"subj1_identity": "human \u00b7 woman", "subj1_build": "heavyset", "subj1_attire": "human \u00b7 in a long red wool coat",
                    "s1_subj1_here": True, "s2_subj1_here": True}}
    frame, fr = open_embedded(page, base, {"state": two, "embeddings": []})
    assert fr.evaluate(NOTE_SHOWN) is True
    assert frame.locator("#oldNote").inner_text().strip() == OLD2_NOTE
    preview = fr.evaluate("last.plain")
    assert "A heavyset woman in a long red wool coat, the clothes fitted to that build" in preview and "The woman, still heavyset" in preview, preview
    run = lambda st: node_run(st)[0]  # noqa: E731
    assert run(two) != preview and "fitted" not in run(two)  # the node keeps the wording 2 text until Save
    frame.locator("#bSave").click()
    saved = wait_msg(page, "h3pb:save")["state"]
    assert saved["wording"] == 4 and run(saved) == preview
    assert fr.evaluate(NOTE_SHOWN) is False
    for st in (dict(two, vals=dict(two["vals"], subj1_build="")), dict(two, wording=3), dict(two, wording=4)):  # no build, or already wording 3: no note
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        assert fr.evaluate(NOTE_SHOWN) is False, st


OLD3_NOTE = ("Saved before references led the words. The node keeps its earlier text for people taken from a picture or video until Save; "
             "Save switches it to the text shown here.")
REF3 = {"v": 1, "wording": 3, "ui": {"mode": "ref2va", "len": 243, "lenMode": "preset", "shots": 1}, "vary": [],
        "vals": {"subj1_identity": "human \u00b7 woman", "subj1_hair": "short black hair", "subj1_attire": "human \u00b7 in a long red wool coat",
                 "subj1_source": "Picture 1", "subj1_retention": "fully_preserved", "pic1_role": "subject definition", "s1_subj1_here": True}}


def test_reference_leads_in_the_preview_and_the_node(page, base):
    """Wording 4: someone taken from a picture they keep is named by it alone, and the note says what is held back; a node
    saved with wording 3 keeps its text until Save, and says so."""
    frame, fr = open_embedded(page, base, {"state": REF3, "embeddings": []})
    assert fr.evaluate(NOTE_SHOWN) is True
    assert frame.locator("#oldNote").inner_text().strip() == OLD3_NOTE
    preview = fr.evaluate("last.plain")
    assert "<Subject 1> is the woman in <Picture 1>." in preview and "short black hair" not in preview, preview
    assert "Where the words and <Picture 1> differ, follow <Picture 1>." in preview, preview
    assert any("so their hair and wardrobe are not written" in w[1] for w in fr.evaluate("last.W")), fr.evaluate("last.W")
    run = lambda st: node_run(st)[0]  # noqa: E731
    assert "short black hair" in run(REF3)  # the node keeps the wording 3 text until Save
    frame.locator("#bSave").click()
    saved = wait_msg(page, "h3pb:save")["state"]
    assert saved["wording"] == 4 and run(saved) == preview
    assert fr.evaluate(NOTE_SHOWN) is False
    weak = dict(REF3, vals=dict(REF3["vals"], subj1_retention="weak_reference"))  # the words lead: no note
    frame, fr = open_embedded(page, base, {"state": weak, "embeddings": []})
    assert fr.evaluate(NOTE_SHOWN) is False


def test_prompt_edited_by_hand(page, base):
    """Edit by hand: the node sends the edited text as it is; a change of settings afterwards keeps it, with a note; Back to
    generated drops it."""
    frame, fr = open_embedded(page, base, {"state": dict(STATE, wording=4), "embeddings": []})
    generated = fr.evaluate("last.plain")
    frame.locator("#editBtn").click()
    box = frame.locator("#editBox")
    assert box.input_value() == generated
    box.fill("My own prompt.")
    assert fr.evaluate("outText()") == "My own prompt."
    assert frame.locator("#editNote").is_visible() and not frame.locator("#editBtn").is_visible()
    fr.evaluate("(()=>{const e=document.getElementById('s1_weather');e.selectedIndex=(e.selectedIndex+1)%e.options.length;render()})()")
    assert any("changed since you edited" in w[1] for w in fr.evaluate("last.W"))
    frame.locator("#bSave").click()
    saved = wait_msg(page, "h3pb:save")["state"]
    assert saved["edit"]["text"] == "My own prompt." and saved["preview"] == "My own prompt."
    out = node_run(saved)
    assert out[0] == "My own prompt." and "edited by hand" in out[6], out[6]
    frame, fr = open_embedded(page, base, {"state": saved, "embeddings": []})  # opened again: still edited
    assert frame.locator("#editBox").input_value() == "My own prompt."
    frame.locator("#editOff").click()
    assert fr.evaluate("outText()") == fr.evaluate("last.plain") != "My own prompt."
    assert "edit" not in fr.evaluate("stateForSave()")
    assert node_run(dict(saved, edit={"text": "   "}))[0] != "   "  # blank: no edit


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
    # nothing to upgrade: saved by this editor, by a newer one, or a node that was never set up; or saved with wording 2 by
    # people with no build (whose text is the same in wording 3)
    for new in (dict(STATE, wording=2), dict(STATE, wording="2"), dict(STATE, wording=3), dict(STATE, wording=4), dict(STATE, wording=5), {}, {"v": 1, "vals": {}}, None):
        frame, fr = open_embedded(page, base, {"state": new, "embeddings": []})
        assert fr.evaluate(NOTE_SHOWN) is False, new
    page.goto(base + "/docs/index.html?packs=")  # the stand-alone page edits no node
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    assert page.evaluate(NOTE_SHOWN) is False


def test_old_state_note_says_cuts_move_with_a_wired_length(page, base):
    """An old node keeps cut times in seconds for its own length. Saved by this editor they become shares of the clip, so a
    length or seconds input that gives another length moves them: the note says so, with the first cut that moves."""
    old = {"v": 1, "ui": {"mode": "t2va", "len": 124, "lenMode": "preset", "shots": 2},
           "vals": {"s1_weather": "in thick fog", "s2_cut": "3.0"}, "vary": []}
    note = lambda: frame.locator("#oldNote").inner_text().strip()  # noqa: E731
    moved = (" The length input is wired: this node's cut times were set in seconds for its own 124 frames. After Save they are"
             " shares of the clip, so at the wired 481 frames Shot 2 starts at 11.6 s instead of 3.0 s.")
    frame, fr = open_embedded(page, base, {"state": old, "embeddings": [], "graph": graph_of({"length": gsrc("Frames", 481)})})
    assert note() == OLD_NOTE + moved, note()
    assert "At 00:11.600, the camera cuts to" in fr.evaluate("last.plain")
    frame.locator("#bSave").click()
    st = wait_msg(page, "h3pb:save")["state"]
    assert "At 00:11.600, the camera cuts to" in node_run(st, length=481)[0]
    assert "At 00:03.000, the camera cuts to" in node_run(old, length=481)[0]  # (the node as it was)
    # the seconds input; a length only known when the workflow runs; the same length as the node's own; a single shot
    frame, fr = open_embedded(page, base, {"state": old, "embeddings": [], "graph": graph_of({"seconds": gsrc("Seconds", 20.0)})})
    assert note() == OLD_NOTE + moved.replace("length input", "seconds input"), note()
    frame, fr = open_embedded(page, base, {"state": old, "embeddings": [], "wired": {"length": True}})
    assert note() == OLD_NOTE + (" The length input is wired: this node's cut times were set in seconds for its own 124 frames. After"
                                 " Save they are shares of the clip, so they follow the wired length, which is known only when the workflow runs."), note()
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of({"length": gsrc("Frames", 124)})))
    assert note() == OLD_NOTE, note()
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of({"length": gsrc("Frames", 481)})))
    assert note() == OLD_NOTE + moved, note()
    one = json.loads(json.dumps(old))
    one["ui"]["shots"] = 1
    frame, fr = open_embedded(page, base, {"state": one, "embeddings": [], "graph": graph_of({"length": gsrc("Frames", 481)})})
    assert note() == OLD_NOTE, note()


def test_cancel_on_old_state_does_not_ask(page, base):
    frame, fr = open_embedded(page, base, {"state": STATE, "embeddings": []})
    dialogs = []
    page.on("dialog", lambda d: (dialogs.append(d.message), d.accept()))
    assert fr.evaluate(NOTE_SHOWN) is True  # it is an old state, and the editor has upgraded it in memory
    assert fr.evaluate("JSON.parse(LOADED).wording") == 4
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


def node_run(state, level=0, **sock):
    import importlib
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from _load import load_core, load_package, PKG
    core = load_core(); load_package()
    UI = importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI
    return UI().run(json.dumps(state), 0, core.PICK_MODES[0], core.CHECKS[level], **sock)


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
    page.goto(base + "/docs/index.html?packs=")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    plain = page.evaluate("""([s,odd])=>{cfg=Object.assign(JSON.parse(JSON.stringify(DEF)),odd);build();setState(s);
      const acts=[...$('s1_subj1_action').options].map(o=>o.value);
      cfg.subjects.identity.human=["wo$&man","man"];build();
      s.vals.subj2_identity='human \u00b7 wo$&man';s.vals.s1_subj1_action=acts.find(a=>a.includes('the other subject'));
      setState(s);return last.plain}""", [dict(talk(s1_line=line, s1_lang="{line}"), locks=[]), odd])
    assert plain.split("\n")[0] == "Ends 10.13 at 2 {x} $& { {}", plain
    assert "<d>{[{line}] " + line + " {oops} $& {} }{</d>" in plain, plain
    assert "hands an object to a wo$&man. The woman (S1) says" in plain and "The shot shows the woman and the wo$&man." in plain, plain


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


def test_too_many_words_note_matches_the_node(page, base):
    """A shot whose lines can't be said in its time (more than about 2.5 words a second): the same note in the editor and
    in the node, on the Shots tab, as a problem (a dot on the tab) that does not stop the node."""
    words = " ".join(["word"] * 13) + "."
    st = talk("i2va", s1_l1_who="1", s1_l1_text=words, s2_l1_who="2", s2_l1_text="Fine.")
    del st["vals"]["s1_spk"], st["vals"]["s1_line"]
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    out = node_run(st)
    assert fr.evaluate("last.plain") == out[0] and "<d>[English] " + words + "</d>" in out[0], out[0]
    mine = fr.evaluate("last.W.filter(w=>/ spoken words in /.test(w[1]))")
    theirs = [n[2:] for n in out[6].split("\n") if " spoken words in " in n]
    assert [m[1] for m in mine] == theirs and len(theirs) == 1 and theirs[0].startswith("Shot 1 has 13 spoken words in "), (mine, theirs)
    assert mine[0][0] == "shots" and (len(mine[0]) < 3 or mine[0][2] != "fix"), mine
    assert fr.evaluate("!document.querySelector('#tabs button[data-t=shots] .dot').hidden")
    node_run(st, 1)  # strict: not a stop
    # a shorter line: no note
    st["vals"]["s1_l1_text"] = "Over here."
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    assert not fr.evaluate("last.W.filter(w=>/ spoken words in /.test(w[1])).length")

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
    assert saved["wording"] == 4 and saved["vals"]["s1_l1_who"] == "1,2" and saved["vals"]["s1_l1_text"] == "Wait for us"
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


# ---- Task 4: "(as in the picture)", on-screen text, new shots inherit place and conditions ----
AS_PIC = "(as in the picture)"
PICF = "['s1_style','s1_composition','s1_setting','s2_composition','s2_setting','s3_composition','s3_setting']"
AS_OPT = PICF + ".map(id=>{const o=[...$(id).options].filter(o=>o.value==='(as in the picture)');return o.length===1?(o[0].hidden&&o[0].disabled):null})"
COND = ["setting", "time_of_day", "weather", "atmosphere", "lighting"]
PLAIN = {"v": 1, "wording": 2, "ui": {"mode": "t2va", "len": 243, "lenMode": "preset", "shots": 2}, "vary": [],
         "vals": {"subj1_identity": "human · woman", "s1_setting": "in a cozy cafe", "s2_cut": "4.0"}}


def notes_of(out, pattern):
    import re
    return [n[2:] for n in out[6].split("\n") if n.startswith("- ") and re.search(pattern, n[2:])]


def test_mode_switch_sets_and_clears_as_pic(page, base):
    frame, fr = open_embedded(page, base, {"state": PLAIN, "embeddings": []})
    vals = lambda: fr.evaluate(PICF + ".map(id=>v(id))")
    fresh = fr.evaluate(PICF + ".map(id=>FRESH[id])")
    assert fr.evaluate("AS_PIC") == AS_PIC and AS_PIC not in fresh and all(fresh), fresh
    start = fresh[:2] + ["in a cozy cafe"] + fresh[3:]
    assert vals() == start
    # the choice sits first in the three kinds of field, and only there; Text only hides it
    assert fr.evaluate(PICF + ".map(id=>$(id).options[0].value)") == [AS_PIC] * 7
    assert fr.evaluate(AS_OPT) == [True] * 7
    assert fr.evaluate("['s1_weather','s2_weather','s1_motion'].some(id=>[...$(id).options].some(o=>o.value===AS_PIC))") is False
    light = "['s1_time_of_day','s1_atmosphere','s1_lighting','s2_time_of_day','s2_atmosphere','s2_lighting']"
    assert fr.evaluate(light + ".map(id=>[$(id).options[0].value,$(id).options[0].hidden,v(id)])") == [[AS_PIC, True, ""]] * 6
    page.wait_for_timeout(400)
    frame.locator("#modes button[data-m=i2va]").click()
    held = [AS_PIC, AS_PIC, "in a cozy cafe"] + [AS_PIC] * 4  # only fields still at their default change
    assert fr.evaluate("ui.mode") == "i2va" and vals() == held, vals()
    assert fr.evaluate(light + ".map(v)") == [AS_PIC] * 6  # the time of day, atmosphere and lighting too
    assert fr.evaluate(AS_OPT) == [False] * 7
    plain = fr.evaluate("last.plain")
    assert "as in the picture" not in plain and "[Shot 1] In a cozy cafe. The woman shown in <Picture 1> " in plain, plain
    assert "[Shot 2] At 00:04.000, the camera cuts to a new view. The shot shows the woman." in plain, plain
    assert not fr.evaluate("last.W.some(w=>w[1].includes('as in the picture')||w[1].includes('prompt_options.json'))")
    frame.locator("#bSave").click()
    saved = wait_msg(page, "h3pb:save")["state"]
    assert saved["vals"]["s1_style"] == AS_PIC and saved["vals"]["s2_setting"] == AS_PIC
    assert node_run(saved)[0] == plain
    # the switch is one undo step
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("ui.mode") == "t2va" and vals() == start, vals()
    fr.evaluate("redo()")
    assert fr.evaluate("ui.mode") == "i2va" and vals() == held, vals()
    # between two picture modes nothing changes, and a value the user picked is kept on the way out
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#s1_composition").select_option("close-up")
    frame.locator("#modes button[data-m=fl2va]").click()
    held[1] = "close-up"
    assert vals() == held, vals()
    page.wait_for_timeout(400)
    frame.locator("#modes button[data-m=ref2va]").click()
    assert vals() == [fresh[0], "close-up", "in a cozy cafe"] + fresh[3:], vals()
    assert fr.evaluate(AS_OPT) == [True] * 7
    assert "as in the picture" not in fr.evaluate("last.plain")
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("ui.mode") == "fl2va" and vals() == held, vals()
    # the number keys switch mode the same way
    frame.locator("h1").click()
    page.keyboard.press("1")
    assert fr.evaluate("ui.mode") == "t2va" and AS_PIC not in vals()
    page.keyboard.press("4")
    assert fr.evaluate("ui.mode") == "l2va" and vals() == held, vals()
    # opening a state does not rewrite it: an old picture-mode setup keeps its values
    old = json.loads(json.dumps(PLAIN))
    old["ui"]["mode"] = "i2va"
    frame, fr = open_embedded(page, base, {"state": old, "embeddings": []})
    assert vals() == start and fr.evaluate("last.plain") == node_run(old)[0]
    assert fr.evaluate("JSON.stringify(stateForSave())===LOADED")
    # a state that holds the value where there is no input picture: no text, and the same warning as the node
    for mode in ("t2va", "ref2va"):
        odd = json.loads(json.dumps(PLAIN))
        odd["ui"]["mode"] = mode
        odd["vals"].update(s1_style=AS_PIC, s1_setting=AS_PIC, s2_composition=AS_PIC, s3_setting=AS_PIC)
        frame, fr = open_embedded(page, base, {"state": odd, "embeddings": []})
        out = node_run(odd)
        assert fr.evaluate("last.plain") == out[0] and "as in the picture" not in out[0], mode
        mine = fr.evaluate("last.W.filter(w=>w[1].includes('as in the picture')).map(w=>w[1])")
        assert mine == notes_of(out, "as in the picture") and len(mine) == 3, (mine, out[6])
        assert mine[0] == f'Shot 1 style is "{AS_PIC}", but {mode} has no input picture. Pick a value.'
        assert fr.evaluate("last.W.filter(w=>w[1].includes('as in the picture')).every(w=>w[0]==='shots'&&w[2]!=='fix')")
        assert not fr.evaluate("last.W.some(w=>w[1].includes('prompt_options.json'))")
        assert fr.evaluate("$('s1_setting').value") == AS_PIC  # shown, not swapped for something else


def test_as_pic_is_never_shuffled(page, base):
    page.goto(base + "/docs/index.html?packs=")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    page.evaluate("setMode('i2va')")
    assert page.evaluate(PICF + ".map(id=>v(id))") == [AS_PIC] * 7
    assert page.evaluate("$('s1_setting').options[0].dataset.w") == "0"
    for _ in range(30):
        got = page.evaluate("(()=>{shuffle();return " + PICF + ".slice(0,3).map(id=>v(id))})()")
        assert AS_PIC not in got and all(got), got
        assert "as in the picture" not in page.evaluate("last.plain")
    # when every real option has weight 0 nothing can be drawn (weight 0 is never drawn, audit finding 4): Shuffle leaves
    # the field as it is, and it is no combination
    seen = page.evaluate("""(()=>{$('s1_setting').value=$('s1_composition').value=AS_PIC;const c=JSON.parse(JSON.stringify(cfg));c.fields.setting={"in a cozy cafe":0,"on a quiet beach":0};
      c.fields.composition=["(as in the picture)","close-up"];$('cfg').value=JSON.stringify(c);onCfg();
      $('s1_setting').value=AS_PIC;const seen=new Set();for(let k=0;k<60;k++){shuffle();seen.add(v('s1_setting'));seen.add(v('s1_composition'))}
      return [...seen].sort()})()""")
    assert seen == [AS_PIC, "close-up"], seen
    # an options file that lists the literal does not double it
    assert page.evaluate("[...$('s1_composition').options].map(o=>o.value)") == [AS_PIC, "close-up"]
    # Every combination counts real options only
    count = """(()=>{locks=new Set([...document.querySelectorAll('#panels select[data-shuf]')].map(s=>s.id));
      locks.delete('s1_setting');$('s1_setting').value=AS_PIC;return String(comboSpace().total)})()"""
    assert page.evaluate(count) == "1"
    page.evaluate("""(()=>{const c=JSON.parse($('cfg').value);c.fields.setting={"in a cozy cafe":1,"on a quiet beach":2};$('cfg').value=JSON.stringify(c);onCfg()})()""")
    total = page.evaluate(count)
    assert total == "2", total
    # a locked field keeps the value
    got = page.evaluate("(()=>{locks=new Set(['s1_setting']);$('s1_setting').value=AS_PIC;shuffle();return v('s1_setting')})()")
    assert got == AS_PIC


def test_added_shot_copies_place_and_conditions(page, base):
    for mode in ("i2va", "t2va"):
        st = json.loads(json.dumps(PLAIN))
        st["ui"].update(mode=mode, shots=1)
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        pick = fr.evaluate("(()=>{const o={};for(const k of %s){const e=$('s1_'+k);if(k!=='setting')e.value=e.options[e.options.length-2].value;"
                           "o[k]=e.value}$('s1_composition').value='close-up';$('s1_motion').value='push in';render();return o})()" % json.dumps(COND))
        assert pick["setting"] == "in a cozy cafe" and all(pick.values()), pick
        get = lambda i: fr.evaluate("%s.map(k=>v('s%d_'+k))" % (json.dumps(COND), i))
        before2, before3 = get(2), get(3)
        assert before2 != list(pick.values())
        other = fr.evaluate("['composition','motion'].map(k=>v('s2_'+k))")
        page.wait_for_timeout(400)
        frame.locator("#shotSeg button").nth(1).click()  # 2 shots
        assert fr.evaluate("ui.shots") == 2 and get(2) == list(pick.values()), (mode, get(2))
        assert get(3) == before3  # only the added shot
        assert fr.evaluate("['composition','motion'].map(k=>v('s2_'+k))") == other  # framing and camera are the shot's own
        plain = fr.evaluate("last.plain")
        frame.locator("#bSave").click()
        assert node_run(wait_msg(page, "h3pb:save")["state"])[0] == plain
        # shot 3 copies shot 2 as it is now
        fr.evaluate("(()=>{const e=$('s2_weather');e.value=e.options[1].value;render()})()")
        frame.locator("#shotSeg button").nth(2).click()
        assert get(3) == get(2) and get(3) != get(1), (mode, get(3))
        # one undo step each; lowering the count changes no field
        page.wait_for_timeout(400)
        frame.locator("#shotSeg button").nth(0).click()
        assert fr.evaluate("ui.shots") == 1 and get(3) == get(2)
        page.wait_for_timeout(400)
        fr.evaluate("undo()")
        assert fr.evaluate("ui.shots") == 3
        # 3 -> 1 -> 3: shots that were already in use come back as they were
        kept2, kept3 = get(2), get(3)
        frame.locator("#shotSeg button").nth(0).click()
        page.wait_for_timeout(400)
        frame.locator("#shotSeg button").nth(2).click()
        assert get(2) == kept2 and get(3) == kept3 and get(2) != get(1), (mode, get(1), get(2), get(3))
        page.wait_for_timeout(400)
        fr.evaluate("undo()")
        assert fr.evaluate("ui.shots") == 1 and get(3) == get(2) != get(1)
        # two shots that were never in use, added at once: 2 from 1, then 3 from 2
        st["ui"]["shots"] = 1
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        fr.evaluate("(()=>{const e=$('s1_weather');e.value=e.options[2].value;render()})()")
        frame.locator("#shotSeg button").nth(2).click()
        assert get(2) == get(1) == get(3) and get(1)[0] == "in a cozy cafe" and get(1)[2], (mode, get(1), get(2), get(3))
    # the review's case: a saved 3-shot clip, lowered to one shot and raised again, keeps what shots 2 and 3 hold,
    # the default place included
    st = json.loads(json.dumps(PLAIN))
    st["ui"].update(mode="t2va", shots=3)
    st["vals"].update(s1_setting="in a cozy cafe", s2_setting="on a quiet beach", s3_setting="in a misty forest",
                      s2_weather="in thick fog", s3_weather="in light rain", s3_cut="7.0")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    get = lambda i: fr.evaluate("%s.map(k=>v('s%d_'+k))" % (json.dumps(COND), i))
    assert fr.evaluate("FRESH.s3_setting") == "in a misty forest"  # the hard one: shot 3's place is also the default
    want = [get(1), get(2), get(3)]
    frame.locator("#shotSeg button").nth(0).click()
    frame.locator("#shotSeg button").nth(2).click()
    assert [get(1), get(2), get(3)] == want and want[1][0] == "on a quiet beach" and want[2][2] == "in light rain", [get(1), get(2), get(3)]
    plain = fr.evaluate("last.plain")
    frame.locator("#bSave").click()
    assert node_run(wait_msg(page, "h3pb:save")["state"])[0] == plain
    # a saved one-shot clip whose shot 2 still holds an earlier choice: only the fields still at their defaults are filled
    st = json.loads(json.dumps(PLAIN))
    st["ui"].update(mode="t2va", shots=1)
    st["vals"].update(s1_weather="in light rain", s1_lighting="in neon light", s2_weather="in thick fog")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    get = lambda i: fr.evaluate("%s.map(k=>v('s%d_'+k))" % (json.dumps(COND), i))
    frame.locator("#shotSeg button").nth(1).click()
    assert get(2) == ["in a cozy cafe", "", "in thick fog", "", "in neon light"], get(2)
    # in a picture mode "(as in the picture)" is a place like any other
    st = json.loads(json.dumps(PLAIN))
    st["ui"].update(mode="i2va", shots=1)
    st["vals"].update(s1_setting=AS_PIC, s1_weather="in acid rain")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    frame.locator("#shotSeg button").nth(1).click()
    assert fr.evaluate("[v('s2_setting'),v('s2_weather')]") == [AS_PIC, "in acid rain"]  # a value from an older options file moves too
    plain = fr.evaluate("last.plain")
    frame.locator("#bSave").click()
    assert node_run(wait_msg(page, "h3pb:save")["state"])[0] == plain
    # the mode switch put "(as in the picture)" into the unused shot: it is still a fresh shot, so it takes shot 1's place
    st = json.loads(json.dumps(PLAIN))
    st["ui"].update(mode="t2va", shots=1)
    del st["vals"]["s1_setting"]
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    fr.evaluate("setMode('i2va')")
    assert fr.evaluate("[v('s1_setting'),v('s2_setting')]") == [AS_PIC, AS_PIC]
    fr.evaluate("$('s1_setting').value='in a cozy cafe';render()")
    frame.locator("#shotSeg button").nth(1).click()
    assert fr.evaluate("v('s2_setting')") == "in a cozy cafe"
    # "Same as Shot 1" copies a value the target's list lacks too
    fr.evaluate("(()=>{const e=$('s1_weather');e.append(new Option('in acid rain','in acid rain'));e.value='in acid rain';"
                "$('s2_weather').querySelectorAll('option').forEach(o=>{if(o.value==='in acid rain')o.remove()});render()})()")
    fr.evaluate("ui.shotTab=2;showShot()")
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#shot2 .ch button", has_text="Same as Shot 1").click()
    assert fr.evaluate("[v('s2_weather'),v('s2_setting')]") == ["in acid rain", "in a cozy cafe"]
    plain = fr.evaluate("last.plain")
    assert plain.count("in acid rain") == 2, plain
    frame.locator("#bSave").click()
    assert node_run(wait_msg(page, "h3pb:save")["state"])[0] == plain


def test_onscreen_text_matches_the_node(page, base):
    surfaces = ["a sign", "a neon sign", "a banner", "a label", "a poster", "a subtitle", "a phone screen", "a chalkboard"]
    st = talk("i2va", s1_motion="push in")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    assert fr.evaluate("[...$('s1_ost_on').options].map(o=>o.value)") == surfaces
    assert fr.evaluate("[v('s1_ost_on'),v('s1_ost'),v('s2_ost_on'),!!$('s3_ost')]") == ["a sign", "", "a sign", True]
    assert not fr.evaluate("'shuf' in $('s1_ost_on').dataset")  # not a random field
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#s1_ost").fill("OPEN")
    frame.locator("#s1_ost_on").select_option("a neon sign")
    plain = fr.evaluate("last.plain")
    assert ' A neon sign reading "OPEN" is clearly visible. The camera pushes in.' in plain, plain
    typed = ' Say "cheese", never $& {line} $1 '
    frame.locator("#s1_ost").fill(typed)
    frame.locator("#s1_extra").fill('The sign says "OPEN" here.')
    plain = fr.evaluate("last.plain")
    assert "A neon sign reading \"Say 'cheese', never $& {line} $1\" is clearly visible." in plain, plain
    frame.locator("#bSave").click()
    saved = wait_msg(page, "h3pb:save")["state"]
    assert saved["vals"]["s1_ost"] == typed and saved["vals"]["s1_ost_on"] == "a neon sign"
    out = node_run(saved)
    assert out[0] == plain
    mine = sorted(fr.evaluate("last.W.filter(w=>/on-screen text/.test(w[1])).map(w=>[w[1],w[0],w[2]||''])"))
    assert [m[0] for m in mine] == sorted(notes_of(out, "on-screen text")), (mine, out[6])
    assert len(mine) == 2 and mine[0][1:] == ["shots", ""] and mine[1][1:] == ["shots", "fix"], mine  # the extra-text problem; tidied text
    assert mine[0][0].startswith("Shot 1 extra text looks like dialogue in quotation marks.")
    assert mine[1][0].startswith("Shot 1 on-screen text: changed the quotation marks inside it")
    assert "negative prompt" not in out[6] and not fr.evaluate("last.W.some(w=>w[1].includes('negative prompt'))")
    # quotation marks around the whole text, per shot, Full reference too
    for mode in ("ref2va", "t2va"):
        st = talk(mode, s2_ost='"EXIT"', s2_ost_on="a banner", s1_ost="﻿\x85", s3_ost="unused shot")
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        out = node_run(st)
        assert fr.evaluate("last.plain") == out[0] and out[0].count("clearly visible") == 1, mode
        assert ' A banner reading "EXIT" is clearly visible.' in out[0]
        assert fr.evaluate("last.W.filter(w=>/on-screen text/.test(w[1])).map(w=>w[1])") == notes_of(out, "on-screen text") != []
    # an older options file without the list: one surface, the same sentence as the node's fallback
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "prompt_options.json"), encoding="utf-8") as f:
        older = json.load(f)
    del older["onscreen_text"]
    st = talk("i2va", s1_ost="OPEN")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": [], "config": older})
    assert fr.evaluate("[...$('s1_ost_on').options].map(o=>o.value)") == ["a sign"]
    assert 'A sign reading "OPEN" is clearly visible.' in fr.evaluate("last.plain")


def test_hand_edited_line_fields_match_the_node(page, base):
    """A state edited by hand: values that are not text, and white space that only one language calls white space.
    The preview equals the queued prompt before Save as well as after."""
    vals = {"s1_l1_text": 5, "s1_l1_who": "1", "s1_l2_text": "Two.", "s1_l2_who": 1,
            "s1_l3_text": "Three", "s1_l3_who": "2", "s1_l3_lang": 7, "s1_l3_off": "yes", "s1_l3_verb": 3,
            "s1_l4_text": "﻿", "s1_l4_who": "1", "s2_l1_text": "\x85\x1c", "s2_l1_who": "1",
            "s2_l2_text": "﻿Hi,\x85", "s2_l2_who": "1", "s2_l3_text": "\"\x1eYes﻿\"", "s2_l3_who": "1,2", "s2_l3_off": True,
            "s2_l4_text": None, "s2_l4_who": None, "s2_l4_lang": None,
            "s1_ost": 5, "s1_ost_on": 9, "s2_ost": "EXIT", "s2_ost_on": None}
    for mode in ("i2va", "ref2va"):
        st = talk(mode, **vals)
        del st["vals"]["s1_spk"], st["vals"]["s1_line"]
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        out = node_run(st)
        plain = fr.evaluate("last.plain")
        assert plain == out[0], (mode, plain, out[0])
        assert plain.count("<d>") == 3 and "<d>[English] Three.</d>" in plain and "<d>[English] Hi.</d>" in plain, plain
        assert "say together in an off-screen voiceover, <d>[English] Yes.</d>" in plain and 'A sign reading "EXIT"' in plain, plain
        mine = fr.evaluate("last.W.map(w=>w[1]).filter(m=>/^Shot \\d, line/.test(m))")
        assert mine == notes_of(out, r"^Shot \d, line") and len(mine) == 5, (mine, out[6])
        assert fr.evaluate("['s1_l1_text','s1_l2_who','s1_l3_lang','s1_l3_off','s1_l3_verb','s1_ost','s1_ost_on'].map(id=>v(id))") == \
            ["", "", "English", False, "says", "", "a sign"]
        frame.locator("#bSave").click()
        saved = wait_msg(page, "h3pb:save")["state"]
        assert node_run(saved)[0] == plain
    # a line break in a one-line box: the box drops it, so the node does too (before Save as well as after)
    st = talk("i2va", s1_ost="a\nb", s2_ost="\r\nEX\r\nIT\n", s1_l1_who="1", s1_l1_text="Hi.", s1_l1_lang="Eng\nlish", s2_l1_who="1",
              s2_l1_text="Yes.", s2_l1_lang="\n")
    del st["vals"]["s1_spk"], st["vals"]["s1_line"]
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    plain = fr.evaluate("last.plain")
    assert 'A sign reading "ab" is clearly visible.' in plain and 'A sign reading "EXIT" is clearly visible.' in plain, plain
    assert "<d>[English] Hi.</d>" in plain and "<d>[English] Yes.</d>" in plain, plain
    assert plain == node_run(st)[0], (plain, node_run(st)[0])
    frame.locator("#bSave").click()
    assert node_run(wait_msg(page, "h3pb:save")["state"])[0] == plain
    # the same rule for the old single-line fields
    st = talk("i2va", s1_line=5, s1_lang=7, s2_spk="S2", s2_line="﻿")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    assert fr.evaluate("last.plain") == node_run(st)[0] and "<d>" not in fr.evaluate("last.plain")


def test_stale_note_is_for_options_file_values_only(page, base):
    st = talk("i2va", s1_l1_who="9", s1_l1_verb="yells", s1_l1_text="Hi.", s2_l2_who="banana", s1_weather="in acid rain",
              s1_ost_on="a cloud")
    del st["vals"]["s1_spk"], st["vals"]["s1_line"]
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    notes = fr.evaluate("last.W.map(w=>w[1]).filter(m=>m.includes('prompt_options.json'))")
    assert sorted(n.split(" ")[0] for n in notes) == ["s1_ost_on", "s1_weather"], notes
    assert fr.evaluate("[v('s1_l1_who'),v('s1_l1_verb')]") == ["9", "yells"]  # kept as they are; the line note says what happens
    assert "Shot 1, line 1: its speaker has no identity, so it is left out." in fr.evaluate("last.W.map(w=>w[1])")
    assert fr.evaluate("last.plain") == node_run(st)[0]


def shown(fr, ids):
    """Which of these elements take up room on the page (not hidden, and no hidden ancestor)."""
    return fr.evaluate("ids=>ids.filter(id=>{const e=document.getElementById(id);return !!e&&e.getClientRects().length>0})", ids)


REF_CARDS = ["cntCard", "vidCard", "audCard", "taskCard"]
PIC_CARDS = ["picCard%d" % n for n in range(1, 10)]


def test_image_mode_refs_show_people_per_picture(page, base):
    st = talk("fl2va", subj1_source="Picture 1", subj2_source="Picture 2", subj3_identity="animal · dog",
              pic3_role="style reference", video1_role="editing source", audio1_role="reference")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    frame.locator("#tabs button[data-t=refs]").click()
    who = lambda n: fr.evaluate(f"$('picWho{n}').textContent")
    # first + last: the two frame pictures and nothing else, each with its socket and the people tied to it
    assert shown(fr, PIC_CARDS + REF_CARDS) == ["picCard1", "picCard2"]
    assert "first_frame" in card_text(fr, "#picCard1") and "last_frame" in card_text(fr, "#picCard2")
    assert who(1) == "People in this picture: Subject 1 · woman", who(1)
    assert who(2) == "People in this picture: Subject 2 · man", who(2)
    assert shown(fr, ["picWho1", "picWho2", "f_pic1_role", "f_pic2_role", "refFoot"]) == ["picWho1", "picWho2", "refFoot"]
    # the line follows the prompt's own rule (picOf): a source the mode lacks leaves Subject 1 on Picture 1, others on none
    fr.evaluate("$('subj1_source').value='Picture 5';$('subj2_source').value='Picture 1';$('subj3_source').value='Video 1';render()")
    assert who(1) == "People in this picture: Subject 1 · woman, Subject 2 · man", who(1)
    assert who(2) == "Nobody is tied to this picture yet.", who(2)
    plain = fr.evaluate("last.plain")
    assert "The two people shown in <Picture 1> keep their appearance and clothing: the woman and the man." in plain, plain
    assert "shown in <Picture 2>" not in plain and "A dog is" in plain, plain
    assert plain == node_run(fr.evaluate("stateForSave()"))[0]
    # a subject with no identity is in no picture
    fr.evaluate("$('subj2_identity').value='';render()")
    assert who(1) == "People in this picture: Subject 1 · woman", who(1)
    # first frame and last frame: one picture
    for mode, sock in (("i2va", "first_frame"), ("l2va", "last_frame")):
        fr.evaluate(f"setMode('{mode}')")
        assert shown(fr, PIC_CARDS + REF_CARDS) == ["picCard1"], mode
        assert sock in card_text(fr, "#picCard1"), mode
    # text only: a single note
    fr.evaluate("setMode('t2va')")
    assert shown(fr, PIC_CARDS + REF_CARDS + ["refFoot"]) == []
    assert [e for e in fr.evaluate("[...$('p_refs').children].filter(e=>e.getClientRects().length).map(e=>e.className)")] == ["note"]
    assert "Text only uses no pictures" in fr.evaluate("$('refNote').textContent")
    # Full reference: everything is back, undimmed, and the people line is for image modes only
    fr.evaluate("setMode('ref2va')")
    assert shown(fr, PIC_CARDS + REF_CARDS) == ["picCard1", "picCard2", "picCard3"] + REF_CARDS
    assert shown(fr, ["picWho1", "f_pic1_role", "refFoot"]) == ["f_pic1_role", "refFoot"]
    assert fr.evaluate("document.querySelectorAll('#p_refs .dim').length") == 0
    # hiding a card changes nothing that is saved
    fr.evaluate("setMode('i2va')")
    frame.locator("#bSave").click()
    vals = wait_msg(page, "h3pb:save")["state"]["vals"]
    assert [vals["pic3_role"], vals["video1_role"], vals["audio1_role"]] == ["style reference", "editing source", "reference"]


def options_file():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "prompt_options.json"), encoding="utf-8") as f:
        return json.load(f)


CFG_NOTE = ("ComfyUI reads prompt_options.json from the node folder. Edit that file and reopen the editor; "
            "changes typed here would not reach the queued prompt.")


def test_config_is_read_only_when_embedded(page, base):
    conf = options_file()
    conf["dialogue_format"] = "<d>[{lang}] {line}</d>"  # the node's own file, not the sample built into the page
    st = talk("i2va")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": [], "config": conf})
    plain = fr.evaluate("last.plain")
    assert "<d>[English] Over here.</d>" in plain
    frame.locator("#tabs button[data-t=opts]").click()
    assert json.loads(fr.evaluate("$('cfg').value")) == conf  # it shows what ComfyUI reads
    assert fr.evaluate("$('cfg').readOnly") is True
    assert CFG_NOTE in frame.locator("#p_opts .note").inner_text()
    acts = fr.evaluate("[...document.querySelectorAll('#p_opts .ch button')].filter(b=>b.getClientRects().length).map(b=>b.textContent.trim())")
    assert acts == ["Copy"], acts
    other = json.dumps(dict(conf, dialogue_format="<d>CHANGED {line}</d>"))
    same = lambda: fr.evaluate("[JSON.stringify(cfg), $('cfg').value, last.plain]")
    before = same()
    # typing and pasting
    frame.locator("#cfg").click()
    page.keyboard.press("Control+A")
    page.keyboard.insert_text(other)
    page.keyboard.type("x")
    page.wait_for_timeout(700)  # past the 450 ms the page waits before it applies typed config
    assert same() == before
    # undo and redo in the box
    page.keyboard.press("Control+Z")
    page.keyboard.press("Control+Shift+Z")
    page.wait_for_timeout(700)
    assert same() == before
    # the hidden buttons, pressed by a script
    fr.evaluate("document.querySelectorAll('#p_opts .ch button').forEach(b=>{if(!b.getClientRects().length)b.click()})")
    page.wait_for_timeout(700)
    assert same() == before
    # text put into the box by a script and announced as typing does not reach cfg either
    fr.evaluate("o=>{$('cfg').value=o;$('cfg').dispatchEvent(new Event('input',{bubbles:true}));onCfg()}", other)
    page.wait_for_timeout(700)
    assert fr.evaluate("[JSON.stringify(cfg), last.plain]") == [before[0], before[2]]
    assert fr.evaluate("last.plain") == plain and "CHANGED" not in plain
    assert fr.evaluate("$('err').textContent") == ""


def test_config_still_editable_standalone(page, base):
    page.goto(base + "/docs/index.html?packs=")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    page.click("#tabs button[data-t=opts]")
    assert page.evaluate("$('cfg').readOnly") is False
    assert "Edit it here and the dropdowns rebuild" in page.inner_text("#p_opts .note")
    acts = page.evaluate("[...document.querySelectorAll('#p_opts .ch button')].filter(b=>b.getClientRects().length).map(b=>b.textContent.trim())")
    assert acts == ["Tidy", "Copy", "Sample"], acts
    conf = options_file()
    conf["fields"]["setting"] = ["on the far side of the moon"]
    page.fill("#cfg", json.dumps(conf))
    page.wait_for_function("cfg.fields.setting.length===1")
    assert page.evaluate("[...$('s1_setting').options].map(o=>o.value)")[:2] == ["(as in the picture)", "on the far side of the moon"]
    page.evaluate("$('s1_setting').value='on the far side of the moon';render()")
    assert "on the far side of the moon" in page.evaluate("last.plain")
    page.locator("#p_opts .ch button", has_text="Tidy").click()
    assert page.evaluate("$('cfg').value") == json.dumps(conf, indent=2, ensure_ascii=False)
    page.locator("#p_opts .ch button", has_text="Sample").click()
    page.wait_for_function("cfg.fields.setting.length>1")
    assert "far side of the moon" not in page.evaluate("$('cfg').value")


def test_reference_video_trim_note(page, base):
    frame, fr = open_embedded(page, base, {"state": REF, "embeddings": []})
    frame.locator("#tabs button[data-t=refs]").click()
    assert shown(fr, ["vidTrim"]) == []  # no video plugged in: nothing to say yet
    fr.evaluate("setRefCount('videos',1);render()")
    note = "ComfyUI uses only the first %s s of each reference video (the clip length), cut down to 17k+5 frames."
    assert card_text(fr, "#vidTrim") == note % "5.17"
    assert note % "5.17" in card_text(fr, "#vidCard")
    frame.locator("#tabs button[data-t=clip]").click()
    frame.locator("#lenSeg button", has_text="10s").click()
    assert fr.evaluate("$('vidTrim').textContent") == note % "10.13"
    fr.evaluate("setMode('i2va')")
    assert shown(fr, ["vidTrim", "vidCard"]) == []


# ---- Clip: the editor's own sizes (h3_core.SIZES), draft sizes, the reference picture size ----
BUDGET = "{}×{} is above H3's pixel budget (1344×768 = 1,032,192 pixels)."
SEG_ON = "id=>[...document.querySelectorAll('#'+id+' button')].filter(b=>b.classList.contains('on')).map(b=>b.textContent)"


def core_mod():
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from _load import load_core
    return load_core()


MP_CHIPS = "[...document.querySelectorAll('#mpSeg button')].map(b=>b.textContent)"
MP_NOW = "[v('tier'),v('mp'),$('mpBox').value,last.wh]"
MP_COLS = {"0.3": 0, "0.4": 1, "0.98": 2, "1": 3, "2": 4}  # the columns of tests/test_clip.py's SELECTOR table


def selector_table():
    """ComfyUI's Resolution Selector sizes at Multiple 32, as tests/test_clip.py has them written down."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import test_clip
    return test_clip.SELECTOR


def test_size_chips_and_megapixels(page, base):
    core, SELECTOR = core_mod(), selector_table()
    frame, fr = open_embedded(page, base, {"state": PLAIN, "embeddings": []})
    assert fr.evaluate("[!!$('aspect'),v('shape'),v('tier'),v('draft'),v('mp'),v('refsize'),last.wh]") == [False, "16:9", "native", "0.3", "", "match", [1344, 768]]
    assert fr.evaluate("[...document.querySelectorAll('#shapeSeg button')].map(b=>b.textContent)") == ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9", "Custom"]
    assert fr.evaluate(SEG_ON, "shapeSeg") == ["16:9"]
    # the Megapixels row stands where the Draft switch stood: Native, 0.3, 0.4, and a box for any other number
    assert shown(fr, ["shapeSeg", "mpRow", "mpSeg", "mpBox", "cwF", "chF", "refsizeRow"]) == ["shapeSeg", "mpRow", "mpSeg", "mpBox"]
    assert fr.evaluate("[!!$('tierDraft'),!!$('draftSeg'),!!$('f_tierDraft')]") == [False, False, False]
    assert fr.evaluate(MP_CHIPS) == ["Native", "0.3", "0.4"] and fr.evaluate(SEG_ON, "mpSeg") == ["Native"]
    assert fr.evaluate("[$('mpBox').type,$('mpBox').min,$('mpBox').max,$('mpBox').step,$('mpBox').value]") == ["number", "0.1", "16", "0.01", ""]
    assert "megapixels" in frame.locator("#mpRow").inner_text().lower()
    info = lambda: frame.locator("#sizeInfo").inner_text()  # noqa: E731
    assert info() == ("1344×768. Only 1344×768 is the documented native size; the other Native sizes stay within its pixel count. "
                      "0.3 and 0.4 megapixels are small sizes for quick tests."), info()
    assert fr.evaluate("[...document.querySelectorAll('#mpSeg button')].every(b=>b.title.length>20)")  # each chip says what it is for
    # a shape, a chip, the other chip, then a typed number: each is one step and one undo step
    page.wait_for_timeout(400)
    frame.locator("#shapeSeg button", has_text="1:1").click()
    assert fr.evaluate("[v('shape'),last.wh]") == ["1:1", [768, 768]] and fr.evaluate(SEG_ON, "shapeSeg") == ["1:1"]
    assert "768×768" in frame.locator("#sizeInfo").inner_text() and "768×768" in frame.locator("#words").inner_text()
    page.wait_for_timeout(400)
    frame.locator("#mpSeg button", has_text="0.3").click()
    assert fr.evaluate(MP_NOW) == ["mp", "0.3", "0.3", [576, 576]] and fr.evaluate(SEG_ON, "mpSeg") == ["0.3"]
    page.wait_for_timeout(400)
    frame.locator("#mpSeg button", has_text="0.4").click()
    assert fr.evaluate(MP_NOW) == ["mp", "0.4", "0.4", [640, 640]] and fr.evaluate(SEG_ON, "mpSeg") == ["0.4"]
    assert "640×640" in frame.locator("#sizeInfo").inner_text() and "640×640" in frame.locator("#words").inner_text()
    page.wait_for_timeout(400)
    frame.locator("#mpBox").fill("0.5")
    assert fr.evaluate(MP_NOW) == ["mp", "0.5", "0.5", [736, 736]] and fr.evaluate(SEG_ON, "mpSeg") == []  # no chip for it: the box shows it
    assert info() == "736×736, the size ComfyUI's Resolution Selector gives for 0.5 megapixels with Multiple set to 32.", info()
    page.wait_for_timeout(400)
    plain = fr.evaluate("last.plain")
    frame.locator("#bSave").click()
    saved = wait_msg(page, "h3pb:save")["state"]
    got = {k: saved["vals"].get(k) for k in ("shape", "tier", "draft", "mp", "refsize", "aspect", "mpBox", "tierDraft")}
    assert got == {"shape": "1:1", "tier": "mp", "draft": "0.3", "mp": "0.5", "refsize": "match", "aspect": None, "mpBox": None, "tierDraft": None}, got
    out = node_run(saved)
    assert out[0] == plain and out[4:6] == (736, 736) and out[7] == "match", out[4:]
    for want in ([640, 640], [576, 576], [768, 768], [1344, 768]):
        fr.evaluate("undo()")
        assert fr.evaluate("last.wh") == want, (want, fr.evaluate("last.wh"))
    assert fr.evaluate("[v('shape'),v('tier'),v('mp'),$('mpBox').value]") == ["16:9", "native", "", ""]  # the box follows an undo too
    assert fr.evaluate(SEG_ON, "shapeSeg") == ["16:9"] and fr.evaluate(SEG_ON, "mpSeg") == ["Native"]
    # every cell is the node's size for the same saved state: native, megapixels, and the draft sizes of earlier versions
    cells = fr.evaluate("""(()=>{const out=[];for(const sh of SHAPES.filter(x=>x!=='custom'))
      for(const[t,d,m]of[['native','0.3',''],['draft','0.4',''],['draft','0.3','2'],['mp','0.3','0.3'],['mp','0.3','0.4'],['mp','0.4','0.98'],['mp','0.3','1'],['mp','0.3','2']]){
      $('shape').value=sh;$('tier').value=t;$('draft').value=d;$('mp').value=m;render();out.push([sh,t,d,m,last.wh,stateForSave(),last.W.map(w=>w[1])])}return out})()""")
    assert len(cells) == 48
    for sh, t, d, m, wh, state, warns in cells:
        want = SELECTOR[sh][MP_COLS[m]] if t == "mp" else core.SIZES[sh]["native" if t == "native" else d]
        assert tuple(wh) == want, (sh, t, d, m, wh)
        out, over = node_run(state), wh[0] * wh[1] > 1344 * 768
        assert out[4:6] == tuple(wh), (sh, t, d, m, out[4:6])
        assert bool([w for w in warns if "pixel budget" in w]) is over and bool(notes_of(out, "pixel budget")) is over, (sh, t, m, warns)
        assert not [w for w in warns if "snapped" in w], (sh, t, m)
    assert len([c for c in cells if c[4][0] * c[4][1] > 1344 * 768]) >= 12  # 1 and 2 megapixels are above the budget in every shape
    # Native takes the number away again, and so does emptying the box
    fr.evaluate("$('shape').value='16:9';$('tier').value='mp';$('mp').value='0.4';render()")
    assert fr.evaluate(MP_NOW) == ["mp", "0.4", "0.4", [864, 480]]
    frame.locator("#mpSeg button", has_text="Native").click()
    assert fr.evaluate(MP_NOW) == ["native", "", "", [1344, 768]] and fr.evaluate(SEG_ON, "mpSeg") == ["Native"]
    frame.locator("#mpBox").fill("0.98")
    assert fr.evaluate(MP_NOW) == ["mp", "0.98", "0.98", [1344, 768]] and fr.evaluate(SEG_ON, "mpSeg") == []
    frame.locator("#mpBox").fill("")
    assert fr.evaluate(MP_NOW) == ["native", "", "", [1344, 768]] and fr.evaluate(SEG_ON, "mpSeg") == ["Native"]
    # typed key by key, the box is left alone while it is typed in ("0." comes before "0.98")
    frame.locator("#mpBox").click()
    page.keyboard.type("0.98")
    assert fr.evaluate(MP_NOW) == ["mp", "0.98", "0.98", [1344, 768]]
    # a chip's own number, typed, lights the chip
    frame.locator("#mpBox").fill("0.40")
    assert fr.evaluate("[v('tier'),v('mp'),last.wh]") == ["mp", "0.40", [864, 480]] and fr.evaluate(SEG_ON, "mpSeg") == ["0.4"]
    # outside the selector's 0.1 to 16 the nearer end is used, and the line under the row says so
    assert info() == "864×480, the size ComfyUI's Resolution Selector gives for 0.4 megapixels with Multiple set to 32.", info()
    frame.locator("#mpBox").fill("20")
    assert fr.evaluate("[v('tier'),v('mp'),last.wh]") == ["mp", "20", [5472, 3072]]
    assert info() == ("5472×3072, the size ComfyUI's Resolution Selector gives for 16 megapixels with Multiple set to 32. "
                      "The selector takes 0.1 to 16, so 16 is used."), info()
    assert node_run(fr.evaluate("stateForSave()"))[4:6] == (5472, 3072)
    frame.locator("#mpBox").fill("0.01")
    assert fr.evaluate("last.wh") == [416, 256] and info().endswith("for 0.1 megapixels with Multiple set to 32. The selector takes 0.1 to 16, so 0.1 is used."), info()
    assert node_run(fr.evaluate("stateForSave()"))[4:6] == (416, 256)
    # above the pixel budget: the same note as the node's, here too
    frame.locator("#mpBox").fill("1")
    assert fr.evaluate("last.wh") == [1376, 768] and BUDGET.format(1376, 768) in fr.evaluate("last.W.map(w=>w[1])")
    assert BUDGET.format(1376, 768) in notes_of(node_run(fr.evaluate("stateForSave()")), "pixel budget")
    frame.locator("#mpBox").fill("0.98")
    # a connected width or height input takes over its side: the line says the size, then what the megapixels alone give
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of({"width": gsrc("W", 640)})))
    assert fr.evaluate("last.wh") == [640, 768]
    assert info() == ("640×768. This node's width/height input is connected, so that side of the size comes from there. "
                      "Without it, 0.98 megapixels gives 1344×768, as in ComfyUI's Resolution Selector with Multiple set to 32."), info()
    assert node_run(fr.evaluate("stateForSave()"), width=640)[4:6] == (640, 768)
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of()))
    assert info() == "1344×768, the size ComfyUI's Resolution Selector gives for 0.98 megapixels with Multiple set to 32.", info()
    # Custom: its own width and height, no megapixels; snapped as before, with the node's sentence
    frame.locator("#shapeSeg button", has_text="Custom").click()
    assert shown(fr, ["mpRow", "mpSeg", "mpBox", "cwF", "chF"]) == ["cwF", "chF"]
    frame.locator("#cw").fill("1350")
    frame.locator("#ch").fill("770")
    assert fr.evaluate("last.wh") == [1344, 768] and info() == "1344×768. Only 1344×768 is the documented native size.", info()
    snap = "Custom size 1350×770 snapped to 1344×768 (sizes must be multiples of 32)."
    assert snap in fr.evaluate("last.W.map(w=>w[1])")
    frame.locator("#bSave").click()
    saved = wait_msg(page, "h3pb:save", 2)["state"]
    assert [saved["vals"][k] for k in ("shape", "tier", "mp")] == ["custom", "mp", "0.98"]  # kept, and ignored for a custom size
    out = node_run(saved)
    assert out[4:6] == (1344, 768) and snap in notes_of(out, "snapped"), out[4:]
    # reopening shows what was saved
    saved["vals"].update(shape="3:4", tier="mp", mp="0.4")
    frame, fr = open_embedded(page, base, {"state": saved, "embeddings": []})
    assert [fr.evaluate(SEG_ON, "shapeSeg"), fr.evaluate(SEG_ON, "mpSeg"), fr.evaluate("$('mpBox').value"), fr.evaluate("last.wh")] == \
        [["3:4"], ["0.4"], "0.4", [576, 736]]
    assert node_run(saved)[4:6] == (576, 736) and fr.evaluate("JSON.stringify(stateForSave())===LOADED")
    # the reference picture size is for Full reference only; it becomes the node's ref_image_size output
    fr.evaluate("setMode('ref2va')")
    assert shown(fr, ["refsizeRow"]) == ["refsizeRow"] and len(fr.evaluate(SEG_ON, "refsizeSeg")) == 1
    frame.locator("#refsizeSeg button").nth(1).click()
    assert fr.evaluate("v('refsize')") == "max"
    frame.locator("#bSave").click()
    saved = wait_msg(page, "h3pb:save")["state"]
    assert saved["vals"]["refsize"] == "max" and node_run(saved)[7] == "max"
    # values the editor never writes take their defaults, here as in the node, before Save as well
    for vals, want in (({"shape": "5:4", "tier": 5, "draft": 0.4}, [1344, 768]), ({"shape": 7, "tier": "draft", "draft": 0.4}, [736, 416]),
                       ({"shape": "1:1", "tier": "draft", "draft": "0.5", "refsize": True}, [576, 576]),
                       ({"shape": "1:1", "tier": "mp", "mp": 0.4}, [768, 768]), ({"shape": "1:1", "tier": "mp", "mp": "abc"}, [768, 768]),
                       ({"shape": "1:1", "tier": "mp"}, [768, 768]), ({"shape": "1:1", "tier": "MP", "mp": "0.4"}, [768, 768]),
                       ({"shape": "4:3", "tier": "mp", "mp": " 4e-1\n"}, [736, 576]), ({"shape": "5:4", "tier": "mp", "mp": "99"}, [5472, 3072]),
                       ({"shape": "1:1", "tier": "mp", "mp": "0.410400390625"}, [640, 640])):  # exactly half a step: to the even one, as in ComfyUI
        st = json.loads(json.dumps(PLAIN))
        st["vals"].update(vals)
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        out = node_run(st)
        assert fr.evaluate("last.wh") == want == list(out[4:6]) and fr.evaluate("last.plain") == out[0], (vals, fr.evaluate("last.wh"), out[4:6])
        frame.locator("#bSave").click()
        again = node_run(wait_msg(page, "h3pb:save")["state"])
        assert again[4:6] == out[4:6] and again[7] == out[7] == "match", vals


def test_earlier_draft_size_is_kept_until_another_is_picked(page, base):
    """A node saved with the Draft switch on (tier "draft") keeps its exact size. The row shows that size as one more
    chip, lit, and opening the editor changes nothing; picking anything else replaces it, and undo brings it back."""
    core = core_mod()
    for shape, draft in (("16:9", "0.4"), ("21:9", "0.3"), ("1:1", "0.4"), ("4:3", "0.4"), ("9:16", "0.3")):
        st = json.loads(json.dumps(PLAIN))
        st["vals"].update(shape=shape, tier="draft", draft=draft)
        w, h = core.SIZES[shape][draft]
        chip = f"Earlier draft {w}×{h}"
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        assert fr.evaluate("[v('tier'),v('draft'),v('mp'),$('mpBox').value,last.wh]") == ["draft", draft, "", "", [w, h]], (shape, draft)
        assert fr.evaluate(MP_CHIPS) == ["Native", "0.3", "0.4", chip] and fr.evaluate(SEG_ON, "mpSeg") == [chip]
        assert fr.evaluate("JSON.stringify(stateForSave())===LOADED")  # so Cancel does not ask
        assert node_run(st)[4:6] == (w, h) == node_run(fr.evaluate("stateForSave()"))[4:6]
        info = frame.locator("#sizeInfo").inner_text()
        assert info == f"{w}×{h}, a draft size saved by an earlier version of the node. It is kept as it is until you pick another.", info
        frame.locator("#mpSeg button", has_text="Earlier draft").click()  # the chip it is on: nothing changes
        assert fr.evaluate("[v('tier'),last.wh]") == ["draft", [w, h]] and fr.evaluate("JSON.stringify(stateForSave())===LOADED")
    # a connected input takes over its side of an earlier draft size too
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of({"height": gsrc("H", 640)})))
    assert fr.evaluate("last.wh") == [416, 640]
    assert frame.locator("#sizeInfo").inner_text() == (
        "416×640. This node's width/height input is connected, so that side of the size comes from there. "
        "Without it, the draft size saved by an earlier version is 416×736.")
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of()))
    # the last one, 9:16 at the earlier 0.3 draft (416x736): another shape keeps the earlier draft, at that shape's size
    page.wait_for_timeout(400)
    frame.locator("#shapeSeg button", has_text="16:9").click()
    assert fr.evaluate("[v('tier'),last.wh]") == ["draft", [736, 416]] and fr.evaluate(SEG_ON, "mpSeg") == ["Earlier draft 736×416"]
    fr.evaluate("$('draft').value='0.4';render()")
    assert fr.evaluate("last.wh") == [832, 480] and fr.evaluate(SEG_ON, "mpSeg") == ["Earlier draft 832×480"]
    # 0.4 megapixels is 864x480 in ComfyUI, not the earlier draft's 832x480: picking it is a change, and the extra chip goes
    page.wait_for_timeout(400)
    frame.locator("#mpSeg button", has_text="0.4").click()
    assert fr.evaluate(MP_NOW) == ["mp", "0.4", "0.4", [864, 480]]
    assert fr.evaluate(MP_CHIPS) == ["Native", "0.3", "0.4"] and fr.evaluate(SEG_ON, "mpSeg") == ["0.4"]
    assert "saved by an earlier version" not in frame.locator("#sizeInfo").inner_text()
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("[v('tier'),v('mp'),$('mpBox').value,last.wh]") == ["draft", "", "", [832, 480]]
    assert fr.evaluate(SEG_ON, "mpSeg") == ["Earlier draft 832×480"]
    # typing a number replaces it too
    frame.locator("#mpBox").fill("0.3")
    assert fr.evaluate(MP_NOW) == ["mp", "0.3", "0.3", [736, 416]] and fr.evaluate(MP_CHIPS) == ["Native", "0.3", "0.4"]
    frame.locator("#bSave").click()
    saved = wait_msg(page, "h3pb:save")["state"]
    assert [saved["vals"][k] for k in ("tier", "mp")] == ["mp", "0.3"] and node_run(saved)[4:6] == (736, 416)


def test_old_1024_square_offers_768(page, base):
    core = core_mod()
    note = BUDGET.format(1024, 1024)
    for wording in (2, None):  # saved by an earlier commit of the redesign, and saved before it
        st = json.loads(json.dumps(PLAIN))
        st["vals"].update(aspect="1:1 · 1024×1024", cw="1344", ch="768")
        st["wording"] = wording
        if wording is None:
            del st["wording"]
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        assert fr.evaluate("[v('shape'),v('cw'),v('ch'),last.wh]") == ["custom", "1024", "1024", [1024, 1024]]  # never a silent change of size
        assert fr.evaluate(SEG_ON, "shapeSeg") == ["Custom"]
        assert fr.evaluate("JSON.stringify(stateForSave())===LOADED")  # so Cancel does not ask
        assert node_run(st)[4:6] == (1024, 1024)
        warns = fr.evaluate("last.W.map(w=>[w[0],w[1],w[2]||''])")
        assert ["clip", note, ""] in warns, warns
        if wording:
            assert note in notes_of(node_run(st), "pixel budget")
        assert note in frame.locator("#warns").inner_text() and shown(fr, ["use768"]) == ["use768"]
        assert frame.locator("#use768").inner_text() == "Use 768×768"
        assert not fr.evaluate("document.querySelector('#warns button button')")  # no button inside a button
        page.wait_for_timeout(400)
        frame.locator("#use768").click()
        assert fr.evaluate("[v('shape'),v('tier'),last.wh]") == ["1:1", "native", [768, 768]]
        assert shown(fr, ["use768"]) == [] and note not in frame.locator("#warns").inner_text()
        plain = fr.evaluate("last.plain")
        frame.locator("#bSave").click()
        saved = wait_msg(page, "h3pb:save")["state"]
        out = node_run(saved)
        assert out[0] == plain and out[4:6] == (768, 768) and not notes_of(out, "pixel budget"), out[4:]
        assert "aspect" not in saved["vals"] and saved["wording"] == 4
        page.wait_for_timeout(400)
        fr.evaluate("undo()")  # one step back to the size the node had
        assert fr.evaluate("[v('shape'),last.wh]") == ["custom", [1024, 1024]] and shown(fr, ["use768"]) == ["use768"]
    # every other old choice opens on its chip, with the size it had and no note
    for label, wh in core.ASPECTS.items():
        if label.startswith("1:1"):
            continue
        st = json.loads(json.dumps(PLAIN))
        st["vals"].update(aspect=label, cw="1350", ch="770")
        del st["wording"]
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        want = list(wh or (1344, 768))
        assert fr.evaluate("last.wh") == want == list(node_run(st)[4:6]), (label, fr.evaluate("last.wh"))
        assert fr.evaluate(SEG_ON, "shapeSeg") == ["Custom" if label == "custom" else label.split(" ")[0]], label
        assert fr.evaluate("[v('cw'),v('ch')]") == ["1350", "770"]
        assert not fr.evaluate("last.W.some(w=>w[1].includes('pixel budget'))") and shown(fr, ["use768"]) == []
        frame.locator("#bSave").click()
        assert node_run(wait_msg(page, "h3pb:save")["state"])[4:6] == tuple(want), label
    # a label from nowhere was a custom size, and still is; any other size above the budget gets the note without the button
    st = json.loads(json.dumps(PLAIN))
    st["vals"].update(aspect="2:1 · 2048×1024", cw="1344", ch="800")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    out = node_run(st)
    assert fr.evaluate("last.wh") == [1344, 800] == list(out[4:6]) and fr.evaluate(SEG_ON, "shapeSeg") == ["Custom"]
    assert fr.evaluate("last.W.map(w=>w[1]).filter(m=>m.includes('pixel budget'))") == notes_of(out, "pixel budget") == [BUDGET.format(1344, 800)]
    assert shown(fr, ["use768"]) == []
    # the stand-alone page migrates an old preset the same way
    page.goto(base + "/docs/index.html?packs=")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    page.evaluate("setState({ui:{...ui},vals:{aspect:'9:16 · 768×1344'},locks:[]})")
    assert page.evaluate("[v('shape'),last.wh]") == ["9:16", [768, 1344]]


# ---- cuts as proportions, the cut strip on the Clip tab, shot tabs with add and remove ----
CUTS = "last.plain.match(/At \\d\\d:\\d\\d\\.\\d{3}/g)||[]"


def saved_run(page, frame, n=1):
    """Press Save, run the node on what was saved: -> (state, node output)."""
    frame.locator("#bSave").click()
    state = wait_msg(page, "h3pb:save", n)["state"]
    return state, node_run(state)


def drag_cut(page, frame, k, where):
    """Drag the k-th handle of the cut strip to `where` (0..1 of the strip's width, or past its ends)."""
    frame.locator("#tl").scroll_into_view_if_needed()  # the page may have scrolled to a card further down
    box, hd = frame.locator("#tl").bounding_box(), frame.locator("#tl .hd").nth(k).bounding_box()
    page.mouse.move(hd["x"] + hd["width"] / 2, hd["y"] + hd["height"] / 2)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * where, box["y"] + box["height"] / 2, steps=4)
    page.mouse.up()


def test_drag_cut_updates_proportion(page, base):
    core = core_mod()
    frame, fr = open_embedded(page, base, {"state": PLAIN, "embeddings": []})  # 243 frames, shot 2 at 4.0 s (an old cut time)
    # the old cut time became a proportion that prints the same time; the seconds box is gone
    assert fr.evaluate("[v('s2_cutp'),!!$('s2_cut'),$('s2_cutp').type]") == ["0.3951", False, "hidden"]
    assert fr.evaluate(CUTS) == ["At 00:04.000"]
    assert fr.evaluate("!!$('tl').closest('#p_clip')&&$('tl').getClientRects().length>0")  # the strip is on the Clip tab
    assert fr.evaluate("[...document.querySelectorAll('#tl .sg span')].map(e=>e.textContent)") == ["0.0\u20134.0s", "4.0\u201310.1s"]
    page.wait_for_timeout(400)
    drag_cut(page, frame, 0, 0.7)
    tenth = fr.evaluate("cutTenths(ui.len,[cutpOf(v('s2_cutp'),2,2)])[0]")
    assert tenth in (70, 71, 72), tenth  # 0.7 of 10.125 s, to the tenth under the pointer
    assert fr.evaluate("v('s2_cutp')") == core.cutp_text(tenth / 10 / (243 / 24))
    assert fr.evaluate(CUTS) == ["At " + core.mmss(tenth / 10)]
    assert fr.evaluate("$('tl').querySelector('.hd span').textContent") == "%.1fs" % (tenth / 10)
    state, out = saved_run(page, frame)
    assert "s2_cut" not in state["vals"] and state["vals"]["s2_cutp"] == fr.evaluate("v('s2_cutp')")
    assert out[0] == fr.evaluate("last.plain")
    # the proportion stays when the length changes, so the time moves with the clip
    kept = fr.evaluate("v('s2_cutp')")
    page.wait_for_timeout(400)
    frame.locator("#lenSeg button", has_text="5s").first.click()
    assert fr.evaluate("[ui.len,v('s2_cutp')]") == [124, kept]
    want = core.cut_tenths(124, [float(kept)])[0]
    assert 35 <= want <= 37 and fr.evaluate(CUTS) == ["At " + core.mmss(want / 10)]
    state, out = saved_run(page, frame, 2)
    assert out[0] == fr.evaluate("last.plain") and out[1] == 124
    # ... and the node moves it the same way when its length input says something else
    assert node_run(state)[0].count("At ") == 1
    # one undo step per change
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("[ui.len,v('s2_cutp')]") == [243, kept]
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("v('s2_cutp')") == "0.3951" and fr.evaluate(CUTS) == ["At 00:04.000"]
    # a cut cannot leave the clip or pass its neighbour
    drag_cut(page, frame, 0, 1.5)
    assert fr.evaluate(CUTS) == ["At 00:10.100"], fr.evaluate(CUTS)  # 243 frames are 10.125 s
    drag_cut(page, frame, 0, -0.5)
    assert fr.evaluate(CUTS) == ["At 00:00.100"], fr.evaluate(CUTS)
    st = json.loads(json.dumps(PLAIN))
    st["ui"]["shots"] = 3
    st["vals"].update(s2_cutp="0.3000", s3_cutp="0.6000")
    del st["vals"]["s2_cut"]
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    assert fr.evaluate(CUTS) == ["At 00:03.000", "At 00:06.100"]
    drag_cut(page, frame, 0, 0.9)
    assert fr.evaluate(CUTS) == ["At 00:06.000", "At 00:06.100"] and fr.evaluate("v('s3_cutp')") == "0.6000"
    drag_cut(page, frame, 1, 0.1)
    assert fr.evaluate(CUTS) == ["At 00:06.000", "At 00:06.100"]
    assert saved_run(page, frame)[1][0] == fr.evaluate("last.plain")
    # "Even spacing" goes back to the default: equal shots, whatever the count
    frame.locator("#evenCuts").click()
    assert fr.evaluate("[v('s2_cutp'),v('s3_cutp')]") == ["", ""] and fr.evaluate(CUTS) == ["At 00:03.400", "At 00:06.800"]
    assert saved_run(page, frame, 2)[1][0] == fr.evaluate("last.plain")
    # the stand-alone page upgrades an old preset the same way
    page.goto(base + "/docs/index.html?packs=")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    page.evaluate("setState({ui:{...ui,len:124,lenMode:'preset',shots:2},vals:{s2_cut:'2.6'},locks:[]})")
    assert page.evaluate("[v('s2_cutp')].concat(" + CUTS + ")") == ["0.5032", "At 00:02.600"]


def test_add_shot_splits_last(page, base):
    core = core_mod()
    st = json.loads(json.dumps(PLAIN))
    st["vals"].update(s2_weather="in thick fog", s2_setting="on a quiet beach", s3_l1_who="1", s3_l1_text="An old line.", s3_ost="OLD",
                      s3_extra="Old notes.", s3_weather="in light rain", s3_motion="push in")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    frame.locator("#tabs button[data-t=shots]").click()
    tabs = lambda: fr.evaluate("[...document.querySelectorAll('#shotTabs .stab')].map(e=>[e.querySelector('b').textContent,e.classList.contains('on')])")
    assert tabs() == [["Shot 1", True], ["Shot 2", False]] and shown(fr, ["shot1", "shot2", "shot3"]) == ["shot1"]
    frame.locator("#shotTab2").click()
    assert tabs() == [["Shot 1", False], ["Shot 2", True]] and shown(fr, ["shot1", "shot2", "shot3"]) == ["shot2"]
    page.wait_for_timeout(400)
    frame.locator("#shotAdd").click()
    # the new cut is halfway between the last cut and the end; the cut that was there stays
    mid = core.cutp_text((0.3951 + 1) / 2)
    assert mid == "0.6976" or mid == "0.6975"
    assert fr.evaluate("[ui.shots,ui.shotTab,v('s2_cutp'),v('s3_cutp')]") == [3, 3, "0.3951", mid]
    assert tabs() == [["Shot 1", False], ["Shot 2", False], ["Shot 3", True]] and shown(fr, ["shot1", "shot2", "shot3"]) == ["shot3"]
    # the new shot is empty, whatever its fields held, and starts in the place and conditions of the shot before
    assert fr.evaluate("['l1_who','l1_text','ost','extra','motion'].map(k=>v('s3_'+k))") == ["", "", "", "", "(none)"]
    assert fr.evaluate("%s.map(k=>v('s3_'+k))" % json.dumps(COND)) == fr.evaluate("%s.map(k=>v('s2_'+k))" % json.dumps(COND))
    assert fr.evaluate("[v('s3_setting'),v('s3_weather')]") == ["on a quiet beach", "in thick fog"]
    plain = fr.evaluate("last.plain")
    assert "An old line" not in plain and "OLD" not in plain and "Old notes" not in plain and "[Shot 3] At " in plain
    assert fr.evaluate(SEG_ON, "shotSeg") == ["3 shots"]
    state, out = saved_run(page, frame)
    assert state["ui"]["shots"] == 3 and out[0] == plain
    # one undo step
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("[ui.shots,v('s3_l1_text'),v('s3_cutp')]") == [2, "An old line.", ""]
    # from one shot: the cut is in the middle. From even default cuts: they are written down first, so they stay.
    st = json.loads(json.dumps(PLAIN))
    st["ui"]["shots"] = 1
    del st["vals"]["s2_cut"]
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    frame.locator("#tabs button[data-t=shots]").click()
    assert fr.evaluate("$('shotDel1').disabled") is True  # a clip has at least one shot
    frame.locator("#shotAdd").click()
    assert fr.evaluate("[ui.shots,v('s2_cutp'),$('shotDel1').disabled,$('shotDel2').disabled]") == [2, "0.5000", False, False]
    fr.evaluate("$('s2_cutp').value='';$('s3_cutp').value='';ui.shots=3;paintSegs();render()")
    before = fr.evaluate(CUTS)
    frame.locator("#shotAdd").click()
    assert fr.evaluate("[2,3,4].map(i=>v('s'+i+'_cutp'))") == ["0.3333", "0.6667", core.cutp_text((0.6667 + 1) / 2)]
    assert fr.evaluate(CUTS)[:2] == before and len(fr.evaluate(CUTS)) == 3
    frame.locator("#shotAdd").click()
    assert fr.evaluate("[ui.shots,cfg.max_shots,maxShots(),$('shotAdd').disabled]") == [5, 3, 5, True]
    assert fr.evaluate("document.querySelectorAll('#shotSeg button').length") == 5 and fr.evaluate(SEG_ON, "shotSeg") == ["5 shots"]
    fr.evaluate("addShot()")  # nothing past the last one
    assert fr.evaluate("ui.shots") == 5
    fr.evaluate("$('s5_l1_who').value='1';$('s5_l1_text').value='Made it.';$('s4_ost').value='FOUR';render()")
    plain = fr.evaluate("last.plain")
    assert "[Shot 5] At " in plain and "Made it." in plain.split("[Shot 5]")[1] and 'reading "FOUR"' in plain.split("[Shot 4]")[1]
    state, out = saved_run(page, frame)
    assert state["ui"]["shots"] == 5 and out[0] == plain
    # an options file from before this key still gives five shots; one that names a number gives that many
    for key, want in ((None, 5), (4, 4)):
        cfg = options_file()
        cfg.pop("editor_max_shots")
        if key:
            cfg["editor_max_shots"] = key
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": [], "config": cfg})
        assert fr.evaluate("[maxShots(),document.querySelectorAll('#shotSeg button').length,!!$('shot'+maxShots()),!!$('shot'+(maxShots()+1))]") == [want, want, True, False]


def test_removed_shot_lines_are_gone(page, base):
    st = {"v": 1, "wording": 2, "ui": {"mode": "t2va", "len": 243, "lenMode": "preset", "shots": 3},
          "vary": ["s1_weather", "s1_style", "s2_weather", "s3_weather", "s3_motion", "subj1_attire"],
          "vals": {"subj1_identity": "human \u00b7 woman", "subj2_identity": "human \u00b7 man",
                   "s2_l1_who": "2", "s2_l1_text": "Second here.", "s2_ost": "TWO", "s2_extra": "Shot two notes.",
                   "s2_weather": "in thick fog", "s2_composition": "close-up",
                   "s3_l1_who": "1", "s3_l1_text": "Third.", "s3_l2_who": "2", "s3_l2_text": "Indeed.", "s3_ost": "THREE",
                   "s3_weather": "in light rain", "s3_composition": "medium shot", "s3_subj2_here": False,
                   "s2_cutp": "0.3000", "s3_cutp": "0.6000"}}
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    plain = fr.evaluate("last.plain")
    # the man speaks first (in shot 2), so he is S1 and the woman S2
    assert "The man (S1) says: <d>[English] Second here.</d>" in plain and "The woman (S2) says: <d>[English] Third.</d>" in plain, plain
    frame.locator("#tabs button[data-t=shots]").click()
    fresh3 = "Object.keys(FRESH).filter(k=>/^s3_/.test(k)).filter(k=>String(v(k))!==String(FRESH[k]))"
    assert len(fr.evaluate(fresh3)) > 8
    page.wait_for_timeout(400)
    frame.locator("#shotDel2").click()
    plain = fr.evaluate("last.plain")
    assert fr.evaluate("[ui.shots,ui.shotTab]") == [2, 1]
    # neither the line nor a gap in the numbers: the woman now speaks first
    assert "Second here" not in plain and "TWO" not in plain and "Shot two notes" not in plain and "[Shot 3]" not in plain, plain
    assert "The woman (S1) says: <d>[English] Third.</d>" in plain and "The man (S2) says in an off" not in plain, plain
    assert "The man (S2) says: <d>[English] Indeed.</d>" in plain and "(S3)" not in plain, plain
    # the old shot 3 is shot 2 now, start time and all; the freed shot 3 is as new
    assert fr.evaluate("['l1_text','l2_text','ost','weather','composition','cutp','subj2_here'].map(k=>v('s2_'+k))") == [
        "Third.", "Indeed.", "THREE", "in light rain", "medium shot", "0.6000", False]
    assert fr.evaluate(CUTS) == ["At 00:06.100"]
    assert fr.evaluate(fresh3) == [] and fr.evaluate("v('s3_cutp')") == ""
    # the per-run marks move with their shots; the removed shot's are dropped
    assert fr.evaluate("[...locks].sort()") == ["s1_style", "s1_weather", "s2_motion", "s2_weather", "subj1_attire"]
    state = saved_run(page, frame)[0]
    assert state["ui"]["shots"] == 2 and state["vary"] == ["s1_style", "s1_weather", "s2_motion", "s2_weather", "subj1_attire"]
    fixed = lambda n: node_run(dict(saved_run(page, frame, n)[0], vary=[]))[0]  # the node's text with nothing left to chance
    assert node_run(dict(state, vary=[]))[0] == plain and "Second here" not in json.dumps(state)
    # add a shot again: it is empty
    frame.locator("#shotAdd").click()
    plain = fr.evaluate("last.plain")
    assert fr.evaluate("[ui.shots,v('s3_l1_text'),v('s3_l1_who'),v('s3_ost'),v('s3_extra')]") == [3, "", "", "", ""]
    assert "[Shot 3] At " in plain and "Second here" not in plain and plain.count("<d>") == 2 and plain.count(" reading ") == 1, plain
    assert fixed(2) == plain
    # one undo step for the add, one for the removal
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("[ui.shots,v('s2_l1_text'),v('s3_l1_text'),v('s2_cutp'),v('s3_cutp')]") == [3, "Second here.", "Third.", "0.3000", "0.6000"]
    assert fr.evaluate("[...locks].sort()") == sorted(st["vary"])
    # removing shot 1: shot 2 becomes the opening shot; the look (shot 1 only) stays
    fr.evaluate("(()=>{const e=$('s1_style');e.value=e.options[2].value;render()})()")
    style = fr.evaluate("v('s1_style')")
    frame.locator("#shotDel1").click()
    plain = fr.evaluate("last.plain")
    assert fr.evaluate("[ui.shots,v('s1_style'),v('s1_composition'),v('s1_l1_text'),v('s2_cutp'),v('s2_l1_text')]") == [
        2, style, "close-up", "Second here.", "0.6000", "Third."]
    assert fr.evaluate("[...locks].sort()") == ["s1_style", "s1_weather", "s2_motion", "s2_weather", "subj1_attire"]
    assert plain.split("description: [Shot 1] ")[1].startswith(style[0].upper() + style[1:] + ". Close-up: "), plain
    assert fixed(3) == plain
    # down to one shot: the last one cannot be removed
    frame.locator("#shotDel2").click()
    assert fr.evaluate("[ui.shots,$('shotDel1').disabled,document.querySelectorAll('#shotTabs .stab').length]") == [1, True, 1]
    fr.evaluate("removeShot(1)")
    assert fr.evaluate("ui.shots") == 1 and "Second here." in fr.evaluate("last.plain")
    # a shot hidden by lowering the count (not removed) keeps its fields, but nothing of it reaches the prompt
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    frame.locator("#shotSeg button").nth(0).click()
    plain = fr.evaluate("last.plain")
    assert "Second here" not in plain and "(S" not in plain and not fr.evaluate("last.W.some(w=>/Shot [23]/.test(w[1]))")
    assert fixed(1) == plain
    # in a picture mode a freed shot goes back to what a new shot holds there
    st2 = json.loads(json.dumps(st))
    st2["ui"]["mode"] = "i2va"
    frame, fr = open_embedded(page, base, {"state": st2, "embeddings": []})
    fr.evaluate("removeShot(3)")
    assert fr.evaluate("[v('s5_composition'),v('s5_setting'),v('s3_l1_text')]") == [AS_PIC, AS_PIC, ""]
    assert fixed(1) == fr.evaluate("last.plain")
    fr.evaluate("$('s2_setting').value='on a quiet beach';addShot()")  # ... and so does an added one, apart from the place it inherits
    assert fr.evaluate("[ui.shots,v('s3_composition'),v('s3_setting'),v('s3_l1_text')]") == [3, AS_PIC, "on a quiet beach", ""]
    assert " [Shot 3] At 00:06.600, the camera cuts to a new view: on a quiet beach" in fr.evaluate("last.plain"), fr.evaluate("last.plain")
    assert fixed(2) == fr.evaluate("last.plain")


def test_trained_range_is_marked(page, base):
    frame, fr = open_embedded(page, base, {"state": PLAIN, "embeddings": []})
    texts = lambda sel: fr.evaluate("[...document.querySelectorAll(%s)].map(b=>b.textContent)" % json.dumps(sel))
    assert texts("#lenSeg button") == ["5s \u00b7 124f", "10s \u00b7 243f", "15s \u00b7 362f", "20s \u00b7 481f", "Custom"]
    # 5, 10 and 15 seconds sit inside the bracket; 20 seconds and Custom outside it
    assert texts("#lenTrained button") == ["5s \u00b7 124f", "10s \u00b7 243f", "15s \u00b7 362f"]
    assert fr.evaluate("$('lenTrainedLabel').textContent") == "H3's trained range"
    assert shown(fr, ["lenTrained", "lenTrainedLabel"]) == ["lenTrained", "lenTrainedLabel"]
    box = lambda sel: frame.locator(sel).bounding_box()
    b, inside, outside = box("#lenTrained"), box("#lenSeg button >> nth=2"), box("#lenSeg button >> nth=3")
    assert b["x"] <= inside["x"] and inside["x"] + inside["width"] <= b["x"] + b["width"] <= outside["x"], (b, inside, outside)
    assert fr.evaluate(SEG_ON, "lenSeg") == ["10s \u00b7 243f"]
    trained = "Longer than H3's trained range (~124\u2013362 frames); untested."
    for k, frames in ((0, 124), (2, 362), (3, 481), (1, 243)):
        frame.locator("#lenSeg button").nth(k).click()
        assert fr.evaluate("[ui.len,ui.lenMode]") == [frames, "preset"]
        assert fr.evaluate(SEG_ON, "lenSeg") == [texts("#lenSeg button")[k]]
        assert fr.evaluate("last.W.some(w=>w[1]===%s)" % json.dumps(trained)) == (frames > 362)
    frame.locator("#lenSeg button").nth(4).click()
    assert fr.evaluate("ui.lenMode") == "custom" and fr.evaluate(SEG_ON, "lenSeg") == ["Custom"] and shown(fr, ["customLenRow"]) == ["customLenRow"]
    # the strip under the chips is labelled in seconds for the length the preview uses; the shot tabs are on the Shots tab
    frame.locator("#lenSeg button").nth(1).click()
    assert fr.evaluate("$('tlEnd').textContent") == "10.13s"
    assert fr.evaluate("[!!$('tl').closest('#p_clip'),!!$('shotTabs').closest('#p_shots'),!!document.querySelector('#p_shots .tl')]") == [True, True, False]
    # with the length input connected the card says what happens to the cuts
    frame, fr = open_embedded(page, base, {"state": PLAIN, "embeddings": [], "wired": {"length": True}})
    assert "shot cuts keep their share of the clip" in fr.evaluate("$('lenInfo').textContent")


def test_hand_edited_cuts_match_the_node(page, base):
    """A five-shot state with cuts the editor never writes reads the same in the editor and the node, before and after Save."""
    for vals, want in (({}, ["01.000", "02.100", "03.100", "04.100"]),  # nothing saved: even spacing
                       ({"s2_cut": "1.0", "s3_cut": 2, "s4_cut": "abc", "s5_cutp": "0.9"}, ["01.000", "02.000", "03.100", "04.100"]),
                       ({"s2_cutp": 0.5, "s3_cutp": "0.2000", "s4_cutp": None}, ["01.000", "01.100", "03.100", "04.100"])):
        st = {"v": 1, "wording": 2, "ui": {"mode": "l2va", "len": 124, "lenMode": "preset", "shots": 5}, "vary": [],
              "vals": dict({"subj1_identity": "human \u00b7 woman"}, **vals)}
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        plain = fr.evaluate("last.plain")
        assert fr.evaluate(CUTS) == ["At 00:" + x for x in want], (vals, fr.evaluate(CUTS))
        assert "(from [Shot 5])" in plain and node_run(st)[0] == plain
        assert saved_run(page, frame)[1][0] == plain


def test_cut_label_does_not_cover_even_spacing(page, base):
    """A cut late in the clip: its (invisible) time label sits above the handle, where the "Even spacing" button is.
    The label must not take the click."""
    st = json.loads(json.dumps(PLAIN))
    st["vals"]["s2_cutp"] = "0.9000"
    del st["vals"]["s2_cut"]
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    assert fr.evaluate(CUTS) == ["At 00:09.100"]
    # the label does lie over the button ...
    over = """(()=>{const a=$('evenCuts').getBoundingClientRect(),b=$('tl').querySelector('.hd span').getBoundingClientRect();
      return a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom})()"""
    assert fr.evaluate(over) is True
    # ... and every point of the button still belongs to the button
    hits = fr.evaluate("""(()=>{const r=$('evenCuts').getBoundingClientRect(),bad=[];
      for(let x=r.left+4;x<r.right-4;x+=2)for(let y=r.top+4;y<r.bottom-4;y+=2){const e=document.elementFromPoint(x,y);  // inside its rounded corners
        if(!e||!e.closest('#evenCuts'))bad.push([x,y,e&&e.tagName])}
      return bad.length})()""")
    assert hits == 0, hits
    box, lab = frame.locator("#evenCuts").bounding_box(), frame.locator("#tl .hd span").bounding_box()
    x = max(box["x"] + 2, min(lab["x"] + lab["width"] / 2, box["x"] + box["width"] - 2))  # a point under the label
    page.mouse.click(x, max(box["y"] + 2, min(lab["y"] + lab["height"] / 2, box["y"] + box["height"] - 2)))
    assert fr.evaluate("v('s2_cutp')") == "" and fr.evaluate(CUTS) == ["At 00:05.100"]
    # the handle itself still drags
    drag_cut(page, frame, 0, 0.9)
    assert fr.evaluate(CUTS) == ["At 00:09.100"] and fr.evaluate("v('s2_cutp')") != ""


def test_removed_shot_marks_and_even_cuts(page, base):
    st = {"v": 1, "wording": 2, "ui": {"mode": "t2va", "len": 243, "lenMode": "preset", "shots": 3},
          "vary": ["s2_composition", "s2_weather", "s3_weather", "s3_motion", "s1_style"],
          "vals": {"subj1_identity": "human · woman"}}
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    # cuts that were never moved are even: thirds. Removing a shot keeps the cuts that stay where they are.
    assert fr.evaluate("[v('s2_cutp'),v('s3_cutp')]") == ["", ""] and fr.evaluate(CUTS) == ["At 00:03.400", "At 00:06.800"]
    fr.evaluate("removeShot(2)")
    assert fr.evaluate("[ui.shots,v('s2_cutp')]") == [2, "0.6667"] and fr.evaluate(CUTS) == ["At 00:06.800"]
    # a mark on the removed shot goes with it: the shot that moves into its place brings only its own
    assert fr.evaluate("[...locks].sort()") == ["s1_style", "s2_motion", "s2_weather"]
    assert saved_run(page, frame)[0]["vary"] == ["s1_style", "s2_motion", "s2_weather"]
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    fr.evaluate("removeShot(3)")
    assert fr.evaluate("[ui.shots,v('s2_cutp')]") == [2, "0.3333"] and fr.evaluate(CUTS) == ["At 00:03.400"]
    assert fr.evaluate("[...locks].sort()") == ["s1_style", "s2_composition", "s2_weather"]
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    fr.evaluate("removeShot(1)")  # shot 1's look has no counterpart in shot 2, so its mark stays
    assert fr.evaluate("[ui.shots,v('s2_cutp')]") == [2, "0.6667"]
    assert fr.evaluate("[...locks].sort()") == ["s1_composition", "s1_style", "s1_weather", "s2_motion", "s2_weather"]


def test_undo_keeps_text_typed_just_before_add_or_remove(page, base):
    """Typing, then adding or removing a shot before the history has noted the typing: undo brings back the shot
    count with the typed text, not with what was there before it."""
    st = json.loads(json.dumps(PLAIN))
    st["vals"].update(s2_l1_who="1", s2_l1_text="Before.")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#shotTab2").click()
    page.wait_for_timeout(400)
    frame.locator("#s2_l1_text").fill("Typed just now.")
    frame.locator("#shotDel2").click()  # well inside the 300 ms the history waits
    assert fr.evaluate("[ui.shots,v('s2_l1_text')]") == [1, ""]
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("[ui.shots,v('s2_l1_text')]") == [2, "Typed just now."]
    page.wait_for_timeout(400)
    fr.evaluate("undo()")  # the typing is its own step
    assert fr.evaluate("[ui.shots,v('s2_l1_text')]") == [2, "Before."]
    fr.evaluate("redo()")
    fr.evaluate("redo()")
    assert fr.evaluate("[ui.shots,v('s2_l1_text')]") == [1, ""]
    # the same for adding a shot
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    frame.locator("#tabs button[data-t=shots]").click()
    page.wait_for_timeout(400)
    frame.locator("#s1_extra").fill("A note typed just now.")
    frame.locator("#shotAdd").click()
    assert fr.evaluate("[ui.shots,v('s1_extra')]") == [3, "A note typed just now."]
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("[ui.shots,v('s1_extra')]") == [2, "A note typed just now."]
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("[ui.shots,v('s1_extra')]") == [2, ""]


# ---- camera and cut chips (mount, coverage, tempo) and the list of fields the user set by hand ("own") ----
MOUNTS = {"tripod": ("static shot", "(default)", "(default)", "The camera holds a static shot."),
          "dolly": ("push in", "small", "slow", "The camera slowly pushes in by a small amount."),
          "handheld": ("shake slightly", "(default)", "(default)", "The camera shakes slightly."),
          "steadicam": ("tracking shot", "(default)", "slow", "The camera slowly tracks the subject."),
          "crane": ("pedestal up", "(default)", "slow", "The camera slowly pedestals up."),
          "drone": ("arc shot", "large", "slow", "The camera slowly moves in an arc around the subject by a large amount.")}
WIDE, MED, CLOSE, OTS, LOW, HIGH = ("wide establishing shot", "medium shot", "close-up", "over-the-shoulder shot",
                                    "low-angle shot", "high-angle shot")
# coverage -> the framing of each shot, for 1, 2, 3 and 5 shots
COVERAGE = {"wide to close": {1: [MED], 2: [WIDE, CLOSE], 3: [WIDE, MED, CLOSE], 5: [WIDE, MED, MED, CLOSE, CLOSE]},
            "stay wide": {1: [WIDE], 2: [WIDE] * 2, 3: [WIDE] * 3, 5: [WIDE] * 5},
            "stay close": {1: [CLOSE], 2: [CLOSE] * 2, 3: [CLOSE] * 3, 5: [CLOSE] * 5},
            "over the shoulder": {1: [OTS], 2: [MED, OTS], 3: [MED, OTS, OTS], 5: [MED, OTS, OTS, OTS, OTS]},
            "low and high": {1: [LOW], 2: [LOW, HIGH], 3: [LOW, HIGH, LOW], 5: [LOW, HIGH, LOW, HIGH, LOW]}}
TEMPOS = {"single take": [], "calm": ["0.5000"], "dynamic": ["0.3333", "0.6667"], "chaotic": ["0.2000", "0.3500", "0.6000", "0.7500"]}
BARE = {"v": 1, "wording": 2, "ui": {"mode": "t2va", "len": 243, "lenMode": "preset", "shots": 3}, "vary": [],
        "vals": {"subj1_identity": "human · woman"}}
# a clip this editor saved with its one untouched shot: nothing in it is the user's, so a look sets everything, the shots too
# (BARE comes with three shots and no list of hand-set fields: its shots are the user's, and a mode switch keeps its defaults)
CLIP = dict(BARE, ui=dict(BARE["ui"], shots=1), own=[])
COMPS = "range(ui.shots).map(i=>v('s'+i+'_composition'))"
CUTPS = "range(ui.shots).slice(1).map(i=>v('s'+i+'_cutp'))"


def chip(frame, kind, value):
    frame.locator(f"#{kind}Seg button[data-v='{value}']").click()


def chips_on(fr):
    return fr.evaluate("['mount','coverage','tempo'].map(k=>[...document.querySelectorAll('#'+k+'Seg button.on')].map(b=>b.dataset.v))")


def test_mount_writes_camera_sentences(page, base):
    frame, fr = open_embedded(page, base, {"state": BARE, "embeddings": []})
    assert fr.evaluate("[v('mount'),v('coverage'),v('tempo'),FRESH.mount,FRESH.coverage,FRESH.tempo]") == ["", "", "custom", "", "", "custom"]
    assert fr.evaluate("[...document.querySelectorAll('#mountSeg button')].map(b=>b.dataset.v)") == list(MOUNTS)
    assert fr.evaluate("!!$('mountSeg').closest('#p_clip')&&$('mountSeg').getClientRects().length>0")
    assert chips_on(fr) == [[], [], ["custom"]] and "The camera" not in fr.evaluate("last.plain")
    for q, (name, (motion, amp, speed, sentence)) in enumerate(MOUNTS.items()):
        chip(frame, "mount", name)
        assert fr.evaluate("v('mount')") == name and chips_on(fr)[0] == [name]
        # every shot, the ones not in use too
        assert fr.evaluate("range(maxShots()).map(i=>['motion','amp','speed'].map(k=>v('s'+i+'_'+k)))") == [[motion, amp, speed]] * 5, name
        plain = fr.evaluate("last.plain")
        shots = plain.split("description: ")[1].split("\n")[0].split("[Shot ")[1:]
        assert len(shots) == 3 and all(x.count("The camera ") == 1 and (" " + sentence) in x for x in shots), (name, plain)
        assert fr.evaluate("$('mountInfo').textContent").lower().startswith("applied to 3 of 3 shots"), fr.evaluate("$('mountInfo').textContent")
        state, out = saved_run(page, frame, q + 1)
        assert out[0] == plain and state["vals"]["mount"] == name and state["own"] == ["mount", "tempo"], state["own"]  # the chip picked by hand is the user's, and so are the three shots the state came with; the moves the chip wrote are not
    # one undo step per chip
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("[v('mount'),v('s2_motion')]") == ["crane", "pedestal up"] and chips_on(fr)[0] == ["crane"]
    fr.evaluate("redo()")
    # the chip that is on, clicked again, is off: the camera fields go back to what a new shot holds
    chip(frame, "mount", "drone")
    assert fr.evaluate("[v('mount'),v('s1_motion'),v('s1_amp'),v('s3_speed')]") == ["", "(none)", "(default)", "(default)"]
    assert "The camera" not in fr.evaluate("last.plain") and chips_on(fr)[0] == []
    # a camera move picked by hand is kept, with its own amplitude and speed, whatever mount comes after
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#shotTab2").click()
    frame.locator("#s2_motion").select_option("pan left")
    frame.locator("#tabs button[data-t=clip]").click()
    chip(frame, "mount", "dolly")
    chip(frame, "mount", "drone")
    assert fr.evaluate("['motion','amp','speed'].map(k=>v('s2_'+k))") == ["pan left", "(default)", "(default)"]
    assert fr.evaluate("['motion','amp','speed'].map(k=>v('s3_'+k))") == ["arc shot", "large", "slow"]
    assert "applied to 2 of 3 shots" in fr.evaluate("$('mountInfo').textContent").lower()
    assert fr.evaluate("getState().own") == ["mount", "s2_motion", "tempo"]
    plain = fr.evaluate("last.plain")
    assert plain.count("The camera pans left.") == 1 and plain.count(MOUNTS["drone"][3]) == 2, plain
    assert saved_run(page, frame, 7)[1][0] == plain
    # a mount name the editor does not know (a hand-edited state) is no mount
    odd = json.loads(json.dumps(BARE))
    odd["vals"].update(mount="gimbal", coverage=7, tempo="frantic")
    frame, fr = open_embedded(page, base, {"state": odd, "embeddings": []})
    assert fr.evaluate("[v('mount'),v('coverage'),v('tempo')]") == ["", "", "custom"] and fr.evaluate("last.plain") == node_run(odd)[0]


def test_coverage_same_result_any_click_order(page, base):
    import itertools
    # each coverage, for every number of shots
    frame, fr = open_embedded(page, base, {"state": BARE, "embeddings": []})
    assert fr.evaluate("[...document.querySelectorAll('#coverageSeg button')].map(b=>b.dataset.v)") == list(COVERAGE)
    for name, by_n in COVERAGE.items():
        chip(frame, "coverage", name)
        for n, want in by_n.items():
            frame.locator("#shotSeg button").nth(n - 1).click()
            assert fr.evaluate(COMPS) == want, (name, n, fr.evaluate(COMPS))
            assert n == 1 or (" the camera cuts to " + ("an " if want[1][0] in "aeiou" else "a ") + want[1] + ": ") in fr.evaluate("last.plain")
        assert node_run(fr.evaluate("stateForSave()"))[0] == fr.evaluate("last.plain")
    # the same clicks in any order give the same state, field for field
    steps = {"coverage": lambda f: chip(f, "coverage", "wide to close"), "tempo": lambda f: chip(f, "tempo", "chaotic"),
             "mount": lambda f: chip(f, "mount", "dolly"), "mode": lambda f: f.locator("#modes button[data-m=i2va]").click()}
    seen = []
    for order in list(itertools.permutations(steps))[::3]:  # 8 of the 24 orders, each step first at least once
        frame, fr = open_embedded(page, base, {"state": BARE, "embeddings": []})
        for k in order:
            steps[k](frame)
        seen.append(fr.evaluate("JSON.stringify(getState())"))
        assert seen[-1] == seen[0], order
    st = json.loads(seen[0])
    assert st["ui"]["shots"] == 5 and st["ui"]["mode"] == "i2va" and st["own"] == ["coverage", "mount", "tempo"]
    # in a picture mode coverage leaves shot 1 to the picture
    assert [st["vals"][f"s{i}_composition"] for i in range(1, 6)] == [AS_PIC, MED, MED, CLOSE, CLOSE]
    assert [st["vals"][f"s{i}_cutp"] for i in range(2, 6)] == TEMPOS["chaotic"] and st["vals"]["s4_motion"] == "push in"
    assert "applied to 4 of 5 shots" in fr.evaluate("$('coverageInfo').textContent").lower()
    assert node_run(fr.evaluate("stateForSave()"))[0] == fr.evaluate("last.plain")
    # ... unless shot 1's framing was picked by hand; out of the picture mode shot 1 follows the chip again
    frame.locator("#modes button[data-m=t2va]").click()
    assert fr.evaluate(COMPS) == COVERAGE["wide to close"][5]
    frame.locator("#modes button[data-m=l2va]").click()
    assert fr.evaluate(COMPS)[0] == AS_PIC
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#shotTab1").click()
    frame.locator("#s1_composition").select_option("aerial shot")
    frame.locator("#tabs button[data-t=clip]").click()
    chip(frame, "coverage", "stay close")
    assert fr.evaluate(COMPS) == ["aerial shot"] + [CLOSE] * 4
    # two different orders of coverage, shot count and a hand-set framing
    a = fr.evaluate("JSON.stringify(getState())")
    chip(frame, "tempo", "calm")
    chip(frame, "coverage", "low and high")
    chip(frame, "tempo", "chaotic")
    chip(frame, "coverage", "stay close")
    assert fr.evaluate("JSON.stringify(getState())") == a


def test_user_framing_is_kept(page, base):
    frame, fr = open_embedded(page, base, {"state": BARE, "embeddings": []})
    chip(frame, "coverage", "wide to close")
    assert fr.evaluate(COMPS) == [WIDE, MED, CLOSE]
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#shotTab2").click()
    frame.locator("#s2_composition").select_option("aerial shot")
    assert fr.evaluate("getState().own") == ["coverage", "s2_composition", "tempo"]
    assert fr.evaluate("$('f_s2_composition').classList.contains('own')") and not fr.evaluate("$('f_s3_composition').classList.contains('own')")
    frame.locator("#tabs button[data-t=clip]").click()
    for name in ("stay close", "low and high"):  # switch coverage twice: unchanged
        chip(frame, "coverage", name)
        assert fr.evaluate(COMPS) == [COVERAGE[name][3][0], "aerial shot", COVERAGE[name][3][2]], name
        assert "applied to 2 of 3 shots" in fr.evaluate("$('coverageInfo').textContent").lower()
        assert "Shot 2" in fr.evaluate("$('coverageInfo').textContent")
    # ... and through a change of shot count, a mount, a mode and back
    chip(frame, "tempo", "calm")
    chip(frame, "mount", "crane")
    frame.locator("#modes button[data-m=i2va]").click()
    frame.locator("#modes button[data-m=t2va]").click()
    assert fr.evaluate(COMPS) == [LOW, "aerial shot"] and fr.evaluate("getState().own") == ["coverage", "mount", "s2_composition", "tempo"]
    state, out = saved_run(page, frame)
    assert state["own"] == ["coverage", "mount", "s2_composition", "tempo"] and out[0] == fr.evaluate("last.plain") and " an aerial shot: " in out[0]
    # the saved list comes back with the state
    frame2, fr2 = open_embedded(page, base, {"state": state, "embeddings": []})
    assert fr2.evaluate("getState().own") == ["coverage", "mount", "s2_composition", "tempo"] and fr2.evaluate("JSON.stringify(stateForSave())===LOADED")
    chip(frame2, "coverage", "stay wide")
    assert fr2.evaluate(COMPS) == [WIDE, "aerial shot"]
    # Reset: the chip takes the field back. One undo step, and undo brings the mark back with the value.
    page.wait_for_timeout(400)
    assert shown(fr2, ["camReset"]) == ["camReset"]
    frame2.locator("#camReset").click()
    assert fr2.evaluate(COMPS) == [WIDE, WIDE] and fr2.evaluate("getState().own") == ["coverage", "mount", "tempo"]
    assert not fr2.evaluate("$('f_s2_composition').classList.contains('own')")
    assert "applied to 2 of 2 shots" in fr2.evaluate("$('coverageInfo').textContent").lower()
    page.wait_for_timeout(400)
    fr2.evaluate("undo()")
    assert fr2.evaluate(COMPS) == [WIDE, "aerial shot"] and fr2.evaluate("getState().own") == ["coverage", "mount", "s2_composition", "tempo"]
    chip(frame2, "coverage", "stay close")
    assert fr2.evaluate(COMPS) == [CLOSE, "aerial shot"]
    # Reset leaves alone what no chip governs: with no mount set, a camera move picked by hand stays
    fr2.evaluate("setTab('shots')")
    frame2.locator("#shotTab1").click()
    frame2.locator("#s1_motion").select_option("pan left")
    fr2.evaluate("$('mount').value='';applyPresets();render()")
    frame2.locator("#tabs button[data-t=clip]").click()
    frame2.locator("#camReset").click()
    assert fr2.evaluate("[v('s1_motion'),getState().own]") == ["pan left", ["coverage", "mount", "s1_motion", "tempo"]] and fr2.evaluate(COMPS) == [CLOSE, CLOSE]
    # a removed shot takes its marks with it; the shot that moves up brings its own
    frame, fr = open_embedded(page, base, {"state": BARE, "embeddings": []})
    chip(frame, "coverage", "stay wide")
    frame.locator("#tabs button[data-t=shots]").click()
    for i, x in ((2, "aerial shot"), (3, "extreme close-up")):
        frame.locator(f"#shotTab{i}").click()
        frame.locator(f"#s{i}_composition").select_option(x)
    frame.locator("#shotTab3").click()
    frame.locator("#s3_motion").select_option("tilt up")
    assert fr.evaluate("getState().own") == ["coverage", "s2_composition", "s3_composition", "s3_motion", "tempo"]
    frame.locator("#shotDel2").click()
    assert fr.evaluate(COMPS) == [WIDE, "extreme close-up"] and fr.evaluate("getState().own") == ["coverage", "s2_composition", "s2_motion", "tempo"]
    frame.locator("#shotAdd").click()  # the new shot is nobody's yet: it follows the chip
    assert fr.evaluate(COMPS) == [WIDE, "extreme close-up", WIDE] and fr.evaluate("getState().own") == ["coverage", "s2_composition", "s2_motion", "tempo"]
    frame.locator("#shotDel2").click()
    assert fr.evaluate(COMPS) == [WIDE, WIDE] and fr.evaluate("getState().own") == ["coverage", "tempo"]
    assert node_run(fr.evaluate("stateForSave()"))[0] == fr.evaluate("last.plain")


def test_tempo_sets_shots_and_cuts(page, base):
    core = core_mod()
    st = json.loads(json.dumps(BARE))
    st["vals"]["s1_setting"] = "in a cozy cafe"
    st["ui"]["shots"] = 1
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    assert fr.evaluate("[...document.querySelectorAll('#tempoSeg button')].map(b=>b.dataset.v)") == list(TEMPOS) + ["custom"]
    q = 0
    for name, cuts in list(TEMPOS.items()) + [("calm", TEMPOS["calm"])]:
        chip(frame, "tempo", name)
        n = len(cuts) + 1
        assert fr.evaluate("[v('tempo'),ui.shots]") == [name, n] and fr.evaluate(CUTPS) == cuts, (name, fr.evaluate(CUTPS))
        assert chips_on(fr)[2] == [name] and fr.evaluate(SEG_ON, "shotSeg") == ["1 shot" if n == 1 else f"{n} shots"]
        assert fr.evaluate("document.querySelectorAll('#shotTabs .stab').length") == n and fr.evaluate("ui.shotTab") <= n
        want = ["At " + core.mmss(x / 10) for x in core.cut_tenths(243, [float(c) for c in cuts])]
        assert fr.evaluate(CUTS) == want, (name, fr.evaluate(CUTS))
        q += 1
        state, out = saved_run(page, frame, q)
        assert out[0] == fr.evaluate("last.plain") and state["ui"]["shots"] == n and state["vals"]["tempo"] == name
    assert fr.evaluate(CUTS) == ["At 00:05.100"]
    # shots brought in by a tempo start in the place of the shot before, like any added shot
    chip(frame, "tempo", "chaotic")
    assert fr.evaluate("range(5).map(i=>v('s'+i+'_setting'))") == ["in a cozy cafe"] * 5
    # one undo step
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("[v('tempo'),ui.shots]") == ["calm", 2] and fr.evaluate(CUTPS) == ["0.5000"] and chips_on(fr)[2] == ["calm"]
    # Custom leaves shots and cuts as they are
    chip(frame, "tempo", "custom")
    assert fr.evaluate("[v('tempo'),ui.shots]") == ["custom", 2] and fr.evaluate(CUTPS) == ["0.5000"]
    # fewer shots on offer than the tempo asks for: as many as there are, evenly spaced
    cfg = options_file()
    cfg["editor_max_shots"] = 4
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": [], "config": cfg})
    chip(frame, "tempo", "chaotic")
    assert fr.evaluate("[v('tempo'),ui.shots]") == ["chaotic", 4] and fr.evaluate(CUTPS) == ["", "", ""]
    chip(frame, "tempo", "dynamic")
    assert fr.evaluate("ui.shots") == 3 and fr.evaluate(CUTPS) == TEMPOS["dynamic"]
    # a saved tempo that no longer fits its shots and cuts (a hand-edited state) opens as Custom, and nothing moves
    odd = json.loads(json.dumps(st))
    odd["vals"].update(tempo="dynamic", s2_cutp="0.2500")
    odd["ui"]["shots"] = 2
    frame, fr = open_embedded(page, base, {"state": odd, "embeddings": []})
    assert fr.evaluate("[v('tempo'),ui.shots]") == ["custom", 2] and fr.evaluate(CUTPS) == ["0.2500"]
    chip(frame, "coverage", "stay close")
    assert fr.evaluate("ui.shots") == 2 and fr.evaluate(CUTPS) == ["0.2500"] and fr.evaluate("last.plain") == node_run(fr.evaluate("stateForSave()"))[0]


def test_drag_switches_tempo_to_custom(page, base):
    frame, fr = open_embedded(page, base, {"state": BARE, "embeddings": []})
    tempo = lambda: fr.evaluate("[v('tempo'),ui.shots]") + [chips_on(fr)[2]]
    chip(frame, "tempo", "dynamic")
    assert tempo() == ["dynamic", 3, ["dynamic"]]
    drag_cut(page, frame, 0, 0.2)
    assert tempo() == ["custom", 3, ["custom"]] and fr.evaluate(CUTPS)[1] == "0.6667" and fr.evaluate(CUTPS)[0] != "0.3333"
    chip(frame, "tempo", "dynamic")  # the chip puts its cuts back
    assert tempo() == ["dynamic", 3, ["dynamic"]] and fr.evaluate(CUTPS) == TEMPOS["dynamic"]
    frame.locator("#evenCuts").click()
    assert tempo() == ["custom", 3, ["custom"]]
    chip(frame, "tempo", "calm")
    frame.locator("#shotSeg button").nth(2).click()
    assert tempo() == ["custom", 3, ["custom"]]
    chip(frame, "tempo", "calm")
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#shotAdd").click()
    assert tempo() == ["custom", 3, ["custom"]]
    fr.evaluate("setTab('clip')")
    chip(frame, "tempo", "dynamic")
    fr.evaluate("setTab('shots')")
    frame.locator("#shotDel2").click()
    assert tempo() == ["custom", 2, ["custom"]]
    # coverage follows the number of shots through each of these
    fr.evaluate("setTab('clip')")
    chip(frame, "coverage", "wide to close")
    assert fr.evaluate(COMPS) == [WIDE, CLOSE]
    fr.evaluate("setTab('shots')")
    frame.locator("#shotAdd").click()
    assert fr.evaluate(COMPS) == [WIDE, MED, CLOSE]
    frame.locator("#shotDel1").click()
    assert fr.evaluate(COMPS) == [WIDE, CLOSE]
    fr.evaluate("setTab('clip')")
    frame.locator("#shotSeg button").nth(0).click()
    assert fr.evaluate(COMPS) == [MED]
    assert node_run(fr.evaluate("stateForSave()"))[0] == fr.evaluate("last.plain")


def test_missing_option_is_marked(page, base):
    cfg = options_file()
    comp = cfg["fields"]["composition"]
    assert OTS in comp
    cfg["fields"]["composition"] = [x for x in comp if x != OTS]  # a hand-edited options file without this framing
    frame, fr = open_embedded(page, base, {"state": BARE, "embeddings": [], "config": cfg})
    chip(frame, "coverage", "stay close")
    assert fr.evaluate(COMPS) == [CLOSE] * 3 and "applied to 3 of 3 shots" in fr.evaluate("$('coverageInfo').textContent").lower()
    chip(frame, "coverage", "over the shoulder")
    # shot 1 takes its value; shots 2 and 3 have none to take and stay as they were
    assert fr.evaluate(COMPS) == [MED, CLOSE, CLOSE], fr.evaluate(COMPS)
    info = fr.evaluate("$('coverageInfo').textContent")
    assert "applied to 1 of 3 shots" in info.lower() and OTS in info and "prompt_options.json" in info, info
    assert not fr.evaluate("[...$('s2_composition').options].some(o=>o.value===%s)" % json.dumps(OTS))
    assert fr.evaluate("getState().own") == ["coverage", "tempo"] and not fr.evaluate("last.W.some(w=>w[1].includes('prompt_options.json'))")
    assert node_run(fr.evaluate("stateForSave()"))[0] == fr.evaluate("last.plain")
    chip(frame, "coverage", "low and high")
    assert fr.evaluate(COMPS) == [LOW, HIGH, LOW] and "applied to 3 of 3 shots" in fr.evaluate("$('coverageInfo').textContent").lower()


def test_mode_switch_keeps_picked_and_loaded_fields(page, base):
    """The review's case: a field the user chose, or one that came with a loaded state, is not rewritten by the mode
    switch even when its value happens to be the default."""
    old = {"v": 1, "ui": {"mode": "i2va", "len": 124, "lenMode": "preset", "shots": 1}, "vary": [],
           "vals": {"subj1_identity": "human · woman", "s1_setting": "in a misty forest", "s1_composition": WIDE,
                    "s1_style": "cinematic live-action"}}
    frame, fr = open_embedded(page, base, {"state": old, "embeddings": []})
    three = "['s1_setting','s1_composition','s1_style'].map(v)"
    want = ["in a misty forest", WIDE, "cinematic live-action"]
    assert fr.evaluate(three) == want == fr.evaluate("['s1_setting','s1_composition','s1_style'].map(id=>FRESH[id])")
    frame.locator("h1").click()
    for key, mode in (("1", "t2va"), ("2", "i2va"), ("5", "ref2va"), ("4", "l2va"), ("2", "i2va")):
        page.keyboard.press(key)
        assert fr.evaluate("ui.mode") == mode and fr.evaluate(three) == want, (mode, fr.evaluate(three))
    plain = fr.evaluate("last.plain")
    assert "[Shot 1] Cinematic live-action. Wide establishing shot: in a misty forest." in plain, plain
    state, out = saved_run(page, frame)
    # they are held, not "set by hand": a chip or a look may still set them (test_old_state_follows_chips_and_looks)
    assert out[0] == plain and {"s1_setting", "s1_composition", "s1_style"} <= set(state["held"]) and state["own"] == []
    # opening a state rewrites nothing, the shots not in use included
    assert fr.evaluate("['s2_setting','s2_composition','s3_setting'].map(v)") == ["in a misty forest", WIDE, "in a misty forest"]
    # an old picture-mode state keeps its shot 1 through a change of shot count too (its fields count as the user's)
    bare = json.loads(json.dumps(old))
    bare["vals"] = {"subj1_identity": "human · woman"}
    frame, fr = open_embedded(page, base, {"state": bare, "embeddings": []})
    before = fr.evaluate("last.plain")
    assert fr.evaluate(three) == want and before == node_run(dict(bare, wording=2))[0]  # the editor writes the new wording
    frame.locator("#shotSeg button").nth(1).click()
    assert fr.evaluate(three) == want and fr.evaluate("last.plain").split(" [Shot 2]")[0].split("\n\n")[1] == before.split("\n\n")[1]
    # a new node: a field picked by hand stays even when it is put back on the default; the untouched ones follow the mode
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    want = ["against a plain backdrop", MED, "cinematic live-action"]
    assert fr.evaluate("getState().own") == [] and fr.evaluate(three) == want
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#s1_composition").select_option(WIDE)
    frame.locator("#s1_composition").select_option(MED)
    frame.locator("#modes button[data-m=i2va]").click()
    assert fr.evaluate(three) == [AS_PIC, MED, AS_PIC] and fr.evaluate("getState().own") == ["s1_composition"]
    # "(as in the picture)" picked by hand is a choice for picture modes only: without a picture it gives way
    frame.locator("#s1_composition").select_option(AS_PIC)
    frame.locator("#modes button[data-m=t2va]").click()
    assert fr.evaluate(three) == want and AS_PIC not in json.dumps(fr.evaluate("getState().vals"))
    frame.locator("#modes button[data-m=fl2va]").click()
    assert fr.evaluate(three) == [AS_PIC] * 3
    # Shuffle counts as the user's doing: what it drew is not taken back by the next mode switch
    page.goto(base + "/docs/index.html?packs=")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    assert page.evaluate("getState().own") == []
    for _ in range(6):
        page.evaluate("shuffle()")
        if page.evaluate("v('s1_composition')!==FRESH.s1_composition&&v('s1_motion')!=='(none)'"):
            break
    drawn = page.evaluate("['s1_style','s1_composition','s1_setting','s1_motion'].map(v)")
    page.evaluate("setMode('i2va')")
    page.evaluate("$('mountSeg').querySelector('button[data-v=tripod]').click()")
    assert page.evaluate("['s1_style','s1_composition','s1_setting','s1_motion'].map(v)") == drawn
    # an old preset (no list of its own): what differs from the defaults is the user's, and the look, framing and place
    # it names at the defaults are held through the mode switch (the place it does not name follows the mode); a shot with no camera move in it has none to keep, so a mount applies
    page.evaluate("setState({ui:{...ui,mode:'t2va',shots:2},vals:{s1_composition:%s,s1_motion:'(none)',s2_motion:'pan left'},locks:[]})" % json.dumps(WIDE))
    assert page.evaluate("[getState().own,held.has('s1_composition'),held.has('s1_setting')]") == [["s2_motion", "tempo"], True, False]
    page.evaluate("setMode('i2va')")
    page.evaluate("$('mountSeg').querySelector('button[data-v=dolly]').click()")
    assert page.evaluate("[v('s1_composition'),v('s1_motion'),v('s1_setting'),v('s2_motion'),v('s2_amp')]") == [WIDE, "push in", AS_PIC, "pan left", "(default)"]


# ---------- look presets ----------
GOLD, OVERCAST, CANDLE, FLUO = ("with warm golden-hour light", "under soft overcast light", "in dim candlelight",
                                "under harsh fluorescent light")
LOOK_NAMES = ["Conversation", "Warm drama", "Documentary", "Neon night", "Thriller", "Dreamy", "Animated"]
MUSK = ["mus_instrumentation", "mus_tempo", "mus_rhythm", "mus_dynamics"]
LOOKV = ("({s:v('s1_style'),l:range(maxShots()).map(i=>v('s'+i+'_lighting')),a:range(maxShots()).map(i=>v('s'+i+'_atmosphere')),"
         "m:['mus_instrumentation','mus_tempo','mus_rhythm','mus_dynamics'].map(v),amb:v('snd_ambient'),nomus:v('nomus'),"
         "chips:[v('mount'),v('coverage'),v('tempo')],shots:ui.shots,look:v('look')})")


def look(frame, name):
    frame.locator(f"#lookSeg button[data-look='{name}']").click()


def expect_look(cfg, name, shots=5):
    """What one click on a look gives a new clip, from the options file's own table."""
    L, music = cfg["looks"][name], cfg["music"]
    return {"s": L["style"][0], "l": [L["lighting"][0]] * shots, "a": [L["atmosphere"][0]] * shots,
            "m": [L[k][0] if k in L else music[k[4:]][0] for k in MUSK], "amb": L["snd_ambient"][0], "nomus": L.get("nomus") is True,
            "chips": [L["mount"], L["coverage"], L["tempo"]], "shots": len(TEMPOS[L["tempo"]]) + 1, "look": name}


def node_with_cfg(cfg, state, seed=0, step=False):
    """The node's output for a state, with `cfg` as its options file."""
    import importlib
    core = core_mod()
    from _load import PKG
    UI = importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI
    real = core.cfg
    core.cfg = lambda: json.loads(json.dumps(cfg))
    try:
        return UI().run(json.dumps(state), seed, core.PICK_MODES[1 if step else 0], core.CHECKS[0])
    finally:
        core.cfg = real


def test_look_sets_everything_in_one_click(page, base):
    cfg = options_file()
    frame, fr = open_embedded(page, base, {"state": CLIP, "embeddings": []})
    assert fr.evaluate("[v('look'),FRESH.look,v('lookDice'),FRESH.lookDice]") == ["", "", True, True]
    assert fr.evaluate("[...document.querySelectorAll('#lookSeg button')].map(b=>b.dataset.look)") == LOOK_NAMES
    assert fr.evaluate("!!$('lookSeg').closest('#p_clip')&&$('lookSeg').getClientRects().length>0")
    assert shown(fr, ["lookReset", "lookDiceInfo"]) == []
    before = fr.evaluate("JSON.stringify(getState())")
    look(frame, "Warm drama")
    got = fr.evaluate(LOOKV)
    assert got == expect_look(cfg, "Warm drama"), got
    assert got["s"] == "cinematic live-action" and got["l"] == [GOLD] * 5 and got["a"] == ["with floating dust motes"] * 5
    assert got["m"] == ["soft strings", "slow tempo", "", ""] and got["amb"] == "quiet room tone" and got["nomus"] is False
    assert got["chips"] == ["dolly", "wide to close", "calm"] and got["shots"] == 2
    assert fr.evaluate(CUTPS) == ["0.5000"] and fr.evaluate(COMPS) == [WIDE, CLOSE]
    assert fr.evaluate("range(5).map(i=>v('s'+i+'_motion'))") == ["push in"] * 5
    plain = fr.evaluate("last.plain")
    assert "[Shot 1] Cinematic live-action. Wide establishing shot: " in plain and plain.count("with floating dust motes, with warm golden-hour light.") == 2
    assert plain.count("The camera slowly pushes in by a small amount.") == 2 and " the camera cuts to a close-up: " in plain
    assert "\noverall_soundscape: Quiet room tone.\n" in plain and plain.endswith("non_diegetic_music: Soft strings, slow tempo."), plain
    assert fr.evaluate("getState().own") == [] and shown(fr, ["lookReset"]) == []
    assert fr.evaluate("[...document.querySelectorAll('#lookSeg button.on')].map(b=>b.dataset.look)") == ["Warm drama"]
    assert fr.evaluate("$('lookSeg').querySelector('button.on').getAttribute('aria-pressed')") == "true"
    assert chips_on(fr) == [["dolly"], ["wide to close"], ["calm"]]
    state, out = saved_run(page, frame)
    assert out[0] == plain and state["vals"]["look"] == "Warm drama" and state["vals"]["lookDice"] is True and state["own"] == []
    # one click is one undo step
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("JSON.stringify(getState())") == before and fr.evaluate("document.querySelectorAll('#lookSeg button.on').length") == 0
    fr.evaluate("redo()")
    assert fr.evaluate(LOOKV) == got
    # every look, one after the other: the same as that look on a new clip, and the node writes the same prompt
    for q, name in enumerate(LOOK_NAMES):
        look(frame, name)
        assert fr.evaluate(LOOKV) == expect_look(cfg, name), (name, fr.evaluate(LOOKV))
        plain = fr.evaluate("last.plain")
        assert plain.endswith("non_diegetic_music: N/A") == (name in ("Conversation", "Documentary")), (name, plain)
        state, out = saved_run(page, frame, q + 2)
        assert out[0] == plain and state["own"] == [] and state["vals"]["look"] == name, (name, state["own"])
    # the result does not depend on what was clicked before
    via = fr.evaluate("(()=>{const s=getState();return JSON.stringify([s.ui,s.vals,s.own])})()")
    frame2, fr2 = open_embedded(page, base, {"state": CLIP, "embeddings": []})
    look(frame2, "Animated")
    assert fr2.evaluate("(()=>{const s=getState();return JSON.stringify([s.ui,s.vals,s.own])})()") == via
    # the look that is on, clicked again, is off: its fields and chips go back to what a new clip holds (the shots stay)
    look(frame2, "Animated")
    got = fr2.evaluate(LOOKV)
    assert got["look"] == "" and got["s"] == "cinematic live-action" and got["l"] == [""] * 5 and got["a"] == [""] * 5, got
    assert got["m"] == ["solo piano", "", "", ""] and got["amb"] == "steady rain" and got["chips"] == ["", "", "custom"] and got["shots"] == 3
    assert fr2.evaluate("getState().own") == [] and fr2.evaluate("document.querySelectorAll('#lookSeg button.on').length") == 0
    assert node_run(fr2.evaluate("stateForSave()"))[0] == fr2.evaluate("last.plain")
    # a look name the options file does not have (a hand-edited state) is no look, here and in the node
    odd = json.loads(json.dumps(BARE))
    odd["vals"].update(look="Sepia", lookDice="yes")
    frame, fr = open_embedded(page, base, {"state": odd, "embeddings": []})
    assert fr.evaluate("[v('look'),v('lookDice')]") == ["", True] and fr.evaluate("last.plain") == node_run(odd)[0]


def test_changed_chip_survives_look_switch(page, base):
    cfg = options_file()
    frame, fr = open_embedded(page, base, {"state": CLIP, "embeddings": []})
    look(frame, "Warm drama")
    chip(frame, "mount", "handheld")  # a chip, a shot's lighting, the music and the score switch, each changed by hand
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#s1_lighting").select_option(CANDLE)
    frame.locator("#tabs button[data-t=audio]").click()
    frame.locator("#mus_instrumentation").select_option("solo piano")
    frame.locator("#f_nomus").click()
    frame.locator("#tabs button[data-t=clip]").click()
    mine = ["mount", "mus_instrumentation", "nomus", "s1_lighting"]
    assert fr.evaluate("getState().own") == mine
    for name in ("Neon night", "Thriller", "Animated"):
        look(frame, name)
        got, want = fr.evaluate(LOOKV), expect_look(cfg, name)
        want["l"][0], want["m"][0], want["nomus"], want["chips"][0] = CANDLE, "solo piano", True, "handheld"
        assert got == want, (name, got)
        assert fr.evaluate("range(5).map(i=>v('s'+i+'_motion'))") == ["shake slightly"] * 5
        assert fr.evaluate("getState().own") == mine
        # the fields that are kept carry a dot, the others do not; the card says what was kept
        assert fr.evaluate("['f_s1_lighting','f_mus_instrumentation','f_nomus','f_s2_lighting','f_mus_tempo','f_s1_style'].map(id=>$(id).classList.contains('own'))") == [
            True, True, True, False, False, False]
        assert fr.evaluate("['mount','coverage','tempo'].map(k=>$(k+'Seg').closest('.camrow').classList.contains('own'))") == [True, False, False]
        info = fr.evaluate("$('lookInfo').textContent")
        assert "Shot 1 lighting" in info and "camera mount" in info and "Shot 2 lighting" not in info, info
        assert shown(fr, ["lookReset"]) == ["lookReset"]
    state, out = saved_run(page, frame)
    assert out[0] == fr.evaluate("last.plain") and state["own"] == mine and out[0].endswith("non_diegetic_music: N/A")
    assert "in dim candlelight." in out[0].split("[Shot 2]")[0] and "in dim candlelight" not in out[0].split("[Shot 2]")[1], out[0]
    # the saved marks come back with the state, and still hold
    frame, fr = open_embedded(page, base, {"state": state, "embeddings": []})
    assert fr.evaluate("getState().own") == mine and fr.evaluate("JSON.stringify(stateForSave())===LOADED")
    look(frame, "Dreamy")
    got = fr.evaluate(LOOKV)
    assert got["l"] == [CANDLE] + [GOLD] * 4 and got["chips"] == ["handheld", "stay wide", "single take"] and got["nomus"] is True, got
    # the number of shots changed by hand is a tempo of the user's own: a look switch leaves shots and cuts alone
    frame.locator("#shotSeg button").nth(2).click()
    assert fr.evaluate("[ui.shots,v('tempo')]") == [3, "custom"] and "tempo" in fr.evaluate("getState().own")
    look(frame, "Thriller")
    assert fr.evaluate("[ui.shots,v('tempo'),v('coverage')]") == [3, "custom", "low and high"] and fr.evaluate(COMPS) == [LOW, HIGH, LOW]
    assert "tempo" in fr.evaluate("$('lookInfo').textContent")
    # ... and so does a cut that was dragged
    frame2, fr2 = open_embedded(page, base, {"state": CLIP, "embeddings": []})
    look(frame2, "Animated")
    assert fr2.evaluate(CUTPS) == ["0.3333", "0.6667"]
    drag_cut(page, frame2, 0, 0.5)
    moved = fr2.evaluate(CUTPS)
    assert moved != ["0.3333", "0.6667"] and fr2.evaluate("v('tempo')") == "custom"
    look(frame2, "Conversation")
    assert fr2.evaluate("[ui.shots,v('tempo')]") == [3, "custom"] and fr2.evaluate(CUTPS) == moved
    assert node_run(fr2.evaluate("stateForSave()"))[0] == fr2.evaluate("last.plain")
    # a chip picked before any look was chosen is the user's too, also in a state saved before looks existed
    old = json.loads(json.dumps(BARE))
    old["vals"].update(mount="crane", s2_lighting=FLUO)
    for i in range(1, 6):  # as the editor saved it: the mount's move in every shot
        old["vals"].update({f"s{i}_motion": "pedestal up", f"s{i}_amp": "(default)", f"s{i}_speed": "slow"})
    old["own"], old["ui"] = [], dict(old["ui"], shots=1)  # one untouched shot: the tempo is the look's to set
    frame3, fr3 = open_embedded(page, base, {"state": old, "embeddings": []})
    look(frame3, "Warm drama")
    got = fr3.evaluate(LOOKV)
    assert got["chips"] == ["crane", "wide to close", "calm"] and got["l"] == [GOLD, FLUO, GOLD, GOLD, GOLD], got
    assert fr3.evaluate("range(2).map(i=>v('s'+i+'_motion'))") == ["pedestal up"] * 2
    # picking the look's own value again hands a chip back
    chip(frame3, "mount", "dolly")
    assert "mount" not in fr3.evaluate("getState().own")
    look(frame3, "Dreamy")
    assert fr3.evaluate("v('mount')") == "crane" and fr3.evaluate("getState().own") == ["s2_lighting"]


def test_reset_to_look(page, base):
    cfg = options_file()
    frame, fr = open_embedded(page, base, {"state": CLIP, "embeddings": []})
    assert shown(fr, ["lookReset"]) == []
    look(frame, "Neon night")
    assert shown(fr, ["lookReset"]) == []
    chip(frame, "coverage", "stay wide")
    chip(frame, "tempo", "calm")
    frame.locator("#s1_style").select_option("anime")
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#s1_atmosphere").select_option("with falling leaves")
    frame.locator("#s1_setting").select_option("in a cozy cafe")
    frame.locator("#s1_motion").select_option("pan left")
    frame.locator("#shotTab2").click()
    frame.locator("#s2_composition").select_option("aerial shot")
    frame.locator("#tabs button[data-t=audio]").click()
    frame.locator("#snd_ambient").select_option("crashing waves")
    frame.locator("#mus_rhythm").select_option("gentle waltz rhythm")
    frame.locator("#tabs button[data-t=clip]").click()
    mine = ["coverage", "mus_rhythm", "s1_atmosphere", "s1_motion", "s1_setting", "s1_style", "s2_composition", "snd_ambient", "tempo"]
    assert fr.evaluate("getState().own") == mine
    assert shown(fr, ["lookReset"]) == ["lookReset"] and frame.locator("#lookReset").inner_text().strip() == "Reset to look"
    page.wait_for_timeout(400)
    hand = fr.evaluate("JSON.stringify(getState())")
    frame.locator("#lookReset").click()
    # everything the look gives is back, the camera moves and framings its chips set included; the place is not the look's
    assert fr.evaluate(LOOKV) == expect_look(cfg, "Neon night"), fr.evaluate(LOOKV)
    assert fr.evaluate("getState().own") == ["s1_setting"] and fr.evaluate("v('s1_setting')") == "in a cozy cafe"
    assert fr.evaluate("range(3).map(i=>v('s'+i+'_motion'))") == ["tracking shot"] * 3 and fr.evaluate(COMPS) == [CLOSE] * 3
    assert shown(fr, ["lookReset"]) == [] and fr.evaluate("document.querySelectorAll('#panels .own').length") == 0
    assert saved_run(page, frame)[1][0] == fr.evaluate("last.plain")
    # one undo step, which brings the marks back with the values
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("JSON.stringify(getState())") == hand and fr.evaluate("getState().own") == mine
    assert shown(fr, ["lookReset"]) == ["lookReset"]
    # with no look there is nothing to reset to
    look(frame, "Neon night")
    assert fr.evaluate("v('look')") == "" and shown(fr, ["lookReset"]) == []
    assert fr.evaluate("[v('s1_style'),v('snd_ambient'),v('coverage')]") == ["anime", "crashing waves", "stay wide"]


def test_style_lives_in_look_card(page, base):
    state = json.loads(json.dumps(BARE))
    state["vals"]["s1_style"] = "anime"
    state["vary"] = ["s1_style"]
    frame, fr = open_embedded(page, base, {"state": state, "embeddings": []})
    assert fr.evaluate("document.querySelectorAll('#s1_style').length") == 1
    assert fr.evaluate("!!$('s1_style').closest('#lookCard')&&!!$('lookCard').closest('#p_clip')&&!$('s1_style').closest('#p_shots')")
    assert fr.evaluate("$('s1_style').getClientRects().length>0")  # on the Clip tab, which is the one that is open
    assert fr.evaluate("[...document.querySelectorAll('#shot1 select')].filter(s=>/style/.test(s.id)).length") == 0
    assert fr.evaluate("[...$('s1_style').options].map(o=>o.value)") == [AS_PIC] + options_file()["fields"]["style"]
    # the key is the same as ever: a saved style and its per-run dice load, write and save as before
    assert fr.evaluate("v('s1_style')") == "anime" and "[Shot 1] Anime. " in fr.evaluate("last.plain")
    assert fr.evaluate("[...locks]") == ["s1_style"] and fr.evaluate("$('f_s1_style').classList.contains('locked')")
    frame.locator("#f_s1_style .lock").click()
    frame.locator("#s1_style").select_option("stop-motion")
    saved, out = saved_run(page, frame)
    assert saved["vals"]["s1_style"] == "stop-motion" and saved["vary"] == [] and out[0] == fr.evaluate("last.plain") and "[Shot 1] Stop-motion. " in out[0]
    frame.locator("#f_s1_style .lock").click()
    assert saved_run(page, frame, 2)[0]["vary"] == ["s1_style"]
    seen = set()
    for _ in range(40):
        frame.locator("#shuf").click()
        seen.add(fr.evaluate("v('s1_style')"))
    assert len(seen) > 3 and AS_PIC not in seen, seen
    # an options file with an empty "looks": no look cards, and the style choice is still there
    cfg = options_file()
    cfg["looks"] = {}
    frame, fr = open_embedded(page, base, {"state": state, "embeddings": [], "config": cfg})
    assert shown(fr, ["lookBox", "lookSeg"]) == [] and shown(fr, ["s1_style", "lookCard"]) == ["s1_style", "lookCard"]
    frame.locator("#f_s1_style .lock").click()  # nothing varies, so the node writes what the editor shows
    assert fr.evaluate("last.plain") == node_with_cfg(cfg, fr.evaluate("stateForSave()"))[0] and "[Shot 1] Anime. " in fr.evaluate("last.plain")
    # an older options file without the key: the built-in looks
    del cfg["looks"]
    frame, fr = open_embedded(page, base, {"state": CLIP, "embeddings": [], "config": cfg})
    assert fr.evaluate("[...document.querySelectorAll('#lookSeg button')].map(b=>b.dataset.look)") == LOOK_NAMES
    look(frame, "Thriller")
    assert fr.evaluate(LOOKV) == expect_look(options_file(), "Thriller")
    assert fr.evaluate("last.plain") == node_with_cfg(cfg, fr.evaluate("stateForSave()"))[0]
    # the stand-alone page has the same card
    page.goto(base + "/docs/index.html?packs=")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    assert page.evaluate("!!$('s1_style').closest('#lookCard')&&$('s1_style').getClientRects().length>0")
    page.locator("#lookSeg button[data-look='Dreamy']").click()
    assert page.evaluate("[v('s1_style'),v('s1_lighting'),v('mount'),ui.shots]") == ["35mm film look", GOLD, "crane", 1]


def test_vary_count_only_counts_real_draws(page, base):
    core = core_mod()
    # stand-alone: nothing is "set to vary" there, and the page never says so
    page.goto(base + "/docs/index.html?packs=")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    assert page.evaluate("$('lockInfo').textContent") == "" and not page.is_visible("#lookDiceInfo")
    page.locator("#lookSeg button[data-look='Conversation']").click()
    assert page.evaluate("ui.shots") == 2
    info = page.evaluate("$('lookDiceInfo').textContent")
    # two shots' lighting have two values each; the style, two atmospheres and the ambience have one, so they are not drawn
    assert info == ("Shuffle and Batch draw 2 unlocked fields from this look; 4 more hold the look's only value, so they are not drawn "
                    "and not counted."), info
    assert "vary" not in info and "vary" not in page.evaluate("$('lockInfo').textContent")
    page.evaluate("toggleLock('s1_lighting')")
    assert page.evaluate("$('lookDiceInfo').textContent").startswith("Shuffle and Batch draw 1 unlocked field from this look; 4 more ")
    assert page.evaluate("$('lockInfo').textContent") == "1 locked"
    # Every combination counts the look's pools: only the style and the two lightings free -> 1 * 2 (one lighting is locked)
    total = "(()=>{locks=new Set([...document.querySelectorAll('#panels select[data-shuf]')].map(s=>s.id));%s;paintLocks();render();return String(comboSpace().total)})()"
    assert page.evaluate(total % "locks.delete('s1_style');locks.delete('s2_lighting')") == "2"
    assert page.evaluate(total % "locks.delete('s1_style');locks.delete('s2_lighting');locks.delete('s1_lighting')") == "4"
    # Shuffle stays within the look ...
    page.evaluate("(()=>{locks=new Set();paintLocks();$('s1_style').value='anime';own.add('s1_style');render()})()")
    seen = {"s1_style": set(), "s1_lighting": set(), "s2_atmosphere": set(), "snd_ambient": set(), "s1_weather": set()}
    for _ in range(40):
        page.evaluate("shuffle()")
        for k in seen:
            seen[k].add(page.evaluate(f"v('{k}')"))
    assert seen["s1_style"] == {"anime"} and seen["s1_lighting"] == {GOLD, OVERCAST}, seen  # one style in the look: not drawn, left as set
    assert seen["s2_atmosphere"] == {""} and seen["snd_ambient"] == {"quiet room tone"} and len(seen["s1_weather"]) > 4, seen
    # ... and steps through it: Batch > Every combination makes each of the look's combinations once; the style is left as set
    page.evaluate("(()=>{$('s1_style').value='anime';locks=new Set([...document.querySelectorAll('#panels select[data-shuf]')].map(s=>s.id));"
                  "['s1_style','s1_lighting','s2_lighting'].forEach(id=>locks.delete(id));bopt.mode='all';bopt.n=10;runBatch()})()")
    made = page.evaluate("batch.map(b=>[b.state.vals.s1_style,b.state.vals.s1_lighting,b.state.vals.s2_lighting].join('|'))")
    assert sorted(made) == sorted(f"anime|{a}|{b}" for a in (GOLD, OVERCAST) for b in (GOLD, OVERCAST)), made
    # ... unless the switch is off: then every option, as without a look
    page.locator("#f_lookDice").click()
    assert page.evaluate("v('lookDice')") is False
    assert page.evaluate("$('lookDiceInfo').textContent") == "Off: Shuffle and Batch draw from every option, as without a look."
    assert page.evaluate(total % "locks.delete('s1_style');locks.delete('s2_lighting')") == "48"
    page.evaluate("(()=>{locks=new Set();paintLocks();render()})()")
    styles = set()
    for _ in range(60):
        page.evaluate("shuffle()")
        styles.add(page.evaluate("v('s1_style')"))
    assert len(styles) > 3, styles

    # embedded: a field marked to vary counts only when a run really draws it
    frame, fr = open_embedded(page, base, {"state": BARE, "embeddings": []})
    look(frame, "Conversation")
    assert fr.evaluate("$('lockInfo').textContent") == ""
    assert fr.evaluate("$('lookDiceInfo').textContent") == "No field of this look is marked to vary."
    frame.locator("#s1_style").select_option("anime")
    frame.locator("#f_s1_style .lock").click()
    # only the style is marked, and the look has one style: nothing is drawn, and the page says so
    assert fr.evaluate("$('lockInfo').textContent") == "0 vary per run"
    assert fr.evaluate("$('lookDiceInfo').textContent") == "1 field marked to vary holds the look's only value, so it is not drawn and not counted."
    state, out = saved_run(page, frame)
    assert out[3] == "(nothing set to random)" and "[Shot 1] Anime. " in out[0] and out[0] == fr.evaluate("last.plain"), out[0]
    for seed in range(6):  # every seed, both pick modes: the node writes what the preview shows
        for step in (False, True):
            assert node_with_cfg(options_file(), state, seed, step)[0] == out[0], (seed, step)
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#f_s1_lighting .lock").click()
    frame.locator("#f_s1_weather .lock").click()
    frame.locator("#tabs button[data-t=clip]").click()
    assert fr.evaluate("$('lockInfo').textContent") == "2 vary per run", fr.evaluate("$('lockInfo').textContent")
    info = fr.evaluate("$('lookDiceInfo').textContent")
    assert info == ("1 field marked to vary draws from this look; 1 more holds the look's only value, so it is not drawn "
                    "and not counted."), info
    state, out = saved_run(page, frame, 2)
    assert state["vary"] == ["s1_lighting", "s1_style", "s1_weather"] and state["summary"].endswith(" · 2 vary"), state["summary"]
    assert sorted(x.split(" = ")[0] for x in out[3].split("\n")) == ["s1_lighting", "s1_weather"], out[3]
    assert "[Shot 1] Anime. " in out[0]  # the look has one style, so the style is not drawn: the node writes the one the field holds
    # Preview a run does what a run does: the style as it is, a lighting of the look, any weather
    seen = {"s1_style": set(), "s1_lighting": set(), "s1_weather": set(), "s2_lighting": set()}
    for _ in range(40):
        frame.locator("#shuf").click()
        for k in seen:
            seen[k].add(fr.evaluate(f"v('{k}')"))
    assert seen["s1_style"] == {"anime"} and seen["s1_lighting"] == {GOLD, OVERCAST} and len(seen["s1_weather"]) > 4, seen
    assert seen["s2_lighting"] == {OVERCAST}  # not marked: it is not drawn
    # the node, over many seeds and in both pick modes, stays inside what the editor shows for the field
    pool = fr.evaluate("lookPool('s1_lighting')")
    assert pool == [GOLD, OVERCAST] and fr.evaluate("lookPool('s1_style')") == ["cinematic live-action"]
    assert fr.evaluate("lookPool('s1_weather')") is None and fr.evaluate("lookPool('s1_composition')") is None
    for step in (False, True):
        got = set()
        for seed in range(40):
            o = node_with_cfg(options_file(), state, seed, step)
            got.add(dict(x.split(" = ") for x in o[3].split("\n") if " = " in x)["s1_lighting"])
            assert ("combination" in o[3].split("\n")[0]) == step
        assert got == set(pool), (step, got)
    assert node_with_cfg(options_file(), state, 0, True)[3].split("\n")[0] == "combination 1 of 16"
    assert fr.evaluate("String(comboSpace().total)") == "16"
    # the switch off: all three are real draws again, here and in the node
    frame.locator("#f_lookDice").click()
    assert fr.evaluate("$('lockInfo').textContent") == "3 vary per run"
    assert fr.evaluate("$('lookDiceInfo').textContent") == "Off: random runs draw from every option, as without a look."
    state, out = saved_run(page, frame, 3)
    assert state["vals"]["lookDice"] is False and state["summary"].endswith(" · 3 vary")
    assert sorted(x.split(" = ")[0] for x in out[3].split("\n")) == ["s1_lighting", "s1_style", "s1_weather"], out[3]
    assert fr.evaluate("String(comboSpace().total)") == "384" and node_with_cfg(options_file(), state, 0, True)[3].startswith("combination 1 of 384")
    # Vary all says how many really vary
    frame.locator("#f_lookDice").click()
    frame.locator("#varyAll").click()
    n = len([x for x in node_run(fr.evaluate("stateForSave()"))[3].split("\n") if " = " in x])  # the node's picks: no field of a shot or a subject that is not in use
    # ... and marks nothing else: not a field of a shot or a subject that is not in use, not the style that the look holds to one value
    assert fr.evaluate("locks.size") == n > 10 and fr.evaluate("$('lockInfo').textContent") == f"{n} vary per run", (n, fr.evaluate("$('lockInfo').textContent"))
    assert fr.evaluate("['s1_style','s4_weather','subj3_identity','s1_lighting','s1_weather'].map(id=>locks.has(id))") == [False, False, False, True, True]
    assert fr.evaluate("ui.shots") == 3 and fr.evaluate("[...locks].every(id=>diceUseful(id)&&!lookFixed(id))")
    assert fr.evaluate("$('toast').textContent") == f"{n} fields vary per run"


def test_look_keeps_as_pic_style_in_image_modes(page, base):
    frame, fr = open_embedded(page, base, {"state": CLIP, "embeddings": []})
    frame.locator("#modes button[data-m=i2va]").click()
    assert fr.evaluate("v('s1_style')") == AS_PIC
    look(frame, "Warm drama")
    got = fr.evaluate(LOOKV)
    assert got["s"] == AS_PIC and got["l"] == got["a"] == [AS_PIC] * 5 and got["chips"] == ["dolly", "wide to close", "calm"], got  # the light is the picture's too
    assert fr.evaluate(COMPS) == [AS_PIC, CLOSE] and fr.evaluate("getState().own") == []
    plain = fr.evaluate("last.plain")
    assert "ive-action" not in plain and "dust motes" not in plain and GOLD not in plain, plain
    assert "left to the picture" in fr.evaluate("$('lookInfo').textContent")
    assert saved_run(page, frame)[1][0] == plain
    look(frame, "Animated")
    assert fr.evaluate("v('s1_style')") == AS_PIC and "3D animated" not in fr.evaluate("last.plain").lower()
    # without an input picture the look's style is written; with one again, it is left to the picture again
    frame.locator("#modes button[data-m=t2va]").click()
    assert fr.evaluate("v('s1_style')") == "3D animated" and "[Shot 1] 3D animated. " in fr.evaluate("last.plain")
    frame.locator("#modes button[data-m=fl2va]").click()
    assert fr.evaluate("v('s1_style')") == AS_PIC and fr.evaluate("getState().own") == []
    # a style picked by hand in a picture mode is kept through looks, and Reset to look leaves it to the picture again
    frame.locator("#s1_style").select_option("anime")
    look(frame, "Thriller")
    assert fr.evaluate("v('s1_style')") == "anime" and "[Shot 1] Anime. " in fr.evaluate("last.plain")
    assert fr.evaluate("$('f_s1_style').classList.contains('own')")
    assert saved_run(page, frame, 2)[1][0] == fr.evaluate("last.plain")
    frame.locator("#lookReset").click()
    assert fr.evaluate("v('s1_style')") == AS_PIC and fr.evaluate("getState().own") == []
    # "(as in the picture)" picked by hand stays through a look as well
    frame.locator("#s1_style").select_option("stop-motion")
    frame.locator("#s1_style").select_option(AS_PIC)
    look(frame, "Dreamy")
    assert fr.evaluate("[v('s1_style'),getState().own]") == [AS_PIC, ["s1_style"]]


LIGHT = "range(maxShots()).flatMap(i=>['time_of_day','atmosphere','lighting'].map(k=>v('s'+i+'_'+k)))"


def test_picture_keeps_its_light_and_time(page, base):
    """In a picture mode the time of day, the atmosphere and the lighting are the picture's, like its look, framing and place:
    "(as in the picture)" unless set by hand, never set by a look there. The sample's "at dusk" goes too. Whatever the click
    order, the result is the same; what is set by hand is kept."""
    # Reopen an earlier saved demo with its original default time of day.
    demo = {"v": 1, "wording": 2, "vals": {"s1_time_of_day": "at dusk"}, "sample": {"s1_time_of_day": "at dusk"}, "own": []}
    frame, fr = open_embedded(page, base, {"state": demo, "embeddings": []})
    assert fr.evaluate("v('s1_time_of_day')") == "at dusk" and "at dusk" in fr.evaluate("last.plain")
    assert fr.evaluate("['s1_time_of_day','s1_atmosphere','s1_lighting','s2_lighting'].map(id=>$(id).options[0].value)") == [AS_PIC] * 4
    frame.locator("#modes button[data-m=i2va]").click()
    assert fr.evaluate(LIGHT) == [AS_PIC] * 15, fr.evaluate(LIGHT)
    plain = fr.evaluate("last.plain")
    assert "at dusk" not in plain and "as in the picture" not in plain, plain
    assert saved_run(page, frame)[1][0] == plain
    frame.locator("#modes button[data-m=t2va]").click()  # back: the sample's time again, nothing set by hand
    assert fr.evaluate("[v('s1_time_of_day'),v('s1_lighting'),getState().own]") == ["at dusk", "", []]
    # a look in a picture mode leaves them to the picture; without a picture it sets them
    frame.locator("#modes button[data-m=i2va]").click()
    look(frame, "Conversation")
    assert fr.evaluate(LIGHT) == [AS_PIC] * 15 and OVERCAST not in fr.evaluate("last.plain")
    assert "lighting and atmosphere are left to the picture" in fr.evaluate("$('lookInfo').textContent"), fr.evaluate("$('lookInfo').textContent")
    a = fr.evaluate("JSON.stringify(stateForSave())")
    frame.locator("#modes button[data-m=t2va]").click()
    assert fr.evaluate("range(5).map(i=>v('s'+i+'_lighting'))") == [OVERCAST] * 5 and fr.evaluate("v('s1_time_of_day')") == "at dusk"
    # the other order: look first, then the picture mode, gives the same state
    frame.locator("#modes button[data-m=i2va]").click()
    assert fr.evaluate("JSON.stringify(stateForSave())") == a
    # set by hand in a picture mode: kept through a look, a mode switch and back, and a new shot starts in it
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#s1_lighting").select_option("lit by neon signs")
    frame.locator("#tabs button[data-t=clip]").click()
    look(frame, "Warm drama")
    frame.locator("#modes button[data-m=fl2va]").click()
    assert fr.evaluate("[v('s1_lighting'),v('s2_lighting')]") == ["lit by neon signs", AS_PIC]
    assert "lit by neon signs" in fr.evaluate("last.plain").lower() and GOLD not in fr.evaluate("last.plain")
    fr.evaluate("setShots(1);render()")
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#shotAdd").click()
    assert fr.evaluate("[ui.shots,v('s2_lighting'),v('s2_time_of_day')]") == [2, "lit by neon signs", AS_PIC]
    assert saved_run(page, frame, 2)[1][0] == fr.evaluate("last.plain")
    # Reset to look in a picture mode hands the lighting back to the picture
    fr.evaluate("resetLook()")
    assert fr.evaluate("[v('s1_lighting'),v('s2_lighting')]") == [AS_PIC, AS_PIC]
    # a node saved with the earlier wording keeps its (empty) conditions in a picture mode: nothing turns them into the picture's
    old = {"v": 1, "ui": {"mode": "i2va", "len": 243, "lenMode": "preset", "shots": 1}, "vals": {"subj1_identity": "human \u00b7 woman"}, "vary": []}
    frame, fr = open_embedded(page, base, {"state": old, "embeddings": []})
    assert fr.evaluate("['s1_time_of_day','s1_atmosphere','s1_lighting'].map(v)") == ["", "", ""]
    look(frame, "Neon night")
    assert fr.evaluate("['s1_time_of_day','s1_atmosphere','s1_lighting'].map(v)") == ["", "", ""]


def test_look_value_missing_from_options_is_marked(page, base):
    """A hand-edited options file: a look names values the field's list no longer has. The editor never offers them, marks
    them on the card, and a random run draws exactly from what the editor shows."""
    cfg = options_file()
    cfg["fields"]["lighting"] = [x for x in cfg["fields"]["lighting"] if x != GOLD]
    cfg["looks"]["Warm drama"]["lighting"] = [GOLD, CANDLE, FLUO, "by torchlight"]
    cfg["looks"]["Warm drama"]["mus_tempo"] = ["very slow"]
    cfg["looks"]["Warm drama"]["mount"] = "gimbal"
    cfg["looks"]["Sepia"] = "brown"  # not a look
    frame, fr = open_embedded(page, base, {"state": CLIP, "embeddings": [], "config": cfg})
    assert fr.evaluate("[...document.querySelectorAll('#lookSeg button')].map(b=>b.dataset.look)") == LOOK_NAMES
    look(frame, "Warm drama")
    # the first value the list has is what the click sets; a field with none to take stays as it was; an unknown chip is no chip
    assert fr.evaluate("[v('s1_lighting'),v('s2_lighting'),v('mus_tempo'),v('mount'),v('coverage')]") == [CANDLE, CANDLE, "", "", "wide to close"]
    assert not fr.evaluate("[...$('s1_lighting').options].some(o=>o.value===%s||o.value==='by torchlight')" % json.dumps(GOLD))
    assert not fr.evaluate("[...$('mus_tempo').options].some(o=>o.value==='very slow')")
    info = fr.evaluate("$('lookInfo').textContent")
    for missing in (GOLD, "by torchlight", "very slow", "gimbal"):
        assert f'"{missing}"' in info, (missing, info)
    assert "prompt_options.json" in info and CANDLE not in info and FLUO not in info, info
    assert fr.evaluate("getState().own") == [] and not fr.evaluate("last.W.some(w=>w[1].includes('prompt_options.json'))")
    # the pools are the same list on both sides
    assert fr.evaluate("lookPool('s1_lighting')") == [CANDLE, FLUO] and fr.evaluate("lookPool('mus_tempo')") is None
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#f_s1_lighting .lock").click()
    frame.locator("#tabs button[data-t=audio]").click()
    frame.locator("#f_mus_tempo .lock").click()
    state, _ = saved_run(page, frame)
    assert node_with_cfg(cfg, state)[0].split("\n")[0] != "" and state["vary"] == ["mus_tempo", "s1_lighting"]
    for step in (False, True):
        got = {"s1_lighting": set(), "mus_tempo": set()}
        for seed in range(80):
            o = node_with_cfg(cfg, state, seed, step)
            for k, x in (p.split(" = ") for p in o[3].split("\n") if " = " in p):
                got[k].add(x)
        assert got["s1_lighting"] == {CANDLE, FLUO} and len(got["mus_tempo"]) == 4, (step, got)
    assert node_with_cfg(cfg, state, 0, True)[3].split("\n")[0] == "combination 1 of 8" and fr.evaluate("String(comboSpace().total)") == "8"
    seen = set()
    for _ in range(40):
        frame.locator("#shuf").click()
        seen.add(fr.evaluate("v('s1_lighting')"))
    assert seen == {CANDLE, FLUO}, seen
    # the preview is still the node's prompt
    fr.evaluate("(()=>{locks=new Set();paintLocks();render()})()")
    assert node_with_cfg(cfg, fr.evaluate("stateForSave()"))[0] == fr.evaluate("last.plain")


# ---------- review of the look presets: what the user set is kept, and the preview is what the node queues ----------
def test_hand_set_shots_and_cuts_survive_a_look(page, base):
    """Shots and cuts set by hand (count picker, add, remove, drag, Even spacing, the Custom chip) or loaded with a state
    are the user's with or without a look: a look clicked later drops no shot and moves no cut. Reset to look hands them back."""
    own, shots = "getState().own", "[ui.shots,v('tempo')]"
    # a new editor with its one untouched shot takes the look's tempo; shots a look made are not the user's
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    assert fr.evaluate(own) == [] and fr.evaluate("ui.shots") == 1
    look(frame, "Conversation")
    assert fr.evaluate(shots) == [2, "calm"] and fr.evaluate(own) == []
    look(frame, "Conversation")  # off again
    assert fr.evaluate(shots) == [2, "custom"] and fr.evaluate(own) == []
    look(frame, "Thriller")
    assert fr.evaluate(shots) == [5, "chaotic"] and fr.evaluate(own) == []
    # the review's case: four shots, two cuts dragged, then a look
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    frame.locator("#shotSeg button").nth(3).click()
    assert fr.evaluate(own) == ["tempo"]
    fr.evaluate("(()=>{for(const i of range(4))$('s'+i+'_ost').value='LINE '+i;render()})()")
    drag_cut(page, frame, 2, 0.9)
    drag_cut(page, frame, 1, 0.8)
    cuts = fr.evaluate(CUTPS)
    assert cuts[0] == "" and float(cuts[1]) > 0.75 and float(cuts[2]) > 0.85, cuts
    look(frame, "Conversation")
    assert fr.evaluate(shots) == [4, "custom"] and fr.evaluate(CUTPS) == cuts, (fr.evaluate(shots), fr.evaluate(CUTPS))
    plain = fr.evaluate("last.plain")
    assert all(f'"LINE {i}"' in plain for i in range(1, 5)) and "[Shot 4]" in plain, plain
    assert fr.evaluate("[v('mount'),v('coverage')]") == ["tripod", "over the shoulder"]  # the rest of the look is on
    info = fr.evaluate("$('lookInfo').textContent")
    assert info.startswith("Kept as you set them: tempo. Reset to look hands them back."), info
    assert fr.evaluate("['mount','coverage','tempo'].map(k=>$(k+'Seg').closest('.camrow').classList.contains('own'))") == [False, False, True]
    assert shown(fr, ["lookReset"]) == ["lookReset"]
    state, out = saved_run(page, frame)
    assert out[0] == plain and state["own"] == ["tempo"] and state["ui"]["shots"] == 4
    # saved and reopened: still the user's
    frame, fr = open_embedded(page, base, {"state": state, "embeddings": []})
    look(frame, "Thriller")
    assert fr.evaluate(shots) == [4, "custom"] and fr.evaluate(CUTPS) == cuts and fr.evaluate(own) == ["tempo"]
    frame.locator("#lookReset").click()
    assert fr.evaluate(shots) == [5, "chaotic"] and fr.evaluate(CUTPS) == TEMPOS["chaotic"] and fr.evaluate(own) == []
    # a loaded state with more than one shot, with no click before the look (with a list of hand-set fields, and from before it)
    for extra in ({}, {"own": []}):
        frame, fr = open_embedded(page, base, {"state": dict(BARE, **extra), "embeddings": []})
        assert fr.evaluate(own) == ["tempo"], extra
        look(frame, "Conversation")
        assert fr.evaluate(shots) == [3, "custom"] and fr.evaluate(CUTPS) == ["", ""], (extra, fr.evaluate(shots))
        assert "[Shot 3]" in fr.evaluate("last.plain") and "tempo" in fr.evaluate("$('lookInfo').textContent")
    # ... but shots that follow a tempo chip the look set are the look's, also after a reload
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    look(frame, "Animated")
    state, _ = saved_run(page, frame)
    frame, fr = open_embedded(page, base, {"state": state, "embeddings": []})
    assert fr.evaluate(own) == [] and fr.evaluate(shots) == [3, "dynamic"]
    look(frame, "Conversation")
    assert fr.evaluate(shots) == [2, "calm"]

    # every way of setting shots or cuts by hand, with no look on at the time
    def add(frame, fr):
        frame.locator("#tabs button[data-t=shots]").click()
        frame.locator("#shotAdd").click()
        return 2

    def remove(frame, fr):
        frame.locator("#shotSeg button").nth(2).click()
        frame.locator("#tabs button[data-t=shots]").click()
        frame.locator("#shotDel3").click()
        return 2

    def one_shot(frame, fr):  # down to one shot by hand: one shot it stays
        frame.locator("#shotSeg button").nth(1).click()
        frame.locator("#shotSeg button").nth(0).click()
        return 1

    def even(frame, fr):
        look(frame, "Conversation")
        look(frame, "Conversation")
        assert fr.evaluate(CUTPS) == ["0.5000"] and fr.evaluate(own) == []
        frame.locator("#evenCuts").click()
        return 2

    def custom_chip(frame, fr):  # the user's own Dynamic, then Custom: the three shots stay theirs
        chip(frame, "tempo", "dynamic")
        chip(frame, "tempo", "custom")
        return 3

    for act in (add, remove, one_shot, even, custom_chip):
        frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
        n = act(frame, fr)
        frame.locator("#tabs button[data-t=clip]").click()
        cuts = fr.evaluate(CUTPS)
        assert fr.evaluate(shots) == [n, "custom"] and fr.evaluate(own) == ["tempo"], (act.__name__, fr.evaluate(own))
        look(frame, "Thriller")
        assert fr.evaluate(shots) == [n, "custom"] and fr.evaluate(CUTPS) == cuts, (act.__name__, fr.evaluate(shots), fr.evaluate(CUTPS))
        assert fr.evaluate("v('mount')") == "handheld" and node_run(fr.evaluate("stateForSave()"))[0] == fr.evaluate("last.plain")
    # the Custom chip on a single shot hands the tempo back
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    chip(frame, "tempo", "single take")
    chip(frame, "tempo", "custom")
    assert fr.evaluate(own) == []
    look(frame, "Thriller")
    assert fr.evaluate(shots) == [5, "chaotic"]


def test_old_state_follows_chips_and_looks(page, base):
    """A state saved before the editor kept a list of hand-set fields: what it holds at the defaults follows a chip or a
    look like a new field, what differs is the user's, opening and saving rewrites nothing, and a mode switch leaves the
    loaded look, framing and place alone."""
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    fresh = {k: x for k, x in fr.evaluate("FRESH").items() if k not in ("mount", "coverage", "tempo", "look", "lookDice")}
    old = {"v": 1, "ui": {"mode": "t2va", "len": 243, "lenMode": "preset", "shots": 3}, "vary": [],
           "vals": dict(fresh, subj1_identity="human · woman")}
    frame, fr = open_embedded(page, base, {"state": old, "embeddings": []})
    assert fr.evaluate("getState().own") == ["tempo"]  # only its three shots
    chip(frame, "coverage", "stay close")
    assert fr.evaluate("$('coverageInfo').textContent") == "Applied to 3 of 3 shots.", fr.evaluate("$('coverageInfo').textContent")
    assert fr.evaluate(COMPS) == [CLOSE] * 3
    look(frame, "Animated")
    got = fr.evaluate(LOOKV)
    assert got["s"] == "3D animated" and got["l"][:3] == [OVERCAST] * 3 and got["chips"][0] == "tripod", got
    assert fr.evaluate("$('lookInfo').textContent").startswith("Kept as you set them: coverage, tempo."), fr.evaluate("$('lookInfo').textContent")
    assert node_run(fr.evaluate("stateForSave()"))[0] == fr.evaluate("last.plain")
    # what differs from the defaults is the user's
    mine = dict(old, vals=dict(old["vals"], s2_composition=MED, s1_style="anime", s3_lighting=FLUO, s1_motion="pan left"))
    frame, fr = open_embedded(page, base, {"state": mine, "embeddings": []})
    assert fr.evaluate("getState().own") == ["s1_motion", "s1_style", "s2_composition", "s3_lighting", "tempo"]
    state, out = saved_run(page, frame)
    assert {k: state["vals"][k] for k in mine["vals"]} == mine["vals"] and out[0] == fr.evaluate("last.plain")  # opening and saving rewrites nothing
    chip(frame, "coverage", "stay close")
    assert fr.evaluate("$('coverageInfo').textContent") == "Applied to 2 of 3 shots. Shot 2: set by hand."
    look(frame, "Animated")
    got = fr.evaluate(LOOKV)
    assert got["s"] == "anime" and got["l"][:3] == [OVERCAST, OVERCAST, FLUO] and fr.evaluate("v('s1_motion')") == "pan left", got
    # an old picture-mode state: the mode switch leaves its defaults alone (they are held), a chip still sets them
    pic = dict(old, ui=dict(old["ui"], mode="i2va", shots=2))
    three, want = "['s1_setting','s1_composition','s1_style','s2_setting','s2_composition'].map(v)", ["in a misty forest", WIDE, "cinematic live-action", "in a misty forest", WIDE]
    frame, fr = open_embedded(page, base, {"state": pic, "embeddings": []})
    assert fr.evaluate(three) == want and fr.evaluate("getState().own") == ["tempo"]
    assert set(fr.evaluate("getState().held")) >= {"s1_setting", "s1_composition", "s1_style", "s2_setting", "s2_composition", "s3_setting"}
    frame.locator("h1").click()
    for key in "12542":
        page.keyboard.press(key)
        assert fr.evaluate(three) == want, (key, fr.evaluate(three))
    state, out = saved_run(page, frame)
    assert {k: state["vals"][k] for k in pic["vals"]} == pic["vals"] and out[0] == fr.evaluate("last.plain") and state["own"] == ["tempo"]
    # undo keeps it: back from the mode switch, the fields are still not "set by hand"
    page.wait_for_timeout(400)
    page.keyboard.press("1")
    page.wait_for_timeout(400)
    frame.locator("#undo").click()
    assert fr.evaluate("ui.mode") == "i2va" and fr.evaluate(three) == want and fr.evaluate("getState().own") == ["tempo"]
    chip(frame, "coverage", "stay close")
    assert fr.evaluate(COMPS) == [WIDE, CLOSE], fr.evaluate(COMPS)
    assert fr.evaluate("$('coverageInfo').textContent") == "Applied to 1 of 2 shots. Shot 1: left to the picture."
    # saved by this editor and reopened: the same through the next mode switch
    frame, fr = open_embedded(page, base, {"state": state, "embeddings": []})
    assert fr.evaluate(three) == want and fr.evaluate("JSON.stringify(stateForSave())===LOADED")
    frame.locator("h1").click()
    for key in "12":
        page.keyboard.press(key)
        assert fr.evaluate(three) == want, (key, fr.evaluate(three))
    look(frame, "Animated")  # in a picture mode the style and the lighting stay as loaded: a look sets neither
    assert fr.evaluate(three)[2] == "cinematic live-action" and fr.evaluate("v('s1_lighting')") == fresh["s1_lighting"]


def test_new_shot_under_a_look_takes_the_looks_lighting(page, base):
    """A new shot starts in the place and conditions of the one before, but under a look its lighting and atmosphere are
    the look's, without a "set by hand" mark, whether the hand-set lighting of shot 1 or the look came first."""
    for hand_first in (True, False):
        frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
        if not hand_first:
            look(frame, "Warm drama")
        frame.locator("#tabs button[data-t=shots]").click()
        frame.locator("#s1_lighting").select_option(FLUO)
        frame.locator("#s1_atmosphere").select_option("with falling leaves")
        frame.locator("#tabs button[data-t=clip]").click()
        if hand_first:
            look(frame, "Warm drama")
        got = fr.evaluate("[ui.shots,v('s1_lighting'),v('s2_lighting'),v('s1_atmosphere'),v('s2_atmosphere'),getState().own]")
        assert got == [2, FLUO, GOLD, "with falling leaves", "with floating dust motes", ["s1_atmosphere", "s1_lighting"]], (hand_first, got)
        assert fr.evaluate("['f_s1_lighting','f_s2_lighting','f_s2_atmosphere'].map(id=>$(id).classList.contains('own'))") == [True, False, False]
        # a shot added by hand under the look: the same rule
        frame.locator("#tabs button[data-t=shots]").click()
        frame.locator("#shotTab2").click()
        frame.locator("#s2_lighting").select_option(CANDLE)
        frame.locator("#shotAdd").click()
        assert fr.evaluate("[ui.shots,v('s3_lighting'),getState().own]") == [3, GOLD, ["s1_atmosphere", "s1_lighting", "s2_lighting", "tempo"]], hand_first
        assert node_run(fr.evaluate("stateForSave()"))[0] == fr.evaluate("last.plain")
    # without a look the conditions are copied with their mark, as before, by both ways of adding a shot
    for way in ("#shotAdd", "#shotSeg button >> nth=1"):
        frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
        frame.locator("#tabs button[data-t=shots]").click()
        frame.locator("#s1_lighting").select_option(FLUO)
        frame.locator("#s1_setting").select_option(fr.evaluate("[...$('s1_setting').options].map(o=>o.value).filter(x=>x&&x!==FRESH.s1_setting&&x!==AS_PIC)[0]"))
        if way != "#shotAdd":
            frame.locator("#tabs button[data-t=clip]").click()
        frame.locator(way).click()
        assert fr.evaluate("[v('s2_lighting'),v('s2_setting')===v('s1_setting'),getState().own]") == [
            FLUO, True, ["s1_lighting", "s1_setting", "s2_lighting", "s2_setting", "tempo"]], way
        frame.locator("#tabs button[data-t=clip]").click()
        look(frame, "Warm drama")  # set by hand in both shots: kept
        assert fr.evaluate("[v('s1_lighting'),v('s2_lighting')]") == [FLUO, FLUO]


def test_hand_set_none_on_a_hidden_shot_is_kept(page, base):
    """A field set to its default by hand ("(none)") on a shot that is then out of use keeps it when the shot comes back,
    also after undo and redo or after saving and reopening."""
    def setup():
        frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
        look(frame, "Documentary")
        assert fr.evaluate("[ui.shots,v('s3_lighting'),FRESH.s3_lighting]") == [3, OVERCAST, ""]
        frame.locator("#tabs button[data-t=shots]").click()
        frame.locator("#shotTab3").click()
        frame.locator("#s3_lighting").select_option(value="")
        frame.locator("#tabs button[data-t=clip]").click()
        look(frame, "Conversation")
        assert fr.evaluate("[ui.shots,getState().own]") == [2, ["s3_lighting"]]
        return frame, fr

    frame, fr = setup()
    page.wait_for_timeout(400)
    frame.locator("#undo").click()
    frame.locator("#redo").click()
    assert fr.evaluate("[ui.shots,v('look'),getState().own]") == [2, "Conversation", ["s3_lighting"]]
    look(frame, "Animated")
    assert fr.evaluate("[ui.shots,v('s2_lighting'),v('s3_lighting'),getState().own]") == [3, OVERCAST, "", ["s3_lighting"]]
    frame, fr = setup()
    state, _ = saved_run(page, frame)
    frame, fr = open_embedded(page, base, {"state": state, "embeddings": []})
    look(frame, "Animated")
    assert fr.evaluate("[ui.shots,v('s2_lighting'),v('s3_lighting'),getState().own]") == [3, OVERCAST, "", ["s3_lighting"]]
    assert node_run(fr.evaluate("stateForSave()"))[0] == fr.evaluate("last.plain")
    # the same without a look: shot 2 has a lighting set by hand, shot 3 "(none)" set by hand
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    frame.locator("#shotSeg button").nth(2).click()
    frame.locator("#tabs button[data-t=shots]").click()
    for i, x in ((2, FLUO), (3, FLUO), (3, "")):
        frame.locator(f"#shotTab{i}").click()
        frame.locator(f"#s{i}_lighting").select_option(value=x)
    frame.locator("#tabs button[data-t=clip]").click()
    frame.locator("#shotSeg button").nth(1).click()
    state, _ = saved_run(page, frame)
    assert state["own"] == ["s2_lighting", "s3_lighting", "tempo"] and state["vals"]["s3_lighting"] == ""
    frame, fr = open_embedded(page, base, {"state": state, "embeddings": []})
    frame.locator("#shotSeg button").nth(2).click()
    assert fr.evaluate("[v('s2_lighting'),v('s3_lighting')]") == [FLUO, ""]


def test_undo_keeps_what_was_set_by_hand(page, base):
    """The list of hand-set fields is part of every undo step. A field set by hand to the very value the look gives is the
    user's, and nothing but that list says so: after undo and redo the next look still leaves it alone."""
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    look(frame, "Conversation")
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#s1_lighting").select_option(GOLD)
    frame.locator("#s1_lighting").select_option(OVERCAST)  # the look's own first value, by hand
    frame.locator("#tabs button[data-t=clip]").click()
    assert fr.evaluate("getState().own") == ["s1_lighting"] and fr.evaluate("$('f_s1_lighting').classList.contains('own')")
    chip(frame, "mount", "dolly")
    assert fr.evaluate("getState().own") == ["mount", "s1_lighting"]
    page.wait_for_timeout(400)
    frame.locator("#undo").click()
    assert fr.evaluate("[v('mount'),v('s1_lighting'),getState().own]") == ["tripod", OVERCAST, ["s1_lighting"]]
    assert fr.evaluate("$('f_s1_lighting').classList.contains('own')") and "Shot 1 lighting" in fr.evaluate("$('lookInfo').textContent")
    assert fr.evaluate("JSON.parse(hist[hi]).own") == ["s1_lighting"] and fr.evaluate("hist.every(s=>Array.isArray(JSON.parse(s).own))")
    look(frame, "Thriller")
    assert fr.evaluate("[v('s1_lighting'),v('s2_lighting')]") == [OVERCAST, "with hard backlight"]
    page.wait_for_timeout(400)
    frame.locator("#undo").click()
    frame.locator("#undo").click()
    frame.locator("#redo").click()
    frame.locator("#redo").click()
    assert fr.evaluate("[v('look'),v('s1_lighting'),v('s2_lighting'),getState().own]") == ["Thriller", OVERCAST, "with hard backlight", ["s1_lighting"]]
    frame.locator("#lookReset").click()
    assert fr.evaluate("[v('s1_lighting'),getState().own]") == ["with hard backlight", []]
    page.wait_for_timeout(400)
    frame.locator("#undo").click()  # Reset to look is undone with the mark
    assert fr.evaluate("[v('s1_lighting'),getState().own]") == [OVERCAST, ["s1_lighting"]]


def test_shuffle_within_a_look_is_not_set_by_hand(page, base):
    """Stand-alone Shuffle under a look with "Shuffle stays within the look" on: what it draws for the look's fields came
    from the look. Those fields get no mark, stay through a chip click or a mode switch, and the next look replaces them.
    With the switch off, or for a field no look governs, a shuffled value is the user's, as before."""
    cfg = options_file()
    page.goto(base + "/docs/index.html?packs=")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    page.locator("#lookSeg button[data-look='Warm drama']").click()
    for _ in range(40):
        page.evaluate("shuffle()")
        if page.evaluate("v('s1_lighting')") == CANDLE and page.evaluate("v('s2_atmosphere')") == "":
            break
    own = page.evaluate("getState().own")
    assert page.evaluate("getState().own.filter(id=>lookKey(id))") == [] and {"s1_composition", "s1_setting", "s2_motion"} <= set(own), own
    assert not page.evaluate("['f_s1_lighting','f_s2_atmosphere','f_s1_style','f_mus_instrumentation'].some(id=>$(id).classList.contains('own'))")
    assert "lighting" not in page.evaluate("$('lookInfo').textContent") and "style" not in page.evaluate("$('lookInfo').textContent")
    drawn = page.evaluate(LOOKV)
    assert drawn["l"][0] == CANDLE and drawn["a"][1] == "" and drawn["s"] in cfg["looks"]["Warm drama"]["style"], drawn
    # a chip, a mode switch and a change of shot count do not take the drawn values back
    page.evaluate("$('mountSeg').querySelector('button[data-v=crane]').click()")
    page.evaluate("setMode('ref2va')")
    page.evaluate("$('shotSeg').children[2].click()")
    now = page.evaluate(LOOKV)
    assert [now["s"], now["l"][:2], now["a"][:2], now["m"], now["amb"]] == [drawn["s"], drawn["l"][:2], drawn["a"][:2], drawn["m"], drawn["amb"]], (now, drawn)
    assert page.evaluate("getState().own.filter(id=>lookKey(id))") == []
    # the next look replaces them: its own values in every field of the look (the tempo is the user's by now)
    page.locator("#lookSeg button[data-look='Thriller']").click()
    got, want = page.evaluate(LOOKV), expect_look(cfg, "Thriller")
    want["chips"], want["shots"] = ["crane", "low and high", "custom"], 3
    assert got == want, got
    # Reset to look after a shuffle: the look's first values again
    for _ in range(40):
        page.evaluate("shuffle()")
        if page.evaluate("v('s1_lighting')") == FLUO:
            break
    assert page.evaluate("v('s1_lighting')") == FLUO and page.evaluate("getState().own.filter(id=>lookKey(id))") == []
    page.locator("#lookReset").click()
    assert page.evaluate("[v('s1_lighting'),v('s1_style'),v('mount')]") == ["with hard backlight", "35mm film look", "handheld"]
    # the switch off: Shuffle draws from every option, and what it draws is the user's
    page.locator("#f_lookDice").click()
    page.evaluate("shuffle()")
    assert {"s1_lighting", "s1_style", "s2_atmosphere", "snd_ambient"} <= set(page.evaluate("getState().own"))
    kept = page.evaluate("[v('s1_lighting'),v('s1_style'),v('snd_ambient')]")
    page.locator("#lookSeg button[data-look='Dreamy']").click()
    assert page.evaluate("[v('s1_lighting'),v('s1_style'),v('snd_ambient')]") == kept
    # embedded: Preview a run on a field marked to vary, then another look
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    look(frame, "Warm drama")
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#f_s1_lighting .lock").click()
    for _ in range(40):
        frame.locator("#shuf").click()
        if fr.evaluate("v('s1_lighting')") == CANDLE:
            break
    assert fr.evaluate("[v('s1_lighting'),getState().own]") == [CANDLE, []]
    state, out = saved_run(page, frame)
    assert state["own"] == [] and state["vals"]["s1_lighting"] == CANDLE
    frame, fr = open_embedded(page, base, {"state": state, "embeddings": []})  # reopened: still not the user's
    assert fr.evaluate("[v('s1_lighting'),getState().own]") == [CANDLE, []]
    frame.locator("#tabs button[data-t=clip]").click()
    look(frame, "Thriller")
    assert fr.evaluate("[v('s1_lighting'),v('s2_lighting')]") == ["with hard backlight"] * 2


def test_zero_weight_option_is_not_in_a_look_pool(page, base):
    """A hand-edited options file gives one of a look's two lightings weight 0: it is never drawn, so the pool has one value.
    The editor and the node then agree: the field is not drawn, not counted, no pick, and stays as it is."""
    cfg = options_file()
    cfg["fields"]["lighting"] = {x: (0 if x == GOLD else 1) for x in cfg["fields"]["lighting"]}
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": [], "config": cfg})
    look(frame, "Warm drama")  # lighting: golden hour (weight 0), candlelight
    assert fr.evaluate("[v('s1_lighting'),lookPool('s1_lighting'),lookFixed('s1_lighting')]") == [GOLD, [CANDLE], True]
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#f_s1_lighting .lock").click()
    frame.locator("#tabs button[data-t=clip]").click()
    assert fr.evaluate("$('lockInfo').textContent") == "0 vary per run"
    assert fr.evaluate("$('lookDiceInfo').textContent") == "1 field marked to vary holds the look's only value, so it is not drawn and not counted."
    for _ in range(10):
        frame.locator("#shuf").click()
        assert fr.evaluate("v('s1_lighting')") == GOLD
    assert fr.evaluate("String(comboSpace().total)") == "1"
    fr.evaluate("comboSpace().decode(0n)")
    assert fr.evaluate("v('s1_lighting')") == GOLD
    frame.locator("#bSave").click()
    state = wait_msg(page, "h3pb:save")["state"]
    assert state["vary"] == ["s1_lighting"] and state["summary"].endswith(" · 0 vary"), state["summary"]
    for step in (False, True):
        for seed in range(8):
            out = node_with_cfg(cfg, state, seed, step)
            assert out[0] == fr.evaluate("last.plain") and "golden-hour" in out[0], (step, seed, out[0])
            assert out[3] == ("combination 1 of 1" + (" (seed has wrapped around)" if seed else "") if step else "(nothing set to random)"), out[3]
    # with a second field that really varies: one pick, and the same count on both sides
    frame.locator("#tabs button[data-t=shots]").click()
    frame.locator("#f_s1_weather .lock").click()
    assert fr.evaluate("$('lockInfo').textContent") == "1 vary per run"
    frame.locator("#bSave").click()
    state = wait_msg(page, "h3pb:save", 2)["state"]
    out = node_with_cfg(cfg, state, 3, True)
    assert out[3].split("\n")[0] == f"combination 4 of {fr.evaluate('String(comboSpace().total)')}" and "golden-hour" in out[0], out[3]
    assert [x.split(" = ")[0] for x in out[3].split("\n")[1:]] == ["s1_weather"], out[3]
    # every lighting the look names has weight 0: weight 0 is never drawn (audit finding 4), so there is nothing to draw.
    # The pool is the first of them alone, and the field is left as it is, on both sides
    cfg["fields"]["lighting"] = {x: (0 if x in (GOLD, CANDLE) else 1) for x in cfg["fields"]["lighting"]}
    frame, fr = open_embedded(page, base, {"state": state, "embeddings": [], "config": cfg})
    assert fr.evaluate("[lookPool('s1_lighting'),lookFixed('s1_lighting')]") == [[GOLD], True] and fr.evaluate("$('lockInfo').textContent") == "1 vary per run"
    assert not fr.evaluate("last.W.some(w=>w[1].includes('weight 0'))")
    for seed in range(40):
        out = node_with_cfg(cfg, state, seed)
        assert [x.split(" = ")[0] for x in out[3].split("\n")] == ["s1_weather"] and "golden-hour" in out[0], out[3]


# ---------- Task 10: the graph around the node, as the add-on hands it over ----------
def gsrc(title, value=None, **more):
    return {"id": 7, "title": title, "type": "PrimitiveInt", "output": "INT", "bypassed": False, "muted": False, "missing": False,
            "value": value, "unit": None, "preview": None, **more}


def graph_of(inputs=None, h3=None, outputs=None):
    ins = {"length": None, "seconds": None, "width": None, "height": None, **(inputs or {})}
    outs = {"prompt": [], "length_frames": [], "width": [], "height": [], "ref_image_size": [], **(outputs or {})}
    return {"ok": True, "builder": {"id": 1, "inputs": ins, "outputs": outs}, "h3": h3 or []}


def h3_ref(setting="match", **inputs):
    return {"id": 2, "title": "MiniMax H3 Reference to Video", "type": "MiniMaxH3ReferenceToVideo", "mode": 0,
            "inputs": {"prompt": None, "length": None, "width": None, "height": None, "ref_image_size": None, "ref_image_0": None, **inputs},
            "widgets": {"width": 1344, "height": 768, "length": 124, "ref_image_size": setting}}


STRIP = """(()=>{const e=$('srcStrip');return !e||e.hidden?'':[...e.querySelectorAll('.srcc')].filter(c=>!c.hidden)
  .map(c=>c.children.length?[...c.children].map(x=>x.textContent).join(' '):c.textContent).join('\\n')})()"""
REAL = "[last.frames,last.wh,ui.len]"
RUNTIME = "its value is only known when the workflow runs, so the preview uses"


def test_clip_controls_first_and_wiring_reachable(page, base):
    frame, fr = open_embedded(page, base, {"state": dict(REF, wording=4), "graph": graph_of(h3=[h3_ref()])})
    assert fr.evaluate("[...$('p_clip').children].slice(0,2).map(x=>x.id)") == ["sizeCard", "lengthCard"]
    assert fr.evaluate("$('lengthCard').contains($('shotSeg')) && $('lengthCard').contains($('tl'))")
    before = fr.evaluate("[stateForSave(), last.plain]")
    visible = """ids=>ids.every(id=>{
        const r=$(id).getBoundingClientRect(), e=$('editor').getBoundingClientRect();
        return r.height>0 && r.top>=e.top-1 && r.bottom<=e.bottom+1})"""
    for width in (1280, 390):
        page.evaluate("w=>{Object.assign(document.getElementById('f').style,{width:w+'px',height:'720px'})}", width)
        assert fr.evaluate(visible, ["shapeSeg", "lenSeg"]), width
        if width == 390:
            frame.locator("#sizeDetails").click()
            assert frame.locator("#sizeInfo").is_visible()
            frame.locator("#sizeDetails").click()
        frame.locator("#wireJump").click()
        assert fr.evaluate("$('editor').scrollTop>0 && document.activeElement.id==='wireCard'")
        frame.locator("#jumpSection").select_option("top")
        assert fr.evaluate("$('editor').scrollTop===0")
    assert fr.evaluate("[stateForSave(), last.plain]") == before


def test_jump_menu_tracks_visible_references_and_current_shot(page, base):
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    jump = frame.locator("#jumpSection")
    frame.locator("[data-m=ref2va]").click()
    frame.locator("#tabs [data-t=refs]").click()
    frame.locator("#cnt_pics").select_option("9")
    for dest in ("picCard9", "vidCard", "audCard", "taskCard"):
        jump.select_option(dest)
        assert fr.evaluate("document.activeElement.id") == dest
    frame.locator("[data-m=i2va]").click()
    assert not jump.locator("option[value=picCard9]").count()
    frame.locator("#tabs [data-t=shots]").click()
    frame.locator("#shotAdd").click()
    before = fr.evaluate("[stateForSave(), last.plain]")
    assert not jump.locator("option[value=dialogue1]").count()
    jump.select_option("dialogue2")
    assert fr.evaluate("document.activeElement.id") == "dialogue2"
    frame.locator("#tabs [data-t=subjects]").click()
    jump.select_option("extrasCard")
    assert fr.evaluate("$('extrasCard').open")
    frame.locator("#tabs [data-t=audio]").click()
    assert fr.evaluate("['silent','nomus'].every(id=>$('p_audio').firstElementChild.contains($(id)))")
    jump.select_option("scoreCard")
    assert fr.evaluate("[stateForSave(), last.plain]") == before


def test_standalone_has_no_source_strip(page, base):
    page.goto(base + "/docs/index.html?packs=")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    assert page.evaluate("[!!$('srcStrip'),GRAPH,last.frames===ui.len]") == [False, None, True]
    assert page.evaluate("$('panels').textContent.includes('Reference pictures')") is False
    # on its own the page takes no graph from anyone: a message like the add-on's changes nothing
    page.evaluate("postMessage({type:'h3pb:init',state:{},graph:%s},'*')" % json.dumps(graph_of({"length": gsrc("Frames", 300)})))
    page.wait_for_timeout(100)
    assert page.evaluate("[GRAPH,last.frames===ui.len]") == [None, True]
    # inside ComfyUI with an add-on that sends no graph (an older one): the strip is there but stays hidden
    frame, fr = open_embedded(page, base, {"state": PLAIN, "embeddings": []})
    assert fr.evaluate("[!!$('srcStrip'),$('srcStrip').hidden,GRAPH]") == [True, True, None] and fr.evaluate(STRIP) == ""
    # With a graph the inputs and wiring stay together below the first controls.
    frame, fr = open_embedded(page, base, {"state": PLAIN, "embeddings": [], "graph": graph_of()})
    assert fr.evaluate("[$('srcStrip').hidden,$('srcStrip').nextElementSibling.id,$('wireJump').hidden,$('srcStrip').getClientRects().length>0]") == [False, "wireCard", False, True]
    text = fr.evaluate(STRIP)
    assert "243 frames · 10.13 s from this node" in text and "1344×768 from this node" in text and "No MiniMax H3 node found in this workflow." in text, text


def test_match_shrinks_note(page, base):
    ref = dict(REF, wording=2)
    frame, fr = open_embedded(page, base, {"state": ref, "embeddings": [], "graph": graph_of(h3=[h3_ref("match")])})
    cell = lambda: fr.evaluate("[...$('srcRef').children].map(x=>x.textContent).join(' ')")  # noqa: E731
    flagged = lambda: fr.evaluate("$('srcRef').classList.contains('warn')")  # noqa: E731
    # 1344x768 is 1,032,192 pixels: a square of that area is about 1024 a side
    assert "match: references are shrunk to the clip's pixel count (about 1024×1024 here), set on 'MiniMax H3 Reference to Video'." in cell(), cell()
    assert not flagged() and "0 pictures plugged in." in cell()
    # a draft size leaves little of a reference: flagged
    fr.evaluate("$('tier').value='draft';render()")
    assert fr.evaluate("last.wh") == [736, 416] and "(about 544×544 here)" in cell() and flagged(), cell()
    assert "At a draft size that leaves little of each picture." in cell()
    fr.evaluate("$('draft').value='0.4';render()")
    assert "(about 640×640 here)" in cell() and flagged(), cell()
    # a small megapixel size is flagged the same way (half the pixel budget or less); a larger one is not
    fr.evaluate("$('tier').value='mp';$('mp').value='0.3';render()")
    assert fr.evaluate("last.wh") == [736, 416] and "(about 544×544 here)" in cell() and flagged(), cell()
    assert "At a draft size that leaves little of each picture." in cell()
    fr.evaluate("$('mp').value='0.45';render()")
    assert fr.evaluate("last.wh") == [928, 512] and flagged(), cell()
    fr.evaluate("$('mp').value='0.5';render()")
    assert fr.evaluate("last.wh") == [960, 544] and not flagged() and "At a draft size" not in cell(), cell()
    fr.evaluate("$('mp').value='0.98';render()")
    assert fr.evaluate("last.wh") == [1344, 768] and not flagged() and "(about 1024×1024 here)" in cell(), cell()
    fr.evaluate("$('mp').value='abc';render()")  # not a number: the native size, so nothing to flag
    assert fr.evaluate("last.wh") == [1344, 768] and not flagged(), cell()
    fr.evaluate("$('mp').value='0.4';render()")
    assert fr.evaluate("last.wh") == [864, 480] and "(about 640×640 here)" in cell() and flagged(), cell()
    # the H3 node set to max: nothing to flag
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of(h3=[h3_ref("max")])))
    assert "max: references keep up to 2048 px on the short edge, which is slower, set on 'MiniMax H3 Reference to Video'." in cell() and not flagged(), cell()
    # this node's own output plugged into the setting: then the editor's choice is what counts
    mine = {"id": 1, "title": "Builder", "type": "H3PromptBuilderUI", "output": "ref_image_size", "value": None}
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of(h3=[h3_ref("max", ref_image_size=mine)])))
    assert "match: references are shrunk" in cell() and "set on this node." in cell() and flagged(), cell()
    fr.evaluate("$('refsize').value='max';render()")
    assert "max: references keep up to 2048 px" in cell() and "set on this node." in cell() and not flagged(), cell()
    # another node decides: not known until the workflow runs
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of(h3=[h3_ref("match", ref_image_size=gsrc("Chooser"))])))
    assert "the setting comes from 'Chooser'; its value is only known when the workflow runs." in cell() and fr.evaluate("$('srcRefV').textContent") == "set elsewhere", cell()
    # that node bypassed: the H3 node's own setting counts again
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of(h3=[h3_ref("match", ref_image_size=gsrc("Chooser", bypassed=True))])))
    assert "match: references are shrunk" in cell() and "set on 'MiniMax H3 Reference to Video'" in cell(), cell()
    # pictures plugged in, one loader bypassed and one muted
    pics = {"ref_image_0": gsrc("Load Image"), "ref_image_1": gsrc("Second", bypassed=True), "ref_image_2": None, "ref_image_10": gsrc("Eleventh", muted=True)}
    fr.evaluate("$('tier').value='native';setGraph(%s)" % json.dumps(graph_of(h3=[h3_ref("max", **pics)])))
    assert "1 picture plugged in. ref_image_1: 'Second' is bypassed, so no picture arrives there. ref_image_10: 'Eleventh' is muted, so no picture arrives there." in cell(), cell()
    assert not flagged()  # reported, not judged: whether a picture is missing is the wiring card's business
    # the Image to Video node has no such setting
    i2v = {"id": 3, "title": "MiniMax H3 Image to Video", "type": "MiniMaxH3ImageToVideo", "mode": 0, "inputs": {}, "widgets": {}}
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of(h3=[i2v])))
    assert cell() == "Reference pictures not used 'MiniMax H3 Image to Video' takes a first and a last frame, not reference pictures. " and not flagged(), cell()


def test_real_length_rules(page, base):
    """The node's rules for its sockets, from facts alone: length beats seconds beats the editor's own; a source that hands
    nothing on counts as not connected; an unknown value leaves the editor's own, and the strip says so."""
    core = core_mod()
    frame, fr = open_embedded(page, base, {"state": PLAIN, "embeddings": [], "graph": graph_of()})
    cases = [  # (the four sockets, the same wiring for the node or None when a value is unknown, frames, size, words in the strip)
        ({}, {}, 243, [1344, 768], ["243 frames · 10.13 s from this node", "1344×768 from this node"]),
        ({"seconds": gsrc("Dur", 5)}, {"seconds": 5.0}, 124, [1344, 768], ["124 frames · 5.17 s from 'Dur', on the seconds input"]),
        ({"seconds": gsrc("Dur", 5), "length": gsrc("Len", 300)}, {"seconds": 5.0, "length": 300}, 311, [1344, 768], ["311 frames · 12.96 s from 'Len', on the length input (the seconds input is ignored)"]),
        ({"length": gsrc("Len", 4.9)}, {"length": 4.9}, 5, [1344, 768], ["5 frames"]),
        ({"length": gsrc("Len", -7)}, {"length": -7}, 5, [1344, 768], ["5 frames"]),
        ({"seconds": gsrc("Dur", 0)}, {"seconds": 0}, 243, [1344, 768], ["243 frames", "'Dur' gives 0 on the seconds input, which isn't a number above 0, so it is ignored."]),
        ({"seconds": gsrc("Dur", -3.5), "length": gsrc("Len", 124, bypassed=True)}, {"seconds": -3.5}, 243, [1344, 768], ["243 frames · 10.13 s from this node", "'Dur' gives -3.5 on the seconds input, which isn't a number above 0"]),
        ({"seconds": gsrc("Dur", 149.6875)}, {"seconds": 149.6875}, 3592, [1344, 768], ["3592 frames", "above the H3 node's limit of 3600 frames"]),
        ({"seconds": gsrc("Dur", 5, bypassed=True)}, {}, 243, [1344, 768], ["243 frames · 10.13 s from this node", "'Dur' is bypassed, so the seconds input gets nothing and counts as not connected."]),
        ({"length": gsrc("Len", 300, muted=True), "seconds": gsrc("Dur", 5)}, {"seconds": 5.0}, 124, [1344, 768], ["from 'Dur', on the seconds input", "'Len' is muted, so the length input gets nothing"]),
        ({"length": gsrc("Len")}, None, 243, [1344, 768], [f"length comes from 'Len'; {RUNTIME} 243 frames"]),
        ({"length": gsrc("Len"), "seconds": gsrc("Dur", 5)}, None, 243, [1344, 768], [f"length comes from 'Len'; {RUNTIME} 243 frames"]),  # length wins even unseen
        ({"seconds": gsrc("Dur")}, None, 243, [1344, 768], [f"length comes from 'Dur'; {RUNTIME} 243 frames"]),
        ({"length": gsrc("", missing=True, type="")}, None, 243, [1344, 768], [f"length comes from another node; {RUNTIME} 243 frames"]),
        ({"length": gsrc("Len", 3e12)}, None, 243, [1344, 768], [f"length comes from 'Len'; {RUNTIME} 243 frames"]),
        ({"width": gsrc("W", 1000), "height": gsrc("H", 500)}, {"width": 1000, "height": 500}, 243, [992, 512], ["992×512 width from 'W', height from 'H'"]),
        ({"width": gsrc("WH", 1000), "height": gsrc("WH", 500)}, {"width": 1000, "height": 500}, 243, [992, 512], ["992×512 from 'WH', on the width and height inputs"]),
        ({"height": gsrc("H", 2000)}, {"height": 2000}, 243, [1344, 2016], ["1344×2016 height from 'H'; width from this node"]),
        ({"width": gsrc("W", 0), "height": gsrc("H", 99999)}, {"width": 0, "height": 99999}, 243, [32, 16384], ["32×16384"]),
        ({"width": gsrc("W", 15.9), "height": gsrc("H", 48)}, {"width": 15.9, "height": 48}, 243, [32, 64], ["32×64"]),
        ({"width": gsrc("Pick"), "height": gsrc("Pick")}, None, 243, [1344, 768], [f"size comes from 'Pick'; {RUNTIME} 1344×768"]),
        ({"width": gsrc("W"), "height": gsrc("H")}, None, 243, [1344, 768], [f"size comes from 'W' and 'H'; {RUNTIME} 1344×768"]),
        ({"width": gsrc("W")}, None, 243, [1344, 768], [f"width comes from 'W'; {RUNTIME} 1344 "]),
        ({"width": gsrc("W", 640), "height": gsrc("H")}, None, 243, [640, 768], [f"size comes from 'H'; {RUNTIME} 640×768"]),
        ({"width": gsrc("W", 640, bypassed=True)}, {}, 243, [1344, 768], ["1344×768 from this node", "'W' is bypassed, so the width input gets nothing"]),
    ]
    for k, (ins, sock, frames, wh, words) in enumerate(cases):
        fr.evaluate("setGraph(%s)" % json.dumps(graph_of(ins)))
        assert fr.evaluate(REAL) == [frames, wh, 243], (ins, fr.evaluate(REAL))
        text = fr.evaluate(STRIP)
        assert all(w in text for w in words), (ins, text)
        assert f"{wh[0]}×{wh[1]} · {frames} frames" in fr.evaluate("$('words').textContent")
        info = fr.evaluate("$('lenInfo').textContent")
        bad = any("isn't a number above 0" in w for w in words)
        assert ("so the node ignores it" in info) is bad, (ins, info)
        assert ("so the clip length comes from there" in info) is (not bad and any(x and not x["bypassed"] and not x["muted"] for x in (ins.get("length"), ins.get("seconds")))), (ins, info)
        state, _ = saved_run(page, frame, k + 1)
        assert state["ui"]["len"] == 243 and "graph" not in state  # the graph is the workflow's; the saved settings are the editor's own
        if sock is not None:  # every value known: the preview is the node's output for that wiring
            out = node_run(state, **sock)
            assert out[0] == fr.evaluate("last.plain") and out[1] == frames and [out[4], out[5]] == wh, (ins, out[1], out[4], out[5])
            assert state["preview"] == out[0][:240]
            assert state["summary"].split(" · ")[1] == fr.evaluate("(%d/24).toFixed(2)" % frames) + "s", state["summary"]
    # only the sockets are known to be connected (no graph facts): said, and the editor's own length is previewed
    frame, fr = open_embedded(page, base, {"state": PLAIN, "embeddings": [], "wired": {"seconds": True, "width": True}})
    assert fr.evaluate(REAL) == [243, [1344, 768], 243] and fr.evaluate(STRIP) == ""
    assert "only known when the workflow runs, so the preview uses this node's 243 frames" in fr.evaluate("$('lenInfo').textContent")
    # ... and the graph, when it is there, is believed over those flags
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of()))
    assert "connected" not in fr.evaluate("$('lenInfo').textContent+$('sizeInfo').textContent")


def test_real_length_reaches_strip_trim_and_drag(page, base):
    core = core_mod()
    ref = dict(REF, wording=2, ui=dict(REF["ui"], shots=2))
    frame, fr = open_embedded(page, base, {"state": ref, "embeddings": [], "graph": graph_of({"seconds": gsrc("Dur", 10)})})
    assert fr.evaluate(REAL) == [243, [1344, 768], 124]
    assert "The preview uses that length: 243 frames, about 10.13 seconds." in fr.evaluate("$('lenInfo').textContent")
    fr.evaluate("setRefCount('videos',1);render()")
    assert fr.evaluate("$('vidTrim').textContent").startswith("ComfyUI uses only the first 10.13 s of each reference video")
    assert fr.evaluate("[$('tlEnd').textContent,document.querySelector('#tl .hd span').textContent]") == ["10.13s", "5.1s"]
    # dragging a cut places it in the real clip: the saved share prints the tenth under the pointer at 243 frames
    page.wait_for_timeout(400)
    drag_cut(page, frame, 0, 0.8)
    tenth = fr.evaluate("cutTenths(243,[cutpOf(v('s2_cutp'),2,2)])[0]")
    assert tenth in (80, 81, 82), tenth
    assert fr.evaluate("v('s2_cutp')") == core.cutp_text(tenth / 10 / (243 / 24))
    assert f"At {core.mmss(tenth / 10)}, the camera cuts to" in fr.evaluate("last.plain")
    state, _ = saved_run(page, frame)
    out = node_run(state, seconds=10)
    assert out[0] == fr.evaluate("last.plain") and out[1] == 243
    # new facts while the editor is open (the wiring changed): the preview follows, the settings do not
    before = fr.evaluate("JSON.stringify(stateForSave())")
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of({"length": gsrc("Len", 362)})))
    assert fr.evaluate(REAL) == [362, [1344, 768], 124] and fr.evaluate("JSON.stringify(stateForSave())") == before
    assert fr.evaluate("JSON.stringify(stateForSave())===LOADED")  # saved a moment ago: Cancel would not ask


HOSTILE = "<img src=x onerror=window.pwned=1>"
ODD_GRAPHS = [
    "x", 5, True, [], [1, 2], {}, {"ok": True}, {"ok": "yes", "builder": {}}, {"ok": True, "builder": None, "h3": None},
    {"ok": True, "builder": {"inputs": "no", "outputs": 7}, "h3": "no"},
    {"ok": True, "builder": {"inputs": {"length": 7, "seconds": "ten", "width": [1], "height": {"value": "640"}}, "outputs": {"prompt": {"a": 1}}}, "h3": [None, 3, "x"]},
    {"ok": True, "builder": {"id": {"a": 1}, "inputs": {"length": {"value": None, "title": {"toString": 1}, "bypassed": "yes"}}}, "h3": [{"inputs": {"__proto__x": 1, "ref_image_0": 4}, "widgets": []}]},
    {"ok": True, "builder": {"inputs": {"length": {"value": 1e400, "title": 12}, "seconds": {"value": -1e400}}}, "h3": [{"type": "MiniMaxH3ReferenceToVideo", "inputs": None, "widgets": None}]},
    {"ok": True, "builder": {"inputs": {"__proto__": {"length": {"value": 300}}, "constructor": {"value": 1}}}, "h3": [{"type": "MiniMaxH3ReferenceToVideo", "widgets": {"ref_image_size": {"x": 1}}}] * 50},
    {"ok": False, "builder": {"inputs": {"length": {"value": 300}}}},
]


def test_odd_graph_in_init_is_harmless(page, base):
    for g in ODD_GRAPHS:
        frame, fr = open_embedded(page, base, {"state": PLAIN, "embeddings": [], "graph": g})
        assert fr.evaluate(REAL) == [243, [1344, 768], 243], (g, fr.evaluate(REAL))
        ok = fr.evaluate("GRAPH.ok")
        text = fr.evaluate(STRIP)
        assert ("Couldn't read the workflow around this node" in text) is (not ok), (g, text)
        if ok:
            assert "243 frames" in text and "from this node" in text, (g, text)
        state, out = saved_run(page, frame)
        assert out[0] == fr.evaluate("last.plain"), g
    # a nest far too deep to post is the add-on's business; one that arrives is only read where the shape fits
    deep = {"ok": True, "builder": {"inputs": {}}, "h3": []}
    node = deep["builder"]["inputs"]
    for _ in range(200):
        node["length"] = {"title": {}}
        node = node["length"]["title"]
    frame, fr = open_embedded(page, base, {"state": PLAIN, "embeddings": [], "graph": deep})
    assert fr.evaluate(REAL) == [243, [1344, 768], 243]
    # text from the graph is shown as text, however it arrives: every place a title or a name is printed
    evil = lambda **kw: gsrc(HOSTILE, **dict({"type": HOSTILE, "output": HOSTILE}, **kw))  # noqa: E731
    h3 = dict(h3_ref("match", ref_image_0=evil(bypassed=True), ref_image_1=evil(muted=True)), title=HOSTILE)
    for ins, h in (({"length": evil(), "width": evil(), "height": evil()}, [h3]),
                   ({"length": evil(value=200), "seconds": evil(value=3), "width": evil(value=640)}, [dict(h3, type="MiniMaxH3ImageToVideo")]),
                   ({"seconds": evil(value=-1), "width": evil(bypassed=True), "height": evil(muted=True), "length": evil(muted=True)},
                    [dict(h3_ref(HOSTILE, ref_image_size=evil()), title=HOSTILE)]),
                   ({"seconds": evil(bypassed=True)}, [dict(h3_ref(HOSTILE), title=HOSTILE)])):
        frame, fr = open_embedded(page, base, {"state": dict(REF, wording=2), "embeddings": [], "graph": graph_of(ins, h)})
        text = fr.evaluate(STRIP)
        assert text.count(HOSTILE) >= 2, text
        assert fr.evaluate("document.querySelectorAll('img').length") == 0 and fr.evaluate("$('srcStrip').querySelectorAll('*').length") == 16
        frame.locator("#tabs button[data-t=refs]").click()
        frame.locator("#tabs button[data-t=clip]").click()
        page.wait_for_timeout(50)
        assert fr.evaluate("window.pwned") is None and page.evaluate("window.pwned") is None
    # titles are cut to 120 characters on the way in, so a huge one cannot swamp the page
    frame, fr = open_embedded(page, base, {"state": PLAIN, "embeddings": [], "graph": graph_of({"length": gsrc("x" * 100000)})})
    assert len(fr.evaluate("GRAPH.builder.inputs.length.title")) == 120 and len(fr.evaluate(STRIP)) < 1000



# ---------- Task 11: the wiring card ----------
def mine(output):
    return {"id": 1, "title": "MiniMax H3 Prompt Builder", "type": "H3PromptBuilderUI", "output": output, "bypassed": False, "muted": False,
            "missing": False, "value": None, "unit": None, "preview": None}


WIRED_UP = {"prompt": mine("prompt"), "length": mine("length_frames"), "width": mine("width"), "height": mine("height")}


def h3_all(setting="match", **inputs):
    """A reference node that takes everything from this node and has one picture plugged in."""
    return h3_ref(setting, **{**WIRED_UP, "ref_image_size": mine("ref_image_size"), "ref_image_0": gsrc("Load Image"), **inputs})


def h3_img(**inputs):
    return {"id": 3, "title": "MiniMax H3 Image to Video", "type": "MiniMaxH3ImageToVideo", "mode": 0,
            "inputs": {**WIRED_UP, "first_frame": None, "last_frame": None, **inputs}, "widgets": {"width": 1344, "height": 768, "length": 124}}


def without(node, *keys):
    return dict(node, inputs={k: v for k, v in node["inputs"].items() if k not in keys})


REF2 = dict(REF, wording=2)                                                          # ref2va, 124 frames, 1344x768, one picture
REF_DRAFT = dict(REF2, vals=dict(REF["vals"], tier="draft"))                         # 736x416
REF_MAX = dict(REF2, vals=dict(REF["vals"], refsize="max"))
DRAFT_MAX = dict(REF2, vals=dict(REF["vals"], tier="draft", refsize="max"))
REF_MP = dict(REF2, vals=dict(REF["vals"], tier="mp", mp="0.3"))                     # 736x416 again, from a megapixel number
MP_MAX = dict(REF2, vals=dict(REF["vals"], tier="mp", mp="0.3", refsize="max"))
REF_098 = dict(REF2, vals=dict(REF["vals"], tier="mp", mp="0.98"))                   # 1344x768
T2V = {"v": 1, "wording": 2, "ui": {"mode": "t2va", "len": 124, "lenMode": "preset", "shots": 2}, "vals": {"s1_weather": "in thick fog"}, "vary": []}
I2V, FL2V = dict(T2V, ui=dict(T2V["ui"], mode="i2va")), dict(T2V, ui=dict(T2V["ui"], mode="fl2va"))
PIC = gsrc("Load Image", type="LoadImage", output="IMAGE")
SECS = gsrc("Float (Duration)", 5, id=8, type="PrimitiveFloat", output="FLOAT", unit="seconds", up=[{"id": 8, "title": "Float (Duration)"}])
# (what the graph is like, saved state, graph, problem ids in order of the card, {fix id: links it asks for})
RULES = [
    ("everything comes from this node", REF2, graph_of(h3=[h3_all()]), [], {}),
    ("no H3 node", REF2, graph_of(), ["no_h3"], {}),
    ("the mode needs the other H3 node", REF2, graph_of(h3=[h3_img()]), ["wrong_h3"], {}),
    ("... and the other way round", T2V, graph_of(h3=[h3_all()]), ["wrong_h3"], {}),
    ("both kinds in the graph: the one the mode needs is used", I2V, graph_of(h3=[h3_all(prompt=None), h3_img(first_frame=PIC)]), [], {}),
    ("the H3 node is bypassed", REF2, graph_of(h3=[dict(h3_all(), mode=4)]), ["h3_off"], {}),
    ("the H3 node is muted", REF2, graph_of(h3=[dict(h3_all(), mode=2)]), ["h3_off"], {}),
    # prompt
    ("prompt not connected", REF2, graph_of(h3=[h3_all(prompt=None)]), ["prompt"], {"prompt": [[[1, "prompt"], [2, "prompt"]]]}),
    ("prompt from another node", REF2, graph_of(h3=[h3_all(prompt=gsrc("Text"))]), ["prompt_other"], {}),
    ("prompt from a bypassed node: the link is there, so no fix", REF2, graph_of(h3=[h3_all(prompt=gsrc("Text", bypassed=True))]), ["prompt_other"], {}),
    ("prompt from a link that leads nowhere", REF2, graph_of(h3=[h3_all(prompt=gsrc("", missing=True, id=None))]), ["prompt_other"], {}),
    ("the H3 node has no prompt socket", REF2, graph_of(h3=[without(h3_all(), "prompt")]), ["prompt"], {}),
    ("another builder's prompt is not this node's", REF2, graph_of(h3=[h3_all(prompt=dict(mine("prompt"), id=99))]), ["prompt_other"], {}),
    # length
    ("length not connected", REF2, graph_of(h3=[h3_all(length=None)]), ["length"], {"length": [[[1, "length_frames"], [2, "length"]]]}),
    ("no length socket", REF2, graph_of(h3=[without(h3_all(), "length")]), ["length"], {}),
    ("length from the node that also feeds this node's length", REF2,
     graph_of({"length": gsrc("Frames")}, [h3_all(length=gsrc("Frames"))]), [], {}),
    ("length worked out from the node that feeds this node's seconds", REF2,
     graph_of({"seconds": SECS}, [h3_all(length=gsrc("Math Expression", id=9, up=[{"id": 9, "title": "Math Expression"}, {"id": 8, "title": "Float (Duration)"}]))]),
     ["length_shared"], {}),
    ("... and from a node this one's seconds does not follow", REF2,
     graph_of({"seconds": SECS}, [h3_all(length=gsrc("Math Expression", id=9, up=[{"id": 9, "title": "Math Expression"}, {"id": 11, "title": "Float"}]))]),
     ["length_other"], {}),
    ("length from outside the subgraph", REF2, graph_of(h3=[h3_all(length=gsrc("", id=None, type="", outside=True))]), ["length_other"], {}),
    ("seconds by its title only, into this node's length input", REF2, graph_of({"length": gsrc("Duration", 5, unit="seconds", unitGuess=True)}, [h3_all()]),
     ["seconds_into_frames"], {}),
    ("length from a node this one knows nothing of", REF2, graph_of(h3=[h3_all(length=gsrc("Math Expression", id=9))]), ["length_other"], {}),
    ("length from a constant that gives the same frames", REF2, graph_of(h3=[h3_all(length=gsrc("Frames", 124))]), [], {}),
    ("... the same after rounding up to 17k+5", REF2, graph_of(h3=[h3_all(length=gsrc("Frames", 120))]), [], {}),
    ("length from a constant that gives other frames", REF2, graph_of(h3=[h3_all(length=gsrc("Frames", 243))]), ["length_other"], {}),
    ("this node's duration_s is not its length_frames", REF2, graph_of(h3=[h3_all(length=mine("duration_s"))]), ["length_other"], {}),
    ("length from a bypassed node", REF2, graph_of(h3=[h3_all(length=gsrc("Frames", 124, bypassed=True))]), ["length_other"], {}),
    # seconds into frames
    ("seconds into the H3 node's length", REF2, graph_of(h3=[h3_all(length=SECS)]), ["length_other", "seconds_into_frames"], {}),
    ("seconds into this node's length input", REF2, graph_of({"length": SECS}, [h3_all()]), ["seconds_into_frames"], {}),
    ("seconds into this node's seconds input is right", REF2, graph_of({"seconds": SECS}, [h3_all()]), [], {}),
    # size
    ("size not connected but the same", REF2, graph_of(h3=[h3_all(width=None, height=None)]), [], {}),
    ("size not connected and different", DRAFT_MAX, graph_of(h3=[h3_all("max", width=None, height=None)]), ["size"],
     {"size": [[[1, "width"], [2, "width"]], [[1, "height"], [2, "height"]]]}),
    ("one side connected to this node, the other free and different: only the free one", DRAFT_MAX, graph_of(h3=[h3_all("max", height=None)]), ["size"],
     {"size": [[[1, "height"], [2, "height"]]]}),
    ("one side from another node: no fix, even for the free side", DRAFT_MAX, graph_of(h3=[h3_all("max", width=gsrc("Sizes"), height=None)]), ["size_other"], {}),
    ("no width socket", DRAFT_MAX, graph_of(h3=[without(h3_all("max", height=None), "width")]), ["size"], {}),
    ("size from the node that also feeds this node's size", REF2,
     graph_of({"width": gsrc("Sizes", output="width"), "height": gsrc("Sizes", output="height")},
              [h3_all(width=gsrc("Sizes", output="width"), height=gsrc("Sizes", output="height"))]), [], {}),
    ("size from constants that give this node's size", REF2, graph_of(h3=[h3_all(width=gsrc("W", 1344), height=gsrc("H", 768))]), [], {}),
    ("size from constants that give another size", REF2, graph_of(h3=[h3_all(width=gsrc("W", 1024), height=gsrc("H", 768))]), ["size_other"], {}),
    ("size from a node that works it out later", REF2, graph_of(h3=[h3_all(width=gsrc("Sizes"), height=gsrc("Sizes"))]), ["size_other"], {}),
    # reference picture size
    ("ref_image_size free, the two settings differ", REF_MAX, graph_of(h3=[h3_all("match", ref_image_size=None)]), ["refsize"],
     {"refsize": [[[1, "ref_image_size"], [2, "ref_image_size"]]]}),
    ("... and the H3 node has no socket for it: told what to pick, no fix", REF_MAX, graph_of(h3=[without(h3_all("match"), "ref_image_size")]), ["refsize"], {}),
    ("ref_image_size free, the two settings agree", REF2, graph_of(h3=[h3_all("match", ref_image_size=None)]), [], {}),
    ("ref_image_size from another node", REF_MAX, graph_of(h3=[h3_all("match", ref_image_size=gsrc("Chooser"))]), [], {}),
    ("match at a draft size, set on this node", REF_DRAFT, graph_of(h3=[h3_all("max")]), ["refsize_draft"], {}),
    ("match at a draft size, set on the H3 node", REF_DRAFT, graph_of(h3=[h3_all("match", ref_image_size=None)]), ["refsize_draft"], {}),
    ("max at a draft size", DRAFT_MAX, graph_of(h3=[h3_all("match")]), [], {}),
    ("match at a small megapixel size, set on this node", REF_MP, graph_of(h3=[h3_all("max")]), ["refsize_draft"], {}),
    ("match at a small megapixel size, set on the H3 node", REF_MP, graph_of(h3=[h3_all("match", ref_image_size=None)]), ["refsize_draft"], {}),
    ("max at a small megapixel size", MP_MAX, graph_of(h3=[h3_all("match")]), [], {}),
    ("match at 0.98 megapixels", REF_098, graph_of(h3=[h3_all("max")]), [], {}),
    # frame pictures
    ("the first frame is not connected", I2V, graph_of(h3=[h3_img()]), ["frame_missing"], {}),
    ("the first frame's loader is bypassed", I2V, graph_of(h3=[h3_img(first_frame=dict(PIC, bypassed=True))]), ["frame_off"], {}),
    ("the first frame's loader is muted", I2V, graph_of(h3=[h3_img(first_frame=dict(PIC, muted=True))]), ["frame_off"], {}),
    ("first and last frame, one missing", FL2V, graph_of(h3=[h3_img(first_frame=PIC)]), ["frame_missing"], {}),
    ("first and last frame, both there", FL2V, graph_of(h3=[h3_img(first_frame=PIC, last_frame=PIC)]), [], {}),
    ("a last frame the mode does not describe", I2V, graph_of(h3=[h3_img(first_frame=PIC, last_frame=PIC)]), ["frame_unused"], {}),
    ("a picture connected in Text only", T2V, graph_of(h3=[h3_img(first_frame=PIC)]), ["frame_unused"], {}),
    ("Text only with no pictures", T2V, graph_of(h3=[h3_img()]), [], {}),
    # reference pictures
    ("more pictures plugged in than described", REF2, graph_of(h3=[h3_all(ref_image_1=PIC)]), ["ref_count"], {}),
    ("no picture plugged in", REF2, graph_of(h3=[h3_all(ref_image_0=None)]), ["ref_count"], {}),
    ("a bypassed loader between the pictures", REF2, graph_of(h3=[h3_all(ref_image_1=dict(PIC, bypassed=True))]), ["ref_off"], {}),
    ("the only loader is muted", REF2, graph_of(h3=[h3_all(ref_image_0=dict(PIC, muted=True))]), ["ref_off", "ref_count"], {}),
    # several at once, in the card's order
    ("nothing connected, draft size", REF_DRAFT, graph_of(h3=[h3_ref("match", ref_image_0=PIC)]), ["prompt", "length", "size", "refsize_draft"],
     {"prompt": [[[1, "prompt"], [2, "prompt"]]], "length": [[[1, "length_frames"], [2, "length"]]],
      "size": [[[1, "width"], [2, "width"]], [[1, "height"], [2, "height"]]]}),
]


def test_standalone_has_no_wiring_card(page, base):
    page.goto(base + "/docs/index.html?packs=")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    assert page.evaluate("[!!$('wireCard'),$('panels').textContent.includes('Wiring'),wiringProblems()]") == [False, False, []]
    # a graph handed to the page on its own changes nothing, and asks nobody for anything
    page.evaluate("window.sent=[];const pm=window.postMessage.bind(window);window.postMessage=(m,...a)=>{sent.push(m);return pm(m,...a)}")
    page.evaluate("postMessage({type:'h3pb:init',state:{},graph:%s},'*');postMessage({type:'h3pb:fixed',id:'prompt',ok:true,graph:%s},'*')"
                  % (json.dumps(graph_of(h3=[h3_ref()])), json.dumps(graph_of(h3=[h3_ref()]))))
    page.wait_for_timeout(100)
    assert page.evaluate("[GRAPH,!!$('wireCard'),sent.filter(m=>m&&m.type==='h3pb:fix').length]") == [None, False, 0]
    # inside ComfyUI with an older add-on (no graph): the card stays hidden; a graph that could not be read: it says so and offers nothing
    frame, fr = open_embedded(page, base, {"state": PLAIN, "embeddings": []})
    assert fr.evaluate("[!!$('wireCard'),$('wireCard').hidden]") == [True, True]
    frame, fr = open_embedded(page, base, {"state": PLAIN, "embeddings": [], "graph": {"ok": False}})
    assert fr.evaluate("[$('wireCard').hidden,wiringProblems().length,document.querySelectorAll('#wireCard button').length]") == [False, 0, 0]
    assert "Couldn't read the workflow around this node" in fr.evaluate("$('wireCard').innerText")


def test_problem_rules(page, base):
    seen = set()
    for what, state, graph, ids, fixes in RULES:
        frame, fr = open_embedded(page, base, {"state": state, "embeddings": [], "graph": graph})
        got = fr.evaluate("wiringProblems().map(p=>[p.id,p.fix?p.fix.id:null,p.fix?p.fix.links.map(l=>[l.from,l.to]):null,p.text,p.fix?p.fix.label:null])")
        assert [g[0] for g in got] == ids, (what, [(g[0], g[3]) for g in got])
        assert {g[1]: g[2] for g in got if g[1]} == fixes, (what, got)
        # the card shows exactly these: one line each, a button for each fix and for nothing else
        shown = fr.evaluate("[...document.querySelectorAll('#wireProbs .wprob')].map(e=>[e.dataset.id,e.querySelector('span').textContent,[...e.querySelectorAll('button')].map(b=>[b.id,b.textContent])])")
        assert [x[0] for x in shown] == ids and [x[1] for x in shown] == [g[3] for g in got], (what, shown)
        assert [b for x in shown for b in x[2]] == [["wfix_" + g[1], g[4]] for g in got if g[1]], (what, shown)
        assert all(len(g[3]) > 20 for g in got), (what, got)
        assert fr.evaluate("$('wireOk').hidden") is bool(ids), what
        # a fix only ever asks for this node's output into the H3 node's input of the allowed name
        for g in got:
            for f, t in g[2] or []:
                assert (f[1], t[1]) in {("prompt", "prompt"), ("length_frames", "length"), ("width", "width"), ("height", "height"),
                                        ("ref_image_size", "ref_image_size")} and f[0] == 1, (what, g)
        seen.update(ids)
    assert seen == {"no_h3", "wrong_h3", "h3_off", "prompt", "prompt_other", "length", "length_other", "seconds_into_frames", "size", "size_other", "length_shared",
                    "refsize", "refsize_draft", "frame_missing", "frame_off", "frame_unused", "ref_count", "ref_off"}, seen
    # the rows: each of this node's outputs and where its partner on the H3 node gets its value
    frame, fr = open_embedded(page, base, {"state": REF_DRAFT, "embeddings": [], "graph": graph_of(
        h3=[h3_all("match", prompt=None, length=gsrc("Math Expression"), width=gsrc("Sizes", bypassed=True), ref_image_size=None)])})
    rows = fr.evaluate("[...document.querySelectorAll('#wireRows .wrow')].map(e=>e.innerText.replace(/\\s+/g,' ').trim())")
    assert rows == ["prompt → prompt not connected", "length_frames → length comes from 'Math Expression'",
                    "width → width comes from 'Sizes', which is bypassed", "height → height connected",
                    "ref_image_size → ref_image_size not connected (set to match on the H3 node)"], rows
    # what the user picks in the editor changes the problems at once (here: leaving the draft size)
    assert "refsize_draft" in fr.evaluate("wiringProblems().map(p=>p.id)")
    fr.evaluate("$('tier').value='native';render()")
    assert "refsize_draft" not in fr.evaluate(PROBS)
    # the no-socket case says which value to pick on the H3 node
    frame, fr = open_embedded(page, base, {"state": REF_MAX, "embeddings": [], "graph": graph_of(h3=[without(h3_all("match"), "ref_image_size")])})
    text = fr.evaluate("wiringProblems()[0].text")
    assert 'set ref_image_size to "max" on \'MiniMax H3 Reference to Video\'' in text, text
    # an image mode has no ref_image_size row
    frame, fr = open_embedded(page, base, {"state": I2V, "embeddings": [], "graph": graph_of(h3=[h3_img(first_frame=PIC)])})
    assert fr.evaluate("document.querySelectorAll('#wireRows .wrow').length") == 4


PROBS = "[...document.querySelectorAll('#wireProbs .wprob')].map(e=>e.dataset.id)"


def test_wiring_wording(page, base):
    """What the card says in the cases a review found badly worded: [id, level, text] of each problem."""
    said = lambda fr: fr.evaluate("wiringProblems().map(p=>[p.id,p.level,p.text])")  # noqa: E731
    maths = lambda *up: gsrc("Math Expression", id=9, up=[{"id": 9, "title": "Math Expression"}, *up])  # noqa: E731
    # one node feeds both: said calmly, in one line, without telling the user to do what they have done
    frame, fr = open_embedded(page, base, {"state": REF2, "embeddings": [], "graph": graph_of({"seconds": SECS}, [h3_all(length=maths({"id": 8, "title": "Float (Duration)"}))])})
    got = said(fr)
    assert [g[:2] for g in got] == [["length_shared", "info"]], got
    assert got[0][2] == ("The length of 'MiniMax H3 Reference to Video' and this node's seconds input both follow 'Float (Duration)', so they should agree. "
                         "Connecting this node's length_frames output to that length input instead would make it certain."), got
    assert fr.evaluate("document.querySelector('#wireProbs .wprob').className") == "wprob info"
    # not shared: the fuller note, as before
    frame, fr = open_embedded(page, base, {"state": REF2, "embeddings": [], "graph": graph_of({"seconds": SECS}, [h3_all(length=maths())])})
    assert "plug the same frame count into this node's length input" in said(fr)[0][2], said(fr)
    # facts from an older add-on (no `up`), or of the wrong shape, read as "not shared"
    for up in (None, "x", [None, 7, {"id": {}}, {"title": "Float (Duration)"}], [{"id": 8}] * 500):
        g = graph_of({"seconds": dict(SECS, up=up)}, [h3_all(length=dict(maths(), up=up))])
        frame, fr = open_embedded(page, base, {"state": REF2, "embeddings": [], "graph": g})
        assert len(fr.evaluate("GRAPH.builder.inputs.seconds.up")) <= 16
        assert [x[0] for x in said(fr)] == (["length_shared"] if isinstance(up, list) and len(up) == 500 else ["length_other"]), (up, said(fr))
    # a bypassed loader: the pictures only "move up" when a live one comes after it
    for inputs, moves, level in (({"ref_image_1": dict(PIC, bypassed=True)}, False, "info"),
                                 ({"ref_image_0": dict(PIC, muted=True)}, False, "info"),
                                 ({"ref_image_0": dict(PIC, bypassed=True), "ref_image_1": PIC}, True, "warn"),
                                 ({"ref_image_1": dict(PIC, bypassed=True), "ref_image_2": dict(PIC, muted=True), "ref_image_3": PIC}, True, "warn"),
                                 ({"ref_image_1": PIC, "ref_image_2": dict(PIC, muted=True), "ref_image_10": dict(PIC, bypassed=True)}, False, "info")):
        frame, fr = open_embedded(page, base, {"state": REF2, "embeddings": [], "graph": graph_of(h3=[h3_all(**inputs)])})
        off = [g for g in said(fr) if g[0] == "ref_off"]
        assert len(off) == 1 and ("move up" in off[0][2]) is moves and off[0][1] == level, (inputs, off)
        assert "so no picture arrives there." in off[0][2]
    # a unit guessed from a title is said as a guess, on either length input
    guess = gsrc("Duration", 5, unit="seconds", unitGuess=True)
    frame, fr = open_embedded(page, base, {"state": REF2, "embeddings": [], "graph": graph_of({"length": guess}, [h3_all(length=dict(guess, id=12))])})
    secs = [g for g in said(fr) if g[0] == "seconds_into_frames"]
    assert len(secs) == 2 and all(g[1] == "info" and "'Duration' looks like seconds, going by its name" in g[2] and "gives seconds" not in g[2] and "If it does count seconds" in g[2] for g in secs), secs
    frame, fr = open_embedded(page, base, {"state": REF2, "embeddings": [], "graph": graph_of({"length": SECS}, [h3_all()])})
    assert [g[1:] for g in said(fr)] == [["warn", "'Float (Duration)' gives seconds, but it is plugged into this node's length input, which counts frames. Plug it into this node's seconds input instead."]], said(fr)
    # a link that comes in through the subgraph's inputs is a source, known when the workflow runs: not "a link that leads nowhere"
    out = gsrc("", id=None, type="", output="", outside=True)
    frame, fr = open_embedded(page, base, {"state": REF2, "embeddings": [], "graph": graph_of({"length": out, "width": out}, [h3_all(length=out, prompt=out, width=out)])})
    got = said(fr)
    assert [g[:2] for g in got] == [["prompt_other", "warn"], ["length_other", "info"], ["size_other", "info"]], got
    assert all("outside this subgraph" in g[2] and "leads nowhere" not in g[2] and "another node" not in g[2] for g in got), got
    assert "only known when the workflow runs" in got[1][2] and "only known when the workflow runs" in got[2][2]
    assert f"length comes from outside this subgraph; {RUNTIME} 124 frames" in fr.evaluate(STRIP), fr.evaluate(STRIP)
    assert f"width comes from outside this subgraph; {RUNTIME}" in fr.evaluate(STRIP), fr.evaluate(STRIP)
    rows = fr.evaluate("[...document.querySelectorAll('#wireRows .wrow')].map(e=>e.innerText.replace(/\\s+/g,' ').trim())")
    assert rows[1] == "length_frames → length comes from outside this subgraph", rows


def test_unsaved_is_said_and_the_editor_stays(page, base):
    frame, fr = open_embedded(page, base, {"state": REF2, "embeddings": [], "graph": graph_of(h3=[h3_all()])})
    assert fr.evaluate("$('saveErr').hidden") is True
    frame.locator("#bSave").click()
    wait_msg(page, "h3pb:save")
    page.evaluate("send({type:'h3pb:unsaved'})")
    fr.wait_for_function("!$('saveErr').hidden")
    assert "no longer in the workflow" in fr.evaluate("$('saveErr').innerText") and fr.evaluate("last.plain.length") > 0
    assert fr.evaluate("$('saveErr').querySelectorAll('svg').length") == 1
    # trying again hides the note until ComfyUI answers again
    frame.locator("#bSave").click()
    assert fr.evaluate("$('saveErr').hidden") is True
    # the page on its own has the note hidden and takes no such message
    page.goto(base + "/docs/index.html?packs=")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    page.evaluate("postMessage({type:'h3pb:unsaved'},'*')")
    page.wait_for_timeout(100)
    assert page.evaluate("$('saveErr').hidden") is True


def test_fix_is_asked_only_by_a_click(page, base):
    g = graph_of(h3=[h3_all(prompt=None, length=None)])
    frame, fr = open_embedded(page, base, {"state": REF2, "embeddings": [], "graph": g})
    asked = lambda: page.evaluate("window.msgs.filter(m=>m.type==='h3pb:fix')")  # noqa: E731
    assert fr.evaluate(PROBS) == ["prompt", "length"]
    # drawing, new facts, moving about, undo: nothing is asked of ComfyUI
    fr.evaluate("render();setGraph(%s);undo&&undo();render()" % json.dumps(g))
    for tab in ("refs", "clip"):
        frame.locator(f"#tabs button[data-t={tab}]").click()
    frame.locator("#wfix_prompt").hover()
    page.wait_for_timeout(100)
    assert asked() == []
    frame.locator("#wfix_prompt").click()
    assert wait_msg(page, "h3pb:fix") == {"type": "h3pb:fix", "id": "prompt", "links": [{"from": [1, "prompt"], "to": [2, "prompt"]}]}
    # while that is out, no second request can be sent, and redrawing does not send it again
    assert fr.evaluate("[...document.querySelectorAll('#wireProbs button')].every(b=>b.disabled)")
    fr.evaluate("render();$('wfix_length').click();$('wfix_prompt').click();askFix(wiringProblems()[1].fix)")
    page.wait_for_timeout(100)
    assert len(asked()) == 1
    # an answer that does not come from ComfyUI's window (here: from the page itself) is not an answer
    fr.evaluate("window.postMessage(%s,'*')" % json.dumps({"type": "h3pb:fixed", "id": "prompt", "ok": True, "graph": graph_of()}))
    page.wait_for_timeout(100)
    assert fr.evaluate("GRAPH.h3.length") == 1 and fr.evaluate("$('wireMsg').textContent") == "" and fr.evaluate("$('wfix_prompt').disabled")
    # an answer for some other fix is not the one awaited
    done = graph_of(h3=[h3_all(length=None)])
    page.evaluate("send(%s)" % json.dumps({"type": "h3pb:fixed", "id": "size", "ok": True, "graph": graph_of()}))
    page.wait_for_timeout(100)
    assert fr.evaluate("GRAPH.h3.length") == 1 and fr.evaluate("$('wireMsg').textContent") == ""
    # the answer brings new facts: the preview and the card follow them, the saved state is untouched
    loaded = fr.evaluate("JSON.stringify(stateForSave())")
    page.evaluate("send(%s)" % json.dumps({"type": "h3pb:fixed", "id": "prompt", "ok": True, "graph": done}))
    fr.wait_for_function("$('wireMsg').textContent!==''")
    assert fr.evaluate(PROBS) == ["length"] and fr.evaluate("!$('wfix_length').disabled")
    assert fr.evaluate("JSON.stringify(stateForSave())") == loaded
    assert "Ctrl+Z" in fr.evaluate("$('wireMsg').textContent")
    # a second answer nobody is waiting for changes nothing
    page.evaluate("send(%s)" % json.dumps({"type": "h3pb:fixed", "id": "prompt", "ok": True, "graph": graph_of()}))
    page.wait_for_timeout(100)
    assert fr.evaluate(PROBS) == ["length"]
    # a refusal: the reason is shown as text, and an answer with no usable graph keeps the facts there were
    frame.locator("#wfix_length").click()
    wait_msg(page, "h3pb:fix", 2)
    page.evaluate("send(%s)" % json.dumps({"type": "h3pb:fixed", "id": "length", "ok": False, "reason": HOSTILE}))
    fr.wait_for_function("$('wireMsg').textContent.includes('Nothing was changed')")
    assert HOSTILE in fr.evaluate("$('wireMsg').textContent") and fr.evaluate("document.querySelectorAll('img').length") == 0
    assert fr.evaluate(PROBS) == ["length"] and fr.evaluate("GRAPH.ok") is True
    # an add-on that never answers (an older one): the buttons come back, and the card says what is not known
    fr.evaluate("FIX_PATIENCE=150")
    frame.locator("#wfix_length").click()
    wait_msg(page, "h3pb:fix", 3)
    fr.wait_for_function("$('wireMsg').textContent.includes(\"didn't answer\")&&!$('wfix_length').disabled")
    assert len(asked()) == 3
    # the keyboard reaches a fix like any button
    frame.locator("#wfix_length").focus()
    page.keyboard.press("Enter")
    wait_msg(page, "h3pb:fix", 4)


CAST = {"v": 1, "wording": 4, "ui": {"mode": "i2va", "len": 243, "lenMode": "preset", "shots": 2}, "vary": [],
        "vals": {"subj1_identity": "human \u00b7 woman", "subj1_position": "on the left",
                 "subj2_identity": "human \u00b7 man", "subj2_source": "Picture 1", "subj2_position": "in the center",
                 "subj2_voice": "deep, steady", "subj2_attire": "human \u00b7 in a formal black suit",
                 "subj3_identity": "human \u00b7 child", "subj3_source": "Picture 1", "subj3_position": "on the right",
                 "s1_subj1_action": "interaction \u00b7 looks at the other subject", "s1_subj1_target": "Subject 2",
                 "s1_subj2_action": "", "s1_subj3_action": "", "s2_subj2_action": "stillness \u00b7 waits patiently",
                 "s1_l1_who": "2", "s1_l1_text": "Where is the ferry?", "s1_l2_who": "1,2", "s1_l2_text": "We are late.",
                 "s1_l3_who": "1", "s1_l3_text": "It left at noon.", "s2_l1_who": "2", "s2_l1_text": "Then we wait."}}
VISIBLE_SELECTS = "[...$('p_subjects').querySelectorAll('select')].filter(s=>s.getClientRects().length>0).map(s=>s.id)"
CARDS = ["castCard1", "castCard2", "castCard3"]


def cast(mode="i2va", vary=(), **vals):
    s = json.loads(json.dumps(CAST))
    s["ui"]["mode"] = mode
    s["vary"] = list(vary)
    s["vals"].update(vals)
    return s


def test_cast_strip_add_remove(page, base):
    """One card per person, one editor for the selected one, no form for an empty slot. Removing the middle person keeps
    the others in their slots; nothing of the removed person reaches the prompt, under their name or a later one's."""
    st = cast(vary=["subj2_attire", "s2_subj2_action", "subj1_attire"])
    st["vals"].update(subj3_identity="", s3_l1_who="3", s3_l1_text="A line nobody sees.", s3_subj3_here=False)  # shot 3 is not in use
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    assert frame.locator("#tabs button[data-t=subjects]").inner_text().strip() == "Cast & stage"
    frame.locator("#tabs button[data-t=subjects]").click()
    assert shown(fr, CARDS + ["castAdd"]) == ["castCard1", "castCard2", "castAdd"]
    assert shown(fr, ["sc1", "sc2", "sc3"]) == ["sc1"] and fr.evaluate(VISIBLE_SELECTS) == []
    pressed = "['castPick1','castPick2','castPick3'].filter(id=>$(id)&&$(id).getAttribute('aria-pressed')==='true')"
    assert fr.evaluate(pressed) == ["castPick1"]
    frame.locator("#castPick2").click()
    assert shown(fr, ["sc1", "sc2", "sc3"]) == ["sc2"] and fr.evaluate(pressed) == ["castPick2"]
    assert "Man" in frame.locator("#castCard2").inner_text()
    # add: the next free slot, selected, and only "who is this" until an identity is picked
    frame.locator("#castAdd").click()
    assert shown(fr, CARDS + ["castAdd"]) == CARDS and fr.evaluate(pressed) == ["castPick3"]
    # a slot handed out by Add is clean, down to a line in a shot that is out of sight
    assert fr.evaluate("[v('s3_l1_who'),v('s3_l1_text'),v('s3_subj3_here')]") == ["", "A line nobody sees.", True]
    assert shown(fr, ["sc3", "f_subj3_identity", "f_subj3_attire", "f_subj3_position", "more3"]) == ["sc3", "f_subj3_identity"]
    cchip(frame, "subj3_identity", "child").click()
    assert fr.evaluate("v('subj3_identity')") == "human \u00b7 child"
    assert shown(fr, ["f_subj3_attire", "f_subj3_position", "more3"]) == ["f_subj3_attire", "f_subj3_position", "more3"]
    cchip(frame, "subj3_position", "on the right").click()
    assert "Where is the ferry?" in fr.evaluate("last.plain") and "We are late." in fr.evaluate("last.plain")
    page.wait_for_timeout(400)
    # remove the middle person
    frame.locator("#castRm2").click()
    assert shown(fr, CARDS + ["castAdd"]) == ["castCard1", "castCard3", "castAdd"]
    assert fr.evaluate("[v('subj1_identity'),v('subj1_position'),v('subj3_identity'),v('subj3_position')]") == [
        "human \u00b7 woman", "on the left", "human \u00b7 child", "on the right"]
    left = fr.evaluate("Object.keys(FRESH).filter(id=>/^(s\\d+_)?subj2_/.test(id)&&v(id)!==FRESH[id])")
    assert left == [], left
    assert fr.evaluate("[...locks].sort()") == ["subj1_attire"]
    # their own lines lose their speaker (and are left out); a line said together goes on without them; nobody points at them
    assert fr.evaluate("['s1_l1_who','s1_l2_who','s1_l3_who','s2_l1_who','s1_subj1_target'].map(v)") == ["", "1", "1", "", "(auto)"]
    plain = fr.evaluate("last.plain")
    assert "Where is the ferry?" not in plain and "Then we wait." not in plain and "We are late." in plain, plain
    assert "the man" not in plain.lower() and plain == node_run(fr.evaluate("stateForSave()"))[0]
    toast = fr.evaluate("$('toast').textContent")
    assert "removed" in toast and "2 of their lines" in toast and "no speaker" in toast, toast
    # the woman's action was aimed at him: it is now aimed at "(auto)", and the toast says so
    assert '1 action aimed at them now points at "(auto)"' in toast, toast
    # the slot is free again: whoever takes it gets none of the removed person's lines, actions or dice
    frame.locator("#castAdd").click()
    assert fr.evaluate(pressed) == ["castPick2"]
    cchip(frame, "subj2_identity", "dancer").click()
    plain = fr.evaluate("last.plain")
    assert "dancer" in plain and "Where is the ferry?" not in plain and "Then we wait." not in plain, plain
    assert "waits patiently" not in plain and fr.evaluate("[...locks].sort()") == ["subj1_attire"]
    assert plain == node_run(fr.evaluate("stateForSave()"))[0]
    # the removal was one step: undo the new person's steps, then one more brings the man and his lines back
    # the removal was one step: one undo takes the dancer's pick back, and exactly one more brings back the man, his
    # lines, the action aimed at him and his dice, all together
    page.wait_for_timeout(400)
    back = lambda: fr.evaluate("['subj2_identity','s1_l1_who','s1_l2_who','s1_subj1_target','subj2_voice','s2_subj2_action'].map(v)")  # noqa: E731
    gone = ["", "", "1", "(auto)", "(none)", ""]
    fr.evaluate("undo()")
    assert back() == gone, back()  # the dancer is unpicked: the state right after Remove (Add itself changes no field)
    fr.evaluate("undo()")
    assert back() == ["human \u00b7 man", "2", "1,2", "Subject 2", "deep, steady", "stillness \u00b7 waits patiently"], back()
    assert fr.evaluate("[...locks].sort()") == ["s2_subj2_action", "subj1_attire", "subj2_attire"]
    fr.evaluate("redo()")
    assert back() == gone and fr.evaluate("[...locks].sort()") == ["subj1_attire"]
    fr.evaluate("undo()")
    # the keyboard reaches a card and a chip like any button
    frame.locator("#castPick1").focus()
    page.keyboard.press("Enter")
    assert fr.evaluate(pressed) == ["castPick1"]
    cchip(frame, "subj1_position", "in the foreground").focus()
    page.keyboard.press("Enter")
    assert fr.evaluate("v('subj1_position')") == "in the foreground"
    assert fr.evaluate("document.activeElement.textContent") == "in the foreground"


def test_card_shows_speaker_number(page, base):
    """The badge is the (S n) the prompt prints: by who speaks first, not by slot. Someone who never speaks has none."""
    frame, fr = open_embedded(page, base, {"state": cast(), "embeddings": []})
    frame.locator("#tabs button[data-t=subjects]").click()
    badge = "['castS1','castS2','castS3'].map(id=>$(id)&&$(id).getClientRects().length?$(id).textContent:null)"
    assert fr.evaluate(badge) == ["S2", "S1", None]
    plain = fr.evaluate("last.plain")
    assert "The man with a deep, steady voice (S1) says" in plain and "(S1,S2) say together" in plain, plain  # nobody else is a man: no position
    assert "The woman (S2) says" in plain, plain
    # a line in a shot that is not in use gives no number
    fr.evaluate("$('s3_l1_who').value='3';$('s3_l1_text').value='Me too.';render()")
    assert fr.evaluate(badge) == ["S2", "S1", None]
    fr.evaluate("$('s1_l1_who').value='3';render()")
    assert fr.evaluate(badge) == ["S2", "S3", "S1"]
    assert "(S1) says" in fr.evaluate("last.plain") and "The child (S1)" in fr.evaluate("last.plain")


def test_clear_resets_every_field(page, base):
    """Clear empties the person and their part in every shot, dice included. Their spoken lines stay with the slot, are
    left out of the prompt while nobody is there, and the editor says so."""
    st = cast(vary=["subj2_attire", "s2_subj2_action", "subj2_identity", "s1_weather"], subj2_appearance="human \u00b7 tall",
              subj2_state="human \u00b7 looking exhausted", subj2_prop="human \u00b7 holding a violin", subj2_retention="weak_reference",
              s1_subj2_here=False, s2_subj2_target="Subject 1")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    frame.locator("#tabs button[data-t=subjects]").click()
    frame.locator("#castPick2").click()
    mine = "Object.keys(FRESH).filter(id=>/^(s\\d+_)?subj2_/.test(id))"
    assert len(fr.evaluate(mine)) >= 9 + 3 * fr.evaluate("maxShots()")
    assert len(fr.evaluate(mine + ".filter(id=>v(id)!==FRESH[id])")) >= 10
    frame.locator("#castClr2").click()
    assert fr.evaluate(mine + ".filter(id=>v(id)!==FRESH[id])") == []
    assert fr.evaluate("[...locks].sort()") == ["s1_weather"]
    assert fr.evaluate("['s1_l1_who','s1_l2_who','s2_l1_who','s1_subj1_target'].map(v)") == ["2", "1,2", "2", "Subject 2"]
    plain = fr.evaluate("last.plain")
    assert "Where is the ferry?" not in plain and "Then we wait." not in plain and "man" not in plain.replace("woman", ""), plain
    assert plain == node_run(dict(fr.evaluate("stateForSave()"), vary=[]))[0]
    toast = fr.evaluate("$('toast').textContent")
    assert "cleared" in toast and "3 spoken lines" in toast, toast
    # the card stays while lines still name the slot, with no form but "who is this"
    assert shown(fr, CARDS) == CARDS and shown(fr, ["sc2", "f_subj2_identity", "f_subj2_attire"]) == ["sc2", "f_subj2_identity"]
    assert "3 lines" in frame.locator("#castCard2").inner_text()
    assert fr.evaluate("$('castCard2').querySelector('.cct>span').textContent") == "Subject 2 \u00b7 3 lines waiting"
    # one undo brings everything back
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("['subj2_identity','subj2_voice','subj2_source','subj2_retention','s1_subj2_here'].map(v)") == [
        "human \u00b7 man", "deep, steady", "Picture 1", "weak_reference", False]
    assert fr.evaluate("[...locks].sort()") == ["s1_weather", "s2_subj2_action", "subj2_attire", "subj2_identity"]


def test_removed_persons_voice_is_not_handed_on(page, base):
    """An audio file bound to someone's voice is unbound when that person is removed, so whoever takes the slot next does not
    get it; the toast says so and one undo brings it back. Clear keeps it with the slot, as it keeps their lines."""
    st = cast(mode="ref2va", audio1_role="reference", audio1_voice_of="2", audio2_role="weak_reference", audio2_voice_of="2",
              audio3_role="reference", audio3_voice_of="1")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    assert "<Audio 1> is the voice-timbre reference for <Subject 2>" in fr.evaluate("last.plain")
    frame.locator("#tabs button[data-t=subjects]").click()
    frame.locator("#castRm2").click()
    assert fr.evaluate("['audio1_voice_of','audio2_voice_of','audio3_voice_of'].map(v)") == ["", "", "1"]
    warns = fr.evaluate("last.W.map(w=>w[1])")
    assert not [w for w in warns if "set as the voice of" in w], warns
    toast = fr.evaluate("$('toast').textContent")
    assert "<Audio 1> and <Audio 2> are no longer their voice" in toast, toast
    # whoever takes the slot next is nobody's voice
    frame.locator("#castAdd").click()
    cchip(frame, "subj2_identity", "child").click()
    plain = fr.evaluate("last.plain")
    assert "for <Subject 2>" not in plain and "voice reference for <Subject 2>" not in plain, plain
    assert "<Audio 3> is the voice-timbre reference for <Subject 1>" in plain, plain
    assert plain == node_run(dict(fr.evaluate("stateForSave()"), vary=[]))[0]
    # the removal was one step: undo the child's pick, then one more brings the man back with both voices
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    fr.evaluate("undo()")
    assert fr.evaluate("['subj2_identity','audio1_voice_of','audio2_voice_of','audio3_voice_of'].map(v)") == ["human · man", "2", "2", "1"]
    # Clear keeps the voice with the slot, like the lines, and says so
    page.wait_for_timeout(400)
    frame.locator("#castPick2").click()
    frame.locator("#castClr2").click()
    assert fr.evaluate("['audio1_voice_of','audio2_voice_of'].map(v)") == ["2", "2"]
    toast = fr.evaluate("$('toast').textContent")
    assert "<Audio 1> and <Audio 2> wait here as their voice" in toast, toast
    # outside Full reference the binding is still taken off, but the toast names no audio file the tab does not show
    fr.evaluate("undo()")
    page.wait_for_timeout(400)
    fr.evaluate("setMode('i2va')")
    frame.locator("#castRm2").click()
    assert fr.evaluate("['audio1_voice_of','audio2_voice_of'].map(v)") == ["", ""]
    assert "<Audio" not in fr.evaluate("$('toast').textContent")


def test_dice_hidden_when_useless(page, base):
    """No dice where a draw could change nothing: no option for the type, nobody there, someone not in the shot."""
    st = cast(subj1_identity="object/vehicle \u00b7 vintage car", subj3_identity="", s1_subj2_here=False)
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    dice = lambda fid: fr.evaluate(f"(()=>{{const b=$('f_{fid}').querySelector('.lock');return !!b&&!b.hidden&&b.getClientRects().length>0}})()")
    frame.locator("#tabs button[data-t=subjects]").click()
    # a vintage car can hold nothing: no row, no dice; its other rows have both
    assert fr.evaluate("['subj1_prop','subj1_attire','subj1_identity','subj3_identity','subj3_attire'].map(diceUseful)") == [False, True, True, False, False]
    assert shown(fr, ["f_subj1_prop", "f_subj1_attire"]) == ["f_subj1_attire"]
    assert dice("subj1_attire") and not dice("subj1_prop")
    # a fox can carry one thing or nothing: two outcomes, so the dice are there
    cchip(frame, "subj1_identity", "vintage car").wait_for()
    frame.locator("#castType1 button", has_text="animal").click()
    cchip(frame, "subj1_identity", "red fox").click()
    assert fr.evaluate("diceUseful('subj1_prop')") and dice("subj1_prop") and cchips(fr, "subj1_prop") == ["carrying a small branch in its mouth"]
    # marked, then made useless: the dice stay so the mark can be taken off
    frame.locator("#f_subj1_prop .lock").click()
    frame.locator("#castType1 button", has_text="object").click()
    cchip(frame, "subj1_identity", "sailboat").click()
    assert not fr.evaluate("diceUseful('subj1_prop')") and dice("subj1_prop") and fr.evaluate("locks.has('subj1_prop')")
    frame.locator("#f_subj1_prop .lock").click()
    assert not dice("subj1_prop")
    # Shots: the action of someone who is not in the shot, or of nobody
    frame.locator("#tabs button[data-t=shots]").click()
    assert fr.evaluate("['s1_subj1_action','s1_subj2_action','s1_subj3_action','s2_subj2_action','s3_subj1_action','s1_weather'].map(diceUseful)") == [
        True, False, False, True, False, True]
    assert dice("s1_subj1_action") and not dice("s1_subj2_action") and not dice("s1_subj3_action")
    # the count of combinations follows the same rule
    assert fr.evaluate("locks=new Set(['s1_subj2_action','s1_subj3_action','subj3_attire','subj1_prop']);String(comboSpace().total)") == "1"


def test_person_colour_in_preview(page, base):
    """Each person's mentions in the coloured preview carry their card's colour. Display only: the text is the node's."""
    st = cast(s1_l3_text="I told the man in the center.")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    spans = lambda j: fr.evaluate(f"[...document.querySelectorAll('#ob span.p{j}')].map(e=>e.textContent)")
    assert any("woman on the left" in t for t in spans(1)) and all("man in the center" not in t for t in spans(1)), spans(1)
    assert "the man in the center" in [t.lower() for t in spans(2)] and any("child" in t for t in spans(3)), spans(2)
    assert len(spans(2)) >= 3, spans(2)
    # typed words are never coloured, whatever they say
    assert fr.evaluate("[...document.querySelectorAll('#ob span.d')].some(e=>e.querySelector('[class^=\"p \"],.p1,.p2,.p3'))") is False
    frame.locator("#tabs button[data-t=subjects]").click()
    cols = [fr.evaluate("j=>[getComputedStyle(document.querySelector('#ob span.p'+j)).borderBottomColor,getComputedStyle($('castCard'+j).querySelector('.av')).backgroundColor]", j) for j in (1, 2, 3)]
    assert all(a == b for a, b in cols) and len({a for a, _ in cols}) == 3, cols
    assert fr.evaluate("document.querySelector('#ob span.p2').title") == "Subject 2"
    assert fr.evaluate("last.plain") == node_run(fr.evaluate("stateForSave()"))[0]
    # Full reference: the <Subject N> labels carry the colour, and the definitions still break one per line
    fr.evaluate("setMode('ref2va')")
    assert fr.evaluate("[...document.querySelectorAll('#ob span.l.p2')].every(e=>e.textContent==='<Subject 2>')") is True
    assert fr.evaluate("document.querySelectorAll('#ob span.l.p2').length") >= 3
    assert "\n<Subject 2>" in fr.evaluate("document.querySelector('#ob .os .ot').textContent")
    # an identity from a hand-edited options file is text, not markup
    fr.evaluate("""(()=>{cfg.subjects.identity.human=['<img src=x onerror=window.__x=1>','man'];const s=getState();build();FRESH=getState().vals;
      s.ui.mode='t2va';s.vals.subj1_identity='human \u00b7 <img src=x onerror=window.__x=1>';setState(s)})()""")
    page.wait_for_timeout(100)
    assert fr.evaluate("[document.querySelectorAll('#ob img,#p_subjects img').length,window.__x]") == [0, None]
    assert any("<img" in t for t in spans(1)), spans(1)


def test_chips_drive_the_same_state(page, base):
    """Chips sit on the fields the dropdowns were: the same picks save the same state either way."""
    bare = {"v": 1, "wording": 2, "ui": {"mode": "i2va", "len": 124, "lenMode": "preset", "shots": 1}, "vary": [],
            "vals": {"subj1_identity": "human \u00b7 woman"}}
    picks = [("subj2_identity", "human \u00b7 man", "man"), ("subj2_appearance", "human \u00b7 tall", "tall"),
             ("subj2_attire", "human \u00b7 in a formal black suit", "in a formal black suit"),
             ("subj2_state", "human \u00b7 looking determined", "looking determined"),
             ("subj2_prop", "human \u00b7 holding a violin", "holding a violin"), ("subj2_position", "on the right", "on the right"),
             ("subj2_voice", "deep, steady", "deep, steady"), ("subj2_source", "Picture 1", "In <Picture 1>"),
             ("subj1_attire", "human \u00b7 in a yellow raincoat", "in a yellow raincoat"), ("subj1_position", "on the left", "on the left")]
    frame, fr = open_embedded(page, base, {"state": bare, "embeddings": []})
    for sid, value, _ in picks:  # as the dropdowns did it
        fr.evaluate("([id,x])=>{const s=$(id);s.value=x;s.dispatchEvent(new Event('change'))}", [sid, value])
    by_select = fr.evaluate("stateForSave()")
    frame, fr = open_embedded(page, base, {"state": bare, "embeddings": []})
    frame.locator("#tabs button[data-t=subjects]").click()
    frame.locator("#castAdd").click()
    for sid, value, label in picks:
        j = sid[4]
        if fr.evaluate(f"$('castPick{j}').getAttribute('aria-pressed')") != "true":
            frame.locator(f"#castPick{j}").click()
        if sid.endswith("voice") and not fr.evaluate(f"$('more{j}').open"):
            frame.locator(f"#more{j} summary").click()
        cchip(frame, sid, label).click()
        assert fr.evaluate(f"v('{sid}')") == value, sid
        assert fr.evaluate(f"[...$('ch_{sid}').querySelectorAll('button[aria-pressed=true]')].length") == 1, sid
    by_chip = fr.evaluate("stateForSave()")
    assert by_chip == by_select, {k: (by_chip["vals"].get(k), by_select["vals"].get(k)) for k in by_select["vals"] if by_chip["vals"].get(k) != by_select["vals"].get(k)}
    assert "tall" not in fr.evaluate("last.plain") and "black suit" not in fr.evaluate("last.plain")  # the picture shows how they look
    assert "The two people shown in <Picture 1> keep their appearance and clothing: the woman on the left and the man on the right." in fr.evaluate("last.plain")
    assert fr.evaluate("last.plain") == node_run(by_chip)[0]
    # a chip pressed again takes its value off (the identity stays: Clear and remove are for that)
    frame.locator("#castPick2").click()
    cchip(frame, "subj2_position", "on the right").click()
    assert fr.evaluate("v('subj2_position')") == "(none)"
    cchip(frame, "subj2_identity", "man").click()
    assert fr.evaluate("v('subj2_identity')") == "human \u00b7 man"
    # a value that is not in the options file is shown as a chip of its own and kept
    st = json.loads(json.dumps(bare)); st["vals"]["subj1_attire"] = "human \u00b7 in a silver cape"
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    assert any("in a silver cape" in c for c in cchips(fr, "subj1_attire")), cchips(fr, "subj1_attire")
    assert fr.evaluate("stateForSave().vals.subj1_attire") == "human \u00b7 in a silver cape"


def test_look_and_age_names_match_the_node(page, base):
    """Look and age both print as "the {x} woman": two who would read the same get a note, here as in the node."""
    two = {"subj2_identity": "human \u00b7 woman", "subj2_position": "(none)", "subj2_attire": "", "subj1_position": "(none)", "subj3_identity": ""}
    for vals, names in ((dict(subj1_appearance="human \u00b7 elderly", subj2_age="elderly"), ["the woman", "the woman"]),
                        (dict(subj1_appearance="human \u00b7 elderly", subj1_age="teenage", subj2_age="elderly"), ["the teenage woman", "the woman"]),
                        (dict(subj1_appearance="human \u00b7 elderly", subj2_age="elderly", subj2_hair="grey hair"), ["the woman", "the woman with grey hair"])):
        frame, fr = open_embedded(page, base, {"state": cast("t2va", **dict(two, **vals)), "embeddings": []})
        assert fr.evaluate("[1,2].map(j=>short2(j,[1,2]))") == names, (vals, fr.evaluate("[1,2].map(j=>short2(j,[1,2]))"))
        out = node_run(fr.evaluate("stateForSave()"))
        assert fr.evaluate("last.plain") == out[0]
        mine = fr.evaluate("last.W.map(w=>w[1]).filter(m=>m.includes('would both read')||m.includes(' too. Give Subject'))")
        assert mine == [n[2:] for n in out[6].split("\n") if "would both read" in n or " too. Give Subject" in n] and len(mine) == 1, (vals, mine, out[6])
    assert 'Subject 1 and Subject 2 would both read "the woman".' in mine[0] or "reads" in mine[0]


def test_voice_article_matches_the_node(page, base):
    for mode, text in (("i2va", "The man with an elderly, gravelly voice (S1) says: "), ("ref2va", "<Subject 2> (S1) says in an elderly, gravelly voice, ")):
        frame, fr = open_embedded(page, base, {"state": cast(mode, subj2_voice="elderly, gravelly"), "embeddings": []})
        plain = fr.evaluate("last.plain")
        assert text in plain and plain == node_run(fr.evaluate("stateForSave()"))[0], plain
    assert fr.evaluate("[voicePhrase('excited, high-pitched','Indian'),voicePhrase('raspy','',true)]") == [
        "with an excited, high-pitched voice and an Indian accent", "in a raspy voice"]


def test_extras_of_the_last_frame_picture(page, base):
    """Last frame: the other people of <Picture 1> are named in the last shot, the shot the picture belongs to."""
    frame, fr = open_embedded(page, base, {"state": cast("l2va", extras_pic=True, extras_doing="hurry past"), "embeddings": []})
    plain = fr.evaluate("last.plain")
    a, b = next(x for x in plain.split("\n") if "description: " in x).split("[Shot 2]")
    assert "In the background" not in a and "In the background, the other people shown in <Picture 1> hurry past." in b, plain
    assert plain == node_run(fr.evaluate("stateForSave()"))[0]
    frame.locator("#tabs button[data-t=subjects]").click()
    frame.locator("#extrasCard summary").click()
    assert "the last shot" in frame.locator("#extrasHint").inner_text()
    fr.evaluate("setMode('i2va')")
    plain = fr.evaluate("last.plain")
    assert "In the background, the other people shown in <Picture 1> hurry past." in next(x for x in plain.split("\n") if "description: " in x).split("[Shot 2]")[0], plain
    assert "the last shot" not in frame.locator("#extrasHint").inner_text() and plain == node_run(fr.evaluate("stateForSave()"))[0]
    # the list's own entries all take a plural verb
    assert fr.evaluate("castOpts('extras')") == ["", "a few passers-by", "a handful of people", "dozens of people", "other customers", "commuters", "spectators"]


def test_vary_count_equals_the_nodes_picks(page, base):
    """"N vary per run" is the number of picks the node reports: a mark that draws nothing is not counted, and a mark on a
    field that has no dice is not kept."""
    cases = [(dict(vary=["s1_subj2_action", "s1_weather"], s1_subj2_here=False), 1),
             (dict(vary=["subj1_age", "extras_who", "subj2_voice", "s1_weather", "nothing_here", "subj1_accent", "relation", "subj1_position"]), 2),
             # people of the input picture: build and marks are never written for them; a mood and an age can be
             (dict(vary=["subj1_build", "subj2_marks", "subj3_age", "subj1_mood", "subj2_palette"]), 2),
             (dict(vary=["subj1_build", "subj2_marks", "subj3_age", "subj1_mood", "subj3_hair"], subj3_identity="animal \u00b7 stray dog"), 1),
             (dict(vary=["s3_weather", "s2_weather", "subj3_attire", "s1_subj3_action"], subj3_identity=""), 1),
             # nobody is drawn into an empty slot, whatever is marked there (audit finding 2; the node used to draw someone)
             (dict(vary=["subj3_attire", "subj3_identity", "s1_subj3_action"], subj3_identity=""), 0),
             (dict(vary=["subj1_prop", "subj1_attire"], subj1_identity="object/vehicle \u00b7 vintage car"), 2),
             (dict(vary=["s1_subj1_action", "s2_subj2_action", "subj2_state"]), 3)]
    for kw, n in cases:
        st = cast("i2va", **kw)
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        picks = [x for x in node_run(st)[3].split("\n") if " = " in x]
        assert len(picks) == n, (kw, picks)
        assert fr.evaluate("$('lockInfo').textContent") == f"{n} vary per run", (kw, fr.evaluate("$('lockInfo').textContent"), picks)
        saved = fr.evaluate("stateForSave().vary")
        assert all(fr.evaluate("id=>!!$(id)&&!!$(id).dataset.shuf", x) for x in saved), saved
        assert len([x for x in node_run(dict(st, vary=saved))[3].split("\n") if " = " in x]) == n, saved
        assert not {"extras_who", "subj2_voice", "nothing_here", "subj1_accent", "relation", "subj1_position"} & set(saved), saved
        assert ("subj1_age" in saved) == ("subj1_age" in st["vary"])
    assert fr.evaluate("JSON.stringify(stateForSave())===LOADED")


DICE_ROWS = ["age", "build", "hair", "mood", "palette", "marks"]


def test_cast_dice_in_the_editor(page, base):
    """The cast's own dice: on the six rows the node draws, in sight only where a draw can change the prompt, counted as
    the node counts them; a previewed run reads as the node writes those picks."""
    st = cast("i2va", subj3_source="(none)")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    dice = lambda fid: fr.evaluate(f"(()=>{{const b=$('f_{fid}').querySelector('.lock');return !!b&&!b.hidden&&b.getClientRects().length>0}})()")  # noqa: E731
    frame.locator("#tabs button[data-t=subjects]").click()
    frame.locator("#more1 summary").click()
    # someone in the input picture: no dice on build, marks and colours, which are never written for them
    assert [a for a in DICE_ROWS if dice(f"subj1_{a}")] == ["age", "hair", "mood"]
    assert fr.evaluate("%s.map(a=>diceUseful('subj1_'+a))" % json.dumps(DICE_ROWS + ["accent"])) == [True, False, True, True, False, False, False]
    assert fr.evaluate("%s.map(a=>diceUseful('subj3_'+a))" % json.dumps(DICE_ROWS)) == [True] * 6  # the child is new to the scene
    # described in words: all six
    fr.evaluate("setMode('t2va')")
    assert [a for a in DICE_ROWS if dice(f"subj1_{a}")] == DICE_ROWS
    # one marked: the footer counts it and its combinations, and Preview a run draws it like the node
    frame.locator("#f_subj1_mood .lock").click()
    assert fr.evaluate("$('lockInfo').textContent+$('comboInfo').textContent") == "1 vary per run · 7 combinations"
    seen = set()
    for _ in range(90):
        frame.locator("#shuf").click()
        seen.add(fr.evaluate("v('subj1_mood')"))
        assert fr.evaluate("last.plain") == node_run(dict(fr.evaluate("stateForSave()"), vary=[]))[0]
    assert seen == {"", "cheerful", "nervous", "tired", "serious", "relaxed", "irritated"}, seen
    state = fr.evaluate("stateForSave()")
    assert state["vary"] == ["subj1_mood"]
    for seed in range(7):
        out = node_with_cfg(options_file(), state, seed, True)
        assert out[3].split("\n")[0] == f"combination {seed + 1} of 7" and out[3].split("\n")[1].startswith("subj1_mood = "), out[3]
    # back in the picture, a mark on the build changes nothing: not counted, and its dice stay so that it can be taken off
    fr.evaluate("setMode('i2va')")
    fr.evaluate("toggleLock('subj1_build')")
    assert fr.evaluate("$('lockInfo').textContent+$('comboInfo').textContent") == "1 vary per run · 7 combinations"
    assert dice("subj1_build") and not fr.evaluate("diceUseful('subj1_build')")
    alone = "(()=>{const was=[...locks];locks=new Set(['subj1_build']);paintLockInfo();const t=$('lockInfo').textContent+$('comboInfo').textContent;locks=new Set(was);paintLockInfo();return t})()"
    assert fr.evaluate(alone) == "0 vary per run \u00b7 1 combination"
    assert len([x for x in node_run(fr.evaluate("stateForSave()"))[3].split("\n") if " = " in x]) == 1
    frame.locator("#f_subj1_build .lock").click()
    assert not dice("subj1_build") and fr.evaluate("[...locks]") == ["subj1_mood"]
    # Vary all marks what a run can draw: nothing of the build, marks and colours of the two people of the picture
    frame.locator("#varyAll").click()
    marks = fr.evaluate("[...locks].sort()")
    assert [k for k in marks if k[:4] == "subj" and k.split("_", 1)[1] in DICE_ROWS] == sorted(
        [f"subj{j}_{a}" for j in (1, 2) for a in ("age", "hair", "mood")] + [f"subj3_{a}" for a in DICE_ROWS]), marks
    picks = [x.split(" = ")[0] for x in node_run(fr.evaluate("stateForSave()"))[3].split("\n") if " = " in x]
    assert sorted(picks) == marks and fr.evaluate("$('lockInfo').textContent") == f"{len(marks)} vary per run"
    assert fr.evaluate("$('comboInfo').textContent") == " · " + node_with_cfg(options_file(), fr.evaluate("stateForSave()"), 0, True)[3].split("\n")[0].split(" of ")[1] + " combinations"
    # picking someone who is not a person by hand takes the marks of a person's fields along with the fields
    fr.evaluate("(()=>{locks=new Set(['subj3_age','subj3_hair','subj3_attire']);paintLocks();render()})()")
    frame.locator("#castPick3").click()
    frame.locator("#castType3 button", has_text="animal").click()
    cchip(frame, "subj3_identity", "stray dog").click()
    assert fr.evaluate("[...locks]") == ["subj3_attire"] and fr.evaluate("$('lockInfo').textContent") == "1 vary per run"
    # a loaded state: someone who is not a person keeps what their fields hold and their marks through a preview and through
    # the type switch (slot 2 and 3 as well as slot 1), and none of it is drawn or written
    st = cast("t2va", vary=["subj2_age", "subj3_hair", "s1_weather"], subj2_identity="animal · stray dog", subj2_age="elderly",
              subj3_identity="object/vehicle · vintage car", subj3_hair="grey hair")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    fr.evaluate("(()=>{shuffle();$('matchType').click();$('matchType').click();shuffle()})()")
    assert fr.evaluate("[v('subj2_age'),v('subj3_hair'),[...locks].sort()]") == ["elderly", "grey hair", ["s1_weather", "subj2_age", "subj3_hair"]]
    assert fr.evaluate("$('lockInfo').textContent+$('comboInfo').textContent").startswith("1 vary per run · ")
    assert "elderly" not in fr.evaluate("last.plain") and fr.evaluate("last.plain") == node_run(dict(fr.evaluate("stateForSave()"), vary=[]))[0]


def test_batch_runs_read_as_the_node_writes_them(page, base):
    """Batch composes without render(). A formation places people by who first appears together, so a run that changes
    that group must be placed again before it is written: the node has no render() and reads the positions it is given."""
    # (the saved places are the formation's own, so they are not the user's and follow it)
    two = dict(subj2_source="(none)", subj3_source="(none)", formation="side by side", relation="old friends")
    st = cast("t2va", vary=["subj1_hair", "subj2_identity", "subj3_age", "s1_weather"], **two)
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    assert fr.evaluate("[1,2,3].map(j=>v('subj'+j+'_position'))") == ["on the left", "in the center", "on the right"], fr.evaluate("[last.plain,[...own],stageBad]")
    fixed = lambda state: node_run(dict(state, vary=[]))[0]  # noqa: E731
    # the group changes under a run (here: by hand, as a drawn identity or a drawn presence would change it): three become two
    plain, old, state = fr.evaluate("(()=>{$('subj3_identity').value='';const old=compose().plain,r=composePlaced();return[r.plain,old,stateForSave()]})()")
    assert [state["vals"][f"subj{j}_position"] for j in (1, 2)] == ["on the left", "on the right"], state["vals"]
    assert plain == fixed(state) and "side by side" in plain and old != plain, plain
    fr.evaluate("st=>setState({ui:st.ui,vals:st.vals,locks:st.vary,own:st.own},true)", st)
    assert fr.evaluate("[1,2,3].map(j=>v('subj'+j+'_position'))") == ["on the left", "in the center", "on the right"]
    # Batch, both ways: every prompt is the node's for the state it was made from, and the setup comes back
    for mode in ("rand", "all"):
        before = fr.evaluate("JSON.stringify(stateForSave())")
        fr.evaluate(f"(()=>{{bopt.mode={json.dumps(mode)};bopt.n=12;bopt.u=false;bopt.start=5;runBatch()}})()")
        made = fr.evaluate("batch.map(b=>[b.plain,{v:1,wording:2,ui:b.state.ui,vals:b.state.vals,vary:[]}])")
        assert len(made) == 12
        for plain, state in made:
            assert plain == fixed(state), (mode, state["vals"])
            assert "side by side" in plain and [state["vals"][f"subj{j}_position"] for j in (1, 2, 3)] == ["on the left", "in the center", "on the right"]
        assert len({state["vals"]["s1_weather"] for _, state in made}) > 3
        assert mode == "all" or len({state["vals"]["subj1_hair"] for _, state in made}) > 1  # (stepping through, the last field changes fastest)
        assert fr.evaluate("JSON.stringify(stateForSave())") == before
    assert node_with_cfg(options_file(), st, 4, True)[0] == fr.evaluate("(()=>{bopt.mode='all';bopt.n=1;bopt.start=5;runBatch();return batch[0].plain})()")


def test_standalone_shuffle_draws_the_cast_fields(page, base):
    """Stand-alone: Shuffle and Batch draw a person's age, build, hair, mood, colours and marks like any other field; a
    padlock keeps one fixed; Every combination counts them."""
    page.goto(base + "/docs/index.html?packs=")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    assert page.evaluate("isHuman(1)") and page.evaluate("$('comboInfo').textContent") == ""
    assert page.evaluate("%s.map(a=>!!$('f_subj1_'+a).querySelector('.lock'))" % json.dumps(DICE_ROWS + ["accent"])) == [True] * 6 + [False]
    page.evaluate("(()=>{$('subj1_age').value='elderly';toggleLock('subj1_age')})()")
    got = {a: set() for a in DICE_ROWS}
    for _ in range(50):
        page.evaluate("shuffle()")
        human = page.evaluate("isHuman(1)")
        for a in DICE_ROWS:
            x = page.evaluate(f"v('subj1_{a}')")
            assert human or a == "age" or x == "", (a, x)  # drawn as an animal or a thing: nothing of a person's
            if human:
                got[a].add(x)
        state = page.evaluate("getState()")
        assert page.evaluate("last.plain") == node_run({"v": 1, "wording": 3, "ui": state["ui"], "vals": state["vals"], "vary": []})[0]
    assert got["age"] == {"elderly"} and all(len(got[a]) > 2 for a in DICE_ROWS[1:]), got
    # Every combination: everything locked but a mood and a build -> 7 * 7; the locked age is no part of it
    total = page.evaluate("""(()=>{$('subj1_identity').value='human · woman';filterSubj(1);
      locks=new Set([...document.querySelectorAll('#panels select[data-shuf]')].map(s=>s.id));locks.delete('subj1_mood');locks.delete('subj1_build');
      paintLocks();render();return String(comboSpace().total)})()""")
    assert total == "49", total
    made = page.evaluate("(()=>{bopt.mode='all';bopt.n=60;bopt.start=1;runBatch();return batch.map(b=>[b.state.vals.subj1_build,b.state.vals.subj1_mood,b.state.vals.subj1_age].join('|'))})()")
    assert len(made) == 49 == len(set(made)) and all(x.endswith("|elderly") for x in made), made
    assert made[:2] == ["||elderly", "slim||elderly"], made[:3]  # within a subject the first field changes fastest, as in the node


def test_position_that_is_not_text_matches_the_node(page, base):
    for bad in (5, None, True):
        st = cast("t2va", subj1_identity="human \u00b7 elderly fisherman", subj2_identity="human \u00b7 elderly fisherman", subj2_position=bad)
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        plain, out = fr.evaluate("last.plain"), node_run(st)
        assert plain == out[0], (bad, plain, out[0])
        assert "fisherman 5" not in plain and fr.evaluate("v('subj2_position')") == "(none)"
        assert plain == node_run(fr.evaluate("stateForSave()"))[0]


def test_cast_tab_is_compact(page, base):
    """Three people: no dropdown left on the tab, and a much shorter page than three forms of nine dropdowns (1360 px).
    The limit was 900 px before the stage: its closed header row (54 px, with the relation and formation in it) is on the
    tab for everyone, so the limit is 960 px, still 400 px under the old page. Opening the stage is the user's choice."""
    for mode in ("t2va", "i2va", "fl2va", "l2va", "ref2va"):
        frame, fr = open_embedded(page, base, {"state": cast(mode, pic1_role="subject definition"), "embeddings": []})
        frame.locator("#tabs button[data-t=subjects]").click()
        assert fr.evaluate(VISIBLE_SELECTS) == [], mode
        assert fr.evaluate("$('stageCard').open") is False and fr.evaluate("Math.round($('p_subjects').getBoundingClientRect().height)") < 960, mode
        assert fr.evaluate("last.plain") == node_run(fr.evaluate("stateForSave()"))[0], mode
        # nothing sticks out of its card
        wide = fr.evaluate("[...$('p_subjects').querySelectorAll('*')].filter(e=>e.getClientRects().length&&e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).overflowX==='visible').map(e=>e.id||e.className)")
        assert wide == [], (mode, wide)


CAST_ROWS = ["age", "build", "hair", "marks", "palette", "mood", "accent"]


def test_more_details_chips(page, base):
    """More details holds the further ways to describe a person, as chips over the options file's "cast" lists. They reach
    the prompt as the node writes them, are offered for people only, and all but the accent carry dice."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from _load import load_core
    core = load_core()
    c = core.cfg()["cast"]
    st = cast("t2va", subj3_identity="")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    frame.locator("#tabs button[data-t=subjects]").click()
    rows = [f"f_subj1_{a}" for a in CAST_ROWS]
    shown = lambda ids: [i for i in ids if frame.locator("#" + i).is_visible()]  # (what a closed "More details" holds is not visible)  # noqa: E731
    assert shown(rows) == [] and fr.evaluate("$('more1').open") is False
    assert fr.evaluate("Object.fromEntries(%s.map(a=>[a,FRESH['subj1_'+a]]))" % json.dumps(CAST_ROWS)) == {a: "" for a in CAST_ROWS}
    frame.locator("#more1 summary").click()
    assert shown(rows) == rows
    for a in CAST_ROWS:
        assert opts(fr, f"subj1_{a}") == c[a] and cchips(fr, f"subj1_{a}") == c[a][1:], a
        # dice on all but the accent, which the node does not draw
        assert fr.evaluate(f"[$('subj1_{a}').dataset.shuf||'',$('f_subj1_{a}').querySelectorAll('.lock').length]") == (["", 0] if a == "accent" else ["1", 1]), a
        assert frame.locator(f"#f_subj1_{a} .lock").count() == (0 if a == "accent" else 1) and (a == "accent" or frame.locator(f"#f_subj1_{a} .lock").is_visible())
    picks = [("age", "middle-aged"), ("hair", "short black hair"), ("marks", "round glasses"), ("mood", "irritated"), ("accent", "British"),
             ("build", "slim"), ("palette", "dark tones")]
    for a, x in picks:
        cchip(frame, f"subj1_{a}", x).click()
        assert fr.evaluate(f"v('subj1_{a}')") == x
    plain = fr.evaluate("last.plain")
    assert ("a middle-aged slim woman with short black hair, with round glasses, dressed in dark tones, the clothes fitted to that build, in an irritated mood, on the left of the frame") in plain, plain
    assert "The woman with a British accent (S2) says: " in plain, plain
    assert fr.evaluate("$('prev1').textContent") == "A middle-aged slim woman with short black hair, with round glasses, dressed in dark tones, the clothes fitted to that build, in an irritated mood."
    summ = fr.evaluate("$('moreSum1').textContent")
    assert "British accent" in summ and "middle-aged" in summ and "short black hair" in summ, summ
    state = fr.evaluate("stateForSave()")
    assert {a: state["vals"][f"subj1_{a}"] for a, _ in picks} == dict(picks) and state["vary"] == []
    assert plain == node_run(state)[0]
    # marked to vary: a run draws each from its own list (the accent has no dice, so its mark is not kept and it stays)
    fr.evaluate("setState({...getState(),locks:%s.map(a=>'subj1_'+a)})" % json.dumps(CAST_ROWS))
    assert fr.evaluate("[...locks].sort()") == sorted("subj1_" + a for a in CAST_ROWS if a != "accent")
    assert fr.evaluate("String(comboSpace().total)") == str(7 * 7 * 9 * 7 * 6 * 6) and fr.evaluate("$('lockInfo').textContent") == "6 vary per run"
    assert fr.evaluate("$('comboInfo').textContent") == " \u00b7 111,132 combinations"
    got = {a: set() for a in CAST_ROWS}
    for _ in range(60):
        fr.evaluate("shuffleCore()")
        for a in CAST_ROWS:
            got[a].add(fr.evaluate(f"v('subj1_{a}')"))
    assert got["accent"] == {"British"} and all(len(got[a]) > 3 and got[a] <= set(c[a]) for a in CAST_ROWS if a != "accent"), got
    fr.evaluate("(()=>{%s.forEach(([a,x])=>{$('subj1_'+a).value=x});locks=new Set();paintLocks();render()})()" % json.dumps(picks))
    assert fr.evaluate("$('lockInfo').textContent+$('comboInfo').textContent") == ""
    # someone who is in the input picture is not described again: the card says so, and the prompt adds only what the picture leaves open
    fr.evaluate("setMode('i2va')")
    assert fr.evaluate("$('prev1').textContent") == "Shown in <Picture 1>, so their look is not described again."
    plain = fr.evaluate("last.plain")
    assert "the woman on the left and the man in the center. The woman, in an irritated mood, looks at the man." in plain, plain
    assert "middle-aged" not in plain and "glasses" not in plain and "dark tones" not in plain, plain
    assert "The woman with a British accent (S2) says: " in plain and plain == node_run(fr.evaluate("stateForSave()"))[0], plain
    fr.evaluate("setMode('t2va')")
    # a chip pressed again takes the value off
    cchip(frame, "subj1_mood", "irritated").click()
    assert fr.evaluate("v('subj1_mood')") == "" and "mood" not in fr.evaluate("last.plain")
    # someone who is not a person: the rows are not offered, and what the fields still hold is not written
    # (a state can still bring such fields: loading changes nothing)
    fr.evaluate("$('subj1_identity').value='animal · stray dog';filterSubj(1);render()")
    assert shown(rows) == [] and fr.evaluate("v('subj1_age')") == "middle-aged"
    plain = fr.evaluate("last.plain")
    assert "middle-aged" not in plain and "accent" not in plain and "glasses" not in plain and "a stray dog, on the left of the frame" in plain, plain
    assert plain == node_run(fr.evaluate("stateForSave()"))[0]
    assert "accent" not in fr.evaluate("$('moreSum1').textContent")
    fr.evaluate("$('subj1_identity').value='human · woman';filterSubj(1);render()")
    # switching the type by hand takes the fields that are a person's off, so they do not come back with the next person:
    # one undo step together with the switch
    held = [x for a, x in picks if a != "mood"]
    left = lambda: fr.evaluate("%s.map(a=>v('subj1_'+a)).filter(Boolean)" % json.dumps([a for a, _ in picks]))  # noqa: E731
    assert left() == held
    page.wait_for_timeout(400)
    frame.locator("#castType1 button", has_text="animal").click()
    cchip(frame, "subj1_identity", "stray dog").click()
    assert fr.evaluate("v('subj1_identity')") == "animal · stray dog" and left() == []
    page.wait_for_timeout(400)
    frame.locator("#castType1 button", has_text="human").click()
    cchip(frame, "subj1_identity", "man").click()
    plain = fr.evaluate("last.plain")
    assert left() == [] and fr.evaluate("$('moreSum1').textContent") == "", fr.evaluate("$('moreSum1').textContent")
    assert "a man, on the left of the frame" in plain and "middle-aged" not in plain and "accent" not in plain, plain
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("v('subj1_identity')") == "animal · stray dog" and left() == []
    fr.evaluate("undo()")
    assert fr.evaluate("v('subj1_identity')") == "human · woman" and left() == held  # one step back: the woman and all of hers
    # a switch between two kinds of people keeps them
    cchip(frame, "subj1_identity", "chef").click()
    assert left() == held
    # Clear takes them with everything else
    frame.locator("#castClr1").click()
    assert fr.evaluate("%s.map(a=>v('subj1_'+a))" % json.dumps(CAST_ROWS)) == [""] * 7
    # an options file without the lists: the built-in ones; an empty list: no row
    fr.evaluate("""(()=>{const s=getState();s.vals.subj1_identity='human · woman';cfg=JSON.parse(JSON.stringify(cfg));delete cfg.cast;build();FRESH=getState().vals;setState(s)})()""")
    assert opts(fr, "subj1_age") == core.CAST["age"] and opts(fr, "extras_doing") == core.CAST["extras_doing"]
    fr.evaluate("""(()=>{const s=getState();cfg.cast={age:[],hair:{"":1,"a red mohawk":3}};build();FRESH=getState().vals;setState(s);$('more1').open=true;render()})()""")
    assert shown(["f_subj1_age", "f_subj1_hair", "f_subj1_build"]) == ["f_subj1_hair", "f_subj1_build"]
    assert cchips(fr, "subj1_hair") == ["a red mohawk"] and opts(fr, "subj1_age") == [""]


def test_cast_wording_matches_the_node(page, base):
    """The user's main case and its neighbours, word for word against the node: one group sentence for the people of the
    picture, short names after it, each person's part in their colour, the notes about names that read the same."""
    frame, fr = open_embedded(page, base, {"state": cast(), "embeddings": []})
    plain = fr.evaluate("last.plain")
    assert ("The three people shown in <Picture 1> keep their appearance and clothing: the woman on the left, the man in the center and "
            "the child on the right. The woman looks at the man.") in plain, plain
    assert plain.count("<Picture 1>") == 2 and "The man with a deep, steady voice (S1) says: " in plain, plain  # the alignment line and the group
    assert plain == node_run(fr.evaluate("stateForSave()"))[0]
    spans = lambda j: fr.evaluate(f"[...document.querySelectorAll('#ob span.p{j}')].map(e=>e.textContent)")
    assert [spans(j)[0] for j in (1, 2, 3)] == ["the woman on the left", "the man in the center", "the child on the right"], spans(1)
    assert "The woman" in spans(1) and "The man" in spans(2), spans(2)
    notes = lambda out: [n[2:] for n in out[6].split("\n") if "would both read" in n or " too. Give Subject" in n]
    mine = lambda: fr.evaluate("last.W.map(w=>w[1]).filter(m=>m.includes('would both read')||m.includes(' too. Give Subject'))")
    seen = set()
    for mode in ("i2va", "t2va", "fl2va", "l2va", "ref2va"):
        for vals in ({}, {"subj2_identity": "human · woman", "subj2_position": "(none)", "subj2_attire": ""}, {"subj2_identity": "human · woman", "subj1_position": "(none)", "subj2_position": "(none)", "subj2_attire": ""},
                     {"subj3_identity": "animal · stray dog", "subj3_age": "elderly", "subj1_mood": "tired", "subj1_state": "human · smiling faintly"},
                     {"subj2_source": "(none)", "subj3_source": "(none)", "subj2_hair": "a short beard", "subj3_marks": "freckles", "subj2_accent": "Scottish"},
                     {"subj1_identity": "human · man", "subj1_position": "in the center", "subj1_attire": "human · in a yellow raincoat", "subj1_age": "elderly"},
                     {"s1_subj2_here": False, "s1_subj3_here": False, "extras_who": "dozens of people"}):
            frame, fr = open_embedded(page, base, {"state": cast(mode, **vals), "embeddings": []})
            out = node_run(fr.evaluate("stateForSave()"))
            plain = fr.evaluate("last.plain")
            assert plain == out[0], (mode, vals, plain, out[0])
            assert mine() == notes(out), (mode, vals, mine(), notes(out))
            seen |= {k for k in ("keep their appearance and clothing", "appear together", "would both read", " too. Give Subject", "figures",
                                 "the man in a formal black suit", "In the background", "accent") if k in plain + "".join(mine())}
    assert len(seen) == 8, seen


def test_extras_controls(page, base):
    """Background extras: who and what they do, or the other people of the input picture. One sentence in Shot 1."""
    st = cast()
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    frame.locator("#tabs button[data-t=subjects]").click()
    assert fr.evaluate("[FRESH.extras_who,FRESH.extras_doing,FRESH.extras_pic,v('extras_who'),v('extras_doing'),v('extras_pic')]") == [
        "", "go about their business", False, "", "go about their business", False]
    assert fr.evaluate("[$('extrasCard').open,$('extrasSum').textContent]") == [False, ""] and not frame.locator("#ch_extras_who").is_visible()
    frame.locator("#extrasCard summary").click()
    assert shown(fr, ["extrasCard", "f_extras_pic", "f_extras_who", "f_extras_doing"]) == ["extrasCard", "f_extras_pic", "f_extras_who"]
    assert "In the background" not in fr.evaluate("last.plain")
    cchip(frame, "extras_who", "dozens of people").click()
    assert shown(fr, ["f_extras_doing"]) == ["f_extras_doing"]
    plain = fr.evaluate("last.plain")
    assert "The child walks slowly forward. In the background, dozens of people go about their business. " in plain or \
        "In the background, dozens of people go about their business. " in plain.split("[Shot 2]")[0], plain
    assert "In the background" not in plain.split("[Shot 2]")[1]
    cchip(frame, "extras_doing", "watch quietly").click()
    assert "In the background, dozens of people watch quietly." in fr.evaluate("last.plain")
    assert fr.evaluate("$('extrasSum').textContent") == "\u00b7 dozens of people watch quietly"
    cchip(frame, "extras_doing", "watch quietly").click()  # there is always something they do
    assert fr.evaluate("v('extras_doing')") == "watch quietly"
    assert fr.evaluate("last.plain") == node_run(fr.evaluate("stateForSave()"))[0]
    # the other people of the picture
    frame.locator("#f_extras_pic").click()
    assert fr.evaluate("v('extras_pic')") is True and shown(fr, ["f_extras_who", "f_extras_doing"]) == ["f_extras_doing"]
    plain = fr.evaluate("last.plain")
    assert "In the background, the other people shown in <Picture 1> watch quietly." in plain and "dozens of people" not in plain, plain
    state = fr.evaluate("stateForSave()")
    assert [state["vals"][k] for k in ("extras_who", "extras_doing", "extras_pic")] == ["dozens of people", "watch quietly", True]
    assert plain == node_run(state)[0]
    # extras have no colour, no card, no speaker number
    assert fr.evaluate("[...document.querySelectorAll('#ob span.p')].some(e=>/background|other people/.test(e.textContent))") is False
    assert shown(fr, CARDS) == CARDS
    # no input picture: the switch is not offered and means nothing
    fr.evaluate("setMode('t2va')")
    assert shown(fr, ["f_extras_pic", "f_extras_who"]) == ["f_extras_who"]
    plain = fr.evaluate("last.plain")
    assert "In the background, dozens of people watch quietly." in plain and plain == node_run(fr.evaluate("stateForSave()"))[0], plain
    fr.evaluate("setMode('ref2va')")
    plain = fr.evaluate("last.plain")
    assert "In the background, dozens of people watch quietly." in plain and plain == node_run(fr.evaluate("stateForSave()"))[0], plain
    cchip(frame, "extras_who", "dozens of people").click()
    assert fr.evaluate("v('extras_who')") == "" and "In the background" not in fr.evaluate("last.plain")
    assert shown(fr, ["f_extras_doing"]) == []
    # a hand-edited state: values that are not text take the defaults, here as in the node
    odd = cast(extras_who=7, extras_doing=["x"], extras_pic="yes", subj1_age=3, subj2_hair=None)
    frame, fr = open_embedded(page, base, {"state": odd, "embeddings": []})
    assert fr.evaluate("[v('extras_who'),v('extras_doing'),v('extras_pic'),v('subj1_age'),v('subj2_hair')]") == ["", "go about their business", False, "", ""]
    assert fr.evaluate("last.plain") == node_run(odd)[0]


def test_picture_card_lists_only_who_is_in_a_shot(page, base):
    """References, image modes: a picture's card names the subjects the prompt ties to it, so not one who is in no shot
    in use; and it says "People" only when they all are."""
    st = cast("i2va", subj3_identity="animal \u00b7 stray dog")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    who = lambda: fr.evaluate("$('picWho1').textContent")
    assert who() == "In this picture: Subject 1 \u00b7 woman, Subject 2 \u00b7 man, Subject 3 \u00b7 stray dog", who()
    fr.evaluate("$('s1_subj3_here').checked=false;render()")  # still in shot 2
    assert "Subject 3" in who()
    fr.evaluate("$('s2_subj3_here').checked=false;render()")
    assert who() == "People in this picture: Subject 1 \u00b7 woman, Subject 2 \u00b7 man", who()
    assert "stray dog" not in fr.evaluate("last.plain")
    # a shot that is not in use does not count
    fr.evaluate("$('s2_subj3_here').checked=true;setShots(1)")
    assert who() == "People in this picture: Subject 1 \u00b7 woman, Subject 2 \u00b7 man", who()
    fr.evaluate("for(const j of [1,2])$('s1_subj'+j+'_here').checked=false;render()")
    assert who() == "Nobody who is in a shot is tied to this picture.", who()
    fr.evaluate("for(const j of [1,2,3])$('subj'+j+'_identity').value='';render()")
    assert who() == "Nobody is tied to this picture yet.", who()



# ---- Task 14: the stage, relations and formations ----
NOWHERE = {f"subj{j}_position": "(none)" for j in (1, 2, 3)}
POS3 = "[1,2,3].map(j=>v('subj'+j+'_position'))"
PLACE_IDS = "[...own].filter(id=>/_position$/.test(id)).sort()"
TOKENS = "[1,2,3].map(j=>{const t=$('stTok'+j);return t?t.closest('[data-pos]').dataset.pos:null})"
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")


def open_stage(page, base, st):
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    frame.locator("#tabs button[data-t=subjects]").click()
    assert fr.evaluate("$('stageCard').open") is False  # closed until asked for: the tab stays short
    frame.locator("#stageCard summary").click()
    return frame, fr


def drag(page, frame, a, b, dx=0, dy=0):
    """Press on the middle of `a`, move in steps to the middle of `b` (plus an offset), let go."""
    p, q = frame.locator(a).bounding_box(), frame.locator(b).bounding_box()
    page.mouse.move(p["x"] + p["width"] / 2, p["y"] + p["height"] / 2)
    page.mouse.down()
    page.mouse.move(q["x"] + q["width"] / 2 + dx, q["y"] + q["height"] / 2 + dy, steps=6)
    page.mouse.up()


def zone(pos):
    return f"#stage [data-pos={json.dumps(pos)}]"


def test_stage_drag_sets_position(page, base):
    """The stage is another way to set each person's position field: a token per person, a zone per position and a tray
    for "(none)". Dragging, clicking and the arrow keys set the field; the position chips move the token."""
    frame, fr = open_stage(page, base, cast("t2va", **NOWHERE))
    assert sorted(fr.evaluate("[...$('stage').querySelectorAll('[data-pos]')].map(z=>z.dataset.pos)")) == sorted(POSITION_OPTS)
    assert fr.evaluate(TOKENS) == ["(none)"] * 3 and fr.evaluate("document.querySelectorAll('#stage img').length") == 0
    # each token wears its person's colour and says who it is
    assert fr.evaluate("[1,2,3].map(j=>$('stTok'+j).classList.contains('p'+j))") == [True] * 3
    assert fr.evaluate("$('stTok2').getAttribute('aria-label')").startswith("Man, Subject 2, not placed")
    # a drag
    drag(page, frame, "#stTok2", zone("on the left"))
    assert fr.evaluate(POS3) == ["(none)", "on the left", "(none)"] and fr.evaluate(TOKENS) == ["(none)", "on the left", "(none)"]
    assert fr.evaluate("ui.person") == 2 and cchip(frame, "subj2_position", "on the left").get_attribute("aria-pressed") == "true"
    assert fr.evaluate(PLACE_IDS) == ["subj2_position"]
    assert "a man in a formal black suit, on the left of the frame" in fr.evaluate("last.plain")
    # the chip moves the token
    cchip(frame, "subj2_position", "in the background").click()
    assert fr.evaluate(TOKENS)[1] == "in the background"
    # let go outside the stage: nothing changes
    drag(page, frame, "#stTok2", "#castCard1")
    assert fr.evaluate(POS3) == ["(none)", "in the background", "(none)"]
    # a click picks the person (no move), and a click on a zone puts the picked person there
    frame.locator("#stTok3").click()
    assert fr.evaluate("ui.person") == 3 and fr.evaluate(POS3)[2] == "(none)"
    frame.locator(zone("in the foreground")).click(position={"x": 6, "y": 6})
    assert fr.evaluate(POS3) == ["(none)", "in the background", "in the foreground"]
    # the keyboard: arrows move to the neighbouring zone, Delete takes the person off the stage; the focus stays on the token
    frame.locator("#stTok1").focus()
    steps = [("ArrowRight", "in the center"), ("ArrowLeft", "on the left"), ("ArrowLeft", "on the left"), ("ArrowUp", "in the background"),
             ("ArrowDown", "in the center"), ("ArrowRight", "on the right"), ("ArrowDown", "in the foreground"), ("ArrowUp", "in the center"),
             ("Delete", "(none)"), ("ArrowLeft", "in the center")]
    for key, want in steps:
        page.keyboard.press(key)
        assert fr.evaluate("[v('subj1_position'),document.activeElement.id]") == [want, "stTok1"], (key, want)
    assert fr.evaluate("ui.person") == 1 and fr.evaluate("$('stTok1').getAttribute('aria-label')").startswith("Woman, Subject 1, in the center")
    # what is saved is the position field, and the node writes the same prompt
    state = fr.evaluate("stateForSave()")
    assert [state["vals"][f"subj{j}_position"] for j in (1, 2, 3)] == ["in the center", "in the background", "in the foreground"]
    assert fr.evaluate("last.plain") == node_run(state)[0]
    # someone with no identity has no token; a removed person's token goes
    frame.locator("#castRm3").click()
    assert fr.evaluate(TOKENS) == ["in the center", "in the background", None]
    # a touch drag is not taken for scrolling
    assert fr.evaluate("getComputedStyle($('stTok1')).touchAction") == "none"


def test_formation_places_people_but_keeps_hand_placed(page, base):
    """A formation that sets places sets them for the people it is written about, never over a place set by hand, and the
    result is the same whatever the order of the clicks."""
    frame, fr = open_stage(page, base, cast("t2va", **NOWHERE))
    L, C, R = "on the left", "in the center", "on the right"
    assert "standing in a line" in cchips(fr, "formation") and "facing each other" not in cchips(fr, "formation")  # three people
    cchip(frame, "formation", "side by side").click()
    assert fr.evaluate(POS3) == [L, C, R] and fr.evaluate(PLACE_IDS) == [] and fr.evaluate(TOKENS) == [L, C, R]
    plain = fr.evaluate("last.plain")
    assert "Three people appear together, side by side: a woman, on the left of the frame; a man in a formal black suit, in the center of the frame; and a child, on the right of the frame." in plain, plain
    assert plain == node_run(fr.evaluate("stateForSave()"))[0]
    cchip(frame, "formation", "walking together").click()  # names how they move, places nobody
    assert fr.evaluate(POS3) == ["(none)"] * 3 and "appear together, walking together. " in fr.evaluate("last.plain")
    cchip(frame, "formation", "standing in a line").click()
    assert fr.evaluate(POS3) == [L, C, R]
    # a place set by hand stays, through every formation and without one
    frame.locator("#castPick2").click()
    cchip(frame, "subj2_position", "in the foreground").click()
    assert fr.evaluate(POS3) == [L, "in the foreground", R] and fr.evaluate(PLACE_IDS) == ["subj2_position"]
    assert fr.evaluate("$('f_subj2_position').classList.contains('own')") is True and fr.evaluate("$('f_subj1_position').classList.contains('own')") is False
    cchip(frame, "formation", "side by side").click()
    assert fr.evaluate(POS3) == [L, "in the foreground", R]
    hand_last = fr.evaluate("stateForSave()")
    cchip(frame, "formation", "side by side").click()  # off
    assert fr.evaluate("v('formation')") == "" and fr.evaluate(POS3) == ["(none)", "in the foreground", "(none)"]
    # the other order of clicks: by hand first, then the formation
    frame2, fr2 = open_stage(page, base, cast("t2va", **NOWHERE))
    drag(page, frame2, "#stTok2", zone("in the foreground"))
    cchip(frame2, "formation", "side by side").click()
    hand_first = fr2.evaluate("stateForSave()")
    assert hand_first["vals"] == hand_last["vals"] and hand_first["own"] == hand_last["own"]
    frame, fr = frame2, fr2
    # someone placed by hand on one of the formation's places: the others take what is left
    drag(page, frame, "#stTok2", zone(L))
    assert fr.evaluate(POS3) == [C, L, R] and fr.evaluate(PLACE_IDS) == ["subj2_position"]
    # ... and "(none)" by hand is a choice too
    cchip(frame, "subj2_position", L).click()
    assert fr.evaluate(POS3) == [L, "(none)", R] and fr.evaluate(PLACE_IDS) == ["subj2_position"]
    # a place that changed without a click on a chip or the stage (set from elsewhere on the page) is kept like one set by hand
    fr.evaluate("own.delete('subj2_position');render()")
    assert fr.evaluate(POS3) == [L, C, R] and fr.evaluate(PLACE_IDS) == []
    fr.evaluate("$('subj3_position').value='in the background';render()")
    assert fr.evaluate(POS3) == [L, R, "in the background"] and fr.evaluate(PLACE_IDS) == ["subj3_position"]
    fr.evaluate("own.delete('subj3_position');render();$('subj2_position').value='(none)';render()")
    assert fr.evaluate(POS3) == [L, "(none)", R] and fr.evaluate(PLACE_IDS) == ["subj2_position"]
    # handing the places back to the formation
    assert shown(fr, ["stageFollow"]) == ["stageFollow"]
    frame.locator("#stageFollow").click()
    assert fr.evaluate(POS3) == [L, C, R] and fr.evaluate(PLACE_IDS) == [] and shown(fr, ["stageFollow"]) == []
    # picking, by hand, the very place the formation gives is not a mark
    frame.locator("#castPick1").click()
    cchip(frame, "subj1_position", R).click()
    cchip(frame, "subj1_position", L).click()
    assert fr.evaluate(POS3) == [L, C, R] and fr.evaluate(PLACE_IDS) == []
    # one step back is one step
    page.wait_for_timeout(400)  # (changes made within a moment of each other are one step)
    cchip(frame, "formation", "side by side").click()
    assert fr.evaluate(POS3) == ["(none)"] * 3
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert fr.evaluate("v('formation')") == "side by side" and fr.evaluate(POS3) == [L, C, R] and fr.evaluate(PLACE_IDS) == []
    # two people: left and right; a formation for two is on offer now
    frame.locator("#castRm3").click()
    assert fr.evaluate("[1,2].map(j=>v('subj'+j+'_position'))") == [L, R]
    assert "facing each other" in cchips(fr, "formation") and "standing in a line" not in cchips(fr, "formation")
    cchip(frame, "formation", "facing each other").click()
    assert fr.evaluate("[1,2].map(j=>v('subj'+j+'_position'))") == [L, R]
    assert "Two people appear together, facing each other: a woman, on the left of the frame; and a man in a formal black suit, on the right of the frame." in fr.evaluate("last.plain")
    # whoever is not part of the sentence is not placed: the man now comes in in shot 2
    fr.evaluate("$('s1_subj2_here').checked=false;render()")
    assert fr.evaluate("[1,2].map(j=>v('subj'+j+'_position'))") == ["(none)", "(none)"] and fr.evaluate(PLACE_IDS) == []
    fr.evaluate("$('s1_subj2_here').checked=true;render()")
    assert fr.evaluate("[1,2].map(j=>v('subj'+j+'_position'))") == [L, R]
    state = fr.evaluate("stateForSave()")
    assert fr.evaluate("last.plain") == node_run(state)[0]
    # a saved state comes back as it was: the formation's places are still the formation's
    frame, fr = open_stage(page, base, state)
    assert fr.evaluate("[1,2].map(j=>v('subj'+j+'_position'))") == [L, R] and fr.evaluate(PLACE_IDS) == []
    cchip(frame, "formation", "facing each other").click()
    assert fr.evaluate("[1,2].map(j=>v('subj'+j+'_position'))") == ["(none)", "(none)"]
    # a state from before the formation existed: the places it holds are the user's
    frame, fr = open_stage(page, base, cast("t2va"))
    cchip(frame, "formation", "side by side").click()
    assert fr.evaluate(POS3) == [L, C, R] and fr.evaluate(PLACE_IDS) == ["subj1_position", "subj2_position", "subj3_position"]
    frame, fr = open_stage(page, base, cast("t2va", subj3_position="in the background"))
    cchip(frame, "formation", "side by side").click()
    assert fr.evaluate(POS3) == [L, C, "in the background"]


def test_formation_leaves_the_picture_alone(page, base):
    """Where people are in an input picture is the picture's to say: a formation is written, but it places nobody who is
    in a picture; it places people who are new to the scene."""
    frame, fr = open_stage(page, base, cast("i2va", **NOWHERE))
    cchip(frame, "formation", "side by side").click()
    assert fr.evaluate(POS3) == ["(none)"] * 3 and fr.evaluate(PLACE_IDS) == []
    plain = fr.evaluate("last.plain")
    assert "The three people shown in <Picture 1>, side by side, keep their appearance and clothing: the woman, the man and the child." in plain, plain
    assert "<Picture 1>" in fr.evaluate("$('stageNote').textContent") and "where they are in it" in fr.evaluate("$('stageNote').textContent")
    assert plain == node_run(fr.evaluate("stateForSave()"))[0]
    # two who are new to the scene, next to the woman of the picture
    fr.evaluate("for(const j of [2,3]){$('subj'+j+'_source').value='(none)'}render()")
    assert fr.evaluate(POS3) == ["(none)", "on the left", "on the right"] and fr.evaluate(PLACE_IDS) == []
    plain = fr.evaluate("last.plain")
    assert "Two people appear together, side by side: a man in a formal black suit, on the left of the frame; and a child, on the right of the frame." in plain, plain
    assert plain == node_run(fr.evaluate("stateForSave()"))[0]


def test_unwritable_chip_is_marked_not_hidden(page, base):
    """A relation or a formation the cast cannot carry is not on offer; one that is picked already stays in sight, marked
    as not written, with the reason, on the closed card too. Never dropped without a word."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from _load import load_core
    c = load_core().cfg()["cast"]
    st = cast("t2va", subj3_identity="", **NOWHERE)
    frame, fr = open_stage(page, base, st)
    marked = lambda sid: fr.evaluate(f"[...$('ch_{sid}').querySelectorAll('button.nw')].map(b=>b.textContent)")  # noqa: E731
    notes = lambda: [w[1] for w in fr.evaluate("last.W.map(w=>[w[0],w[1]])") if w[0] == "subjects" and w[1].startswith('"')]  # noqa: E731
    assert fr.evaluate("[FRESH.relation,FRESH.formation,v('relation'),v('formation')]") == [""] * 4
    assert cchips(fr, "relation") == c["relations"][1:] and cchips(fr, "formation") == [x for x in c["formations"][1:] if x != "standing in a line"]
    assert fr.evaluate("$('stageSum').textContent") == ""
    cchip(frame, "relation", "a couple").click()
    cchip(frame, "formation", "facing each other").click()
    assert "A woman and a man in a formal black suit appear together as a couple, facing each other." in fr.evaluate("last.plain") or \
        "Two people appear together as a couple, facing each other: " in fr.evaluate("last.plain"), fr.evaluate("last.plain")
    assert marked("relation") == [] and notes() == [] and "not written" not in fr.evaluate("$('stageSum').textContent")
    assert "a couple" in fr.evaluate("$('stageSum').textContent") and "facing each other" in fr.evaluate("$('stageSum').textContent")
    assert "Shot 1" in fr.evaluate("$('stageNote').textContent") and shown(fr, ["stageWarn"]) == []
    # a third person joins
    frame.locator("#castAdd").click()
    cchip(frame, "subj3_identity", "child").click()
    plain = fr.evaluate("last.plain")
    assert "a couple" not in plain and "facing each other" not in plain and " appear together" in plain, plain
    pair = [x for x in c["relations"][1:] if x.startswith("a ")]
    assert cchips(fr, "relation") == [x for x in c["relations"][1:] if x == "a couple" or x not in pair]  # the other pairs are not on offer
    assert marked("relation") == ["a couple"] and marked("formation") == ["facing each other"]
    assert cchip(frame, "relation", "a couple").get_attribute("aria-pressed") == "true" and "not written" in cchip(frame, "relation", "a couple").get_attribute("aria-label")
    want = ['"a couple" is for two people, but 3 appear together, so it is not written.', '"facing each other" is for two people, but 3 appear together, so it is not written.']
    assert notes() == want, notes()
    assert shown(fr, ["stageWarn"]) == ["stageWarn"] and all(w in fr.evaluate("$('stageWarn').textContent") for w in want)
    state = fr.evaluate("stateForSave()")
    out = node_run(state)
    assert out[0] == plain and all("- " + w in out[6].split("\n") for w in want), out[6]
    assert [state["vals"]["relation"], state["vals"]["formation"]] == ["a couple", "facing each other"]  # kept, not cleared behind the user's back
    # the closed card says so too
    frame.locator("#stageCard summary").click()
    assert fr.evaluate("$('stageCard').open") is False and frame.locator("#stageSum").is_visible()
    assert fr.evaluate("$('stageSum').textContent").count("not written") == 2 and fr.evaluate("$('stageCard').classList.contains('nw')") is True
    frame.locator("#stageCard summary").click()
    # picking one that fits replaces it; the one that did not fit is then no longer on offer
    cchip(frame, "relation", "old friends").click()
    assert "appear together as old friends" in fr.evaluate("last.plain") and "a couple" not in cchips(fr, "relation") and marked("relation") == []
    cchip(frame, "formation", "facing each other").click()  # a marked chip is taken off with a click
    assert fr.evaluate("v('formation')") == "" and notes() == [] and "facing each other" not in cchips(fr, "formation")
    # removing someone says what is no longer written, and keeps it
    cchip(frame, "formation", "standing in a line").click()
    assert "standing in a line" in fr.evaluate("last.plain")
    frame.locator("#castRm3").click()
    toast = fr.evaluate("$('toast').textContent")
    assert '"standing in a line" is no longer written' in toast and "old friends" not in toast, toast
    assert marked("formation") == ["standing in a line"] and "as old friends" in fr.evaluate("last.plain")
    cchip(frame, "formation", "standing in a line").click()
    # ... and so does clearing someone
    frame.locator("#castClr2").click()
    toast = fr.evaluate("$('toast').textContent")
    assert "cleared" in toast and '"old friends" is no longer written' in toast, toast
    assert marked("relation") == ["old friends"] and fr.evaluate("v('relation')") == "old friends"
    page.wait_for_timeout(400)
    fr.evaluate("undo()")
    assert "as old friends" in fr.evaluate("last.plain") and marked("relation") == []
    # nobody first appears together: the man comes in in shot 2
    fr.evaluate("$('s1_subj2_here').checked=false;render()")
    plain = fr.evaluate("last.plain")
    assert "old friends" not in plain and notes() == ['"old friends" isn\'t written because nobody first appears together with someone else.']
    assert cchips(fr, "relation") == ["old friends"] and marked("relation") == ["old friends"]  # nothing else is on offer: there is no sentence to carry it
    assert shown(fr, ["f_formation"]) == [] and "different shots" in fr.evaluate("$('stageNote').textContent")
    out = node_run(fr.evaluate("stateForSave()"))
    assert out[0] == plain and "- " + notes()[0] in out[6].split("\n")
    # Full reference has no such sentence
    fr.evaluate("$('s1_subj2_here').checked=true;setMode('ref2va')")
    plain = fr.evaluate("last.plain")
    assert "old friends" not in plain and notes() == ['"old friends" isn\'t written: Full reference names its subjects one by one and has no sentence for people who appear together.']
    assert marked("relation") == ["old friends"] and "Full reference" in fr.evaluate("$('stageNote').textContent")
    out = node_run(fr.evaluate("stateForSave()"))
    assert out[0] == plain and "- " + notes()[0] in out[6].split("\n")
    fr.evaluate("setMode('t2va')")
    assert "appear together as old friends" in fr.evaluate("last.plain") and marked("relation") == [] and notes() == []
    # one person: nothing to pick, and the card says what is missing
    cchip(frame, "relation", "old friends").click()
    frame.locator("#castRm2").click()
    assert shown(fr, ["f_relation", "f_formation"]) == [] and "second" in fr.evaluate("$('stageNote').textContent")
    # a hand-edited state: a value that is not in the list is written as it is and shown; one that is not text is the default
    odd = cast("t2va", subj3_identity="", relation="sworn enemies", formation=7, **NOWHERE)
    frame, fr = open_stage(page, base, odd)
    assert fr.evaluate("[v('relation'),v('formation')]") == ["sworn enemies", ""]
    assert "appear together as sworn enemies." in fr.evaluate("last.plain") and fr.evaluate("last.plain") == node_run(odd)[0]
    assert "sworn enemies (not in config)" in cchips(fr, "relation")
    # the chips carry no dice, and the page still has no dropdown in sight
    assert fr.evaluate("['relation','formation'].map(id=>!!$('f_'+id).querySelector('.lock'))") == [False, False]
    assert fr.evaluate(VISIBLE_SELECTS) == []


def test_relation_wording_matches_the_node(page, base):
    """Relations and formations for two and three people, in words and in a picture: the preview is the node's prompt."""
    cases = [("t2va", {}, "old friends", "seated around a table", "Three people appear together as old friends, seated around a table: "),
             ("i2va", {}, "old friends", "", "The three people shown in <Picture 1>, old friends, keep their appearance and clothing: the woman on the left, the man in the center and the child on the right."),
             ("i2va", {}, "siblings", "walking together", "The three people shown in <Picture 1>, siblings, walking together, keep their appearance and clothing: "),
             ("i2va", {"subj3_identity": ""}, "a couple", "side by side", "The two people shown in <Picture 1>, a couple, side by side, keep their appearance and clothing: the woman on the left and the man in the center."),
             ("l2va", {"subj3_identity": ""}, "a teacher and student", "", "The two people shown in <Picture 1>, a teacher and student, keep"),
             ("fl2va", {"subj2_source": "Picture 2", "subj3_source": "Picture 2"}, "rivals", "", "The two people shown in <Picture 2>, rivals, keep")]
    for mode, more, rel, form, want in cases:
        st = cast(mode, relation=rel, formation=form, **more)
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        plain = fr.evaluate("last.plain")
        assert want in plain, (mode, plain)
        out = node_run(fr.evaluate("stateForSave()"))
        assert out[0] == plain and plain == node_run(st)[0], mode
        # every mention keeps its person's colour
        assert fr.evaluate("[...document.querySelectorAll('#ob span.p1')].length") > 0, mode
        assert not [w for w in fr.evaluate("last.W.map(w=>w[1])") if "written" in w], mode


def test_relation_goes_into_the_first_group_only(page, base):
    """With room for a second group (an options file with four subjects), only the clip's first group sentence carries the
    relation and the formation. The lists come from the options file's "cast", or are built in when the file has none."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from _load import load_core
    core = load_core()
    real = core.cfg

    def node_with(change, state):
        def fake():
            c = real()
            change(c)
            return c
        core.cfg = fake
        try:
            return node_run(state)
        finally:
            core.cfg = real
    four = real()
    four["subjects"]["max_subjects"] = 4
    st = cast("t2va", subj4_identity="human \u00b7 chef", relation="rivals", formation="walking together", **NOWHERE)
    st["vals"].update({"s1_subj3_here": False, "s1_subj4_here": False, "s2_subj3_action": "", "s2_subj4_action": ""})
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": [], "config": four})
    plain = fr.evaluate("last.plain")
    s1, s2 = plain.split("[Shot 2]")
    assert "A woman and a man in a formal black suit appear together as rivals, walking together." in s1, plain
    assert "A child and a chef appear together." in s2 and plain.count("rivals") == 1 and plain.count("walking together") == 1, plain
    assert fr.evaluate("[last.stage.n,last.stage.shot,last.stage.members]") == [2, 1, [1, 2]]
    assert plain == node_with(lambda c: c["subjects"].update(max_subjects=4), fr.evaluate("stateForSave()"))[0]
    # four together: a formation of the list that has no places for four sets none, and the pair is marked
    fr.evaluate("$('s1_subj3_here').checked=true;$('s1_subj4_here').checked=true;$('formation').value='side by side';$('formation').dispatchEvent(new Event('change'))")
    plain = fr.evaluate("last.plain")
    assert "Four people appear together as rivals, side by side: " in plain or " appear together as rivals, side by side." in plain, plain
    assert fr.evaluate("[1,2,3,4].map(j=>v('subj'+j+'_position'))") == ["(none)"] * 4
    assert plain == node_with(lambda c: c["subjects"].update(max_subjects=4), fr.evaluate("stateForSave()"))[0]
    # an options file from before the two lists, and one without "cast": the built-in lists, as in the node
    want = real()["cast"]
    for change in (lambda c: c["cast"].pop("relations"), lambda c: c["cast"].pop("formations"), lambda c: c.pop("cast")):
        older = real()
        change(older)
        st = cast("t2va", subj3_identity="", relation="a couple", formation="side by side", **NOWHERE)
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": [], "config": older})
        frame.locator("#tabs button[data-t=subjects]").click()
        frame.locator("#stageCard summary").click()
        assert cchips(fr, "relation") == want["relations"][1:] and cchips(fr, "formation") == [x for x in want["formations"][1:] if x != "standing in a line"]
        plain = fr.evaluate("last.plain")
        # (opening a state rewrites nothing: the places it brings, "(none)" here, are kept, though the formation would set others)
        assert "A woman and a man in a formal black suit appear together as a couple, side by side." in plain, plain
        assert fr.evaluate(PLACE_IDS) == ["subj1_position", "subj2_position"] and plain == node_with(change, st)[0]
        frame.locator("#stageFollow").click()
        plain = fr.evaluate("last.plain")
        assert "appear together as a couple, side by side: a woman, on the left of the frame; and a man in a formal black suit, on the right of the frame." in plain, plain
        assert plain == node_with(change, fr.evaluate("stateForSave()"))[0]
    # lists of one's own: shown as they are, "" first; a relation that starts with "a" or "an" is for two
    mine = real()
    mine["cast"].update(relations=["in-laws", "", "an aunt and nephew", "A duo"], formations={"": 1, "in a circle": 2, "back to back": 0})
    st = cast("t2va", relation="in-laws", formation="in a circle", **NOWHERE)
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": [], "config": mine})
    frame.locator("#tabs button[data-t=subjects]").click()
    frame.locator("#stageCard summary").click()
    assert cchips(fr, "relation") == ["in-laws"] and cchips(fr, "formation") == ["in a circle", "back to back"]
    assert "appear together as in-laws, in a circle." in fr.evaluate("last.plain")
    frame.locator("#castRm3").click()
    assert cchips(fr, "relation") == ["in-laws", "an aunt and nephew", "A duo"]
    cchip(frame, "relation", "an aunt and nephew").click()
    assert "appear together as an aunt and nephew, in a circle." in fr.evaluate("last.plain")
    assert fr.evaluate("last.plain") == node_with(lambda c: c["cast"].update(mine["cast"]), fr.evaluate("stateForSave()"))[0]


def test_wired_length_moves_nobody(page, base):
    """Facts about the graph are not settings: a formation places people by the editor's own shots, so a wired length that
    leaves a shot out changes the preview and not one saved field."""
    st = cast("t2va", **NOWHERE)
    st["ui"]["shots"] = 4  # the man and the child first appear together in shot 4
    st["vals"].update({f"s{i}_subj{j}_here": False for i in (1, 2, 3) for j in (2, 3)}, s1_subj1_action="", s2_subj2_action="")
    frame, fr = open_stage(page, base, st)
    cchip(frame, "formation", "side by side").click()
    assert fr.evaluate(POS3) == ["(none)", "on the left", "on the right"] and fr.evaluate(PLACE_IDS) == []
    assert "[Shot 4]" in fr.evaluate("last.plain") and "appear together, side by side: a man in a formal black suit, on the left of the frame; and a child, on the right of the frame." in fr.evaluate("last.plain")
    saved = fr.evaluate("JSON.stringify(stateForSave())")
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of({"length": gsrc("Frames", 5)})))  # 5 frames: room for three shots only
    plain = fr.evaluate("last.plain")
    assert "[Shot 4]" not in plain and "side by side" not in plain and fr.evaluate("last.frames") == 5
    assert fr.evaluate(POS3) == ["(none)", "on the left", "on the right"] and fr.evaluate("JSON.stringify(stateForSave())") == saved
    assert '"side by side" isn\'t written because nobody first appears together with someone else.' in fr.evaluate("last.W.map(w=>w[1])")
    assert plain == node_run(json.loads(saved), length=5)[0]
    fr.evaluate("setGraph(null)")
    assert fr.evaluate("JSON.stringify(stateForSave())") == saved and "side by side: a man" in fr.evaluate("last.plain")


def test_formatted_view_keeps_ref_lines(page, base):
    """Full reference in the guide's layout: the label of each section, then its lines. The coloured view shows the same lines as
    the plain text (a line per definition, per retention line and per shot), Copy gives a section as it stands in the prompt, and
    a person is coloured at their label and at the words that describe them where they first appear."""
    st = cast("ref2va", subj1_source="Picture 1", subj2_source="(none)", subj3_source="Video 1", pic1_role="subject definition", pic2_role="style reference",
              pic3_role="frame anchor", s2_anchor="Picture 3", video1_role="structure reference", video1_soundtrack="reference", audio1_role="fully_copy",
              subj1_retention="partially_preserved")
    st["ui"]["shots"] = 2
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    plain = fr.evaluate("last.plain")
    assert plain == node_run(fr.evaluate("stateForSave()"))[0]
    blocks = plain.split("\n\n")
    labels = ["subject_definitions", "summary", "retention_analysis", "detailed_description", "overall_soundscape", "non_diegetic_music"]
    assert [b.split("\n")[0] for b in blocks] == [x + ":" for x in labels], plain
    shown = fr.evaluate("[...document.querySelectorAll('#ob .os')].map(e=>[e.querySelector('.ok').textContent,e.querySelector('.ot').textContent])")
    assert shown == [b.split(":\n", 1) for b in blocks], shown  # the same lines, nothing joined and nothing added
    defs, ret, desc = (shown[k][1].split("\n") for k in (0, 2, 3))
    assert len(defs) == 8 and all(re.match(r"<(Subject|Picture|Video|Audio) \d> is .+\.$", x) for x in defs), defs
    assert len(ret) == 7 and ret[0].startswith("<Subject 1> (appears in [Shot 1], [Shot 2]): partially_preserved - "), ret
    assert [x.split("]")[0] for x in desc[1:]] == ["[Shot 1", "[Shot 2"] and desc[0].startswith("The target video uses a"), desc
    assert fr.evaluate("getComputedStyle(document.querySelector('#ob .ot')).whiteSpace") == "pre-wrap"
    # the markers, the shot marks and the labels keep their look
    marks = fr.evaluate("[...document.querySelectorAll('#ob .os:nth-child(3) b.m')].map(e=>e.textContent)")
    assert marks == ["partially_preserved", "fully_preserved", "attribute_transfer", "fully_preserved", "weak_reference", "reference", "fully_copy"], marks
    assert fr.evaluate("document.querySelectorAll('#ob .os:nth-child(3) span.s').length") == 5  # [Shot n] in the shot notes
    # a person kept from a picture: the label everywhere, and no words about their look in a shot (their reference leads)
    p1 = fr.evaluate("[...document.querySelectorAll('#ob span.p1')].map(e=>e.textContent)")
    assert fr.evaluate("refFirst(1)[0]") == "" and set(p1) == {"<Subject 1>"}, p1
    assert "<Subject 1>, the " not in desc[1] + desc[2], desc
    # a person described in words: the words that describe them where they first appear
    fr.evaluate("$('subj1_retention').value='weak_reference';render()")
    plain = fr.evaluate("last.plain")
    desc = fr.evaluate("last.plain").split("detailed_description:\n")[1].split("\n\n")[0].split("\n")
    p1 = fr.evaluate("[...document.querySelectorAll('#ob span.p1')].map(e=>e.textContent)")
    who = fr.evaluate("refFirst(1)[0]")
    assert who.startswith("the ") and who in p1 and "<Subject 1>" in p1, (who, p1)
    assert f"<Subject 1>, {who}, " in desc[1] and f"<Subject 1>, {who}" not in desc[2], desc
    assert fr.evaluate("[...document.querySelectorAll('#ob span.l')].filter(e=>e.textContent==='<Subject 4>').every(e=>!e.classList.contains('p'))")  # the style picture is nobody's
    # Copy on a section: the label on its own line, as in the prompt
    fr.evaluate("void (copyText=t=>{(window.__copied=window.__copied||[]).push(t)})")
    for k in range(6):
        frame.locator("#ob .os .cp").nth(k).click()
    assert "\n\n".join(fr.evaluate("window.__copied")) == plain
    # the plain view is the prompt itself
    frame.locator("#viewSeg button", has_text="Plain").click()
    assert fr.evaluate("document.querySelector('#ob pre.plain').textContent") == plain
    # the other modes keep their one-line fields and their Copy
    fr.evaluate("setMode('t2va');window.__copied=[]")
    frame.locator("#viewSeg button", has_text="Formatted").click()
    for k in range(3):
        frame.locator("#ob .os .cp").nth(k).click()
    assert "\n\n".join(fr.evaluate("window.__copied")) == fr.evaluate("last.plain") and ":\n" not in fr.evaluate("last.plain")


REFX = {"v": 1, "wording": 4, "ui": {"mode": "ref2va", "len": 243, "lenMode": "preset", "shots": 2}, "vary": [],
        "vals": {"subj1_identity": "human \u00b7 woman", "subj2_identity": "human \u00b7 man", "subj2_source": "Picture 1",
                 "pic1_role": "subject definition", "s1_subj1_here": True, "s1_subj2_here": True, "s2_subj1_here": True, "s2_subj2_here": True}}
REFX_NOTES = r"retention marker|any shot|role is still|frame anchor|soundtrack set|speaks but|voice|layer|score"


def test_full_reference_edges_match_the_node(page, base):
    """Full reference, as the editor and the node write it, for what a hand-edited state can hold (a role, source, soundtrack,
    frame anchor or retention marker that is not one of its list) and for the wording that follows the retention marker,
    someone who is only heard, an age the identity already says and styles of every shape. Before Save and after."""
    cases = [dict(video1_role="", video1_soundtrack="reference", audio1_role="fully_copy"), dict(video1_role=None, video1_soundtrack="fully_copy"),
             dict(video1_role="banana", video1_soundtrack="reference", audio1_role="reference"),
             dict(video1_role="editing source", video1_soundtrack="loud", audio1_role=None, audio2_role="weak_reference"),
             dict(subj2_source=None), dict(subj2_source="Picture 99"), dict(subj2_source=5), dict(pic1_role=None), dict(pic1_role="cover art"),
             dict(s1_anchor="Picture 99"), dict(s1_anchor=None, s2_anchor="Picture 2", pic2_role="frame anchor"),
             dict(s2_anchor="Picture 2", pic2_role="subject definition"),
             dict(subj2_retention="kept"), dict(subj2_retention=None), dict(subj2_retention=""),
             dict(subj2_retention="attribute_transfer", subj2_attire="human \u00b7 in a formal black suit", subj2_position="on the left"),
             dict(subj2_retention="weak_reference", subj2_source="Video 1", video1_role="structure reference"),
             dict(s1_subj2_here=False, s2_subj2_here=False, s2_l1_who="2", s2_l1_text="I remember.", s2_l1_off=True),
             dict(s1_subj2_here=False, s2_subj2_here=False, s1_l1_who="2", s1_l1_text="Here!"),
             dict(subj1_identity="human \u00b7 elderly fisherman", subj1_age="elderly", subj1_appearance="human \u00b7 elderly"),
             dict(s1_style="in the style of a 1990s sitcom"), dict(s1_style="Noir Look"), dict(s1_style="a hand-drawn look"), dict(s1_style=" outlook "),
             # Task 18: hand-edited task picks, switch, voice and layer
             dict(task_1="banana", task_2="video editing"), dict(task_1="video editing", task_auto="yes"), dict(task_1=None, task_2=5, task_auto=False),
             dict(audio1_role="reference", audio1_voice_of=2, audio1_layer="loud"), dict(audio1_role="reference", audio1_voice_of="x"),
             dict(audio1_role="weak_reference", audio1_voice_of="7", audio1_layer="music score", nomus=True),
             dict(audio1_role="reference", audio1_voice_of="2", s1_l1_who="2", s1_l1_text="Hello there.", subj2_accent="Scottish")]
    for n, vals in enumerate(cases):
        st = json.loads(json.dumps(REFX))
        st["vals"].update(vals)
        frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
        plain, out = fr.evaluate("last.plain"), node_run(st)
        assert plain == out[0], (n, vals, plain, out[0])
        mine = fr.evaluate(f"last.W.map(w=>w[1]).filter(m=>/{REFX_NOTES}/.test(m))")
        assert mine == notes_of(out, REFX_NOTES), (n, vals, mine, out[6])
        frame.locator("#bSave").click()
        saved = wait_msg(page, "h3pb:save")["state"]
        assert node_run(saved)[0] == plain, (n, vals)
        got = dict(zip(LABELS_REF, [b.split("\n") for b in (x.split(":\n", 1)[1] for x in plain.split("\n\n"))]))
        defs, ret = got["subject_definitions"], got["retention_analysis"]
        if n < 4:  # a role that is not one of the list: the video is unused (and its soundtrack with it)
            assert not [d for d in defs if d.startswith("<Video 1>") or "of <Video 1>" in d] or n == 3, defs
            assert fr.evaluate("v('video1_role')") == ("editing source" if n == 3 else "(unused)")
        if n == 3:
            assert fr.evaluate("[v('video1_soundtrack'),v('audio1_role')]") == ["(none)", "(unused)"] and defs[-1] == "<Audio 1> is a loose reference for the target audio.", defs
        if 4 <= n <= 6:
            assert fr.evaluate("v('subj2_source')") == "(none)" and defs[1] == "<Subject 2> is a man.", defs
        if n in (7, 8):
            assert fr.evaluate("v('pic1_role')") == "(unused)" and 'Shot' not in mine and any("role is still" in m for m in mine), mine
        if n == 11:
            assert 'Shot 2 opens on <Picture 2>, but that picture\'s role isn\'t "frame anchor".' in mine, mine
        if n in (12, 14):
            assert mine == [f'<Subject 2> has the retention marker "{vals["subj2_retention"]}", which isn\'t one of the guide\'s four, so fully_preserved is used.'], mine
            assert ret[0].startswith("<Subject 2> (appears in [Shot 1], [Shot 2]): fully_preserved - "), ret
        if n == 13:
            assert fr.evaluate("v('subj2_retention')") == "fully_preserved" and not mine
        if n == 15:
            assert defs[1] == "<Subject 2> is a man in a formal black suit, on the left of the frame, taking selected attributes from <Picture 1>.", defs
        if n == 16:
            assert defs[1] == "<Subject 2> is a man, loosely based on <Video 1>.", defs
        if n in (17, 18):
            assert ret[0].startswith("<Subject 2> (voice only, [Shot %d]): " % (2 if n == 17 else 1)), ret
            assert not [m for m in mine if "any shot" in m], mine
        if n == 19:
            assert defs[0] == "<Subject 1> is an elderly fisherman.", defs
        if 20 <= n < 24:
            want = ["The target video is in the style of a 1990s sitcom.", "The target video uses a Noir Look.", "The target video uses a hand-drawn look.",
                    "The target video uses an outlook style."][n - 20]
            assert got["detailed_description"][0] == want, got["detailed_description"]
        if 24 <= n < 27:  # a pick that is not one of the six takes the default; a switch that is not true or false, with picks: off
            assert fr.evaluate("[v('task_auto'),v('task_1'),v('task_2')]") == [False, *[["reference generation", "video editing"], ["video editing", "(none)"],
                                                                                        ["reference generation", "(none)"]][n - 24]]
            assert got["summary"][0].startswith(["[reference generation + video editing] ", "[video editing] ", "[reference generation] "][n - 24]), got["summary"]
        if n in (27, 28):  # a voice that is not a slot is nobody's; a layer that is not one of the list is not stated
            assert fr.evaluate("[v('audio1_voice_of'),v('audio1_layer')]") == ["", "(not stated)"] and not mine, mine
            assert defs[-1] == "<Audio 1> is the reference for the target audio's style and rhythm.", defs
        if n == 29:
            assert mine == ["<Audio 1> is the music score, but the clip has no score, so its sentence is not written.",
                            "<Audio 1> is set as the voice of Subject 7, who has no identity, so it is written as a plain audio reference."], mine
        if n == 30:
            assert defs[-1] == "<Audio 1> is the voice-timbre reference for <Subject 2> (S1).", defs
            assert "<Subject 2> (S1) says in the voice timbre referenced from <Audio 1> with a Scottish accent, <d>" in got["detailed_description"][1]


def test_task_card_shows_reasons(page, base):
    """Full reference: the Task card works the task types out from the references and says why each is there; switched off,
    its two selects offer the guide's six. An old state keeps its picks. The audio rows: whose voice, and which layer."""
    st = json.loads(json.dumps(REFX))
    st["vals"].update(video1_role="editing source", s2_anchor="Picture 2", pic2_role="frame anchor", audio1_role="fully_copy")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    frame.locator("#tabs button[data-t=refs]").click()
    why = lambda: card_text(fr, "#taskWhy")  # noqa: E731
    summary = lambda: fr.evaluate("last.plain").split("summary:\n")[1].split("\n")[0]  # noqa: E731
    assert fr.evaluate("v('task_auto')") is True and shown(fr, ["taskWhy", "f_task_1", "f_task_2"]) == ["taskWhy"]
    assert why().split("\n") == ["video editing: <Video 1> is the source video being edited", "keyframe completion: [Shot 2] begins from <Picture 2>",
                                  "reference generation: <Subject 2> is defined by <Picture 1>", "audio reuse: <Audio 1> is reused"], why()
    assert summary().startswith("[video editing + keyframe completion + reference generation + audio reuse] The target video is an edited version of <Video 1>. ")
    assert fr.evaluate("last.plain") == node_run(fr.evaluate("stateForSave()"))[0]
    # the reasons follow the references
    frame.locator("#video1_role").select_option("(unused)")
    frame.locator("#audio1_role").select_option("weak_reference")
    assert why().split("\n") == ["keyframe completion: [Shot 2] begins from <Picture 2>", "reference generation: <Subject 2> is defined by <Picture 1>",
                                  "audio reference: <Audio 1> is referenced, not copied"], why()
    # off: the picks, from all six, in the order picked
    frame.locator("#taskCard .tg").click()
    assert fr.evaluate("v('task_auto')") is False
    assert shown(fr, ["taskWhy", "f_task_1", "f_task_2"]) == ["f_task_1", "f_task_2"]
    six = ["video editing", "video continuation", "keyframe completion", "reference generation", "audio reuse", "audio reference"]
    assert fr.evaluate("[...$('task_1').options].map(o=>o.value)") == six and fr.evaluate("[...$('task_2').options].map(o=>o.value)") == ["(none)"] + six
    frame.locator("#task_1").select_option("audio reference")
    frame.locator("#task_2").select_option("keyframe completion")
    assert summary().startswith("[audio reference + keyframe completion] "), summary()
    frame.locator("#bSave").click()
    saved = wait_msg(page, "h3pb:save")["state"]
    assert saved["vals"]["task_auto"] is False and node_run(saved)[0] == fr.evaluate("last.plain")
    # an old state: its picks, the switch off
    old = json.loads(json.dumps(REFX))
    del old["wording"]
    old["vals"].update(task_1="video editing", task_2="(none)", video1_role="structure reference")
    frame, fr = open_embedded(page, base, {"state": old, "embeddings": []})
    assert fr.evaluate("[v('task_auto'),v('task_1'),v('task_2')]") == [False, "video editing", "(none)"]
    assert summary().startswith("[video editing] The target video shows <Subject 1> and <Subject 2>"), summary()
    frame.locator("#bSave").click()
    saved = wait_msg(page, "h3pb:save", 1)["state"]  # (a new page: the count starts again)
    assert saved["vals"]["task_auto"] is False and node_run(saved)[0] == fr.evaluate("last.plain")
    # the audio rows: the voice only for a reference role, named after the cast; the layer for any file in use
    frame.locator("#tabs button[data-t=refs]").click()
    fr.evaluate("setRefCount('audios',1);render()")
    rows = ["f_audio1_voice_of", "f_audio1_layer"]
    for role, want in (("fully_copy", ["f_audio1_layer"]), ("reference", rows), ("weak_reference", rows), ("partially_copy", ["f_audio1_layer"])):
        frame.locator("#audio1_role").select_option(role)
        assert shown(fr, rows) == want, (role, shown(fr, rows))
    frame.locator("#audio1_role").select_option("reference")
    assert fr.evaluate("[...$('audio1_voice_of').options].map(o=>[o.value,o.textContent])") == [["", "(nobody)"], ["1", "Woman"], ["2", "Man"], ["3", "Subject 3 (not set)"]]
    assert fr.evaluate("[...$('audio1_layer').options].map(o=>o.value)") == ["(not stated)", "ambience and sound effects", "music score"]
    fr.evaluate("$('s1_l1_who').value='1';$('s1_l1_text').value='Over here.';render()")
    frame.locator("#audio1_voice_of").select_option("1")
    frame.locator("#audio1_layer").select_option("ambience and sound effects")
    plain = fr.evaluate("last.plain")
    assert "<Audio 1> is the voice-timbre reference for <Subject 1> (S1)." in plain and "<Subject 1> (S1) says in the voice timbre referenced from <Audio 1>, <d>" in plain, plain
    assert "reference generation + audio reference" not in summary() and summary().endswith(" <Audio 1> is the voice-timbre reference for <Subject 1>."), summary()
    frame.locator("#bSave").click()
    saved = wait_msg(page, "h3pb:save", 2)["state"]
    assert node_run(saved)[0] == plain
    assert [saved["vals"][k] for k in ("audio1_voice_of", "audio1_layer")] == ["1", "ambience and sound effects"]


LABELS_REF = ["subject_definitions", "summary", "retention_analysis", "detailed_description", "overall_soundscape", "non_diegetic_music"]


def test_stage_backdrop(page, base):
    """Image modes: the stage shows the mode's first input picture, from the workflow's Load Image when the add-on reports
    one, else from the image dropped on that picture's card. The address is used as an image address only."""
    page.route("**/api/view?**", lambda r: r.fulfill(status=200, content_type="image/png", body=PNG))
    frame, fr = open_stage(page, base, cast("i2va"))
    img = "(()=>{const e=$('stageImg');return e?[e.getAttribute('src'),e.getClientRects().length>0,e.tagName]:null})()"
    assert fr.evaluate(img) is None and fr.evaluate("$('stage').classList.contains('pic')") is False
    url = "/api/view?filename=one.png&type=input&subfolder=sub%2Fdir"
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of(h3=[h3_img(first_frame=gsrc("Load Image", preview=url))])))
    fr.wait_for_function("$('stageImg')&&$('stageImg').naturalWidth>0")
    assert fr.evaluate(img) == [url, True, "IMG"] and fr.evaluate("$('stage').classList.contains('pic')") is True
    assert "<Picture 1>" in fr.evaluate("$('stageBack').textContent")
    # nothing of the address is in a style or in markup
    assert url not in fr.evaluate("[...document.querySelectorAll('[style]')].map(e=>e.getAttribute('style')).join(' ')")
    assert fr.evaluate("[...document.querySelectorAll('style')].some(s=>s.textContent.includes('one.png'))") is False
    # the last frame is not the first frame's picture; l2va's first picture is its last frame
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of(h3=[h3_img(last_frame=gsrc("Load Image", preview=url))])))
    assert fr.evaluate(img) is None
    fr.evaluate("setMode('l2va')")
    assert fr.evaluate(img) == [url, True, "IMG"]
    fr.evaluate("setMode('i2va')")
    # a loader that hands nothing on, and no input picture at all
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of(h3=[h3_img(first_frame=gsrc("Load Image", preview=url, bypassed=True))])))
    assert fr.evaluate(img) is None
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of(h3=[h3_img(first_frame=gsrc("Load Image", preview=url))])))
    assert fr.evaluate(img) == [url, True, "IMG"]
    fr.evaluate("setMode('t2va')")
    assert fr.evaluate(img) is None
    fr.evaluate("setMode('i2va')")
    # only the address ComfyUI serves input pictures at is believed
    bad = ["javascript:alert(1)", "https://example.com/api/view?filename=a.png", "//example.com/api/view?x=1", "/api/view", "/api/viewer?x=1",
           "/api/../api/view?x=1", "/view?filename=one.png", " /api/view?filename=one.png", "/api/view?filename=a.png\" onerror=\"window.pwned=1",
           "/api/view?filename=a b.png", "/api/view?filename=a.png');background:url('x", "data:image/png;base64,AAAA", 5, None, ["/api/view?x=1"]]
    for u in bad:
        fr.evaluate("setGraph(%s)" % json.dumps(graph_of(h3=[h3_img(first_frame=gsrc("Load Image", preview=u))])))
        assert fr.evaluate(img) is None, u
    assert fr.evaluate("window.pwned") is None
    # an address that does not load leaves the plain stage
    page.unroute("**/api/view?**")
    page.route("**/api/view?**", lambda r: r.fulfill(status=404, body="no"))
    fr.evaluate("setGraph(%s)" % json.dumps(graph_of(h3=[h3_img(first_frame=gsrc("Load Image", preview=url + "&gone=1"))])))
    fr.wait_for_function("!$('stage').classList.contains('pic')")
    assert fr.evaluate("$('stageImg')?$('stageImg').getClientRects().length:0") == 0
    # no graph: the image dropped on <Picture 1> on the References tab
    fr.evaluate("setGraph(null)")
    assert fr.evaluate(img) is None
    frame.locator("#tabs button[data-t=refs]").click()
    frame.locator("#picCard1 input[type=file]").set_input_files({"name": "mine.png", "mimeType": "image/png", "buffer": PNG})
    frame.locator("#tabs button[data-t=subjects]").click()
    fr.wait_for_function("$('stageImg')&&$('stageImg').naturalWidth>0")
    got = fr.evaluate(img)
    assert got[0].startswith("blob:") and got[1] is True and got[0] == fr.evaluate("$('picCard1').querySelector('.drop img').src")
    # the tokens sit on the picture and still move
    drag(page, frame, "#stTok3", zone("in the foreground"))
    assert fr.evaluate("v('subj3_position')") == "in the foreground"
    frame.locator("#tabs button[data-t=refs]").click()
    frame.locator("#picCard1 .drop .rm").click()
    assert fr.evaluate(img) is None


# ---------- the saved-character library ----------
CHAR_KEYS = ["identity", "appearance", "attire", "state", "prop", "age", "build", "hair", "mood", "palette", "marks", "voice", "accent"]
BORIS = {"identity": "human · man", "attire": "human · in a formal black suit", "voice": "deep, steady"}
WOMAN, MAN = {"identity": "human · woman"}, {"identity": "human · man"}


def char_file(*chars):
    return json.dumps({"app": "h3-prompt-builder", "kind": "characters", "v": 1,
                       "characters": [{"name": n, "t": 1, "fields": f} for n, f in chars]})


def lib_names(fr):
    return fr.evaluate("[...document.querySelectorAll('#charList .chn')].map(e=>e.textContent)")


def open_lib(page, base, st, text=None, j=1, fail=False):
    """The editor on the Cast & stage tab with person j picked and the library open and loaded."""
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []}, chars={"text": text, "fail": fail})
    fr.wait_for_function("CH.ready")
    frame.locator("#tabs button[data-t=subjects]").click()
    if j != 1:
        frame.locator(f"#castPick{j}").click()
    frame.locator(f"#castLib{j}").click()
    frame.locator("#charLib").wait_for(state="visible")
    return frame, fr


def stored(page):
    return [(c["name"], c["fields"]) for c in json.loads(page.evaluate("charStore.text"))["characters"]]


def pick_file(frame, text):
    frame.locator("#charFile").set_input_files({"name": "x.json", "mimeType": "application/json",
                                                "buffer": text if isinstance(text, bytes) else text.encode()})


def test_save_apply_delete_character(page, base):
    """A person is saved under a name with their description and nothing of the scene; applying the character to another
    slot is one undo step and one render, and leaves that slot's place, source, lines and shot fields alone; the fields it
    sets no longer vary. Delete is undone with a button; no browser dialog is ever shown."""
    dialogs = []
    page.on("dialog", lambda d: (dialogs.append(d.message), d.accept()))
    st = cast("ref2va", vary=["subj3_attire", "subj3_age", "subj1_attire", "s1_weather"], pic1_role="subject definition",
              subj2_age="middle-aged", subj2_accent="Scottish", subj2_retention="partially_preserved", subj3_marks="freckles")
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []}, chars={"text": None})
    fr.wait_for_function("CH.ready")
    frame.locator("#tabs button[data-t=subjects]").click()
    # closed until asked for, and nothing of it is a saved field
    assert fr.evaluate("$('charLib').getClientRects().length") == 0
    assert fr.evaluate("Object.keys(FRESH).filter(k=>/^char/i.test(k))") == []
    frame.locator("#castPick2").click()
    assert frame.locator("#castLib2").get_attribute("aria-expanded") == "false"
    frame.locator("#castSave2").click()
    assert fr.evaluate("document.activeElement.id") == "charName" and frame.locator("#castLib2").get_attribute("aria-expanded") == "true"
    assert "No characters yet" in frame.locator("#charList").inner_text()
    page.keyboard.type("  Boris   the  Elder ")
    page.keyboard.press("Enter")
    assert lib_names(fr) == ["Boris the Elder"]
    fr.wait_for_function("!CH.busy")
    want = dict(BORIS, age="middle-aged", accent="Scottish")
    assert stored(page) == [("Boris the Elder", want)], stored(page)  # no position, source, retention, line or shot field
    assert "Kept in ComfyUI's user data" in frame.locator("#charNote").inner_text()
    # apply to Subject 3: the child on the right, in <Picture 1>, with a line of their own
    fr.evaluate("document.getElementById('s2_l2_who').value='3';document.getElementById('s2_l2_text').value='Are we there?';"
                "document.getElementById('s2_subj3_action').value='stillness · waits patiently';render()")
    frame.locator("#castPick3").click()
    keep = "['subj3_position','subj3_source','subj3_retention','s2_l2_who','s2_l2_text','s2_subj3_action','s1_subj3_here','subj1_identity','subj2_identity'].map(v)"
    before, state0, own0 = fr.evaluate(keep), fr.evaluate("JSON.stringify(getState())"), fr.evaluate("[...own].sort()")
    assert before[0] == "on the right" and before[1] == "Picture 1" and before[4] == "Are we there?"
    fr.evaluate("void (window.__r=0, window.__render=render, render=function(){window.__r++;return window.__render.apply(this,arguments)})")
    frame.locator("#charApply0").click()
    assert fr.evaluate("window.__r") == 1
    fr.evaluate("void (render=window.__render)")
    got = fr.evaluate("Object.fromEntries(%s.map(a=>[a,v('subj3_'+a)]))" % json.dumps(CHAR_KEYS))
    assert got == {**{a: "" for a in CHAR_KEYS}, **want}, got  # the child's freckles are gone: a character is the whole person
    assert fr.evaluate(keep) == before and fr.evaluate("[...own].sort()") == own0
    # the fields it set no longer vary; other marks stay
    assert sorted(fr.evaluate("[...locks]")) == ["s1_weather", "subj1_attire"]
    toast = frame.locator("#toast").inner_text()
    assert 'Applied "Boris the Elder" to Subject 3' in toast and "2 fields no longer vary" in toast, toast
    assert fr.evaluate("last.plain") == node_run(dict(fr.evaluate("stateForSave()"), vary=[]))[0]  # (what still varies is the node's to draw)
    # one undo step brings the child back, marks included
    page.wait_for_timeout(350)  # (the editor notes a change 300 ms after it)
    fr.evaluate("undo()")
    assert fr.evaluate("JSON.stringify(getState())") == state0
    fr.evaluate("redo()")
    assert fr.evaluate("v('subj3_identity')") == "human · man"
    # the library is not part of the node's state
    saved = json.dumps(fr.evaluate("stateForSave()"))
    assert "Boris" not in saved and "char" not in " ".join(fr.evaluate("Object.keys(stateForSave().vals)")).lower()
    # a second character; the same name again asks to replace, and does
    frame.locator("#castPick1").click()
    frame.locator("#charName").fill("Ada")
    assert frame.locator("#charSave").inner_text().strip() == "Save Subject 1"
    frame.locator("#charSave").click()
    assert lib_names(fr) == ["Ada", "Boris the Elder"]
    frame.locator("#charName").fill("boris THE elder")
    assert frame.locator("#charSave").inner_text().strip() == "Replace"
    frame.locator("#charSave").click()
    fr.wait_for_function("!CH.busy")
    assert stored(page) == [("Ada", WOMAN), ("boris THE elder", WOMAN)]
    frame.locator("#charUndo").click()  # the replaced one comes back
    fr.wait_for_function("!CH.busy")
    assert stored(page) == [("Ada", WOMAN), ("Boris the Elder", want)]
    # rename: Enter keeps, Escape leaves, a taken name is refused; Escape does not close the editor
    frame.locator("#charRen0").click()
    assert fr.evaluate("document.activeElement.id") == "charRenIn"
    page.keyboard.press("Escape")
    assert lib_names(fr) == ["Ada", "Boris the Elder"] and fr.evaluate("document.activeElement.id") == "charRen0"
    frame.locator("#charRen0").click()
    frame.locator("#charRenIn").fill("Boris the elder")
    page.keyboard.press("Enter")
    assert "already" in frame.locator("#charMsg").inner_text() and lib_names(fr) == ["Ada", "Boris the Elder"]
    frame.locator("#charRen0").click()
    frame.locator("#charRenIn").fill("Zed")
    page.keyboard.press("Enter")
    assert lib_names(fr) == ["Boris the Elder", "Zed"]
    # delete: at once, with an undo in the library
    assert frame.locator("#charDel0").get_attribute("aria-label") == "Delete Boris the Elder"
    frame.locator("#charDel0").click()
    assert lib_names(fr) == ["Zed"] and "Boris the Elder" in frame.locator("#charMsg").inner_text()
    frame.locator("#charUndo").click()
    assert lib_names(fr) == ["Boris the Elder", "Zed"]
    frame.locator("#charDel1").click()
    fr.wait_for_function("!CH.busy")
    assert [n for n, _ in stored(page)] == ["Boris the Elder"]
    # every control has a name, none is a picture or a field with dice, and the editor's own fields did not change
    assert fr.evaluate("[...$('charLib').querySelectorAll('button')].filter(b=>!(b.textContent.trim()||b.getAttribute('aria-label'))).length") == 0
    assert fr.evaluate("$('charLib').querySelectorAll('img,select,[data-shuf]').length") == 0
    assert fr.evaluate("Object.keys(getState().vals).filter(k=>/^char/i.test(k))") == []
    assert page.evaluate("msgs.filter(m=>m.type==='h3pb:cancel').length") == 0 and dialogs == []
    frame.locator("#charClose").click()
    assert fr.evaluate("$('charLib').getClientRects().length") == 0 and fr.evaluate("document.activeElement.id") == "castLib1"


def test_applied_character_keeps_values_not_in_config(page, base):
    """A character saved with another options file: what the current lists lack is kept and flagged, never dropped. A
    relation the new cast cannot carry is marked and the toast says so."""
    odd = {"identity": "human · wizard", "appearance": "human · with a silver beard", "hair": "glowing", "voice": "thunderous",
           "attire": "human · in a formal black suit"}
    st = cast("t2va", relation="a couple", subj3_identity="")
    frame, fr = open_lib(page, base, st, char_file(("Merlin", odd), ("Rex", {"identity": "animal · horse", "age": "elderly", "accent": "French"})), j=2)
    assert lib_names(fr) == ["Merlin", "Rex"]
    frame.locator("#charApply0").click()
    assert fr.evaluate("['identity','appearance','hair','voice','attire'].map(a=>v('subj2_'+a))") == list(odd.values())
    chips = cchips(fr, "subj2_identity")
    assert chips[-1] == "human \u00b7 wizard (not in config)" and chips[:2] == ["woman", "man"], chips  # flagged, and the others keep their short names
    assert any("glowing" in x and "not in config" in x for x in cchips(fr, "subj2_hair"))
    warns = frame.locator("#warns").inner_text()
    assert all(k in warns for k in ("subj2_identity", "subj2_appearance", "subj2_hair", "subj2_voice")), warns
    assert fr.evaluate("last.plain") == node_run(fr.evaluate("stateForSave()"))[0]
    assert fr.evaluate("stateForSave().vals.subj2_hair") == "glowing"
    # applying over Merlin: the values only Merlin had are no longer flagged, nor offered
    frame.locator("#charApply1").click()
    assert fr.evaluate("['identity','age','accent','hair','voice','attire'].map(a=>v('subj2_'+a))") == ["animal \u00b7 horse", "", "", "", "(none)", ""]
    assert fr.evaluate("[...stale.keys()].filter(k=>k.startsWith('subj2_'))") == []  # (what only a person has is not carried onto an animal)
    assert not any("not in config" in o for a in CHAR_KEYS for o in fr.evaluate("[...$('subj2_%s').options].map(o=>o.textContent)" % a))
    assert "is no longer written" not in frame.locator("#toast").inner_text()
    # a third in the cast: "a couple" is for two, so it stays picked, is marked, and the toast says it is no longer written
    assert "as a couple" in fr.evaluate("last.plain")
    frame.locator("#castAdd").click()
    assert fr.evaluate("[ui.person,$('charLib').closest('.card').id]") == [3, "sc3"]
    frame.locator("#charApply0").click()
    assert fr.evaluate("v('relation')") == "a couple" and "a couple" not in fr.evaluate("last.plain")
    assert '"a couple" is no longer written' in frame.locator("#toast").inner_text()
    assert fr.evaluate("last.plain") == node_run(fr.evaluate("stateForSave()"))[0]
    page.wait_for_timeout(350)
    fr.evaluate("undo()")
    assert fr.evaluate("v('subj3_identity')") == "" and "as a couple" in fr.evaluate("last.plain")


def test_export_import_characters(page, base):
    """Export downloads the whole library as one JSON file; Import merges a file: a character of the same name (letter
    case aside) is replaced by the file's, the others are added, and one Undo takes the whole import back."""
    mine = [("Ada", {"identity": "human · woman", "mood": "wary"}), ("Boris", BORIS)]
    cy = {"identity": "creature/robot · robot"}
    frame, fr = open_lib(page, base, cast("t2va"), char_file(*mine))
    with page.expect_download() as d:
        frame.locator("#charExport").click()
    assert d.value.suggested_filename == "h3-characters.json"
    with open(d.value.path(), encoding="utf-8") as f:
        out = json.load(f)
    assert out["app"] == "h3-prompt-builder" and out["v"] == 1
    assert [(c["name"], c["fields"]) for c in out["characters"]] == mine and all(set(c) == {"name", "t", "fields"} for c in out["characters"])
    theirs = char_file(("ADA", {"identity": "human · girl"}), ("Cy", cy))
    pick_file(frame, theirs)
    fr.wait_for_function("$('charMsg').textContent.includes('Imported')")
    msg = frame.locator("#charMsg").inner_text()
    assert "Imported 2 characters" in msg and "1 replaced" in msg, msg
    assert lib_names(fr) == ["ADA", "Boris", "Cy"]
    fr.wait_for_function("!CH.busy")
    assert stored(page) == [("ADA", {"identity": "human · girl"}), ("Boris", BORIS), ("Cy", cy)]
    # the same file can be chosen again
    pick_file(frame, theirs)
    fr.wait_for_function("$('charMsg').textContent.includes('2 replaced')")
    assert lib_names(fr) == ["ADA", "Boris", "Cy"]
    frame.locator("#charUndo").click()
    frame.locator("#charUndo").wait_for(state="detached")
    # an exported file comes back in whole
    pick_file(frame, json.dumps(out))
    fr.wait_for_function("$('charMsg').textContent.includes('2 replaced')")
    fr.wait_for_function("!CH.busy")
    assert stored(page) == [("Ada", mine[0][1]), ("Boris", BORIS), ("Cy", cy)]
    # a bare list is taken too
    pick_file(frame, json.dumps([{"name": "Dee", "fields": MAN}]))
    fr.wait_for_function("$('charMsg').textContent.includes('Imported 1 character')")
    assert lib_names(fr) == ["Ada", "Boris", "Cy", "Dee"]


def test_import_rejects_wrong_shape(page, base):
    """A file is data from elsewhere: only the known fields of well-formed entries are taken, as plain strings of bounded
    length; anything else is left out and counted, a file of the wrong shape changes nothing, and nothing is evaluated."""
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    mine = [("Ada", WOMAN)]
    frame, fr = open_lib(page, base, cast("t2va"), char_file(*mine))

    def imp(text, wait):
        pick_file(frame, text)
        fr.wait_for_function("t=>$('charMsg').textContent.includes(t)", arg=wait)
        return frame.locator("#charMsg").inner_text()

    for bad in ("{not json", "{}", '"text"', "42", "null", '{"characters":{"0":{"name":"x"}}}', '{"characters":"abc"}', "", "[]"):
        assert "no characters" in imp(bad, "no characters"), bad
        assert lib_names(fr) == ["Ada"] and page.evaluate("msgs.filter(m=>m.type==='h3pb:chars:put').length") == 0
        fr.evaluate("void (CH.msg='', paintLib())")
    assert "too big" in imp(b"[" + b" " * (300 * 1024) + b"]", "too big")
    assert lib_names(fr) == ["Ada"]
    raw = """[
      {"name":"good","fields":{"identity":"human · woman"}},
      {"name":"Good","t":"soon","evil":"x","constructor":{"prototype":{"polluted":1}},
       "fields":{"identity":"human · man","position":"on the left","source":"Picture 1","retention":"weak_reference",
                 "__proto__":{"polluted":1},"toString":"x","hair":"red","s1_subj1_action":"x"},"__proto__":{"polluted":1}},
      {"name":"No identity","fields":{"hair":"red"}},
      {"name":"Number","fields":{"identity":"human · man","age":7}},
      {"name":"Nested","fields":{"identity":{"a":1}}},
      {"name":"Long","fields":{"identity":"human · man","hair":"%s"}},
      {"name":"","fields":{"identity":"human · man"}},
      {"name":{"a":1},"fields":{"identity":"human · man"}},
      {"name":"No fields"},
      {"name":"Array fields","fields":["human · man"]},
      null, 7, "x", [],
      {"name":"__proto__","fields":{"identity":"human · man"}},
      {"name":"%s","fields":{"identity":"human · man"}}
    ]""" % ("h" * 201, "N" * 300)
    msg = imp(raw, "Imported")
    assert "Imported 3 characters" in msg and "12 entries" in msg and "left out" in msg, msg
    assert sorted(lib_names(fr)) == sorted(["__proto__", "Ada", "Good", "N" * 60]), lib_names(fr)
    fr.wait_for_function("!CH.busy")
    got = dict(stored(page))
    assert got["Good"] == {"identity": "human · man", "hair": "red"}, got["Good"]  # the later entry of a name, known fields only
    assert fr.evaluate("[({}).polluted, Object.prototype.polluted, CH.list.every(c=>Object.keys(c).sort().join()==='fields,name,t'&&typeof c.t==='number')]") == [None, None, True]
    assert fr.evaluate("CH.list.every(c=>Object.getPrototypeOf(c.fields)===Object.prototype&&Object.getPrototypeOf(c)===Object.prototype)")
    # no more than 200 characters are kept
    many = json.dumps([{"name": f"c{i:03d}", "fields": MAN} for i in range(260)])
    msg = imp(many, "Imported")
    assert fr.evaluate("CH.list.length") == 200 and "Imported 196 characters" in msg and "full" in msg, msg
    frame.locator("#charName").fill("One more")
    frame.locator("#charSave").click()
    assert fr.evaluate("CH.list.length") == 200 and "full" in frame.locator("#charMsg").inner_text()
    assert errors == []


HOSTILE_NAME = '<img src=x onerror="window.__x=1"><script>window.__x=2</script>'


def test_character_name_is_plain_text(page, base):
    """A name is somebody's text wherever it comes from (typed, imported, stored): it is shown as text and never parsed."""
    frame, fr = open_lib(page, base, cast("t2va"), char_file((HOSTILE_NAME[:60], {"identity": "human · man", "hair": "<b>x</b>"})))
    assert lib_names(fr) == [HOSTILE_NAME[:60]]
    frame.locator("#charName").fill(HOSTILE_NAME[:40])
    frame.locator("#charSave").click()
    assert HOSTILE_NAME[:40] in lib_names(fr)
    frame.locator("#charApply0").click()
    assert "<img" in frame.locator("#toast").inner_text()
    frame.locator("#charRen0").click()
    page.keyboard.press("Escape")
    frame.locator("#charDel0").click()
    assert "<img" in frame.locator("#charMsg").inner_text()
    frame.locator("#charUndo").click()
    page.wait_for_timeout(100)
    assert fr.evaluate("[document.querySelectorAll('#charLib img,#charLib script,#charLib b,#toast img,#p_subjects img').length,window.__x]") == [0, None]


def test_unreadable_library_does_not_stop_the_editor(page, base):
    """A saved-characters file that cannot be read never keeps the editor shut and is never thrown away unseen: the
    library opens empty and says so, the file is left as it is until the library next changes, a copy can be downloaded,
    and the first change sets the old content aside."""
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    for bad in ("{oops", '{"characters":7}', "x" * (300 * 1024)):
        frame, fr = open_lib(page, base, cast("t2va"), bad)
        assert fr.evaluate("last.plain.length") > 0 and lib_names(fr) == []
        assert "could not be read" in frame.locator("#charBad").inner_text()
        assert page.evaluate("charStore.text") == bad and page.evaluate("msgs.filter(m=>m.type==='h3pb:chars:put').length") == 0
        with page.expect_download() as d:
            frame.locator("#charBadDl").click()
        with open(d.value.path(), encoding="utf-8") as f:
            assert f.read() == bad
        frame.locator("#charName").fill("Ada")
        frame.locator("#charSave").click()
        fr.wait_for_function("!CH.busy")
        assert page.evaluate("charStore.backup") == bad and [n for n, _ in stored(page)] == ["Ada"]
        assert fr.evaluate("$('charBad').getClientRects().length") == 0
    # some entries readable, some not: the readable ones are there, and the file is treated the same way
    part = json.dumps({"characters": [{"name": "Ada", "fields": WOMAN}, {"name": "Broken", "fields": 7}]})
    frame, fr = open_lib(page, base, cast("t2va"), part)
    assert lib_names(fr) == ["Ada"] and "1 entry" in frame.locator("#charBad").inner_text()
    assert page.evaluate("charStore.text") == part
    frame.locator("#charDel0").click()
    fr.wait_for_function("!CH.busy")
    assert page.evaluate("charStore.backup") == part and stored(page) == []
    assert errors == []


def test_characters_in_the_browser_when_user_data_is_out(page, base):
    """Embedded with no user data to reach (it fails, or nothing answers): the library works from this browser's storage
    and says so plainly. A save that fails later falls back the same way and loses nothing."""
    init = json.dumps({"state": cast("t2va"), "embeddings": []})

    def reopen(n, store, before_init=""):
        page.evaluate("openBuilder()")
        wait_msg(page, "h3pb:ready", n)
        page.evaluate("s=>{window.charStore=s}", store)
        if before_init:
            page.evaluate(before_init)
        page.evaluate(f"sendInit({init})")
        fr = next(f for f in page.frames if "builder.html" in f.url)
        fr.wait_for_function("typeof CH!=='undefined'&&CH.ready&&!CH.busy", timeout=9000)
        return fr

    frame, fr = open_lib(page, base, cast("t2va"), fail=True)
    assert "this browser only" in frame.locator("#charNote").inner_text()
    frame.locator("#charName").fill("Ada")
    frame.locator("#charSave").click()
    assert lib_names(fr) == ["Ada"]
    key = fr.evaluate("Object.keys(localStorage).filter(k=>k.includes('char'))")
    assert len(key) == 1 and json.loads(fr.evaluate("k=>localStorage.getItem(k)", key[0]))["characters"][0]["name"] == "Ada"
    key = key[0]
    # user data is back: what was kept in the browser joins what is there (theirs wins a clash of names) and moves over
    fr = reopen(2, {"text": char_file(("ada", BORIS), ("Cy", BORIS)), "fail": False})
    assert fr.evaluate("CH.list.map(c=>c.name)") == ["ada", "Cy"] and fr.evaluate("CH.mode") == "comfy"
    assert page.evaluate("k=>localStorage.getItem(k)", key) is None
    fr = reopen(3, {"text": char_file(("Cy", BORIS)), "fail": False},
                "void (localStorage.setItem(%s,%s))" % (json.dumps(key), json.dumps(char_file(("Ada", WOMAN)))))
    assert stored(page) == [("Ada", WOMAN), ("Cy", BORIS)] and page.evaluate("k=>localStorage.getItem(k)", key) is None
    # a save that fails: the library keeps it, in this browser, and says so
    frame.locator("#tabs button[data-t=subjects]").click()
    frame.locator("#castLib1").click()
    assert "Kept in ComfyUI's user data" in frame.locator("#charNote").inner_text()
    page.evaluate("void (charStore.fail=true)")
    frame.locator("#charName").fill("Eve")
    frame.locator("#charSave").click()
    fr.wait_for_function("CH.mode==='local'")
    assert lib_names(fr) == ["Ada", "Cy", "Eve"] and "this browser only" in frame.locator("#charNote").inner_text()
    assert [c["name"] for c in json.loads(page.evaluate("k=>localStorage.getItem(k)", key))["characters"]] == ["Ada", "Cy", "Eve"]
    # nothing answers at all (an add-on from before the library): the same, after a short wait
    fr = reopen(4, None)
    assert fr.evaluate("[CH.mode,CH.list.length]") == ["local", 3]


def test_characters_stand_alone(page, base):
    """The page on its own keeps characters in this browser's storage, and survives a file there that cannot be read. An
    applied character is locked, so Shuffle and Batch leave them as saved."""
    def load():
        page.goto(base + "/docs/index.html?packs=")
        page.wait_for_function("typeof last!=='undefined' && last.plain.length>0 && CH.ready")
        page.click("#tabs button[data-t=subjects]")

    load()
    page.click("#castSave1")
    page.keyboard.type("Hero")
    page.keyboard.press("Enter")
    assert "this browser" in page.inner_text("#charNote")
    hero = page.evaluate("CH.list[0].fields")
    assert hero["identity"] and json.loads(page.evaluate("localStorage.getItem('h3pb.characters')"))["characters"][0]["name"] == "Hero"
    load()
    page.click("#castAdd")
    j = page.evaluate("ui.person")
    assert j != 1 and page.evaluate("locks.size") == 0
    page.click(f"#castLib{j}")
    page.click("#charApply0")
    dice = ["identity", "appearance", "attire", "state", "prop", "age", "build", "hair", "mood", "palette", "marks"]  # voice and accent have none
    assert hero["identity"].startswith("human") and page.evaluate("[...locks].sort()") == sorted(f"subj{j}_{a}" for a in dice)
    assert "locked" in page.inner_text("#toast")
    whole = "%s.map(a=>v('subj%d_'+a))" % (json.dumps(CHAR_KEYS), j)
    was = page.evaluate(whole)
    assert [x for x in was if x and x != "(none)"] == list(hero.values())
    for _ in range(6):
        page.evaluate("shuffle()")
    assert page.evaluate(whole) == was
    # an unreadable file in storage: the page opens, says so, and sets the old content aside at the first change
    page.evaluate("void (localStorage.setItem('h3pb.characters','{oops'))")
    load()
    page.click("#castLib1")
    assert "could not be read" in page.inner_text("#charBad") and page.evaluate("localStorage.getItem('h3pb.characters')") == "{oops"
    page.fill("#charName", "Ada")
    page.click("#charSave")
    assert page.evaluate("localStorage.getItem('h3pb.characters.unreadable')") == "{oops"
    assert json.loads(page.evaluate("localStorage.getItem('h3pb.characters')"))["characters"][0]["name"] == "Ada"


def test_library_fits_the_cast_tab(page, base):
    """Open, with three characters: inside the person's card, nothing sticking out, no image; closed again the tab is as
    short as before."""
    three = char_file(("Ada", WOMAN), ("Boris", BORIS), ("Rex", {"identity": "animal · horse"}))
    for width in (1340, 700):
        page.set_viewport_size({"width": width, "height": 920})
        frame, fr = open_lib(page, base, cast("i2va"), three, j=2)
        page.evaluate("w=>{document.getElementById('f').style.width=w+'px'}", width - 20)
        assert lib_names(fr) == ["Ada", "Boris", "Rex"]
        assert fr.evaluate("$('charLib').closest('.card').id") == "sc2"
        wide = fr.evaluate("[...$('p_subjects').querySelectorAll('*')].filter(e=>e.getClientRects().length&&e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).overflowX==='visible').map(e=>e.id||e.className)")
        assert wide == [], (width, wide)
        assert fr.evaluate("Math.round($('charLib').getBoundingClientRect().height)") < (230 if width > 1000 else 330), width
        assert fr.evaluate("document.querySelectorAll('#p_subjects img').length") == 0
        # the library follows the person being edited
        frame.locator("#castPick3").click()
        assert fr.evaluate("$('charLib').closest('.card').id") == "sc3" and "Subject 3" in frame.locator("#charSave").inner_text()
        frame.locator("#castLib3").click()
        assert fr.evaluate("$('charLib').getClientRects().length") == 0
        if width > 1000:
            assert fr.evaluate("Math.round($('p_subjects').getBoundingClientRect().height)") < 960

def node_parts():
    import importlib
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from _load import load_core, load_package, PKG
    core = load_core(); load_package()
    return core, importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI


def error_of(fn):
    try:
        fn()
    except ValueError as e:
        return str(e)
    return None


def test_clear_drops_the_subjects_vary_marks(page, base):
    """Audit finding 2: Clear left the subject's vary marks behind, so the node drew a subject the editor showed empty."""
    st = {"v": 1, "ui": {"mode": "t2va", "len": 124, "lenMode": "preset", "shots": 1},
          "vals": {"subj2_identity": "human \u00b7 woman", "s1_subj2_here": True, "s1_weather": "in thick fog"},
          "vary": ["subj2_identity", "subj2_appearance", "s1_subj2_action", "s1_weather"]}
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    frame.locator("#tabs button[data-t=subjects]").click()
    fr.evaluate("clearPerson(2)")  # the card's Clear button
    assert sorted(fr.evaluate("getState().locks")) == ["s1_weather"], fr.evaluate("getState().locks")
    assert fr.evaluate("[...document.querySelectorAll('#sc2 .f.locked')].length") == 0
    # a setup saved before the fix, with the marks still on the emptied slot: the count and the preview are the node's
    core, UI = node_parts()
    old = dict(st, vals=dict(st["vals"], subj2_identity=""))
    frame, fr = open_embedded(page, base, {"state": old, "embeddings": []})
    assert fr.evaluate("$('lockInfo').textContent") == "1 vary per run"
    for seed in range(6):
        out = UI().run(json.dumps(old), seed, core.PICK_MODES[0], core.CHECKS[0])
        assert out[3].split(" = ")[0] == "s1_weather" and "\n" not in out[3] and "is present" not in out[0], (out[3], out[0])


def test_soundscape_note_counts_typed_sentences(page, base):
    """Audit finding 3: the editor and the node count the sentences typed in the extra box, and say the same thing."""
    core, UI = node_parts()
    st = {"v": 1, "ui": {"mode": "t2va", "len": 124, "lenMode": "preset", "shots": 1}, "vary": [],
          "vals": {"snd_ambient": "steady rain", "exsnd": "A dog barks. A car passes! Rain falls? Wind howls."}}
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    out = UI().run(json.dumps(st), 0, core.PICK_MODES[0], core.CHECKS[0])
    note = "overall_soundscape has 5 sentences; H3 takes at most 4. Shorten the extra sentence or clear a sound."
    assert note in out[6], out[6]
    assert note in frame.locator("#warns").inner_text(), frame.locator("#warns").inner_text()
    fr.evaluate("$('exsnd').value='A dog barks. A car passes.';render()")
    assert "overall_soundscape has" not in frame.locator("#warns").inner_text()


def test_own_words_in_a_list(page, base):
    """The pencil on a list takes the user's own words: they go into the sentence where the pick would, are saved as typed,
    come back as such (not as a value the options file lacks), and survive an undo and a pick of something else."""
    st = {"v": 1, "ui": {"mode": "t2va", "len": 243, "lenMode": "preset", "shots": 2}, "vary": [],
          "vals": {"subj1_identity": "human \u00b7 woman", "s1_subj1_here": True, "s2_subj1_here": True}}
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    fr.evaluate("setTab('shots')")
    frame.locator("#s1_subj1_action_own").click()
    box = frame.locator("#f_s1_subj1_action .ownRow input")
    box.fill("  pours tea into two small glasses ")
    box.press("Enter")
    assert frame.locator("#f_s1_subj1_action .ownRow").count() == 0
    plain = fr.evaluate("last.plain")
    assert "A woman pours tea into two small glasses." in plain, plain
    assert fr.evaluate("$('s1_subj1_action').selectedOptions[0].textContent") == "pours tea into two small glasses (your words)"
    assert fr.evaluate("$('f_s1_subj1_action').classList.contains('own')")
    # further actions, a change and a transition, from the controls
    fr.evaluate("jumpShot(2)")
    fr.evaluate("(()=>{const a=$('s2_subj1_action2');a.value=[...a.options].map(o=>o.value).find(x=>x.endsWith('sits and watches'));"
                "$('s2_trans').value='fade';setOwn('s2_subj1_now_attire','in a soaked shirt');render()})()")
    plain = fr.evaluate("last.plain")
    assert "the shot fades to " in plain and "The woman, now in a soaked shirt, sits and watches." in plain, plain
    assert "Now in a soaked shirt" == frame.locator("#s2_subj1_now_summary").inner_text()
    # what the shot is of (the people are listed by name), and how a line is said
    assert fr.evaluate("[...$('s2_of').options].map(o=>o.textContent).slice(0,2)") == ["(the framing alone)", "Woman"]
    frame.locator("#s2_of").select_option("Subject 1")
    frame.locator("#s2_l1_who").select_option("1")
    frame.locator("#s2_l1_text").fill("Hello.")
    frame.locator("#s2_l1_tone").fill("with light annoyance")
    plain = fr.evaluate("last.plain")
    assert " of the woman: " in plain and "The woman (S1) says with light annoyance: <d>[English] Hello.</d>" in plain, plain
    assert fr.evaluate("$('s2_l1_tone').getAttribute('list')") == "toneList" and fr.evaluate("$('toneList').options.length") >= 8
    frame.locator("#bSave").click()
    state = wait_msg(page, "h3pb:save")["state"]
    assert state["typed"] == ["s1_subj1_action", "s2_subj1_now_attire"], state.get("typed")
    assert node_run(state)[0] == plain
    # a negative in typed words is reported by both
    fr.evaluate("setOwn('s1_setting','a room without windows')")
    note = 'Shot 1 setting says "without".'
    assert note in frame.locator("#warns").inner_text()
    frame.locator("#bSave").click()
    state2 = wait_msg(page, "h3pb:save", 2)["state"]
    assert note in node_run(state2)[6] and node_run(state2)[0] == fr.evaluate("last.plain")
    # undo takes the typed words back; redo brings them back as typed
    fr.evaluate("undo()")
    assert fr.evaluate("typedIds()") == ["s1_subj1_action", "s2_subj1_now_attire"] and note not in frame.locator("#warns").inner_text()
    # picking an option of the list ends it; the words stay in the list to come back to
    fr.evaluate("(()=>{const a=$('s1_subj1_action');a.value=[...a.options].map(o=>o.value).find(x=>x.endsWith('walks slowly forward'));a.dispatchEvent(new Event('change'))})()")
    assert fr.evaluate("typedIds()") == ["s2_subj1_now_attire"] and not fr.evaluate("$('f_s1_subj1_action').classList.contains('own')")
    # a saved state comes back with its typed words, and nothing is reported as missing from the options file
    frame2, fr2 = open_embedded(page, base, {"state": state, "embeddings": []})
    assert fr2.evaluate("last.plain") == plain
    assert fr2.evaluate("typedIds()") == ["s1_subj1_action", "s2_subj1_now_attire"]
    assert "isn't in prompt_options.json" not in frame2.locator("#warns").inner_text()
    assert fr2.evaluate("JSON.stringify(stateForSave())===LOADED")


def test_beats_in_a_shot(page, base):
    """Turn into beats fills the list from the shot's fields in today's order; from there a row can be moved, joined to the
    one before, added and removed. What the preview shows is what the node writes, it is saved and it comes back."""
    st = {"v": 1, "ui": {"mode": "t2va", "len": 243, "lenMode": "preset", "shots": 1}, "vary": [],
          "vals": {"subj1_identity": "human \u00b7 woman", "subj2_identity": "human \u00b7 man",
                   "s1_subj1_here": True, "s1_subj2_here": True, "s1_l1_who": "1", "s1_l1_text": "Hello."}}
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    fr.evaluate("setTab('shots')")
    fr.evaluate("(()=>{const pick=(id,end)=>{const a=$(id);a.value=[...a.options].map(o=>o.value).find(x=>x.endsWith(end))};"
                "pick('s1_subj1_action','walks slowly forward');pick('s1_subj1_action2','sits and watches');"
                "pick('s1_subj2_action','walks slowly forward');render()})()")
    before = fr.evaluate("last.plain")
    assert "The woman walks slowly forward, then sits and watches. The man walks slowly forward." in before, before
    assert fr.evaluate("$('beatsBox1').classList.contains('off')")
    frame.locator("#toBeats1").click()
    rows = fr.evaluate("range(MAX_BEATS).map(k=>beatGet(1,k)).filter(b=>b.kind).map(b=>[b.kind,b.who,b.what,b.join])")
    assert rows == [["action", "1", "walks slowly forward", ""], ["action", "1", "sits and watches", "then"],
                    ["action", "2", "walks slowly forward", ""], ["line", "", "1", ""]], rows
    assert fr.evaluate("v('s1_beats')") is True and not fr.evaluate("$('beatsBox1').classList.contains('off')")
    plain = fr.evaluate("last.plain")
    assert plain == before, plain
    # only the rows in use are shown; the fields a kind does not need are hidden
    assert fr.evaluate("range(MAX_BEATS).filter(k=>!$('beat1_'+k).hidden)") == [1, 2, 3, 4]
    assert fr.evaluate("$('f_s1_b4_who').hidden&&$('f_s1_b4_toward').hidden&&$('f_s1_b4_join').hidden&&!$('f_s1_b4_what').hidden")
    assert fr.evaluate("$('s1_b4_what').getAttribute('list')") == "lineList1" and fr.evaluate("$('lineList1').options.length") == 1
    assert fr.evaluate("[...$('s1_b1_who').options].map(o=>o.textContent).slice(0,3)") == ["(nobody)", "Woman", "Man"], \
        fr.evaluate("[...$('s1_b1_who').options].map(o=>o.textContent)")
    # the man's action at the same time as the woman's second one; the line moved up between her two actions
    frame.locator("#s1_b3_join").select_option("while")
    plain = fr.evaluate("last.plain")
    assert "then sits and watches while the man walks slowly forward." in plain, plain
    frame.locator("#beat1_4 button[aria-label='Move up (beat 4)']").click()
    frame.locator("#beat1_3 button[aria-label='Move up (beat 3)']").click()
    assert fr.evaluate("range(4).map(k=>v('s1_b'+k+'_kind'))") == ["action", "line", "action", "action"]
    plain = fr.evaluate("last.plain")
    a, b, c = plain.index("walks slowly forward"), plain.index("<d>[English] Hello.</d>"), plain.index("sits and watches")
    assert a < b < c, plain
    # a new row: the man leaves; then a sound
    frame.locator("#addBeat1").click()
    frame.locator("#s1_b5_kind").select_option("exit")
    frame.locator("#s1_b5_who").select_option("2")
    frame.locator("#s1_b5_what").fill("right")
    frame.locator("#addBeat1").click()
    frame.locator("#s1_b6_kind").select_option("sound")
    frame.locator("#s1_b6_what").fill("a door slams behind them")
    plain = fr.evaluate("last.plain")
    assert "The man exits the frame to the right. A door slams behind them." in plain, plain
    frame.locator("#bSave").click()
    state = wait_msg(page, "h3pb:save")["state"]
    out = node_run(state)
    assert out[0] == plain and state["vals"]["s1_beats"] is True
    # a beat of someone who is not in the shot is left out, and both say so
    fr.evaluate("$('s1_subj2_here').checked=false;render()")
    note = "Shot 1, beat 4: Subject 2 isn't in this shot, so the beat is left out."
    assert note in frame.locator("#warns").inner_text(), frame.locator("#warns").inner_text()
    frame.locator("#bSave").click()
    state2 = wait_msg(page, "h3pb:save", 2)["state"]
    assert note in node_run(state2)[6] and node_run(state2)[0] == fr.evaluate("last.plain")
    fr.evaluate("$('s1_subj2_here').checked=true;render()")
    # removing a row closes the gap, and undo brings it back
    frame.locator("#beat1_2 button[aria-label='Remove this beat (beat 2)']").click()
    assert fr.evaluate("range(5).map(k=>v('s1_b'+k+'_kind'))") == ["action", "action", "action", "exit", "sound"]
    assert fr.evaluate("last.plain") != plain
    fr.evaluate("undo()")
    assert fr.evaluate("last.plain") == plain
    # with the list switched off the shot is written from its fields again, and the rows are kept
    fr.evaluate("$('s1_beats').click()")
    assert fr.evaluate("last.plain") == before and fr.evaluate("v('s1_b5_kind')") == "exit"
    # a saved state comes back with its list
    frame2, fr2 = open_embedded(page, base, {"state": state, "embeddings": []})
    assert fr2.evaluate("last.plain") == plain
    assert fr2.evaluate("range(MAX_BEATS).filter(k=>!$('beat1_'+k).hidden)") == [1, 2, 3, 4, 5, 6]
    assert fr2.evaluate("JSON.stringify(stateForSave())===LOADED")


def test_weight_zero_is_never_drawn(page, base):
    """Audit finding 4: with every option at weight 0, Shuffle still picked one. Now it leaves the field alone,
    and the editor shows the message the node stops with."""
    import copy
    core, UI = node_parts()
    st = {"v": 1, "ui": {"mode": "t2va", "len": 124, "lenMode": "preset", "shots": 1},
          "vals": {"s1_lighting": ""}, "vary": ["s1_lighting"]}
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    fr.evaluate("[...$('s1_lighting').options].forEach(o=>o.dataset.w='0');render()")
    for _ in range(12):
        fr.evaluate("shuffleCore()")
        assert fr.evaluate("$('s1_lighting').value") == ""
    c = copy.deepcopy(core.cfg())
    c["fields"]["lighting"] = {k: 0 for k, _ in core.pairs_of(c["fields"]["lighting"])}
    msg = error_of(lambda: core.H3PromptBuilder.resolve({"s1_lighting": core.RANDOM}, c, seed=0, step=False))
    assert msg and msg in frame.locator("#warns").inner_text(), (msg, frame.locator("#warns").inner_text())
    fr.evaluate("[...$('s1_lighting').options].forEach((o,i)=>o.dataset.w=i===2?'1':'0')")
    want = fr.evaluate("$('s1_lighting').options[2].value")
    for _ in range(6):
        fr.evaluate("shuffleCore()")
        assert fr.evaluate("$('s1_lighting').value") == want


def test_identity_with_no_options_of_its_type_is_explained(page, base):
    """Audit finding 1: varying an identity whose fixed look belongs to a type with no identities stops the node;
    the editor shows the same message instead of quietly keeping the old identity."""
    core, UI = node_parts()
    st = {"v": 1, "ui": {"mode": "t2va", "len": 124, "lenMode": "preset", "shots": 1}, "vary": ["subj1_identity"],
          "vals": {"subj1_identity": "human \u00b7 woman", "subj1_appearance": "ghost \u00b7 translucent"}}
    frame, fr = open_embedded(page, base, {"state": st, "embeddings": []})
    fr.evaluate("$('subj1_appearance').append(new Option('translucent','ghost \u00b7 translucent'));"
                "$('subj1_appearance').value='ghost \u00b7 translucent';render()")
    msg = error_of(lambda: UI().run(json.dumps(st), 0, core.PICK_MODES[0], core.CHECKS[0]))
    assert msg and "Subject 1" in msg and "ghost" in msg, msg
    assert msg in frame.locator("#warns").inner_text(), (msg, frame.locator("#warns").inner_text())


def test_direction_matches_node_and_preserves_other_subjects_and_shots(page, base):
    st = {"v": 1, "wording": 4, "ui": {"mode": "t2va", "len": 243, "shots": 2},
          "vals": {"subj1_identity": "human · woman", "subj2_identity": "human · man",
                   "subj3_identity": "human · dancer", "subj1_source": "Picture 1", "pic1_role": "subject definition",
                   "s1_subj1_action": "interaction · hands an object to the other subject", "s1_subj1_target": "Subject 2",
                   "s2_extra": "A fresh angle."}}
    frame, fr = open_embedded(page, base, {"state": st})
    frame.locator("#tabs [data-t=shots]").click()
    frame.locator("#s1_subj1_details summary").click()
    before = fr.evaluate("stateForSave().vals")
    directions = {"expression": "looks thoughtful", "gesture": "raises a hand", "gaze": "Subject 3",
                  "posture": "relaxes their shoulders", "orientation": "turns into profile",
                  "movement": "moves toward the camera", "intensity": "moves subtly"}
    for key, value in directions.items():
        frame.locator("#s1_subj1_" + key).select_option(value)
    current = fr.evaluate("stateForSave().vals")
    assert {k for k in current if current[k] != before.get(k)} == {"s1_subj1_" + k for k in directions}
    for mode in ("t2va", "i2va", "fl2va", "l2va", "ref2va"):
        frame.locator(f"#modes [data-m={mode}]").click()
        prompt = fr.evaluate("last.plain")
        assert prompt == node_run(fr.evaluate("stateForSave()"))[0], mode
        assert "looks thoughtful" in prompt and "raises a hand" in prompt
        assert "looks thoughtful" not in fr.evaluate("last.shots[1]")
    assert "hands an object to <Subject 2>" in prompt and "looks at <Subject 3>" in prompt
    fr.evaluate("$('s1_subj3_here').click()")
    assert "looks at <Subject 3>" not in fr.evaluate("last.plain")
    assert node_run(fr.evaluate("stateForSave()"))[0] == fr.evaluate("last.plain")
    fr.evaluate("removePerson(3)")
    assert fr.evaluate("v('s1_subj1_gaze')") == ""


def test_direction_presets_pins_inheritance_and_duplicate(page, base):
    frame, fr = open_embedded(page, base, {"state": {}})
    frame.locator("#tabs [data-t=shots]").click()
    frame.locator("#s1_subj1_details summary").click()
    card = frame.locator("#sis1_1")
    card.locator(".dirMenu").select_option("builtin:Subtle reaction")
    card.get_by_text("Apply", exact=True).click()
    card.get_by_text("Save as…", exact=True).click()
    card.locator(".dirSave input").fill("Reaction")
    card.locator(".dirSave button").first.click()
    frame.locator("#s1_subj1_expression_pin").click()
    frame.locator("#s1_subj1_expression").select_option("frowns")
    card.get_by_text("Clear direction", exact=True).click()
    assert fr.evaluate("[v('s1_subj1_expression'),v('s1_subj1_gesture')]") == ["frowns", ""]
    card.locator(".dirMenu").select_option("saved:Reaction")
    card.get_by_text("Apply", exact=True).click()
    assert fr.evaluate("[v('s1_subj1_expression'),v('s1_subj1_gesture')]") == ["frowns", "nods"]
    frame.locator("#s1_extra").fill("The door opens.")
    frame.locator("#duplicateShot").click()
    assert fr.evaluate("[ui.shots,ui.shotTab,v('s2_subj1_expression'),v('s2_extra')]") == [2, 2, "frowns", "The door opens."]
    frame.locator("#undo").click()
    assert fr.evaluate("ui.shots") == 1
    frame.locator("#redo").click()
    frame.locator("#shotTab2").click()
    frame.locator("#s2_subj1_details summary").click()
    frame.locator("#s2_subj1_expression").select_option("looks worried")
    frame.locator("#s2_subj1_gesture").select_option("waves")
    frame.locator("#inheritDirection").click()
    assert fr.evaluate("[v('s2_subj1_expression'),v('s2_subj1_gesture')]") == ["looks worried", "nods"]
    frame.locator("#previewShot").click()
    assert frame.locator("#shotText").inner_text() == fr.evaluate("last.shots[1]")
    frame.locator("#f_s2_motion .lock").click()
    frame.locator("#lockShot").click()
    state, result = saved_run(page, frame)
    assert state["vary"] == [] and result[0] == fr.evaluate("last.plain")
    frame, fr = open_embedded(page, base, {"state": state})
    frame.locator("#tabs [data-t=shots]").click()
    frame.locator("#shotTab2").click()
    assert frame.locator("#lockShot").inner_text() == "Unlock shot"
    assert frame.locator("#sis1_1 .dirMenu option[value='saved:Reaction']").count() == 1
    frame.locator("#shotDel1").click()
    assert fr.evaluate("v('s1_subj1_expression')") == "looks worried"
    assert fr.evaluate("stateForSave().vals.s1_fixed") is True


def test_direction_does_not_replace_a_hand_edit(page, base):
    frame, fr = open_embedded(page, base, {"state": {}})
    frame.locator("#editBtn").click()
    frame.locator("#editBox").fill("Manual scene.")
    frame.locator("#tabs [data-t=shots]").click()
    frame.locator("#s1_subj1_details summary").click()
    frame.locator("#s1_subj1_expression").select_option("frowns")
    frame.locator("#previewShot").click()
    assert frame.locator("#shotOverride").is_visible()
    assert "frowns" in frame.locator("#shotText").inner_text()
    assert saved_run(page, frame)[1][0] == "Manual scene."


def test_shot_lock_stops_standalone_shuffle(page, base):
    page.goto(base + "/docs/index.html?packs=")
    page.click("#tabs [data-t=shots]")
    page.click("#lockShot")
    fields = "Object.fromEntries(shotIds(1).map(k=>[k,v(k)]))"
    before = page.evaluate(fields)
    page.evaluate("shuffleCore()")
    assert page.evaluate(fields) == before
    page.click("#lockShot")
    assert page.evaluate("!fixedField('s1_setting')")


if __name__ == "__main__":
    n, errors, only = 0, [], sys.argv[1:]  # optional test names, to run just those
    with serve() as base, sync_playwright() as p:
        browser = p.chromium.launch()
        for name, fn in list(globals().items()):
            if name.startswith("test_") and callable(fn) and (not only or any(a in name for a in only)):
                page = browser.new_page(viewport={"width": 1340, "height": 920})
                page.on("pageerror", lambda e: errors.append(str(e)))
                fn(page, base)
                page.close()
                n += 1
                print("ok ", name)
        browser.close()
    assert not errors, errors
    print(f"\n{n} tests passed")
