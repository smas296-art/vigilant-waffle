"""tools/h3_eval_set.py writes the H3 evaluation set from this repository's own prompts. Runs without ComfyUI:
python tests/test_h3_eval_set.py"""
import csv
import json
import os
import shutil
import sys
import tempfile

from _load import ROOT

sys.path.insert(0, os.path.join(ROOT, "tools"))
import h3_eval_set as E  # noqa: E402


def test_the_set_is_written_with_a_row_per_expectation():
    d = tempfile.mkdtemp()
    try:
        n, rows = E.build(d)
        assert n == len(E.CASES) >= 12
        with open(os.path.join(d, "scoring.csv"), encoding="utf-8") as f:
            got = list(csv.DictReader(f))
        assert len(got) == rows and {r["case"] for r in got} == {c[0] for c in E.CASES}
        md = open(os.path.join(d, "prompts.md"), encoding="utf-8").read()
        for cid, *_ in E.CASES:
            with open(os.path.join(d, "states", cid + ".json"), encoding="utf-8") as f:
                state = json.load(f)
            prompt = E.UI().run(json.dumps(state), 0, E.core.PICK_MODES[0], E.core.CHECKS[0])[0]
            assert prompt in md, cid  # the sheet shows exactly what the node queues
    finally:
        shutil.rmtree(d)


def test_every_spoken_line_and_cut_becomes_a_check():
    for cid, _, _, point, state in E.CASES:
        prompt = E.UI().run(json.dumps(state), 0, E.core.PICK_MODES[0], E.core.CHECKS[0])[0]
        exp = E.expectations(point, prompt, state)
        assert exp[0] == point
        assert sum(1 for e in exp if " in " in e and '"' in e and e.startswith("Subject")) == prompt.count("<d>"), (cid, exp)
        assert sum(1 for e in exp if e.startswith("a cut at")) == prompt.count("the camera cuts to"), (cid, exp)
    two = dict((c[0], c) for c in E.CASES)["03-together"]
    p = E.UI().run(json.dumps(two[4]), 0, E.core.PICK_MODES[0], E.core.CHECKS[0])[0]
    assert 'Subject 1 and Subject 2 shout "Happy birthday!" in English' in E.expectations("", p, two[4])


def test_cases_set_their_own_sound():
    """Nothing a case is not about comes from a list's first option: every case names its ambience and the score."""
    for cid, _, _, _, state in E.CASES:
        assert state["vals"].get("snd_ambient") and "nomus" in state["vals"], cid


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
