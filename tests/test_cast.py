"""The cast under wording 2: more ways to describe a person, the full first mention and the short name after it, one
group sentence for people who first appear together, background extras.  Runs without ComfyUI:  python tests/test_cast.py"""
import importlib
import json
import re

from _load import load_core, load_package, PKG

core = load_core()
load_package()
ui = importlib.import_module(PKG + ".h3_ui")
Node = ui.H3PromptBuilderUI
SEP = core.SEP
W, M, CHILD, DOG = "human" + SEP + "woman", "human" + SEP + "man", "human" + SEP + "child", "animal" + SEP + "stray dog"
H = "human" + SEP
COAT, SUIT, RAIN = H + "in a long red wool coat", H + "in a formal black suit", H + "in a yellow raincoat"
SMILE, CUP = H + "smiling faintly", H + "holding a steaming cup"
WALKS, SITS, LOOKS, WAITS = ("locomotion" + SEP + "walks slowly forward", "stillness" + SEP + "sits and watches",
                             "interaction" + SEP + "looks at the other subject", "stillness" + SEP + "waits patiently")
NEW = ("age", "build", "hair", "mood", "palette", "marks", "accent")


def st(mode="t2va", shots=1, wording=2, **vals):
    """Subject 1 a woman who walks; every shot's actions default to walking."""
    base = {"subj1_identity": W}
    for i in range(1, 4):
        for j in range(1, 4):
            base[f"s{i}_subj{j}_action"] = WALKS
    base.update(vals)
    s = {"v": 1, "ui": {"mode": mode, "len": 243, "lenMode": "preset", "shots": shots}, "vals": base, "vary": []}
    if wording:
        s["wording"] = wording
    return s


def run(s, level=0):
    return Node().run(json.dumps(s), 3, core.PICK_MODES[0], core.CHECKS[level])


def desc(s):
    out = run(s)[0]
    if "\ndetailed_description:\n" in out:  # wording-2 Full reference: the label on its own line, then a line per shot
        return out.split("\ndetailed_description:\n")[1].split("\n\n")[0]
    return next(x for x in out.split("\n") if "description: " in x)


