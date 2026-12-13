"""Several people in one clip: picture ties, positions, interaction targets, dialogue format, warnings.
Copy follows docs/superpowers/specs/2026-12-13-multi-subject-design.md (MiniMax's base and ref prompt guides)."""
from test_node import C, m, opt, raises, run

W, M = "human · woman", "human · man"
HANDS, LOOKS, WALKS = (opt("action", "hands an object to the other subject"), opt("action", "looks at the other subject"),
                       opt("action", "walks slowly forward"))
STRICT = m.CHECKS[1]


def two(mode="i2va", **over):
    kw = dict(subj1_identity=W, subj2_identity=M, s1_subj1_action=HANDS, s1_subj2_action=LOOKS)
    kw.update(over)
    return run(mode, **kw)


def test_picture_ties_every_subject():
    p = two(subj2_source="Picture 1", shots=2, s2_cut_time_s=2.5, s2_subj1_action=WALKS, s2_subj2_action=WALKS)[0]
    assert "The woman shown in <Picture 1> hands an object to the man shown in <Picture 1>." in p, p
    assert "The man looks at the woman." in p, p
    assert "[Shot 2]" in p and "The woman walks slowly forward. The man walks slowly forward." in p, p
    assert "the subject in <Picture 1>" not in p
    # a subject without a source in an image mode is new to the scene, described in full
    p = two()[0]
    assert "hands an object to a man" in p, p


def test_position_phrases():
    p = two(subj1_position="on the left", subj2_source="Picture 1", subj2_position="on the right",
            shots=2, s2_cut_time_s=2.5, s2_subj1_action=WALKS, s2_subj2_action=WALKS)[0]
    assert "The woman on the left of <Picture 1> hands an object to the man on the right of <Picture 1>." in p, p
    assert "The man on the right looks at the woman on the left." in p, p
    assert "The woman on the left walks slowly forward." in p, p
    p = run("t2va", subj1_identity=W, subj1_position="in the background", s1_subj1_action=WALKS)[0]
    assert "A woman, in the background of the frame, walks slowly forward." in p, p
    p = run("ref2va", subj1_identity=W, subj1_source="Picture 1", pic1_role="subject definition",
            subj1_position="on the left")[0]
    assert "<Subject 1>: the woman on the left of <Picture 1>." in p, p


def test_same_type_needs_positions():
    out = run("i2va", subj1_identity=W, subj2_identity=W, subj2_source="Picture 1", s1_subj1_action=WALKS)
    assert 'Subject 1 and Subject 2 are both "woman" with the same position, so H3 can\'t tell them apart.' in out[6], out[6]
    assert raises(lambda: run("i2va", check_level=STRICT, subj1_identity=W, subj2_identity=W, subj2_source="Picture 1"))
    out = run("i2va", subj1_identity=W, subj2_identity=W, subj2_source="Picture 1",
              subj1_position="on the left", subj2_position="on the right")
    assert "can't tell them apart" not in out[6], out[6]
    # Full reference: only the same picture makes them ambiguous (different pictures define different people)
    ok = run("ref2va", subj1_identity=W, subj2_identity=W, subj1_source="Picture 1", subj2_source="Picture 2",
             pic1_role="subject definition", pic2_role="subject definition")[6]
    assert "can't tell them apart" not in ok, ok
    bad = run("ref2va", subj1_identity=W, subj2_identity=W, subj1_source="Picture 1", subj2_source="Picture 1",
              pic1_role="subject definition")[6]
    assert 'Subject 1 and Subject 2 are both "woman" from <Picture 1> with the same position' in bad, bad


def test_explicit_target():
    p = run("t2va", subj1_identity=W, subj2_identity=M, subj3_identity="human · child", s1_subj1_action=HANDS,
            s1_subj1_target="Subject 3", s1_subj2_action=WALKS, s1_subj3_action=WALKS)
    assert "hands an object to a child." in p[0], p[0]
    assert "The child walks slowly forward." in p[0], p[0]
    r = run("ref2va", subj1_identity=W, subj2_identity=M, s1_subj1_action=HANDS, s1_subj1_target="Subject 2",
            s1_subj2_action=WALKS)[0]
    assert "<Subject 1> hands an object to <Subject 2>." in r, r


