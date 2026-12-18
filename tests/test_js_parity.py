"""web/rank.js (what the lists show live in ComfyUI) ranks and hides exactly as vwm/graph.py does."""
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
