"""Flexible shots: several actions in order, what changes about someone between shots, transitions other than a cut,
and a field that holds the user's own words. All of it sits on fields only the editor saves, so a node saved before
them keeps its text.  Runs without ComfyUI:  python tests/test_flex.py"""
import importlib
import json

from _load import load_core, load_package, PKG

core = load_core()
load_package()
ui = importlib.import_module(PKG + ".h3_ui")
Node = ui.H3PromptBuilderUI
IDS = core.flat(core.cfg()["subjects"]["identity"])
WOMAN, MAN = (next(o for o in IDS if o.endswith(core.SEP + x)) for x in ("woman", "man"))
WALK, SIT, SMILE = "locomotion · walks slowly forward", "stillness · sits and watches", "emotive · smiles faintly"


def st(mode="t2va", shots=1, wording=core.WORDING_MAX, typed=None, **vals):
    base = {"subj1_identity": WOMAN, "s1_subj1_here": True, "s2_subj1_here": True, "s3_subj1_here": True}
    base.update(vals)
    s = {"v": 1, "wording": wording, "ui": {"mode": mode, "len": 243, "lenMode": "preset", "shots": shots}, "vals": base, "vary": []}
    if typed is not None:
        s["typed"] = typed
    return s


def run(s, level=0):
    return Node().run(json.dumps(s), 3, core.PICK_MODES[0], core.CHECKS[level])


def test_actions_in_order():
    out = run(st(s1_subj1_action=WALK, s1_subj1_action2=SIT, s1_subj1_action3=SMILE))
    assert "A woman walks slowly forward, then sits and watches, then smiles faintly." in out[0], out[0]
    # an empty place in the row is passed over; the first may be empty too
    out = run(st(s1_subj1_action=WALK, s1_subj1_action3=SMILE))
    assert "A woman walks slowly forward, then smiles faintly." in out[0], out[0]
    out = run(st(s1_subj1_action="", s1_subj1_action2=SIT))
    assert "A woman sits and watches." in out[0], out[0]


def test_directions_stay_with_the_first_action():
    out = run(st(s1_subj1_action=WALK, s1_subj1_posture="stands upright", s1_subj1_action2=SIT))
    assert "A woman walks slowly forward and stands upright, then sits and watches." in out[0], out[0]


def test_other_subject_in_a_later_action():
    out = run(st(subj2_identity=MAN, s1_subj2_here=True, s1_subj1_action=WALK,
                 s1_subj1_action2="interaction · looks at the other subject"))
    assert "walks slowly forward, then looks at the man." in out[0], out[0]
    # nobody to point at: the same stop as for a first action
    out = run(st(s1_subj1_action=WALK, s1_subj1_action2="interaction · looks at the other subject"))
    assert "nobody else is in this shot" in out[6], out[6]


def test_changes_between_shots():
    out = run(st(shots=2, s1_subj1_action=WALK, s2_subj1_action=SIT, s2_subj1_now_attire="human · in a yellow raincoat",
                 s2_subj1_now_state="human · looking exhausted", s2_subj1_now_prop="human · holding a steaming cup",
                 s2_subj1_now_position="on the left"))
    assert ("The woman, now in a yellow raincoat, looking exhausted, holding a steaming cup, on the left of the frame, "
            "sits and watches.") in out[0], out[0]
    # one change, and nothing else to say: the sentence is still written
    out = run(st(shots=2, s1_subj1_action=WALK, s2_subj1_action="", s2_subj1_now_state="human · looking exhausted"))
    assert "The woman, now looking exhausted, is present in the scene." in out[0], out[0]
    # full reference: after the label
    out = run(st(mode="ref2va", shots=2, s1_subj1_action=WALK, s2_subj1_action=SIT, s2_subj1_now_state="human · looking exhausted"))
    assert "<Subject 1>, now looking exhausted, sits and watches." in out[0], out[0]


def test_a_change_in_the_first_shot_someone_is_in_is_left_out_with_a_note():
    out = run(st(s1_subj1_action=WALK, s1_subj1_now_state="human · looking exhausted"))
    assert "now" not in out[0] and "Shot 1: Subject 1's changes are left out, because this is the first shot they are in." in out[6], out
    out = run(st(shots=2, s1_subj1_here=False, s2_subj1_action=WALK, s2_subj1_now_state="human · looking exhausted"))
    assert "now" not in out[0] and "Shot 2: Subject 1's changes are left out" in out[6], out


def test_transitions():
    for value, words in (("cross-dissolve", "the shot cross-dissolves to"), ("fade", "the shot fades to"), ("wipe", "the shot wipes to"),
                         ("", "the camera cuts to"), ("cut", "the camera cuts to"), ("spin", "the camera cuts to"), (7, "the camera cuts to")):
        out = run(st(shots=2, s2_trans=value, s2_composition="close-up"))
        assert f"[Shot 2] At 00:05.100, {words} a close-up" in out[0], (value, out[0])
    out = run(st(shots=2, s2_trans="fade", s2_composition=""))
    assert "the shot fades to a new view" in out[0], out[0]


def test_own_words_are_written_where_the_option_would_be():
    out = run(st(typed=["s1_subj1_action", "s1_setting"], s1_subj1_action="pours tea into two small glasses", s1_setting="a rooftop garden in Lahore"))
    assert "a rooftop garden in Lahore." in out[0] and "A woman pours tea into two small glasses." in out[0], out[0]
    assert out[6] == "No problems found.", out[6]


