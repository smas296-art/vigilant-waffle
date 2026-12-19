"""Shots: a cut line begins one. Each shot has its framing and camera; a later shot opens with its cut time."""
from vwm import beats as B, node as N, size as Z, write as W


def build(**kw):
    kw.setdefault("fill", "none")
    return N.build_full(**kw)


def test_cut_lines_are_read():
    beats = B.parse("shot: full shot of S1, arc shot, slow\nS1 turns\ncut 6.5: close-up, push in, slow, small, fade, by the door\ncut")
    (c1, b1), (c2, b2), (c3, b3) = B.shots(beats)
    assert (c1.text, c1.verb, c1.manner) == ("full shot of S1", "arc shot", "slowly") and len(b1) == 1
    assert (c2.text, c2.verb, c2.obj, c2.target, c2.at, c2.extra) == ("close-up", "push in", "by a small amount", "fade", 6.5, "by the door")
    assert c3.auto and not c3.text and not b3
    # your words that only start like a cut line are beats
    assert [b.kind for b in B.parse("cut the rope\nshotgun blast")] == ["free", "free"]


def test_one_shot_reads_as_before():
    r = build(mode="t2va", beats_text="S1 waves", fields={"subject": ("woman", "")})
    assert r["prompt"].startswith("integrated_multimodal_description: [Shot 1] A woman waves.") and r["shots"] == 1


def test_later_shots_open_with_the_cut_time():
    r = build(mode="t2va", length=243, fields={"subject": ("woman", ""), "place": ("on a quiet rooftop", "")},
              beats_text="shot: wide establishing shot, pan left\nS1 walks\ncut: close-up of S1, push in, slow\nS1 smiles\ncut 8: low-angle shot, fade")
    d = r["prompt"].split("\n\n")[0]
    assert "[Shot 1] Wide establishing shot: on a quiet rooftop. A woman walks. The camera pans left." in d
    assert "[Shot 2] At 00:03.400, the camera cuts to a close-up of the woman. The woman smiles. The camera slowly pushes in." in d
    assert d.endswith("[Shot 3] At 00:08.000, the shot fades to a low-angle shot.")
    assert r["shots"] == 3 and not r["notes"]


def test_full_reference_names_the_shots():
    subs = [W.subject(noun="woman", source="Picture 1"), W.subject(noun="man")]
    refs = [{"kind": "picture", "role": "subject definition"}]
    r = build(mode="ref2va", subjects=subs, refs=refs, beats_text="S1 waits\ncut: close-up of S2\ncut: wide shot\nS1 turns to S2")
    p = r["prompt"]
    assert "across 3 shots." in p
    assert "<Subject 1> (appears in [Shot 1], [Shot 3]): fully_preserved" in p
    lines = p.split("detailed_description:\n")[1].split("\n\n")[0].split("\n")
    assert [x[:8] for x in lines] == ["[Shot 1]", "[Shot 2]", "[Shot 3]"]  # a shot a line
    assert lines[1].startswith("[Shot 2] At 00:03.400, the camera cuts to a close-up of <Subject 2>.")


def test_the_web_fills_a_cut_with_a_question_mark():
    a = build(mode="t2va", fill="full", seed=4, beats_text="S1 ?\ncut: ?\ncut")["prompt"]
    assert a.count("the camera cuts to a") == 2 and "new view" not in a
    assert a == build(mode="t2va", fill="full", seed=4, beats_text="S1 ?\ncut: ?\ncut")["prompt"]  # the same seed, the same cuts
    # with the fill dial at none, an open cut is just a new view
    assert "the camera cuts to a new view." in build(mode="t2va", beats_text="a bell rings\ncut")["prompt"]


def test_cut_times_are_checked():
    r = build(mode="t2va", beats_text="a bell rings\ncut 7: close-up\ncut 3: wide shot")
    assert any("cut times must rise" in n for n in r["notes"]) and "At 00:03.400" in r["prompt"]
    r = build(mode="t2va", length=22, beats_text="a bell rings\ncut\ncut")
    assert any("lasts under 1 second" in n for n in r["notes"])


