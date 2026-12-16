"""Structural checks for a ComfyUI workflow file (the UI format the editor saves).

    python tools/check_workflow.py my_workflow.json

Reports links whose two ends disagree, duplicate or out-of-range ids, mismatched socket types, and, for node
types it knows, a widgets_values list of the wrong length (the frontend restores widgets by position, so a
wrong count shifts every value after it). For a workflow saved as an app it also reports an input or an output
on a node that is not there, and, for node types it knows, an input the node has no widget for.
Prints nothing and exits 0 when the file is sound."""
import json
import sys

# Widget-backed inputs in the order the frontend creates them. A "seed" widget gets an extra
# control_after_generate value right after it.
KNOWN = {
    # vigilant-waffle's builder node (h3_ui.H3PromptBuilderUI, required inputs; "length", "seconds", "width" and
    # "height" are sockets only, so they have no widget value)
    "H3PromptBuilderUI": ["builder_state", "seed", "pick_mode", "check_level"],
    # ComfyUI v0.47.0, comfy_extras/nodes_minimax_h3.py
    "MiniMaxH3ReferenceToVideo": ["prompt", "width", "height", "length", "ref_image_size"],
    "MiniMaxH3ImageToVideo": ["prompt", "width", "height", "length"],
}


# Widgets a frontend extension adds to a node: they hold no value in the file, but ComfyUI's App Mode can list them as
# an app's inputs. js/h3_builder.js adds the builder's prompt card and its button.
ADDED = {"H3PromptBuilderUI": ["h3pb_summary", "Edit prompt…"]}


def known_widgets():
    return {k: list(v) for k, v in KNOWN.items()}


def app_widgets():
    """For the node types the checker knows: every widget name ComfyUI's App Mode can list as an input."""
    return {k: list(v) + (["control_after_generate"] if "seed" in v else []) + ADDED.get(k, []) for k, v in KNOWN.items()}


def widget_count(names):
    return len(names) + (1 if "seed" in names else 0)


def _types_fit(a, b):
    if not a or not b or a == "*" or b == "*":
        return True
    return bool(set(str(a).split(",")) & set(str(b).split(",")))


def _app_node(stored):
    """The node an app's input or output is stored under: a node id, or the frontend's own widget id,
    "graph id:node id:widget name" (frontend 1.59.15, src/stores/appModeStore.ts)."""
    if isinstance(stored, str) and ":" in stored:
        parts = stored.split(":")
        stored = parts[1] if len(parts) >= 3 else None
    try:
        return int(stored)
    except (TypeError, ValueError):
        return None


def _app_problems(data, nodes, known):
    """extra.linearData of a workflow saved as an app: {"inputs": [[node, widget name, optional settings]...], "outputs": [node...]}."""
    if not isinstance(data, dict):
        return ["extra.linearData should hold the app's inputs and outputs"]
    probs = []
    widgets = {k: v for k, v in app_widgets().items() if k in known}
    for k, entry in enumerate(data.get("inputs") or []):
        if not isinstance(entry, list) or len(entry) not in (2, 3) or not isinstance(entry[1], str):
            probs.append(f"app input {k} should be [node, widget name]: it is {entry!r}")
            continue
        nid = _app_node(entry[0])
        n = nodes.get(nid)
        if n is None:
            probs.append(f"app input {k} ('{entry[1]}') is on node {entry[0] if nid is None else nid}, which doesn't exist")
        elif n.get("type") in widgets and entry[1] not in widgets[n["type"]]:
            probs.append(f"app input {k}: node {nid} ({n['type']}) has no widget '{entry[1]}'")
    for k, out in enumerate(data.get("outputs") or []):
        if _app_node(out) not in nodes:
            probs.append(f"app output {k} is node {out}, which doesn't exist")
    return probs


def check_workflow(wf, known):
    """Problems found in workflow dict wf, as sentences; [] when it is sound."""
    probs = []
    nodes = {}
    for n in wf.get("nodes", []):
        if n["id"] in nodes:
            probs.append(f"node id {n['id']} is used twice")
        nodes[n["id"]] = n
    links = {}
    for link in wf.get("links", []):
        if len(link) != 6:
            probs.append(f"link {link[:1]} should have 6 fields: id, from node, from slot, to node, to slot, type")
            continue
        if link[0] in links:
            probs.append(f"link {link[0]} is used twice")
        links[link[0]] = link

    for lid, (_, o, oslot, t, tslot, typ) in links.items():
        src, dst = nodes.get(o), nodes.get(t)
        if src is None:
            probs.append(f"link {lid} starts at node {o}, which doesn't exist")
        elif oslot >= len(src.get("outputs") or []):
            probs.append(f"link {lid} starts at output {oslot} of node {o}, which has no such output")
        else:
            out = src["outputs"][oslot]
            if lid not in (out.get("links") or []):
                probs.append(f"link {lid}: node {o} output '{out.get('name')}' doesn't list it")
            if not _types_fit(out.get("type"), typ):
                probs.append(f"link {lid} carries {typ} but node {o} output '{out.get('name')}' is {out.get('type')}")
        if dst is None:
            probs.append(f"link {lid} ends at node {t}, which doesn't exist")
        elif tslot >= len(dst.get("inputs") or []):
            probs.append(f"link {lid} ends at input {tslot} of node {t}, which has no such input")
        else:
            inp = dst["inputs"][tslot]
            if inp.get("link") != lid:
                probs.append(f"link {lid}: node {t} input '{inp.get('name')}' points to {inp.get('link')} instead")
            if not _types_fit(inp.get("type"), typ):
                probs.append(f"link {lid} carries {typ} but node {t} input '{inp.get('name')}' takes {inp.get('type')}")

    for nid, n in nodes.items():
        for k, inp in enumerate(n.get("inputs") or []):
            lid = inp.get("link")
            if lid is not None and (lid not in links or links[lid][3] != nid or links[lid][4] != k):
                probs.append(f"node {nid} input '{inp.get('name')}' points to link {lid}, which doesn't end there")
        for k, out in enumerate(n.get("outputs") or []):
            for lid in out.get("links") or []:
                if lid not in links or links[lid][1] != nid or links[lid][2] != k:
                    probs.append(f"node {nid} output '{out.get('name')}' lists link {lid}, which doesn't start there")
        if n.get("type") in known:
            want, got = widget_count(known[n["type"]]), len(n.get("widgets_values") or [])
            if want != got:
                probs.append(f"node {nid} ({n['type']}) has {got} widgets_values; its definition has {want}")

    app = (wf.get("extra") or {}).get("linearData")
    if app is not None:
        probs += _app_problems(app, nodes, known)

    if nodes and wf.get("last_node_id", 0) < max(nodes):
        probs.append(f"last_node_id {wf.get('last_node_id')} is below the largest node id {max(nodes)}")
    if links and wf.get("last_link_id", 0) < max(links):
        probs.append(f"last_link_id {wf.get('last_link_id')} is below the largest link id {max(links)}")
    return probs


if __name__ == "__main__":
    bad = False
    for path in sys.argv[1:]:
        with open(path, encoding="utf-8") as f:
            found = check_workflow(json.load(f), known_widgets())
        for p in found:
            print(f"{path}: {p}")
        bad = bad or bool(found)
    sys.exit(1 if bad else 0)
