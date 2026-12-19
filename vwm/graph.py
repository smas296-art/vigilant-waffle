"""The option web: every option has traits; a pick adds its traits to the scene, and the scene ranks, hides and fills the
other lists. Offline and seeded: the same picks and seed always give the same prompt.

An option in web/graph.json:  {"t": "lit by neon signs", "tags": "night urban neon", "likes": "wet dark", "clash": "day"}
  tags   what it is; once picked (or filled), these join the scene
  likes  traits that make it fit better (each one in the scene adds a point)
  clash  traits it cannot stand: with any of them in the scene it is hidden; and once it is picked, options tagged with
         one of them are hidden
  w      how often the seed picks it, before fit (default 1)
"""
import json
import os
import random
import zlib

from .lexicon import traits_of

HERE = os.path.dirname(os.path.abspath(__file__))
GRAPH = os.path.join(os.path.dirname(HERE), "web", "graph.json")
AUTO, OFF, LOCKED = "auto", "off", "locked"
FILLS = ("full", "light", "none")  # how much the web fills: every auto field / only fields something links to / nothing


def _set(x):
    return set(x.split()) if isinstance(x, str) else set(x or ())


class Option:
    __slots__ = ("t", "tags", "likes", "clash", "w")

    def __init__(self, d):
        self.t = d["t"]
        self.tags, self.likes, self.clash = _set(d.get("tags")), _set(d.get("likes")), _set(d.get("clash"))
        self.w = float(d.get("w", 1))


class Graph:
    def __init__(self, data):
        self.order = list(data["order"])
        self.showcase_counts = data.get("showcase_counts", {})
        self.labels = dict(data.get("labels", {}))
        self.lists = {k: [Option(o) for o in v] for k, v in data["lists"].items()}
        self.by_text = {k: {o.t: o for o in v} for k, v in self.lists.items()}

    def texts(self, field):
        return [o.t for o in self.lists.get(field, [])]

    def option(self, field, text):
        """The option with this text, or one made from your own words (its traits from the lexicon)."""
        o = self.by_text.get(field, {}).get(text)
        return o or Option({"t": text, "tags": " ".join(sorted(traits_of(text)))})


_CACHE = {}


def load(path=GRAPH):
    m = os.path.getmtime(path)
    if _CACHE.get(path, (None,))[0] != m:
        with open(path, encoding="utf-8") as f:
            _CACHE[path] = (m, Graph(json.load(f)))
    return _CACHE[path][1]


class Scene:
    """The traits in play, and where each came from (for the why notes)."""

    def __init__(self):
        self.src = {}  # trait -> [what brought it in]
        self.forbid = {}  # trait -> [the pick that cannot stand it]

    def add(self, opt, who):
        for t in sorted(opt.tags):
            self.src.setdefault(t, []).append(who)
        for t in sorted(opt.clash):
            self.forbid.setdefault(t, []).append(who)

    def add_traits(self, traits, who):
        for t in sorted(traits):
            self.src.setdefault(t, []).append(who)

    def without(self, who):
        """The scene as it is for someone choosing `who` again: its own traits and clashes left out."""
        s = Scene()
        s.src = {t: [w for w in ws if w != who] for t, ws in self.src.items()}
        s.forbid = {t: [w for w in ws if w != who] for t, ws in self.forbid.items()}
        s.src = {t: ws for t, ws in s.src.items() if ws}
        s.forbid = {t: ws for t, ws in s.forbid.items() if ws}
        return s

    def clash_of(self, opt):
        """Why this option cannot be used here: '' when it can."""
        bad = sorted(opt.clash & set(self.src))
        if bad:
            return f"{bad[0]} ({', '.join(self.src[bad[0]])})"
        bad = sorted(opt.tags & set(self.forbid))
        if bad:
            return f"{', '.join(self.forbid[bad[0]])} rules out {bad[0]}"
        return ""

    def fit(self, opt):
        """-> (score, the traits that made it fit). A like in the scene is a point; a shared tag is half a point."""
        likes = sorted(opt.likes & set(self.src))
        shared = sorted((opt.tags & set(self.src)) - set(likes))
        return len(likes) + 0.5 * len(shared), likes + shared

    def because(self, traits):
        parts = []
        for t in traits[:3]:
            who = ", ".join(dict.fromkeys(self.src[t]))
            parts.append(f"{t} ({who})")
        return " + ".join(parts)


def parse_weights(text):
    """'neon=3, fog=0.5' -> [("neon", 3.0), ("fog", 0.5)]: an option whose text contains the word is weighted by it."""
    out = []
    for part in (text or "").replace("\n", ",").split(","):
        k, _, v = part.partition("=")
        k = k.strip().lower()
        try:
            out.append((k, float(v))) if k and v.strip() else None
        except ValueError:
            pass
    return out


def parse_ban(text):
    return [b.strip().lower() for b in (text or "").replace("\n", ",").split(",") if b.strip()]


def rank(graph, field, scene, weights=(), ban=()):
    """-> (fitting, hidden): fitting = [(option, score, weight, traits)] best first; hidden = [(option, why)]."""
    fitting, hidden = [], []
    for o in graph.lists.get(field, []):
        low = o.t.lower()
        if any(b in low for b in ban):
            hidden.append((o, "banned"))
            continue
        why = scene.clash_of(o)
        if why:
            hidden.append((o, why))
            continue
        w = o.w
        for k, m in weights:
            if k in low:
                w *= m
        if w <= 0:
            hidden.append((o, "weight 0"))
            continue
        s, tr = scene.fit(o)
        fitting.append((o, s, w, tr))
    fitting.sort(key=lambda x: -x[1])
    return fitting, hidden


