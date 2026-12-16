"""The wording-version setting: a state without it (or below 2) means today's text; the classic node never has it.
Runs without ComfyUI:  python tests/test_wording.py"""
import importlib
import json
import re

from _load import load_core, load_package, PKG

core = load_core()
load_package()
ui = importlib.import_module(PKG + ".h3_ui")
Node = ui.H3PromptBuilderUI
WOMAN = next(o for o in core.flat(core.cfg()["subjects"]["identity"]) if o.endswith("woman"))
NEWER = "Saved by a newer editor; some settings may be ignored."
ABSENT = object()


def state(**extra):
    s = {"v": 1, "ui": {"mode": "i2va", "len": 243, "lenMode": "preset", "shots": 2},
         "vals": {"subj1_identity": WOMAN, "s1_spk": "S1", "s1_line": "Over here", "s2_cut": "4.0"}, "vary": ["s1_weather"]}
    s.update(extra)
    return s


def run(s, seed=3):
    return Node().run(json.dumps(s), seed, core.PICK_MODES[0], core.CHECKS[0])


def sent_wording(s):
    """What run() hands to build as `wording` (ABSENT when it sends none), and run's output."""
    seen, real = [], core.H3PromptBuilder.build

    def spy(self, mode, length_frames, shot_count, **kw):
        seen.append(kw.get("wording", ABSENT))
        return real(self, mode, length_frames, shot_count, **kw)
    core.H3PromptBuilder.build = spy
    try:
        out = run(s)
    finally:
        core.H3PromptBuilder.build = real
    assert len(seen) == 1, seen
    return seen[0], out


def test_absent_wording_is_today():
    assert run(state()) == run(state(wording=1))
    assert sent_wording(state())[0] in (ABSENT, 1)


def test_wording_values():
    for value, want in (("2", 2), (2, 2), (2.0, 2), (2.5, 2), (3, 3), ("3", 3), (3.0, 3), (3.5, 3), (4, 4), ("4", 4), (4.0, 4), (7.5, 4)):
        sent, out = sent_wording(state(wording=value))
        assert sent == want and type(sent) is int, (value, sent)
        assert (NEWER in out[6]) == (float(value) > 4), (value, out[6])
    for value in ("x", 0, None, 1, 1.9, "", [2], {"a": 2}, True, -3, "NaN"):
        sent, out = sent_wording(state(wording=value))
        assert sent in (ABSENT, 1), (value, sent)
        assert NEWER not in out[6], (value, out[6])
    # a number too big for a float (hand-edited): above 4 when positive, below when negative; never an error
    for value, want in ((int("9" * 400), 4), (-int("9" * 400), 1), ("9" * 400, 4), ("1e400", 4), ("-1e400", 1), (" 2.5\n", 2), ("Infinity", 4)):
        sent, out = sent_wording(state(wording=value))
        assert (1 if sent == ABSENT else sent) == want == core.wording_of(value), (value, sent)
        assert (NEWER in out[6]) == (want == 4), (value, out[6])
    for value in ("2_0", "inf", "nan", "0x10", "2x", "\u0662", "\u00a02"):  # what the editor's wordingOf does not read as a number either
        assert core.wording_of(value) == 1 and NEWER not in sent_wording(state(wording=value))[1][6], value
    # the note sits with the node's own notes, above the checker's lines
    out = run(state(wording=5))
    assert out[6].split("\n")[0] == "- " + NEWER, out[6]
    assert run(state(wording=5))[:6] == run(state(wording=4))[:6]


# ---- wording 2: the guide's alignment lines and layout, template safety, speaker safety ----
FL2VA = ("How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the "
         "0.00-second mark of the target video; Picture 2 (from Shot 2) aligns with the 10.13-second mark of the target video.")
L2VA = ("How the reference pictures align with the target video — <Picture 1> (from [Shot 2]) aligns with the "
        "10.13-second mark of the target video.")
I2VA = "For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced."
FIELDS = ("integrated_multimodal_description: ", "overall_soundscape: ", "non_diegetic_music: ")


def v2(mode="i2va", **vals):
    s = state(wording=2)
    s["ui"]["mode"] = mode
    s["vals"].update(vals)
    return s


