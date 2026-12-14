"""The wording-version setting: a state without it (or below 2) means today's text; the classic node never has it.
Runs without ComfyUI:  python tests/test_wording.py"""
import importlib
import json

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
    for value in ("2", 2, 2.0, 3, 7.5):
        sent, out = sent_wording(state(wording=value))
        assert sent == 2 and type(sent) is int, (value, sent)
        assert (NEWER in out[6]) == (float(value) > 2), (value, out[6])
    for value in ("x", 0, None, 1, 1.9, "", [2], {"a": 2}, True, -3, "NaN"):
        sent, out = sent_wording(state(wording=value))
        assert sent in (ABSENT, 1), (value, sent)
        assert NEWER not in out[6], (value, out[6])
    # the note sits with the node's own notes, above the checker's lines
    out = run(state(wording=3))
    assert out[6].split("\n")[0] == "- " + NEWER, out[6]
    assert run(state(wording=3))[:6] == run(state(wording=2))[:6]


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
    # Full reference is not a base mode: its layout is unchanged in this task
    assert run(v2("ref2va")) == run(dict(v2("ref2va"), wording=1))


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
    ok = run(v2())[0]
    assert "The woman (S1) says: <d>[English] Over here.</d>" in ok, ok
    for value, note in (("S9", 'Shot 1: the speaker "S9" isn\'t one this editor writes, so the line is left out.'),
                        ("banana", 'Shot 1: the speaker "banana" isn\'t one this editor writes, so the line is left out.'),
                        ("S1,banana", 'Shot 1: the speaker "S1,banana" isn\'t one this editor writes, so the line is left out.'),
                        ("S0", 'Shot 1: the speaker "S0" isn\'t one this editor writes, so the line is left out.'),
                        ("S1,S1", 'Shot 1: the speaker "S1,S1" isn\'t one this editor writes, so the line is left out.'),
                        (" S1", 'Shot 1: the speaker " S1" isn\'t one this editor writes, so the line is left out.'),
                        ("", "Shot 1 has a spoken line but no speaker, so the line is left out."),
                        (None, "Shot 1 has a spoken line but no speaker, so the line is left out."),
                        (7, "Shot 1 has a spoken line but no speaker, so the line is left out."),
                        ("(none)", "Shot 1 has a spoken line but no speaker, so the line is left out.")):
        out = run(v2(s1_spk=value))
        assert "<d>" not in out[0] and "says" not in out[0] and "Over here" not in out[0], (value, out[0])
        assert "- " + note in out[6].split("\n"), (value, out[6])
        assert out[6].count("left out") == 1, (value, out[6])
        # it blocks in strict mode like the other left-out line, and never raises with checks off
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
    # the values the editor does write still work
    for value in ("S1", "S2", "S3", "S1,S2", "S2,S3"):
        out = run(v2(s1_spk=value))
        assert f"({value}) " in out[0] and "<d>[English] Over here.</d>" in out[0], (value, out[0])
        assert "isn't one this editor writes" not in out[6]
    # wording 1 keeps today's behaviour (the baseline pins it)
    for value in ("", "banana"):
        try:
            run(state(vals=dict(state()["vals"], s1_spk=value)))
        except ValueError:
            pass
        else:
            raise AssertionError("wording 1 should still raise on speaker " + repr(value))


def test_build_reads_wording():
    kw, _ = ui.classic_defaults()
    for k in ("mode", "length_frames", "shot_count"):
        kw.pop(k)
    base = core.H3PromptBuilder().build("t2va", "124 (~5.17s)", 1, **kw)
    new = core.H3PromptBuilder().build("t2va", "124 (~5.17s)", 1, wording=2, **kw)
    assert new != base and new[0].replace("\n\n", "\n") == base[0] and new[1:] == base[1:]  # t2va: only the blank lines
    for value in (1, 2, "2", 3, "x", None, 0, 2.0, [], float("nan"), float("inf")):
        want = new if core.wording_of(value) == 2 else base
        assert core.H3PromptBuilder().build("t2va", "124 (~5.17s)", 1, wording=value, **kw) == want, value
    assert [core.wording_of(x) for x in (1, 2, "2", 3, "x", None, 0, 2.0, 1.9, [], True)] == [1, 2, 2, 2, 1, 1, 1, 2, 1, 1, 1]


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
