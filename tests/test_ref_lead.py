"""Wording 4: someone whose source is a picture or a video kept fully or partly takes their look from it. No words about
their body or look compete with it; a partly kept look still writes the wardrobe, as a change; a loose reference keeps the
words. A node saved with wording 3 keeps its text. Runs without ComfyUI:  python tests/test_ref_lead.py"""
from test_cast import COAT, W, DOG, run, st

LOOK = dict(subj1_build="heavyset", subj1_proportions="a barrel chest and thin legs", subj1_hair="short black hair",
            subj1_marks="round glasses", subj1_palette="dark tones", subj1_attire=COAT, subj1_age="middle-aged", subj1_state="smiling faintly")


def ref(retention="fully_preserved", wording=4, src="Picture 1", **vals):
    v = dict(LOOK, subj1_source=src, pic1_role="subject definition", subj1_retention=retention)
    v.update(vals)
    return st(mode="ref2va", shots=2, wording=wording, s1_subj1_here=True, s2_subj1_here=True, s2_cutp="0.5", **v)


def test_fully_kept_is_named_by_the_picture_alone():
    out, notes = (lambda r: (r[0], r[6]))(run(ref()))
    assert "<Subject 1> is the woman in <Picture 1>.\n" in out, out
    for w in ("heavyset", "barrel", "short black hair", "round glasses", "dark tones", "red wool coat", "middle-aged"):
        assert w not in out, (w, out)
    assert "[Shot 1] Wide establishing shot: in a misty forest. <Subject 1>, smiling faintly, walks" in out, out
    assert "exactly as it appears. Where the words and <Picture 1> differ, follow <Picture 1>." in out, out
    assert ("Subject 1 takes their look from <Picture 1>, so their age, build, proportions, hair, marks, colours and wardrobe "
            "are not written.") in notes, notes
    assert "set Reference size to Max" in notes


def test_partly_kept_changes_only_the_clothes():
    out, notes = (lambda r: (r[0], r[6]))(run(ref("partially_preserved")))
    assert "<Subject 1> is the woman in <Picture 1>, now in a long red wool coat.\n" in out, out
    assert "heavyset" not in out and "short black hair" not in out
    assert "hair, marks and colours are not written" in notes and "wardrobe" not in notes, notes


def test_a_loose_reference_keeps_the_words():
    for mk in ("attribute_transfer", "weak_reference"):
        assert run(ref(mk))[0] == run(ref(mk, wording=3))[0], mk


def test_position_and_video_sources():
    out = run(ref(subj1_position="on the left"))[0]
    assert "<Subject 1> is the woman on the left of <Picture 1>.\n" in out, out
    out = run(ref(src="Video 1", video1_role="structure reference"))[0]
    assert "<Subject 1> is the woman in <Video 1>.\n" in out and "follow <Video 1>." in out, out


def test_nothing_set_means_no_note_and_non_people_too():
    bare = st(mode="ref2va", wording=4, s1_subj1_here=True, subj1_source="Picture 1", pic1_role="subject definition")
    assert "not written" not in run(bare)[6]
    fox = ref(subj1_identity=DOG)
    out = run(fox)[0]
    assert "red wool coat" not in out and "is the " in out, out


def test_wording_3_keeps_its_text():
    out = run(ref(wording=3))[0]
    assert "short black hair" in out and "follow <Picture 1>" not in out, out


def test_described_in_words_is_unchanged():
    words = dict(LOOK)
    a = st(mode="ref2va", shots=2, wording=4, s1_subj1_here=True, s2_subj1_here=True, s2_cutp="0.5", **words)
    b = st(mode="ref2va", shots=2, wording=3, s1_subj1_here=True, s2_subj1_here=True, s2_cutp="0.5", **words)
    assert run(a)[0] == run(b)[0]


def test_prompt_edited_by_hand_is_sent_as_it_is():
    s = ref()
    s["edit"] = {"text": "My own prompt.", "base": "x"}
    out = run(s)
    assert out[0] == "My own prompt." and "edited by hand" in out[6], out[6]
    for bad in ({"text": "  \n"}, {"text": 3}, "My own prompt.", None):  # no edit: the generated prompt
        s["edit"] = bad
        assert run(s)[0] == run(ref())[0], bad


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
