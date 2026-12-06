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
    assert "(S1) says <d>[English] Hi.</d>" in out[0], out[0]
    assert "[Shot 1] embedding:film_grain" in out[0], out[0]
    assert (out[4], out[5]) == (1344, 768)


def test_custom_length_from_ui():
    out = run(st({"customLen": "200"}, {"lenMode": "custom", "len": 192}))
    assert out[1] == 192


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


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