def with_cfg(change, fn):
    """Run fn() with the options file changed in memory by change(dict)."""
    real = core.cfg

    def fake():
        c = real()
        change(c)
        return c
    core.cfg = fake
    try:
        return fn()
    finally:
        core.cfg = real


def test_v2_alignment_lines():
    assert run(v2("fl2va"))[0].split("\n")[0] == FL2VA
    assert run(v2("l2va"))[0].split("\n")[0] == L2VA
    assert run(v2("i2va"))[0].split("\n")[0] == I2VA
    assert run(v2("t2va"))[0].startswith(FIELDS[0])  # no alignment line
    one = v2("fl2va")
    one["ui"].update(shots=1, len=124)
    assert "Picture 2 (from Shot 1) aligns with the 5.17-second mark" in run(one)[0].split("\n")[0]
    # the options file says the same as the built-in copy, and an older file without the key still works
    assert core.cfg()["headers_v2"] == core.HEADERS_V2 == {"i2va": I2VA, "fl2va": core.HEADERS_V2["fl2va"], "l2va": core.HEADERS_V2["l2va"]}
    for mode in ("i2va", "fl2va", "l2va", "t2va"):
        assert with_cfg(lambda c: c.pop("headers_v2"), lambda: run(v2(mode))) == run(v2(mode)), mode
    # wording 1 keeps its own lines
    assert run(state())[0].split("\n")[0] == I2VA
    old = state()
    old["ui"]["mode"] = "fl2va"
    assert run(old)[0].split("\n")[0] == core.cfg()["headers"]["fl2va"].format(last_shot=2, end_time="10.13")
    # ...and never reads the new key
    assert with_cfg(lambda c: c.update(headers_v2={"fl2va": "X", "i2va": "X", "l2va": "X"}), lambda: run(old)) == run(old)


def test_v2_blank_lines_between_fields():
    for mode in ("i2va", "fl2va", "l2va"):
        blocks = run(v2(mode))[0].split("\n\n")
        assert len(blocks) == 4, (mode, blocks)
        assert [b.startswith(f) for b, f in zip(blocks[1:], FIELDS)] == [True] * 3, blocks
        assert not any("\n" in b for b in blocks), blocks
    blocks = run(v2("t2va"))[0].split("\n\n")
    assert len(blocks) == 3 and [b.startswith(f) for b, f in zip(blocks, FIELDS)] == [True] * 3, blocks
    # wording 1: one block of three lines
    assert run(state())[0].split("\n\n")[1].count("\n") == 2
    # Full reference is not a base mode: it has the guide's own layout, six labelled sections (tests/test_ref_format.py),
    # and wording 1 keeps its six lines
    assert [b.split(":\n")[0] for b in run(v2("ref2va"))[0].split("\n\n")] == [
        "subject_definitions", "summary", "retention_analysis", "detailed_description", "overall_soundscape", "non_diegetic_music"]
    assert run(dict(v2("ref2va"), wording=1))[0].count("\n") == 5 and "\n\n" not in run(dict(v2("ref2va"), wording=1))[0]


def test_v2_fl2va_tail():
    desc = run(v2("fl2va"))[0].split("\n\n")[1]
    assert desc.endswith("The final frame matches <Picture 2>."), desc
    assert desc.count("The final frame matches") == 1 and "[Shot 2]" in desc
    assert desc.index("[Shot 2]") < desc.index("The final frame"), desc  # on the last shot only
    assert run(v2("l2va"))[0].split("\n\n")[1].endswith("The final frame matches <Picture 1>.")
    assert "The final frame" not in run(v2("i2va"))[0]
    old = state()
    old["ui"]["mode"] = "fl2va"
    assert "The final frame" not in run(old)[0]


