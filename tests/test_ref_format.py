"""Full reference (ref2va) under wording 2: MiniMax's own layout (ref-en.txt): each section label on its own line, one
definition per line, one retention line per label with a shot note, the style opening before [Shot 1], labels described
where they first appear.  Runs without ComfyUI:  python tests/test_ref_format.py
(`--record-base` rewrites tests/data/base_modes_before_ref_format.json: only when a later task changes the base modes on purpose)"""
import importlib
import json
import os
import sys

from _load import load_core, load_package, PKG

core = load_core()
load_package()
ui = importlib.import_module(PKG + ".h3_ui")
Node = ui.H3PromptBuilderUI
HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = os.path.join(HERE, "data", "base_modes_before_ref_format.json")
SEP = core.SEP
H = "human" + SEP
W, M, CHILD, FOX = H + "woman", H + "man", H + "child", "animal" + SEP + "red fox"
COAT, SUIT, TALL = H + "in a long red wool coat", H + "in a formal black suit", H + "tall"
SMILE, CUP = H + "smiling faintly", H + "holding a steaming cup"
WALKS, SITS, LOOKS = "locomotion" + SEP + "walks slowly forward", "stillness" + SEP + "sits and watches", "interaction" + SEP + "looks at the other subject"
LABELS = ["subject_definitions", "summary", "retention_analysis", "detailed_description", "overall_soundscape", "non_diegetic_music"]


def st(mode="ref2va", shots=1, wording=2, **vals):
    """Subject 1 a woman; everyone walks unless told otherwise, and is in every shot."""
    base = {"subj1_identity": W, "s1_style": "cinematic live-action", "s1_composition": "medium shot", "s1_setting": "in a cozy cafe",
            "silent": True, "nomus": True}
    for i in range(1, 6):
        for j in range(1, 4):
            base[f"s{i}_subj{j}_action"] = WALKS
    base.update(vals)
    s = {"v": 1, "ui": {"mode": mode, "len": 243, "lenMode": "preset", "shots": shots}, "vals": base, "vary": []}
    if wording:
        s["wording"] = wording
    return s


def run(s, level=0, **sock):
    return Node().run(json.dumps(s), 3, core.PICK_MODES[0], core.CHECKS[level], **sock)


def sections(text):
    """{label: its lines} of a wording-2 Full reference prompt; fails when the layout is not the guide's."""
    out = {}
    for block in text.split("\n\n"):
        label, _, body = block.partition(":\n")
        assert body and "\n\n" not in body and not label.count("\n"), block
        out[label] = body.split("\n")
    return out


def sec(s, label, **kw):
    return sections(run(s, **kw)[0])[label]


def warns(s):
    w = run(s)[6]
    return [] if w == "No problems found." else [x[2:] for x in w.split("\n")]


def test_six_sections_layout():
    out = run(st())[0]
    blocks = out.split("\n\n")
    assert [b.split("\n")[0] for b in blocks] == [x + ":" for x in LABELS], out
    assert all(len(b.split("\n")) >= 2 and b.split("\n")[1] for b in blocks), out  # the content starts on the next line
    assert list(sections(out)) == LABELS
    assert "\n\n\n" not in out and not out.endswith("\n")
    # nothing to define and nothing kept: N/A, as before
    empty = sections(run(st(subj1_identity=""))[0])
    assert empty["subject_definitions"] == ["N/A"] and empty["retention_analysis"] == ["N/A"], empty
    # the summary keeps its words in this task
    assert sections(out)["summary"] == ["[reference generation] A 10.1-second video in 1 shot(s) featuring <Subject 1>, in a cozy cafe."]
    assert sections(out)["overall_soundscape"] == ["N/A"] and sections(out)["non_diegetic_music"] == ["N/A"], out
    # a soundscape and a score of several sentences stay one line each
    full = sections(run(st(silent=False, nomus=False, snd_ambient="steady rain", extra_soundscape="A door creaks. Footsteps fade.",
                           mus_instrumentation="solo piano", mus_tempo="slow tempo"))[0])
    assert full["overall_soundscape"] == ["Steady rain. A door creaks. Footsteps fade."], full["overall_soundscape"]
    assert full["non_diegetic_music"] == ["Solo piano, slow tempo."], full["non_diegetic_music"]


