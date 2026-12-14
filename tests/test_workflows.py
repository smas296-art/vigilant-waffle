"""Workflow files: the repo example is structurally sound, wired the way the README says, and its builder node
matches the node definition. Runs without ComfyUI."""
import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from _load import PKG, load_package  # noqa: E402
from check_workflow import check_workflow, known_widgets  # noqa: E402

load_package()
UI = importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI
EXAMPLE = os.path.join(ROOT, "examples", "ref2va_builder.json")
BEFORE = os.path.join(HERE, "data", "workflow_before_redesign.json")  # the example as it was before the redesign's sockets
B = "H3PromptBuilderUI"
OFFICIAL = {"minimax_h3_ref2va_pruned_int8_convrot.safetensors", "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
            "minimax_h3_video_vae_fp16.safetensors", "minimax_h3_audio_vae_fp32.safetensors"}


def example():
    with open(EXAMPLE, encoding="utf-8") as f:
        return json.load(f)


def feeds(wf, src_type, src_out, dst_type, dst_in):
    """True if an output named src_out on a src_type node is linked to input dst_in on a dst_type node."""
    nodes = {n["id"]: n for n in wf["nodes"]}
    for _, o, os_, t, ts, _ in wf["links"]:
        a, b = nodes[o], nodes[t]
        if (a["type"], a["outputs"][os_]["name"], b["type"], b["inputs"][ts]["name"]) == (src_type, src_out, dst_type, dst_in):
            return True
    return False


def test_example_is_consistent():
    assert check_workflow(example(), known_widgets()) == []


def test_checker_catches_broken_links():
    wf = example()
    lid, o, oslot = wf["links"][0][:3]
    next(n for n in wf["nodes"] if n["id"] == o)["outputs"][oslot]["links"].remove(lid)
    probs = check_workflow(wf, known_widgets())
    assert any(f"link {lid}" in p for p in probs), probs
    wf = example()
    wf["links"][1][3] = 99999  # the target node doesn't exist
    assert any("99999" in p for p in check_workflow(wf, known_widgets()))
    wf = example()
    ref = next(n for n in wf["nodes"] if n["type"] == "MiniMaxH3ReferenceToVideo")
    ref["widgets_values"].append(1)
    assert any("widgets_values" in p for p in check_workflow(wf, known_widgets()))


def test_builder_node_widgets_match():
    wf = example()
    b = [n for n in wf["nodes"] if n["type"] == "H3PromptBuilderUI"]
    assert len(b) == 1
    wv = b[0]["widgets_values"]
    assert len(wv) == 5, wv  # builder_state, seed, control_after_generate, pick_mode, check_level
    req = UI.INPUT_TYPES()["required"]
    assert known_widgets()["H3PromptBuilderUI"] == list(req)
    assert [(o["name"], o["type"]) for o in b[0]["outputs"]] == list(zip(UI.RETURN_NAMES, UI.RETURN_TYPES))
    assert [(i["name"], i["type"]) for i in b[0]["inputs"]] == builder_sockets() == [
        ("length", "INT"), ("seconds", "FLOAT"), ("width", "INT"), ("height", "INT")]
    # "fixed": with nothing set to vary, a changing seed would still change the builder's inputs on every queue,
    # and ComfyUI's cache would then re-run the H3 node's 32B text encode and reference encodes each time.
    assert wv[2] == "fixed", wv[2]
    assert wv[3] in req["pick_mode"][0] and wv[4] in req["check_level"][0]
    state = json.loads(wv[0])
    assert state["wording"] == 2 and state["vals"]["shape"] == "16:9" and "aspect" not in state["vals"]
    assert state["ui"]["mode"] == "ref2va" and state["vals"]["pic1_role"] == "subject definition"
    assert state["vals"]["subj1_source"] == "Picture 1"
    out = UI().run(wv[0], wv[1], wv[3], wv[4])
    assert out[0].startswith(state["preview"]), "the node face must show the start of the real prompt"
    ref = next(n for n in wf["nodes"] if n["type"] == "MiniMaxH3ReferenceToVideo")
    assert out[1:8] == (124, 5.17, "(nothing set to random)", 1344, 768, out[6], ref["widgets_values"][4]), out[1:]


def builder_sockets():
    """The editor node's input sockets in slot order: its socket-only inputs, in the order INPUT_TYPES lists them."""
    return [(k, spec[0]) for k, spec in UI.INPUT_TYPES()["optional"].items() if spec[1].get("forceInput")]


