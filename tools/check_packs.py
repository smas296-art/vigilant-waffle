"""Check the option packs (docs/superpowers/specs/2026-12-16-option-packs-design.md):  python tools/check_packs.py

Every file against options/schema.json (when the jsonschema package is installed; CI installs it), then what a schema
can't see: ids unique in each category, no option listed twice, an alias that is still a live option, extra packs that
do more than add options (they may not change or hide anything, or add a list or a group the editor has no place for),
a list that random runs can't draw from, and prompt_options.json or docs/options out of date (tools/build_packs.py).
Exit code 1 on any problem."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h3_packs as P  # noqa: E402


def schema_problems(root):
    try:
        import jsonschema
    except ImportError:
        return None
    with open(os.path.join(root, "schema.json"), encoding="utf-8") as f:
        schema = json.load(f)
    v = jsonschema.Draft202012Validator(schema)
    out = []
    for folder in P.pack_folders(root):
        for n in sorted(os.listdir(folder)):
            if n.endswith(".json"):
                with open(os.path.join(folder, n), encoding="utf-8") as f:
                    try:
                        d = json.load(f)
                    except json.JSONDecodeError as e:
                        out.append(f"options/{os.path.basename(folder)}/{n}: not valid JSON: {e}")
                        continue
                for e in sorted(v.iter_errors(d), key=lambda e: list(e.path)):
                    out.append(f"options/{os.path.basename(folder)}/{n}: {'/'.join(map(str, e.path)) or '(top)'}: {e.message}")
    return out


def lists(c):
    return c["groups"].items() if c["grouped"] else [("", c["options"])]


def pack_problems(root):
    out = []
    try:
        packs = P.read_all(root)
    except P.PackError as e:
        return [str(e)]
    if not any(p["id"] == "core" for p in packs):
        return ["options/core is missing"]
    base_cats = {}
    for p in packs:
        if p["base"]:
            P.layer(base_cats, p)
    for p in packs:
        for name, c in p["categories"].items():
            where = f'options/{p["id"]} {name}'
            ids, texts = {}, {}
            for g, opts in lists(c):
                for o in opts:
                    if o["id"] in ids:
                        out.append(f'{where}: id "{o["id"]}" is used twice')
                    ids[o["id"]] = g
                    if not o.get("hide"):
                        if o["text"] in texts.get(g, set()):
                            out.append(f'{where}: "{o["text"]}" is listed twice' + (f" in {g}" if g else ""))
                        texts.setdefault(g, set()).add(o["text"])
            for g, opts in lists(c):
                for o in P.live(opts):
                    for a in o.get("aliases", []):
                        if a in texts.get(g, set()):
                            out.append(f'{where}: "{o["text"]}" has the alias "{a}", which is still an option of its own')
            if p["base"]:
                continue
            have = base_cats.get(name)
            if have is None:
                out.append(f'{where}: an extra pack can only add to a list the built-in options have')
                continue
            if have["grouped"] != c["grouped"]:
                out.append(f'{where}: grouped here but not in the built-in options, or the other way round')
                continue
            base_ids = {o["id"] for _, opts in lists(have) for o in opts}
            for g, opts in lists(c):
                base_texts = {o["text"] for o in P.live(have["groups"].get(g, []) if c["grouped"] else have["options"])}
                if c["grouped"] and g not in have["groups"]:
                    out.append(f'{where}: group "{g}" is not one the built-in options have')
                for o in opts:
                    if o.get("hide"):
                        out.append(f'{where}: an extra pack can only add options, so "hide" on "{o["id"]}" does nothing')
                    elif o["id"] in base_ids:
                        out.append(f'{where}: id "{o["id"]}" is a built-in option; an extra pack can only add options')
                    elif o["text"] in base_texts:
                        out.append(f'{where}: "{o["text"]}" is already a built-in option')
    for name, c in base_cats.items():
        for g, opts in lists(c):
            live = P.live(opts)
            if live and not any(o["w"] > 0 for o in live):
                out.append(f'{name}{" (" + g + ")" if g else ""}: every option has weight 0, so a random run cannot pick one')
    return out


def main(root=P.OPTIONS):
    problems = []
    sp = schema_problems(root)
    if sp is None:
        print("(jsonschema is not installed: skipped the schema check; pip install jsonschema)")
    else:
        problems += sp
    problems += pack_problems(root)
    if root == P.OPTIONS:
        import build_packs
        want = build_packs.outputs()
        for path, text in want.items():
            try:
                with open(path, encoding="utf-8") as f:
                    if f.read() == text:
                        continue
            except FileNotFoundError:
                pass
            problems.append(f"{os.path.relpath(path, ROOT)} is out of date: run python tools/build_packs.py")
        problems += [f"{os.path.relpath(p, ROOT)} is no longer written: run python tools/build_packs.py" for p in build_packs.stale_docs(want)]
    if problems:
        print("\n".join(problems))
        print(f"{len(problems)} problem(s)")
        return 1
    st = P.state(root)
    n = sum(len(P.live(o)) for c in st["cats"].values() for _, o in lists(c))
    x = sum(i["count"] for i in P.index(root)["packs"])
    print(f"option packs OK: {len(st['packs'])} packs, {n} built-in options, {x} in extra packs")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else P.OPTIONS))