def test_one_definition_per_line():
    d = lambda **v: sec(st(**v), "subject_definitions")  # noqa: E731
    pic = dict(subj1_source="Picture 1", pic1_role="subject definition")
    # a picture: who they are in it, then what to follow
    assert d(**pic) == ["<Subject 1> is the woman in <Picture 1>."]
    assert d(subj1_attire=COAT, **pic) == ["<Subject 1> is the woman in <Picture 1>, in a long red wool coat."]
    assert d(subj1_attire=COAT, subj1_appearance=TALL, subj1_age="middle-aged", subj1_build="slim", subj1_hair="short black hair",
             subj1_marks="round glasses", subj1_palette="dark tones", subj1_state=SMILE, subj1_prop=CUP, subj1_mood="cheerful", **pic) == [
        "<Subject 1> is the middle-aged slim tall woman in <Picture 1>, in a long red wool coat, with short black hair, with round glasses, "
        "dressed in dark tones."]  # (expression, mood and what they hold are of the moment: they go where the person first appears)
    # the retention marker: kept (fully or partly) is "the woman in <Picture 1>"; the other two are tested below
    assert d(subj1_retention="partially_preserved", **pic) == d(**pic)
    # positioned
    assert d(subj1_position="on the left", **pic) == ["<Subject 1> is the woman on the left of <Picture 1>."]
    # a reference sheet (a position has no meaning across panels)
    sheet = dict(subj1_identity=FOX, subj1_source="Picture 2", pic1_role="subject definition", pic2_role="reference sheet (multi-panel)")
    assert d(**sheet) == ["<Subject 1> is the red fox across the panels of <Picture 2>."]
    assert d(subj1_position="on the left", **sheet) == ["<Subject 1> is the red fox across the panels of <Picture 2>."]
    # a video
    vid = dict(subj1_source="Video 1", video1_role="structure reference")
    assert d(**vid)[0] == "<Subject 1> is the woman in <Video 1>."
    assert d(subj1_position="in the background", subj1_attire=COAT, **vid)[0] == "<Subject 1> is the woman in the background of <Video 1>, in a long red wool coat."
    # no source: described in words
    assert d(subj1_attire=COAT, subj1_hair="short black hair", subj1_marks="round glasses", subj1_state=SMILE) == [
        "<Subject 1> is a woman in a long red wool coat with short black hair, with round glasses."]
    assert d(subj1_position="on the right") == ["<Subject 1> is a woman, on the right of the frame."]
    # several people: labels by order, one line each
    assert d(subj2_identity=M, subj3_identity=FOX, subj2_source="Picture 3", pic1_role="subject definition", pic2_role="subject definition",
             pic3_role="subject definition") == ["<Subject 1> is a woman.", "<Subject 2> is the man in <Picture 3>.", "<Subject 3> is a red fox."]
    # a style picture is a subject of its own, after the cast
    assert d(pic1_role="style reference") == ["<Subject 1> is a woman.", "<Subject 2> is the visual style shown in <Picture 1>."]
    # a frame anchor: a picture line (guide 2.2), one per picture
    assert d(s1_anchor="Picture 1", pic1_role="frame anchor") == ["<Subject 1> is a woman.", "<Picture 1> is the first frame of [Shot 1]."]
    two = st(shots=3, s1_anchor="Picture 2", s3_anchor="Picture 2", s2_anchor="Picture 1", pic1_role="frame anchor", pic2_role="frame anchor")
    assert sec(two, "subject_definitions")[1:] == ["<Picture 1> is the first frame of [Shot 2].", "<Picture 2> is the first frame of [Shot 1] and [Shot 3]."]
    # each video role
    for role, line in (("editing source", "<Video 1> is the source video for the target video edit."),
                       ("continuation source", "<Video 1> is the source video that the target video continues from."),
                       ("structure reference", "<Video 1> is the reference for the target video's camera movement, cuts and rhythm.")):
        assert d(video1_role=role)[1:] == [line], (role, d(video1_role=role))
    # a soundtrack: reused for the two copy roles, referenced for the other two
    for mk, word in (("fully_copy", "reused in"), ("partially_copy", "reused in"), ("reference", "referenced for"), ("weak_reference", "referenced for")):
        got = d(video1_role="editing source", video1_soundtrack=mk)
        assert got[1:] == ["<Video 1> is the source video for the target video edit.",
                           f"<Audio 1> is the synchronized audio track of <Video 1> and is {word} the target video."], got
    # each audio role
    for role, line in (("fully_copy", "<Audio 1> is the audio track reused as the target video's complete audio."),
                       ("partially_copy", "<Audio 1> is an audio track partly reused in the target video."),
                       ("reference", "<Audio 1> is the reference for the target audio's style and rhythm."),
                       ("weak_reference", "<Audio 1> is a loose reference for the target audio.")):
        assert d(audio1_role=role)[1:] == [line], (role, d(audio1_role=role))
    # the order: cast, styles, frame pictures, videos, audio (soundtracks before files, as the node numbers them)
    everything = st(shots=2, subj2_identity=M, subj2_source="Picture 1", pic1_role="subject definition", pic2_role="style reference",
                    pic3_role="frame anchor", s2_anchor="Picture 3", video1_role="structure reference", video2_role="continuation source",
                    video2_soundtrack="reference", audio1_role="fully_copy")
    assert [x.split(" is ")[0] for x in sec(everything, "subject_definitions")] == [
        "<Subject 1>", "<Subject 2>", "<Subject 3>", "<Picture 3>", "<Video 1>", "<Video 2>", "<Audio 1>", "<Audio 2>"]
    assert sec(everything, "subject_definitions")[-2:] == ["<Audio 1> is the synchronized audio track of <Video 2> and is referenced for the target video.",
                                                           "<Audio 2> is the audio track reused as the target video's complete audio."]
    assert all(x.endswith(".") for x in sec(everything, "subject_definitions"))


