"""The planned reels (vwm/reels.py): what kind of thing Subject 1 is, how many shots fit, and what each one says."""
import re

import pytest

from vwm import beats as B, graph as G, node as N, reels as R
from vwm.lexicon import KINDS, kind_of


def test_the_classic_showcase_is_the_reel_that_was_tried_on_h3():
    """A person, ten seconds, a steady pace, every shot's first camera: word for word the default of 2.0, which the
    owner ran on H3."""
    text, why = R.plan("showcase", "person", "steady", 10.1, classic=True)
    assert text == N.SHOWCASE and len(why) == 5


def test_trailer_cues_and_short_cuts():
    assert R.roles_of("trailer", 5) == ["opening", "signal", "launch", "pivot", "hero"]
    for n in range(1, 8):
        assert R.roles_of("trailer", n)[-1] == "hero"
    assert len({tuple(line for line in R.plan("trailer", seed=s)[0].splitlines()
                      if line.startswith("sound:")) for s in range(3)}) == 3
    assert N.preview({"prompt": {"beats": N.SHOWCASE}})["reel"] == "showcase"


def test_the_kind_is_read_from_the_noun():
    for noun, kind in (("red sports car", "vehicle"), ("a woman on a horse", "person"), ("street musician", "person"),
                       ("lighthouse keeper", "person"), ("two cats", "animal"), ("old stone tower", "place"),
                       ("a vase of flowers", "object"), ("main subject", ""), ("paper crane", "")):
        assert kind_of(noun) == kind, noun


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("reel", list(R.REELS))
def test_every_reel_reads_cleanly_for_every_kind(reel, kind):
    """Each plan parses with nothing to note, names no look part a kept subject would fight, and has no shot under
    MIN_SHOT seconds, at any length and pace."""
    for secs in (1.0, 3.0, 5.2, 10.1, 15.1):
        for pace in R.PACES:
            for seed in (0, 1, 2):
                text, why = R.plan(reel, kind, pace, secs, seed, graph=G.load())
                notes = []
                shots = B.shots(B.parse(text, notes))
                assert not notes and len(shots) == len(why) == R.count(reel, pace, secs)
                assert secs / len(shots) >= R.MIN_SHOT or len(shots) == 1
    sub = [{"source": "Picture 1"}]
    r = N.preview({"prompt": {"reel": reel, "subject_kind": kind}, "subjects": sub, "refs": [{"role": "picture · subject definition"}]})
    assert r["notes"] == [] and r["kind"] == kind and r["planned"], r["notes"]


def test_a_car_is_never_told_to_walk_or_look():
    for reel in R.REELS:
        for seed in range(6):
            p = N.preview({"prompt": {"mode": "t2va", "subject_text": "red sports car", "reel": reel, "seed": seed}})
            assert p["kind"] == "vehicle" and p["kind_why"] == "read from 'red sports car'"
            assert not re.search(r"\b(walks|looks|glances|strides|breathes|trots)\b", p["prompt"]), (reel, seed)
            # a vehicle stays outdoors: no kitchen, no candlelight
            place = G.load().by_text["place"].get(p["values"]["place"])
            assert place is None or "interior" not in place.tags, p["values"]["place"]


def test_seconds_and_pace_set_the_number_of_shots():
    assert [R.count("showcase", "steady", s) for s in (1.0, 3.0, 5.2, 10.1, 15.1)] == [1, 2, 3, 5, 7]
    assert [R.count("showcase", p, 10.1) for p in R.PACES] == [4, 5, 7]
    assert R.roles_of("showcase", 2) == ["full", "close"] and R.roles_of("showcase", 5) == ["full", "close", "detail", "low", "approach"]
    assert R.roles_of("reveal", 3) == ["detail", "close", "unveil"]  # the whole of it comes last
    five, fifteen = N.preview({"prompt": {"seconds": 5}}), N.preview({"prompt": {"seconds": 15}})
    assert five["shots"] == 3 and fifteen["shots"] == 7
    assert not any("under 1 second" in n for n in five["notes"])
    assert N.preview({"prompt": {"pace": "calm"}})["shots"] == 4 and N.preview({"prompt": {"pace": "brisk"}})["shots"] == 7
    assert N.preview({"prompt": {"reel": "one take"}})["shots"] == 1


