"""The Clip settings that reach ComfyUI's H3 nodes: the seconds, width and height sockets, the editor node's own size
table with draft sizes, sizes from a megapixel number, and the ref_image_size output. Runs without ComfyUI:
python tests/test_clip.py"""
import importlib
import json
import math
import re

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
# The earlier wording typed cut times against the node's own length, so its note says so; wording 2 saves proportions
# and places the cuts for the real length (test_cuts_scale_with_wired_length), so there the note ends after the frames.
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
    # rounded half up before the grid: 5.18 s is 124.32 frames -> 124; 5.19 s is 124.56 -> 125 -> the next length, 141
    assert [core.frames_from_seconds(s) for s in (5.18, 5.19, 124.5 / 24, 124.49 / 24)] == [124, 141, 141, 124]
    for wording in (2, None):  # the socket is new, so it works for a node saved with the earlier wording too
        out = run(st(wording=wording), seconds=10)
        assert out[1] == 243 and out[2] == 10.13, out[1:3]
        assert "Length comes from the seconds input: 10 s -> 243 frames." + (OWN if wording is None else "") in notes(out), out[6]
    out = run(st(), seconds=7.5)
    assert out[1] == 192 and "Length comes from the seconds input: 7.5 s -> 192 frames." in notes(out), out[6]
    out = run(st(wording=None), seconds=7.5)
    assert out[1] == 192 and "Length comes from the seconds input: 7.5 s -> 192 frames." + OWN in notes(out), out[6]
    out = run(st(), seconds=5.166666666666667)  # the node's own length: nothing more to say
    assert out[1] == 124 and "Length comes from the seconds input: 5.17 s -> 124 frames." in notes(out), out[6]
    out = run(st(mode="l2va", len=243), seconds=5)  # the prompt's times follow it
    assert out[0].split("\n")[0].endswith("aligns with the 5.17-second mark of the target video."), out[0]
    # a custom length the socket replaces is not reported as snapped
    out = run(st({"customLen": "200"}, lenMode="custom", len=209), seconds=10)
    assert out[1] == 243 and not [n for n in notes(out) if "snapped" in n], out[6]


def test_length_beats_seconds():
    for wording in (2, None):
        out = run(st(len=243, wording=wording), length=120, seconds=10)
        assert out[1] == 124 and out[2] == 5.17, out[1:3]
        assert [n for n in notes(out) if "input" in n] == [
            "Length comes from the length input: 124 frames; the seconds input is ignored." + (
                "" if wording else " This node's own length is 243 frames, and shot cut times were placed for that length.")], out[6]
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


def test_huge_and_odd_socket_values():
    """The seconds, width and height inputs: a value that is not a finite number is ignored with a note, and one
    above what ComfyUI's H3 nodes take is cut down with a note. Nothing a socket sends stops the node."""
    top = core.MAX_SOCKET_FRAMES
    assert top == 3592 and top <= 3600 and core.align_frames(top) == top and core.align_frames(top + 1) > 3600
    assert core.MAX_RESOLUTION == 16384
    long_ = f"The seconds input is above the H3 node's limit of 3600 frames, so the length is {top} frames."
    for wording in (2, None):
        for s in (1e308, 1e300, 100000, 10 ** 400, 150, 149.7):  # 149.7 s is 3592.8 frames -> 3593, past the last length
            assert core.frames_from_seconds(s) == top, s
            out = run(st(wording=wording), seconds=s)
            assert out[1] == top and out[2] == 149.67, (s, out[1:3])
            assert [n for n in notes(out) if "seconds input" in n] == [long_ + (OWN if wording is None else "")], (s, out[6])
        out = run(st(wording=wording), seconds=149.6)  # 3590.4 frames -> 3590 -> 3592: the last length, not cut
        assert out[1] == top and [n for n in notes(out) if "seconds input" in n] == [
            f"Length comes from the seconds input: 149.6 s -> {top} frames." + (OWN if wording is None else "")], out[6]
        for side, k in (("width", 4), ("height", 5)):
            own = (1344, 768)[k - 4]
            for big in (10 ** 400, 100000, 16385, 16384.5):
                out = run(st(wording=wording), **{side: big})
                want = [16384 if k == 4 else 1344, 16384 if k == 5 else 768]
                assert list(out[4:6]) == want, (side, big, out[4:6])
                assert f"The {side} input is above 16384 (ComfyUI's largest size), so 16384 is used." in notes(out), (side, big, out[6])
                assert f"Size comes from the width/height inputs: {want[0]}×{want[1]}." in notes(out), out[6]
            out = run(st(wording=wording), **{side: 16384})
            assert out[k] == 16384 and not [n for n in notes(out) if "is above 16384" in n], out[6]
            for bad in (float("nan"), float("inf"), float("-inf"), "wide", "640", True, [640]):
                out = run(st(wording=wording), **{side: bad})
                assert out[k] == own, (side, bad, out[k])
                assert [n for n in notes(out) if "input" in n] == [f"The {side} input isn't a number, so it is ignored."], (side, bad, out[6])
    # far below zero: the smallest size, as for any number below 32 (a huge negative whole number once raised OverflowError)
    for wording in (2, None):
        for side, k in (("width", 4), ("height", 5)):
            for low in (-10 ** 400, -1e308, -100000, -1, 0, 15, 16, 47):
                out = run(st(wording=wording), **{side: low})
                assert out[k] == 32 and out[9 - k] == (768, 1344)[k - 4], (side, low, out[4:6])
    assert core.socket_side(-10 ** 400, "width", []) == 32 and core.socket_side(48, "width", []) == 64
    # both sides bad: one note each, and no "size comes from"
    out = run(st(), width=float("nan"), height="tall")
    assert [n for n in notes(out) if "input" in n] == ["The width input isn't a number, so it is ignored.",
                                                       "The height input isn't a number, so it is ignored."], out[6]
    # one bad, one good
    out = run(st(), width=float("nan"), height=640)
    assert list(out[4:6]) == [1344, 640] and [n for n in notes(out) if "input" in n] == [
        "The width input isn't a number, so it is ignored.", "Size comes from the width/height inputs: 1344×640."], out[6]
    # the old length input is as it was: no upper limit of its own, under either wording
    for wording in (2, None):
        out = run(st(wording=wording), length=100000)
        assert out[1] == core.align_frames(100000) and not [n for n in notes(out) if "limit" in n], out[6]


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


