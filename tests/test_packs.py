"""Option packs (docs/superpowers/specs/2026-12-16-option-packs-design.md). Runs without ComfyUI:  python tests/test_packs.py"""
import contextlib
import copy
import importlib
import io
import json
import os
import shutil
import sys
import tempfile

from _load import load_core, load_package, PKG, ROOT

core = load_core()
load_package()
ui = importlib.import_module(PKG + ".h3_ui")
P = core.packs_mod
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_packs  # noqa: E402
import check_packs  # noqa: E402

LEGACY = os.path.join(ROOT, "prompt_options.json")


def run(state, seed=0, pick=None):
    return ui.H3PromptBuilderUI().run(json.dumps(state), seed, pick or core.PICK_MODES[0], core.CHECKS[0])


def st(vals, vary=(), shots=1, **extra):
    s = {"v": 1, "wording": 2, "ui": {"mode": "t2va", "len": 243, "lenMode": "preset", "shots": shots}, "vals": vals, "vary": list(vary)}
    s.update(extra)
    return s


@contextlib.contextmanager
def tmp_options():
    """A copy of options/ to change; h3_packs reads it when given its path."""
    d = tempfile.mkdtemp()
    try:
        shutil.copytree(P.OPTIONS, os.path.join(d, "options"))
        yield os.path.join(d, "options")
    finally:
        shutil.rmtree(d)


def write(path, d):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f)


# ---------- the built-in options did not change ----------
def test_core_compiles_to_the_shipped_options_word_for_word():
    with open(LEGACY, encoding="utf-8") as f:
        text = f.read()
    packs = P.read_all()
    base, _ = P.compile_base([p for p in packs if p["id"] == "core"])
    assert build_packs.dump_legacy(base) == text  # byte for byte, key order included
    assert core.cfg() == json.loads(text) == core.cfg_for(None) == core.cfg_for([])


def test_core_lists_are_the_ones_baselines_were_recorded_with():
    """tests/test_baseline.py freezes the lists; here the same lists come out of the packs, in the same order."""
    with open(LEGACY, encoding="utf-8") as f:
        legacy = json.load(f)
    c = P.config()
    for path in ("fields", "subjects", "soundscape", "music", "cast", "voices", "onscreen_text", "looks"):
        assert json.dumps(c[path]) == json.dumps(legacy[path]), path


def test_every_core_option_has_an_id_unique_in_its_category():
    core_pack = next(p for p in P.read_all() if p["id"] == "core")
    assert len(core_pack["categories"]) == 34
    for name, c in core_pack["categories"].items():
        ids = [o["id"] for _, opts in check_packs.lists(c) for o in opts]
        assert len(ids) == len(set(ids)), name


def test_build_and_check_tools_agree_with_the_repo():
    with contextlib.redirect_stdout(io.StringIO()) as out:
        assert build_packs.main(["--check"]) == 0, out.getvalue()
        assert check_packs.main() == 0, out.getvalue()


# ---------- the general pack: the everyday base a new node starts with ----------
def test_general_is_on_for_new_nodes_and_the_library_is_not():
    packs = {p["id"]: p for p in P.index()["packs"]}
    assert packs["general"]["default"] is True and packs["library"]["default"] is False
    assert packs["general"]["count"] >= 700, packs["general"]["count"]
    assert not P.state()["extras"]["general"]["base"]
    assert [p["id"] for p in P.index()["packs"]][:2] == ["general", "library"]  # general comes first in the list


def test_general_covers_every_list_of_the_core():
    gen = P.state()["extras"]["general"]["categories"]
    for name in ("fields.setting", "fields.time_of_day", "fields.weather", "fields.lighting", "fields.atmosphere", "fields.composition",
                 "fields.style", "subjects.identity", "subjects.action", "subjects.attire", "cast.age", "cast.mood",
                 "soundscape.ambient", "music.instrumentation", "voices"):
        assert name in gen, name