def test_auto_target_two_people():
    r = run("ref2va", subj1_identity=W, subj2_identity=M, s1_subj1_action=HANDS, s1_subj2_action=LOOKS)
    assert "<Subject 1> hands an object to <Subject 2>. <Subject 2> looks at <Subject 1>." in r[0], r[0]
    assert "the other subject" not in r[0]


def test_auto_target_ambiguous_warns():
    out = run("t2va", subj1_identity=W, subj2_identity=M, subj3_identity="human · child", s1_subj1_action=HANDS)
    assert "hands an object to the other subject" in out[0]
    assert ('Shot 1: Subject 1\'s action points at "the other subject", but 2 other subjects are in this shot. '
            "Pick who it's toward.") in out[6], out[6]
    out = run("t2va", subj1_identity=W, s1_subj1_action=HANDS)
    assert 'Shot 1: Subject 1\'s action points at "the other subject", but nobody else is in this shot.' in out[6], out[6]


def test_target_problems_warn():
    w = run("t2va", subj1_identity=W, subj2_identity=M, s1_subj1_action=HANDS, s1_subj1_target="Subject 1")[6]
    assert "Shot 1: Subject 1's action is toward themselves." in w, w
    w = run("t2va", subj1_identity=W, subj2_identity=M, s1_subj1_action=HANDS, s1_subj1_target="Subject 3")[6]
    assert "Shot 1: Subject 1's action is toward Subject 3, who has no identity." in w, w
    w = run("t2va", subj1_identity=W, subj2_identity=M, s1_subj2_here=False, s1_subj1_action=HANDS,
            s1_subj1_target="Subject 2")[6]
    assert "Shot 1: Subject 1's action is toward Subject 2, who isn't in this shot." in w, w


def test_target_introduces_once():
    # subject 2 is first named inside subject 1's sentence, so its own sentence uses the short name
    p = run("t2va", subj1_identity=W, subj2_identity=M, subj2_attire=opt("attire", "formal black suit"),
            s1_subj1_action=HANDS, s1_subj2_action=LOOKS)[0]
    assert p.count("black suit") == 1, p
    assert "hands an object to a man in a formal black suit. The man looks at the woman." in p, p


def test_dialogue_base_format():
    p = two(subj2_source="Picture 1", subj2_voice="deep, steady", s1_speaker="S2", s1_dialogue_line="Thank you.",
            shots=2, s2_cut_time_s=2.5, s2_speaker="S2", s2_dialogue_line="Goodbye.")[0]
    assert "The man with a deep, steady voice (S2) says: <d>[English] Thank you.</d>" in p, p
    assert "The man (S2) says: <d>[English] Goodbye.</d>" in p, p
    p = two(s1_speaker="S1", s1_dialogue_line="Here.")[0]
    assert "The woman (S1) says: <d>[English] Here.</d>" in p, p


def test_dialogue_ref_format():
    p = run("ref2va", subj1_identity=W, subj2_identity=M, subj2_voice="casual young male", s1_subj1_action=WALKS,
            s1_speaker="S2", s1_dialogue_line="Hey!", shots=2, s2_cut_time_s=2.5, s2_speaker="S2",
            s2_dialogue_line="Wait.")[0]
    assert "<Subject 2> (S2) says in a casual young male voice, <d>[English] Hey!</d>" in p, p
    assert "<Subject 2> (S2) says, <d>[English] Wait.</d>" in p, p


def test_joint_and_undefined_speakers():
    p = two(s1_speaker="S1,S2", s1_dialogue_line="Wait for us!")[0]
    assert "The woman and the man (S1,S2) say together: <d>[English] Wait for us!</d>" in p, p
    r = run("ref2va", subj1_identity=W, subj2_identity=M, s1_speaker="S1,S2", s1_dialogue_line="Now!")[0]
    assert "<Subject 1> and <Subject 2> (S1,S2) say together, <d>[English] Now!</d>" in r, r
    out = run("t2va", subj1_identity=W, s1_speaker="S3", s1_dialogue_line="Hello.")
    assert "(S3) says: <d>[English] Hello.</d>" in out[0], out[0]
    assert "Shot 1: S3 speaks, but Subject 3 has no identity." in out[6], out[6]