def test_v2_braces_in_template_do_not_raise():
    def odd(c):
        c["dialogue_format"] = "<d>{[{lang}] {line} {oops} {0} {} }{</d>"
        c["headers_v2"] = {"fl2va": "Ends {end_time} at {last_shot} {x} { {}", "i2va": "{", "l2va": "}"}
    out = with_cfg(odd, lambda: run(v2("fl2va", s1_lang="{line}", s1_line="A {lang} $& b.")))
    assert out[0].split("\n")[0] == "Ends 10.13 at 2 {x} { {}", out[0]
    # one pass: text put in for {lang} or {line} is not filled in again
    assert "(S1) says: <d>{[{line}] A {lang} $& b. {oops} {0} {} }{</d>" in out[0], out[0]
    for mode, first in (("i2va", "{"), ("l2va", "}")):
        assert with_cfg(odd, lambda: run(v2(mode)))[0].split("\n")[0] == first
    # wording 1 still uses str.format, as before
    try:
        with_cfg(odd, lambda: run(state()))
    except (ValueError, KeyError, IndexError):
        pass
    else:
        raise AssertionError("wording 1 should still raise on a broken template")


def test_v2_bad_speaker_is_left_out():
    """The old speaker field of a wording-2 state is upgraded to the line's "who" (h3_ui.upgrade_vals): a value the
    editor never wrote becomes no speaker, and the line is left out."""
    ok = run(v2())[0]
    assert "The woman (S1) says: <d>[English] Over here.</d>" in ok, ok
    note = "Shot 1, line 1 has no speaker, so it is left out."
    for value in ("S9", "banana", "S1,banana", "S0", "S1,S1", " S1", "", None, 7, "(none)"):
        out = run(v2(s1_spk=value))
        assert "<d>" not in out[0] and "says" not in out[0] and "Over here" not in out[0], (value, out[0])
        assert "- " + note in out[6].split("\n"), (value, out[6])
        assert out[6].count("left out") == 1, (value, out[6])
        # it blocks in strict mode, and never raises with checks off
        try:
            Node().run(json.dumps(v2(s1_spk=value)), 3, core.PICK_MODES[0], core.CHECKS[1])
        except ValueError as e:
            assert note in str(e), (value, str(e))
        else:
            raise AssertionError(f"strict should stop on speaker {value!r}")
        off = Node().run(json.dumps(v2(s1_spk=value)), 3, core.PICK_MODES[0], core.CHECKS[2])
        assert "<d>" not in off[0] and off[6] == "(checks off)", (value, off)
    # no line: nothing is left out, so nothing to say
    assert "left out" not in run(v2(s1_spk="banana", s1_line=""))[6]
    # the values the editor did write still work; the number printed is the order of speaking, not the slot
    man = next(o for o in core.flat(core.cfg()["subjects"]["identity"]) if o.endswith(core.SEP + "man"))
    for value, want in (("S1", "The woman (S1) says: "), ("S2", "The man (S1) says: "), ("S1,S2", "The woman and the man (S1,S2) say together, ")):
        out = run(v2(s1_spk=value, subj2_identity=man))
        assert want + "<d>[English] Over here.</d>" in out[0], (value, out[0])
        assert "left out" not in out[6]
    # a slot with no identity
    out = run(v2(s1_spk="S3"))
    assert "<d>" not in out[0] and "- Shot 1, line 1: its speaker has no identity, so it is left out." in out[6].split("\n"), out
    # wording 1 keeps today's behaviour (the baseline pins it)
    for value in ("", "banana"):
        try:
            run(state(vals=dict(state()["vals"], s1_spk=value)))
        except ValueError:
            pass
        else:
            raise AssertionError("wording 1 should still raise on speaker " + repr(value))


# ---- wording 2: "(as in the picture)" and on-screen text ----
AS_PIC = "(as in the picture)"
WALK = next(o for o in core.flat(core.cfg()["subjects"]["action"]) if o.endswith("walks slowly forward"))
SURFACES = ["a sign", "a neon sign", "a banner", "a label", "a poster", "a subtitle", "a phone screen", "a chalkboard"]


def desc_of(out):
    if "\ndetailed_description:\n" in out[0]:  # wording-2 Full reference: the label on its own line, then a line per shot
        return out[0].split("\ndetailed_description:\n")[1].split("\n\n")[0]
    return next(b for b in out[0].replace("\n\n", "\n").split("\n") if "description: " in b).split("description: ", 1)[1]


