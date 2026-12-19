"""web/shots.js (the app's shots) writes beats text that vwm/beats.py reads back the same, and web/board.js (the
storyboard frames) reads every framing and camera move the reels and the option web can produce."""
import json
import re
import os
import shutil
import subprocess

import pytest

from vwm import graph as G

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = shutil.which("node")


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


@pytest.mark.skipif(not NODE, reason="needs Node.js")
def test_storyboard_reads_every_framing_and_move():
    """A frame is drawn from the framing's words: every framing the web offers and every reel writes lands on a drawing
    of its own kind (a close-up is never drawn as a wide shot), and every move gets its arrow."""
    from vwm import reels as R
    g = G.load()
    framings = set(g.texts("framing"))
    for reel in R.REELS:
        for kind in ("person", "animal", "vehicle", "object", "place"):
            text, _ = R.plan(reel, kind, "steady", 10.1, 3, G.Scene(), g)
            framings |= {b.text for b in __import__("vwm.beats", fromlist=["parse"]).parse(text) if b.kind == "cut" and b.text}
    moves = g.texts("move")
    script = ("import {framingOf,arrowOf,frameSVG,arrowSVG} from " + json.dumps("file://" + os.path.join(ROOT, "web", "board.js")) + ";"
              "import fs from 'fs';const [fs_,ms]=JSON.parse(fs.readFileSync(0));"
              "console.log(JSON.stringify([fs_.map(framingOf),ms.map(arrowOf),"
              "['person','animal','vehicle','object','place',''].map(k=>frameSVG({framing:'close-up',kind:k,ratio:0.5625}).length),arrowSVG('push in').length,arrowSVG('').length]));")
    out = subprocess.run([NODE, "--input-type=module", "-e", script], input=json.dumps([sorted(framings), moves]),
                         capture_output=True, text=True, check=True)
    got, arrows, sizes, arrow, none = json.loads(out.stdout)
    for text, key in zip(sorted(framings), got):
        low = text.lower()
        if "close" in low and "extreme" not in low:
            assert key == "close", (text, key)
        if "wide" in low or "establishing" in low:
            assert key in ("wide", "aerial"), (text, key)
        if "extreme close" in low or "macro" in low:
            assert key == "detail", (text, key)
        assert key, text
    assert dict(zip(moves, arrows))["push in"] == "in" and dict(zip(moves, arrows))["static shot"] == "still"
    assert all(n > 100 for n in sizes) and arrow > 20 and none == 0


@pytest.mark.skipif(not NODE, reason="needs Node.js")
def test_web_files_parse_as_modules(tmp_path):
    """ComfyUI loads web/*.js as ES modules. `node --check file.js` reads them as scripts and lets a module's syntax
    error through, so each is checked under a .mjs name."""
    web = os.path.join(ROOT, "web")
    for name in sorted(f for f in os.listdir(web) if f.endswith(".js")):
        copy = tmp_path / (name[:-3] + ".mjs")
        copy.write_text(open(os.path.join(web, name), encoding="utf-8").read(), encoding="utf-8")
        out = subprocess.run([NODE, "--check", str(copy)], capture_output=True, text=True)
        assert out.returncode == 0, f"{name}: {out.stderr[:400]}"


def test_the_plate_draws_each_land_sky_and_air():
    """board.js draws a different setting for each land, marks the sky for the tokens to colour, and adds the weather;
    it holds no colours of its own (they live in ui.js)."""
    script = ("import {frameSVG,SKIES} from " + json.dumps("file://" + os.path.join(ROOT, "web", "board.js")) + ";"
              "const f=(scene)=>frameSVG({framing:'wide shot',scenic:true,scene});"
              "console.log(JSON.stringify({lands:['open','water','urban','interior'].map(land=>f({sky:'day',land,air:'clear'})),"
              "skies:SKIES.map(sky=>f({sky,land:'open',air:'clear'})),airs:['clear','rain','snow','fog'].map(air=>f({sky:'day',land:'open',air})),"
              "none:f(null),odd:f({sky:'purple',land:'moon',air:'frogs'})}));")
    out = json.loads(subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert len(set(out["lands"])) == 4 and len(set(out["airs"])) == 4
    for sky, svg in zip(("day", "dawn", "dusk", "night"), out["skies"]):
        assert f'data-sky="{sky}"' in svg
    assert 'class="air rain"' in out["airs"][1] and 'class="air snow"' in out["airs"][2] and 'class="air fog"' in out["airs"][3]
    assert out["none"] == out["odd"] and 'data-sky="dusk"' in out["none"]  # unknown words fall back to an open dusk
    src = open(os.path.join(ROOT, "web", "board.js")).read()
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", src)
    for name in ("studio.js", "director.js", "lab.js", "beatTools.js", "variations.js"):
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b|--vw-[a-z]+:", open(os.path.join(ROOT, "web", name)).read()), name