def test_retention_lines_have_shot_notes():
    r = lambda s: sec(s, "retention_analysis")  # noqa: E731
    pic = dict(subj1_source="Picture 1", pic1_role="subject definition")
    assert r(st(**pic)) == ["<Subject 1> (appears in [Shot 1]): fully_preserved - <Subject 1> keeps the look defined by <Picture 1> exactly as it appears."]
    s = st(shots=3, s2_subj1_here=False, s1_subj1_here=True, s3_subj1_here=True, subj1_retention="partially_preserved", **pic)
    assert r(s) == ["<Subject 1> (appears in [Shot 1], [Shot 3]): partially_preserved - <Subject 1> keeps its identity and key features from "
                    "<Picture 1>, while other details may change."]
    for mk in core.RETENTION:
        line = r(st(subj1_retention=mk, **pic))[0]
        assert line == f"<Subject 1> (appears in [Shot 1]): {mk} - " + core.explain(mk, "<Subject 1>", "<Picture 1>"), line
    # someone described in words keeps nothing from a reference: no line
    assert r(st()) == ["N/A"]
    # a style picture, a frame picture, each video role, audio (no shot note and no (Sx), per the guide)
    full = st(shots=2, s1_subj1_here=True, s2_subj1_here=True, s1_subj2_here=True, s2_subj2_here=False, subj2_identity=M, subj2_source="Video 3",
              pic2_role="style reference", pic3_role="frame anchor", s2_anchor="Picture 3",
              video1_role="editing source", video2_role="continuation source", video3_role="structure reference",
              video2_soundtrack="reference", audio1_role="fully_copy", s1_l1_who="2", s1_l1_text="Hello.", **pic)
    assert r(full) == [
        "<Subject 1> (appears in [Shot 1], [Shot 2]): fully_preserved - <Subject 1> keeps the look defined by <Picture 1> exactly as it appears.",
        "<Subject 2> (appears in [Shot 1]): fully_preserved - <Subject 2> keeps the look defined by <Video 3> exactly as it appears.",
        "<Subject 3> (visual style): attribute_transfer - selected attributes from <Picture 2> are transferred onto <Subject 3>.",
        "<Picture 3> ([Shot 2] first frame): fully_preserved - the shot opens on this frame.",
        "<Video 1> (source video): partially_preserved - serves as the editing source for the target video.",
        "<Video 2> (continuation source): partially_preserved - serves as the continuation source for the target video.",
        "<Video 3> (cut and pacing structure): weak_reference - serves as the structure reference for the target video.",
        "<Audio 1>: reference - <Audio 1> (the soundtrack of <Video 2>) guides the style and rhythm of the target audio.",
        "<Audio 2>: fully_copy - <Audio 2> is reused 1:1 as the target video's complete final audio track."], "\n".join(r(full))
    assert "(S" not in "\n".join(r(full))
    two = st(shots=3, s1_anchor="Picture 2", s3_anchor="Picture 2", pic2_role="frame anchor")
    assert r(two) == ["<Picture 2> ([Shot 1] first frame, [Shot 3] first frame): fully_preserved - each of these shots opens on this frame."]
    # a shot that is not written (the clip is too short for it) is in no note
    short = st(shots=5, **pic)
    assert r(short)[0].startswith("<Subject 1> (appears in [Shot 1], [Shot 2], [Shot 3], [Shot 4], [Shot 5]):")
    got = sections(run(short, length=1)[0])
    written = [x.split(" ")[1] for x in got["detailed_description"] if x.startswith("[Shot ")]
    assert written == ["1]", "2]", "3]"], written
    assert got["retention_analysis"][0].startswith("<Subject 1> (appears in [Shot 1], [Shot 2], [Shot 3]): "), got