def test_the_scene_sets_the_pace_only_on_a_clear_signal():
    class S:
        src = {}
    S.src = {"kinetic": ["mood"]}
    assert R.pace_of(S)[0] == "steady"  # one moving thing is not enough
    S.src = {"kinetic": ["mood", "subject"]}
    assert R.pace_of(S)[0] == "brisk"
    S.src = {"calm": ["place"], "quiet": ["place"], "soft": ["time"], "still": ["mood"]}
    assert R.pace_of(S)[0] == "calm"
    # across many takes the default stays at the five shots it had
    counts = [N.preview({"prompt": {"seed": s}})["shots"] for s in range(40)]
    assert counts.count(5) >= 34


def test_a_new_take_moves_the_camera_and_the_same_seed_does_not():
    plans = {N.preview({"prompt": {"seed": s}})["plan"] for s in range(12)}
    assert len(plans) > 3
    assert N.preview({"prompt": {"seed": 4}})["plan"] == N.preview({"prompt": {"seed": 4}})["plan"]
    text, _ = R.plan("showcase", "person", "steady", 15.1, 3, graph=G.load())
    moves = [c.verb for c, _ in B.shots(B.parse(text))]
    assert all(a != b for a, b in zip(moves, moves[1:]))  # the same move twice running reads as one shot


def test_the_plan_does_not_feed_the_scene():
    """A planned reel is the web's own words: only your picks and your own beats add traits. (Before, the word "read"
    in the default reel made every take an indoor one, with no weather.)"""
    r = N.preview({"prompt": {"seed": 0}})
    assert not any(line.startswith("- beat ") for line in r["why"].splitlines())
    assert any(N.preview({"prompt": {"seed": s}})["values"]["weather"] for s in range(8))
    own = N.preview({"prompt": {"beats": "S1 runs through the rain"}})
    assert own["planned"] is False and own["reel"] == "" and "beat 1: your words add" in own["why"]


def test_the_old_default_text_counts_as_no_beats():
    """A workflow saved by 2.0 holds the old showcase text in beats; untouched, it is planned like an empty box."""
    old = N.preview({"prompt": {"beats": N.SHOWCASE, "subject_text": "red sports car", "mode": "t2va"}})
    assert old["planned"] and "walks" not in old["prompt"]
    edited = N.preview({"prompt": {"beats": N.SHOWCASE + "\nS1 waves"}})
    assert not edited["planned"] and "waves" in edited["prompt"]
    off = N.preview({"prompt": {"reel": R.OFF}})
    assert not off["planned"] and off["shots"] == 1


def test_reel_and_pace_join_the_scene():
    r = N.preview({"prompt": {"reel": "in action"}})
    assert "the reel: adds kinetic" in r["why"]
    r = N.preview({"prompt": {"pace": "calm"}})
    assert "the pace: adds calm" in r["why"] and r["pace_why"] == "you set it"


def test_new_inputs_come_last():
    """A workflow saved before them keeps every widget value in its place."""
    assert list(N.VWMPrompt.INPUT_TYPES()["required"])[-3:] == ["reel", "subject_kind", "pace"]
    assert list(N.VWMSubject.INPUT_TYPES()["required"])[-2:] == ["hold", "hold_words"]
    assert N.VWMPrompt.INPUT_TYPES()["required"]["beats"][1]["default"] == ""


def test_every_list_comes_ranked():
    r = N.preview({"prompt": {"seed": 2, "place": "on a rainy city street"}})
    g = G.load()
    assert set(r["ranks"]) == set(g.order)
    for f in g.order:
        texts = [t for t, _, _ in r["ranks"][f]["fit"]] + [t for t, _ in r["ranks"][f]["hid"]]
        assert sorted(texts) == sorted(g.texts(f))
        scores = [s for _, s, _ in r["ranks"][f]["fit"]]
        assert scores == sorted(scores, reverse=True)
    # the pick itself is ranked against the rest of the scene, so it is never hidden by its own traits
    assert "on a rainy city street" in [t for t, _, _ in r["ranks"]["place"]["fit"]]
    assert any("wet" in why for _, why in r["ranks"]["place"]["hid"] + r["ranks"]["weather"]["hid"]) or r["ranks"]["place"]["hid"] == []


