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


def test_wording_2_changes_no_text_yet():
    # Task 1 only carries the setting; later tasks put the new rules behind it and replace this test.
    assert run(state(wording=2)) == run(state())


def test_build_reads_wording():
    kw, _ = ui.classic_defaults()
    for k in ("mode", "length_frames", "shot_count"):
        kw.pop(k)
    base = core.H3PromptBuilder().build("t2va", "124 (~5.17s)", 1, **kw)
    for value in (1, 2, "2", 3, "x", None, 0, 2.0, [], float("nan"), float("inf")):
        assert core.wording_of(value) in (1, 2)
        assert core.H3PromptBuilder().build("t2va", "124 (~5.17s)", 1, wording=value, **kw) == base, value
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
