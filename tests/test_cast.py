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
    assert "appear together" not in d and "<Subject 1> walks slowly forward. <Subject 2> walks slowly forward." in d, d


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
    assert "<Subject 1> walks slowly forward. In the background, spectators go about their business." in out, out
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
    assert "<Subject 1>: an elderly woman with grey hair, on the left of the frame." in out, out
    assert "<Subject 2>: the man shown in <Picture 1>." in out and "teenage" not in out, out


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


def test_cast_fields_are_not_drawn_yet():
    # (the dice for them come later: marked to vary, they keep their value and count for nothing)
    s = st(**person(1, age="elderly"))
    s["vary"] = ["subj1_age", "subj1_hair", "extras_who"]
    out = run(s)
    assert out[3] == "(nothing set to random)" and "An elderly woman walks" in out[0], out[3]


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
