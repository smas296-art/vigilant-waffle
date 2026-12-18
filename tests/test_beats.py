"""Beats: the order is kept exactly; joiners, camera and sound beats, the exact pipe form, phases."""
from vwm import beats as B


def namer(full):
    seen = set()

    def name(n):
        r = full[n] if n not in seen else {1: "the woman", 2: "the man"}[n]
        seen.add(n)
        return r
    return name


def say(text, notes=None):
    return B.sentences(B.parse(text, notes), namer({1: "a woman", 2: "a man"}))


def test_order_and_joiners():
    assert say("S1 opens the door\nwhile S2 watches\nuntil S1 waves") == "A woman opens the door, while a man watches until the woman waves."
    assert say("S1 opens the door\n. S2 watches") == "A woman opens the door. A man watches."
    # reordering lines reorders the sentences
    assert say("S2 watches\nS1 opens the door") == "A man watches, then a woman opens the door."


def test_same_subject_is_not_repeated():
    assert say("S1 walks forward\nthen S1 sits down") == "A woman walks forward, then sits down."
    assert say("S1 walks forward\nwhile S1 hums") == "A woman walks forward, while the woman hums."


def test_camera_and_sound():
    assert say("S1 turns\nas camera: push in, slow, small") == "A woman turns as the camera slowly pushes in by a small amount."
    assert say("S1 turns\nsound: a bell rings\nS2 looks up") == "A woman turns. A bell rings. A man looks up."
    notes = []
    assert say("camera: fly upward", notes) == "" and "official camera move" in notes[0]


def test_exact_form():
    assert say("then | S1 | opens | the door | slowly | toward S2 | starts") == "A woman starts to open the door slowly toward a man."
    assert say("| S1,S2 | sits | at the table | | | keeps") == "A woman and a man keep sitting at the table."
    assert say("| S1 | runs | | | into the street |") == "A woman runs into the street."
    notes = []
    B.parse("| bob | runs\nbadjoin | S1 | runs\n| S1 | runs | | | | sometimes", notes)
    assert len(notes) == 3


def test_names_inside_your_words():
    assert say("S1 hands S2 a cup") == "A woman hands a man a cup."
    assert say("S1 ?") == ""  # left for the node to fill