def pic(mode="i2va", shots=1, **vals):
    s = v2(mode, s1_subj1_action=WALK, s2_subj1_action=WALK, s1_spk="", s1_line="", **vals)
    s["ui"]["shots"] = shots
    s["vary"] = []
    return s


def test_as_pic_adds_no_scene():
    assert core.AS_PIC == AS_PIC
    out = run(pic(s1_style=AS_PIC, s1_composition=AS_PIC, s1_setting=AS_PIC))
    assert desc_of(out) == "[Shot 1] The woman shown in <Picture 1> walks slowly forward.", out[0]  # the plan's example
    assert "as in the picture" not in out[0] and "as in the picture" not in out[6], out
    # each field on its own: only that one goes quiet
    c = core.cfg()["fields"]
    style, comp, place = (core.cap(c[k][0]) for k in ("style", "composition", "setting"))
    full = desc_of(run(pic()))
    assert full == f"[Shot 1] {style}. {comp}: {c['setting'][0]}. The woman shown in <Picture 1> walks slowly forward.", full
    assert desc_of(run(pic(s1_style=AS_PIC))) == full.replace(style + ". ", "")
    assert desc_of(run(pic(s1_composition=AS_PIC))) == f"[Shot 1] {style}. {place}. The woman shown in <Picture 1> walks slowly forward."
    assert desc_of(run(pic(s1_setting=AS_PIC))) == f"[Shot 1] {style}. {comp}. The woman shown in <Picture 1> walks slowly forward."
    # the other conditions stay
    out = run(pic(s1_style=AS_PIC, s1_composition=AS_PIC, s1_setting=AS_PIC, s1_time_of_day="at dusk"))
    assert desc_of(out) == "[Shot 1] At dusk. The woman shown in <Picture 1> walks slowly forward.", out[0]
    # a later shot, and every image mode
    for mode in ("i2va", "fl2va", "l2va"):
        out = run(pic(mode, 2, s1_style=AS_PIC, s1_composition=AS_PIC, s1_setting=AS_PIC, s2_composition=AS_PIC, s2_setting=AS_PIC))
        d = desc_of(out)
        assert d.startswith("[Shot 1] The woman shown in <Picture 1> walks slowly forward. [Shot 2] At 00:04.000, the camera "
                            "cuts to a new view. The woman walks slowly forward."), (mode, d)
        assert "as in the picture" not in out[0] + out[6], (mode, out)
    # strict mode has nothing to stop on
    Node().run(json.dumps(pic(s1_style=AS_PIC, s1_composition=AS_PIC, s1_setting=AS_PIC)), 3, core.PICK_MODES[0], core.CHECKS[1])


def test_framing_ends_with_a_full_stop_when_nothing_follows():
    """A framing is followed by a colon when the place and the conditions follow it, and ends with a full stop when nothing
    does (the place left to the picture, no conditions): "Close-up. The woman ...", never "Close-up: The woman ..."."""
    bare = dict(s1_style=AS_PIC, s1_setting=AS_PIC, s1_composition="close-up", s2_setting=AS_PIC, s2_composition="close-up")
    for mode in ("i2va", "fl2va", "l2va"):
        d = desc_of(run(pic(mode, 2, **bare)))
        assert d.startswith("[Shot 1] Close-up. The woman shown in <Picture 1> walks slowly forward."), (mode, d)
        assert "[Shot 2] At 00:04.000, the camera cuts to a close-up. The woman walks slowly forward." in d, (mode, d)
        assert ": The" not in d, (mode, d)
        d = desc_of(run(pic(mode, 2, **dict(bare, s1_time_of_day="at dusk", s2_composition=AS_PIC))))  # something follows: the colon stays
        assert d.startswith("[Shot 1] Close-up: at dusk. The woman") and "cuts to a new view. The woman" in d, (mode, d)
    # the embedding goes first; a style still ends with its own full stop
    d = desc_of(run(pic(**dict(bare, s1_style="anime", style_embedding="grain"))))
    assert d.startswith("[Shot 1] embedding:grain Anime. Close-up. The woman"), d
    # nobody in the shot and nothing after the framing: one space before the camera sentence
    d = desc_of(run(pic(**dict(bare, s1_subj1_here=False, s1_motion="static shot"))))
    assert d.startswith("[Shot 1] Close-up. The camera ") and "  " not in d, d
    # Full reference and text to video, where no place is left to a picture: an empty place reads the same
    for mode in ("t2va", "ref2va"):
        d = desc_of(run(pic(mode, 1, s1_style="", s1_setting="", s1_composition="close-up")))
        assert re.search(r"\[Shot 1\] Close-up\. (A woman|<Subject 1>, the woman,) walks slowly forward\.", d), (mode, d)
    # wording 1 keeps its colon
    s = pic(s1_setting="", s1_composition="close-up", s1_style="")
    del s["wording"]
    assert "Close-up: The woman" in run(s)[0], run(s)[0]