def _choose(cands, rng):
    """Seeded pick, leaning hard toward the best fits: weight x (1 + score)^3."""
    ws = [w * (1 + s) ** 3 for _, s, w, _ in cands]
    total = sum(ws)
    r = rng.random() * total
    for c, x in zip(cands, ws):
        r -= x
        if r <= 0:
            return c
    return cands[-1]


class Resolved:
    def __init__(self):
        self.values, self.why, self.rules, self.state, self.scene = {}, {}, [], {}, None


# What a kind of subject, a reel or a pace brings to the scene before anything is picked.
# What Subject 1's kind brings to the scene. Each kind rules out subjects of the other kinds, so with the kind set to
# a vehicle the web picks a vehicle; a vehicle and a place are outdoors.
KIND_TRAITS = {"person": {"tags": "person", "clash": "animal vehicle object place"},
               "animal": {"tags": "animal", "clash": "person vehicle object place"},
               "vehicle": {"tags": "vehicle exterior", "clash": "interior person animal object place"},
               "object": {"tags": "object still", "clash": "person animal vehicle place"},
               "place": {"tags": "place exterior open", "clash": "interior person animal vehicle object"}}
# With no kind set, the web picks a person or an animal, as it always has; the other kinds are there to be asked for.
KIND_DEFAULT = ("by default S1 is a person or an animal, which", {"t": "", "clash": "vehicle object place"})


def resolve(graph, picks, fill="full", seed=0, weights="", ban="", extra=(), first=(), lead=()):
    """picks: {field: (state, text)} with state auto / off / locked. first: [(who, Option)] that join the scene before
    anything else (what kind of thing Subject 1 is, the reel, the pace). extra: [(who, your own words)] that join next
    (subjects, beats). Locked fields follow, in graph order; auto fields are then filled in graph order, each one
    joining the scene before the next is ranked. lead: fields filled before the others (the subject, when you said what
    kind of thing it is: the scene then follows the subject, not the other way round)."""
    weights, ban = parse_weights(weights), parse_ban(ban)
    scene, out = Scene(), Resolved()
    out.scene = scene
    for who, opt in first:
        scene.add(opt, who)
        out.rules.append((f"{who}: adds {', '.join(sorted(opt.tags))}" + (f"; rules out {', '.join(sorted(opt.clash))}" if opt.clash else ""))
                         if opt.tags else f"{who} rules out {', '.join(sorted(opt.clash))}")
    for who, text in extra:
        tr = traits_of(text)
        if tr:
            scene.add_traits(tr, who)
            out.rules.append(f"{who}: your words add {', '.join(sorted(tr))}")
    for f in graph.order:
        state, text = picks.get(f, (AUTO, ""))
        out.state[f] = state
        if state == LOCKED and text:
            o = graph.option(f, text)
            why = scene.clash_of(o)
            if why:
                out.rules.append(f"{f}: '{text}' is locked although it clashes with {why}; your pick wins")
            scene.add(o, f)
            out.values[f], out.why[f] = text, "locked"
        elif state == OFF or (state == LOCKED and not text):
            out.values[f], out.why[f] = "", "off"
    # Keep the opening take on the original pools. Any scene direction uses the full library.
    classic = (seed == 0 and fill == "full" and not weights and not ban and not lead
               and not scene.src and LOCKED not in out.state.values()
               and all(out.state.get(k) == OFF for k in ("framing", "move", "action")))
    for f in [f for f in lead if f in graph.order] + [f for f in graph.order if f not in lead]:
        if f in out.values:
            continue
        if fill == "none":
            out.values[f], out.why[f] = "", "not filled (fill: none)"
            continue
        fitting, hidden = rank(graph, f, scene, weights, ban)
        if classic and f in graph.showcase_counts:
            original = graph.lists[f][:graph.showcase_counts[f]]
            fitting = [c for c in fitting if c[0] in original] or fitting
        cands = [c for c in fitting if c[1] > 0] if fill == "light" else fitting
        for o, why in hidden[:4]:
            if why != "banned":
                out.rules.append(f"{f}: '{o.t}' hidden: {why}")
        if not cands:
            out.values[f], out.why[f] = "", "nothing fits" if fill == "full" else "nothing links to it (fill: light)"
            continue
        rng = random.Random(seed * 1_000_003 + zlib.crc32(f.encode()))
        o, s, _, tr = _choose(cands, rng)
        out.values[f] = o.t
        out.why[f] = ("fits " + scene.because(tr)) if tr else "seed pick (nothing links to it yet)"
        scene.add(o, f)
    return out


def ranks(graph, res, weights="", ban=""):
    """Every list as the scene ranks it now, each against the scene without its own pick:
    {field: {"fit": [[text, score, why]] best first, "hid": [[text, why]]}}."""
    weights, ban = parse_weights(weights), parse_ban(ban)
    out = {}
    for f in graph.order:
        scene = res.scene.without(f)
        fitting, hidden = rank(graph, f, scene, weights, ban)
        out[f] = {"fit": [[o.t, s, scene.because(tr) if tr else ""] for o, s, _, tr in fitting],
                  "hid": [[o.t, why] for o, why in hidden]}
    return out


def explain(graph, res):
    """The why output: one line per field, then the rules that fired."""
    lines = []
    for f in graph.order:
        v = res.values.get(f, "")
        lines.append(f"{graph.labels.get(f, f)}: {v or '-'}  [{res.why.get(f, '')}]")
    if res.rules:
        lines.append("")
        lines += ["- " + r for r in res.rules]
    return "\n".join(lines)
