"""References mirror ComfyUI's MiniMaxH3ReferenceToVideo. Runs without ComfyUI:  python tests/test_refs.py"""
import json
import os

import test_node as t

m = t.m
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = json.load(open(os.path.join(HERE, "data", "baseline_8573c1c.json"), encoding="utf-8"))
WOMAN = t.opt("identity", "woman")
FOX = t.opt("identity", "red fox")
APPENDED_MULTI = ([f"subj{j}_{a}" for j in (1, 2, 3) for a in ("position", "voice")] +
                  [f"s{i}_subj{j}_target" for i in (1, 2, 3) for j in (1, 2, 3)])
APPENDED = ([f"pic{n}_role" for n in range(5, 10)] + [f"video{k}_role" for k in range(2, 4)] +
            [f"video{k}_soundtrack" for k in range(1, 4)] + ["audio3_role"] + APPENDED_MULTI)


def ref(**over):
    return t.run("ref2va", **over)


def test_classic_widget_order_is_append_only():
    it = m.H3PromptBuilder.INPUT_TYPES()
    widgets = [k for k, spec in list(it["required"].items()) + list(it["optional"].items())
               if not (len(spec) > 1 and isinstance(spec[1], dict) and spec[1].get("forceInput"))]
    old = BASE["widget_order_8573c1c"]
    assert widgets[:len(old)] == old, "existing widgets must keep their order"
    assert widgets[len(old):] == APPENDED, widgets[len(old):]


def test_labels_soundtrack_first():
    with_st = ref(subj1_identity=WOMAN, video1_role="structure reference", video1_soundtrack="reference",
                  audio1_role="fully_copy", audio2_role="weak_reference")[0]
    assert "<Audio 1>: reference - <Audio 1> (the soundtrack of <Video 1>) guides" in with_st, with_st
    assert "<Audio 2>: fully_copy - <Audio 2> is reused 1:1" in with_st
    assert "<Audio 3>: weak_reference - <Audio 3> is only" in with_st
    assert m.ref_labels({"video1_role": "structure reference", "video1_soundtrack": "reference",
                         "audio1_role": "fully_copy", "audio2_role": "weak_reference"}) == \
        {"soundtrack": {1: 1}, "audio": {1: 2, 2: 3}}
    without = ref(subj1_identity=WOMAN, audio1_role="fully_copy", audio2_role="weak_reference")[0]
    assert "<Audio 1>: fully_copy" in without and "<Audio 2>: weak_reference" in without


def test_reference_limits_match_comfyui():
    # ComfyUI v0.47.0 MiniMaxH3ReferenceToVideo: Autogrow TemplatePrefix(max=9 / 3 / 3 / 3), and the socket names
    # are f"{prefix}{i}" for i in range(max): ref_image_0..8, ref_video_0..2, ref_video_audio_0..2, ref_audio_0..2.
    assert (m.MAX_PICS, m.MAX_VIDEOS, m.MAX_AUDIOS) == (9, 3, 3)
    opt = m.H3PromptBuilder.INPUT_TYPES()["optional"]
    assert "pic9_role" in opt and "pic10_role" not in opt
    assert "video3_role" in opt and "video4_role" not in opt
    assert "video3_soundtrack" in opt and "video4_soundtrack" not in opt
    assert "audio3_role" in opt and "audio4_role" not in opt
    assert m.SOURCES[-1] == "Video 3" and m.PICS[-1] == "Picture 9"


def test_nine_pictures_and_three_videos():
    over = {f"pic{n}_role": "subject definition" for n in range(1, 10)}
    over.update({f"video{k}_role": "structure reference" for k in range(1, 4)})
    p = ref(subj1_identity=WOMAN, subj1_source="Picture 9", video3_soundtrack="reference", **over)[0]
    assert "<Picture 9>" in p and "<Video 3>" in p, p
    assert "<Audio 1>: reference - <Audio 1> (the soundtrack of <Video 3>) guides the style and rhythm of the target audio." in p


def test_gaps_warn():
    w = ref(subj1_identity=WOMAN, pic1_role="subject definition", pic3_role="style reference")[6]
    assert "leave no gaps" in w and "<Picture 2>" in w, w
    assert "leave no gaps" in ref(subj1_identity=WOMAN, video2_role="editing source")[6]
    assert "leave no gaps" in ref(subj1_identity=WOMAN, audio2_role="reference")[6]
    assert "leave no gaps" not in ref(subj1_identity=WOMAN, pic1_role="subject definition", pic2_role="style reference")[6]


def test_source_to_unused_slot_warns():
    w = ref(subj1_identity=WOMAN, subj1_source="Video 2", video1_role="editing source")[6]
    assert "<Video 2>" in w and "unused" in w, w


def test_old_outputs_unchanged():
    for name, case in BASE["ref2va_outputs_8573c1c"].items():
        got = t.run("ref2va", shots=case["shots"], **case["inputs"])[0]
        assert got == case["prompt"], f"case {name} changed:\n{got}\n---\n{case['prompt']}"


def test_sources_and_anchors_list_all_slots():
    it = m.H3PromptBuilder.INPUT_TYPES()["required"]
    assert it["subj1_source"][0] == ["(none)"] + [f"Picture {n}" for n in range(1, 10)] + [f"Video {k}" for k in range(1, 4)]
    assert it["s1_anchor"][0] == ["(none)"] + [f"Picture {n}" for n in range(1, 10)]


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