def test_as_pic_in_text_mode_warns():
    for mode in ("t2va", "ref2va"):
        s = pic(mode, 2, s1_style=AS_PIC, s1_composition=AS_PIC, s1_setting=AS_PIC, s2_setting=AS_PIC, s3_setting=AS_PIC)
        out = run(s)
        assert "as in the picture" not in out[0], (mode, out[0])  # still no text, the summary line included
        want = [f'- Shot 1 style is "{AS_PIC}", but {mode} has no input picture. Pick a value.',
                f'- Shot 1 composition is "{AS_PIC}", but {mode} has no input picture. Pick a value.',
                f'- Shot 1 setting is "{AS_PIC}", but {mode} has no input picture. Pick a value.',
                f'- Shot 2 setting is "{AS_PIC}", but {mode} has no input picture. Pick a value.']
        assert [n for n in out[6].split("\n") if "as in the picture" in n] == want, (mode, out[6])  # shot 3 is not in use
        try:
            Node().run(json.dumps(s), 3, core.PICK_MODES[0], core.CHECKS[1])
        except ValueError as e:
            assert want[0][2:] in str(e), str(e)
        else:
            raise AssertionError("strict should stop: the field needs a value")
        off = Node().run(json.dumps(s), 3, core.PICK_MODES[0], core.CHECKS[2])
        assert off[0] == out[0] and off[6] == "(checks off)"
    d = desc_of(run(pic("t2va", s1_style=AS_PIC, s1_composition=AS_PIC, s1_setting=AS_PIC)))
    assert d.startswith("[Shot 1] A woman walks slowly forward."), d


def test_as_pic_time_atmosphere_and_lighting():
    """A picture mode also leaves the time of day, the atmosphere and the lighting to the picture: set to "(as in the picture)"
    they add no text, as the place does; without an input picture they need a value, with the same note."""
    full = dict(s1_style=AS_PIC, s1_composition=AS_PIC, s1_setting=AS_PIC, s1_weather="in light rain")
    pics = dict(s1_time_of_day=AS_PIC, s1_atmosphere=AS_PIC, s1_lighting=AS_PIC, s2_time_of_day=AS_PIC, s2_atmosphere=AS_PIC, s2_lighting=AS_PIC)
    for mode in ("i2va", "fl2va", "l2va"):
        out = run(pic(mode, 2, **full, **pics))
        d = desc_of(out)
        assert d.startswith("[Shot 1] In light rain. The woman shown in <Picture 1> walks slowly forward."), (mode, d)
        assert "as in the picture" not in out[0] + out[6], (mode, out)
    # each on its own, beside real values of the others
    vals = dict(full, s1_time_of_day="at dusk", s1_atmosphere="with drifting steam", s1_lighting="lit by neon signs")
    assert desc_of(run(pic(**vals))).startswith("[Shot 1] At dusk, in light rain, with drifting steam, lit by neon signs. The woman")
    for k, x in (("time_of_day", "at dusk, "), ("atmosphere", "with drifting steam, "), ("lighting", ", lit by neon signs")):
        d = desc_of(run(pic(**dict(vals, **{"s1_" + k: AS_PIC}))))
        assert x not in d and "as in the picture" not in d and d.startswith("[Shot 1] "), (k, d)
    # no input picture: a note for each, in the order the scene is written, and still no text
    for mode in ("t2va", "ref2va"):
        out = run(pic(mode, 2, **pics))
        assert "as in the picture" not in out[0], (mode, out[0])
        want = [f'- Shot {i} {k} is "{AS_PIC}", but {mode} has no input picture. Pick a value.' for i in (1, 2) for k in ("time of day", "atmosphere", "lighting")]
        assert [n for n in out[6].split("\n") if "as in the picture" in n] == want, (mode, out[6])
    # Full reference: the summary says no time of day either
    out = run(pic("ref2va", 1, s1_time_of_day=AS_PIC, s1_setting="in a cozy cafe"))
    assert "The target video shows <Subject 1> in a cozy cafe. It runs" in out[0], out[0]