def test_kept_look_and_framing():
    # a framing may name a kept part (it frames it); a beat that describes one is flagged
    subs = [W.subject(noun="woman", source="Picture 1")]
    refs = [{"kind": "picture", "role": "subject definition"}]
    ok = build(mode="ref2va", subjects=subs, refs=refs, beats_text="S1 waits\ncut: close-up of S1's face")
    assert not any("keeps their" in n for n in ok["notes"])
    bad = build(mode="ref2va", subjects=subs, refs=refs, beats_text="S1 brushes her blonde hair")
    assert any("keeps their hair" in n for n in bad["notes"])


def test_the_default_is_a_trailer_of_subject_1():
    """A new H3 Prompt node, nothing set: a reel of Subject 1 as Picture 1 shows them, in five shots."""
    r = N.preview({"prompt": {}})
    p = r["prompt"]
    assert p.startswith("subject_definitions:\n<Subject 1> is the main subject in <Picture 1>.")
    assert "fully_preserved - <Subject 1> keeps the look defined by <Picture 1> exactly as it appears." in p
    assert r["shots"] == 5 and "across 5 shots." in p and r["seconds"] == 10.1 and r["frames"] == 243
    assert (r["width"], r["height"]) == (864, 480)
    assert r["values"]["subject"] == "main subject" and not any("keeps their" in n for n in r["notes"])
    assert r["reel"] == "trailer" and r["planned"]
    assert N.VWMPrompt.INPUT_TYPES()["required"]["reel"][1]["default"] == "trailer"
    assert not r["values"]["style"] and not r["values"]["ambience"]
    assert N.preview({"prompt": {"style": "anime"}})["values"]["style"] == "anime"
    assert "sound:" in r["plan"] and "holds the gaze" in p
    assert "sound:" not in N.preview({"prompt": {"reel": "showcase"}})["plan"]
    assert "holds the gaze" not in N.preview({"prompt": {"beats": "S1 smiles"}})["prompt"]
    # your own noun for who the picture shows
    assert "<Subject 1> is the robot in <Picture 1>." in N.preview({"prompt": {"subject_text": "robot"}})["prompt"]
    # in t2va the same reel is of whoever the web picks
    t = N.preview({"prompt": {"mode": "t2va"}})
    assert t["shots"] == len(t["shot_times"]) > 1 and "Picture 1" not in t["prompt"]


def test_seconds_ratio_and_megapixels():
    assert [W.frames_of(s) for s in (1, 5, 10, 15)] == [22, 124, 243, 362]
    assert Z.mp_size("16:9 (Widescreen)", 0.4) == (864, 480) and Z.mp_size("9:16 (Portrait Widescreen)", 0.4) == (480, 864)
    assert Z.mp_size("16:9 (Widescreen)", 1.0) == (1344, 768)  # the top of the dial is H3's native size
    assert Z.mp_size("1:1 (Square)", 1.0) == (1024, 1024) and Z.mp_size("1:1 (Square)", 0.1) == (320, 320)
    spec = N.VWMPrompt.INPUT_TYPES()["required"]
    assert (spec["megapixels"][1]["min"], spec["megapixels"][1]["max"], spec["megapixels"][1]["step"]) == (0.1, 1.0, 0.1)
    assert (spec["seconds"][1]["min"], spec["seconds"][1]["max"]) == (1.0, 15.0) and "length" not in spec
    assert spec["aspect_ratio"][0][0] == "16:9 (Widescreen)" and len(spec["aspect_ratio"][0]) == 8
    r = N.preview({"prompt": {"seconds": 99, "megapixels": 3}})  # a linked value out of range
    assert r["frames"] == 362 and any("seconds is 99" in n for n in r["notes"]) and any("megapixels is 3" in n for n in r["notes"])
    assert [s["cut"] and s["cut"]["framing"] for s in r["shot_texts"]][:2] == ["full shot of S1", "extreme close-up of S1's finest details"]
