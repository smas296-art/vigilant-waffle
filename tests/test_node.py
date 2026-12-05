"""Runs without ComfyUI:  python tests/test_node.py"""
import importlib.util
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("h3node", os.path.join(ROOT, "__init__.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
Node = m.H3PromptBuilder
C = m.cfg()


def defaults():
    """Widget values exactly as ComfyUI would send them for a fresh node."""
    it = Node.INPUT_TYPES()
    kw = {}
    for k, spec_ in it["required"].items():
        if isinstance(spec_[0], list):
            opts = spec_[1] if len(spec_) > 1 else {}
            kw[k] = opts.get("default", spec_[0][0])
        else:
            kw[k] = spec_[1].get("default")
    for k, spec_ in it["optional"].items():
        kw[k] = spec_[1]["default"]
    return kw


def opt(group, ends):
    return next(o for o in m.flat(C["subjects"][group]) if o.endswith(ends))


def run(mode="t2va", shots=1, length="124 (~5.17s)", **over):
    kw = defaults()
    kw.update(over)
    for k in ("mode", "length_frames", "shot_count"):
        kw.pop(k, None)
    return Node().build(mode, length, shots, **kw)


def raises(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


def test_defaults_are_not_random():
    kw = defaults()
    assert m.RANDOM not in kw.values(), "fresh node must not default to (random)"


def test_t2va_envelope():
    p = run(subj1_identity=opt("identity", "woman"))[0]
    assert p.startswith("integrated_multimodal_description: [Shot 1]")
    assert "\noverall_soundscape: " in p and "\nnon_diegetic_music: " in p


def test_i2va_header_and_picture_reference():
    p = run("i2va", subj1_identity=opt("identity", "woman"))[0]
    assert p.startswith("For the target video, at 0.00 seconds into the target video, <Picture 1>")
    assert "The subject in <Picture 1>" in p


def test_l2va_closes_on_picture():
    p = run("l2va", shots=2, s2_cut_time_s=3.0, subj1_identity=opt("identity", "woman"))[0]
    assert p.rstrip().split("\n")[2].endswith("The final frame matches <Picture 1>.")


def test_ref2va_six_sections_in_order():
    p = run("ref2va", subj1_identity=opt("identity", "red fox"), subj1_source="Picture 2",
            pic2_role="reference sheet (multi-panel)")[0]
    keys = [line.split(":")[0] for line in p.split("\n")]
    assert keys == ["subject_definitions", "summary", "retention_analysis",
                    "detailed_description", "overall_soundscape", "non_diegetic_music"]
    assert "across the panels of <Picture 2>" in p


def test_bad_cut_time_raises():
    assert raises(lambda: run(shots=2, s2_cut_time_s=9.0))
    assert raises(lambda: run(shots=3, s2_cut_time_s=3.0, s3_cut_time_s=2.0))


def test_too_many_soundscape_sentences_raises():
    # The sample config tops out at 3 dropdown sentences + 1 extra = 4, so add a 4th sound group.
    import copy
    real = m.cfg
    big = copy.deepcopy(C)
    big["soundscape"]["weather_sfx"] = ["thunder rolling in the distance"]
    m.cfg = lambda: big
    try:
        full = dict(snd_ambient="steady rain", snd_action_sfx="pages turning",
                    snd_human_nonverbal="a short sigh", snd_weather_sfx="thunder rolling in the distance")
        assert not raises(lambda: run(**full))                          # 4 sentences: fine
        assert raises(lambda: run(extra_soundscape="A dog barks.", **full))  # 5: node stops
    finally:
        m.cfg = real


def test_random_is_repeatable_and_varies():
    over = dict(subj1_identity=m.RANDOM, s1_setting=m.RANDOM, s1_lighting=m.RANDOM, snd_ambient=m.RANDOM)
    a = run(seed=7, **over)[0]
    b = run(seed=7, **over)[0]
    assert a == b, "same seed must give the same prompt"
    outs = {run(seed=s, **over)[0] for s in range(30)}
    assert len(outs) > 20, f"expected variety, got {len(outs)} distinct prompts"


def test_random_keeps_fixed_fields_and_type():
    coat = opt("attire", "red wool coat")
    for s in range(40):
        p, _, _, picks = run(seed=s, subj1_identity=m.RANDOM, subj1_attire=coat)
        assert "long red wool coat" in p
        ident = [x for x in picks.split("\n") if x.startswith("subj1_identity")][0]
        human = [x.split(m.SEP)[1] for x in m.flat(C["subjects"]["identity"]) if x.startswith("human" + m.SEP)]
        assert ident.split(" = ")[1] in human, ident


def test_random_attribute_matches_identity_type():
    fox = opt("identity", "red fox")
    animal = {x.split(m.SEP)[1] for x in m.flat(C["subjects"]["attire"]) if x.startswith("animal" + m.SEP)}
    for s in range(40):
        picks = run(seed=s, subj1_identity=fox, subj1_attire=m.RANDOM)[3]
        val = [x for x in picks.split("\n") if x.startswith("subj1_attire")][0].split(" = ")[1]
        assert val == "(none)" or val in animal, val


def test_unused_subject_stays_off():
    p = run(seed=3, subj2_identity="", subj2_attire=m.RANDOM)[0]
    assert "<Subject 2>" not in p and p.count(".") > 0


def test_every_dropdown_scope():
    base = dict(subj1_identity=opt("identity", "woman"))
    outs = {run(seed=s, random_scope=m.SCOPES[1], **base)[0] for s in range(20)}
    assert len(outs) > 15


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