def test_general_words_fit_their_sentences():
    gen = P.state()["extras"]["general"]["categories"]
    starts = {"fields.setting": ("in ", "on ", "at ", "by ", "downtown", "underwater"),
              "fields.time_of_day": ("at ", "in ", "early ", "late ", "before "), "fields.weather": ("in ", "on ", "under ", "after "),
              "fields.atmosphere": ("with ",), "fields.lighting": ("with ", "under ", "lit "), "subjects.prop": ("holding ", "carrying "),
              "subjects.attire": ("in ", "with ", "covered ")}
    for name, pre in starts.items():
        for _, opts in check_packs.lists(gen[name]):
            for o in opts:
                assert o["text"].startswith(pre), (name, o["text"])
    for _, opts in check_packs.lists(gen["cast.age"]):  # "A forty-something man": an adjective, never "in their forties"
        for o in opts:
            assert " their " not in o["text"], o["text"]


def test_general_only_adds_after_the_built_in_options_and_repeats_none():
    base, gen = core.cfg(), core.cfg_for(["general"])
    for f, lst in gen["fields"].items():
        assert lst[:len(base["fields"][f])] == base["fields"][f], f
        assert len(lst) == len(set(lst)), f
    assert gen["max_shots"] == base["max_shots"] and gen.get("templates") == base.get("templates")


def test_old_library_ages_still_read_as_saved():
    """The library said "in their forties"; it now says "forty-something", and a saved node is read with the new words."""
    lib = core.cfg_for(["library"])
    assert P.resolve_alias("subj1_age", "in their forties", lib) == "forty-something"
    assert P.resolve_alias("subj1_age", "in their fifties", lib) == "fifty-something"


# ---------- the indie film packs ----------
INDIE = ["indie-shots", "indie-lighting", "indie-locations", "indie-looks", "indie-weather", "indie-wardrobe", "indie-genres"]


def test_indie_packs_are_extra_and_off_for_new_nodes():
    packs = {p["id"]: p for p in P.index()["packs"]}
    for pid in INDIE:
        assert packs[pid]["default"] is False and packs[pid]["count"] >= 40, pid
        assert not P.state()["extras"][pid]["base"]


def test_indie_words_fit_their_sentences_and_repeat_no_other_pack():
    starts = {"fields.setting": ("in ", "on ", "at ", "by ", "under "), "fields.time_of_day": ("at ", "in ", "just ", "after "),
              "fields.weather": ("in ", "on ", "under "), "fields.atmosphere": ("with ",), "fields.lighting": ("with ",),
              "subjects.prop": ("holding ",), "subjects.attire": ("in ", "with ")}
    ex = P.state()["extras"]
    seen = {}
    for pid in ["general", "library"] + INDIE:
        for name, c in ex[pid]["categories"].items():
            for g, opts in check_packs.lists(c):
                for o in opts:
                    if pid in INDIE:
                        assert o["text"].startswith(starts.get(name, ("",))), (pid, name, o["text"])
                        assert (name, g, o["text"]) not in seen, (pid, o["text"], seen.get((name, g, o["text"])))
                    seen.setdefault((name, g, o["text"]), pid)
    base = core.cfg()
    for f, lst in core.cfg_for(INDIE)["fields"].items():
        assert lst[:len(base["fields"][f])] == base["fields"][f], f


def test_a_node_with_indie_packs_draws_from_them():
    s = st({"s1_setting": "in a cozy cafe"}, vary=["s1_setting", "s1_lighting"], packs=["indie-locations", "indie-lighting"])
    c = core.cfg_for(["indie-locations", "indie-lighting"])
    extra = set(c["fields"]["setting"]) - set(core.cfg()["fields"]["setting"])
    got = {d for seed in range(60) for d in [run(s, seed)[0]] if any(x in d for x in extra)}
    assert got


# ---------- the library ----------
def test_library_is_an_extra_pack_of_several_hundred_options():
    idx = P.index()
    lib = next(p for p in idx["packs"] if p["id"] == "library")
    assert lib["count"] >= 600, lib["count"]
    assert lib["count"] == sum(lib["categories"].values())
    assert not P.state()["extras"]["library"]["base"]


