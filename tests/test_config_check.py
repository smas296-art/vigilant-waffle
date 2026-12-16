"""tools/check_config.py: the options file's schema and the checks a schema can't make. Runs without ComfyUI:
python tests/test_config_check.py  (the schema tests are skipped when jsonschema is not installed)"""
import copy
import json
import os
import sys

from _load import load_core, ROOT

core = load_core()
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_config as C  # noqa: E402

with open(os.path.join(ROOT, "prompt_options.json"), encoding="utf-8") as f:
    GOOD = json.load(f)
try:
    import jsonschema  # noqa: F401
    HAVE_SCHEMA = True
except ImportError:
    HAVE_SCHEMA = False


def changed(**kw):
    c = copy.deepcopy(GOOD)
    for path, x in kw.items():
        d, keys = c, path.split("__")
        for k in keys[:-1]:
            d = d[k]
        if x is ...:
            del d[keys[-1]]
        else:
            d[keys[-1]] = x
    return c


def sem(c):
    return C.semantic_problems(c, "f")


def test_the_shipped_file_and_what_the_nodes_read_pass():
    assert C.main([]) == 0
    assert sem(GOOD) == [] and sem(core.cfg()) == [] and sem(core.cfg_for(["library"])) == []


def test_the_built_in_looks_pass():
    """h3_core.LOOKS is what an older file without "looks" gets; it must be as valid as the file's own."""
    assert sem(dict(GOOD, looks=core.LOOKS)) == []


def test_a_stray_brace_in_a_format_template_is_caught():
    p = sem(changed(dialogue_format="<d>[{lang}] {line} {speaker}</d>"))
    assert len(p) == 1 and "unknown place {speaker}" in p[0], p
    p = sem(changed(headers__fl2va="Picture 2 is at {end_time seconds."))
    assert len(p) == 1 and "can't fill this template" in p[0], p
    # and the node really can't fill it: a run in wording 1 would stop
    try:
        "Picture 2 is at {end_time seconds.".format(last_shot=1, end_time="1.00")
        raise AssertionError("str.format accepted it")
    except ValueError:
        pass


def test_headers_v2_may_hold_braces_but_not_unknown_places():
    assert sem(changed(headers_v2__l2va="{last_shot} and {end_time}")) == []
    p = sem(changed(headers_v2__l2va="at {end}"))
    assert len(p) == 1 and "{end}" in p[0], p


def test_a_dialogue_format_without_its_line_is_caught():
    p = sem(changed(dialogue_format="<d>[{lang}]</d>"))
    assert any("no {line}" in x for x in p), p


def test_a_list_with_every_weight_zero_is_caught():
    p = sem(changed(fields__weather={"in heavy rain": 0, "under a clear sky": 0}))
    assert p == ["f: fields.weather: every option has weight 0, so a run that varies it stops"], p
    assert sem(changed(fields__weather={"in heavy rain": 0, "under a clear sky": 1})) == []


def test_a_look_that_names_a_missing_option_or_field_is_caught():
    looks = copy.deepcopy(GOOD["looks"])
    looks["Conversation"]["lighting"] = ["with purple disco light"]
    looks["Conversation"]["snd_thunder"] = ["boom"]
    looks["Conversation"]["camera"] = ["x"]
    p = sem(changed(looks=looks))
    assert any("looks.Conversation.lighting: not an option of fields.lighting: 'with purple disco light'" in x for x in p), p
    assert any("looks.Conversation.snd_thunder: the file has no soundscape.thunder" in x for x in p), p
    assert any("looks.Conversation.camera: no field has this key" in x for x in p), p


def test_a_file_named_on_the_command_line_is_checked(tmp=os.path.join(ROOT, "tests", "_tmp_options.json")):
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(changed(dialogue_format="{line} {who}"), f)
    try:
        assert C.main([tmp]) == 1
    finally:
        os.remove(tmp)


def test_comfyui_start_up_reports_a_broken_hand_edit():
    """The package checks the options it will read when ComfyUI loads it, and only prints: the nodes still load."""
    import contextlib
    import io
    from _load import load_package
    pkg = load_package()
    assert pkg._warn_options() == []
    real = core.cfg
    try:
        pkg.h3_core.cfg = lambda: changed(dialogue_format="{line} {who}")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            got = pkg._warn_options()
        assert len(got) == 1 and buf.getvalue().startswith("[H3 Prompt Builder] prompt_options.json: dialogue_format: unknown place {who}"), buf.getvalue()
        pkg.h3_core.cfg = lambda: 1 / 0
        with contextlib.redirect_stdout(io.StringIO()):
            assert "could not be checked" in pkg._warn_options()[0]
    finally:
        pkg.h3_core.cfg = real


def test_schema_rejects_wrong_types_and_missing_keys():
    if not HAVE_SCHEMA:
        print("   (skipped: no jsonschema)")
        return
    for bad, what in ((changed(max_shots="3"), "max_shots"), (changed(editor_max_shots=12), "editor_max_shots"),
                      (changed(fields__style={"cinematic": -1}), "fields/style"), (changed(fields=...), "fields"),
                      (changed(subjects__max_subjects=4), "subjects/max_subjects"),
                      (changed(looks__Conversation__mount="jib"), "looks/Conversation/mount"),
                      (changed(voices=["a", 3]), "voices")):
        p = C.schema_problems(bad, "f")
        assert p and any(what in x or (what == "fields" and "'fields' is a required property" in x) for x in p), (what, p)
    assert C.schema_problems(GOOD, "f") == []
    assert C.schema_problems(dict(GOOD, my_new_key={"anything": 1}), "f") == []  # new top-level keys are allowed


def test_the_schema_is_itself_valid():
    if not HAVE_SCHEMA:
        print("   (skipped: no jsonschema)")
        return
    import jsonschema
    with open(C.SCHEMA, encoding="utf-8") as f:
        jsonschema.Draft202012Validator.check_schema(json.load(f))


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