def test_subject_in_no_shot_is_marked():
    pic = dict(subj2_identity=M, subj2_source="Picture 1", pic1_role="subject definition")
    s = st(shots=2, s1_subj2_here=False, s2_subj2_here=False, s1_subj1_here=True, s2_subj1_here=True, **pic)
    assert sec(s, "retention_analysis") == ["<Subject 2> (not in any shot): fully_preserved - <Subject 2> keeps the look defined by <Picture 1> exactly as it appears."]
    note = "<Subject 2> is defined but isn't in any shot. Tick them into a shot."
    assert note in warns(s), warns(s)
    # someone described in words has no retention line, and is warned about all the same
    s = st(s1_subj1_here=False)
    assert "<Subject 1> is defined but isn't in any shot. Tick them into a shot." in warns(s) and sec(s, "retention_analysis") == ["N/A"]
    # in a shot: no note; and no note with the checks off, nor in the other modes
    here = st(shots=2, s1_subj2_here=False, s2_subj2_here=True, s1_subj1_here=True, s2_subj1_here=True, **pic)
    assert not [w for w in warns(here) if "any shot" in w]
    assert run(s, 2)[6] == "(checks off)"
    assert not [w for w in warns(st("t2va", s1_subj1_here=False)) if "any shot" in w]
    # it does not stop a strict run
    assert run(s, 1)[0]


def test_style_opening_before_shot_1():
    d = lambda **v: sec(st(s1_subj1_here=True, **v), "detailed_description")  # noqa: E731
    got = d()
    assert got[0] == "The target video uses a cinematic live-action style." and got[1].startswith("[Shot 1] Medium shot: in a cozy cafe. "), got
    assert "Cinematic live-action." not in "\n".join(got)
    # "look" and "style" are not doubled
    assert d(s1_style="35mm film look")[0] == "The target video uses a 35mm film look."
    assert d(s1_style="anime")[0] == "The target video uses an anime style."
    # a style that has its article already, a "look" or "style" in any case, a style that says "in ...", white space around it
    assert d(s1_style="a hand-drawn look")[0] == "The target video uses a hand-drawn look."
    assert d(s1_style="the Wes Anderson style")[0] == "The target video uses the Wes Anderson style."
    assert d(s1_style="Noir Look")[0] == "The target video uses a Noir Look."
    assert d(s1_style="outlook")[0] == "The target video uses an outlook style."
    assert d(s1_style="in the style of a 1990s sitcom")[0] == "The target video is in the style of a 1990s sitcom."
    assert d(s1_style="  watercolor ")[0] == "The target video uses a watercolor style."
    # no style: no opening line
    assert d(s1_style="")[0].startswith("[Shot 1] Medium shot: ")
    # a style picture
    assert d(pic1_role="style reference")[0] == "The target video uses a cinematic live-action style. It follows the visual style of <Subject 2>."
    assert d(s1_style="", pic1_role="style reference")[0] == "The target video follows the visual style of <Subject 2>."
    assert d(s1_style="", pic1_role="style reference", pic2_role="style reference", pic3_role="style reference")[0] == \
        "The target video follows the visual style of <Subject 2>, <Subject 3> and <Subject 4>."
    # each shot on its own line; the embedding stays the first thing inside [Shot 1]
    got = sec(st(shots=3, style_embedding="film_grain"), "detailed_description")
    assert [x.split(" ")[0] + " " + x.split(" ")[1] for x in got] == ["The target", "[Shot 1]", "[Shot 2]", "[Shot 3]"], got
    assert got[1].startswith("[Shot 1] embedding:film_grain Medium shot: "), got[1]
    # the word-count note counts the description, the opening line included, and nothing else
    out = run(st())
    n = len(" ".join(sections(out[0])["detailed_description"]).split())
    assert f"detailed_description is {n} words; full-reference generation prompts usually run 350-500." in out[6], out[6]