def test_library_only_adds_after_the_built_in_options():
    base, lib = core.cfg(), core.cfg_for(["library"])
    for name in P.state()["extras"]["library"]["categories"]:
        b, m = P._get(base, name), P._get(lib, name)
        if isinstance(b, dict):
            for g, lst in b.items():
                assert m[g][:len(lst)] == lst and len(m[g]) >= len(lst), (name, g)
        else:
            assert m[:len(b)] == b and len(m) > len(b), name
    assert {k: v for k, v in lib.items() if k not in ("fields", "subjects", "soundscape", "music", "cast", "voices", "onscreen_text")} == \
           {k: v for k, v in base.items() if k not in ("fields", "subjects", "soundscape", "music", "cast", "voices", "onscreen_text")}


def test_library_words_fit_their_sentences():
    """A place, a light and the like start the way the built-in ones do, so the sentence they go into still reads."""
    lib = P.state()["extras"]["library"]["categories"]
    starts = {"fields.setting": ("in ", "on ", "inside ", "at ", "by ", "under "), "fields.time_of_day": ("at ", "in ", "late "),
              "fields.weather": ("in ", "under "), "fields.atmosphere": ("with ",), "fields.lighting": ("with ", "under ", "lit "),
              "subjects.prop": ("holding ", "carrying ")}
    for name, pre in starts.items():
        for _, opts in check_packs.lists(lib[name]):
            for o in opts:
                assert o["text"].startswith(pre), (name, o["text"])
    for o in lib["subjects.action"]["groups"]["interaction"]:
        assert not o["text"].endswith("."), o["text"]
    for _, opts in check_packs.lists(lib["subjects.attire"]):
        for o in opts:
            assert o["text"].startswith(("in ", "with ")), o["text"]


# ---------- old nodes keep their draws; new nodes draw from the library ----------
WOMAN = "human" + core.SEP + "woman"


def test_a_state_without_packs_draws_exactly_as_before():
    s = st({"subj1_identity": WOMAN, "s1_setting": "in a cozy cafe"}, vary=["s1_setting", "s1_lighting", "subj1_attire", "s1_subj1_action"])
    for seed in range(25):
        for pick in core.PICK_MODES:
            assert run(s, seed, pick) == run({**s, "packs": []}, seed, pick)


def test_a_state_with_the_library_draws_from_it():
    s = st({"s1_setting": "in a cozy cafe"}, vary=["s1_setting"], packs=["library"])
    lib_places = set(P._get(core.cfg_for(["library"]), "fields.setting")) - set(core.cfg()["fields"]["setting"])
    seen = {line for seed in range(60) for line in run(s, seed)[3].splitlines()}
    assert any(x.split(" = ", 1)[1] in lib_places for x in seen if " = " in x), seen
    total = run(s, 0, core.PICK_MODES[1])[3].splitlines()[0]
    assert f"of {len(core.cfg_for(['library'])['fields']['setting'])}" in total, total


def test_library_value_without_dice_is_written_as_it_is():
    out = run(st({"s1_setting": "on a space station", "s1_lighting": "lit by bioluminescent light"}, packs=["library"]))[0]
    assert "on a space station" in out and "lit by bioluminescent light" in out, out
    same = run(st({"s1_setting": "on a space station", "s1_lighting": "lit by bioluminescent light"}))[0]
    assert same == out  # the words go into the prompt whether or not the node has the pack on


def test_a_pack_that_is_not_installed_is_named_in_the_warnings():
    out = run(st({"s1_setting": "in a cozy cafe"}, packs=["library", "space-pack"]))
    assert 'The option pack "space-pack" is not installed' in out[6], out[6]
    assert "library" not in out[6]


# ---------- layering and rewording ----------
def test_a_base_pack_can_reword_hide_and_add_by_id():
    with tmp_options() as root:
        write(os.path.join(root, "mine", "pack.json"), {"format": 2, "id": "mine", "title": "Mine"})
        write(os.path.join(root, "mine", "places.json"), {"format": 2, "category": "fields.setting", "options": [
            {"id": "in-a-misty-forest", "text": "in a fog-bound forest", "aliases": ["in a misty forest"]},
            {"id": "on-a-desert-highway", "hide": True},
            "in a lighthouse keeper's cottage"]})
        c = P.config(root=root)
        s = c["fields"]["setting"]
        assert s[0] == "in a fog-bound forest" and "on a desert highway" not in s and s[-1] == "in a lighthouse keeper's cottage"
        assert len(s) == 9
        table = P.aliases(root)
        assert table["fields.setting"][""] == {"in a misty forest": "in a fog-bound forest"}
        assert P.resolve_alias("s2_setting", "in a misty forest", c, table) == "in a fog-bound forest"
        assert P.resolve_alias("s2_setting", "in a cozy cafe", c, table) == "in a cozy cafe"
        assert P.resolve_alias("s2_lighting", "in a misty forest", c, table) == "in a misty forest"  # another list