# ---- megapixels: tier "mp" and the number in "mp", the same sizes as ComfyUI's Resolution Selector at Multiple 32 ----
RATIO = {"16:9": (16, 9), "9:16": (9, 16), "1:1": (1, 1), "4:3": (4, 3), "3:4": (3, 4), "21:9": (21, 9)}
# shape -> the selector's size at 0.3, 0.4, 0.98, 1 and 2 megapixels (worked out from its source once, and written down)
SELECTOR = {"16:9": ((736, 416), (864, 480), (1344, 768), (1376, 768), (1920, 1088)),
            "9:16": ((416, 736), (480, 864), (768, 1344), (768, 1376), (1088, 1920)),
            "1:1": ((576, 576), (640, 640), (1024, 1024), (1024, 1024), (1440, 1440)),
            "4:3": ((640, 480), (736, 576), (1184, 864), (1184, 896), (1664, 1248)),
            "3:4": ((480, 640), (576, 736), (864, 1184), (896, 1184), (1248, 1664)),
            "21:9": ((864, 352), (992, 416), (1536, 672), (1568, 672), (2208, 960))}


def selector(shape, megapixels, multiple=32):
    """ResolutionSelector.execute as it stands in ComfyUI v0.47.0 (comfy_extras/nodes_resolution.py), line for line."""
    w_ratio, h_ratio = RATIO[shape]
    total_pixels = megapixels * 1024 * 1024
    scale = math.sqrt(total_pixels / (w_ratio * h_ratio))
    width = round(w_ratio * scale / multiple) * multiple
    height = round(h_ratio * scale / multiple) * multiple
    return width, height


def mp(shape, text, **sockets):
    out = run(st({"shape": shape, "tier": "mp", "mp": text}), **sockets)
    return out[4], out[5]


def test_megapixels_give_the_selectors_sizes():
    # the three sizes ComfyUI's H3 guide names: 0.4 is 864x480 at 16:9 and 640x640 at 1:1, and 0.98 is 1344x768 at 16:9
    assert mp("16:9", "0.4") == (864, 480) and mp("1:1", "0.4") == (640, 640) and mp("16:9", "0.98") == (1344, 768)
    assert list(SELECTOR) == list(RATIO) == core.SHAPES[:-1]
    for shape, row in SELECTOR.items():
        for text, want in zip(("0.3", "0.4", "0.98", "1", "2"), row):
            assert mp(shape, text) == want == selector(shape, float(text)), (shape, text, mp(shape, text))
    # every number the selector's own box can hold (0.10 to 16.00 in steps of 0.01), in every shape
    for shape in RATIO:
        for k in range(10, 1601):
            text = f"{k / 100:.2f}"
            got = core.size_of(shape, "mp", None, text)
            assert got == selector(shape, float(text)), (shape, text, got)
            assert got[0] % 32 == 0 and got[1] % 32 == 0 and min(got) >= 32, (shape, text, got)


def test_megapixels_round_a_tie_as_the_selector_does():
    # exactly 20.5 steps of 32: Python's round() goes to the even step (20, so 640) where rounding half up gives 672
    assert selector("1:1", 0.410400390625) == (640, 640) and selector("16:9", 0.2308502197265625) == (640, 384)
    assert mp("1:1", "0.410400390625") == (640, 640)
    assert mp("16:9", "0.2308502197265625") == (640, 384)
    assert mp("1:1", "0.451416015625") == selector("1:1", 0.451416015625) == (704, 704)  # 21.5 steps: 22 either way


def test_megapixels_limits_and_odd_values():
    # the selector takes 0.1 to 16: a number outside that is read as the nearer end
    for text, same_as in (("0.05", "0.1"), ("0", "0.1"), ("-3", "0.1"), ("-Infinity", "0.1"), ("1e-999", "0.1"),
                          ("16.01", "16"), ("20", "16"), ("1e999", "16"), ("Infinity", "16")):
        assert mp("16:9", text) == mp("16:9", same_as), text
    assert mp("16:9", "0.1") == (416, 256) and mp("16:9", "16") == (5472, 3072) and mp("21:9", "16") == (6272, 2688)
    # a number as both the editor and the node read text: spaces around it, a sign, an exponent, no digit before the point
    for text in (" 0.4\n", "+0.4", "4e-1", ".4", "0.40", "\t.4e0 "):
        assert mp("16:9", text) == (864, 480), text
    assert mp("16:9", "1.") == (1376, 768)
    # anything else is not a number: the shape's native size, as if no megapixels were set
    for odd in ("", " ", "abc", "0,4", "0.4 MP", "0x1", "1_0", "nan", "inf", "\u0660.\u0664", "0.4.0", "--1",
                None, 0.4, 1, True, ["0.4"], {"mp": "0.4"}):
        for shape in ("16:9", "1:1", "21:9"):
            assert mp(shape, odd) == core.SIZES[shape]["native"], (shape, odd)
            assert core.size_of(shape, "mp", None, odd) == core.SIZES[shape]["native"], (shape, odd)
    assert run(st({"shape": "1:1", "tier": "mp"}))[4:6] == (768, 768)  # no number saved at all
    assert core.megapixels_of("0.4") == 0.4 and core.megapixels_of("99") == 16.0 and core.megapixels_of("0") == 0.1
    assert core.megapixels_of("") is None and core.megapixels_of(0.4) is None and core.megapixels_of(None) is None


