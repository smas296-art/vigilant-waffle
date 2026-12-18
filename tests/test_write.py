"""The writer against the legacy node's own output (legacy-v1, wording 4) for the same scene: same layout, same lines."""
from vwm import beats as B, write as W

V = {"style": "cinematic live-action", "framing": "medium shot", "place": "in a cozy cafe", "move": "push in",
     "ambience": "steady rain", "music": "solo piano"}


def subs(**kw):
    return {1: W.subject(noun="woman", n=1, **kw)}


def test_t2va_matches_legacy():
    out = W.t2va(V, subs(), B.parse("S1 walks slowly forward"), speed="slow")
    assert out == ("integrated_multimodal_description: [Shot 1] Cinematic live-action. Medium shot: in a cozy cafe. A woman "
                   "walks slowly forward. The camera slowly pushes in.\n\noverall_soundscape: Steady rain.\n\n"
                   "non_diegetic_music: Solo piano.")


def test_t2va_rich_matches_legacy():
    v = dict(V, time="at night", weather="in light rain", light="lit by neon signs", mood="with drifting steam")
    out = W.t2va(v, subs(outfit="in a red coat", props="holding a cup", position="on the left"),
                 B.parse("S1 walks slowly forward\nS1 sits and watches"), speed="slow")
    assert out.split("\n\n")[0] == (
        "integrated_multimodal_description: [Shot 1] Cinematic live-action. Medium shot: in a cozy cafe, at night, in light "
        "rain, with drifting steam, lit by neon signs. A woman in a red coat, holding a cup, on the left of the frame, walks "
        "slowly forward, then sits and watches. The camera slowly pushes in.")


def test_t2va_silent():
    out = W.t2va(dict(V, ambience="", music=""), subs(), B.parse("S1 walks slowly forward"))
    assert out.endswith("overall_soundscape: N/A\n\nnon_diegetic_music: N/A")


def test_ref2va_fully_preserved_matches_legacy():
    out = W.ref2va(V, subs(source="Picture 1"), [{"kind": "picture", "role": "subject definition"}],
                   B.parse("S1 walks slowly forward"), 243, speed="slow")
    assert out == """subject_definitions:
<Subject 1> is the woman in <Picture 1>.

summary:
[reference generation] The target video shows <Subject 1> in a cozy cafe. It runs 10.1 seconds as a single shot.

retention_analysis:
<Subject 1> (appears in [Shot 1]): fully_preserved - <Subject 1> keeps the look defined by <Picture 1> exactly as it appears. Where the words and <Picture 1> differ, follow <Picture 1>.

detailed_description:
The target video uses a cinematic live-action style.
[Shot 1] Medium shot: in a cozy cafe. <Subject 1> walks slowly forward. The camera slowly pushes in.

overall_soundscape:
Steady rain.

non_diegetic_music:
Solo piano."""


def test_ref2va_references_match_legacy():
    """Numbering as ComfyUI's reference node numbers its sockets; the video, soundtrack and audio lines of legacy-v1."""
    s = {1: W.subject(noun="woman", source="Picture 1", n=1),
         2: W.subject(noun="man", outfit="in a black suit", source="Video 2", retention="attribute_transfer", n=2)}
    refs = [{"kind": "picture", "role": "reference sheet"}, {"kind": "video", "role": "structure reference", "soundtrack": "reference"},
            {"kind": "video", "role": "editing source"}, {"kind": "audio", "role": "fully_copy"},
            {"kind": "audio", "role": "reference", "layer": "music score"},
            {"kind": "audio", "role": "partially_copy", "layer": "ambience and sound effects"}]
    out = W.ref2va(dict(V, move=""), s, refs, B.parse("S1 walks slowly forward"), 124)
    sec = dict((b.split(":\n")[0], b.split(":\n")[1].split("\n")) for b in out.split("\n\n"))
    assert sec["subject_definitions"] == [
        "<Subject 1> is the woman across the panels of <Picture 1>.",
        "<Subject 2> is a man in a black suit, taking selected attributes from <Video 2>.",
        "<Video 1> is the reference for the target video's camera movement, cuts and rhythm.",
        "<Video 2> is the source video for the target video edit.",
        "<Audio 1> is the synchronized audio track of <Video 1> and is referenced for the target video.",
        "<Audio 2> is the audio track reused as the target video's complete audio.",
        "<Audio 3> is the reference for the target audio's style and rhythm.",
        "<Audio 4> is an audio track partly reused in the target video."]
    assert sec["summary"] == [
        "[video editing + reference generation + audio reuse + audio reference] The target video is an edited version of "
        "<Video 2>. The target video shows <Subject 1> in a cozy cafe. It runs 5.2 seconds as a single shot. <Video 1> guides "
        "the camera movement and pacing. <Audio 1> guides the audio style. <Audio 2> is reused as the complete audio track. "
        "<Audio 3> guides the audio style. <Audio 4> is partly reused."]
    assert sec["retention_analysis"][1:] == [
        "<Subject 2> (not in any shot): attribute_transfer - selected attributes from <Video 2> are transferred onto <Subject 2>.",
        "<Video 1> (cut and pacing structure): weak_reference - serves as the structure reference for the target video.",
        "<Video 2> (source video): partially_preserved - serves as the editing source for the target video.",
        "<Audio 1>: reference - <Audio 1> (the soundtrack of <Video 1>) guides the style and rhythm of the target audio.",
        "<Audio 2>: fully_copy - <Audio 2> is reused 1:1 as the target video's complete final audio track.",
        "<Audio 3>: reference - <Audio 3> guides the style and rhythm of the target audio.",
        "<Audio 4>: partially_copy - parts of <Audio 4> are reused within the target audio track."]
    assert sec["detailed_description"][1].endswith(
        "<Subject 1> walks slowly forward. <Subject 2>, the man in a black suit, is present in the scene.")
    assert sec["overall_soundscape"] == ["Steady rain. The copied ambience layer from <Audio 4> continues throughout the target video."]
    assert sec["non_diegetic_music"] == ["Solo piano. The score follows the style of <Audio 3>."]


def test_style_picture_and_voice():
    refs = [{"kind": "picture", "role": "subject definition"}, {"kind": "picture", "role": "style reference"},
            {"kind": "audio", "role": "reference", "voice_of": 1}]
    out = W.ref2va(V, subs(source="Picture 1"), refs, B.parse("S1 waves"), 243)
    assert "<Subject 2> is the visual style shown in <Picture 2>.\n<Audio 1> is the voice-timbre reference for <Subject 1>." in out
    assert "The target video uses a cinematic live-action style. It follows the visual style of <Subject 2>." in out


def test_lengths():
    assert [W.snap_frames(n) for n in (124, 243, 250, 10)] == [124, 243, 243, 22]
    assert W.seconds(243) == "10.1" and W.seconds(124) == "5.2"


def test_section_text():
    notes = []
    out = W.t2va(V, subs(), B.parse("S1 waves"), section_text="+soundscape: A door creaks.\n=music: A lone cello.\nbogus", notes=notes)
    assert "overall_soundscape: Steady rain. A door creaks." in out and "non_diegetic_music: A lone cello." in out
    assert len(notes) == 1 and "Section line 3" in notes[0]


def test_two_of_a_kind_get_told_apart():
    s = {1: W.subject(noun="woman", outfit="in red", n=1), 2: W.subject(noun="woman", outfit="in blue", n=2)}
    out = W.t2va(dict(V, move=""), s, B.parse("S1 waves\n. S2 nods\n. S1 smiles"))
    assert "A woman in red waves. A woman in blue nods. The woman in red smiles." in out
