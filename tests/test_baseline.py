"""Old setups keep today's text. Replays every input recorded in tests/data/baseline_redesign.json (written by
tools/record_baseline.py from the code before the redesign) and compares the full outputs.
Runs without ComfyUI:  python tests/test_baseline.py"""
import importlib
import json
import os

from _load import load_core, load_package, PKG

core = load_core()
load_package()
ui = importlib.import_module(PKG + ".h3_ui")
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "data", "baseline_redesign.json"), encoding="utf-8") as f:
    BASE = json.load(f)
MIN = {"ui_cases": 200, "editor_cases": 60, "classic_cases": 120}


def out_of(fn):
    try:
        return list(fn())
    except Exception as e:
        return {"error": str(e), "type": type(e).__name__}


def run_ui(case):
    """The editor node's first seven outputs, as recorded. Its eighth (ref_image_size, added by the redesign's Task 6)
    is not in the recording: for these states, all saved with the earlier wording, it is always the H3 node's default."""
    def go():
        out = ui.H3PromptBuilderUI().run(json.dumps(case["state"]), case["seed"], case["pick_mode"],
                                         case["check_level"], length=case["length"])
        assert len(out) == 8 and out[7] == "match", out[7:]
        return out[:7]
    return out_of(go)


def run_classic(case):
    return out_of(lambda: core.H3PromptBuilder().build(case["mode"], case["length_frames"], case["shot_count"],
                                                       **case["kw"]))


def compare(key, run):
    cases = BASE[key]
    assert len(cases) >= MIN[key], (key, len(cases))
    bad = []
    for k, case in enumerate(cases):
        got = run(case)
        if got != case["out"]:
            bad.append(k)
            if len(bad) == 1:
                want = case["out"]
                if isinstance(got, list) and isinstance(want, list):
                    part = next(i for i in range(len(want)) if got[i] != want[i])
                    print(f"{key}[{k}] output {part} differs:\n  was: {want[part]!r}\n  now: {got[part]!r}")
                else:
                    print(f"{key}[{k}] differs:\n  was: {want!r}\n  now: {got!r}")
    assert not bad, f"{key}: {len(bad)} of {len(cases)} recorded cases changed (first: {bad[:10]})"


def test_ui_cases_unchanged():
    compare("ui_cases", run_ui)


def test_editor_cases_unchanged():
    compare("editor_cases", run_ui)


def test_classic_cases_unchanged():
    compare("classic_cases", run_classic)


def test_frozen_option_lists():
    c = core.cfg()
    snap = BASE["options_snapshot"]
    assert sorted(snap) == sorted(("max_shots", "dialogue_format", "headers", "fields", "subjects", "soundscape",
                                   "music", "voices")), sorted(snap)
    for k, want in snap.items():
        assert c.get(k) == want, f'prompt_options.json: "{k}" changed; existing option lists are frozen'
        if isinstance(want, dict):  # the order feeds the classic dropdowns and the random draws
            assert json.dumps(c[k]) == json.dumps(want), f'prompt_options.json: "{k}" was reordered'


def test_baseline_covers_what_it_should():
    modes = [c["state"].get("ui", {}).get("mode") for c in BASE["ui_cases"] if isinstance(c["state"], dict)]
    for m in core.MODES:
        assert modes.count(m) >= 38, (m, modes.count(m))
        assert sum(1 for c in BASE["classic_cases"] if c["mode"] == m) >= 24, m
    assert not any("wording" in c["state"] for k in ("ui_cases", "editor_cases") for c in BASE[k])
    assert not any("wording" in c["kw"] for c in BASE["classic_cases"])
    for k in ("ui_cases", "classic_cases"):
        outs = [c["out"] for c in BASE[k]]
        assert sum(isinstance(o, list) for o in outs) >= len(outs) * 0.8, k
    errors = [c["out"]["error"] for c in BASE["ui_cases"] if isinstance(c["out"], dict)]
    assert any("cut time" in e for e in errors), errors
    assert sum(1 for c in BASE["ui_cases"] if c["length"] is not None) >= 40
    assert sum(1 for c in BASE["ui_cases"] if c["pick_mode"] == core.PICK_MODES[1]) >= 25

if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