def slot_problems(wf, sockets, outputs):
    """Where a workflow's builder node disagrees with the node definition: a slot the file names differently."""
    nodes = {n["id"]: n for n in wf["nodes"]}
    probs = []
    for n in wf["nodes"]:
        if n["type"] != B:
            continue
        for k, i in enumerate(n["inputs"]):
            if k >= len(sockets) or sockets[k] != (i["name"], i["type"]):
                probs.append(f"input {k} was {i['name']}, is now {sockets[k][0] if k < len(sockets) else 'gone'}")
        for k, o in enumerate(n["outputs"]):
            if k >= len(outputs) or outputs[k] != (o["name"], o["type"]):
                probs.append(f"output {k} was {o['name']}, is now {outputs[k][0] if k < len(outputs) else 'gone'}")
    for lid, o, oslot, t, tslot, _ in wf["links"]:
        if nodes[o]["type"] == B and (oslot >= len(outputs) or nodes[o]["outputs"][oslot]["name"] != outputs[oslot][0]):
            probs.append(f"link {lid} leaves output {oslot}, which no longer is {nodes[o]['outputs'][oslot]['name']}")
        if nodes[t]["type"] == B and (tslot >= len(sockets) or nodes[t]["inputs"][tslot]["name"] != sockets[tslot][0]):
            probs.append(f"link {lid} enters input {tslot}, which no longer is {nodes[t]['inputs'][tslot]['name']}")
    return probs


def test_saved_workflow_links_keep_slots():
    """A workflow saved before the redesign stores each link by slot number. The new sockets and the new output are
    appended, so every slot the old file uses still names the same input or output."""
    with open(BEFORE, encoding="utf-8") as f:
        old = json.load(f)
    sockets, outputs = builder_sockets(), list(zip(UI.RETURN_NAMES, UI.RETURN_TYPES))
    assert slot_problems(old, sockets, outputs) == [], slot_problems(old, sockets, outputs)
    nodes = {n["id"]: n for n in old["nodes"]}
    used = sorted((oslot, nodes[t]["type"], nodes[t]["inputs"][ts]["name"]) for _, o, oslot, t, ts, _ in old["links"] if nodes[o]["type"] == B)
    R = "MiniMaxH3ReferenceToVideo"
    assert used == [(0, R, "prompt"), (1, R, "length"), (4, R, "width"), (5, R, "height")], used  # the file really has builder links
    # the same file with its length socket in use (a math node into input 0, as the README suggests)
    wired = json.loads(json.dumps(old))
    b = next(n for n in wired["nodes"] if n["type"] == B)
    assert [i["name"] for i in b["inputs"]] == ["length"]
    lid = wired["last_link_id"] + 1
    wired["nodes"].append({"id": 900, "type": "PrimitiveInt", "inputs": [], "outputs": [{"name": "INT", "type": "INT", "links": [lid]}]})
    wired["links"].append([lid, 900, 0, b["id"], 0, "INT"])
    b["inputs"][0]["link"] = lid
    assert slot_problems(wired, sockets, outputs) == []
    # the check bites: an input or output put in front of the old ones moves a link
    moved = slot_problems(wired, [("seconds", "FLOAT")] + sockets, outputs)
    assert f"link {lid} enters input 0, which no longer is length" in moved and "input 0 was length, is now seconds" in moved, moved
    moved = slot_problems(old, sockets, [("ref_image_size", "COMBO")] + outputs)
    assert len([p for p in moved if p.startswith("link ")]) == 4, moved
    # and the new example still has the old one's builder links, slot for slot
    new = example()
    nn = {n["id"]: n for n in new["nodes"]}
    now = sorted((oslot, nn[t]["type"], nn[t]["inputs"][ts]["name"]) for _, o, oslot, t, ts, _ in new["links"] if nn[o]["type"] == B)
    assert [u for u in used if u not in now] == [] and now == sorted(used + [(7, R, "ref_image_size")]), now


def test_example_wiring():
    wf = example()
    B, R = "H3PromptBuilderUI", "MiniMaxH3ReferenceToVideo"
    assert feeds(wf, B, "prompt", R, "prompt") and feeds(wf, B, "length_frames", R, "length")
    assert feeds(wf, B, "width", R, "width") and feeds(wf, B, "height", R, "height")
    assert feeds(wf, B, "ref_image_size", R, "ref_image_size")
    assert feeds(wf, "LoadImage", "IMAGE", R, "ref_images.ref_image_0")
    assert feeds(wf, "GetVideoComponents", "images", R, "ref_videos.ref_video_0")
    assert feeds(wf, "GetVideoComponents", "audio", R, "ref_video_audios.ref_video_audio_0")
    assert feeds(wf, "LoadAudio", "AUDIO", R, "ref_audios.ref_audio_0")
    assert feeds(wf, "LoadVideo", "VIDEO", "GetVideoComponents", "video")
    for n in wf["nodes"]:
        if n["type"] in ("LoadVideo", "GetVideoComponents", "LoadAudio"):
            assert n["mode"] == 4, f"{n['type']} should start bypassed"
    files = {v for n in wf["nodes"] if n["type"] in ("UNETLoader", "CLIPLoader", "VAELoader") for v in n["widgets_values"][:1]}
    assert files == OFFICIAL, files


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")
