"""Subjects kept from a reference: every look part is kept unless you change it, and each change is handled as you say."""
from vwm import beats as B, check, write as W

V = {"place": "in a cozy cafe"}
PIC = [{"kind": "picture", "role": "subject definition"}]


def run(notes=None, beats="S1 walks", **kw):
    notes = notes if notes is not None else []
    s = {1: W.subject(noun="woman", source="Picture 1", n=1, **kw)}
    out = W.ref2va(V, s, PIC, B.parse(beats), 243, notes=notes)
    return dict((b.split(":\n")[0], b.split(":\n")[1].split("\n")) for b in out.split("\n\n"))


def test_nothing_changed_writes_nothing_of_the_look():
    sec = run()
    assert sec["subject_definitions"] == ["<Subject 1> is the woman in <Picture 1>."]


def test_change_lowers_to_partially_preserved_by_default():
    notes = []
    sec = run(notes, outfit="a yellow raincoat", hair="short grey hair")
    assert sec["subject_definitions"] == ["<Subject 1> is the woman in <Picture 1>, now in a yellow raincoat, with short grey hair."]
    assert sec["retention_analysis"] == [
        "<Subject 1> (appears in [Shot 1]): partially_preserved - <Subject 1> keeps its identity and key features from "
        "<Picture 1>; only its outfit and hair change, as described. Everything else follows <Picture 1>."]
    assert any("written as partially_preserved" in n for n in notes)


def test_change_dropped_keeps_fully_preserved():
    notes = []
    sec = run(notes, outfit="a yellow raincoat", on_change=W.ON_CHANGE[1])
    assert sec["subject_definitions"] == ["<Subject 1> is the woman in <Picture 1>."]
    assert "fully_preserved - " in sec["retention_analysis"][0]
    assert any("outfit change is not written" in n for n in notes)


def test_change_kept_fully_preserved_experimental():
    sec = run(props="a paper lantern", on_change=W.ON_CHANGE[2])
    assert sec["subject_definitions"] == ["<Subject 1> is the woman in <Picture 1>, now holding a paper lantern."]
    assert sec["retention_analysis"][0].endswith(
        "fully_preserved - <Subject 1> keeps the look defined by <Picture 1> exactly as it appears, except its props, which change as described.")


def test_where_in_reference_and_stage_position():
    sec = run(where_in_ref="on the left", position="on the right")
    assert sec["subject_definitions"] == ["<Subject 1> is the woman on the left of <Picture 1>."]
    assert "<Subject 1>, on the right of the frame, walks." in sec["detailed_description"][-1]


def test_loose_retention_writes_the_words():
    sec = run(retention="weak_reference", outfit="in a grey coat", body="tall")
    assert sec["subject_definitions"] == ["<Subject 1> is a tall woman in a grey coat, loosely based on <Picture 1>."]


def test_kept_look_named_in_beats_is_flagged():
    notes = []
    s = {1: W.subject(noun="woman", source="Picture 1", outfit="a raincoat", n=1)}
    bs = B.parse("S1 brushes her blonde hair\nS1 buttons her coat")
    check.kept_words(s, bs, "", notes)
    assert len(notes) == 1 and "keeps their hair" in notes[0] and "'blonde'" in notes[0]  # outfit is a change: no flag


def test_missing_reference_is_noted():
    notes = []
    s = {1: W.subject(noun="woman", source="Picture 3", n=1)}
    W.ref2va(V, s, PIC, B.parse("S1 walks"), 243, notes=notes)
    assert any("no reference is <Picture 3>" in n for n in notes)
    assert any("<Picture 1> is a subject definition but no subject" in n for n in notes)
