"""Check an options file before ComfyUI reads it:  python tools/check_config.py [path/to/prompt_options.json ...]

With no path it checks this repository's prompt_options.json and the options every node really reads (the base packs with
the hand-edited file on top, and that with the library pack turned on). Two steps:

1. The file against schemas/prompt_options.schema.json, when the jsonschema package is installed (CI installs it).
2. What a schema can't see, with no dependencies (tests/test_config_check.py runs this part):
   - templates: dialogue_format and the wording 1 headers are filled with Python's str.format, so a brace other than their
     own places stops every run; headers_v2 would print an unknown {place} as typed;
   - a list that random runs can't draw from (every weight 0);
   - looks that name an option their field does not have, or a key no field has.

Exit code 1 on any problem, so it can guard a pull request or a hand edit."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA = os.path.join(ROOT, "schemas", "prompt_options.schema.json")
sys.path.insert(0, ROOT)
from h3_config import semantic_problems  # noqa: E402


def schema_problems(cfg, where):
    try:
        import jsonschema
    except ImportError:
        return None
    with open(SCHEMA, encoding="utf-8") as f:
        v = jsonschema.Draft202012Validator(json.load(f))
    return [f"{where}: {'/'.join(map(str, e.path)) or '(top)'}: {e.message}" for e in sorted(v.iter_errors(cfg), key=lambda e: list(map(str, e.path)))]


def check(cfg, where):
    s = schema_problems(cfg, where)
    return (s or []) + semantic_problems(cfg, where), s is not None


def main(argv):
    targets = []
    if argv:
        for p in argv:
            try:
                with open(p, encoding="utf-8") as f:
                    targets.append((json.load(f), p))
            except (OSError, json.JSONDecodeError) as e:
                print(f"{p}: can't read it: {e}")
                return 1
    else:
        import h3_packs as P  # noqa: E402
        with open(os.path.join(ROOT, "prompt_options.json"), encoding="utf-8") as f:
            targets.append((json.load(f), "prompt_options.json"))
        targets.append((P.config(), "the options the nodes read"))
        targets.append((P.config(["library"]), "the options with the library pack on"))
    problems, schema_ran = [], True
    for cfg, where in targets:
        p, ran = check(cfg, where)
        problems += p
        schema_ran = schema_ran and ran
    for p in problems:
        print(p)
    if not schema_ran:
        print("(jsonschema is not installed: only the checks a schema can't make were run; pip install jsonschema for the rest)")
    if problems:
        return 1
    print(f"options file OK: {len(targets)} checked")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
