"""Wording 3: a person's build and proportions lead their look, what they wear is said to fit that build, each later shot
says the body again, and a pile of look details gets a note. Wording 2 and earlier keep their text.
Runs without ComfyUI:  python tests/test_bodies.py"""
import json

from test_cast import COAT, H, W, M, DOG, core, run, desc, st

BODY = dict(subj1_build="heavyset", subj1_proportions="a barrel chest and thin legs")


def three(wording=3, **vals):
    s = st(shots=3, wording=wording, s1_subj1_here=True, s2_subj1_here=True, s3_subj1_here=True, s2_cutp="0.33", s3_cutp="0.66", **vals)
    s["packs"] = ["general", "bodies"]
    return s


def test_body_comes_first_and_clothes_fit_it():
    out = run(three(subj1_attire=COAT, subj1_hair="short black hair", **BODY))[0]
    assert "A heavyset woman with a barrel chest and thin legs, with short black hair, in a long red wool coat, the clothes fitted to that build, walks" in out, out


def test_each_later_shot_says_the_body_again():
    out = run(three(subj1_attire=COAT, **BODY))[0]
    assert out.count("The woman, still heavyset, with a barrel chest and thin legs, walks") == 2, out
    out = run(three(subj1_build="towering"))[0]
    assert "A towering woman walks" in out and out.count("The woman, still towering, walks") == 2, out
    out = run(three(subj1_proportions="very long arms that hang past the knees"))[0]
    assert "A woman with very long arms that hang past the knees walks" in out and out.count("The woman, still with very long arms") == 2, out


def test_ordinary_people_keep_their_text():
    for vals in ({}, {"subj1_attire": COAT, "subj1_hair": "short black hair", "subj1_marks": "round glasses"}):
        assert run(three(**vals))[0] == run(three(wording=2, **vals))[0], vals


def test_wording_2_ignores_the_new_rules():
    out = run(three(wording=2, subj1_attire=COAT, **BODY))[0]
    assert "fitted" not in out and "still" not in out and "barrel" not in out, out
    assert "A heavyset woman in a long red wool coat walks" in out, out


def test_only_people_have_a_body():
    out = run(three(subj1_identity=DOG, **BODY))[0]
    assert "heavyset" not in out and "barrel" not in out, out


def test_full_reference():
    s = st(mode="ref2va", shots=2, wording=3, subj1_attire=COAT, s1_subj1_here=True, s2_subj1_here=True, s2_cutp="0.5", **BODY)
    out = run(s)[0]
    assert "<Subject 1> is a heavyset woman with a barrel chest and thin legs, in a long red wool coat, the clothes fitted to that build." in out, out
    assert "<Subject 1>, still heavyset, with a barrel chest and thin legs, walks" in out, out
    # someone taken from a picture keeps the body the picture shows: nothing said again
    s["vals"].update(subj1_source="Picture 1", pic1_role="subject definition")
    assert "still" not in run(s)[0]


def test_someone_in_an_input_picture_is_not_described_again():
    s = three(**BODY)
    s["ui"]["mode"] = "i2va"
    assert "still" not in run(s)[0]


def test_a_pile_of_look_details_gets_a_note():
    note = "Subject 1 has 4 look details on top of their build"
    many = dict(subj1_attire=COAT, subj1_hair="short black hair", subj1_marks="round glasses", subj1_palette="dark tones")
    assert note in run(three(**BODY, **many))[6]
    assert note not in run(three(**many))[6]  # no build: nothing to soften
    assert "look details" not in run(three(**BODY, subj1_attire=COAT, subj1_hair="short black hair"))[6]
    assert "look details" not in run(three(wording=2, **BODY, **many))[6]


def test_the_bodies_pack_is_on_for_new_nodes():
    packs = {p["id"]: p for p in core.packs_mod.index()["packs"]}
    assert packs["bodies"]["default"] is True
    c = core.cfg_for(["bodies"])
    assert len([o for o in core.cast_options(c, "proportions") if o]) >= 20
    assert "towering" in core.cast_options(c, "build") and "towering" not in core.cast_options(core.cfg(), "build")


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