def raises(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


def with_cfg(change, fn):
    """Run fn() with the options file changed in memory by change(dict)."""
    real = core.cfg

    def fake():
        c = real()
        change(c)
        return c
    core.cfg = fake
    try:
        return fn()
    finally:
        core.cfg = real


def person(j, **a):
    return {f"subj{j}_{k}": x for k, x in a.items()}


def join(*ds):
    out = {}
    for d in ds:
        out.update(d)
    return out


TRIO = join(person(1, identity=W, position="on the left"), person(2, identity=M, position="in the center", source="Picture 1"),
            person(3, identity=CHILD, position="on the right", source="Picture 1"))


def test_cast_options():
    cast = core.cfg()["cast"]
    assert cast["age"] == ["", "teenage", "twenty-something", "thirty-something", "middle-aged", "sixty-something", "elderly"]
    assert cast["extras_doing"][0] == "go about their business" and "" not in cast["extras_doing"]
    for k in NEW + ("extras",):
        assert cast[k][0] == "" and len(cast[k]) > 5, k
        assert core.cast_options(core.cfg(), k) == cast[k]
    assert core.CAST == {k: cast[k] for k in core.CAST}, "the built-in lists are the file's"
    assert core.cast_options({"cast": {"age": {"": 1, "old": 2, "young": 0}}}, "age") == ["", "old", "young"]


def test_full_description_order():
    full = dict(person(1, age="middle-aged", build="slim", appearance=H + "tall", attire=COAT, hair="short black hair", marks="round glasses",
                       palette="dark tones", state=SMILE, mood="cheerful", prop=CUP))
    want = ("a middle-aged slim tall woman in a long red wool coat with short black hair, with round glasses, dressed in dark tones, "
            "smiling faintly, in a cheerful mood, holding a steaming cup")
    assert core.full2(join({"subj1_identity": W}, full), 1) == want
    assert core.cap(want) + ", walks slowly forward." in desc(st(**full)), desc(st(**full))
    # each part on its own; the article follows the first word; "in an irritated mood"
    for vals, text in ((person(1, age="elderly"), "an elderly woman"), (person(1, hair="grey hair"), "a woman with grey hair"),
                       (person(1, marks="freckles"), "a woman, with freckles"), (person(1, palette="earth tones"), "a woman, dressed in earth tones"),
                       (person(1, mood="irritated"), "a woman, in an irritated mood"), (person(1, build="stocky"), "a stocky woman"),
                       (person(1, age="elderly", appearance=H + "elderly"), "an elderly woman"), ({}, "a woman")):
        assert core.full2(join({"subj1_identity": W}, vals), 1) == text, (text, core.full2(join({"subj1_identity": W}, vals), 1))
    # with no new field it is the description it always was
    assert "A tall woman in a long red wool coat, smiling faintly, walks slowly forward." in desc(st(**person(1, appearance=H + "tall", attire=COAT, state=SMILE)))


def test_short_name_adds_a_detail_only_when_needed():
    # nobody else is a woman: no position in the short name, even though one is set
    d = desc(st(shots=2, **join(person(1, position="on the left", attire=COAT), person(2, identity=M, position="on the right"))))
    assert "[Shot 2]" in d and "The woman walks slowly forward. The man walks slowly forward." in d.split("[Shot 2]")[1], d
    two = lambda a, b: join({"subj1_identity": W, "subj2_identity": W}, person(1, **a), person(2, **b))  # noqa: E731
    for a, b, na, nb in (({"position": "on the left"}, {"position": "on the right"}, "the woman on the left", "the woman on the right"),
                         ({"attire": COAT}, {"attire": RAIN}, "the woman in a long red wool coat", "the woman in a yellow raincoat"),
                         ({"hair": "short black hair"}, {"hair": "grey hair"}, "the woman with short black hair", "the woman with grey hair"),
                         ({"appearance": H + "tall"}, {"appearance": H + "petite"}, "the tall woman", "the petite woman"),
                         ({"age": "middle-aged"}, {"age": "elderly"}, "the middle-aged woman", "the elderly woman"),
                         # the first detail in the order position, wardrobe, hair, look, age that the other one does not share
                         ({"position": "on the left", "attire": COAT}, {"position": "on the left", "attire": RAIN},
                          "the woman in a long red wool coat", "the woman in a yellow raincoat"),
                         ({"position": "on the left", "attire": COAT, "hair": "grey hair"}, {"attire": COAT},
                          "the woman on the left", "the woman"),
                         ({"attire": COAT, "age": "elderly"}, {"attire": COAT, "hair": "grey hair"}, "the elderly woman", "the woman with grey hair"),
                         ({}, {}, "the woman", "the woman")):
        kw = two(a, b)
        assert [core.short2(kw, 1, [1, 2]), core.short2(kw, 2, [1, 2])] == [na, nb], (a, b, core.short2(kw, 1, [1, 2]), core.short2(kw, 2, [1, 2]))
    # a third person of another kind changes nothing; someone with no identity is nobody
    kw = join(two({"position": "on the left"}, {}), person(3, identity=M, position="on the left"))
    assert core.short2(kw, 3, [1, 2, 3]) == "the man" and core.short2(kw, 1, [1, 2, 3]) == "the woman on the left"
    assert core.short2(two({"position": "on the left"}, {}), 1, [1]) == "the woman"
    # in the prompt: later mentions and speaker lines use it
    d = desc(st(shots=2, **join(two({"attire": COAT, "voice": "calm, low"}, {"attire": RAIN}), {"s2_l1_who": "1", "s2_l1_text": "Hello."})))
    assert "The woman in a long red wool coat walks slowly forward. The woman in a yellow raincoat walks slowly forward." in d.split("[Shot 2]")[1], d
    assert "The woman in a long red wool coat with a calm, low voice (S1) says: <d>[English] Hello.</d>" in d, d


def test_two_people_who_read_the_same_warn():
    out = run(st("i2va", subj2_identity=W, subj2_source="Picture 1"))
    msg = 'Subject 1 and Subject 2 would both read "the woman". Give one of them a position or a different wardrobe.'
    assert msg in out[6] and "can't tell them apart" not in out[6], out[6]
    assert raises(lambda: run(st("i2va", subj2_identity=W, subj2_source="Picture 1"), 1))
    # one of them has a detail, the other is still only "the woman"
    out = run(st("t2va", subj2_identity=W, subj1_position="on the left"))
    assert 'Subject 2 reads "the woman", and Subject 1 is a woman too. Give Subject 2 a position or a different wardrobe.' in out[6], out[6]
    assert "would both read" not in out[6], out[6]
    # any distinguishing detail settles it: a position each, or one wardrobe each
    for vals in (dict(subj1_position="on the left", subj2_position="on the right"), dict(subj1_attire=COAT, subj2_attire=RAIN),
                 dict(subj1_hair="grey hair", subj2_position="on the left")):
        out = run(st("t2va", subj2_identity=W, **vals))
        assert "would both read" not in out[6] and "is a woman too" not in out[6] and "can't tell them apart" not in out[6], out[6]
    # three who read the same: every pair
    out = run(st("t2va", subj2_identity=W, subj3_identity=W))
    assert [n for n in out[6].split("\n") if "would both read" in n] == [
        f'- Subject {a} and Subject {b} would both read "the woman". Give one of them a position or a different wardrobe.' for a, b in ((1, 2), (1, 3), (2, 3))], out[6]
    # Full reference keeps <Subject N> and its own rule; the earlier wording keeps its text
    out = run(st("ref2va", subj2_identity=W, subj1_source="Picture 1", subj2_source="Picture 1", pic1_role="subject definition"))
    assert 'Subject 1 and Subject 2 are both "woman" from <Picture 1> with the same position' in out[6] and "would both read" not in out[6], out[6]
    out = run(st("i2va", wording=None, subj2_identity=W, subj2_source="Picture 1"))
    assert "with the same position, so H3 can't tell them apart" in out[6] and "would both read" not in out[6], out[6]
    assert "would both read" not in run(st("t2va", subj2_identity=W), 2)[6]  # checks off


def test_picture_group_sentence():
    d = desc(st("i2va", **TRIO))
    assert ("The three people shown in <Picture 1> keep their appearance and clothing: the woman on the left, the man in the center "
            "and the child on the right. The woman walks slowly forward. The man walks slowly forward. The child walks slowly forward.") in d, d
    assert d.count("<Picture 1>") == 1, d  # each person is tied to the picture once
    d = desc(st("i2va", subj2_identity=M, subj2_source="Picture 1"))
    assert "The two people shown in <Picture 1> keep their appearance and clothing: the woman and the man. The woman walks" in d, d
    # someone who is not a person: "figures"; nobody who wears anything: no clothing
    d = desc(st("i2va", subj2_identity=DOG, subj2_source="Picture 1", subj2_position="on the right"))
    assert "The two figures shown in <Picture 1> keep their appearance and clothing: the woman and the stray dog on the right. The woman walks" in d, d
    d = desc(st("i2va", subj1_identity=DOG, subj2_identity="animal" + SEP + "black cat", subj2_source="Picture 1"))
    assert "The two figures shown in <Picture 1> keep their appearance: the stray dog and the black cat." in d, d
    # what the picture already shows is not described again: no look, wardrobe, hair, colours, marks, age or build
    look = join(person(1, age="elderly", build="slim", appearance=H + "tall", attire=COAT, hair="grey hair", palette="dark tones", marks="freckles"),
                person(2, identity=M, source="Picture 1", attire=SUIT, hair="a short beard", age="teenage"))
    d = desc(st("i2va", **look))
    assert "The two people shown in <Picture 1> keep their appearance and clothing: the woman and the man. The woman walks" in d, d
    for word in ("elderly", "slim", "tall", "coat", "grey", "dark tones", "freckles", "suit", "beard", "teenage"):
        assert word not in d, (word, d)
    # two of the same kind: the detail that tells them apart is in the list, with the position where there is one
    d = desc(st("i2va", **join(person(1, attire=COAT, position="on the left"), person(2, identity=W, source="Picture 1", attire=RAIN, position="on the left"))))
    assert "clothing: the woman in a long red wool coat on the left and the woman in a yellow raincoat on the left. The woman in a long red wool coat walks" in d, d
    d = desc(st("i2va", **join(person(1, position="on the left"), person(2, identity=W, source="Picture 1", position="on the right"))))
    assert "clothing: the woman on the left and the woman on the right. The woman on the left walks" in d, d
    # the last-frame mode and the second picture of first + last
    d = desc(st("fl2va", **join(person(1, source="Picture 2"), person(2, identity=M, source="Picture 2"))))
    assert "The two people shown in <Picture 2> keep their appearance and clothing: the woman and the man." in d, d
    assert "The two people shown in <Picture 1> keep" in desc(st("l2va", subj2_identity=M, subj2_source="Picture 1"))


def test_text_group_sentence_and_semicolons():
    assert core.listing(["A", "B"]) == "A and B" and core.listing(["A", "B", "C"]) == "A, B and C" and core.listing(["A"]) == "A"
    assert core.listing(["A, x", "B", "C"]) == "A, x; B; and C" and core.listing(["A", "B, x"]) == "A; and B, x"
    d = desc(st(**join(person(1, appearance=H + "tall", attire=COAT), person(2, identity=M, attire=SUIT))))
    assert "A tall woman in a long red wool coat and a man in a formal black suit appear together. The woman walks slowly forward. The man walks slowly forward." in d, d
    d = desc(st(**join(person(1, appearance=H + "tall", attire=COAT, position="on the left"), person(2, identity=M, attire=SUIT, position="on the right"))))
    assert ("Two people appear together: a tall woman in a long red wool coat, on the left of the frame; and a man in a formal black suit, "
            "on the right of the frame. The woman walks slowly forward. The man walks slowly forward.") in d, d
    d = desc(st(**join(person(1, state=SMILE), person(2, identity=M), person(3, identity=DOG))))
    assert "Three figures appear together: a woman, smiling faintly; a man; and a stray dog. The woman walks" in d, d
    d = desc(st(**join(person(2, identity=M), person(3, identity=CHILD))))
    assert "A woman, a man and a child appear together. The woman walks" in d, d
    # the mode with reference labels has no group sentence
    d = desc(st("ref2va", subj2_identity=M))
    assert "appear together" not in d and "<Subject 1>, the woman, walks slowly forward. <Subject 2>, the man, walks slowly forward." in d, d


def test_group_sentence_has_room_for_a_relation_and_a_formation():
    g = core.group_sentence
    assert g(1, ["the woman", "the man", "the child"], [True] * 3, "old friends") == \
        "The three people shown in <Picture 1>, old friends, keep their appearance and clothing: the woman, the man and the child."
    assert g(1, ["the woman", "the man"], [True] * 2, "old friends", "seated around a table") == \
        "The two people shown in <Picture 1>, old friends, seated around a table, keep their appearance and clothing: the woman and the man."
    assert g(0, ["a woman", "a man"], [True] * 2, "a couple", "side by side") == "A woman and a man appear together as a couple, side by side."
    assert g(0, ["a woman, smiling", "a man"], [True] * 2, "", "side by side") == "Two people appear together, side by side: a woman, smiling; and a man."
    assert core.intro_groups([1, 2, 3], {2}, lambda j: 1 if j == 1 else None) == [] and core.intro_groups([1, 2, 3], set(), lambda j: None) == [(0, [1, 2, 3])]


# ---- relations and formations (the stage) ----
FRIENDS3 = "The three people shown in <Picture 1>, old friends, keep their appearance and clothing: the woman on the left, the man in the center and the child on the right."


def warns(s):
    return [n[2:] for n in run(s)[6].split("\n") if n.startswith('- "')]


def test_relation_and_formation_options():
    cast = core.cfg()["cast"]
    assert cast["relations"] == ["", "old friends", "strangers", "siblings", "coworkers", "rivals", "neighbours", "a couple", "a parent and child",
                                 "a teacher and student"]
    assert cast["formations"] == ["", "side by side", "facing each other", "seated around a table", "walking together", "standing in a line"]
    assert core.CAST["relations"] == cast["relations"] and core.CAST["formations"] == cast["formations"]
    assert core.cast_options({}, "relations") == cast["relations"] and core.cast_options({"cast": {"formations": ["", "in a circle"]}}, "formations") == ["", "in a circle"]
    # who a value is for: (at least, at most or None)
    need = core.group_need
    assert need("relation", "a couple") == (2, 2) and need("relation", "an aunt and nephew") == (2, 2) and need("relation", "old friends") == (2, None)
    assert need("relation", "allies") == (2, None) and need("relation", "acquaintances") == (2, None)  # "a" as a word, not as a letter
    assert need("formation", "facing each other") == (2, 2) and need("formation", "standing in a line") == (3, 3)
    assert need("formation", "side by side") == (2, None) and need("formation", "in a circle") == (2, None)  # one a user added
    fits = core.group_fits
    assert [fits("relation", "a couple", n) for n in (1, 2, 3)] == [False, True, False]
    assert [fits("formation", "standing in a line", n) for n in (2, 3, 4)] == [False, True, False]
    assert [fits("formation", "walking together", n) for n in (1, 2, 3, 4)] == [False, True, True, True]


def test_relation_and_formation_in_group_sentences():
    # the user's main case: three people of one picture
    d = desc(st("i2va", relation="old friends", **TRIO))
    assert FRIENDS3 + " The woman walks slowly forward." in d, d
    d = desc(st("i2va", relation="old friends", formation="seated around a table", **TRIO))
    assert FRIENDS3.replace(", keep", ", seated around a table, keep") in d, d
    d = desc(st("i2va", formation="standing in a line", **TRIO))
    assert "The three people shown in <Picture 1>, standing in a line, keep their appearance and clothing: the woman on the left, " in d, d
    # two people described in words: "as a couple", then the formation; the colon form takes both before the colon
    two = join(person(2, identity=M))
    assert "A woman and a man appear together as a couple, side by side. The woman walks" in desc(st(relation="a couple", formation="side by side", **two))
    assert "A woman and a man appear together as old friends. The woman walks" in desc(st(relation="old friends", **two))
    assert "A woman and a man appear together, facing each other. The woman walks" in desc(st(formation="facing each other", **two))
    d = desc(st(relation="a couple", formation="side by side", **join(two, person(1, position="on the left"), person(2, position="on the right"))))
    assert "Two people appear together as a couple, side by side: a woman, on the left of the frame; and a man, on the right of the frame. The woman walks" in d, d
    assert run(st(relation="a couple", formation="side by side", **two))[6] == "No problems found."
    # people new to the scene in a picture mode, next to someone of the picture
    d = desc(st("i2va", relation="siblings", **join(person(2, identity=M), person(3, identity=CHILD))))
    assert "A man and a child appear together as siblings. The woman shown in <Picture 1> walks" in d, d
    # typed values are trimmed; a value that is not in the list is written as it is
    assert "appear together as sworn enemies, back to back." in desc(st(relation="  sworn enemies ", formation=" back to back\n", **two))
    # nothing set: the sentences of before
    assert "A woman and a man appear together. The woman" in desc(st(relation="", formation="", **two))


def test_relation_only_in_the_first_group_sentence():
    # two groups in one shot (first + last): the relation and the formation go into the first one only
    four = join(person(1), person(2, identity=M, source="Picture 2"), person(3, identity=CHILD, source="Picture 2"))
    d = desc(st("fl2va", relation="siblings", **four))
    assert "The two people shown in <Picture 2>, siblings, keep their appearance and clothing: the man and the child." in d and d.count("siblings") == 1, d
    # a group in shot 1 and another in shot 2 (an options file with four subject slots): only the first carries them
    vals = join(person(1), person(2, identity=M), person(3, identity=CHILD), person(4, identity=H + "chef"),
                {"s1_subj3_here": False, "s1_subj4_here": False, "s2_subj4_action": WALKS, "s1_subj4_action": WALKS})
    d = with_cfg(lambda c: c["subjects"].update(max_subjects=4), lambda: desc(st(shots=2, relation="rivals", formation="walking together", **vals)))
    s1, s2 = d.split("[Shot 2]")
    assert "A woman and a man appear together as rivals, walking together." in s1 and "A child and a chef appear together." in s2, d
    # the first group comes in shot 2: that is the clip's first group sentence
    d = desc(st("i2va", shots=2, relation="old friends", **join(TRIO, {"s1_subj2_here": False, "s1_subj3_here": False})))
    s1, s2 = d.split("[Shot 2]")
    assert "old friends" not in s1 and "The two people shown in <Picture 1>, old friends, keep their appearance and clothing: the man in the center and the child on the right." in s2, d


def test_pair_relation_with_three_people():
    s = st("i2va", relation="a couple", **TRIO)
    out = run(s)
    assert "a couple" not in out[0] and "The three people shown in <Picture 1> keep their appearance and clothing: " in out[0], out[0]
    msg = '"a couple" is for two people, but 3 appear together, so it is not written.'
    assert warns(s) == [msg], out[6]
    run(s, 1)  # not blocking: strict runs
    assert msg not in run(s, 2)[6] and "a couple" not in run(s, 2)[0]  # checks off: still not written
    # the formation next to it is still written, and the other way round
    s = st("i2va", relation="a couple", formation="seated around a table", **TRIO)
    assert "<Picture 1>, seated around a table, keep" in desc(s) and warns(s) == [msg], run(s)[6]
    s = st("i2va", relation="old friends", formation="facing each other", **TRIO)
    assert "<Picture 1>, old friends, keep" in desc(s) and "facing" not in desc(s), desc(s)
    assert warns(s) == ['"facing each other" is for two people, but 3 appear together, so it is not written.'], run(s)[6]
    # with two of the three in the first group it fits, and is written
    s = st("i2va", relation="a couple", **join(TRIO, {"s1_subj3_here": False}))
    assert "The two people shown in <Picture 1>, a couple, keep their appearance and clothing: the woman on the left and the man in the center." in desc(s), desc(s)
    assert warns(s) == []


def test_formation_limits():
    two, three = join(person(2, identity=M)), join(person(2, identity=M), person(3, identity=CHILD))
    s = st(formation="standing in a line", **two)
    assert "A woman and a man appear together. " in desc(s) and warns(s) == ['"standing in a line" is for three people, but 2 appear together, so it is not written.'], run(s)[6]
    s = st(formation="standing in a line", **three)
    assert "A woman, a man and a child appear together, standing in a line." in desc(s) and warns(s) == []
    s = st(formation="facing each other", **three)
    assert "appear together. " in desc(s) and warns(s) == ['"facing each other" is for two people, but 3 appear together, so it is not written.']
    for f in ("side by side", "seated around a table", "walking together", "in a circle"):
        for cast in (two, three):
            s = st(formation=f, **cast)
            assert f"appear together, {f}." in desc(s) and warns(s) == [], (f, desc(s))
    # the formation only names how they are arranged: it sets nobody's position here (the editor does that, and saves the positions)
    assert "of the frame" not in desc(st(formation="side by side", **two))


def test_relation_with_no_group_warns():
    # one person; people introduced in different shots; one in each picture: there is no sentence to carry it
    for s in (st(relation="old friends"), st(shots=2, relation="old friends", **join(person(2, identity=M), {"s1_subj2_here": False})),
              st("fl2va", relation="old friends", **join(person(2, identity=M, source="Picture 2"))),
              st(relation="old friends", subj1_identity="")):
        out = run(s)
        assert "old friends" not in out[0], out[0]
        assert warns(s) == ['"old friends" isn\'t written because nobody first appears together with someone else.'], out[6]
    s = st(shots=2, relation="a couple", formation="side by side", **join(person(2, identity=M), {"s1_subj2_here": False}))
    assert warns(s) == ['"a couple" isn\'t written because nobody first appears together with someone else.',
                        '"side by side" isn\'t written because nobody first appears together with someone else.'], run(s)[6]
    run(s, 1)  # not blocking
    # the first group is in a shot that is not written: no sentence either
    s = st(shots=1, relation="rivals", **join(person(2, identity=M), {"s1_subj2_here": False, "s2_subj2_here": True}))
    assert len(warns(s)) == 1
    # Full reference has no group sentence at all, and says so
    s = st("ref2va", relation="old friends", formation="side by side", subj2_identity=M)
    out = run(s)
    assert "old friends" not in out[0] and "side by side" not in out[0], out[0]
    assert warns(s) == ['"old friends" isn\'t written: Full reference names its subjects one by one and has no sentence for people who appear together.',
                        '"side by side" isn\'t written: Full reference names its subjects one by one and has no sentence for people who appear together.'], out[6]
    assert warns(st("ref2va", subj2_identity=M)) == [] and warns(st()) == []


def test_relation_and_formation_edge_values():
    two = join(person(2, identity=M))
    base = run(st(**two))
    # not text: the default, nothing written, no note (h3_ui drops them, as the editor does)
    for bad in (5, None, True, ["old friends"], {"a": 1}):
        assert run(st(relation=bad, formation=bad, **two)) == base, bad
    up = ui.upgrade_vals({"relation": 5, "formation": None})
    assert up == {} and ui.upgrade_vals({"relation": "rivals", "formation": "side by side"}) == {"relation": "rivals", "formation": "side by side"}
    assert run(st(relation="   ", formation="\t", **two)) == base
    # the earlier wording ignores both
    assert run(st(wording=None, relation="old friends", formation="side by side", **two)) == run(st(wording=None, **two))
    # an options file without the two lists (or without "cast"): the same text
    want = run(st(relation="a couple", formation="side by side", **two))
    for change in (lambda c: c.pop("cast"), lambda c: c["cast"].pop("relations"), lambda c: c["cast"].update(formations=[])):
        assert with_cfg(change, lambda: run(st(relation="a couple", formation="side by side", **two))) == want
    # marked to vary: not drawn
    s = st(relation="old friends", **two)
    s["vary"] = ["relation", "formation"]
    assert run(s)[3] == "(nothing set to random)" and "as old friends" in run(s)[0]


def test_group_then_short_names():
    # after a picture's group sentence, a person's own first sentence adds what the picture does not fix
    d = desc(st("i2va", shots=2, **join(person(1, state=SMILE, mood="cheerful", prop=CUP, attire=COAT), person(2, identity=M, source="Picture 1", mood="tired"),
                                          {"s1_subj1_action": SITS, "s1_subj2_action": WAITS})))
    assert ("clothing: the woman and the man. The woman, smiling faintly, in a cheerful mood, holding a steaming cup, sits and watches. "
            "The man, in a tired mood, waits patiently.") in d, d
    assert "The woman walks slowly forward. The man walks slowly forward." in d.split("[Shot 2]")[1], d
    # ... also when someone else's action names them first
    d = desc(st("i2va", **join(person(1), person(2, identity=M, source="Picture 1", state=SMILE), {"s1_subj1_action": LOOKS, "s1_subj2_action": WAITS})))
    assert "clothing: the woman and the man. The woman looks at the man. The man, smiling faintly, waits patiently." in d, d
    # people described in words say it all in the group sentence
    d = desc(st(shots=2, **join(person(1, state=SMILE, mood="cheerful"), person(2, identity=M, prop=CUP), {"s1_subj1_action": LOOKS})))
    assert ("Two people appear together: a woman, smiling faintly, in a cheerful mood; and a man, holding a steaming cup. "
            "The woman looks at the man. The man walks slowly forward.") in d, d
    assert d.count("smiling faintly") == 1 and d.count("holding a steaming cup") == 1, d


def test_mixed_group_and_solo():
    # two are in the picture, a third is new to the scene
    d = desc(st("i2va", **join(person(1, position="on the left"), person(2, identity=M, source="Picture 1"), person(3, identity=CHILD, attire=RAIN, age="teenage"))))
    assert ("The two people shown in <Picture 1> keep their appearance and clothing: the woman on the left and the man. The woman walks slowly forward. "
            "The man walks slowly forward. A teenage child in a yellow raincoat walks slowly forward.") in d, d
    # one in the picture, two new: the new ones get the group sentence, the one in the picture keeps the single form
    d = desc(st("i2va", **join(person(1, state=SMILE), person(2, identity=M), person(3, identity=CHILD))))
    assert "A man and a child appear together. The woman shown in <Picture 1>, smiling faintly, walks slowly forward. The man walks" in d, d
    # one in each picture: nobody appears together with anyone
    d = desc(st("fl2va", **join(person(1, mood="tired"), person(2, identity=M, source="Picture 2", position="on the right"))))
    assert "The woman shown in <Picture 1>, in a tired mood, walks slowly forward. The man on the right of <Picture 2> walks slowly forward." in d, d
    assert "keep their appearance" not in d and "appear together" not in d, d
    # someone alone in the picture who is one of two of a kind: named by their short name from the first mention on
    d = desc(st("i2va", shots=2, **join(person(1, appearance=H + "tall", position="on the left"), person(2, identity=W, appearance=H + "petite", position="on the left"))))
    assert "The tall woman on the left of <Picture 1> walks slowly forward. A petite woman, on the left of the frame, walks slowly forward." in d, d
    assert "The tall woman walks slowly forward. The petite woman walks slowly forward." in d.split("[Shot 2]")[1], d
    d = desc(st("i2va", **join(person(1, attire=COAT), person(2, identity=W, hair="grey hair"), person(3, identity=W, position="on the right", source="Picture 1"),
                               {"s1_subj3_here": False, "s1_subj2_here": False})))
    assert "The woman in a long red wool coat shown in <Picture 1> walks slowly forward." in d, d
    # a group for each picture
    d = desc(st("fl2va", **join(person(1), person(2, identity=M, source="Picture 2"), person(3, identity=CHILD, source="Picture 2"))))
    assert "The two people shown in <Picture 2> keep their appearance and clothing: the man and the child. The woman shown in <Picture 1> walks" in d, d


def test_people_introduced_in_different_shots_have_no_group():
    d = desc(st("i2va", shots=2, **join(person(2, identity=M, source="Picture 1"), {"s1_subj2_here": False})))
    assert "keep their appearance" not in d and "appear together" not in d, d
    assert "The woman shown in <Picture 1> walks slowly forward." in d and "The woman walks slowly forward. The man shown in <Picture 1> walks slowly forward." in d, d
    # two who join in a later shot do get one, there
    d = desc(st("i2va", shots=2, **join(TRIO, {"s1_subj2_here": False, "s1_subj3_here": False})))
    s1, s2 = d.split("[Shot 2]")
    assert "The woman on the left of <Picture 1> walks slowly forward." in s1 and "people shown" not in s1, d
    assert ("The two people shown in <Picture 1> keep their appearance and clothing: the man in the center and the child on the right. "
            "The woman walks slowly forward. The man walks slowly forward.") in s2, d
    d = desc(st("t2va", shots=2, **join(person(2, identity=M), {"s1_subj2_here": False})))
    assert "appear together" not in d and "A woman walks slowly forward." in d and "A man walks slowly forward." in d, d


def test_no_filler_for_someone_already_introduced():
    """Wording 2: someone already introduced (in a group sentence or an earlier shot) who does nothing in a shot gets no
    "is present in the scene" sentence; it stays where it is the only thing that introduces them. A shot that then names
    none of the people in it says who it shows, in one sentence (the guide: a cut shows something of its subject)."""
    quiet = {"s1_subj1_action": "", "s1_subj2_action": "", "s2_subj2_action": ""}
    # a group sentence in words introduces them both: nothing after it; in shot 2 the man, who does nothing, is not named
    d = desc(st(shots=2, **join(person(2, identity=M), quiet)))
    s1, s2 = d.split("[Shot 2]")
    assert "A woman and a man appear together." in s1 and "present in the scene" not in d, d
    assert "The woman walks slowly forward." in s2 and "The man" not in s2 and "The shot shows" not in s2, d
    # a picture's group sentence: the same, but what the picture doesn't fix is still said
    d = desc(st("i2va", **join(person(2, identity=M, source="Picture 1"), quiet)))
    assert "keep their appearance and clothing: the woman and the man." in d and "present in the scene" not in d, d
    d = desc(st("i2va", **join(person(1, state=SMILE), person(2, identity=M, source="Picture 1"), quiet)))
    assert "the woman and the man. The woman, smiling faintly, is present in the scene." in d and "The man is" not in d, d
    # named in someone else's action: no sentence of their own
    d = desc(st(shots=2, **join(person(2, identity=M), {"s2_subj1_action": "", "s2_subj2_action": LOOKS})))
    assert d.split("[Shot 2]")[1].split(". The camera")[0].endswith(": The man looks at the woman") or \
        ". The man looks at the woman." in d.split("[Shot 2]")[1], d
    assert "present in the scene" not in d, d
    # the only thing that introduces someone: kept, in shot 1 and in a later shot, in words and from a picture
    assert "A woman is present in the scene." in desc(st(s1_subj1_action="")), desc(st(s1_subj1_action=""))
    d = desc(st("i2va", s1_subj1_action=""))
    assert "The woman shown in <Picture 1> is present in the scene." in d, d
    d = desc(st(shots=2, **join(person(2, identity=M), {"s1_subj2_here": False, "s2_subj2_action": ""})))
    assert "The woman walks slowly forward. A man is present in the scene." in d.split("[Shot 2]")[1], d
    # a shot that names nobody in it says who it shows
    both = join(person(2, identity=M), {"s2_subj1_action": "", "s2_subj2_action": ""})
    d = desc(st(shots=2, **both))
    assert "The shot shows the woman and the man." in d.split("[Shot 2]")[1] and "present in the scene" not in d, d
    d = desc(st(shots=2, **dict(both, s2_subj2_here=False)))
    assert "The shot shows the woman." in d.split("[Shot 2]")[1], d
    # ... unless one of them speaks (or speaks in a voiceover): the line names them
    d = desc(st(shots=2, **dict(both, s2_l1_who="1", s2_l1_text="Hello.")))
    assert "The shot shows" not in d and "The woman (S1) says" in d, d
    d = desc(st(shots=2, **dict(both, s2_l1_who="2", s2_l1_text="Hello.", s2_l1_off=True)))
    assert "The shot shows" not in d and "The man (S1) says in an off-screen voiceover" in d, d
    # ... and someone out of the shot who speaks names nobody in it
    d = desc(st(shots=2, **dict(both, s2_subj2_here=False, s2_l1_who="2", s2_l1_text="Hello.", s2_l1_off=True)))
    assert "The shot shows the woman." in d, d
    # Full reference: the label alone is not repeated; a first appearance is kept
    d = desc(st("ref2va", shots=2, **join(person(2, identity=M), {"s2_subj2_action": ""})))
    assert "<Subject 2> is present" not in d and "<Subject 1> walks slowly forward." in d.split("[Shot 2]")[1], d
    d = desc(st("ref2va", shots=2, **both))
    assert "The shot shows <Subject 1> and <Subject 2>." in d.split("[Shot 2]")[1], d
    d = desc(st("ref2va", shots=2, **join(person(2, identity=M), {"s1_subj2_here": False, "s2_subj2_action": ""})))
    assert "<Subject 2>, the man, is present in the scene." in d.split("[Shot 2]")[1] or \
        re.search(r"<Subject 2>, [^.]*, is present in the scene\.", d.split("[Shot 2]")[1]), d
    # every image mode
    for mode in ("i2va", "fl2va", "l2va"):
        d = desc(st(mode, shots=2, **join(person(2, identity=M, source="Picture 1"), {"s2_subj1_action": "", "s2_subj2_action": ""})))
        assert "The shot shows the woman and the man." in d and "present in the scene" not in d, (mode, d)
    # wording 1 keeps every sentence
    assert desc(st(shots=2, wording=0, **both)).count("is present in the scene") == 2

def test_accent_phrases():
    say = {"s1_l1_who": "2", "s1_l1_text": "Thank you.", "s1_l2_who": "1", "s1_l2_text": "Welcome.", "s1_l3_who": "2", "s1_l3_text": "Bye."}
    d = desc(st("i2va", **join(person(1, accent="Indian"), person(2, identity=M, voice="deep, steady", accent="British", source="Picture 1"), say)))
    assert ("The man with a deep, steady voice and a British accent (S1) says: <d>[English] Thank you.</d> "
            "The woman with an Indian accent (S2) says: <d>[English] Welcome.</d> The man (S1) says: <d>[English] Bye.</d>") in d, d
    d = desc(st("ref2va", **join(person(1, accent="French"), person(2, identity=M, voice="deep, steady", accent="American Southern"), say)))
    assert ("<Subject 2> (S1) says in a deep, steady voice with an American Southern accent, <d>[English] Thank you.</d> "
            "<Subject 1> (S2) says with a French accent, <d>[English] Welcome.</d> <Subject 2> (S1) says, <d>[English] Bye.</d>") in d, d
    assert core.voice_phrase("", "") == "" and core.voice_phrase("calm, low", "") == "with a calm, low voice"
    assert core.voice_phrase("calm, low", "", True) == "in a calm, low voice"
    # lines said together carry no voice and no accent
    d = desc(st(**join(person(1, accent="Indian"), person(2, identity=M, accent="British"), {"s1_l1_who": "1,2", "s1_l1_text": "Hey!"})))
    assert "The woman and the man (S1,S2) say together, <d>[English] Hey!</d>" in d and "accent" not in d, d


def test_extras_sentences():
    d = desc(st(shots=2, extras_who="dozens of people", extras_doing="watch quietly", s1_motion="static shot"))
    assert "A woman walks slowly forward. In the background, dozens of people watch quietly. The camera holds a static shot." in d, d
    assert d.count("In the background") == 1 and "In the background" not in d.split("[Shot 2]")[1], d
    assert "In the background, a few passers-by go about their business." in desc(st(extras_who="a few passers-by"))  # the first entry is the default
    assert "In the background" not in desc(st()) and "In the background" not in desc(st(extras_doing="watch quietly"))
    # the people of the input picture who are not in the cast
    d = desc(st("i2va", extras_pic=True, extras_who="dozens of people", extras_doing="hurry past"))
    assert "The woman shown in <Picture 1> walks slowly forward. In the background, the other people shown in <Picture 1> hurry past." in d, d
    assert "dozens of people" not in d, d
    assert "In the background, the people shown in <Picture 1> go about their business." in desc(st("i2va", extras_pic=True, subj1_identity=""))
    # no input picture: the switch means nothing, the typed-in crowd is used
    d = desc(st("t2va", extras_pic=True, extras_who="commuters"))
    assert "In the background, commuters go about their business." in d and "<Picture" not in d, d
    assert "In the background" not in desc(st("ref2va", extras_pic=True))
    # Full reference: a sentence in Shot 1, no label, no definition, no speaker number
    out = run(st("ref2va", extras_who="spectators", s1_l1_who="1", s1_l1_text="Hello."))[0]
    assert "<Subject 1>, the woman, walks slowly forward. In the background, spectators go about their business." in out, out
    assert "<Subject 2>" not in out and "(S2)" not in out and out.count("spectators") == 1, out
    # nobody in the cast at all
    assert "In the background, spectators watch quietly." in desc(st(subj1_identity="", extras_who="spectators", extras_doing="watch quietly"))


def test_look_and_age_that_render_the_same_name():
    # look and age both print as "the {x} woman": a detail that another woman could be named by is skipped
    kw = join({"subj1_identity": W, "subj2_identity": W}, person(1, appearance=H + "elderly"), person(2, age="elderly"))
    assert [core.short_kind(kw, j, [1, 2]) for j in (1, 2)] == [("the woman", ""), ("the woman", "")]
    say = {"s1_l1_who": "1", "s1_l1_text": "Hello.", "s1_l2_who": "2", "s1_l2_text": "Hi."}
    out = run(st(**join(kw, say)))
    assert 'Subject 1 and Subject 2 would both read "the woman". Give one of them a position or a different wardrobe.' in out[6], out[6]
    assert "The elderly woman (S" not in out[0], out[0]
    assert raises(lambda: run(st(**join(kw, say)), 1))
    # the next detail in the order is tried: the look is skipped, the age (which the other one could not be named by) is used
    kw = join({"subj1_identity": W, "subj2_identity": W}, person(1, appearance=H + "elderly", age="teenage"), person(2, age="elderly"))
    assert [core.short2(kw, j, [1, 2]) for j in (1, 2)] == ["the teenage woman", "the woman"]
    assert core.same_name_notes(kw, [1, 2]) == ['Subject 2 reads "the woman", and Subject 1 is a woman too. Give Subject 2 a position or a different wardrobe.']
    # an earlier detail of the one settles it for her; the other is then still not "the elderly woman" (the first one is elderly too)
    kw = join({"subj1_identity": W, "subj2_identity": W}, person(1, appearance=H + "elderly", position="on the left"), person(2, age="elderly", attire=RAIN))
    assert [core.short2(kw, j, [1, 2]) for j in (1, 2)] == ["the woman on the left", "the woman in a yellow raincoat"]
    assert core.same_name_notes(kw, [1, 2]) == []
    # two of different kinds whose names come out the same are flagged too (an options file can hold "tall woman" as an identity)
    kw = join({"subj1_identity": W, "subj2_identity": H + "tall woman", "subj3_identity": W}, person(1, appearance=H + "tall"))
    assert core.short2(kw, 1, [1, 2, 3]) == "the tall woman" == core.short2(kw, 2, [1, 2, 3])
    assert 'Subject 1 and Subject 2 would both read "the tall woman". Give one of them a position or a different wardrobe.' in core.same_name_notes(kw, [1, 2, 3])


def test_voice_article():
    assert core.voice_phrase("elderly, gravelly", "") == "with an elderly, gravelly voice"
    assert core.voice_phrase("elderly, gravelly", "Indian") == "with an elderly, gravelly voice and an Indian accent"
    assert core.voice_phrase("excited, high-pitched", "French", True) == "in an excited, high-pitched voice with a French accent"
    assert core.voice_phrase("deep, steady", "") == "with a deep, steady voice"
    say = {"s1_l1_who": "1", "s1_l1_text": "Hello.", "subj1_voice": "elderly, gravelly"}
    assert "The woman with an elderly, gravelly voice (S1) says: " in desc(st(**say))
    assert "<Subject 1> (S1) says in an elderly, gravelly voice, <d>" in desc(st("ref2va", **say))
    # the earlier wording keeps its text
    old = {"s1_spk": "S1", "s1_line": "Hello.", "subj1_voice": "elderly, gravelly"}
    assert "with a elderly, gravelly voice (S1) says: " in desc(st(wording=None, **old))
    assert "(S1) says in a elderly, gravelly voice, " in desc(st("ref2va", wording=None, **old))


def test_extras_subject_and_verb_agree():
    # every entry on offer is a plural, like every verb on offer
    for who in core.CAST["extras"][1:]:
        assert not re.match(r"an? (?!few |handful of |couple of )", who) and not who.endswith(("crowd", "audience")), who
    assert core.cast_options(core.cfg(), "extras") == core.CAST["extras"]
    d = desc(st(extras_who="dozens of people", extras_doing="hurry past"))
    assert "In the background, dozens of people hurry past." in d, d


def test_extras_of_the_last_frame_picture():
    # Last frame: <Picture 1> is the end of the clip, so its other people are named in the last shot, not in Shot 1
    d = desc(st("l2va", shots=2, extras_pic=True, extras_doing="hurry past"))
    a, b = d.split("[Shot 2]")
    assert "In the background" not in a and "In the background, the other people shown in <Picture 1> hurry past." in b, d
    assert b.index("In the background") < b.index("The final frame matches <Picture 1>."), d
    d = desc(st("l2va", shots=1, extras_pic=True))
    assert "In the background, the other people shown in <Picture 1> go about their business." in d, d
    # the people the list names are in the scene from the start, in every mode
    d = desc(st("l2va", shots=2, extras_who="commuters"))
    assert "In the background, commuters go about their business." in d.split("[Shot 2]")[0] and d.count("In the background") == 1, d
    # first + last: <Picture 1> is the first frame
    d = desc(st("fl2va", shots=2, extras_pic=True))
    assert "In the background, the other people shown in <Picture 1>" in d.split("[Shot 2]")[0] and d.count("In the background") == 1, d


def test_position_that_is_not_text():
    # a hand-edited state: a position that is not text is no position, in a name, a first mention or a definition
    two = join({"subj1_identity": W, "subj2_identity": W}, person(1, position="on the left"))
    for mode in ("t2va", "i2va", "ref2va"):
        for bad in (5, None, True, ["on the left"]):
            assert run(st(mode, **join(two, {"subj2_position": bad}))) == run(st(mode, **two)), (mode, bad)
    assert "subj2_position" not in ui.upgrade_vals({"subj2_position": 5}) and ui.upgrade_vals({"subj2_position": "x"}) == {"subj2_position": "x"}
    # the earlier wording keeps what it did
    assert "A woman, 5 of the frame, walks" in desc(st(wording=None, subj1_position=5))


def test_new_fields_ignored_for_non_humans():
    extra = dict(age="elderly", build="slim", hair="grey hair", mood="tired", palette="dark tones", marks="freckles", accent="British")
    for mode in ("t2va", "i2va", "ref2va"):
        base = join(person(1, identity=DOG, voice="raspy"), person(2, identity=M), {"s1_l1_who": "1", "s1_l1_text": "Woof."})
        assert run(st(mode, **join(base, person(1, **extra)))) == run(st(mode, **base)), mode
    kw = join(person(1, identity=DOG, **extra), person(2, identity=DOG))
    assert core.full2(kw, 1) == "a stray dog" and core.short2(kw, 1, [1, 2]) == "the stray dog"
    # their own kind of detail still tells two of them apart
    kw = join(person(1, identity=DOG, attire="animal" + SEP + "with glossy black fur"), person(2, identity=DOG))
    assert core.short2(kw, 1, [1, 2]) == "the stray dog with glossy black fur"


def test_full_reference_definitions_use_the_new_fields():
    out = run(st("ref2va", **join(person(1, age="elderly", hair="grey hair", position="on the left"),
                                  person(2, identity=M, source="Picture 1", age="teenage"), {"pic1_role": "subject definition"})))[0]
    assert "<Subject 1> is an elderly woman with grey hair, on the left of the frame.\n" in out, out
    assert "<Subject 2> is the teenage man in <Picture 1>.\n" in out, out  # who they are in the picture, as the guide's definitions do
    assert "<Subject 1>, the elderly woman, on the left of the frame, walks slowly forward. <Subject 2>, the teenage man, walks" in out, out


def test_missing_cast_key_loads():
    vals = join(person(1, age="elderly"), person(2, identity=M), {"extras_who": "dozens of people"})
    want = run(st(**vals))
    assert "An elderly woman and a man appear together." in want[0] and "dozens of people go about their business" in want[0], want[0]
    for change in (lambda c: c.pop("cast"), lambda c: c.update(cast=[]), lambda c: c.update(cast={"age": "x", "extras_doing": 5}),
                   lambda c: c["cast"].update(extras_doing=[])):
        assert with_cfg(change, lambda: run(st(**vals))) == want
    assert core.cast_options({}, "age") == core.CAST["age"] and core.cast_options({"cast": {"age": []}}, "age") == []
    out = with_cfg(lambda c: c["cast"].update(extras_doing=["mill about", "watch quietly"]), lambda: run(st(**vals)))
    assert "dozens of people mill about." in out[0], out[0]


def test_wording_1_ignores_the_cast_fields():
    vals = join(person(1, age="elderly", hair="grey hair", accent="British", position="on the left"), person(2, identity=M, source="Picture 1"),
                {"extras_who": "dozens of people", "extras_pic": True, "s1_spk": "S1", "s1_line": "Hello."})
    plain = {k: x for k, x in vals.items() if k.split("_")[-1] not in NEW and not k.startswith("extras")}
    for mode in ("t2va", "i2va", "ref2va"):
        old = run(st(mode, wording=None, **vals))
        assert old == run(st(mode, wording=None, **plain)), mode
        assert "keep their appearance" not in old[0] and "appear together" not in old[0] and "In the background" not in old[0], old[0]
    assert "The woman on the left (S1) says: " in run(st("i2va", wording=None, **vals))[0]


def test_state_saved_before_these_fields_loads():
    # wording 2, none of the new keys: it runs, and people who first appear together now share one sentence
    s = st("i2va", **join(TRIO, {"s1_l1_who": "2", "s1_l1_text": "Thank you.", "subj2_voice": "deep, steady"}))
    assert not [k for k in s["vals"] if k.split("_")[-1] in NEW or k.startswith("extras")]
    d = desc(s)
    assert "The three people shown in <Picture 1> keep" in d and "The man with a deep, steady voice (S1) says: <d>[English] Thank you.</d>" in d, d
    assert run(s)[6] == "No problems found.", run(s)[6]


def test_values_that_are_not_text_take_the_default():
    vals = join(person(1, age=5, hair=["x"], accent=True, mood=None), {"extras_who": 7, "extras_doing": {}, "extras_pic": "yes"})
    assert run(st("i2va", **vals)) == run(st("i2va"))
    up = ui.upgrade_vals(join(vals, {"subj2_age": "elderly", "extras_pic": True}))
    assert "subj1_age" not in up and "subj1_hair" not in up and "extras_who" not in up and "extras_doing" not in up, up
    assert up["subj2_age"] == "elderly" and up["extras_pic"] is True
    assert "extras_pic" not in ui.upgrade_vals({"extras_pic": 1})


DICE = ("age", "build", "hair", "mood", "palette", "marks")


def run_at(s, seed=0, step=False):
    return Node().run(json.dumps(s), seed, core.PICK_MODES[1 if step else 0], core.CHECKS[0])


def picks_of(out):
    """random_picks as {field: value} in the order listed, without the "combination x of N" line"""
    return dict(x.split(" = ", 1) for x in out[3].split("\n") if " = " in x)


def total_of(out):
    m = re.match(r"combination [0-9,]+ of ([0-9,]+)", out[3])
    return int(m.group(1).replace(",", ""))


def varying(s, *ids):
    s["vary"] = list(ids)
    return s


def test_cast_dice_draw_from_cast_lists():
    assert core.CAST_ATTRS == DICE
    cast = core.cfg()["cast"]
    ids = ["subj1_" + a for a in DICE]
    s = varying(st(**person(1, age="elderly", attire=COAT)), "s1_weather", *reversed(ids))
    got = {a: set() for a in DICE}
    for seed in range(400):
        out = run_at(s, seed)
        p = picks_of(out)
        assert list(p) == ids + ["s1_weather"], list(p)  # a subject's own fields first, in the order of CAST_ATTRS
        for a in DICE:
            x = p["subj1_" + a]
            assert x in [o or "(none)" for o in cast[a]], (a, x)
            got[a].add(x)
        # the prompt is the one of a state that holds what was drawn
        fixed = st(**join(person(1, attire=COAT), {k: "" if x == "(none)" else x for k, x in p.items() if k in ids},
                          {"s1_weather": "" if p["s1_weather"] == "(none)" else p["s1_weather"]}))
        assert out[0] == run_at(fixed, seed)[0], (seed, p)
        assert out == run_at(s, seed)  # the same seed, the same run
    for a in DICE:
        assert got[a] == {o or "(none)" for o in cast[a]}, (a, got[a])
    # what the plan leaves without dice: marked to vary, it keeps its value and is no pick
    two = join(person(1, accent="British", position="on the left"), person(2, identity=M), {"extras_who": "a few passers-by", "s1_l1_who": "1", "s1_l1_text": "Hello."})
    s = varying(st(relation="old friends", formation="side by side", **two), "subj1_accent", "subj1_position", "extras_who", "extras_doing", "relation", "formation")
    for step in (False, True):
        out = run_at(s, 5, step)
        assert out[3] == ("combination 1 of 1 (seed has wrapped around)" if step else "(nothing set to random)"), out[3]
        assert out[0] == run_at(dict(s, vary=[]), 5, step)[0] and "British accent" in out[0] and "as old friends" in out[0]
    # the earlier wording has no such fields: nothing is drawn, nothing changes
    old = varying(st(wording=None, **person(1, age="elderly")), *ids)
    assert run_at(old, 3)[3] == "(nothing set to random)" and run_at(old, 3)[0] == run_at(dict(old, vary=[]), 3)[0]
    # an options file without "cast" (an older file): the built-in lists are drawn from
    s = varying(st(), "subj1_hair")
    seen = with_cfg(lambda c: c.pop("cast"), lambda: {picks_of(run_at(s, seed))["subj1_hair"] for seed in range(200)})
    assert seen == {o or "(none)" for o in core.CAST["hair"]}, seen


def test_cast_dice_skip_non_humans():
    ids = ["subj1_" + a for a in DICE]
    for step in (False, True):
        nothing = "combination 1 of 1" if step else "(nothing set to random)"
        # an animal: the fields are a person's
        s = varying(st(**person(1, identity=DOG, age="elderly", hair="grey hair")), *ids)
        out = run_at(s, 0, step)
        assert out[3] == nothing and out[0] == run_at(dict(s, vary=[]), 0, step)[0] and "elderly" not in out[0], out[3]
        # a slot nobody is in
        s = varying(st(**person(2, age="elderly")), "subj2_age", "subj2_hair", "subj3_mood")
        out = run_at(s, 0, step)
        assert out[3] == nothing and out[0] == run_at(dict(s, vary=[]), 0, step)[0], out[3]
        # ... also when its identity is marked too: nobody is drawn into an empty slot, as the editor shows it
        # (audit finding 2; the node used to draw someone there)
        s = varying(st(), "subj2_identity", "subj2_age")
        out = run_at(s, 1, step)
        assert out[3].startswith(nothing) and out[0] == run_at(dict(s, vary=[]), 1, step)[0], out[3]
        # someone who is in an input picture: build, marks and colours are never written for them, so they are not drawn
        # (their saved values stay); age and hair can tell two people apart and the mood is always written, so they are
        s = varying(st("i2va", **person(1, build="slim", marks="freckles", palette="dark tones")), *ids)
        out = run_at(s, 2, step)
        assert list(picks_of(out)) == ["subj1_age", "subj1_hair", "subj1_mood"], out[3]
        if step:
            assert total_of(out) == 7 * 9 * 7, out[3]
        # the same person described in words, and a second person who is new to the picture: all six
        for s in (varying(st("t2va"), *ids), varying(st("i2va", **person(2, identity=M)), *[k.replace("1", "2") for k in ids]),
                  varying(st("ref2va", **person(1, source="Picture 1")), *ids)):
            assert len(picks_of(run_at(s, 2, step))) == 6, run_at(s, 2, step)[3]
        # ... and tied to the picture by their source
        s = varying(st("i2va", **person(2, identity=M, source="Picture 1")), "subj2_build", "subj2_marks", "subj2_palette", "subj2_mood")
        assert list(picks_of(run_at(s, 2, step))) == ["subj2_mood"], run_at(s, 2, step)[3]
    # an identity that varies across types: a person gets a draw, anyone else gets nothing, whatever the field held
    s = varying(st(**person(1, age="elderly")), "subj1_identity", "subj1_age")
    kinds = set()
    for seed in range(300):
        out = run_at(s, seed)
        p = picks_of(out)
        assert list(p) == ["subj1_identity", "subj1_age"]
        human = any(o == p["subj1_identity"] for o in core.opts_of(core.cfg()["subjects"]["identity"]["human"]))
        kinds.add((human, p["subj1_age"] != "(none)"))
    assert kinds == {(True, True), (True, False), (False, False)}, kinds


def test_step_through_counts_cast_fields():
    c = core.cfg()
    weather = len([o for o in core.opts_of(c["fields"]["weather"]) if o != core.AS_PIC])
    s = varying(st(), "subj1_age", "subj1_mood", "s1_weather")
    total = total_of(run_at(s, 0, True))
    assert total == 7 * 7 * weather, total
    seen = set()
    for seed in range(total):
        out = run_at(s, seed, True)
        seen.add(tuple(picks_of(out).values()))
        assert out[3].startswith(f"combination {seed + 1:,} of {total:,}\nsubj1_age = "), out[3]
    assert len(seen) == total
    assert picks_of(run_at(s, 1, True))["s1_weather"] != picks_of(run_at(s, 0, True))["s1_weather"]  # the last field changes fastest
    assert [picks_of(run_at(s, weather * k, True))["subj1_age"] for k in range(3)] == ["(none)", "teenage", "twenty-something"]
    # the identity varies across types: each person with each age once, anyone else once
    ident = c["subjects"]["identity"]
    people = len(core.opts_of(ident["human"]))
    others = sum(len(core.opts_of(o)) for k, o in ident.items() if k != "human")
    s = varying(st(**person(1, age="elderly")), "subj1_identity", "subj1_age", "subj1_marks")
    total = total_of(run_at(s, 0, True))
    assert total == people * 7 * 6 + others, (total, people, others)
    seen = [tuple(picks_of(run_at(s, seed, True)).values()) for seed in range(total)]
    assert len(set(seen)) == total
    assert sum(1 for x in seen if x[1:] == ("(none)", "(none)")) == people + others
    # with a look on: the cast fields are no part of a look, so they are counted in full beside the look's pools
    s = varying(st(look="Warm drama"), "subj1_build", "s1_lighting")
    assert total_of(run_at(s, 0, True)) == 7 * 2, run_at(s, 0, True)[3]


def test_weights_apply():
    def weighted(c):
        c["cast"]["age"] = {"teenage": 3, "": 0, "elderly": 1, "ancient": 0}
        c["cast"]["build"] = {"": 0, "slim": 1}  # one option: nothing to draw
        c["cast"]["hair"] = ["grey hair"]  # a list without "": nothing picked is still the first option
        c["cast"]["mood"] = {"": 0, "calm": 0}  # every weight 0: weight 0 is never drawn, so nothing to draw (audit finding 4)
    s = varying(st(**person(1, build="stocky")), "subj1_age", "subj1_build", "subj1_hair", "subj1_mood")

    def go():
        assert core.cast_pool(core.cfg(), "age") == [("", 0.0), ("teenage", 3.0), ("elderly", 1.0), ("ancient", 0.0)]
        assert core.cast_pool(core.cfg(), "hair") == [("", 1.0), ("grey hair", 1.0)]
        n = {}
        for seed in range(600):
            out = run_at(s, seed)
            p = picks_of(out)
            assert list(p) == ["subj1_age", "subj1_hair"], out[3]  # the build and the mood are not drawn and are no picks
            assert "A stocky " in out[0] or " stocky woman" in out[0], out[0]  # ... and keeps its value
            for k, x in p.items():
                n[k, x] = n.get((k, x), 0) + 1
        assert {x for k, x in n if k == "subj1_age"} == {"teenage", "elderly"}, n
        assert 2.2 < n["subj1_age", "teenage"] / n["subj1_age", "elderly"] < 4.2, n
        assert {x for k, x in n if k == "subj1_hair"} == {"(none)", "grey hair"}, n
        # step-through leaves out what has weight 0: 2 ages * 2 hairs
        assert total_of(run_at(s, 0, True)) == 4, run_at(s, 0, True)[3]
        steps = [tuple(picks_of(run_at(s, k, True)).values()) for k in range(4)]
        assert steps[:3] == [("teenage", "(none)"), ("elderly", "(none)"), ("teenage", "grey hair")], steps
        assert len(set(steps)) == 4
    with_cfg(weighted, go)


def old_dice_states():
    """Two wording-2 setups whose dice are all fields the node drew before the cast got dice of its own. They hold cast
    values (age, hair, mood, build) that are not marked."""
    a = {"v": 1, "wording": 2, "ui": {"mode": "t2va", "len": 243, "lenMode": "preset", "shots": 2},
         "vals": {"subj1_identity": W, "subj1_age": "elderly", "subj1_hair": "grey hair", "subj2_identity": DOG, "s1_subj1_action": WALKS, "s1_subj2_action": WALKS,
                  "s2_subj1_action": WALKS, "look": "Warm drama"},
         "vary": ["subj1_identity", "subj1_attire", "subj1_state", "subj2_prop", "subj3_attire", "s1_weather", "s1_lighting", "s2_motion", "s1_subj2_action",
                  "snd_ambient", "mus_tempo", "s2_setting"]}
    b = {"v": 1, "wording": 2, "ui": {"mode": "i2va", "len": 124, "lenMode": "preset", "shots": 1},
         "vals": {"subj1_identity": M, "subj1_mood": "tired", "subj2_identity": W, "subj2_source": "Picture 1", "subj2_build": "slim", "s1_subj1_action": WALKS,
                  "s1_subj2_action": WALKS, "extras_who": "a few passers-by", "relation": "old friends"},
         "vary": ["subj1_appearance", "subj1_attire", "subj1_state", "subj1_prop", "subj2_identity", "subj2_appearance", "subj2_attire", "subj2_state", "subj2_prop",
                  "subj3_identity", "s1_time_of_day", "s1_atmosphere", "mus_instrumentation", "snd_action_sfx", "s1_subj1_action"]}
    return [a, b]


# sha256 over the random_picks of old_dice_states() for OLD_SEEDS, random then step-through, taken from the code as it was
# before the cast's dice (commit 0800c64). Never re-record: a change here means an old setup draws differently. (Until the
# wording-2 text dropped its bare "is present in the scene" sentences the hash also covered the prompts, as
# 851f6723fc8554cb373b9e99681b0e2fc07be10d0f3bfb6c1280f03e8dff417a; this one is the picks of those very outputs.)
# One draw is gone on purpose (audit finding 2): the second setup marks subj3_identity, a slot nobody is in, and the node used
# to draw someone into it whom the editor never showed. With that draw the hash was
# 56725ed1bf28cfd98e97566f18758e97e9de58758e61c7ab4dfb34ba4b92f706. This one is what the code before the fix (commit 243eb8f)
# gave for the same two setups without that one mark: every other draw is as it was.
OLD_SEEDS = (0, 1, 2, 3, 7, 11, 42, 1000, 99991, 2 ** 31)
OLD_DRAWS = "f16d78a7087a2c774cd05786a50f58c6d0da5e909c9d02fdf463302b2e991c64"


def test_old_dice_of_the_new_wording_draw_as_before():
    import hashlib
    outs = []
    for s in old_dice_states():
        for step in (False, True):
            for seed in OLD_SEEDS:
                o = run_at(s, seed, step)
                outs.append([o[0], o[3]])
    # a few in words, so that a failure says what moved
    assert outs[0][1].split("\n")[:3] == ["subj1_identity = steam train", "subj1_attire = with warm light inside", "subj1_state = idling quietly"], outs[0][1]
    assert outs[10][1].split("\n")[0] == "combination 1 of 60,092,928", outs[10][1]
    assert outs[20][1].split("\n")[4:6] == ["subj2_identity = whale", "subj2_appearance = scruffy"], outs[20][1]
    assert outs[30][1].split("\n")[0] == "combination 1 of 847,756,385,280", outs[30][1]  # (22,889,422,402,560 with the empty slot's draw)
    assert not any("subj3_" in o[1] for o in outs), "nobody is drawn into the empty third slot"
    assert hashlib.sha256(json.dumps([o[1] for o in outs]).encode()).hexdigest() == OLD_DRAWS
    # the unmarked cast values are still in the prompt, untouched by the draws beside them
    assert "tired mood" in outs[20][0], outs[20][0]


def test_old_vary_lists_draw_as_before():
    """The recorded old setups that vary something: read under the new wording they make the very same picks. Not the
    11 whose recording holds a draw into a slot nobody is in (audit finding 2): those now draw nobody there."""
    import os
    import re
    subj = re.compile(r"^(?:s\d+_)?subj(\d+)_")

    def into_empty(picks, vals):
        return any(m and not vals.get(f"subj{m.group(1)}_identity") for m in map(subj.match, picks.split("\n")))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "baseline_redesign.json"), encoding="utf-8") as f:
        base = json.load(f)
    n = gone = 0
    for key in ("ui_cases", "editor_cases"):
        for case in base[key]:
            s = case["state"]
            if not (isinstance(s, dict) and s.get("vary") and isinstance(case["out"], list)):
                continue
            out = Node().run(json.dumps(dict(s, wording=2)), case["seed"], case["pick_mode"], case["check_level"], length=case["length"])
            vals = s["vals"] if isinstance(s.get("vals"), dict) else {}
            if into_empty(case["out"][3], vals):
                assert not into_empty(out[3], vals), (key, case["seed"], out[3])
                gone += 1
                continue
            assert out[3] == case["out"][3], (key, case["seed"], out[3], case["out"][3])
            n += " = " in out[3]
    assert n >= 30 and gone == 11, (n, gone)


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
