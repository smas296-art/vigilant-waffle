"""examples/*.json: the links agree with the nodes, and our nodes' saved widget values map onto their inputs the way
ComfyUI reads them (in INPUT_TYPES order, with seed's control value after it). Running the chain gives a prompt."""
import glob
import json
import os

from vwm import node as N

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLASSES = {"VWMPrompt": N.VWMPrompt, "VWMSubject": N.VWMSubject, "VWMReference": N.VWMReference}
FILES = sorted(glob.glob(os.path.join(ROOT, "examples", "*.json")))


def kwargs(n):
    req = CLASSES[n["type"]].INPUT_TYPES()["required"]
    vals, out = list(n["widgets_values"]), {}
    for k, spec in req.items():
        v = vals.pop(0)
        if isinstance(spec[0], list):
            assert v in spec[0], (n["id"], k, v)
        out[k] = v
        if k == "seed":
            assert vals.pop(0) in ("fixed", "increment", "decrement", "randomize")
    assert not vals, (n["id"], "extra widget values", vals)
    return out


def test_there_is_an_example():
    assert FILES


def test_links_agree_with_nodes():
    for f in FILES:
        w = json.load(open(f, encoding="utf-8"))
        by = {n["id"]: n for n in w["nodes"]}
        assert w["last_link_id"] == max(l[0] for l in w["links"]) and w["last_node_id"] == max(by)
        for lid, a, ao, b, bi, t in w["links"]:
            assert lid in by[a]["outputs"][ao]["links"] and by[b]["inputs"][bi]["link"] == lid, (f, lid)
        for n in w["nodes"]:
            for i in n.get("inputs", []):
                assert i.get("link") is None or any(l[0] == i["link"] for l in w["links"]), (f, n["id"], i)
        assert sorted(n["order"] for n in w["nodes"]) == list(range(len(w["nodes"])))


def run(w, nid, memo):
    """Run one of our nodes from the workflow, its linked inputs first."""
    if nid in memo:
        return memo[nid]
    n = next(x for x in w["nodes"] if x["id"] == nid)
    kw = kwargs(n)
    for i in n.get("inputs", []):
        if i.get("link") is not None:
            l = next(l for l in w["links"] if l[0] == i["link"])
            kw[i["name"]] = run(w, l[1], memo)[l[2]]
    memo[nid] = getattr(CLASSES[n["type"]](), "run")(**kw)
    return memo[nid]


def test_example_runs():
    for f in FILES:
        w = json.load(open(f, encoding="utf-8"))
        ours = [n for n in w["nodes"] if n["type"] in CLASSES]
        for n in ours:
            kwargs(n)
        prompt_node = next(n for n in ours if n["type"] == "VWMPrompt")
        prompt, why, warn, length, width, height = run(w, prompt_node["id"], {})
        assert prompt.strip() and "?" not in prompt and length in (124, 243, 362, 481)
        if kwargs(prompt_node)["mode"] == "ref2va":
            assert prompt.startswith("subject_definitions:\n<Subject 1> is the woman in <Picture 1>, now in a yellow raincoat.")


def test_nothing_to_set_by_hand():
    """Size and length come from the Prompt node; a LoRA loader is in the model path, bypassed until you pick a file."""
    for f in FILES:
        w = json.load(open(f, encoding="utf-8"))
        by = {n["id"]: n for n in w["nodes"]}
        p = next(n["id"] for n in w["nodes"] if n["type"] == "VWMPrompt")
        h3 = next((n for n in w["nodes"] if n["type"].startswith("MiniMaxH3")), None)
        if h3:
            fed = {i["name"]: next(l for l in w["links"] if l[0] == i["link"])[1] for i in h3["inputs"] if i.get("link") is not None}
            assert all(fed.get(k) == p for k in ("prompt", "length", "width", "height")), fed
        for n in w["nodes"]:
            if n["type"].startswith("LoraLoader"):
                assert n["mode"] == 4 and n["widgets_values"][0] == "your_lora.safetensors"
                assert all(by[l[3]]["type"] in ("BasicGuider", "BasicScheduler") for l in w["links"] if l[1] == n["id"])
