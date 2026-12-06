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
    assert [(i["name"], i["type"]) for i in b[0]["inputs"]] == [("length", "INT")]
    # "fixed": with nothing set to vary, a changing seed would still change the builder's inputs on every queue,
    # and ComfyUI's cache would then re-run the H3 node's 32B text encode and reference encodes each time.
    assert wv[2] == "fixed", wv[2]
    assert wv[3] in req["pick_mode"][0] and wv[4] in req["check_level"][0]
    state = json.loads(wv[0])
    assert state["ui"]["mode"] == "ref2va" and state["vals"]["pic1_role"] == "subject definition"
    assert state["vals"]["subj1_source"] == "Picture 1"
    prompt = UI().run(wv[0], wv[1], wv[3], wv[4])[0]
    assert prompt.startswith(state["preview"]), "the node face must show the start of the real prompt"


def test_example_wiring():
    wf = example()
    B, R = "H3PromptBuilderUI", "MiniMaxH3ReferenceToVideo"
    assert feeds(wf, B, "prompt", R, "prompt") and feeds(wf, B, "length_frames", R, "length")
    assert feeds(wf, B, "width", R, "width") and feeds(wf, B, "height", R, "height")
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
