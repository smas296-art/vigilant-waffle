"""Write a fixed set of prompts for checking the builder's wording against what the MiniMax H3 model really does.

    python tools/h3_eval_set.py                 writes h3_eval/ (prompts.md, scoring.csv, states/)
    python tools/h3_eval_set.py --out my_dir

Each case is a saved builder state, the exact prompt the node queues for it, and what a viewer should see and hear if H3
followed it, worked out from the prompt (who says which line, in what language, when each cut falls, what text is on screen)
plus the point of the case. Generate each case in ComfyUI with the H3 template for its mode (paste the state into the
builder's builder_state, or the prompt into the H3 node), watch the video, and fill in scoring.csv: one row per expectation,
pass / partly / fail, with a note. docs/H3_VALIDATION.md says how to run it and what to do with the results.

The prompts come from this repository's Python, so after a wording change the same command gives the new prompts; keep the
scored sheet of each run to compare."""
import argparse
import csv
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from _load import load_core, load_package, PKG  # noqa: E402
import importlib  # noqa: E402

core = load_core()
pkg = load_package()
UI = importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI
SEP = core.SEP
W, M, C = "human" + SEP + "woman", "human" + SEP + "man", "human" + SEP + "child"


def st(mode, shots, vals, length=243, **extra):
    """A saved state. Sound is set on every case (quiet room tone, no score) unless the case sets its own, so nothing the
    case is not about comes from a list's first option."""
    vals = {"snd_ambient": "quiet room tone", "nomus": True, **vals}
    s = {"v": 1, "wording": 2, "ui": {"mode": mode, "len": length, "lenMode": "preset", "shots": shots}, "vals": vals, "vary": []}
    s.update(extra)
    return s


def line(i, k, who, text, verb="says", lang="English", off=False):
    return {f"s{i}_l{k}_who": who, f"s{i}_l{k}_text": text, f"s{i}_l{k}_verb": verb, f"s{i}_l{k}_lang": lang, f"s{i}_l{k}_off": off}


def here(shots, *subjects):
    return {f"s{i}_subj{j}_here": True for i in range(1, shots + 1) for j in subjects}


# (id, title, input it needs, what the case is for, state)
CASES = [
    ("01-one-line", "One person, one line", "none",
     "A single spoken English line is spoken, lip-synced, by the only person.",
     st("t2va", 1, {"subj1_identity": W, "s1_setting": "in a cozy cafe", "s1_composition": "medium shot", **here(1, 1),
                    **line(1, 1, "1", "I think it's going to rain.")})),
    ("02-two-speakers", "Two people take turns", "none",
     "Each line is spoken by the right person (S1 the woman, S2 the man), in order, and nobody else moves their lips.",
     st("t2va", 1, {"subj1_identity": W, "subj2_identity": M, "s1_setting": "on a rainy city street", "s1_composition": "medium shot", "snd_ambient": "steady rain",
                    **here(1, 1, 2), **line(1, 1, "1", "Did you bring an umbrella?", "asks"), **line(1, 2, "2", "No, I forgot it.", "replies"),
                    **line(1, 3, "1", "Then we run.")})),
    ("03-together", "Two people speak together", "none",
     "Both people say the line at the same time.",
     st("t2va", 1, {"subj1_identity": W, "subj2_identity": C, "s1_setting": "in a sunlit kitchen", **here(1, 1, 2),
                    **line(1, 1, "1,2", "Happy birthday!", "shouts")})),
    ("04-voiceover", "Off-screen voiceover", "none",
     "The line is heard but the person on screen keeps their lips closed.",
     st("t2va", 1, {"subj1_identity": M, "s1_setting": "in a misty forest", **here(1, 1),
                    **line(1, 1, "1", "I came here every summer as a boy.", off=True)})),
    ("05-language", "A line in another language", "none",
     "The line is spoken in Japanese, not translated, with matching lip movement.",
     st("t2va", 1, {"subj1_identity": W, "s1_setting": "on a train platform", **here(1, 1),
                    **line(1, 1, "1", "また明日。", lang="Japanese")})),
    ("06-three-shots", "Three shots with cuts", "none",
     "The video cuts twice, close to the stated times, and each shot has its own framing (wide, medium, close-up).",
     st("t2va", 3, {"subj1_identity": W, "s1_setting": "on a rooftop at night", "s1_composition": "wide establishing shot",
                    "s2_composition": "medium shot", "s3_composition": "close-up", "s2_setting": "on a rooftop at night",
                    "s3_setting": "on a rooftop at night", **here(3, 1),
                    **line(3, 1, "1", "This is where it ends.")}, length=362)),
    ("07-onscreen-text", "Text on screen", "none",
     "The words OPEN LATE appear, legibly and spelled right, on a neon sign; nobody reads them aloud.",
     st("t2va", 1, {"subj1_identity": M, "s1_setting": "on a rainy city street", **here(1, 1), "s1_ost": "OPEN LATE",
                    "s1_ost_on": "a neon sign"})),
    ("08-look", "A look preset", "none",
     "The Neon night look shows: neon light, a night city feel, synth music.",
     st("t2va", 1, {"subj1_identity": W, "s1_setting": "on a rainy city street", **here(1, 1), "look": "Neon night", "lookDice": True,
                    "s1_lighting": "lit by neon signs", "mus_instrumentation": "low synth pads", "nomus": False,
                    "snd_ambient": "distant city traffic"})),
    ("09-camera", "A camera move", "none",
     "The camera slowly pushes in by a small amount and does nothing else.",
     st("t2va", 1, {"subj1_identity": M, "s1_setting": "in a quiet library", **here(1, 1), "s1_motion": "push in", "s1_amp": "small",
                    "s1_speed": "slow"})),
    ("10-first-frame", "First frame from a picture", "a picture of one person",
     "The video starts on the picture exactly; no place, light or people are added that the picture does not have.",
     st("i2va", 1, {"subj1_identity": W, **here(1, 1), "s1_style": "(as in the picture)", "s1_composition": "(as in the picture)",
                    "s1_setting": "(as in the picture)", **line(1, 1, "1", "Hello again.")})),
    ("11-first-and-last", "First and last frame", "two pictures of the same scene",
     "The video starts on picture 1 and ends on picture 2, at the stated time.",
     st("fl2va", 1, {"subj1_identity": M, **here(1, 1), "s1_setting": "(as in the picture)"})),
    ("12-full-reference", "A person from a reference picture", "a picture of a person (any background)",
     "The person in the video is the one in Picture 1 (face, hair, clothes), in the new place the prompt names.",
     st("ref2va", 1, {"subj1_identity": W, "subj1_source": "Picture 1", "pic1_role": "subject definition", **here(1, 1),
                      "s1_setting": "in a sunlit kitchen", **line(1, 1, "1", "Coffee?", "asks")})),
]