def test_own_words_are_checked_as_typed_text():
    s = st(typed=["s1_subj1_action", "s1_setting", "s9_nothing", 4], s1_subj1_action="walks without a coat", s1_setting="a rooftop garden")
    out = run(s)
    assert 'Shot 1 Subject 1 action says "without".' in out[6], out[6]
    assert "Shot 1 setting" not in out[6], out[6]
    try:
        run(s, 1)
    except ValueError as e:
        assert "without" in str(e)
    else:
        raise AssertionError("a strict run went on")
    # the same words in a field that is not marked as typed: no note (an option's words are not the user's)
    assert run(st(s1_subj1_action="walks without a coat"))[6] == "No problems found."


def test_what_the_shot_is_of():
    two = dict(subj2_identity=MAN, s1_subj2_here=True, s2_subj2_here=True, s1_subj1_action=WALK, s2_subj2_action=SIT)
    out = run(st(shots=2, s1_composition="medium shot", s1_of="Subject 1", s2_composition="close-up", s2_of="Subject 2", **two))
    assert "[Shot 1] Cinematic live-action. Medium shot of the woman: " in out[0], out[0]
    assert "the camera cuts to a close-up of the man: " in out[0], out[0]
    # own words, and a transition before it
    out = run(st(shots=2, typed=["s2_of"], s2_trans="fade", s2_composition="close-up", s2_of="steam rising from the sliced bread"))
    assert "the shot fades to a close-up of steam rising from the sliced bread: " in out[0], out[0]
    # no framing: "a shot of"
    out = run(st(shots=2, s1_composition="", s1_of="Subject 1", s2_composition="", s2_of="Subject 1", s1_subj1_action=WALK))
    assert "A shot of the woman: " in out[0] and "the camera cuts to a shot of the woman: " in out[0], out[0]
    # full reference: the label
    out = run(st(mode="ref2va", s1_composition="close-up", s1_of="Subject 1", s1_subj1_action=WALK))
    assert "[Shot 1] Close-up of <Subject 1>: " in out[0], out[0]
    # the shot is of someone it has nothing else to say about: no "The shot shows" after it
    out = run(st(shots=2, s1_subj1_action=WALK, s2_subj1_action="", s2_composition="close-up", s2_of="Subject 1"))
    assert "a close-up of the woman" in out[0] and "The shot shows" not in out[0], out[0]


def test_a_shot_of_someone_who_is_not_there_is_left_out_with_a_note():
    out = run(st(shots=2, s2_subj1_here=False, s2_composition="close-up", s2_of="Subject 1"))
    assert "close-up of" not in out[0] and "Shot 2 is a shot of Subject 1, who isn't in this shot, so the framing names nobody." in out[6], out
    out = run(st(s1_composition="close-up", s1_of="Subject 3"))
    assert "close-up of" not in out[0] and "Shot 1 is a shot of Subject 3, who isn't in this shot" in out[6], out


def line(i, k, who, text, **more):
    d = {f"s{i}_l{k}_who": who, f"s{i}_l{k}_text": text}
    d.update({f"s{i}_l{k}_{a}": b for a, b in more.items()})
    return d


def test_how_a_line_is_said():
    out = run(st(**line(1, 1, "1", "Watch your dog!", verb="shouts", tone="with light annoyance")))
    assert "The woman (S1) shouts with light annoyance: <d>[English] Watch your dog!</d>" in out[0], out[0]
    out = run(st(subj1_voice="deep, steady", **line(1, 1, "1", "Hello.", tone=" at an easy pace \n")))
    assert "The woman with a deep, steady voice (S1) says at an easy pace: <d>[English] Hello.</d>" in out[0], out[0]
    # full reference: after the voice
    out = run(st(mode="ref2va", subj1_voice="deep, steady", **line(1, 1, "1", "Hello.", tone="with an amused cadence")))
    assert "<Subject 1> (S1) says in a deep, steady voice with an amused cadence, <d>[English] Hello.</d>" in out[0], out[0]
    # together
    out = run(st(subj2_identity=MAN, s1_subj2_here=True, **line(1, 1, "1,2", "Wait for us!", verb="shouts", tone="urgently")))
    assert "The woman and the man (S1,S2) shout together urgently, <d>[English] Wait for us!</d>" in out[0], out[0]
    # a voiceover keeps the guide's exact phrase: no delivery
    out = run(st(**line(1, 1, "1", "I remember.", off=True, tone="urgently")))
    assert "says in an off-screen voiceover: <d>" in out[0] and "urgently" not in out[0], out[0]
    # it is typed text: a negative is reported
    out = run(st(**line(1, 1, "1", "Hello.", tone="without any hurry")))
    assert 'Shot 1, line 1 delivery says "without".' in out[6], out[6]


def test_saved_nodes_keep_their_text():
    """The classic node never sends these fields, and a wording-1 state that somehow held them writes nothing new."""
    vals = dict(s1_subj1_action=WALK, s1_subj1_action2=SIT, s2_trans="fade", s2_subj1_now_state="human · looking exhausted", s2_cut="5.0",
                s1_of="Subject 1", s2_of="Subject 1", s1_l1_tone="urgently", s1_dialogue_line="Hello.", s1_speaker="S1")
    out = run(st(shots=2, wording=0, **vals))
    assert "then" not in out[0] and "fades" not in out[0] and "now" not in out[0] and " of the woman" not in out[0] and "urgently" not in out[0], out[0]


if __name__ == "__main__":
    tests = [f for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed")