def test_a_reworded_option_in_a_saved_workflow_gets_its_new_words():
    with tmp_options() as root:
        write(os.path.join(root, "mine", "pack.json"), {"format": 2, "id": "mine"})
        write(os.path.join(root, "mine", "who.json"), {"format": 2, "category": "subjects.identity", "groups": {
            "human": [{"id": "elderly-fisherman", "text": "old fisherman", "aliases": ["elderly fisherman"]}]}})
        real_aliases, real_cfg = P.aliases, core.cfg
        P.aliases = lambda root_=None: real_aliases(root)
        core.cfg = lambda: P.config(root=root)
        try:
            old = st({"subj1_identity": "human" + core.SEP + "elderly fisherman", "s1_setting": "in a cozy cafe"})
            out = run(old)[0]
            assert "old fisherman" in out and "elderly fisherman" not in out, out
        finally:
            P.aliases, core.cfg = real_aliases, real_cfg


def test_an_extra_pack_cannot_change_what_is_built_in():
    with tmp_options() as root:
        write(os.path.join(root, "more", "pack.json"), {"format": 2, "id": "more", "base": False})
        write(os.path.join(root, "more", "a.json"), {"format": 2, "category": "fields.setting", "options": [
            {"id": "in-a-misty-forest", "text": "somewhere else"}, {"id": "on-a-desert-highway", "hide": True},
            "in a cozy cafe", "in a new place"]})
        st_ = P.state(root)
        c = P.merged(P.config(root=root), [st_["extras"]["more"]])
        s = c["fields"]["setting"]
        # it adds words the list does not have, in its own order; the built-in options stay as they are (the checker
        # below refuses such a pack, since the editor and the node only ever see words)
        assert s[:9] == P.config(root=root)["fields"]["setting"] and s[9:] == ["somewhere else", "in a new place"], s
        problems = check_packs.pack_problems(root)
        assert any('"in-a-misty-forest" is a built-in option' in p for p in problems), problems
        assert any('"hide" on "on-a-desert-highway"' in p for p in problems), problems
        assert any('"in-a-cozy-cafe" is a built-in option' in p for p in problems), problems  # its words make the same id


def test_checker_catches_mistakes():
    with tmp_options() as root:
        write(os.path.join(root, "bad", "pack.json"), {"format": 2, "id": "bad", "base": False})
        write(os.path.join(root, "bad", "a.json"), {"format": 2, "category": "fields.nowhere", "options": ["x"]})
        write(os.path.join(root, "bad", "b.json"), {"format": 2, "category": "subjects.identity", "groups": {
            "dragons": ["red dragon"], "human": [{"id": "pal", "text": "pal"}, {"id": "pal", "text": "chum"}]}})
        write(os.path.join(root, "bad", "c.json"), {"format": 2, "category": "fields.lighting", "options": [
            {"text": "with lamp light", "aliases": ["with lamp light"]}]})
        problems = check_packs.pack_problems(root)
        text = "\n".join(problems)
        assert "fields.nowhere: an extra pack can only add to a list" in text, text
        assert 'group "dragons" is not one' in text, text
        assert 'id "pal" is used twice' in text, text
        assert 'has the alias "with lamp light", which is still an option' in text, text
        if check_packs.schema_problems(root) is not None:
            write(os.path.join(root, "bad", "d.json"), {"format": 2, "category": "fields.style", "options": [{"text": "x", "w": -1}]})
            assert any("d.json" in p for p in check_packs.schema_problems(root))


