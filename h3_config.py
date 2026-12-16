"""Checks on the options file that need no extra package: run by tools/check_config.py (with the JSON Schema in
schemas/prompt_options.schema.json) and, when ComfyUI loads the nodes, on the options they will read, so a hand edit that
would break a run is reported in the console at start-up instead of in the middle of a queue."""
import string

PLACES = {"dialogue_format": {"lang", "line"}, "headers": {"last_shot", "end_time"}, "headers_v2": {"last_shot", "end_time"}}
# a look's key -> where its options live in the file
LOOK_FIELDS = {"style": ("fields", "style"), "lighting": ("fields", "lighting"), "atmosphere": ("fields", "atmosphere")}
CHIPS = ("mount", "coverage", "tempo", "nomus")


def places_of(template):
    """-> (names of the {places}, None) or (None, why str.format can't read it)."""
    try:
        return {name for _, name, _, _ in string.Formatter().parse(template) if name is not None}, None
    except ValueError as e:
        return None, str(e)


def opts(x):
    if isinstance(x, dict):
        return list(x)
    return list(x) if isinstance(x, list) else []


def all_lists(cfg):
    """(path, list) for every option list in the file."""
    for top in ("fields", "soundscape", "music", "cast"):
        for k, x in (cfg.get(top) or {}).items():
            yield f"{top}.{k}", x
    for k, groups in (cfg.get("subjects") or {}).items():
        if isinstance(groups, dict):
            for g, x in groups.items():
                yield f"subjects.{k}.{g}", x
    for top in ("voices", "onscreen_text"):
        if top in cfg:
            yield top, cfg[top]


def semantic_problems(cfg, where="prompt_options.json"):
    out = []
    if not isinstance(cfg, dict):
        return [f"{where}: the file must hold a JSON object"]
    # templates
    for key, allowed in PLACES.items():
        x = cfg.get(key)
        items = {"": x} if key == "dialogue_format" else (x if isinstance(x, dict) else {})
        for mode, t in items.items():
            if not isinstance(t, str):
                continue
            name = key + (f".{mode}" if mode else "")
            names, err = places_of(t)
            if err and key != "headers_v2":
                out.append(f"{where}: {name}: Python can't fill this template ({err}); write a literal brace as {{{{ or }}}}")
            elif names is not None and names - allowed:
                out.append(f"{where}: {name}: unknown place {', '.join('{' + n + '}' for n in sorted(names - allowed))}; "
                           f"only {', '.join('{' + n + '}' for n in sorted(allowed))} are filled in")
    if isinstance(cfg.get("dialogue_format"), str) and "{line}" not in cfg["dialogue_format"]:
        out.append(f"{where}: dialogue_format has no {{line}}, so spoken lines would vanish from the prompt")
    # lists random runs can't draw from
    for path, x in all_lists(cfg):
        if isinstance(x, dict) and x and all(isinstance(w, (int, float)) and w == 0 for w in x.values()):
            out.append(f"{where}: {path}: every option has weight 0, so a run that varies it stops")
    # looks
    looks = cfg.get("looks")
    if isinstance(looks, dict):
        for name, look in looks.items():
            if not isinstance(look, dict):
                out.append(f"{where}: looks.{name}: must be a table")
                continue
            for k, vals in look.items():
                if k in CHIPS:
                    continue
                if k in LOOK_FIELDS:
                    top, sub = LOOK_FIELDS[k]
                elif k.startswith("snd_"):
                    top, sub = "soundscape", k[4:]
                elif k.startswith("mus_"):
                    top, sub = "music", k[4:]
                else:
                    out.append(f"{where}: looks.{name}.{k}: no field has this key")
                    continue
                have = (cfg.get(top) or {}).get(sub)
                if have is None:
                    out.append(f"{where}: looks.{name}.{k}: the file has no {top}.{sub}")
                    continue
                missing = [v for v in (vals if isinstance(vals, list) else []) if v and v not in opts(have)]
                if missing:
                    out.append(f"{where}: looks.{name}.{k}: not an option of {top}.{sub}: {', '.join(map(repr, missing))}")
    return out