def test_megapixels_leave_the_other_sizes_alone():
    # only tier "mp" reads the number: a native size and an earlier draft size are what they were, whatever "mp" holds
    for shape, (native, d4, d3) in TABLE.items():
        for vals, want in (({"mp": "0.4"}, native), ({"tier": "native", "mp": "2"}, native), ({"tier": "draft", "mp": "2"}, d3),
                           ({"tier": "draft", "draft": "0.4", "mp": "0.3"}, d4), ({"tier": "draft", "draft": "0.3", "mp": "0.4"}, d3)):
            out = run(st({"shape": shape, **vals}))
            assert (out[4], out[5]) == want, (shape, vals, out[4:6])
    # a custom size ignores it, as it ignores the tier
    out = run(st({"shape": "custom", "cw": "640", "ch": "480", "tier": "mp", "mp": "2"}))
    assert (out[4], out[5]) == (640, 480), out[4:6]
    # a shape the editor never writes is 16:9, as before
    assert mp("5:4", "0.4") == mp(7, "0.4") == (864, 480)
    # a wired side replaces that side, as before
    out = run(st({"shape": "16:9", "tier": "mp", "mp": "0.4"}), width=1000)
    assert (out[4], out[5]) == (992, 480) and "Size comes from the width/height inputs: 992×480." in notes(out), out
    # the earlier wording does not know the field (and the classic node has no such input: test_classic_outputs_still_seven)
    out = run(st({"shape": "1:1", "tier": "mp", "mp": "0.4"}, wording=None))
    assert (out[4], out[5]) == (1344, 768), out[4:6]


def test_megapixels_above_the_pixel_budget_get_the_note():
    out = run(st({"shape": "16:9", "tier": "mp", "mp": "1"}))
    assert (out[4], out[5]) == (1376, 768) and BUDGET.format(1376, 768) in notes(out), out[6]
    run(st({"shape": "16:9", "tier": "mp", "mp": "1"}), level=1)  # a note, so strict still runs
    out = run(st({"shape": "1:1", "tier": "mp", "mp": "0.98"}))
    assert (out[4], out[5]) == (1024, 1024) and BUDGET.format(1024, 1024) in notes(out), out[6]
    for shape, text in (("16:9", "0.98"), ("16:9", "0.99"), ("1:1", "0.96"), ("21:9", "0.98"), ("4:3", "0.4")):
        assert not [n for n in notes(run(st({"shape": shape, "tier": "mp", "mp": text}))) if "pixel budget" in n], (shape, text)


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
    # not a number: that side keeps the node's own size, and a note says so (test_huge_and_odd_socket_values)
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
    up = ui.upgrade_vals({"shape": 5, "tier": True, "draft": 0.4, "refsize": ["max"], "mp": 0.4})
    assert not {"shape", "tier", "draft", "refsize", "mp"} & set(up), up
    assert ui.upgrade_vals({"tier": "mp", "mp": "0.4"}) == {"tier": "mp", "mp": "0.4"}


# ---- cuts as proportions, up to five shots ----
CUT_RE = re.compile(r"At (\d\d):(\d\d\.\d{3}), the camera cuts to")
SHORT = "The clip is too short for {} shots; only {} are written."


def cut_times(prompt):
    return [int(m) * 60 + float(s) for m, s in CUT_RE.findall(prompt)]


def test_cut_tenths_table():
    # hand-checked: tenths = floor(p * frames * 10 / 24 + 0.5), kept in order and strictly inside the clip
    for frames, ps, want in ((124, [0.5], [26]),  # 25.83 -> 26
                             (481, [0.5], [100]),  # 100.21 -> 100
                             (243, [0.3333, 0.6667], [34, 68]),  # 33.75, 67.50 (just above the half)
                             (22, [0.2, 0.35, 0.6, 0.75], [2, 3, 6, 7]),  # 1.83, 3.21, 5.5, 6.88
                             (5, [0.3, 0.6, 0.9], [1, 2]),  # 2.08 tenths long: only tenths 1 and 2 are inside, one shot dropped
                             (124, [], []),
                             (124, [0.9999, 0.9999], [50, 51]),  # pushed back from the end, in order
                             (192, [0.9999], [79]),  # 8.0 s exactly: tenth 80 is the end itself, so the last one inside is 79
                             (396, [0.9999, 0.9999], [163, 164]),  # 16.5 s exactly, the same
                             (124, [0.0001, 0.0001], [1, 2]),  # pushed forward from the start
                             (124, [0.8, 0.2], [41, 42]),  # out of order: the later one follows by a tenth
                             (5, [0.5, 0.5, 0.5, 0.5], [1, 2])):
        got = core.cut_tenths(frames, ps)
        assert got == want, (frames, ps, got)
        assert all(isinstance(x, int) for x in got)
        assert all(a < b for a, b in zip([0] + got, got)) and all(x * 24 < frames * 10 for x in got), got
    assert core.mmss(26 / 10) == "00:02.600" and core.mmss(100 / 10) == "00:10.000" and core.mmss(613 / 10) == "01:01.300"
    # the saved proportion: four decimals exactly; anything else is the even default (i-1)/shots
    assert core.cutp_of("0.5000", 2, 3) == 0.5 and core.cutp_of("0.0001", 3, 3) == 0.0001
    for odd in ("", "0.5", "0.50000", ".5000", "1.0000", "abc", "0.5000\n", " 0.5000", "٠.5000", 0.5, 1, None, True, ["0.5000"]):
        assert core.cutp_of(odd, 2, 3) == 1 / 3 and core.cutp_of(odd, 3, 3) == 2 / 3, odd
    # a proportion as saved text: rounded half up in whole numbers, kept inside 0.0001..0.9999
    assert [core.cutp_text(p) for p in (0.5, 0.03125, 0.00004, 0, -3, 1, 7.5, 0.99996, 1 / 3, float("inf"))] == [
        "0.5000", "0.0313", "0.0001", "0.0001", "0.0001", "0.9999", "0.9999", "0.9999", "0.3333", "0.9999"]