def test_first_appearance_describes_the_label():
    d = lambda s: sec(s, "detailed_description")  # noqa: E731
    two = st(shots=2, subj1_attire=COAT, subj2_identity=M, s1_subj1_here=True, s1_subj2_here=False, s2_subj1_here=True, s2_subj2_here=True,
             s1_subj1_action=SITS, s2_subj1_action=WALKS, s2_subj2_action=LOOKS, subj1_source="Picture 1", pic1_role="subject definition")
    got = d(two)
    assert "<Subject 1>, the woman in a long red wool coat, sits and watches." in got[1], got[1]
    # later: the label alone; someone who first appears in shot 2 is described there
    assert "<Subject 1> walks slowly forward. <Subject 2>, the man, looks at <Subject 1>." in got[2], got[2]
    assert got[2].count("the woman") == 0
    # age, build and look before the identity; the place in the frame; then what is of the moment
    rich = st(subj1_attire=COAT, subj1_appearance=TALL, subj1_age="middle-aged", subj1_build="slim", subj1_hair="short black hair",
              subj1_position="on the left", subj1_state=SMILE, subj1_mood="cheerful", subj1_prop=CUP, s1_subj1_here=True)
    assert ("<Subject 1>, the middle-aged slim tall woman in a long red wool coat, on the left of the frame, smiling faintly, in a cheerful mood, "
            "holding a steaming cup, walks slowly forward.") in d(rich)[1], d(rich)[1]
    # being looked at is not an appearance of one's own: the description waits for the person's own sentence
    seen = st(subj2_identity=M, s1_subj1_here=True, s1_subj2_here=True, s1_subj1_action=LOOKS, s1_subj2_action=SITS)
    assert "<Subject 1>, the woman, looks at <Subject 2>. <Subject 2>, the man, sits and watches." in d(seen)[1], d(seen)[1]
    # a spoken line keeps the label and the speaker number, with no description
    talk = st(subj2_identity=M, subj2_voice="deep, steady", s1_subj1_here=True, s1_subj2_here=True, s1_l1_who="2", s1_l1_text="Thank you.")
    assert d(talk)[1].endswith("<Subject 2> (S1) says in a deep, steady voice, <d>[English] Thank you.</d>"), d(talk)[1]
    # someone who is not a person
    assert "<Subject 1>, the red fox, walks slowly forward." in d(st(subj1_identity=FOX, s1_subj1_here=True))[1]
    # no group sentence in Full reference
    assert "appear together" not in "\n".join(d(seen))


def test_anchor_sentence():
    s = st(shots=2, s2_anchor="Picture 1", pic1_role="frame anchor", s2_motion="pan left", s1_subj1_here=True, s2_subj1_here=True)
    got = sec(s, "detailed_description")
    assert "walks slowly forward. The shot begins from <Picture 1>. The camera pans left." in got[2], got[2]
    assert "opens on the frame" not in "\n".join(got)
    assert "begins from" not in got[1]
    # the role check is as before (the same sentence as under wording 1)
    w = warns(st(s1_anchor="Picture 2"))
    assert "Shot 1 opens on <Picture 2>, but that picture's role isn't \"frame anchor\"." in w, w


def test_definition_follows_the_retention_marker():
    """The definition says what the reference is for, as the retention line does (guide 4.2: "choose each relationship marker
    only within the reference role already defined"): kept, fully or partly, is "the man in <Picture 1>"; attributes taken
    over, or a loose reference, is someone described in words, and what the picture gives them."""
    d = lambda **v: sec(st(**v), "subject_definitions")[0]  # noqa: E731
    r = lambda **v: sec(st(**v), "retention_analysis")[0]  # noqa: E731
    pic = dict(subj1_identity=M, subj1_attire=SUIT, subj1_source="Picture 1", pic1_role="subject definition")
    kept = "<Subject 1> is the man in <Picture 1>, in a formal black suit."
    assert d(subj1_retention="fully_preserved", **pic) == kept and d(subj1_retention="partially_preserved", **pic) == kept
    assert d(subj1_retention="attribute_transfer", **pic) == "<Subject 1> is a man in a formal black suit, taking selected attributes from <Picture 1>."
    assert d(subj1_retention="weak_reference", **pic) == "<Subject 1> is a man in a formal black suit, loosely based on <Picture 1>."
    assert r(subj1_retention="attribute_transfer", **pic) == ("<Subject 1> (appears in [Shot 1]): attribute_transfer - selected attributes from "
                                                             "<Picture 1> are transferred onto <Subject 1>.")
    assert r(subj1_retention="weak_reference", **pic) == "<Subject 1> (appears in [Shot 1]): weak_reference - <Picture 1> is only a loose reference for <Subject 1>."
    # in words as someone with no source is (the place is in the frame), then what the source gives; a video and a sheet alike
    rich = dict(pic, subj1_age="elderly", subj1_hair="grey hair", subj1_marks="round glasses", subj1_position="on the left", subj1_state=SMILE)
    assert d(subj1_retention="attribute_transfer", **rich) == ("<Subject 1> is an elderly man in a formal black suit with grey hair, with round glasses, "
                                                               "on the left of the frame, taking selected attributes from <Picture 1>.")
    vid = dict(subj1_identity=M, subj1_source="Video 1", video1_role="structure reference")
    assert d(subj1_retention="weak_reference", **vid) == "<Subject 1> is a man, loosely based on <Video 1>."
    sheet = dict(subj1_identity=FOX, subj1_source="Picture 2", pic1_role="subject definition", pic2_role="reference sheet (multi-panel)")
    assert d(subj1_retention="attribute_transfer", **sheet) == "<Subject 1> is a red fox, taking selected attributes from <Picture 2>."
    # where they first appear: as for anyone else
    got = sec(st(subj1_retention="attribute_transfer", s1_subj1_here=True, **pic), "detailed_description")[1]
    assert "<Subject 1>, the man in a formal black suit, walks slowly forward." in got, got