def test_bad_files_are_explained_not_crashed_on():
    with tmp_options() as root:
        write(os.path.join(root, "bad", "pack.json"), {"format": 2, "id": "bad"})
        write(os.path.join(root, "bad", "a.json"), {"format": 2, "category": "fields.style", "options": [{"text": "x", "w": -2}]})
        try:
            P.read_all(root)
            raise AssertionError("no error")
        except P.PackError as e:
            assert 'weight for "x" must be a number of 0 or more' in str(e), e


def test_prompt_options_edited_by_hand_still_wins():
    with open(LEGACY, encoding="utf-8") as f:
        legacy = json.load(f)
    generated = copy.deepcopy(legacy)
    mine = copy.deepcopy(legacy)
    mine["fields"]["setting"] = ["in my own place"]
    mine["max_shots"] = 2
    del mine["onscreen_text"]
    out = P.overlay(generated, mine, generated)
    assert out["fields"]["setting"] == ["in my own place"] and out["max_shots"] == 2 and "onscreen_text" not in out
    assert out["fields"]["lighting"] == legacy["fields"]["lighting"]
    assert P.overlay(generated, legacy, generated) == legacy


def test_search_keys_fold_case_accents_and_include_aliases_and_tags():
    assert P.fold("Café  Noir—Night!") == "cafe noir night"
    o = P.norm_option({"id": "x", "text": "in a Café", "aliases": ["in a coffee shop"], "tags": ["Indoor"]}, "t")
    assert P.search_key(o) == "in a cafe in a coffee shop indoor"



def test_a_broken_pack_of_your_own_is_left_out_and_said():
    """One mistake in a pack must not stop every node: the pack is left out, the rest is as before, and it is said."""
    with tmp_options() as root:
        before = P.config(root=root)
        write(os.path.join(root, "mine", "pack.json"), {"format": 2, "id": "mine"})
        with open(os.path.join(root, "mine", "fields.setting.json"), "w", encoding="utf-8") as f:
            f.write('{"format": 2, "category": "fields.setting", "options": ["in my garden",]}')  # a trailing comma
        assert P.config(root=root) == before
        said = P.problems(root)
        assert len(said) == 1 and "options/mine/fields.setting.json" in said[0] and '"mine" is left out' in said[0], said
        assert check_packs.pack_problems(root), "the checker still refuses it"
        write(os.path.join(root, "mine", "fields.setting.json"), {"format": 2, "category": "fields.setting", "options": ["in my garden"]})
        assert "in my garden" in P.config(root=root)["fields"]["setting"] and not P.problems(root)


def test_a_base_pack_that_does_not_fit_over_core_is_left_out_and_said():
    with tmp_options() as root:
        before = P.config(root=root)
        write(os.path.join(root, "mine", "pack.json"), {"format": 2, "id": "mine"})
        write(os.path.join(root, "mine", "a.json"), {"format": 2, "category": "fields.setting", "groups": {"x": ["in my garden"]}})
        assert P.config(root=root) == before
        assert any("grouped in one pack" in m and "mine" in m for m in P.problems(root)), P.problems(root)


def test_a_broken_core_pack_is_still_an_error():
    with tmp_options() as root:
        with open(os.path.join(root, "core", "fields.setting.json"), "w", encoding="utf-8") as f:
            f.write("{")
        try:
            P.config(root=root)
        except P.PackError as e:
            assert "options/core/fields.setting.json" in str(e)
        else:
            raise AssertionError("no error")


def test_a_broken_prompt_options_file_falls_back_to_the_built_in_options():
    """A hand edit that breaks prompt_options.json: the nodes run on the built-in options and the run says so."""
    good, real = P.config(), P.LEGACY
    d = tempfile.mkdtemp()
    try:
        P.LEGACY = os.path.join(d, "prompt_options.json")
        with open(P.LEGACY, "w", encoding="utf-8") as f:
            f.write('{\n  oops\n')
        assert P.config() == good
        said = P.problems()
        assert len(said) == 1 and "prompt_options.json isn't valid JSON" in said[0] and "built-in options are used" in said[0], said
        out = run(st({}))
        assert said[0] in out[6], out[6]
    finally:
        P.LEGACY = real
        shutil.rmtree(d)
    assert not P.problems() and P.config() == good


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