def test_cuts_scale_with_wired_length():
    """The review's case: a wired length can never produce a cut past the end."""
    two = st({"s2_cutp": "0.5000"}, shots=2)
    assert "[Shot 2] At 00:02.600, the camera cuts to" in run(two)[0], run(two)[0]
    out = run(two, length=481)
    assert "[Shot 2] At 00:10.000, the camera cuts to" in out[0], out[0]
    # the cuts are placed for the real length, so the note no longer points at the node's own
    assert "Length comes from the length input: 481 frames." in notes(out) and "own length" not in out[6], out[6]
    out = run(two, seconds=10)
    assert "[Shot 2] At 00:05.100, the camera cuts to" in out[0] and "own length" not in out[6], out[0]
    for shots in (2, 3, 4, 5):
        for ps in (["0.2000", "0.3500", "0.6000", "0.7500"], ["0.9990", "0.9995", "0.9999", "0.9999"],
                   ["0.0001", "0.0001", "0.0002", "0.5000"], ["0.9000", "0.1000", "0.5000", "0.5000"], [None] * 4):
            vals = {f"s{i}_cutp": p for i, p in zip(range(2, shots + 1), ps) if p is not None}
            for length in list(range(1, 60)) + [100, 124, 243, 362, 481, 700, 3600]:
                out = run(st(vals, shots=shots), length=length)
                times = cut_times(out[0])
                assert len(times) == out[0].count("[Shot ") - 1 and times == sorted(set(times)), (shots, ps, length, times)
                assert all(0 < t < out[1] / 24 for t in times), (shots, ps, length, times, out[1])
                written = len(times) + 1
                assert (SHORT.format(shots, written) in notes(out)) == (written < shots), (shots, length, out[6])
                assert written == shots or out[1] == 5, (shots, length, written)
                if written == shots:
                    run(st(vals, shots=shots), level=1, length=length)  # strict: no error about cut times
    # a clip of 5 frames (0.21 s) has room for two cuts: shots 4 and 5 are left out, everywhere
    vals = {"s4_l1_who": "1", "s4_l1_text": "Too late.", "s3_ost": "END", "s5_extra": "nothing, not this"}
    out = run(st(vals, shots=5, mode="l2va"), length=1)
    assert out[1] == 5 and "[Shot 3]" in out[0] and "[Shot 4]" not in out[0] and "Too late" not in out[0], out[0]
    assert "(from [Shot 3])" in out[0].split("\n")[0], out[0]  # the alignment line names the last shot that is written
    assert out[0].split("\n\n")[1].endswith('reading "END" is clearly visible. The final frame matches <Picture 1>.'), out[0]
    assert SHORT.format(5, 3) in notes(out) and not [n for n in notes(out) if "Shot 4" in n or "Shot 5" in n], out[6]
    out = run(st(vals, shots=5, mode="ref2va"), length=1)
    assert "It runs 0.2 seconds across 3 shots." in out[0] and "[Shot 4]" not in out[0], out[0]
    try:
        run(st(vals, shots=5), level=1, length=1)  # shots are lost, so strict stops
    except ValueError as e:
        assert SHORT.format(5, 3) in str(e), e
    else:
        raise AssertionError("strict ran with dropped shots")
    # a shot under one second gets a note, the first and the last one too
    under = lambda vals, n: [x for x in notes(run(st(vals, shots=n))) if "under 1 second" in x]
    assert under({"s2_cutp": "0.8200"}, 2) == ["Shot 2 lasts under 1 second."]  # 4.2 s to 5.17 s
    assert under({"s2_cutp": "0.8000"}, 2) == []  # 4.1 s to 5.17 s
    assert under({"s2_cutp": "0.1000"}, 2) == ["Shot 1 lasts under 1 second."]  # 0 to 0.5 s
    assert under({"s2_cutp": "0.1936"}, 2) == []  # 0 to 1.0 s
    assert under({"s2_cutp": "0.4000", "s3_cutp": "0.5000"}, 3) == ["Shot 2 lasts under 1 second."]  # 2.1 s to 2.6 s
    assert under({}, 1) == [] and under({}, 5) == []  # 124 frames in five even shots: 1.0 or 1.1 s each


def test_no_cut_error_under_wording_2():
    bad = {"s2_cut": "9", "s3_cut": "2"}  # shot 2 past the end, shot 3 before it
    for level in (0, 1):
        out = run(st(bad, shots=3), level=level)
        times = cut_times(out[0])
        assert len(times) == 2 and 0 < times[0] < times[1] < 124 / 24, out[0]
    try:
        run(st(bad, wording=None, shots=3))
    except ValueError as e:
        assert str(e) == "Shot 2: cut time 9.0s must be > previous cut (0.0s) and < clip length (5.17s)", e
    else:
        raise AssertionError("the earlier wording keeps its cut-time error")
    # a proportion the editor never writes takes the even default: 124 frames in three shots -> 1.7 s and 3.4 s
    for odd in ("abc", "", "1.5000", "0.50", 0.5, 7, None, True, ["0.5000"]):
        out = run(st({"s2_cutp": odd, "s3_cutp": odd}, shots=3))
        assert cut_times(out[0]) == [1.7, 3.4], (odd, out[0])
    assert cut_times(run(st(shots=3))[0]) == [1.7, 3.4]
    # ... and a proportion wins over an old cut time that is still in the state
    assert cut_times(run(st({"s2_cut": "1.0", "s2_cutp": "0.5000"}, shots=2))[0]) == [2.6]
    # the earlier wording does not read proportions
    assert cut_times(run(st({"s2_cut": "1.0", "s2_cutp": "0.5000"}, wording=None, shots=2))[0]) == [1.0]


