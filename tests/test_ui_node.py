"""H3PromptBuilderUI: builder_state JSON -> the classic build. Runs without ComfyUI:  python tests/test_ui_node.py"""
import importlib
import json

from _load import load_core, load_package, PKG

core = load_core()
load_package()
ui = importlib.import_module(PKG + ".h3_ui")
Node = ui.H3PromptBuilderUI


def run(state, seed=0, pick_mode=None, check_level=None):
    text = state if isinstance(state, str) else json.dumps(state)
    return Node().run(text, seed, pick_mode or core.PICK_MODES[0], check_level or core.CHECKS[0])


def st(vals=None, ui_=None, vary=None, **extra):
    s = {"v": 1, "ui": {"mode": "t2va", "len": 124, "lenMode": "preset", "shots": 1, **(ui_ or {})},
         "vals": vals or {}, "vary": vary or []}
    s.update(extra)
    return s


WOMAN = next(o for o in core.flat(core.cfg()["subjects"]["identity"]) if o.endswith("woman"))


def test_empty_state_runs_with_defaults():
    out = run("{}")
    assert out[0].startswith("integrated_multimodal_description: [Shot 1]"), out[0]
    assert "Open the editor to set things up." in out[6], out[6]


def test_ids_are_mapped():
    out = run(st({"subj1_identity": WOMAN, "s1_spk": "S1", "s1_line": "Hi", "s1_lang": "English",
                  "emb": "film_grain", "aspect": "custom", "cw": "1350", "ch": "770"}))
    assert "The woman (S1) says: <d>[English] Hi.</d>" in out[0], out[0]  # MiniMax base dialogue format
    assert "[Shot 1] embedding:film_grain" in out[0], out[0]
    assert (out[4], out[5]) == (1344, 768)


def test_custom_length_from_ui():
    out = run(st({"customLen": "200"}, {"lenMode": "custom", "len": 209}))
    assert out[1] == 209


def test_vary_makes_fields_random():
    weathers = {run(st({}, vary=["s1_weather"]), seed=s)[3] for s in range(40)}
    assert len(weathers) > 1, weathers
    fixed = {run(st({"s1_weather": "in thick fog"}), seed=s)[0] for s in range(10)}
    assert len(fixed) == 1


def test_vary_with_step_through():
    picks = run(st({}, vary=["s1_weather", "mus_tempo"]), pick_mode=core.PICK_MODES[1])[3]
    assert picks.split("\n")[0].endswith("of 32"), picks


def test_stale_option_values_pass_through():
    assert "in acid rain" in run(st({"s1_weather": "in acid rain"}))[0]


def test_bad_json_has_clear_error():
    try:
        run("{oops")
    except ValueError as e:
        assert str(e) == "builder_state isn't valid JSON — open the editor and press Save", str(e)
    else:
        raise AssertionError("expected ValueError")


def test_ui_fields_are_ignored():
    base = st({"subj1_identity": WOMAN})
    noisy = dict(base, summary="x", preview="y", warnings=3, locks=["s1_weather"], foo=1)
    del noisy["v"]
    assert run(base)[:6] == run(noisy)[:6]


def test_empty_numbers_fall_back():
    # the builder treats an emptied box as its default; the node must too, not crash at queue time
    out = run(st({"aspect": "custom", "cw": "", "ch": "", "customLen": "", "s2_cut": "", "s3_cut": "abc"},
                 {"lenMode": "custom", "len": 124}))
    assert (out[4], out[5], out[1]) == (1344, 768, 124), out[1:6]


def test_empty_cut_in_a_used_shot_gives_the_cut_error():
    try:
        run(st({"s2_cut": ""}, {"shots": 2}))
    except ValueError as e:
        assert "Shot 2: cut time" in str(e), str(e)
    else:
        raise AssertionError("expected the cut-time error")


def test_wrong_shapes_have_clear_error():
    for bad in ({"vals": [1]}, {"ui": [1]}, {"vals": "x"}):
        try:
            run(bad)
        except ValueError as e:
            assert str(e) == ui.BAD_SHAPE, str(e)
        else:
            raise AssertionError(f"expected ValueError for {bad}")


def test_bad_ui_numbers_and_mode_fall_back():
    out = run(st({"subj1_identity": WOMAN}, {"shots": "two", "len": "abc", "mode": "zzz"}))
    assert out[1] == 124 and out[0].startswith("integrated_multimodal_description: [Shot 1]"), out[:2]


