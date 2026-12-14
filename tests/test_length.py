"""Length follows ComfyUI's MiniMax H3 nodes: round up to 17k+5, optional length socket. Runs without ComfyUI."""
import importlib
import json
import re

import test_node as t
from _load import PKG

m = t.m
UI = importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI
NOTE = "Longer than H3's trained range (~124–362 frames); untested."


def ui_run(state, length=None, check=None):
    return UI().run(json.dumps(state), 0, m.PICK_MODES[0], check or m.CHECKS[0], length=length)


def state(mode="t2va", length=124):
    return {"v": 1, "ui": {"mode": mode, "len": length, "lenMode": "preset", "shots": 1},
            "vals": {"subj1_identity": t.opt("identity", "woman")}, "vary": []}


def test_custom_length_rounds_up():
    assert [m.snap_len(n) for n in (200, 124, 22, 480, 482, 10)] == [209, 124, 22, 481, 481, 22]
    assert [m.align_frames(n) for n in (120, 124, 5, 1, 3600)] == [124, 124, 5, 5, 3609]


def test_length_socket_rounds_up():
    out = ui_run(state(), length=120)
    assert out[1] == 124, out[1]
    assert "Length comes from the length input: 124 frames" in out[6], out[6]


def test_length_socket_overrides_editor():
    out = ui_run(state("ref2va", 243), length=124)
    assert "A 5.2-second video" in out[0], out[0]
    out = ui_run(state("l2va", 243), length=124)
    assert "is at 5.17 seconds" in out[0], out[0]
    assert out[1] == 124 and out[2] == 5.17


def test_wired_length_note_names_the_editor_length():
    w = ui_run(state(length=243), length=481)[6]
    assert ("Length comes from the length input: 481 frames. This node's own length is 243 frames, and shot cut times "
            "were placed for that length.") in w, w
    w = ui_run(state(length=124), length=120)[6]
    assert "Length comes from the length input: 124 frames." in w and "own length" not in w, w


def test_long_lengths_note():
    assert NOTE in t.run(length="481 (~20.04s)")[6]
    assert NOTE not in t.run(length="362 (~15.08s)")[6]
    out = ui_run(state(), length=600, check=m.CHECKS[1])  # a note, so strict still runs
    assert out[1] == 600 + (5 - 600 % 17) % 17 and NOTE in out[6], out[1]


def test_length_socket_is_socket_only():
    for node in (m.H3PromptBuilder, UI):
        opt = node.INPUT_TYPES().get("optional", {})
        assert opt.get("length") == ("INT", {"forceInput": True}), opt.get("length")
        names = list(opt)
        after = names[names.index("length") + 1:]  # only inputs added later may follow, so length keeps its slot
        if node is UI:  # the redesign's sockets, appended (tests/test_clip.py, tests/test_workflows.py)
            assert names == ["length", "seconds", "width", "height"], names
            assert all(opt[k][1] == {"forceInput": True} for k in after), opt
        else:
            assert all(re.fullmatch(r"subj\d_(position|voice)|s\d_subj\d_target", k) for k in after), after


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
