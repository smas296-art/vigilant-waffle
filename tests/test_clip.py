"""The Clip settings that reach ComfyUI's H3 nodes: the seconds, width and height sockets, the editor node's own size
table with draft sizes, and the ref_image_size output. Runs without ComfyUI:  python tests/test_clip.py"""
import importlib
import json

from _load import load_core, load_package, PKG

core = load_core()
load_package()
ui = importlib.import_module(PKG + ".h3_ui")
Node = ui.H3PromptBuilderUI
WOMAN = next(o for o in core.flat(core.cfg()["subjects"]["identity"]) if o.endswith("woman"))
# the plan's table: shape -> native, draft 0.4 MP, draft 0.3 MP
TABLE = {"16:9": ((1344, 768), (832, 480), (736, 416)), "9:16": ((768, 1344), (480, 832), (416, 736)),
         "1:1": ((768, 768), (640, 640), (576, 576)), "4:3": ((1152, 864), (736, 544), (640, 480)),
         "3:4": ((864, 1152), (544, 736), (480, 640)), "21:9": ((1536, 640), (960, 416), (832, 352))}
BUDGET = "{}×{} is above H3's pixel budget (1344×768 = 1,032,192 pixels)."
OWN = " This node's own length is 124 frames, and shot cut times were placed for that length."


def st(vals=None, wording=2, **ui_):
    s = {"v": 1, "wording": wording, "ui": {"mode": "t2va", "len": 124, "lenMode": "preset", "shots": 1, **ui_},
         "vals": {"subj1_identity": WOMAN, **(vals or {})}, "vary": []}
    if wording is None:
        del s["wording"]
    return s


def run(state, level=0, **sockets):
    return Node().run(json.dumps(state), 0, core.PICK_MODES[0], core.CHECKS[level], **sockets)


def notes(out):
    return [n[2:] for n in out[6].split("\n") if n.startswith("- ")]


def test_new_sockets_are_appended():
    opt = Node.INPUT_TYPES()["optional"]
    assert list(opt.items()) == [("length", ("INT", {"forceInput": True})), ("seconds", ("FLOAT", {"forceInput": True})),
                                 ("width", ("INT", {"forceInput": True})), ("height", ("INT", {"forceInput": True}))], opt
    assert list(Node.INPUT_TYPES()["required"]) == ["builder_state", "seed", "pick_mode", "check_level"]
    assert Node.RETURN_NAMES[:7] == core.H3PromptBuilder.RETURN_NAMES and Node.RETURN_TYPES[:7] == core.H3PromptBuilder.RETURN_TYPES


def test_seconds_socket():
    assert [core.frames_from_seconds(s) for s in (5, 10, 7.5, 5.0, 0.01, 20.04)] == [124, 243, 192, 124, 5, 481]
    for wording in (2, None):  # the socket is new, so it works for a node saved with the earlier wording too
        out = run(st(wording=wording), seconds=10)
        assert out[1] == 243 and out[2] == 10.13, out[1:3]
        assert "Length comes from the seconds input: 10 s -> 243 frames." + OWN in notes(out), out[6]
    out = run(st(), seconds=7.5)
    assert out[1] == 192 and "Length comes from the seconds input: 7.5 s -> 192 frames." + OWN in notes(out), out[6]
    out = run(st(), seconds=5.166666666666667)  # the node's own length: nothing more to say
    assert out[1] == 124 and "Length comes from the seconds input: 5.17 s -> 124 frames." in notes(out), out[6]
    out = run(st(mode="l2va", len=243), seconds=5)  # the prompt's times follow it
    assert out[0].split("\n")[0].endswith("aligns with the 5.17-second mark of the target video."), out[0]
    # a custom length the socket replaces is not reported as snapped
    out = run(st({"customLen": "200"}, lenMode="custom", len=209), seconds=10)
    assert out[1] == 243 and not [n for n in notes(out) if "snapped" in n], out[6]


def test_length_beats_seconds():
    out = run(st(len=243), length=120, seconds=10)
    assert out[1] == 124 and out[2] == 5.17, out[1:3]
    assert [n for n in notes(out) if "input" in n] == [
        "Length comes from the length input: 124 frames; the seconds input is ignored. This node's own length is 243 frames, "
        "and shot cut times were placed for that length."], out[6]
    out = run(st(), length=124, seconds="abc")  # ignored either way, said once
    assert [n for n in notes(out) if "input" in n] == ["Length comes from the length input: 124 frames; the seconds input is ignored."]
    out = run(st(), length=124)
    assert [n for n in notes(out) if "input" in n] == ["Length comes from the length input: 124 frames."], out[6]


def test_bad_seconds_ignored():
    for bad in (0, -1, -0.5, float("nan"), float("inf"), "abc", "10", True, [10]):
        assert core.frames_from_seconds(bad) is None, bad
        for wording in (2, None):
            out = run(st(wording=wording, len=243), seconds=bad)
            assert out[1] == 243, (bad, out[1])
            assert [n for n in notes(out) if "input" in n] == ["The seconds input isn't a number above 0, so it is ignored."], (bad, out[6])
    assert not [n for n in notes(run(st())) if "input" in n]