def test_old_cut_seconds_upgrade_exactly():
    """A wording-2 state that still has cut times in seconds (saved before this task): every valid tenth, at the four
    preset lengths, becomes a proportion that prints the same time at the node's own length."""
    assert ui.upgrade_vals({"s2_cut": "2.6"}, {"len": 124}) == {"s2_cut": "2.6", "s2_cutp": "0.5032"}
    for frames in (124, 243, 362, 481):
        limit = (frames * 10 - 1) // 24
        assert limit / 10 < frames / 24 <= (limit + 1) / 10
        for t in range(1, limit + 1):
            text = f"{t // 10}.{t % 10}"
            for cut in (text, t / 10):  # as the editor's box held it, and as a number
                up = ui.upgrade_vals({"s2_cut": cut}, {"len": frames, "lenMode": "preset"})
                assert re.fullmatch(r"0\.[0-9]{4}", up["s2_cutp"]), up
                assert core.cut_tenths(frames, [core.cutp_of(up["s2_cutp"], 2, 2)]) == [t], (frames, t, up)
            new = run(st({"s2_cut": text}, shots=2, len=frames))[0]
            assert f"[Shot 2] At {core.mmss(t / 10)}, the camera cuts to" in new, (frames, t, new)
            if t % 7 == 0:  # the same text as before the node is saved again (t2va: the layout differs, the shots do not)
                old = run(st({"s2_cut": text}, wording=None, shots=2, len=frames))[0]
                assert CUT_RE.findall(old) == CUT_RE.findall(new), (frames, t)
    # three shots, and a custom length (the node's own length is the snapped one)
    out = run(st({"s2_cut": "3.0", "s3_cut": "6.5"}, shots=3, len=243))
    assert cut_times(out[0]) == [3.0, 6.5], out[0]
    out = run(st({"s2_cut": "4.0", "customLen": "200"}, shots=2, len=209, lenMode="custom"))
    assert out[1] == 209 and cut_times(out[0]) == [4.0], out[0]
    assert ui.upgrade_vals({"s2_cut": "4.0", "customLen": "200"}, {"len": 124, "lenMode": "custom"})["s2_cutp"] == core.cutp_text(4.0 / (209 / 24))
    # a new field that is there is never touched; a cut that is not a plain number fills nothing; shot 1 has no cut
    assert ui.upgrade_vals({"s2_cut": "2.6", "s2_cutp": "0.1000"}, {"len": 124})["s2_cutp"] == "0.1000"
    for odd in ("", "abc", "1e1", "2,6", " 2.6", "-1", "0x10", "inf", "1_0", None, True, [2.6], float("nan")):
        assert "s2_cutp" not in ui.upgrade_vals({"s2_cut": odd}, {"len": 124}), odd
    assert "s1_cutp" not in ui.upgrade_vals({"s1_cut": "2.6"}, {"len": 124})
    # out of range: kept inside the clip
    assert ui.upgrade_vals({"s2_cut": "0", "s3_cut": "99", "s4_cut": -5}, {"len": 124}) == {
        "s2_cut": "0", "s3_cut": "99", "s4_cut": -5, "s2_cutp": "0.0001", "s3_cutp": "0.9999", "s4_cutp": "0.0001"}


def test_five_shots_run():
    c = core.cfg()
    assert c["editor_max_shots"] == 5 and c["max_shots"] == 3
    assert core.editor_max_shots(c) == 5
    # an older options file has no such key; a value that is not a whole number from 1 to 9 is not used
    for c2, want in (({"max_shots": 3}, 5), ({"max_shots": 7}, 7), ({"max_shots": 3, "editor_max_shots": 4}, 4),
                     ({"max_shots": 3, "editor_max_shots": 4.0}, 4), ({"max_shots": 3, "editor_max_shots": 2}, 2),
                     ({"max_shots": 3, "editor_max_shots": "6"}, 5), ({"max_shots": 3, "editor_max_shots": 0}, 5),
                     ({"max_shots": 3, "editor_max_shots": 4.5}, 5), ({"max_shots": 3, "editor_max_shots": 40}, 5),
                     ({"max_shots": 3, "editor_max_shots": True}, 5), ({"max_shots": 3, "editor_max_shots": None}, 5),
                     ({"max_shots": 3, "editor_max_shots": float("nan")}, 5), ({"max_shots": 3, "editor_max_shots": float("inf")}, 5)):
        assert core.editor_max_shots(c2) == want, c2
    weather = core.opts_of(c["fields"]["weather"])
    vals = {"s4_weather": weather[-1], "s5_l1_who": "1", "s5_l1_text": "Made it.", "s5_ost": "FIN", "s4_extra": "Four."}
    for shots in (5, 9, "5"):
        out = run(st(vals, shots=shots))
        assert [f"[Shot {i}]" in out[0] for i in range(1, 7)] == [True] * 5 + [False], out[0]
        assert cut_times(out[0]) == [1.0, 2.1, 3.1, 4.1], out[0]  # five even shots of 124 frames
        s4, s5 = out[0].split("[Shot 4] ")[1].split(" [Shot 5] ")
        assert weather[-1] in s4 and s4.endswith("Four.") and "(S1) says: <d>[English] Made it.</d>" in s5 and 'reading "FIN"' in s5, out[0]
    # shots 4 and 5 start from the classic shot 3's defaults, and their dropdowns can vary
    _, _, n, kw, _ = ui.state_to_kwargs(st(shots=5), c, 2)
    assert n == 5
    keys = sorted(k[3:] for k in kw if k.startswith("s3_"))
    assert keys and "motion" in keys and "subj1_here" in keys
    for i in (4, 5):
        assert sorted(k[3:] for k in kw if k.startswith(f"s{i}_")) == keys, i
        assert all(kw[f"s{i}_{k}"] == kw[f"s3_{k}"] for k in keys), i
    assert "[Shot 5] At 00:04.100, the camera cuts to " + core.art(core.opts_of(c["fields"]["composition"])[0]) in run(st(shots=5))[0]
    s = st(shots=5)
    s["vary"] = ["s5_weather", "s2_weather"]
    out = Node().run(json.dumps(s), 3, core.PICK_MODES[0], core.CHECKS[0])
    assert [p.split(" = ")[0] for p in out[3].split("\n")] == ["s2_weather", "s5_weather"], out[3]
    # five shots under the other modes
    for mode in ("i2va", "fl2va", "l2va", "ref2va"):
        out = run(st(shots=5, mode=mode))
        assert "[Shot 5]" in out[0] and ("(from [Shot 5])" in out[0] or "(from Shot 5)" in out[0] or mode in ("i2va", "ref2va")), out[0]
    assert "It runs 5.2 seconds across 5 shots." in run(st(shots=5, mode="ref2va"))[0]


