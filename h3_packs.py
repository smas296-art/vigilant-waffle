"""Option packs (docs/superpowers/specs/2026-12-16-option-packs-design.md).

Options live in folders under options/: options/<pack>/pack.json and one JSON file per category. This module reads them,
layers them, and compiles them into the dict the nodes have always read from prompt_options.json (h3_core.cfg()).

A category is one list the editor picks from. Its name is the path of that list in the compiled dict, joined by dots:
"fields.setting" is cfg["fields"]["setting"]. A "grouped" category holds a list per group (subjects.identity: human,
animal ...), written "group · option" in saved states. Keys never contain a dot ("creature/robot" has a slash).

An option is a string (shorthand: id = slug of the words) or {"id", "text", "w", "aliases", "tags", "hide"}.

Base packs (core, and any pack that does not say "base": false) are always on and are layered in order: a later base
pack can add options, change an earlier option by id, or hide one. Extra packs (the library) only add options, and only
for nodes that turn them on: cfg(packs=[...]) appends them after the base lists, in pack order, skipping words the list
already has. The editor merges them the same way (builder.html mergePack), so the preview and the queued prompt agree.

No package imports here: h3_core imports this module both inside the package and on its own."""
import copy
import json
import os
import re
import unicodedata

DIR = os.path.dirname(os.path.abspath(__file__))
OPTIONS = os.path.join(DIR, "options")
LEGACY = os.path.join(DIR, "prompt_options.json")
SEP = " · "
FORMAT = 2
REF = "@"  # a layout value "@fields.setting" is the place category fields.setting goes
PACK_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
OPT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]*$")
CAT_RE = re.compile(r"^[A-Za-z0-9_/ -]+(?:\.[A-Za-z0-9_/ -]+)*$")


class PackError(ValueError):
    pass


# ---------- small helpers ----------
def slug(text):
    """An option id made from its words: "in a misty forest" -> "in-a-misty-forest"; "" -> "none"."""
    s = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "none"


def fold(text):
    """Search form of some words: lower case, accents removed, anything but letters and digits a single space."""
    s = "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch)).lower()
    return " ".join(re.findall(r"[^\W_]+", s))  # builder.html fold() is the same


def search_key(opt):
    """What the picker searches for one option: its words, then its earlier wordings and its tags."""
    parts = [opt["text"]] + list(opt.get("aliases") or []) + list(opt.get("tags") or [])
    return fold(" ".join(p for p in parts if p))