def test_voice_only_subject_is_not_missing():
    """Someone who is in no shot but speaks (an off-screen voice) is in the prompt: their retention line says so, and the
    checker does not ask to tick them into a shot."""
    pic = dict(subj2_identity=M, subj2_source="Picture 1", pic1_role="subject definition", s1_subj1_here=True, s2_subj1_here=True,
               s1_subj2_here=False, s2_subj2_here=False)
    s = st(shots=2, s2_l1_who="2", s2_l1_text="I remember.", s2_l1_off=True, **pic)
    assert sec(s, "retention_analysis") == ["<Subject 2> (voice only, [Shot 2]): fully_preserved - <Subject 2> keeps the look defined by "
                                            "<Picture 1> exactly as it appears."], sec(s, "retention_analysis")
    assert not [w for w in warns(s) if "any shot" in w], warns(s)
    both = st(shots=2, s1_l1_who="2", s1_l1_text="Hello.", s1_l1_off=True, s2_l1_who="2", s2_l1_text="Bye.", s2_l1_off=True, **pic)
    assert sec(both, "retention_analysis")[0].startswith("<Subject 2> (voice only, [Shot 1], [Shot 2]): "), sec(both, "retention_analysis")
    # an on-screen line of someone who is not in the shot: the line's own note asks to tick them in; still no "any shot" note
    onscreen = st(shots=2, s2_l1_who="2", s2_l1_text="Here.", **pic)
    assert sec(onscreen, "retention_analysis")[0].startswith("<Subject 2> (voice only, [Shot 2]): ")
    w = warns(onscreen)
    assert "Shot 2, line 1: Subject 2 speaks but isn't in this shot. Tick them in, or make the line an off-screen voiceover." in w
    assert not [x for x in w if "any shot" in x], w
    # someone described in words who only speaks: no retention line, no note
    words = st(s1_subj1_here=False, s1_l1_who="1", s1_l1_text="Hi.", s1_l1_off=True)
    assert sec(words, "retention_analysis") == ["N/A"] and not [x for x in warns(words) if "any shot" in x]
    # a line that is not written (no text) is no voice
    silent = st(shots=2, s2_l1_who="2", s2_l1_text="", **pic)
    assert sec(silent, "retention_analysis")[0].startswith("<Subject 2> (not in any shot): ")
    assert "<Subject 2> is defined but isn't in any shot. Tick them into a shot." in warns(silent)


def test_hand_edited_reference_fields():
    """A hand-edited state: a source, role, soundtrack or frame anchor that is not one of its options is the default
    ("(none)" / "(unused)"), here and in the editor; a retention marker that is not text too, and one that is text but not
    one of the four is fully_preserved, with a note. None of them stops the run."""
    for bad in ("", None, "banana", 5):
        s = st(video1_role=bad, video1_soundtrack="reference", audio1_role="fully_copy")
        assert sec(s, "subject_definitions") == ["<Subject 1> is a woman.", "<Audio 1> is the audio track reused as the target video's complete audio."], (bad, sec(s, "subject_definitions"))
        assert [w for w in warns(s) if "Video" in w] == ["<Video 1> has a soundtrack set but the video itself is unused, so the soundtrack is ignored."], warns(s)
        s = st(video1_role="editing source", video1_soundtrack=bad, audio1_role=bad)
        assert sec(s, "subject_definitions") == ["<Subject 1> is a woman.", "<Video 1> is the source video for the target video edit."], (bad, sec(s, "subject_definitions"))
        s = st(subj1_source="Picture 1", pic1_role=bad)  # the picture's role: unused, as the checker says
        assert sec(s, "subject_definitions") == ["<Subject 1> is the woman in <Picture 1>."]
        assert "<Subject 1> comes from <Picture 1>, but that picture's role is still \"unused\"." in warns(s), warns(s)
        s = st(s1_anchor=bad, pic1_role="frame anchor")
        assert sec(s, "subject_definitions") == ["<Subject 1> is a woman."] and "begins from" not in run(s)[0]
    for bad in (None, 5, ["Picture 1"], "Picture 99", "Picture x", "Video 9", ""):
        s = st(subj1_source=bad, pic1_role="subject definition")
        assert sec(s, "subject_definitions") == ["<Subject 1> is a woman."] and sec(s, "retention_analysis") == ["N/A"], (bad, run(s)[0])
        for mode in ("i2va", "fl2va"):  # the image modes read the source too
            assert run(st(mode, subj2_identity=M, subj2_source=bad))[0]
    for bad in ("Picture 99", None):
        assert "begins from" not in run(st(s1_anchor=bad))[0]
    # a retention marker that is not text: fully_preserved, as when it is missing
    pic = dict(subj1_source="Picture 1", pic1_role="subject definition")
    assert sec(st(subj1_retention=None, **pic), "retention_analysis") == sec(st(**pic), "retention_analysis")
    assert not [w for w in warns(st(subj1_retention=None, **pic)) if "retention marker" in w]
    # one that is text but not one of the guide's four: fully_preserved, and the checker says so
    for bad in ("kept", "", "FULLY_PRESERVED"):
        s = st(subj1_retention=bad, **pic)
        assert sec(s, "retention_analysis") == sec(st(**pic), "retention_analysis") and sec(s, "subject_definitions") == sec(st(**pic), "subject_definitions")
        assert f'<Subject 1> has the retention marker "{bad}", which isn\'t one of the guide\'s four, so fully_preserved is used.' in warns(s), warns(s)
    # (someone described in words has no retention line, so their marker is never read)
    assert not [w for w in warns(st(subj1_retention="kept")) if "retention marker" in w]