def test_as_pic_is_never_drawn():
    """Random and step-through runs pick from the options file only; a file that lists the literal as a real option
    does not change that under wording 2."""
    def lit(c):
        c["fields"]["setting"] = {AS_PIC: 1000.0, "in a cozy cafe": 1.0, "on a quiet beach": 1.0}
        c["fields"]["composition"] = [AS_PIC]
    s = pic(s1_setting=AS_PIC, s1_composition=AS_PIC)
    s["vary"] = ["s1_setting", "s1_composition"]
    seen = set()
    for seed in range(40):
        out = with_cfg(lit, lambda: Node().run(json.dumps(s), seed, core.PICK_MODES[0], core.CHECKS[0]))
        assert "as in the picture" not in out[0] + out[3], (seed, out)
        seen.add(next(p for p in out[3].split("\n") if p.startswith("s1_setting")))
    assert seen == {"s1_setting = in a cozy cafe", "s1_setting = on a quiet beach"}, seen
    for seed in range(4):
        out = with_cfg(lit, lambda: Node().run(json.dumps(s), seed, core.PICK_MODES[1], core.CHECKS[0]))
        assert out[3].split("\n")[0].endswith("of 2") or "of 2 " in out[3].split("\n")[0], out[3]
        assert "as in the picture" not in out[0] + out[3], (seed, out)
    # with the real options file the value is simply never among the picks
    for seed in range(40):
        out = Node().run(json.dumps(s), seed, core.PICK_MODES[0], core.CHECKS[0])
        assert "as in the picture" not in out[0] + out[3], (seed, out)


def test_as_pic_literal_stays_in_the_earlier_pools():
    """Wording 1 and the classic node draw from the options file exactly as before: a file that lists the literal
    "(as in the picture)" as a real option still has it in the pool, and in the step-through count."""
    def lit(c):
        c["fields"]["setting"] = {AS_PIC: 1000.0, "in a cozy cafe": 1.0, "on a quiet beach": 1.0}
    old = pic(s1_setting=AS_PIC)
    del old["wording"]
    old["vary"] = ["s1_setting"]
    kw, _ = ui.classic_defaults()
    for k in ("mode", "length_frames", "shot_count"):
        kw.pop(k)
    kw["s1_setting"] = core.RANDOM
    classic = lambda seed, pm: core.H3PromptBuilder().build("i2va", next(iter(core.LENGTHS)), 1, **dict(kw, seed=seed, pick_mode=pm))
    editor = lambda seed, pm: Node().run(json.dumps(old), seed, pm, core.CHECKS[0])
    for fn in (editor, classic):
        seen = {with_cfg(lit, lambda: fn(seed, core.PICK_MODES[0]))[3] for seed in range(12)}
        assert "s1_setting = " + AS_PIC in seen, seen  # weight 1000 of 1002
        steps = [with_cfg(lit, lambda: fn(seed, core.PICK_MODES[1])) for seed in range(3)]
        assert [o[3].split("\n")[0] for o in steps] == ["combination %d of 3" % n for n in (1, 2, 3)], steps[0][3]
        assert steps[0][3].split("\n")[1] == "s1_setting = " + AS_PIC and AS_PIC in steps[0][0], steps[0]