def _read(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise PackError(f"{os.path.relpath(path, DIR)} isn't valid JSON: {e}")


def norm_option(x, where):
    """One option entry -> {"id", "text", "w", "aliases", "tags", "hide"} (hide only when true)."""
    if isinstance(x, str):
        return {"id": slug(x), "text": x, "w": 1.0, "aliases": [], "tags": []}
    if not isinstance(x, dict):
        raise PackError(f"{where}: an option must be words or an object, got {x!r}")
    text = x.get("text")
    oid = x.get("id")
    if oid is None and isinstance(text, str):
        oid = slug(text)
    if not isinstance(oid, str) or not OPT_ID_RE.match(oid):
        raise PackError(f"{where}: option id {oid!r} must be lower-case letters, digits, '-', '_' or '.'")
    if x.get("hide") is True:
        return {"id": oid, "hide": True}
    if not isinstance(text, str):
        raise PackError(f'{where}: option "{oid}" has no "text"')
    w = x.get("w", 1)
    if isinstance(w, bool) or not isinstance(w, (int, float)) or w < 0:
        raise PackError(f'{where}: weight for "{text}" must be a number of 0 or more, got {w!r}')
    al, tags = x.get("aliases", []), x.get("tags", [])
    for name, lst in (("aliases", al), ("tags", tags)):
        if not isinstance(lst, list) or not all(isinstance(a, str) for a in lst):
            raise PackError(f'{where}: "{name}" of "{text}" must be a list of words')
    return {"id": oid, "text": text, "w": float(w), "aliases": list(al), "tags": list(tags)}


def _options(lst, where):
    if not isinstance(lst, list):
        raise PackError(f"{where}: options must be a list")
    return [norm_option(x, where) for x in lst]


# ---------- reading packs ----------
def read_category(path, pack_id):
    """A category file -> {"category", "grouped", "options": [...]} or {"category", "grouped": True, "groups": {g: [...]}}."""
    d = _read(path)
    where = f"options/{pack_id}/{os.path.basename(path)}"
    if not isinstance(d, dict) or d.get("format") != FORMAT:
        raise PackError(f'{where}: needs "format": {FORMAT}')
    cat = d.get("category")
    if not isinstance(cat, str) or not CAT_RE.match(cat):
        raise PackError(f'{where}: "category" must be a dotted name such as "fields.setting"')
    if "groups" in d:
        g = d["groups"]
        if not isinstance(g, dict):
            raise PackError(f'{where}: "groups" must map each group to its options')
        return {"category": cat, "grouped": True, "groups": {k: _options(v, f"{where} ({k})") for k, v in g.items()}}
    if "options" not in d:
        raise PackError(f'{where}: needs "options" (a list) or "groups"')
    return {"category": cat, "grouped": False, "options": _options(d["options"], where)}


def read_pack(folder):
    pid = os.path.basename(folder.rstrip("/\\"))
    man = _read(os.path.join(folder, "pack.json"))
    where = f"options/{pid}/pack.json"
    if not isinstance(man, dict) or man.get("format") != FORMAT:
        raise PackError(f'{where}: needs "format": {FORMAT}')
    if not PACK_ID_RE.match(pid):
        raise PackError(f"options/{pid}: a pack folder name must be lower-case letters, digits, '-' or '_'")
    if man.get("id", pid) != pid:
        raise PackError(f'{where}: "id" must be the folder name, "{pid}"')
    files = man.get("categories")
    if files is None:
        files = sorted(f for f in os.listdir(folder) if f.endswith(".json") and f != "pack.json")
    if not isinstance(files, list) or not all(isinstance(f, str) for f in files):
        raise PackError(f'{where}: "categories" must list the category files')
    cats = {}
    for f in files:
        c = read_category(os.path.join(folder, f), pid)
        if c["category"] in cats:
            raise PackError(f'options/{pid}: category "{c["category"]}" is in two files')
        cats[c["category"]] = c
    base = man.get("base", True) is not False
    order = man.get("order", 0 if pid == "core" else 100)
    if pid != "core" and "layout" in man:
        raise PackError(f'{where}: only the core pack has a "layout"')
    return {"id": pid, "title": man.get("title") or pid, "description": man.get("description") or "",
            "base": base, "default": man.get("default", True) is not False, "order": order if isinstance(order, (int, float)) else 100,
            "layout": man.get("layout"), "categories": cats}


def pack_folders(root=OPTIONS):
    if not os.path.isdir(root):
        return []
    return [os.path.join(root, d) for d in sorted(os.listdir(root))
            if os.path.isfile(os.path.join(root, d, "pack.json"))]


def read_all(root=OPTIONS):
    """Every pack, core first, then by "order", then by name."""
    packs = [read_pack(f) for f in pack_folders(root)]
    packs.sort(key=lambda p: (p["id"] != "core", p["order"], p["id"]))
    return packs


def read_usable(root=OPTIONS):
    """-> (every pack that can be read, in read_all's order; what is wrong with the others, one sentence each).
    The nodes read their options this way: one mistake in a pack of your own leaves that pack out and says so, instead
    of stopping every node. The core pack has no stand-in, so a mistake there is still an error. tools/check_packs.py
    uses read_all, which stops at the first mistake."""
    packs, problems = [], []
    for f in pack_folders(root):
        try:
            packs.append(read_pack(f))
        except (PackError, OSError) as e:
            pid = os.path.basename(f.rstrip("/\\"))
            if pid == "core":
                raise
            problems.append(f'{e}. The option pack "{pid}" is left out until it is fixed.')
    packs.sort(key=lambda p: (p["id"] != "core", p["order"], p["id"]))
    return packs, problems


def problems(root=OPTIONS):
    """What state() had to leave out: packs that cannot be read and a prompt_options.json that cannot be read."""
    return list(state(root)["problems"])


# ---------- layering ----------
def _merge_list(into, adds, override):
    """Layer one list of options over another, by id. override=False (an extra pack): only new ids and new words."""
    by_id = {o["id"]: i for i, o in enumerate(into)}
    texts = {o["text"] for o in into}
    for o in adds:
        if o["id"] in by_id:
            if not override:
                continue
            i = by_id[o["id"]]
            if o.get("hide"):
                into[i] = {**into[i], "hide": True}
            else:
                into[i] = {**o, "aliases": list(dict.fromkeys(into[i].get("aliases", []) + o["aliases"]))}
        elif not o.get("hide") and (override or o["text"] not in texts):
            by_id[o["id"]] = len(into)
            into.append(dict(o))
            texts.add(o["text"])
        elif not o.get("hide") and o.get("aliases"):  # the same words from another pack: keep its old wordings too
            i = next(i for i, x in enumerate(into) if x["text"] == o["text"])
            into[i] = {**into[i], "aliases": list(dict.fromkeys(into[i].get("aliases", []) + o["aliases"]))}


def layer(cats, pack, override=True):
    for name, c in pack["categories"].items():
        if name not in cats:
            cats[name] = copy.deepcopy(c)
            continue
        have = cats[name]
        if have["grouped"] != c["grouped"]:
            raise PackError(f'options/{pack["id"]}: "{name}" is grouped in one pack and not in another')
        if c["grouped"]:
            for g, opts in c["groups"].items():
                _merge_list(have["groups"].setdefault(g, []), opts, override)
        else:
            _merge_list(have["options"], c["options"], override)


def live(opts):
    return [o for o in opts if not o.get("hide")]


def as_legacy(opts):
    """A list of options as prompt_options.json wrote one: plain words, or {words: weight} when a weight isn't 1."""
    opts = live(opts)
    if any(o["w"] != 1 for o in opts):
        return {o["text"]: (int(o["w"]) if o["w"] == int(o["w"]) else o["w"]) for o in opts}
    return [o["text"] for o in opts]


def category_value(c):
    if c["grouped"]:
        return {g: as_legacy(opts) for g, opts in c["groups"].items()}
    return as_legacy(c["options"])


def _fill(layout, cats, used):
    if isinstance(layout, str) and layout.startswith(REF):
        name = layout[len(REF):]
        if name not in cats:
            raise PackError(f'the core layout refers to category "{name}", which no pack has')
        used.add(name)
        return category_value(cats[name])
    if isinstance(layout, dict):
        return {k: _fill(v, cats, used) for k, v in layout.items()}
    if isinstance(layout, list):
        return [_fill(v, cats, used) for v in layout]
    return copy.deepcopy(layout)


def _put(d, path, value):
    keys = path.split(".")
    for k in keys[:-1]:
        d = d.setdefault(k, {})
        if not isinstance(d, dict):
            raise PackError(f'category "{path}" sits under a setting that is not a table')
    d[keys[-1]] = value


def compile_base(packs):
    """-> (config dict, layered categories) from the base packs alone: what prompt_options.json held before packs."""
    core = next((p for p in packs if p["id"] == "core"), None)
    if core is None or not isinstance(core["layout"], dict):
        raise PackError('options/core/pack.json is missing or has no "layout"')
    cats = {}
    for p in packs:
        if p["base"]:
            layer(cats, p)
    used = set()
    out = _fill(core["layout"], cats, used)
    for name in cats:  # a category that the layout does not place (a base pack's new list) goes at its own path
        if name not in used:
            _put(out, name, category_value(cats[name]))
    return out, cats


# ---------- prompt_options.json edited by hand ----------
def overlay(base, legacy, generated):
    """Anything in `legacy` (prompt_options.json as found) that differs from `generated` (what the base packs write
    there) wins over `base`. An untouched file changes nothing."""
    if isinstance(legacy, dict) and isinstance(generated, dict) and isinstance(base, dict):
        out = dict(base)
        for k, v in legacy.items():
            if k in generated:
                if v != generated[k]:
                    out[k] = overlay(base.get(k), v, generated[k])
            else:
                out[k] = copy.deepcopy(v)
        for k in generated:  # a key deleted by hand stays deleted
            if k not in legacy:
                out.pop(k, None)
        return out
    return copy.deepcopy(legacy)


# ---------- the whole picture, cached by file times ----------
_cache = {"key": None}


def _stamp(root=OPTIONS):
    stamp = []
    for f in pack_folders(root):
        for n in sorted(os.listdir(f)):
            if n.endswith(".json"):
                p = os.path.join(f, n)
                stamp.append((p, os.path.getmtime(p)))
    if os.path.isfile(LEGACY):
        stamp.append((LEGACY, os.path.getmtime(LEGACY)))
    return tuple(stamp)


def mtime(root=OPTIONS):
    """The newest change to any options file (for IS_CHANGED)."""
    return max((t for _, t in _stamp(root)), default=0.0)


def state(root=OPTIONS):
    """{"packs", "base", "cats", "extras": {pack: categories}}, re-read when any options file changes."""
    key = (root, _stamp(root))
    if _cache["key"] == key:
        return _cache["val"]
    packs, problems = read_usable(root)
    try:
        base, cats = compile_base(packs)
    except PackError as e:  # a base pack of the user's that does not fit over core: the nodes run without those packs
        left = [p["id"] for p in packs if p["base"] and p["id"] != "core"]
        if not left:
            raise
        problems.append(f"{e}. Left out until that is fixed: {', '.join(left)}.")
        packs = [p for p in packs if not p["base"] or p["id"] == "core"]
        base, cats = compile_base(packs)
    if os.path.isfile(LEGACY) and root == OPTIONS:
        try:
            legacy = _read(LEGACY)
        except (PackError, OSError) as e:  # a hand edit that broke the file: the built-in options are used instead
            legacy = None
            problems.append(f"{e}. The built-in options are used until it is fixed.")
        if isinstance(legacy, dict) and legacy != base:
            base = overlay(base, legacy, compile_base([p for p in packs if p["id"] == "core"])[0])
    val = {"packs": packs, "base": base, "cats": cats, "problems": problems,
           "extras": {p["id"]: p for p in packs if not p["base"]}}
    _cache.update(key=key, val=val)
    return val


def _get(d, path):
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def _append(target, opts):
    """Add an extra pack's options to one compiled list (list or {words: weight}), skipping words it already has."""
    opts = live(opts)
    if isinstance(target, dict):
        for o in opts:
            if o["text"] not in target:
                target[o["text"]] = int(o["w"]) if o["w"] == int(o["w"]) else o["w"]
        return target
    have = set(target)
    if any(o["w"] != 1 for o in opts if o["text"] not in have):  # weights: switch to the {words: weight} form
        target = {t: 1 for t in target}
        return _append(target, opts)
    target.extend(o["text"] for o in opts if o["text"] not in have and not have.add(o["text"]))
    return target


def merged(base, extras):
    """The base config with extra packs' options appended (copy). `extras`: pack dicts in order."""
    out = copy.deepcopy(base)
    for p in extras:
        for name, c in p["categories"].items():
            cur = _get(out, name)
            if c["grouped"]:
                if cur is None:
                    cur = {}
                    _put(out, name, cur)
                if not isinstance(cur, dict):
                    continue
                for g, opts in c["groups"].items():
                    cur[g] = _append(cur.get(g, []), opts)
            else:
                if cur is None:
                    _put(out, name, _append([], c["options"]))
                elif isinstance(cur, (list, dict)):
                    _put(out, name, _append(cur, c["options"]))
    return out


def config(packs=None, root=OPTIONS):
    """The compiled options. packs: the extra packs a node turned on (None or [] = base only). Unknown ids are skipped."""
    st = state(root)
    if not packs:
        return copy.deepcopy(st["base"])
    ex = [st["extras"][p] for p in dict.fromkeys(packs) if isinstance(p, str) and p in st["extras"]]
    ex.sort(key=lambda p: (p["order"], p["id"]))
    return merged(st["base"], ex)


def unknown(packs, root=OPTIONS):
    st = state(root)
    return [p for p in dict.fromkeys(packs or []) if p not in st["extras"]]


# ---------- old wordings ----------
def aliases(root=OPTIONS):
    """{category: {"": {old words: words}, group: {...}}} over every pack (base and extra)."""
    st = state(root)
    if st.get("_aliases") is not None:
        return st["_aliases"]
    cats = copy.deepcopy(st["cats"])
    for p in st["extras"].values():
        try:
            layer(cats, p, override=False)
        except PackError:  # a list that is grouped in one pack and not in another: merged() skips it too
            pass
    out = {}
    for name, c in cats.items():
        groups = c["groups"] if c["grouped"] else {"": c["options"]}
        m = {}
        for g, opts in groups.items():
            gm = {}
            for o in live(opts):
                for a in o.get("aliases", []):
                    gm.setdefault(a, o["text"])
            if gm:
                m[g] = gm
        if m:
            out[name] = m
    st["_aliases"] = out
    return out


# the editor's field ids -> category (h3_ui reads saved states with this; builder.html catOf() is the same)
FIELD_CATS = [
    (re.compile(r"^s[0-9]+_subj[0-9]+_(expression|gaze|orientation|posture|movement|gesture|intensity)$"),
     lambda m: "direction." + m[1]),
    (re.compile(r"^s[0-9]+_subj[0-9]+_action[23]?$"), lambda m: "subjects.action"),
    (re.compile(r"^s[0-9]+_subj[0-9]+_now_(attire|state|prop)$"), lambda m: "subjects." + m.group(1)),
    (re.compile(r"^s[0-9]+_(trans|of)$"), lambda m: None),  # the transition into a shot: a fixed list, in no pack
    (re.compile(r"^subj[0-9]+_(identity|appearance|attire|state|prop)$"), lambda m: "subjects." + m.group(1)),
    (re.compile(r"^subj[0-9]+_(age|build|proportions|hair|mood|palette|marks|accent)$"), lambda m: "cast." + m.group(1)),
    (re.compile(r"^subj[0-9]+_voice$"), lambda m: "voices"),
    (re.compile(r"^s[0-9]+_ost_on$"), lambda m: "onscreen_text"),
    (re.compile(r"^s[0-9]+_([a-z_]+)$"), lambda m: "fields." + m.group(1)),
    (re.compile(r"^snd_([a-z_]+)$"), lambda m: "soundscape." + m.group(1)),
    (re.compile(r"^mus_([a-z_]+)$"), lambda m: "music." + m.group(1)),
    (re.compile(r"^extras_who$"), lambda m: "cast.extras"),
    (re.compile(r"^extras_doing$"), lambda m: "cast.extras_doing"),
    (re.compile(r"^relation$"), lambda m: "cast.relations"),
    (re.compile(r"^formation$"), lambda m: "cast.formations"),
]


def category_of(field):
    for rx, f in FIELD_CATS:
        m = rx.match(field)
        if m:
            return f(m)
    return None


def resolve_alias(field, value, c, table=None):
    """A saved value that is no longer an option of `field` but is an earlier wording of one -> that option's words.
    Anything else is returned as it is. c: the compiled config the node uses."""
    if not isinstance(value, str) or not value:
        return value
    cat = category_of(field)
    if not cat:
        return value
    table = aliases() if table is None else table
    m = table.get(cat)
    if not m:
        return value
    cur = _get(c, cat)
    if SEP in value and "" not in m:
        g, item = value.split(SEP, 1)
        new = m.get(g, {}).get(item)
        lst = cur.get(g) if isinstance(cur, dict) else None
        if new is not None and not (lst and item in lst):
            return f"{g}{SEP}{new}"
        return value
    new = m.get("", {}).get(value)
    if new is not None and not (isinstance(cur, (list, dict)) and value in cur):
        return new
    return value


# ---------- what the editor fetches ----------
def index(root=OPTIONS):
    """The small index the editor reads first: each extra pack and its categories with their counts."""
    st = state(root)
    out = []
    for p in sorted(st["extras"].values(), key=lambda p: (p["order"], p["id"])):
        cats = {}
        for name, c in p["categories"].items():
            n = sum(len(live(v)) for v in c["groups"].values()) if c["grouped"] else len(live(c["options"]))
            cats[name] = n
        out.append({"id": p["id"], "title": p["title"], "description": p["description"], "default": p["default"],
                    "count": sum(cats.values()), "categories": cats})
    # earlier wordings, so the editor shows a saved workflow's reworded option under its current words, as the node runs it
    return {"format": FORMAT, "packs": out, "aliases": aliases(root)}


def category_payload(pack_id, name, root=OPTIONS):
    """One category of an extra pack as the editor reads it: [[words, weight, search key], ...] (per group when
    grouped). The search keys are the prebuilt index the picker's worker searches. None when there is no such thing."""
    st = state(root)
    p = st["extras"].get(pack_id)
    c = p and p["categories"].get(name)
    if not c:
        return None
    row = lambda o: [o["text"], int(o["w"]) if o["w"] == int(o["w"]) else o["w"], search_key(o)]
    out = {"format": FORMAT, "pack": pack_id, "category": name, "grouped": c["grouped"]}
    if c["grouped"]:
        out["groups"] = {g: [row(o) for o in live(opts)] for g, opts in c["groups"].items()}
    else:
        out["options"] = [row(o) for o in live(c["options"])]
    return out


def category_file(name):
    """The file name a category is written to and fetched from: "subjects.identity" -> "subjects.identity.json"."""
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name) + ".json"