def test_wording_1_still_limits_to_max_shots():
    for shots in (4, 5, 9):
        out = run(st({"s2_cut": "1.0", "s3_cut": "2.0", "s4_cut": "3.0", "s5_cut": "4.0"}, wording=None, shots=shots))
        assert "[Shot 3]" in out[0] and "[Shot 4]" not in out[0], out[0]
    _, _, n, kw, _ = ui.state_to_kwargs(st(wording=None, shots=5), core.cfg(), 1)
    assert n == 3 and not [k for k in kw if k.startswith(("s4_", "s5_"))]
    it = core.H3PromptBuilder.INPUT_TYPES()
    assert it["required"]["shot_count"][1]["max"] == 3
    assert not [k for k in list(it["required"]) + list(it["optional"]) if k.startswith(("s4_", "s5_")) or k.endswith("_cutp")]


def test_classic_outputs_still_seven():
    C = core.H3PromptBuilder
    assert C.RETURN_TYPES == ("STRING", "INT", "FLOAT", "STRING", "INT", "INT", "STRING")
    assert C.RETURN_NAMES == ("prompt", "length_frames", "duration_s", "random_picks", "width", "height", "warnings")
    it = C.INPUT_TYPES()
    names = list(it["required"]) + list(it["optional"])
    assert not {"seconds", "width", "height", "shape", "tier", "draft", "refsize", "mp"} & set(names)
    assert list(core.ASPECTS)[2] == "1:1 · 1024×1024" and it["required"]["aspect"] == (list(core.ASPECTS),)
    kw, _ = ui.classic_defaults()
    for k in ("mode", "length_frames", "shot_count"):
        kw.pop(k)
    out = C().build("t2va", next(iter(core.LENGTHS)), 1, **dict(kw, aspect="1:1 · 1024×1024"))
    assert len(out) == 7 and (out[4], out[5]) == (1024, 1024) and out[6] == "No problems found.", out[4:]


# ---------- look presets: random runs stay inside the chosen look ----------
GOLD, OVERCAST, CANDLE, FLUO = ("with warm golden-hour light", "under soft overcast light", "in dim candlelight",
                                "under harsh fluorescent light")
SEEDS = range(200)


def look_state(look="Warm drama", vary=("s1_lighting",), **vals):
    s = st({"look": look, **vals})
    s["vary"] = list(vary)
    return s


def run_at(state, seed, step=False):
    return Node().run(json.dumps(state), seed, core.PICK_MODES[1 if step else 0], core.CHECKS[0])


def picked(out):
    """random_picks as {field: value}, without the "combination x of N" line"""
    return dict(x.split(" = ", 1) for x in out[3].split("\n") if " = " in x)


def drawn(state, field, step=False, seeds=SEEDS):
    return {picked(run_at(state, n, step))[field] for n in seeds}


def with_cfg(change, fn):
    """Run fn() with the options file changed in memory by change(dict)."""
    real = core.cfg

    def fake():
        c = real()
        change(c)
        return c
    core.cfg = fake
    try:
        return fn()
    finally:
        core.cfg = real


def test_look_values_exist():
    """Every value a built-in look names is in the option list of its field, and the chips are ones the editor has."""
    c = core.cfg()
    lists = {"style": c["fields"]["style"], "lighting": c["fields"]["lighting"], "atmosphere": c["fields"]["atmosphere"],
             "snd_ambient": c["soundscape"]["ambient"], **{"mus_" + k: o for k, o in c["music"].items()}}
    assert list(c["looks"]) == ["Conversation", "Warm drama", "Documentary", "Neon night", "Thriller", "Dreamy", "Animated"]
    for name, look in c["looks"].items():
        for k, x in look.items():
            if k in lists:
                assert isinstance(x, list) and x and not [o for o in x if o not in core.opts_of(lists[k])], (name, k, x)
            else:
                assert k in ("mount", "coverage", "tempo", "nomus"), (name, k)
        assert look["mount"] in ("tripod", "dolly", "handheld", "steadicam", "crane", "drone"), name
        assert look["coverage"] in ("wide to close", "stay wide", "stay close", "over the shoulder", "low and high"), name
        assert look["tempo"] in ("single take", "calm", "dynamic", "chaotic"), name
        assert {"style", "lighting", "atmosphere", "snd_ambient"} <= set(look), name
        assert look.get("nomus") is True or {"mus_instrumentation", "mus_tempo", "mus_rhythm", "mus_dynamics"} <= set(look), name
    # only H3's own camera and shot words: no lens, aperture or camera-body wording in anything a look can write
    words = " ".join(str(o) for look in c["looks"].values() for x in look.values() for o in (x if isinstance(x, list) else [x]))
    assert not re.search(r"\b(lens|aperture|f/\d|bokeh|anamorphic|arri|alexa|red camera|sony|canon|\d+mm lens)\b", words, re.I), words