def test_onscreen_text_sentence():
    assert core.cfg()["onscreen_text"] == SURFACES
    out = run(pic(s1_ost="OPEN", s1_ost_on="a neon sign", s1_motion="push in"))
    d = desc_of(out)
    assert 'walks slowly forward. A neon sign reading "OPEN" is clearly visible. The camera pushes in.' in d, d  # before the camera
    assert "on-screen" not in out[6], out[6]
    # no surface saved: the first entry of the list; an older options file without the list: "a sign"
    assert 'A sign reading "OPEN" is clearly visible.' in desc_of(run(pic(s1_ost="OPEN")))
    assert 'A sign reading "OPEN" is clearly visible.' in desc_of(run(pic(s1_ost="OPEN", s1_ost_on="")))
    for change in (lambda c: c.pop("onscreen_text"), lambda c: c.update(onscreen_text=[]), lambda c: c.update(onscreen_text="x")):
        assert 'A sign reading "OPEN" is clearly visible.' in desc_of(with_cfg(change, lambda: run(pic(s1_ost="OPEN"))))
    out = with_cfg(lambda c: c.update(onscreen_text=["a mug", "a sign"]), lambda: run(pic(s1_ost="OPEN")))
    assert 'A mug reading "OPEN" is clearly visible.' in desc_of(out)
    # nothing typed (white space by the shared set), or not text at all: no sentence
    for blank in ("", "  ", "﻿", "\x85\x1c", None, 5, ["OPEN"]):
        out = run(pic(s1_ost=blank, s1_ost_on="a banner"))
        assert "reading" not in out[0] and "clearly visible" not in out[0], (blank, out[0])
    assert 'reading "OPEN" is' in desc_of(run(pic(s1_ost="﻿ OPEN\x85")))
    assert 'A sign reading "OPEN" is' in desc_of(run(pic(s1_ost="OPEN", s1_ost_on=7)))
    # a line break cannot be typed into the editor's one-line box, so one in a hand-edited state is dropped the same way
    assert 'A sign reading "ab" is clearly visible.' in desc_of(run(pic(s1_ost="a\nb")))
    assert 'A sign reading "OPEN NOW" is clearly visible.' in desc_of(run(pic(s1_ost="\r\nOP\rEN N\r\nOW\n")))
    assert "reading" not in run(pic(s1_ost="\n\r\n"))[0]
    s = pic(s1_l1_who="1", s1_l1_text="Hi.", s1_l1_lang="Eng\nlish")
    assert "<d>[English] Hi.</d>" in run(s)[0], run(s)[0]
    assert "<d>[English] Hi.</d>" in run(dict(s, vals=dict(s["vals"], s1_l1_lang="\r\n")))[0]
    # verbatim: no negative-phrasing warning, "$" and braces stay as typed
    out = run(pic(s1_ost="NO ENTRY without {line} $& $1"))
    assert 'A sign reading "NO ENTRY without {line} $& $1" is clearly visible.' in desc_of(out), out[0]
    assert "negative prompt" not in out[6], out[6]
    # per shot, after the frame-anchor sentence, in every mode
    out = run(pic("ref2va", 2, s2_ost="EXIT", s2_ost_on="a banner", s2_anchor="Picture 1", pic1_role="frame anchor", s2_motion="pan left"))
    d = desc_of(out)
    assert 'The shot begins from <Picture 1>. A banner reading "EXIT" is clearly visible. The camera pans left.' in d, d
    assert d.count("clearly visible") == 1 and d.index("[Shot 2]") < d.index("A banner reading")
    for mode in ("t2va", "fl2va", "l2va"):
        assert 'A sign reading "OPEN" is clearly visible.' in desc_of(run(pic(mode, s1_ost="OPEN"))), mode
    # a shot that is not in use writes nothing; wording 1 does not know the field
    assert "EXIT" not in run(pic(s2_ost="EXIT"))[0]
    old = pic(s1_ost="OPEN")
    del old["wording"]
    assert "OPEN" not in run(old)[0]


