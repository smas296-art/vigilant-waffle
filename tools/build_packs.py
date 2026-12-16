"""Build what the option packs produce (docs/superpowers/specs/2026-12-16-option-packs-design.md).

    python tools/build_packs.py            write prompt_options.json from the base packs, and docs/options/ (the
                                           stand-alone page's index and categories, with their prebuilt search keys)
    python tools/build_packs.py --check    write nothing; fail if either is out of date
    python tools/build_packs.py --split    one-time: write options/core/ from prompt_options.json as it is

prompt_options.json is generated, but a copy you edited by hand still works: the nodes read the packs, then anything in
that file that differs from what this tool writes."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import h3_packs as P  # noqa: E402

DOCS = os.path.join(ROOT, "docs", "options")

# The core pack's categories: every list a picker shows. Grouped ones hold a list per group ("human", "animal" ...).
GROUPED = ["subjects.identity", "subjects.appearance", "subjects.attire", "subjects.state", "subjects.prop", "subjects.action"]
FLAT_PARENTS = ["fields", "soundscape", "music", "cast"]
FLAT = ["voices", "onscreen_text"]


def dump_legacy(cfg):
    """prompt_options.json's own layout: two-space indent, and each look and each cast list on one line."""
    def enc(v, ind, path):
        pad, pad2 = "  " * ind, "  " * (ind + 1)
        if len(path) == 2 and path[0] in ("looks", "cast"):
            return json.dumps(v, ensure_ascii=False)
        if isinstance(v, dict):
            if not v:
                return "{}"
            items = [f"{pad2}{json.dumps(k, ensure_ascii=False)}: {enc(x, ind + 1, path + [k])}" for k, x in v.items()]
            return "{\n" + ",\n".join(items) + "\n" + pad + "}"
        if isinstance(v, list):
            if not v:
                return "[]"
            return "[\n" + ",\n".join(pad2 + enc(x, ind + 1, path + [i]) for i, x in enumerate(v)) + "\n" + pad + "]"
        return json.dumps(v, ensure_ascii=False)
    return enc(cfg, 0, []) + "\n"


def dump_category(d):
    """A category file: one option per line, so a diff shows exactly which options changed."""
    def opt(o):
        return json.dumps(o, ensure_ascii=False)
    head = {k: v for k, v in d.items() if k not in ("options", "groups")}
    lines = ["{"] + [f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}," for k, v in head.items()]
    if "groups" in d:
        lines.append('  "groups": {')
        gs = list(d["groups"].items())
        for gi, (g, opts) in enumerate(gs):
            lines.append(f"    {json.dumps(g, ensure_ascii=False)}: [")
            lines += [f"      {opt(o)}" + ("," if i < len(opts) - 1 else "") for i, o in enumerate(opts)]
            lines.append("    ]" + ("," if gi < len(gs) - 1 else ""))
        lines.append("  }")
    else:
        lines.append('  "options": [')
        lines += [f"    {opt(o)}" + ("," if i < len(d["options"]) - 1 else "") for i, o in enumerate(d["options"])]
        lines.append("  ]")
    return "\n".join(lines + ["}"]) + "\n"


def entries(lst, used):
    """Words -> option objects with ids that are unique in the category."""
    out = []
    pairs = list(lst.items()) if isinstance(lst, dict) else [(x, 1) for x in lst]
    for text, w in pairs:
        base = P.slug(text)
        oid, n = base, 2
        while oid in used:
            oid, n = f"{base}-{n}", n + 1
        used.add(oid)
        o = {"id": oid, "text": text}
        if w != 1:
            o["w"] = w
        out.append(o)
    return out


def split(src=os.path.join(ROOT, "prompt_options.json"), dest=os.path.join(ROOT, "options", "core")):
    with open(src, encoding="utf-8") as f:
        cfg = json.load(f)
    layout = json.loads(json.dumps(cfg))
    cats = []

    def take(path, grouped):
        node, keys = layout, path.split(".")
        for k in keys[:-1]:
            node = node[k]
        val = node[keys[-1]]
        node[keys[-1]] = P.REF + path
        used = set()
        d = {"format": P.FORMAT, "category": path}
        if grouped:
            d["groups"] = {g: entries(v, used) for g, v in val.items()}
        else:
            d["options"] = entries(val, used)
        cats.append((P.category_file(path), d))

    for path in GROUPED:
        take(path, True)
    for parent in FLAT_PARENTS:
        for k in list(cfg[parent]):
            take(f"{parent}.{k}", False)
    for path in FLAT:
        take(path, False)
    os.makedirs(dest, exist_ok=True)
    for name, d in cats:
        with open(os.path.join(dest, name), "w", encoding="utf-8") as f:
            f.write(dump_category(d))
    man = {"format": P.FORMAT, "id": "core", "title": "Built-in options",
           "description": "The options the nodes have always shipped with. Saved workflows were made with these.",
           "base": True, "categories": [n for n, _ in cats], "layout": layout}
    with open(os.path.join(dest, "pack.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(man, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote options/core: {len(cats)} categories")


def outputs():
    """{path: text} of everything this tool writes."""
    packs = P.read_all()
    base, _ = P.compile_base([p for p in packs if p["id"] == "core"])
    out = {os.path.join(ROOT, "prompt_options.json"): dump_legacy(base)}
    st = P.state()
    out[os.path.join(DOCS, "index.json")] = json.dumps(P.index(), ensure_ascii=False, separators=(",", ":")) + "\n"
    for pid, p in st["extras"].items():
        for name in p["categories"]:
            out[os.path.join(DOCS, pid, P.category_file(name))] = json.dumps(
                P.category_payload(pid, name), ensure_ascii=False, separators=(",", ":")) + "\n"
    return out


def stale_docs(want):
    """Files under docs/options that this tool no longer writes."""
    have = []
    for d, _, fs in os.walk(DOCS):
        have += [os.path.join(d, f) for f in fs]
    return [p for p in have if p not in want]


def main(argv):
    if "--split" in argv:
        split()
        return 0
    want = outputs()
    if "--check" in argv:
        bad = []
        for path, text in want.items():
            try:
                with open(path, encoding="utf-8") as f:
                    same = f.read() == text
            except FileNotFoundError:
                same = False
            if not same:
                bad.append(os.path.relpath(path, ROOT))
        bad += [os.path.relpath(p, ROOT) + " (no longer written)" for p in stale_docs(want)]
        if bad:
            print("Out of date (run python tools/build_packs.py):\n  " + "\n  ".join(bad))
            return 1
        print("prompt_options.json and docs/options are up to date")
        return 0
    for p in stale_docs(want):
        os.remove(p)
    for path, text in want.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    print(f"wrote prompt_options.json and {len(want) - 1} files in docs/options")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