def test_no_word_twice_in_a_description():
    """An age or a look that the identity already says is not said again: "an elderly fisherman", not "an elderly elderly
    fisherman"."""
    fisher = H + "elderly fisherman"
    d = lambda **v: sec(st(**v), "subject_definitions")[0]  # noqa: E731
    assert d(subj1_identity=fisher, subj1_age="elderly") == "<Subject 1> is an elderly fisherman."
    assert d(subj1_identity=fisher, subj1_appearance=H + "elderly") == "<Subject 1> is an elderly fisherman."
    assert d(subj1_identity=fisher, subj1_appearance=H + "elderly", subj1_age="elderly") == "<Subject 1> is an elderly fisherman."
    assert d(subj1_identity=fisher, subj1_appearance=H + "tall", subj1_age="middle-aged") == "<Subject 1> is a middle-aged tall elderly fisherman."
    assert d(subj1_identity=W, subj1_appearance=H + "elderly", subj1_age="elderly") == "<Subject 1> is an elderly woman."
    # whole words only: "young" is not in "youngster"
    assert core.core2({"subj1_identity": H + "youngster", "subj1_appearance": H + "young"}, 1) == "young youngster"
    assert core.core2({"subj1_identity": fisher, "subj1_age": "elderly"}, 1) == "elderly fisherman"
    # where they first appear in Full reference, and in the base modes
    got = sec(st(subj1_identity=fisher, subj1_age="elderly", subj1_appearance=H + "elderly", s1_subj1_here=True, subj1_source="Picture 1",
                 pic1_role="subject definition"), "detailed_description")[1]
    assert "<Subject 1>, the elderly fisherman, walks" in got, got
    assert "elderly elderly" not in run(st("t2va", subj1_identity=fisher, subj1_age="elderly", s1_subj1_here=True))[0]


WORDING_1 = ("subject_definitions: <Subject 1>: the woman shown in <Picture 1>. <Subject 2>: a man. <Subject 3>: the visual style shown in <Picture 2>.\n"
             "summary: [reference generation] A 10.1-second video in 2 shot(s) featuring <Subject 1>, <Subject 2>, in a cozy cafe.\n"
             "retention_analysis: <Subject 1>: fully_preserved - <Subject 1> keeps the look defined by <Picture 1> exactly as it appears. "
             "<Subject 3>: attribute_transfer - selected attributes from <Picture 2> are transferred onto <Subject 3>. "
             "<Picture 3>: fully_preserved - used as the frame anchor for Shot 2. "
             "<Video 1>: partially_preserved - serves as the structure reference for the target video. "
             "<Audio 1>: reference - <Audio 1> guides the style and rhythm of the target audio.\n"
             "detailed_description: [Shot 1] Cinematic live-action. Medium shot: in a cozy cafe. <Subject 1> walks slowly forward. "
             "<Subject 2> walks slowly forward. <Subject 2> (S2) says, <d>[English] Hello.</d> "
             "[Shot 2] At 00:05.000, the camera cuts to a wide establishing shot: in a misty forest. <Subject 1> walks slowly forward. "
             "<Subject 2> walks slowly forward. "
             "This shot opens on the frame shown in <Picture 3>.\n"
             "overall_soundscape: N/A\nnon_diegetic_music: N/A")


def test_wording_1_ref_unchanged():
    s = st(shots=2, wording=None, subj2_identity=M, subj1_source="Picture 1", pic1_role="subject definition", pic2_role="style reference",
           pic3_role="frame anchor", s2_anchor="Picture 3", video1_role="structure reference", audio1_role="reference",
           s1_spk="S2", s1_line="Hello.", s2_cut="5", s1_subj1_here=True, s1_subj2_here=True, s2_subj1_here=True, s2_subj2_here=True)
    assert run(s)[0] == WORDING_1, run(s)[0]
    assert run(dict(s, wording=1))[0] == WORDING_1 and run(dict(s, wording="x"))[0] == WORDING_1
    assert run(dict(s, wording=2))[0] != WORDING_1