def test_onscreen_text_quotes_are_replaced():
    inner = "Shot 1 on-screen text: changed the quotation marks inside it to ' (the sentence wraps the text in its own)."
    outer = "Shot 1 on-screen text: removed the quotation marks around it (the sentence adds its own)."
    out = run(pic(s1_ost='Say "cheese" now', s1_ost_on="a poster"))
    assert "A poster reading \"Say 'cheese' now\" is clearly visible." in desc_of(out), out[0]
    assert "- " + inner in out[6].split("\n") and outer not in out[6], out[6]
    out = run(pic(s1_ost="Say “cheese” now"))
    assert "reading \"Say 'cheese' now\" is" in desc_of(out) and inner in out[6], out
    # quotation marks around the whole text are simply taken off
    for typed in ('"OPEN"', "“OPEN”", ' " OPEN " '):
        out = run(pic(s1_ost=typed))
        assert 'A sign reading "OPEN" is clearly visible.' in desc_of(out), (typed, out[0])
        assert "- " + outer in out[6].split("\n") and inner not in out[6], (typed, out[6])
    out = run(pic(s1_ost='"A "B" C"'))
    assert "reading \"A 'B' C\" is" in desc_of(out) and inner in out[6] and outer in out[6], out
    assert "reading" not in run(pic(s1_ost='""'))[0]
    # both are tidying, not problems: strict mode goes on; with checks off the text is made safe all the same
    s = pic(s1_ost='Say "cheese" now')
    assert Node().run(json.dumps(s), 3, core.PICK_MODES[0], core.CHECKS[1])[0] == run(s)[0]
    off = Node().run(json.dumps(s), 3, core.PICK_MODES[0], core.CHECKS[2])
    assert off[0] == run(s)[0] and off[6] == "(checks off)"
    # an apostrophe is left alone
    out = run(pic(s1_ost="JOE'S"))
    assert 'reading "JOE\'S" is' in desc_of(out) and "on-screen" not in out[6], out


def test_quoted_speech_warning_points_to_onscreen_text():
    new = ('Shot 1 extra text looks like dialogue in quotation marks. Put a spoken line in the shot\'s dialogue lines so it '
           "goes in <d> tags, and text that is seen in the picture in the shot's on-screen text box.")
    old = ("Shot 1 extra text looks like dialogue in quotation marks. Put spoken lines in a dialogue line so they go in <d> "
           "tags; quotation marks are for on-screen text.")
    s = pic(s1_extra='The sign says "OPEN" above the door.')
    out = run(s)
    assert "- " + new in out[6].split("\n") and old not in out[6], out[6]
    out = run(pic(exsnd='A voice shouts "hey" twice.'))
    assert "- Extra soundscape looks like dialogue in quotation marks. Put a spoken line in the shot's dialogue lines" in out[6], out[6]
    del s["wording"]
    out = run(s)
    assert "- " + old in out[6].split("\n") and new not in out[6], out[6]  # wording 1 keeps its sentence


def test_build_reads_wording():
    kw, _ = ui.classic_defaults()
    for k in ("mode", "length_frames", "shot_count"):
        kw.pop(k)
    base = core.H3PromptBuilder().build("t2va", "124 (~5.17s)", 1, **kw)
    new = core.H3PromptBuilder().build("t2va", "124 (~5.17s)", 1, wording=2, **kw)
    assert new != base and new[0].replace("\n\n", "\n") == base[0] and new[1:] == base[1:]  # t2va: only the blank lines
    for value in (1, 2, "2", 3, "x", None, 0, 2.0, [], float("nan"), float("inf")):
        want = new if core.wording_of(value) >= 2 else base  # (no cast set: wording 3 writes what wording 2 does)
        assert core.H3PromptBuilder().build("t2va", "124 (~5.17s)", 1, wording=value, **kw) == want, value
    assert [core.wording_of(x) for x in (1, 2, "2", 3, "x", None, 0, 2.0, 1.9, [], True, 2.9, "3", 4, float("inf"))] == \
        [1, 2, 2, 3, 1, 1, 1, 2, 1, 1, 1, 2, 3, 4, 4]


def test_vals_cannot_set_wording():
    # every key in vals reaches build, so a field that happened to be called "wording" must not switch the version
    s = state()
    s["vals"]["wording"] = 2
    assert sent_wording(s)[0] in (ABSENT, 1)


def test_classic_has_no_wording_input():
    it = core.H3PromptBuilder.INPUT_TYPES()
    assert "wording" not in it["required"] and "wording" not in it["optional"]
    assert not any("wording" in k for k in list(it["required"]) + list(it["optional"]))
    eit = Node.INPUT_TYPES()
    assert "wording" not in eit["required"] and "wording" not in eit.get("optional", {})


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