def test_reserved_keys_and_bad_vary_are_ignored():
    base = run(st({"subj1_identity": WOMAN}))
    noisy = run(dict(st({"subj1_identity": WOMAN, "mode": "ref2va", "seed": 5, "shot_count": 9, "length_frames": 1,
                         "pick_mode": "x", "random_scope": "x", "check_level": "x"}), vary="abc"))
    assert noisy[:6] == base[:6]


def test_own_is_ignored():
    """The editor's list of fields set by hand ("own") and its camera chips are the editor's business: the node reads
    the concrete values only, whatever those keys hold."""
    vals = {"subj1_identity": WOMAN, "s1_motion": "push in", "s1_amp": "small", "s1_speed": "slow", "s2_composition": "close-up"}
    for wording in (2, None):
        extra = {} if wording is None else {"wording": wording}
        base = run(st(vals, {"shots": 2}, vary=["s1_weather"], **extra), seed=3)
        assert "The camera slowly pushes in by a small amount." in base[0] and "cuts to a close-up" in base[0], base[0]
        for own in (["s1_motion", "s2_composition"], ["s1_weather", "s1_lighting", "subj1_attire", "nope", 7, None], "s1_weather", {"s1_weather": 1}, 5, None):
            for chips in ({}, {"mount": "drone", "coverage": "stay wide", "tempo": "chaotic"}, {"mount": 5, "coverage": None, "tempo": ["x"]}):
                out = run(st({**vals, **chips}, {"shots": 2}, vary=["s1_weather"], own=own, **extra), seed=3)
                assert out == base, (wording, own, chips, out[0], out[3], out[6])
        assert "s1_weather" in base[3] and "s1_lighting" not in base[3], base[3]  # "own" marks nothing to vary
    # the chips never reach the classic build as inputs
    assert [ui.map_id(k) for k in ("mount", "coverage", "tempo", "mus_tempo")] == [None, None, None, "mus_tempo"]
    kw = ui.state_to_kwargs(st({**vals, "mount": "drone", "coverage": "stay wide", "tempo": "chaotic"}, own=["s1_motion"]), core.cfg(), 2)[3]
    assert not {"mount", "coverage", "tempo", "own"} & set(kw), sorted(kw)


def test_cleared_subject_stays_off_even_if_marked_to_vary():
    """Audit finding 2: Clear emptied a subject but left its vary marks, and the node drew a new one
    ("A steam train is present in the scene.") while the editor showed nobody there."""
    marks = ["subj2_identity", "subj2_appearance", "subj2_attire", "subj2_state", "subj2_prop", "s1_subj2_action"]
    for wording in (2, None):
        extra = {} if wording is None else {"wording": wording}
        cleared = st({"subj1_identity": WOMAN, "subj2_identity": ""}, vary=marks, **extra)
        plain = run(st({"subj1_identity": WOMAN, "subj2_identity": ""}, **extra))
        for pick in core.PICK_MODES:
            for seed in range(12):
                out = run(cleared, seed=seed, pick_mode=pick)
                assert out[0] == plain[0], (wording, pick, seed, out[0])



def test_a_damaged_state_stops_with_words_not_a_python_error():
    """Values of a kind the editor never writes (a hand edit, a cut-off file): every one ends in a ValueError that says
    what to do, whatever the wording."""
    cases = [({"subj1_identity": 5}, {}), ({"s1_style": ["x"]}, {}), ({"s1_extra": 7}, {}), ({"s1_motion": "sideways"}, {}),
             ({"subj1_identity": WOMAN, "subj1_source": "Picture x"}, {"mode": "i2va"}), ({"emb": 3}, {}), ({"self": 1}, {}),
             ({"subj1_identity": WOMAN, "subj1_source": "Picture x"}, {"mode": "ref2va"}), ({"s1_anchor": "Picture x"}, {"mode": "ref2va"}),
             ({"customLen": 1e999}, {"lenMode": "custom"}), ({}, {"shots": 1e999}), ({"cw": "1e999", "aspect": "custom"}, {})]
    for wording in (None, 2, 3):
        for vals, ui_ in cases:
            s = st(vals, ui_, **({} if wording is None else {"wording": wording}))
            try:
                run(json.dumps(s).replace("Infinity", "1e999"))
            except ValueError as e:
                assert str(e).startswith(ui.BAD_SHAPE) or "self" in vals, (wording, vals, str(e))
            except Exception as e:  # noqa: BLE001
                raise AssertionError(f"{type(e).__name__} for {vals} {ui_} (wording {wording}): {e}")


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
