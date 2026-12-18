from vwm.lexicon import base_form, gerund, phased, traits_of


def test_traits():
    assert {"night", "urban", "wet"} <= traits_of("A neon alley in the rain")
    assert traits_of("") == set() and traits_of("zzz") == set()


def test_verb_forms():
    assert [base_form(v) for v in ("opens", "watches", "cries", "goes", "kisses", "runs")] == ["open", "watch", "cry", "go", "kiss", "run"]
    assert [gerund(v) for v in ("opens", "runs", "smiles", "dies", "sits", "sees")] == ["opening", "running", "smiling", "dying", "sitting", "seeing"]
    assert phased("opens", "starts") == "starts to open" and phased("runs", "keeps") == "keeps running"
    assert phased("opens", "") == "opens"