def test_speaker_not_in_shot_is_a_note():
    kw = dict(subj1_identity=W, subj2_identity=M, s1_subj2_here=False, s1_speaker="S2", s1_dialogue_line="Over here.")
    out = run("t2va", **kw)
    assert ("Shot 1: S2 speaks, but Subject 2 isn't in this shot. Tick them in, or say in the extra text that the "
            "voice is off-screen.") in out[6], out[6]
    assert not raises(lambda: run("t2va", check_level=STRICT, **kw))


def test_image_mode_source_out_of_range():
    w = two(subj2_source="Picture 3")[6]
    assert "Subject 2 comes from <Picture 3>, but i2va only has <Picture 1>." in w, w
    w = two("fl2va", subj2_source="Picture 2")[6]
    assert "only has" not in w, w
    p = two("fl2va", subj2_source="Picture 2")[0]
    assert "the man shown in <Picture 2>" in p, p


def test_missing_voices_key_still_loads():
    orig = m.cfg
    m.cfg = lambda: {k: v for k, v in orig().items() if k != "voices"}  # a user's own older options file
    try:
        assert m.H3PromptBuilder.INPUT_TYPES()["optional"]["subj1_voice"] == (["(none)"],)
        assert "(S1) says: " in run("t2va", subj1_identity=W, s1_speaker="S1", s1_dialogue_line="Hi.")[0]
    finally:
        m.cfg = orig


def test_one_position_is_not_enough():
    out = two(subj1_position="on the left", subj2_identity=W, subj2_source="Picture 1")
    assert ('Subject 1 and Subject 2 are both "woman", but only one has a position, so H3 can\'t tell them apart. '
            "Set a position for each.") in out[6], out[6]
    w = run("ref2va", subj1_identity=W, subj2_identity=W, subj1_source="Picture 1", subj2_source="Picture 1",
            pic1_role="subject definition", subj2_position="on the right")[6]
    assert 'are both "woman" from <Picture 1>, but only one has a position' in w, w


def test_untied_subject_gets_a_note():
    note = ("Subject 2 has no source, so it's written as someone new to the scene. If they're already in "
            "<Picture 1>, set their source to that picture.")
    out = two()
    assert note in out[6], out[6]
    assert not raises(lambda: two(check_level=STRICT))
    assert "has no source" not in two(subj2_source="Picture 1")[6]
    assert "has no source" not in run("t2va", subj1_identity=W, subj2_identity=M)[6]
    assert "If they're already in <Picture 1> or <Picture 2>" in two("fl2va")[6]


def test_subject1_keeps_its_picture():
    out = run("i2va", subj1_identity=W, subj1_source="Picture 2", s1_subj1_action=WALKS)  # left over from Full reference
    assert "The woman shown in <Picture 1> walks slowly forward." in out[0], out[0]
    assert "Subject 1's source <Picture 2> isn't in i2va, so they stay tied to <Picture 1>." in out[6], out[6]
    assert not raises(lambda: run("i2va", check_level=STRICT, subj1_identity=W, subj1_source="Picture 2"))


def test_new_widgets_appended():
    names = list(m.H3PromptBuilder.INPUT_TYPES()["optional"])
    new = [f"subj{j}_{a}" for j in (1, 2, 3) for a in ("position", "voice")] + \
          [f"s{i}_subj{j}_target" for i in (1, 2, 3) for j in (1, 2, 3)]
    assert names[-len(new):] == new, names[-20:]
    assert m.POSITIONS[0] == "(none)" and m.TARGETS == ["(auto)", "Subject 1", "Subject 2", "Subject 3"]
    assert C["voices"][0] == "(none)" and "casual young male" in C["voices"]


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