def test_size_table():
    assert core.SHAPES == list(TABLE) + ["custom"]
    for shape, (native, d4, d3) in TABLE.items():
        for vals, want in (({}, native), ({"tier": "native", "draft": "0.4"}, native), ({"tier": "draft"}, d3),
                           ({"tier": "draft", "draft": "0.3"}, d3), ({"tier": "draft", "draft": "0.4"}, d4)):
            out = run(st({"shape": shape, **vals}))
            assert (out[4], out[5]) == want, (shape, vals, out[4:6])
            assert want[0] % 32 == 0 and want[1] % 32 == 0 and want[0] * want[1] <= 1344 * 768, want
            assert not [n for n in notes(out) if "pixel budget" in n or "snapped" in n], out[6]
        assert native[0] * native[1] > d4[0] * d4[1] > d3[0] * d3[1]
    assert (run(st())[4], run(st())[5]) == (1344, 768)  # no shape saved: 16:9, native
    # custom ignores the tier and snaps to 32 as before
    out = run(st({"shape": "custom", "cw": "1350", "ch": "770", "tier": "draft"}))
    assert (out[4], out[5]) == (1344, 768) and "Custom size 1350×770 snapped to 1344×768 (sizes must be multiples of 32)." in notes(out)
    out = run(st({"shape": "custom", "cw": "", "ch": "abc"}))
    assert (out[4], out[5]) == (1344, 768), out[4:6]
    # anything the editor never writes takes the default, value by value
    for vals, want in (({"shape": "5:4"}, (1344, 768)), ({"shape": 7}, (1344, 768)), ({"shape": None, "tier": "draft"}, (736, 416)),
                       ({"shape": "1:1", "tier": "DRAFT"}, (768, 768)), ({"shape": "1:1", "tier": True}, (768, 768)),
                       ({"shape": "1:1", "tier": "draft", "draft": 0.4}, (576, 576)), ({"shape": "1:1", "tier": "draft", "draft": "0.5"}, (576, 576))):
        out = run(st(vals))
        assert (out[4], out[5]) == want, (vals, out[4:6])
    # the earlier wording does not know the new fields
    out = run(st({"shape": "1:1", "tier": "draft"}, wording=None))
    assert (out[4], out[5]) == (1344, 768), out[4:6]


def test_wired_size():
    for wording in (2, None):
        out = run(st({"shape": "1:1"}, wording=wording), width=1000)
        own = 768 if wording else 1344  # the earlier wording does not read the shape
        assert (out[4], out[5]) == (992, 768), out[4:6]
        assert "Size comes from the width/height inputs: 992×768." in notes(out), out[6]
        out = run(st(wording=wording), height=10)  # snapped to 32, never below 32
        assert (out[4], out[5]) == (1344, 32) and "Size comes from the width/height inputs: 1344×32." in notes(out), out
        out = run(st({"shape": "1:1"}, wording=wording), width=640, height=370)
        assert (out[4], out[5]) == (640, 384) and "Size comes from the width/height inputs: 640×384." in notes(out), out
        out = run(st({"shape": "1:1"}, wording=wording), height=640.0)
        assert (out[4], out[5]) == (own, 640), out[4:6]
    out = run(st({"shape": "1:1"}))
    assert not [n for n in notes(out) if "inputs" in n]
    # not a number: that side keeps the node's own size
    out = run(st({"shape": "1:1"}), width="wide", height=None)
    assert (out[4], out[5]) == (768, 768) and not [n for n in notes(out) if "inputs" in n], out
    # a value typed into the state is not a socket
    out = run(st({"shape": "1:1", "width": 640, "height": 320, "seconds": 10, "length": 243}))
    assert (out[1], out[4], out[5]) == (124, 768, 768) and not [n for n in notes(out) if "input" in n], out


def test_pixel_budget_note():
    assert core.PIXEL_BUDGET == 1344 * 768 == 1032192
    out = run(st({"shape": "custom", "cw": "1024", "ch": "1024"}))
    assert (out[4], out[5]) == (1024, 1024) and BUDGET.format(1024, 1024) in notes(out), out[6]
    run(st({"shape": "custom", "cw": "1024", "ch": "1024"}), level=1)  # a note, so strict still runs
    for vals in ({}, {"shape": "21:9"}, {"shape": "custom", "cw": "1344", "ch": "768"}, {"shape": "custom", "cw": "768", "ch": "1344"}):
        assert not [n for n in notes(run(st(vals))) if "pixel budget" in n], vals
    out = run(st({"shape": "custom", "cw": "1344", "ch": "800"}))
    assert BUDGET.format(1344, 800) in notes(out), out[6]
    out = run(st(), width=2048)  # the wired size is the one that is checked
    assert BUDGET.format(2048, 768) in notes(out), out[6]
    out = run(st({"shape": "custom", "cw": "2048", "ch": "2048"}), width=640, height=640)
    assert not [n for n in notes(out) if "pixel budget" in n], out[6]
    # a node saved with the earlier wording keeps its notes as they were
    out = run(st({"aspect": "1:1 · 1024×1024"}, wording=None))
    assert (out[4], out[5]) == (1024, 1024) and out[6] == "No problems found.", out[6]


