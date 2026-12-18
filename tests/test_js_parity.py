"""web/rank.js (what the lists show live in ComfyUI) ranks and hides exactly as vwm/graph.py does, and web/shots.js
(the app's shot cards) writes beats text that vwm/beats.py reads back the same."""
import json
import os
import random
import shutil
import subprocess

import pytest

from vwm import graph as G

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = shutil.which("node")


@pytest.mark.skipif(not NODE, reason="needs Node.js")
def test_rank_js_matches_python():
    g = G.load()
    rng = random.Random(7)
    cases = []
    for _ in range(150):
        picks = {f: rng.choice(g.texts(f)) for f in g.order if rng.random() < 0.35}
        cases.append((rng.choice(g.order), picks))
    script = ("import {rank} from " + json.dumps("file://" + os.path.join(ROOT, "web", "rank.js")) + ";"
              "import fs from 'fs';const g=JSON.parse(fs.readFileSync(" + json.dumps(os.path.join(ROOT, "web", "graph.json")) + "));"
              "const cases=JSON.parse(fs.readFileSync(0));"
              "console.log(JSON.stringify(cases.map(([f,p])=>{const r=rank(g,f,p);return [r.fitting.map(x=>x[0]),r.hidden.map(x=>x[0])]})));")
    out = subprocess.run([NODE, "--input-type=module", "-e", script], input=json.dumps(cases), capture_output=True, text=True, check=True)
    js = json.loads(out.stdout)
    for (f, picks), (fit_js, hid_js) in zip(cases, js):
        scene = G.Scene()
        for k in g.order:
            if k in picks and k != f:
                scene.add(g.option(k, picks[k]), k)
        fitting, hidden = G.rank(g, f, scene)
        assert [o.t for o, *_ in fitting] == fit_js, (f, picks)
        assert [o.t for o, _ in hidden] == hid_js, (f, picks)


@pytest.mark.skipif(not NODE, reason="needs Node.js")
def test_shot_cards_write_what_the_node_reads():
    from vwm import beats as B, node as N
    texts = [N.SHOWCASE, "S1 walks\ncut\nS1 stops", "shot: wide shot\ncut 6.5: close-up of S1, push in, slow, small, fade, on the roof\n# a note\nS1 ?",
             "cut: ?\ncut: close-up, ?\ncut: ?, tilt up", "S1 waves", "", "shot: , arc shot, fast, large\nS1 turns\ncut 3: low-angle shot"]
    script = ("import {shotsToText} from " + json.dumps("file://" + os.path.join(ROOT, "web", "shots.js")) + ";"
              "import fs from 'fs';const cases=JSON.parse(fs.readFileSync(0));console.log(JSON.stringify(cases.map(shotsToText)));")
    out = subprocess.run([NODE, "--input-type=module", "-e", script], input=json.dumps([B.shot_texts(t) for t in texts]),
                         capture_output=True, text=True, check=True)
    for t, back in zip(texts, json.loads(out.stdout)):
        assert B.shot_texts(back) == B.shot_texts(t), (t, back)
        cuts = lambda x: [(b.text, b.verb, b.manner, b.obj, b.target, b.at, b.extra, b.auto) for b in B.parse(x) if b.kind == "cut"]
        assert cuts(back) == cuts(t), (t, back)
        assert [c is not None for c, _ in B.shots(B.parse(back))] == [c is not None for c, _ in B.shots(B.parse(t))], (t, back)