def test_hold_writes_build_and_posture_into_the_definition():
    """An unusual build or posture: said in subject_definitions and in the retention line, with fully_preserved kept, and
    the planned reel names no posture."""
    ref = [{"role": "picture · subject definition"}]
    sub = {"source": "Picture 1", "hold": "build and posture", "hold_words": "a very long neck, bent low"}
    r = N.preview({"prompt": {"seed": 3}, "subjects": [sub], "refs": ref})
    p = r["prompt"]
    assert ("<Subject 1> is the main subject in <Picture 1>, with the exact build, proportions and posture shown there: "
            "a very long neck, bent low.") in p
    assert ("fully_preserved - <Subject 1> keeps the look defined by <Picture 1> exactly as it appears. <Subject 1> holds "
            "its build, its proportions and its posture as <Picture 1> shows them, in every shot.") in p
    assert "stands at ease" not in p and "walks" not in p and "keeps its own posture" in p and r["notes"] == []
    build = N.preview({"prompt": {"seed": 3}, "subjects": [dict(sub, hold="build", hold_words="")], "refs": ref})["prompt"]
    assert "in <Picture 1>, with the exact build and proportions shown there." in build and "stands at ease" in build
    words = N.preview({"prompt": {}, "subjects": [dict(sub, hold="(none)")], "refs": ref})["prompt"]
    assert "<Subject 1> is the main subject in <Picture 1>, a very long neck, bent low." in words
    line = N.subject_preview({"subject": dict(sub, hold="posture", hold_words="")})
    assert line["ref2va"].endswith("in the exact posture shown there.") and "holds its posture as <Picture 1> shows it" in line["retention"]
    # hold only means something for a subject kept from a reference
    loose = N.preview({"prompt": {"mode": "t2va"}, "subjects": [{"noun_text": "heron", "hold": "posture"}]})
    assert any("hold is only written" in n for n in loose["notes"])


def test_taking_over_a_plan_leaves_the_scene_as_it_was():
    """The app writes the plan into beats the moment you edit a shot. Its untouched lines still say nothing about what
    you want, so the scene stays; a line you write does join."""
    for seed in range(6):
        planned = N.preview({"prompt": {"seed": seed}})
        mine = N.preview({"prompt": {"seed": seed, "beats": planned["plan"]}})
        assert mine["prompt"] == planned["prompt"] and mine["values"] == planned["values"], seed
        assert not mine["planned"] or planned["plan"] == N.SHOWCASE  # the old default text is planned again, the same way
    edited = N.preview({"prompt": {"seed": 1, "beats": N.preview({"prompt": {"seed": 1}})["plan"] + "\nS1 runs into the storm"}})
    assert any("your words add" in line for line in edited["why"].splitlines())


def test_the_kind_you_set_picks_the_subject_and_the_scene_follows():
    """Text to video, the subject left to the web: with the kind set, the web picks a subject of that kind first and
    the place, light and sound follow it. With no kind set it picks a person or an animal, as before."""
    P = lambda **k: N.prompt_result(N._fill(N.VWMPrompt, dict(k, mode="t2va")), None, None)
    g = G.load()
    for kind in ("animal", "vehicle", "object", "place"):
        for seed in range(25):
            r = P(subject_kind=kind, seed=seed)
            noun = r["values"]["subject"]
            assert noun and kind in g.option("subject", noun).tags, (kind, seed, noun)
            assert r["kind"] == kind and not r["notes"], (kind, seed, r["notes"])
            if kind in ("vehicle", "place"):
                assert "interior" not in g.option("place", r["values"]["place"]).tags, (kind, seed)
    for seed in range(40):
        r = P(seed=seed)
        assert r["kind"] in ("person", "animal"), (seed, r["values"]["subject"])
    # the others are still in the list, with the reason they are not picked unasked
    hid = dict(P(seed=1)["ranks"]["subject"]["hid"])
    assert hid["lighthouse"] == "by default S1 is a person or an animal, which rules out place"
    # and one you lock is read for what it is
    r = P(subject="lighthouse", seed=1)
    assert r["kind"] == "place" and "walks" not in r["prompt"]


def test_no_reel_and_a_thing_that_is_not_alive_writes_no_listed_action():
    r = N.prompt_result(N._fill(N.VWMPrompt, {"mode": "t2va", "subject_kind": "vehicle", "reel": "(off)", "seed": 1}), None, None)
    assert "action" in r["unused"] and not r["values"]["action"]
    assert "is present in the scene" in r["prompt"]