def test_look_pool_is_intersection():
    # the options file as shipped: lighting and atmosphere stay inside Warm drama's lists, in both pick modes
    s = look_state(vary=("s1_lighting", "s1_atmosphere", "s1_weather"))
    for step in (False, True):
        assert drawn(s, "s1_lighting", step) == {GOLD, CANDLE}, drawn(s, "s1_lighting", step)
        assert drawn(s, "s1_atmosphere", step) == {"with floating dust motes", "(none)"}
        assert len(drawn(s, "s1_weather", step)) == 8  # a field no look governs draws from its whole list
    assert run_at(s, 0, True)[3].split("\n")[0] == "combination 1 of 32", run_at(s, 0, True)[3]
    # every field a look governs, in every shot in use, and the music and ambience
    s = look_state("Neon night", ("s1_style", "s1_lighting", "s2_lighting", "s2_atmosphere", "mus_instrumentation", "mus_tempo",
                                  "mus_rhythm", "snd_ambient", "snd_action_sfx"))
    s["ui"]["shots"] = 2
    for step in (False, True):
        got = {k: set() for k in s["vary"]}
        for n in SEEDS:
            for k, x in picked(run_at(s, n, step)).items():
                got[k].add(x)
        assert got["s1_lighting"] == got["s2_lighting"] == {"lit by neon signs", "with cold moonlight"}, got
        assert got["s2_atmosphere"] == {"with drifting steam", "with a hazy, dreamlike feel"}, got
        assert got["mus_tempo"] == {"moderate tempo", "slow tempo"} and got["snd_ambient"] == {"distant city traffic", "steady rain"}, got
        assert len(got["snd_action_sfx"]) == 6 and not got["s1_style"] and not got["mus_instrumentation"] and not got["mus_rhythm"], got
    assert run_at(s, 0, True)[3].split("\n")[0] == "combination 1 of 192", run_at(s, 0, True)[3]  # 2*2*2 * 2 * 2 * 6
    # step-through goes in the options file's order, not the look's (Thriller lists "35mm film look" first)
    t = look_state("Thriller", ("s1_style",))
    assert [picked(run_at(t, n, True))["s1_style"] for n in (0, 1, 2)] == ["cinematic live-action", "35mm film look", "cinematic live-action"]

    # a hand-edited options file: the look names a lighting the file no longer has, and one the file still has
    def edit(c):
        c["fields"]["lighting"] = [x for x in c["fields"]["lighting"] if x != CANDLE]
        c["looks"]["Warm drama"]["lighting"] = [GOLD, CANDLE, FLUO, "by torchlight"]

    def check():
        s = look_state()
        for step in (False, True):
            got = drawn(s, "s1_lighting", step)
            assert got == {GOLD, FLUO}, (step, got)  # never the missing value, and never one from outside the look
        assert run_at(s, 0, True)[3].split("\n")[0] == "combination 1 of 2"
    with_cfg(edit, check)

    # weights come from the options file: weight 0 is never drawn at random and is left out of step-through
    def weigh(c):
        c["fields"]["lighting"] = {x: (0 if x == GOLD else 1) for x in c["fields"]["lighting"]}
        c["looks"]["Warm drama"]["lighting"] = [GOLD, CANDLE, FLUO]

    def check_weights():
        s = look_state()
        assert drawn(s, "s1_lighting") == drawn(s, "s1_lighting", True) == {CANDLE, FLUO}
    with_cfg(weigh, check_weights)

    # nothing of the look is in the list any more: the whole list, as without a look
    def none_left(c):
        c["looks"]["Warm drama"]["lighting"] = ["by torchlight", 7]

    def check_none():
        s = look_state()
        assert len(drawn(s, "s1_lighting")) == 8 and len(drawn(s, "s1_lighting", True)) == 8
        assert run_at(s, 0, True)[3].split("\n")[0] == "combination 1 of 8"
    with_cfg(none_left, check_none)
    # "(as in the picture)" is never part of a pool, also when a hand-edited look names it
    with_cfg(lambda c: c["looks"]["Warm drama"].update(style=[core.AS_PIC, "anime", "stop-motion"]),
             lambda: [assert_eq(drawn(look_state(vary=("s1_style",)), "s1_style", step), {"anime", "stop-motion"}) for step in (False, True)])


def assert_eq(a, b):
    assert a == b, (a, b)


def test_single_value_pool_is_left_as_saved():
    """A look that leaves one value for a field does not draw it: the field keeps what the state holds (what the user set, and
    what the editor's preview shows), spends no draw and is no pick."""
    s = look_state("Conversation", ("s1_style", "s1_lighting"), s1_style="anime")
    only = look_state("Conversation", ("s1_lighting",), s1_style="anime")
    for step in (False, True):
        for n in range(60):
            out = run_at(s, n, step)
            assert out[0].startswith("integrated_multimodal_description: [Shot 1] Anime. "), out[0]
            assert set(picked(out)) == {"s1_lighting"}, out[3]
            # no random draw is spent on it: the fields after it draw exactly as if it had not been marked
            assert out == run_at(only, n, step), (step, n)
    assert run_at(s, 0, True)[3].split("\n")[0] == "combination 1 of 2"
    # only fixed fields vary: nothing is random, and every field is as saved
    vals = dict(s1_style="anime", s1_atmosphere="with falling leaves", snd_ambient="steady rain")
    s = look_state("Conversation", ("s1_style", "s1_atmosphere", "snd_ambient"), **vals)
    for step in (False, True):
        out = run_at(s, 5, step)
        assert out[3] == ("combination 1 of 1 (seed has wrapped around)" if step else "(nothing set to random)"), out[3]
        assert out[0] == run_at(look_state("Conversation", (), **vals), 5)[0], out[0]
        assert "Anime." in out[0] and "falling leaves" in out[0] and "overall_soundscape: Steady rain." in out[0], out[0]
    # a field the state does not hold keeps the node's default, as when it is not marked
    assert run_at(look_state("Conversation", ("s1_style",)), 3)[0] == run_at(look_state("Conversation", ()), 3)[0]
    # the helper both the node and the tests use
    c = core.cfg()
    look = core.look_of(c, "Conversation")
    assert core.look_fixed(look, "s1_style", c) and core.look_fixed(look, "s3_atmosphere", c) and core.look_fixed(look, "snd_ambient", c)
    assert not core.look_fixed(look, "s1_lighting", c) and not core.look_fixed(look, "s1_weather", c)
    assert not core.look_fixed(look, "mus_tempo", c) and not core.look_fixed(None, "s1_style", c)


