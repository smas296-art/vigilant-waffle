"""Runs without ComfyUI:  python tests/test_node.py"""
from _load import load_core

m = load_core()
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
        if len(spec_) > 1 and spec_[1].get("forceInput"):
            continue  # a socket with no widget: ComfyUI sends nothing unless it's connected
        kw[k] = spec_[0][0] if isinstance(spec_[0], list) else spec_[1]["default"]
    return kw


def opt(group, ends):
    return next(o for o in m.flat(C["subjects"][group]) if o.endswith(ends))


def run(mode="t2va", shots=1, length="124 (~5.17s)", **over):
    length = over.pop("length", length)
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
    assert "The woman shown in <Picture 1>" in p  # named by identity (multi-subject design)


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
        p, picks = run(seed=s, subj1_identity=m.RANDOM, subj1_attire=coat)[0::3][:2]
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


# ---------------- weighted options and step-through ----------------
def with_cfg(c):
    class _C:
        def __enter__(self):
            self.real = m.cfg
            m.cfg = lambda: c
        def __exit__(self, *a):
            m.cfg = self.real
    return _C()


def test_weights_shape_random_picks():
    import copy
    c = copy.deepcopy(C)
    c["fields"]["weather"] = {"in heavy rain": 9, "under clear skies": 1, "in thick fog": 0}
    with with_cfg(c):
        got = [run(seed=s, s1_weather=m.RANDOM)[0] for s in range(400)]
    rain = sum("in heavy rain" in p for p in got)
    fog = sum("in thick fog" in p for p in got)
    assert fog == 0, "weight 0 must never be picked"
    assert 320 <= rain <= 395, f"expected about 90% rain, got {rain}/400"


def test_bad_weight_is_reported():
    import copy
    c = copy.deepcopy(C)
    c["fields"]["weather"] = {"in heavy rain": -1}
    with with_cfg(c):
        assert raises(lambda: run(s1_weather=m.RANDOM))


def test_step_through_covers_every_combination_once():
    fox = opt("identity", "red fox")
    over = dict(pick_mode=m.PICK_MODES[1], subj1_identity=fox, subj1_attire=m.RANDOM,
                s1_weather=m.RANDOM, mus_tempo=m.RANDOM)
    info = run(seed=0, **over)[3].split("\n")[0]
    total = int(info.split(" of ")[1].split()[0].replace(",", ""))
    animal_attire = sum(1 for x in m.flat(C["subjects"]["attire"]) if x.startswith("animal" + m.SEP)) + 1  # + (none)
    assert total == animal_attire * len(C["fields"]["weather"]) * len(C["music"]["tempo"]), total
    outs = [run(seed=s, **over)[0] for s in range(total)]
    assert len(set(outs)) == total, "every seed below the total must give a different prompt"
    assert run(seed=total, **over)[0] == outs[0], "seed = total wraps back to the first combination"


def test_step_through_is_type_aware():
    over = dict(pick_mode=m.PICK_MODES[1], subj1_identity=m.RANDOM, subj1_attire=m.RANDOM)
    info = run(seed=0, **over)[3].split("\n")[0]
    total = int(info.split(" of ")[1].split()[0].replace(",", ""))
    S = C["subjects"]
    expect = 0
    for ident in m.flat(S["identity"], blank=False):
        t = ident.split(m.SEP)[0]
        expect += 1 + sum(1 for x in m.flat(S["attire"]) if x.startswith(t + m.SEP))
    assert total == expect, (total, expect)
    for s in range(0, total, 7):
        picks = run(seed=s, **over)[3]
        ident = [x for x in picks.split("\n") if x.startswith("subj1_identity")][0].split(" = ")[1]
        attire = [x for x in picks.split("\n") if x.startswith("subj1_attire")][0].split(" = ")[1]
        t = next(x.split(m.SEP)[0] for x in m.flat(S["identity"], blank=False) if x.endswith(m.SEP + ident))
        ok = {x.split(m.SEP)[1] for x in m.flat(S["attire"]) if x.startswith(t + m.SEP)} | {"(none)"}
        assert attire in ok, (ident, attire)


def test_step_through_ignores_unused_shots_and_subjects():
    over = dict(pick_mode=m.PICK_MODES[1], random_scope=m.SCOPES[1], subj1_identity=opt("identity", "woman"))
    picks = run(seed=5, **over)[3]
    assert "s2_" not in picks and "subj2_" not in picks and "s1_subj2_action" not in picks, picks
    import copy
    c = copy.deepcopy(C)
    c["fields"]["weather"] = {"in heavy rain": 2, "in thick fog": 0, "under clear skies": 1}
    with with_cfg(c):
        o = dict(pick_mode=m.PICK_MODES[1], s1_weather=m.RANDOM)
        assert "of 2" in run(seed=0, **o)[3], "weight-0 option must not be counted"
        assert not any("thick fog" in run(seed=s, **o)[0] for s in range(2))


# ---------------- prompt checker ----------------
def warnings(**over):
    return run(subj1_identity=opt("identity", "woman"), **over)[6]


def test_checker_flags_negative_phrasing():
    assert "negative prompt" in warnings(s1_extra="No people in the background.")
    assert "No problems found." == warnings(s1_extra="An empty street behind her.")