def test_a_held_posture_rewords_only_what_has_one():
    """Hold is about the reference: a person or an animal gets the posture-neutral lines in reference to video; a car's
    lines name no posture to begin with, and text to video has no reference to hold."""
    sub = lambda **k: N.VWMSubject().run(**N._fill(N.VWMSubject, dict({"source": "Picture 1", "hold": "posture"}, **k)))[0]
    P = lambda subs, **k: N.prompt_result(N._fill(N.VWMPrompt, k), subs, None)
    assert "keeps its own posture" in P(sub())["prompt"]
    car = P(sub(), subject_kind="vehicle")["prompt"]
    assert "keeps its own posture" not in car and "sits parked" in car
    assert "in the exact posture shown there" in car  # the definition still holds it
    assert "keeps its own posture" not in P(sub(), mode="t2va")["prompt"]


def test_a_picture_a_subject_names_needs_no_reference_node():
    """With no picture Reference node, Picture 1 (and 2, 3) are taken to be pictures of the subjects that name them;
    with one, a picture nobody added is still noted."""
    sub = lambda src, subs=None: N.VWMSubject().run(**N._fill(N.VWMSubject, {"source": src}), subjects=subs)[0]
    r = N.prompt_result(N._fill(N.VWMPrompt, {}), sub("Picture 2", sub("Picture 1")), None)
    assert not r["notes"], r["notes"]
    assert "<Subject 2> is the main subject in <Picture 2>" in r["prompt"] or "<Picture 2>" in r["prompt"]
    ref = N.VWMReference().run(**N._fill(N.VWMReference, {}))[0]
    r = N.prompt_result(N._fill(N.VWMPrompt, {}), sub("Picture 2", sub("Picture 1")), ref)
    assert any("no reference is <Picture 2>" in n for n in r["notes"])


def test_a_held_posture_is_kept_by_every_reel():
    """No reel names a posture or a gait for a person or an animal whose posture is held from the reference."""
    gait = re.compile(r"\bS1 [^.]*\b(stands?|sits?|runs?|running|walks?|strides?|bounds?|crouch\w*|kneels?)\b")
    for reel in R.REELS:
        for kind in ("person", "animal"):
            text, _ = R.plan(reel, kind, "steady", 15.1, 3, held=True)
            said = [ln for ln in text.splitlines() if ln.startswith("S1 ") and gait.search(ln)]
            assert not said, (reel, kind, said)


def test_your_own_beats_keep_their_style_and_ambience():
    """The trailer goes quiet (no style, no ambience) because it carries its own cues. Beats you wrote carry none, so
    with the reel left at its default they keep both; a trailer written into beats by the app stays quiet."""
    P = lambda **k: N.prompt_result(N._fill(N.VWMPrompt, dict({"mode": "ref2va", "seed": 2}, **k)), None, None)
    mine = P(beats="S1 waves at the camera\ncut: close-up of S1, push in\nS1 smiles")
    assert mine["values"]["ambience"] and "overall_soundscape:\nN/A" not in mine["prompt"]
    assert "use shot sounds" not in str(mine["why"])
    plan = P()
    assert not plan["values"]["ambience"] and not plan["values"]["style"]
    kept = P(beats=plan["plan"])
    assert not kept["values"]["ambience"] and not kept["values"]["style"]
    assert kept["prompt"] == plan["prompt"]


def test_the_storyboard_backdrop_follows_the_scene():
    """The frames sketch the setting the scene names: its sky, its land and its air, never one fixed landscape."""
    P = lambda **k: N.prompt_result(N._fill(N.VWMPrompt, k), None, None)["backdrop"]
    assert P(place="in a crowded night market", time="at night", weather="in light rain") == {"sky": "night", "land": "urban", "air": "rain"}
    assert P(place="in a dim kitchen at home", time="in the morning", weather="under clear skies") == {"sky": "day", "land": "interior", "air": "clear"}
    assert P(place="on a quiet beach", time="at dawn", weather="in thick fog") == {"sky": "dawn", "land": "water", "air": "fog"}
    assert P(place="in an empty desert", time="at dusk", weather="in falling snow") == {"sky": "dusk", "land": "open", "air": "snow"}
