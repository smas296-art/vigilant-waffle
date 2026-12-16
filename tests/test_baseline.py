"""Old setups keep today's text. Replays every input recorded in tests/data/baseline_redesign.json (written by
tools/record_baseline.py from the code before the redesign) and compares the full outputs.
Runs without ComfyUI:  python tests/test_baseline.py"""
import copy
import importlib
import json
import os
import re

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


# Two fixes from the repository audit of commit d4f49ea change what a recorded state gives, on purpose. The recording is
# not written again; the two changes are allowed for here, and nothing else is.
# Finding 3: the soundscape counts the sentences typed in the extra box, so a state with more than 4 gets one more note.
SOUND_NOTE = re.compile(r"- overall_soundscape has \d+ sentences; H3 takes at most 4\. Shorten the extra sentence or clear a sound\.")


def without_sound_note(out):
    def drop(text):
        return "\n".join(x for x in text.split("\n") if not SOUND_NOTE.fullmatch(x))
    if isinstance(out, list):
        return out[:6] + [drop(out[6])] + out[7:]
    return dict(out, error=drop(out["error"]))


# Finding 2: a vary mark on a field of a subject with no identity is ignored. The old node drew a subject there that the
# editor never showed, and the recording holds that draw (its picks name the empty subject).
def empty_subject(key, vals):
    m = ui.SUBJ_RE.match(key) if isinstance(key, str) else None
    return bool(m) and not vals.get(f"subj{m.group(1)}_identity")


def drew_nobody(case):
    st = case.get("state")
    vals = st.get("vals") if isinstance(st, dict) else None
    if not isinstance(vals, dict) or not isinstance(case["out"], list):
        return False
    return any(empty_subject(line, vals) for line in case["out"][3].split("\n"))


def without_empty_marks(case):
    case = copy.deepcopy(case)
    st = case["state"]
    st["vary"] = [k for k in st["vary"] if not empty_subject(k, st["vals"])]
    return case


def said_in_words(got, want):
    """True when a recorded Python error (a KeyError for an option that is not in any list) now stops the run as the
    node's own "isn't in the format the editor writes", naming that same error. Nothing else may differ."""
    return (isinstance(got, dict) and isinstance(want, dict) and want["type"] in ("KeyError", "TypeError", "AttributeError", "IndexError", "OverflowError")
            and got == {"type": "ValueError", "error": f"{ui.BAD_SHAPE} ({want['type']}: {want['error']})"})


def compare(key, run, phantoms=0):
    cases = BASE[key]
    assert len(cases) >= MIN[key], (key, len(cases))
    bad, drawn = [], 0
    for k, case in enumerate(cases):
        got, want = without_sound_note(run(case)), case["out"]
        if key != "classic_cases" and drew_nobody(case):  # now the same as the state without those marks
            drawn += 1
            want = without_sound_note(run(without_empty_marks(case)))
            assert isinstance(got, list) and not any(empty_subject(line, case["state"]["vals"]) for line in got[3].split("\n")), (key, k, got)
        if said_in_words(got, want):  # the recording holds the Python error a damaged state gave; now the node says it in words
            continue
        if got != want:
            bad.append(k)
            if len(bad) == 1:
                if isinstance(got, list) and isinstance(want, list):
                    part = next(i for i in range(len(want)) if got[i] != want[i])
                    print(f"{key}[{k}] output {part} differs:\n  was: {want[part]!r}\n  now: {got[part]!r}")
                else:
                    print(f"{key}[{k}] differs:\n  was: {want!r}\n  now: {got!r}")
    assert not bad, f"{key}: {len(bad)} of {len(cases)} recorded cases changed (first: {bad[:10]})"
    assert drawn == phantoms, (key, drawn)  # how many recordings hold a draw for an empty subject: a fixed, known few


def test_ui_cases_unchanged():
    compare("ui_cases", run_ui, phantoms=11)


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