# ---- the base modes do not change in this task: a spread of wording-2 outputs, recorded before it ----
def guard_states():
    c = core.cfg()
    f, subj = c["fields"], c["subjects"]
    flat = lambda k: [o for o in core.opts_of(f[k]) if o]  # noqa: E731
    acts = [g + SEP + o for g, os_ in subj["action"].items() for o in core.opts_of(os_)]
    ids = [W, M, CHILD, FOX]
    cast = {a: [o for o in core.cast_options(c, a) if o] for a in core.CAST}
    out = []
    for t in range(40):
        mode = ["t2va", "i2va", "fl2va", "l2va"][t % 4]
        shots = 1 + (t // 4) % 3
        v = {"subj1_identity": ids[t % 4], "subj2_identity": ids[(t + 1) % 4] if t % 3 else "", "subj3_identity": ids[(t + 2) % 4] if t % 5 == 0 else "",
             "relation": cast["relations"][t % len(cast["relations"])] if t % 4 == 1 else "", "formation": cast["formations"][t % len(cast["formations"])] if t % 6 == 1 else "",
             "extras_who": cast["extras"][t % len(cast["extras"])] if t % 5 == 3 else "", "extras_pic": t % 10 == 8,
             "style_embedding": "film_grain" if t % 7 == 2 else "(none)", "snd_ambient": core.opts_of(c["soundscape"]["ambient"])[t % 3],
             "mus_instrumentation": core.opts_of(c["music"]["instrumentation"])[t % 3], "subj2_source": ["(none)", "Picture 1", "Picture 2"][t % 3],
             "subj3_source": ["Picture 1", "(none)"][t % 2]}
        for j in (1, 2, 3):
            v[f"subj{j}_position"] = core.POSITIONS[(t + j) % len(core.POSITIONS)]
            v[f"subj{j}_voice"] = c["voices"][(t + j) % len(c["voices"])]
            v[f"subj{j}_attire"] = [COAT, SUIT, ""][(t + j) % 3]
            v[f"subj{j}_state"] = [SMILE, ""][(t + j) % 2]
            for q, a in enumerate(core.CAST_FIELDS):
                v[f"subj{j}_{a}"] = cast[a][(t + j + q) % len(cast[a])] if (t + j + q) % 3 == 0 else ""
        for i in range(1, 4):
            for k in ("style", "composition", "setting", "time_of_day", "weather", "atmosphere", "lighting"):
                v[f"s{i}_{k}"] = flat(k)[(t + i) % len(flat(k))] if (t + i + len(k)) % 4 else ("(as in the picture)" if k in ("style", "composition", "setting") and mode != "t2va" else "")
            v[f"s{i}_motion"] = list(core.MOTIONS)[(t + i) % len(core.MOTIONS)]
            v[f"s{i}_ost"] = "OPEN" if (t + i) % 5 == 0 else ""
            for j in (1, 2, 3):
                v[f"s{i}_subj{j}_here"] = (t + i + j) % 5 != 0
                v[f"s{i}_subj{j}_action"] = acts[(t + i * 3 + j) % len(acts)]
            v[f"s{i}_l1_who"], v[f"s{i}_l1_text"] = ["1", "2", "1,2", "3"][(t + i) % 4], ["Hello there.", "", "Wait!"][(t + i) % 3]
            v[f"s{i}_l1_off"] = (t + i) % 7 == 0
            v[f"s{i}_l2_who"], v[f"s{i}_l2_text"] = "1", "And you?" if (t + i) % 4 == 0 else ""
        out.append(st(mode, shots, **v))
    return out


def guard_outputs():
    return [[s["ui"]["mode"]] + [run(s)[k] for k in (0, 6)] for s in guard_states()]


def test_base_modes_unchanged():
    want = json.load(open(GUARD, encoding="utf-8"))
    got = guard_outputs()
    assert len(got) == len(want) == 40 and {g[0] for g in got} == {"t2va", "i2va", "fl2va", "l2va"}
    assert len({g[1] for g in got}) == 40  # forty different prompts
    for n, (g, w) in enumerate(zip(got, want)):
        assert g == w, f"base-mode case {n} ({g[0]}) changed:\n{g[1]}\n{g[2]}\n--- was\n{w[1]}\n{w[2]}"


if __name__ == "__main__":
    if "--record-base" in sys.argv:
        json.dump(guard_outputs(), open(GUARD, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        print("recorded", GUARD)
        sys.exit(0)
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn) and (len(sys.argv) < 2 or any(a in name for a in sys.argv[1:])):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
