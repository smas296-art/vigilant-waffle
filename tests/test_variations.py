"""Exercise the pure JS take engine against the same JSON the live editor uses."""
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from vwm.node import preview

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="needs Node.js")


def node(script, data):
    src = """
        import * as engine from './web/variations.js';
        import assert from 'node:assert/strict';
        import fs from 'node:fs';
        const data = JSON.parse(fs.readFileSync(0));
        const before = structuredClone(data);
    """ + script + """
        assert.deepEqual(data, before);
        console.log(JSON.stringify(out));
    """
    result = subprocess.run([NODE, "--input-type=module", "-e", src], cwd=ROOT,
                            input=json.dumps(data), capture_output=True, text=True, timeout=10)
    assert not result.returncode, result.stderr
    return json.loads(result.stdout)


def test_mix_copies_donor_but_not_its_time():
    shots = preview({"prompt": {"beats": "S1 turns\ncut 2.5: push in\nS1 flies\ncut: tilt up\nS1 lands"}})["shot_texts"]
    node("""
        const out = engine.mix(data, 1, data[2]);
        assert.deepEqual(out[0], data[0]);
        assert.deepEqual(out[1], {...data[2], cut: {...data[2].cut, at: 2.5}});
        out[1].lines.push('edited');
        out[1].cut.at = 9;
        assert.equal(engine.mix(data, 0, data[1])[0].cut.at, null);
        assert.equal(engine.mix(data, 1, data[0])[1].cut.at, 2.5);
    """, shots)


def batch(body, locked=(), strength=2, offset=0):
    original = preview(body)
    payloads = node("""
        const {body, res, locked, strength, offset} = data;
        const calls = [];
        const pending = engine.variants(body, res, new Set(locked), strength,
            payload => new Promise(resolve => calls.push({payload, resolve})), offset);
        await Promise.resolve();
        assert.equal(calls.length, 4);
        for (let i = 3; i >= 0; --i) calls[i].resolve({id: i});
        const out = (await pending).map(({body, res}, i) => {
            assert.equal(res.id, i);
            assert.deepEqual(body, calls[i].payload);
            return body;
        });
    """, dict(body=body, res=original, locked=locked, strength=strength, offset=offset))
    results = [preview(p) for p in payloads]
    for payload, result in zip(payloads, results):
        assert result["shot_times"] == original["shot_times"]
        for i in locked:
            expected = original["shot_texts"][i]
            # A locked '?' following a changed cut must pin the resolved picks.
            if i and expected["cut"]["auto"] and i - 1 not in locked:
                expected = dict(expected, cut={**expected["cut"], **original["shot_cuts"][i]})
            assert result["shot_texts"][i] == expected
            assert result["shot_cuts"][i] == original["shot_cuts"][i]
        assert payload["subjects"] == body["subjects"] and payload["refs"] == body["refs"]
    return results


def test_parallel_reel_variants_are_repeatable_and_pageable():
    body = dict(prompt=dict(seed=19, pace="steady"), subjects=[dict(noun_text="a fox")], refs=[])
    locked = [0, 2, 4]
    first = batch(body, locked)
    assert first == batch(body, locked)
    assert first != batch(body, locked, offset=4)
    assert len({r["prompt"] for r in first}) == 4
    for r in first:
        for i in (1, 3):
            assert r["shot_cuts"][i] != preview(body)["shot_cuts"][i]


def test_scene_variation_respects_locks():
    body = dict(prompt=dict(place_text="the blue room", light="(auto)", mood="(auto)"), subjects=[], refs=[])
    takes = batch(body)
    assert len({r["values"]["light"] for r in takes}) > 1
    assert all(r["values"]["place"] == "the blue room" for r in takes)


def test_manual_strengths_keep_words_and_timing():
    beats = ("shot: medium shot, pan left\nS1 dances\n# note\n"
             "cut 3.25: behind the old mirror, tilt up, fade, with a glint\n. rain falls\n"
             "cut 7: arc shot\nS1 turns")
    body = dict(prompt=dict(beats=beats, place_text="a glass pavilion", sections="+music: bells"),
                subjects=[], refs=[])
    base = preview(body)["shot_texts"]
    for strength in (1, 2, 3):
        takes = batch(body, [2], strength)
        assert len({r["prompt"] for r in takes}) == 4
        for r in takes:
            shots = r["shot_texts"]
            assert r["values"]["place"] == "a glass pavilion" and "bells" in r["prompt"]
            assert [s["lines"] for s in shots] == [s["lines"] for s in base]
            for i in (0, 1):
                assert shots[i]["cut"]["move"] != base[i]["cut"]["move"]
            for key in ("framing", "extra", "trans", "at"):
                assert shots[1]["cut"][key] == base[1]["cut"][key]
            cut = shots[0]["cut"]
            assert (cut["framing"] == "medium shot") == (strength == 1)
            assert bool(cut["speed"]) == (strength == 3)


def test_no_reel_keeps_scene_action_and_freeform_framing():
    body = dict(prompt=dict(reel="(off)", framing_text="through an ice arch", action_text="sings a duet"),
                subjects=[], refs=[])
    results = batch(body, strength=3)
    assert len({r["prompt"] for r in results}) == 4
    for r in results:
        assert "sings a duet" in r["prompt"]
        assert r["shot_cuts"][0]["framing"] == "through an ice arch"


def test_all_locked_keeps_plan_active():
    body = dict(prompt=dict(reel="portrait"), subjects=[], refs=[])
    orig = preview(body)
    assert batch(body, list(range(orig["shots"]))) == [orig] * 4


def test_locked_auto_cut_keeps_resolved_camera():
    body = dict(prompt=dict(beats="S1 turns\ncut 4\nS1 watches"), subjects=[], refs=[])
    batch(body, [1])


def test_implicit_first_camera_respects_freeform_fields():
    body = dict(prompt=dict(beats="S1 turns\ncut 4: pan left\nS1 watches", framing_text="through the gate"),
                subjects=[], refs=[])
    for result in batch(body, [1]):
        assert result["shot_cuts"][0]["framing"] == "through the gate"


def test_changed_plan_does_not_keep_old_camera_directions():
    body = dict(prompt=dict(reel="one take"), subjects=[], refs=[])
    for result in batch(body):
        assert result["shot_cuts"][0]["move"] != "arc shot"
        assert "travels all the way around" not in result["prompt"]
        assert "stands at ease" in result["prompt"]


def test_experimental_scene_adds_motion_controls():
    body = dict(prompt=dict(reel="(off)"), subjects=[], refs=[])
    assert batch(body, strength=2) != batch(body, strength=3)


def test_implicit_scene_camera_honours_explicit_widget_choices():
    body = dict(prompt=dict(reel="(off)", framing="medium shot"), subjects=[], refs=[])
    for result in batch(body):
        assert result["shot_cuts"][0]["framing"] == "medium shot"