def test_zero_weight_options_are_not_in_a_pool():
    """Weight 0 means "never drawn". A look's pool is what a run can really draw, so an option of weight 0 is no part of it
    (when every option the look names has weight 0 there is nothing to draw: the pool is the first of them alone). A pool
    that is left with one value is not drawn: the field stays as saved and is no pick, in both pick modes."""
    def weigh(c):
        c["fields"]["lighting"] = {x: (1 if x == CANDLE else 0) for x in c["fields"]["lighting"]}

    def check():
        c = core.cfg()
        pairs = core.pairs_of(c["fields"]["lighting"])
        assert [p[0] for p in core.look_pool(core.look_of(c, "Warm drama"), "s1_lighting", pairs)] == [CANDLE]
        both0 = core.look_pool(core.look_of(c, "Conversation"), "s1_lighting", pairs)  # both 0: nothing to draw, one value
        assert len(both0) == 1 and both0[0][0] in (OVERCAST, GOLD) and core.look_fixed(core.look_of(c, "Conversation"), "s1_lighting", c)
        t = look_state("Conversation", ("s1_lighting", "s1_weather"), s1_lighting=GOLD)
        for step in (False, True):
            out = run_at(t, 4, step)
            assert set(picked(out)) == {"s1_weather"} and "golden-hour" in out[0], (step, out[3])
        s = look_state(vary=("s1_lighting", "s1_weather"), s1_lighting=GOLD)
        for step in (False, True):
            for n in range(30):
                out = run_at(s, n, step)
                assert set(picked(out)) == {"s1_weather"} and "golden-hour" in out[0] and "candlelight" not in out[0], (step, out[3], out[0])
        assert run_at(s, 0, True)[3].split("\n")[0] == "combination 1 of 8"
    with_cfg(weigh, check)


def test_look_dice_off_draws_from_all():
    on, off = look_state(vary=("s1_lighting", "s1_style")), look_state(vary=("s1_lighting", "s1_style"), lookDice=False)
    bare = look_state(vary=("s1_lighting", "s1_style"))
    del bare["vals"]["look"]
    for step in (False, True):
        assert len(drawn(off, "s1_lighting", step)) == 8 and len(drawn(off, "s1_style", step)) == 6
        assert len(drawn(on, "s1_lighting", step)) == 2
        for n in range(40):
            assert run_at(off, n, step) == run_at(bare, n, step)
    assert run_at(off, 0, True)[3].split("\n")[0] == "combination 1 of 48"
    # the switch is true or false; anything else a hand-edited state holds is its default, on (the editor reads it the same)
    for odd in ("no", 0, None, "false", []):
        s = look_state(vary=("s1_lighting",), lookDice=odd)
        assert drawn(s, "s1_lighting", seeds=range(60)) == {GOLD, CANDLE}, odd


def test_no_look_draws_as_before():
    vary = ("s1_style", "s1_lighting", "s1_atmosphere", "s1_weather", "s1_motion", "mus_tempo", "snd_ambient", "subj1_attire")
    bare = look_state(vary=vary)
    del bare["vals"]["look"]
    for look in ("", "Nope", 3, None, ["Warm drama"], {"Warm drama": 1}, "warm drama"):
        s = look_state(look, vary)
        for step in (False, True):
            for n in range(40):
                assert run_at(s, n, step) == run_at(bare, n, step), (look, step, n)
    # a state saved with the earlier wording never has a look: the keys are ignored there
    old, old_bare = look_state(vary=vary), look_state(vary=vary)
    del old["wording"], old_bare["wording"], old_bare["vals"]["look"]
    for step in (False, True):
        for n in range(40):
            assert run_at(old, n, step) == run_at(old_bare, n, step), (step, n)
    assert len(drawn(old, "s1_lighting")) == 8
    # the look and its switch are settings, not text: nothing about them is written or warned about
    out = run_at(look_state("Dreamy", ()), 0)
    assert out[6] == "No problems found." and "Dreamy" not in out[0] and "look" not in out[3], out


def test_missing_looks_key_loads():
    assert core.LOOKS == core.cfg()["looks"]  # the built-in looks are the ones the options file ships
    s = look_state()

    def gone(c):
        del c["looks"]
    # an older options file without "looks": the built-in looks apply, on both sides
    with_cfg(gone, lambda: assert_eq(drawn(s, "s1_lighting"), {GOLD, CANDLE}))
    with_cfg(gone, lambda: core.H3PromptBuilder.INPUT_TYPES() and Node.INPUT_TYPES())
    with_cfg(gone, lambda: assert_eq(run_at(look_state(vary=()), 0)[6], "No problems found."))
    # ... and so does a "looks" that is not a table of looks
    for bad in ("x", ["Warm drama"], 5, None):
        with_cfg(lambda c: c.update(looks=bad), lambda: assert_eq(drawn(s, "s1_lighting", seeds=range(80)), {GOLD, CANDLE}))
    # an empty table is the owner's choice: there are no looks, and a saved look name means nothing
    with_cfg(lambda c: c.update(looks={}), lambda: assert_eq(len(drawn(s, "s1_lighting")), 8))
    # "" is "no look" (the editor's own default), also in a file that has a look by that name
    with_cfg(lambda c: c["looks"].update({"": c["looks"]["Warm drama"]}), lambda: assert_eq(len(drawn(look_state(""), "s1_lighting")), 8))
    # a look that is not a table, or a list that is not a list, is as good as absent
    with_cfg(lambda c: c["looks"].update({"Warm drama": "cosy"}), lambda: assert_eq(len(drawn(s, "s1_lighting")), 8))
    with_cfg(lambda c: c["looks"]["Warm drama"].update(lighting=GOLD), lambda: assert_eq(len(drawn(s, "s1_lighting")), 8))
    # the classic node never sees a look
    names = core.H3PromptBuilder.INPUT_TYPES()
    assert not {"look", "lookDice"} & (set(names["required"]) | set(names["optional"]))


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