def test_ref_image_size_output():
    assert Node.RETURN_TYPES[7:] == ("COMBO",) and Node.RETURN_NAMES[7:] == ("ref_image_size",)
    out = run(st())
    assert len(out) == 8 and out[7] == "match", out[7:]
    assert run(st({"refsize": "max"}))[7] == "max"
    assert run(st({"refsize": "match"}))[7] == "match"
    for odd in ("MAX", "", 5, None, True, ["max"]):
        assert run(st({"refsize": odd}))[7] == "match", odd
    assert run(st({"refsize": "max"}, wording=None))[7] == "match"  # the earlier wording: the H3 node's default
    assert run(st({"refsize": "max"}), level=2)[7] == "max"
    assert Node().run("{}", 0, core.PICK_MODES[0], core.CHECKS[0])[7] == "match"


def test_old_aspect_upgrades():
    """A wording-2 state that still has the old `aspect` (saved before this task): every old label keeps its size."""
    assert list(ui.OLD_ASPECT) == [a for a in core.ASPECTS if a != "custom"]
    for label, wh in core.ASPECTS.items():
        vals = {"aspect": label, "cw": "1350", "ch": "770"}
        up = ui.upgrade_vals(vals)
        out = run(st(vals))
        if label == "custom":
            assert (up["shape"], up["cw"], up["ch"]) == ("custom", "1350", "770"), up
            assert (out[4], out[5]) == (1344, 768)
        elif label.startswith("1:1"):
            assert (up["shape"], up["cw"], up["ch"]) == ("custom", "1024", "1024"), up
            assert (out[4], out[5]) == (1024, 1024) and BUDGET.format(1024, 1024) in notes(out), out[6]
        else:
            assert up["shape"] == label.split(" ")[0] and (up["cw"], up["ch"]) == ("1350", "770"), up
            assert (out[4], out[5]) == wh == core.SIZES[up["shape"]]["native"], (label, out[4:6])
            assert not [n for n in notes(out) if "pixel budget" in n or "snapped" in n], out[6]
        assert "tier" not in up and "draft" not in up  # they take their defaults: native, 0.3
        old = run(st(vals, wording=None))
        assert (out[4], out[5]) == (old[4], old[5]), label  # the size the node gave before it was saved again
    # a label from nowhere was read as a custom size, and still is
    for odd in ("2:1 · 2048×1024", "", 5, None):
        vals = {"aspect": odd, "cw": "640", "ch": "480"}
        assert ui.upgrade_vals(vals)["shape"] == "custom", odd
        assert (run(st(vals))[4], run(st(vals))[5]) == (640, 480), odd
    # a new field that is there is never touched; no old field: nothing to fill
    assert ui.upgrade_vals({"aspect": "1:1 · 1024×1024", "shape": "9:16", "cw": "640"}) == {"aspect": "1:1 · 1024×1024", "shape": "9:16", "cw": "640"}
    assert (run(st({"aspect": "1:1 · 1024×1024", "shape": "9:16"}))[4:6]) == (768, 1344)
    assert "shape" not in ui.upgrade_vals({"cw": "640"})
    # a new field that is not text takes its default on both sides (the editor's migrate drops it too)
    up = ui.upgrade_vals({"shape": 5, "tier": True, "draft": 0.4, "refsize": ["max"]})
    assert not {"shape", "tier", "draft", "refsize"} & set(up), up


def test_classic_outputs_still_seven():
    C = core.H3PromptBuilder
    assert C.RETURN_TYPES == ("STRING", "INT", "FLOAT", "STRING", "INT", "INT", "STRING")
    assert C.RETURN_NAMES == ("prompt", "length_frames", "duration_s", "random_picks", "width", "height", "warnings")
    it = C.INPUT_TYPES()
    names = list(it["required"]) + list(it["optional"])
    assert not {"seconds", "width", "height", "shape", "tier", "draft", "refsize"} & set(names)
    assert list(core.ASPECTS)[2] == "1:1 · 1024×1024" and it["required"]["aspect"] == (list(core.ASPECTS),)
    kw, _ = ui.classic_defaults()
    for k in ("mode", "length_frames", "shot_count"):
        kw.pop(k)
    out = C().build("t2va", next(iter(core.LENGTHS)), 1, **dict(kw, aspect="1:1 · 1024×1024"))
    assert len(out) == 7 and (out[4], out[5]) == (1024, 1024) and out[6] == "No problems found.", out[4:]


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