D_RE = re.compile(r"\(S([\dS,]+)\) ([a-z ]+?)(?: together)?(?: in an off-screen voiceover)?[:,] <d>\[([^\]]+)\] ([^<]*)</d>")
CUT_RE = re.compile(r"At (\d\d):(\d\d\.\d{3}), the camera cuts to")


def expectations(case_point, prompt, state):
    """What a viewer should see, as checkable sentences: the case's own point first, then what the prompt itself says."""
    out = [case_point]
    for who, verb, lang, text in D_RE.findall(prompt):
        names = " and ".join(f"Subject {x.lstrip('S')}" for x in who.split(","))
        out.append(f'{names} {verb.strip()} "{text.strip()}" in {lang}' + (" (off screen: lips closed)" if "voiceover" in prompt.split(text)[0][-80:] else ""))
    for mm, ss in CUT_RE.findall(prompt):
        out.append(f"a cut at about {int(mm) * 60 + float(ss):.1f} s")
    for i in range(1, 6):
        t = state["vals"].get(f"s{i}_ost")
        if t:
            out.append(f'the text "{t}" is shown, spelled exactly, on {state["vals"].get(f"s{i}_ost_on", "a surface")}')
    out.append("nothing the prompt does not ask for (extra people, subtitles, captions, text overlays)")
    return out


def build(out_dir):
    os.makedirs(os.path.join(out_dir, "states"), exist_ok=True)
    md = ["# H3 evaluation set", "", f"Builder {pkg.__version__}. Generated by tools/h3_eval_set.py; see docs/H3_VALIDATION.md.", ""]
    rows = []
    for cid, title, needs, point, state in CASES:
        prompt, frames, secs, *_ = UI().run(json.dumps(state), 0, core.PICK_MODES[0], core.CHECKS[0])
        with open(os.path.join(out_dir, "states", cid + ".json"), "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)
        exp = expectations(point, prompt, state)
        md += [f"## {cid}: {title}", "", f"- Mode: `{state['ui']['mode']}`, {frames} frames ({secs:.2f} s), input: {needs}",
               f"- State: `states/{cid}.json`", "", "```text", prompt, "```", "", "Check:", ""] + [f"- [ ] {e}" for e in exp] + [""]
        rows += [{"case": cid, "mode": state["ui"]["mode"], "expectation": e, "result (pass/partly/fail)": "", "note": "",
                  "seed": "", "model / workflow": ""} for e in exp]
    with open(os.path.join(out_dir, "prompts.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    with open(os.path.join(out_dir, "scoring.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return len(CASES), len(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Write the H3 evaluation set")
    ap.add_argument("--out", default="h3_eval")
    a = ap.parse_args()
    n, r = build(a.out)
    print(f"wrote {a.out}/: {n} cases, {r} things to check (prompts.md, scoring.csv, states/)")