def test_checker_flags_quoted_dialogue_and_ranges():
    assert "quotation marks" in warnings(s1_extra='She says "hello" softly.')
    assert "time range" in warnings(s1_extra="[2s-4s] she turns around.")


def test_checker_fixes_and_flags_dialogue():
    p, *_, w = run(subj1_identity=opt("identity", "woman"), s1_speaker="S1", s1_dialogue_line='"Over here"')
    assert "<d>[English] Over here.</d>" in p, p
    assert "removed the quotation marks" in w and "added a full stop" in w
    assert "ellipsis" in warnings(s1_speaker="S1", s1_dialogue_line="Well... maybe.")
    assert "emoji" in warnings(s1_speaker="S1", s1_dialogue_line="Great \U0001F600!")
    assert "no speaker" in warnings(s1_dialogue_line="Hello.")


def test_checker_strict_stops_and_off_is_silent():
    bad = dict(subj1_identity=opt("identity", "woman"), s1_extra="Do not show any cars.")
    assert raises(lambda: run(check_level=m.CHECKS[1], **bad))
    assert run(check_level=m.CHECKS[2], **bad)[6] == "(checks off)"
    # auto-fixes alone never stop a strict run
    assert not raises(lambda: run(check_level=m.CHECKS[1], subj1_identity=opt("identity", "woman"),
                                  s1_speaker="S1", s1_dialogue_line="Over here"))


def test_checker_ref_roles_and_word_count():
    w = run("ref2va", subj1_identity=opt("identity", "woman"), subj1_source="Picture 2", s1_anchor="Picture 1")[6]
    assert 'role is still "unused"' in w and "frame anchor" in w and "350-500" in w


# ---------------- size, length, embedding ----------------
def test_aspect_presets_are_multiples_of_32():
    for name, wh in m.ASPECTS.items():
        if wh:
            assert wh[0] % 32 == 0 and wh[1] % 32 == 0, name
    out = run(aspect="9:16 · 768×1344")
    assert (out[4], out[5]) == (768, 1344)


def test_custom_size_and_length_snap():
    out = run(aspect="custom", custom_width=1350, custom_height=770,
              length=m.CUSTOM_LEN, custom_length=200)
    assert (out[4], out[5]) == (1344, 768)
    assert out[1] == 209 and (out[1] - 5) % 17 == 0, out[1]
    assert "snapped to 1344×768" in out[6] and "snapped to 209" in out[6]
    for n in range(22, 482):
        assert (m.snap_len(n) - 5) % 17 == 0 and m.snap_len(n) <= 481


def test_embedding_goes_first_in_shot_one():
    p = run(subj1_identity=opt("identity", "woman"), style_embedding="film_grain")[0]
    assert "[Shot 1] embedding:film_grain Cinematic" in p, p


def error_of(fn):
    try:
        fn()
    except ValueError as e:
        return str(e)
    return None


def test_varying_identity_with_no_identities_of_its_type_is_explained():
    """Audit finding 1: a type that no longer has identities gave ZeroDivisionError in step-through
    and a silently empty subject in random mode."""
    kw = {"subj1_identity": m.RANDOM, "subj1_appearance": "ghost" + m.SEP + "translucent"}
    for step in (True, False):
        msg = error_of(lambda: Node.resolve(dict(kw), C, seed=3, step=step))
        assert msg and "Subject 1" in msg and "ghost" in msg, (step, msg)


def test_all_zero_weights_are_explained():
    """Audit finding 4: README says weight 0 is never picked; with every option at 0 one was picked anyway."""
    import copy
    c = copy.deepcopy(C)
    c["fields"]["lighting"] = {k: 0 for k, _ in m.pairs_of(C["fields"]["lighting"])}
    for step in (True, False):
        msg = error_of(lambda: Node.resolve({"s1_lighting": m.RANDOM}, c, seed=1, step=step))
        assert msg and "lighting" in msg and "weight 0" in msg, (step, msg)
    c["subjects"]["appearance"] = {g: {o: 0 for o in (opts if isinstance(opts, list) else list(opts))}
                                   for g, opts in C["subjects"]["appearance"].items()}
    kw = {"subj1_identity": opt("identity", "woman"), "subj1_appearance": m.RANDOM}
    for step in (True, False):  # the blank choice still has weight 1, so only it can be drawn
        got = {Node.resolve(dict(kw), c, seed=s, step=step)[0]["subj1_appearance"] for s in range(6)}
        assert got == {""}, (step, got)


def test_soundscape_counts_real_sentences():
    """Audit finding 3: five sentences typed into the extra box gave a 6-sentence soundscape, even on strict."""
    five = "A dog barks. A car passes! Rain falls? Wind howls. A bell rings."
    assert m.sentence_count(five) == 5
    assert m.sentence_count("One sentence") == 1 and m.sentence_count("  ") == 0
    assert m.sentence_count("Wait... then a crash.") == 2
    assert raises(lambda: run(check_level=m.CHECKS[1], extra_soundscape=five))       # strict stops
    out = run(check_level=m.CHECKS[0], extra_soundscape=five)                         # warn runs, says so
    assert "overall_soundscape has 6 sentences" in out[6], out[6]
    assert not raises(lambda: run(check_level=m.CHECKS[1], extra_soundscape="A dog barks. A car passes."))


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
