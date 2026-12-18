"""The nodes as ComfyUI calls them, and the manual controls."""
import importlib.util
import os

from vwm import graph as G, node as N

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def defaults(cls, **over):
    """The node's inputs at their first value, as a new node in ComfyUI has them."""
    req = cls.INPUT_TYPES()["required"]
    kw = {k: (v[1].get("default") if len(v) > 1 and isinstance(v[0], str) else v[0][0]) for k, v in req.items()}
    kw.update(over)
    return kw


def test_package_registers_three_nodes():
    spec = importlib.util.spec_from_file_location("vwm_pkg", os.path.join(ROOT, "__init__.py"),
                                                  submodule_search_locations=[ROOT])
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert set(mod.NODE_CLASS_MAPPINGS) == {"VWMPrompt", "VWMSubject", "VWMReference"}
    assert mod.WEB_DIRECTORY == "./web" and os.path.isfile(os.path.join(ROOT, "web", "picks.js"))


def test_prompt_node_runs_with_defaults():
    prompt, why, warn, frames = N.VWMPrompt().run(**defaults(N.VWMPrompt))
    assert prompt.startswith("integrated_multimodal_description: [Shot 1] ") and frames == 243
    assert why.startswith("place: ") and isinstance(warn, str)


def test_every_field_has_auto_off_and_text():
    req = N.VWMPrompt.INPUT_TYPES()["required"]
    for f in G.load().order:
        assert req[f][0][:2] == ["(auto)", "(off)"] and req[f + "_text"][0] == "STRING"


def test_locked_off_and_own_words():
    kw = defaults(N.VWMPrompt, place="in a cozy cafe", time_text="at the blue hour", music="(off)", seed=5)
    prompt, why, *_ = N.VWMPrompt().run(**kw)
    assert "in a cozy cafe, at the blue hour" in prompt and "non_diegetic_music: N/A" in prompt
    assert "place: in a cozy cafe  [locked]" in why and "music score: -  [off]" in why


def test_seed_changes_unlocked_only():
    outs = [N.build(seed=s, fields={"place": ("in a hushed library", "")}) for s in range(5)]
    assert len({o[0] for o in outs}) > 2 and all("in a hushed library" in o[0] for o in outs)


def test_fill_none_writes_only_what_you_set():
    p, *_ = N.build(fill="none", fields={"subject": ("woman", "")}, beats_text="S1 waves")
    assert p.startswith("integrated_multimodal_description: [Shot 1] A woman waves.")


def test_auto_beats_and_subject_chain():
    subs = N.VWMSubject().run(**defaults(N.VWMSubject, noun_text="lighthouse keeper", outfit="a wool sweater"))[0]
    subs = N.VWMSubject().run(**defaults(N.VWMSubject, subjects=subs))[0]  # noun (auto): the web picks one
    p, why, warn, _ = N.build(seed=2, subjects=subs, beats_text="S1 ?\nwhile S2 ?\nthen S1 ?")
    assert "A lighthouse keeper in a wool sweater" in p and p.count("?") == 0
    assert "S1: your words add" not in warn


def test_reference_chain_and_ref2va():
    refs = N.VWMReference().run("picture · subject definition", "(none)", "(none)", "(not stated)")[0]
    refs = N.VWMReference().run("audio · reference", "(none)", "S1", "(not stated)", refs=refs)[0]
    subs = N.VWMSubject().run(**defaults(N.VWMSubject, noun_text="woman", source="Picture 1", hair="a silver bob"))[0]
    p, _, warn, _ = N.build(mode="ref2va", subjects=subs, refs=refs, beats_text="S1 turns")
    assert "<Subject 1> is the woman in <Picture 1>, now with a silver bob." in p
    assert "<Audio 1> is the voice-timbre reference for <Subject 1>." in p
    assert "written as partially_preserved" in warn


def test_t2va_leaves_references_out_and_says_so():
    subs = N.VWMSubject().run(**defaults(N.VWMSubject, noun_text="woman", source="Picture 1"))[0]
    p, _, warn, _ = N.build(subjects=subs, beats_text="S1 turns")
    assert "<Picture" not in p and "only written in ref2va" in warn


def test_length_snaps_and_checks_fire():
    _, _, warn, frames = N.build(length=250, fields={"place": ("(auto)", "a street with no cars")}, beats_text="S1 says \"hi\"")
    assert frames == 243 and "17k+5" in warn and 'says "no"' in warn and "quotation marks" in warn


def test_weights_and_ban_controls():
    for s in range(8):
        p, *_ = N.build(seed=s, ban="rain, fog, snow", fields={"place": ("on a quiet beach", "")})
        assert "rain" not in p.split("overall")[0] and "fog" not in p
