"""The ComfyUI nodes. Small on purpose: one Prompt node, and Subject and Reference nodes you chain into it.

Every scene field has a list and a text box. The list: (auto) lets the web fill it, (off) writes nothing, an option
locks it. The text box, when filled, locks the field to your own words (they join the web through the lexicon).
"""
import random
import zlib

from . import beats as B
from . import check, graph as G, size as Z, write as W

AUTO_, OFF_ = "(auto)", "(off)"
MODES = ["t2va", "ref2va"]
SPEEDS = ["(default)", "slow", "fast"]
AMOUNTS = ["(default)", "small", "large"]
SOURCES = ["(none)"] + [f"Picture {i}" for i in range(1, 10)] + [f"Video {i}" for i in range(1, 4)]
ROLES = ([f"picture · {r}" for r in W.PIC_ROLES] + [f"video · {r}" for r in W.VIDEO_ROLES]
         + [f"audio · {r}" for r in W.AUDIO_ROLES])
MAX = {"picture": 9, "video": 3, "audio": 3}
OK = "No problems found."
CAT = "prompt/visual-word-magic"


def field_state(choice, text):
    text = (text or "").strip()
    if text:
        return G.LOCKED, text
    if choice in (None, "", AUTO_):
        return G.AUTO, ""
    if choice == OFF_:
        return G.OFF, ""
    return G.LOCKED, choice


def more_picks(graph, res, field, k, seed, used):
    """k more fitting options for a field (for a second ? beat, a second unnamed subject), none repeated."""
    out = []
    for i in range(k):
        fitting, _ = G.rank(graph, field, res.scene)
        cands = [c for c in fitting if c[0].t not in used] or fitting
        if not cands:
            out.append("")
            continue
        rng = random.Random(seed * 7919 + zlib.crc32(f"{field}{i}".encode()))
        o = G._choose(cands, rng)[0]
        used.add(o.t)
        out.append(o.t)
    return out


def build(*a, **kw):
    """-> (prompt, why, warnings, frames). See build_full."""
    r = build_full(*a, **kw)
    return r["prompt"], r["why"], r["warnings"], r["frames"]


def build_full(mode="t2va", length=243, seed=0, fill="full", fields=None, speed="", amount="", beats_text="",
               section_text="", weights="", ban="", subjects=None, refs=None, graph=None):
    """-> {prompt, why, warnings (text), notes (list), frames, values, why_of, states}. fields: {field: (choice, text)}."""
    graph = graph or G.load()
    notes = []
    frames = W.snap_frames(int(length))
    if frames != int(length):
        notes.append(f"H3 lengths are 17k+5 frames; {length} is written as {frames} ({W.seconds(frames)} s).")
    picks = {f: field_state(*(fields or {}).get(f, (AUTO_, ""))) for f in graph.order}
    subs = [dict(s) for s in (subjects or [])]
    beat_notes = []
    beats = B.parse(beats_text, beat_notes)
    notes += beat_notes
    extra = [(f"S{i}", " ".join(s.get(a, "") for a in ("noun",) + W.ATTRS)) for i, s in enumerate(subs, 1)]
    extra += [(f"beat {b.line}", " ".join((b.verb, b.obj, b.manner, b.text))) for b in beats if b.kind != "camera"]
    res = G.resolve(graph, picks, fill, seed, weights, ban, extra)
    v = dict(res.values)

    if not subs and (v.get("subject") or not beats):
        subs = [W.subject(noun=v.get("subject", ""))]
    blank = [s for s in subs if not s.get("noun")]
    if blank:
        used = {s["noun"] for s in subs if s.get("noun")}
        names = [v.get("subject", "")] if v.get("subject") and v["subject"] not in used else []
        used.update(names)
        names += more_picks(graph, res, "subject", len(blank) - len(names), seed, used)
        for s, nm in zip(blank, names):
            s["noun"] = nm
    subs = {i: W.subject(**dict(s, n=i)) for i, s in enumerate(subs, 1)}

    if not beats and subs and v.get("action"):
        beats = [B.Beat("act", "then", (1,), auto=True)]
    autos = [b for b in beats if b.auto]
    acts = ([v["action"]] if v.get("action") else []) + more_picks(graph, res, "action", max(0, len(autos) - 1), seed, {v.get("action")})
    for b, a in zip(autos, acts):
        b.text = a
        if not a:
            notes.append(f"Beat line {b.line}: the web has no action to fill '?' (action is off or nothing fits).")
    for b in beats:
        for n in b.who:
            if n not in subs:
                notes.append(f"Beat line {b.line} names S{n}, but there are only {len(subs)} subjects.")
    beats = [b for b in beats if all(n in subs for n in b.who) and (b.kind != "act" or b.text or b.verb)]

    for f in graph.order:
        check.free_text(f"{graph.labels.get(f, f)} text", (fields or {}).get(f, ("", ""))[1], notes)
    check.free_text("Beats", beats_text, notes)
    check.free_text("Section text", section_text, notes)
    for n, s in subs.items():
        for a in W.ATTRS:
            check.free_text(f"Subject {n} {a}", s[a], notes)

    refs = [dict(r) for r in (refs or [])]
    for kind, m in MAX.items():
        k = sum(1 for r in refs if r["kind"] == kind) + (sum(1 for r in refs if r.get("soundtrack")) if kind == "audio" else 0)
        if k > m:
            notes.append(f"{k} {kind} references: ComfyUI's H3 reference node takes at most {m}.")
    if mode == "ref2va":
        check.kept_words(subs, beats, section_text, notes)
        prompt = W.ref2va(v, subs, refs, beats, frames, speed, amount, section_text, notes)
    else:
        if refs or any(s["source"] for s in subs.values()):
            notes.append("References and subject sources are only written in ref2va; t2va leaves them out.")
        for s in subs.values():
            s["source"] = ""
        prompt = W.t2va(v, subs, beats, speed, amount, section_text, notes)
    if v.get("move") and any(b.kind == "camera" for b in beats):
        res.rules.insert(0, f"camera move: '{v['move']}' is not written; your camera beats move the camera")
    why = G.explain(graph, res)
    values, why_of = dict(res.values), dict(res.why)
    if subjects:  # the Subject nodes say who is in it; the subject field only names those left on (auto)
        values["subject"] = ", ".join(s["noun"] for s in subs.values() if s["noun"])
        why_of["subject"] = "from the Subject nodes" + (" (the web named the (auto) ones)" if blank else "")
    notes = list(dict.fromkeys(notes))
    warn = "\n".join("- " + n for n in notes) or OK
    return {"prompt": prompt, "why": why, "warnings": warn, "notes": notes, "frames": frames, "values": values,
            "why_of": why_of, "states": dict(res.state), "rules": list(res.rules)}


def _opt(d):
    return "" if d in (None, "(default)", "(none)") else d


class VWMPrompt:
    @classmethod
    def INPUT_TYPES(cls):
        g = G.load()
        req = {"mode": (MODES,), "length": ("INT", {"default": 243, "min": 22, "max": 3592, "step": 17}),
               "shape": (Z.SHAPES,),
               "megapixels": ("FLOAT", {"default": Z.MP_DEFAULT, "min": Z.MP_MIN, "max": Z.MP_MAX, "step": 0.05, "round": 0.01,
                                        "tooltip": "Size by pixel count: 0.4 is a quick draft (864x480 at 16:9), 0.98 the native 1344x768."}),
               "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFFFFFFFFFF, "control_after_generate": "fixed"}),
               "fill": (list(G.FILLS), {"tooltip": "How much the web fills the (auto) fields: all / only linked ones / none."})}
        for f in g.order:
            req[f] = ([AUTO_, OFF_] + g.texts(f),)
            req[f + "_text"] = ("STRING", {"default": "", "tooltip": f"Your own words for {g.labels.get(f, f)}: locks it."})
        req.update({"move_speed": (SPEEDS,), "move_amount": (AMOUNTS,),
                    "beats": ("STRING", {"multiline": True, "default": "", "tooltip": B.__doc__}),
                    "sections": ("STRING", {"multiline": True, "default": "",
                                            "tooltip": "+description: more words   =music: replace a section"}),
                    "weights": ("STRING", {"default": "", "tooltip": "neon=3, fog=0.5 : how often the seed picks options with these words"}),
                    "ban": ("STRING", {"default": "", "tooltip": "words, comma separated: options with them are never picked"})})
        return {"required": req, "optional": {"subjects": ("VWM_SUBJECTS",), "refs": ("VWM_REFS",)}}

    RETURN_TYPES = ("STRING", "STRING", "STRING", "INT", "INT", "INT")
    RETURN_NAMES = ("prompt", "why", "warnings", "length", "width", "height")
    FUNCTION = "run"
    CATEGORY = CAT

    def run(self, mode, length, seed, fill, move_speed, move_amount, beats, sections, weights, ban, subjects=None, refs=None,
            shape="16:9", megapixels=Z.MP_DEFAULT, **kw):
        r = prompt_result(dict(kw, mode=mode, length=length, seed=seed, fill=fill, move_speed=move_speed, move_amount=move_amount,
                               beats=beats, sections=sections, weights=weights, ban=ban, shape=shape, megapixels=megapixels),
                          subjects, refs)
        return r["prompt"], r["why"], r["warnings"], r["frames"], r["width"], r["height"]


def prompt_result(w, subjects=None, refs=None):
    """The Prompt node's whole result from its widget values w (the node's run, and the editor's live preview)."""
    g = G.load()
    fields = {f: (w.get(f, AUTO_), w.get(f + "_text", "")) for f in g.order}
    r = build_full(w.get("mode", "t2va"), w.get("length", 243), int(w.get("seed", 0)), w.get("fill", "full"), fields,
                   _opt(w.get("move_speed")), _opt(w.get("move_amount")), w.get("beats", ""), w.get("sections", ""),
                   w.get("weights", ""), w.get("ban", ""), subjects, refs, g)
    r["width"], r["height"] = Z.mp_size(w.get("shape", "16:9"), w.get("megapixels", Z.MP_DEFAULT))
    if r["width"] * r["height"] > Z.NATIVE * 1.05:
        r["notes"].append(f"{r['width']}x{r['height']} is above H3's native 1344x768 pixel count; it is slower and may not look better.")
        r["warnings"] = "\n".join("- " + n for n in r["notes"])
    return r


def preview(payload):
    """The live preview: {"prompt": the Prompt node's widget values, "subjects": [Subject widget values, in chain order],
    "refs": [Reference widget values]} -> the result, as JSON-ready data. Bad values come back as an error, not a crash."""
    subs = None
    for s in payload.get("subjects") or []:
        subs = VWMSubject().run(**_fill(VWMSubject, s), subjects=subs)[0]
    refs = None
    for r in payload.get("refs") or []:
        refs = VWMReference().run(**_fill(VWMReference, r), refs=refs)[0]
    r = prompt_result(_fill(VWMPrompt, payload.get("prompt") or {}), subs, refs)
    return {k: r[k] for k in ("prompt", "why", "warnings", "notes", "frames", "width", "height", "values", "why_of", "states")}


def subject_preview(payload):
    """The Subject panel's line: {"subject": its widget values, "n": its place in the chain} -> how it is written."""
    n = int(payload.get("n") or 1)
    raw = VWMSubject().run(**_fill(VWMSubject, payload.get("subject") or {}))[0][0]
    s = W.subject(**dict(raw, n=n))
    notes = [] if raw["noun"] else ["Who it is: the web picks on the H3 Prompt node; 'person' stands in here."]
    mk, ch = W.effective(s, notes)
    lab = f"<Subject {n}>"
    out = {"leads": W.leads(s), "marker": mk if s["source"] else "", "changes": ch, "notes": notes,
           "t2va": W.cap(W.words_phrase(s)) + (f", {s['position']} of the frame" if s["position"] else "") + ".",
           "ref2va": f"{lab} is {W.define(s, mk, ch)}."}
    if s["source"]:
        out["retention"] = f"{lab}: {mk} - " + W.explain(mk, lab, f"<{s['source']}>", ch)
    return out


def _fill(cls, vals):
    """A node's inputs from saved values, each missing or unknown one at its default."""
    out = {}
    for k, spec in cls.INPUT_TYPES()["required"].items():
        v = vals.get(k)
        if isinstance(spec[0], list):
            out[k] = v if v in spec[0] else spec[0][0]
        else:
            d = spec[1].get("default") if len(spec) > 1 else ""
            ok = isinstance(v, (int, float)) and not isinstance(v, bool) if isinstance(d, (int, float)) else isinstance(v, type(d))
            out[k] = v if ok else d
    return out


class VWMSubject:
    @classmethod
    def INPUT_TYPES(cls):
        g = G.load()
        req = {"noun": ([AUTO_] + g.texts("subject"),),
               "noun_text": ("STRING", {"default": "", "tooltip": "Your own noun: a lighthouse keeper, a paper crane..."}),
               "name": ("STRING", {"default": "", "tooltip": "A short name used after the first mention (optional)."}),
               "position": (list(W.POSITIONS),)}
        for a in W.ATTRS:
            req[a] = ("STRING", {"default": "", "tooltip": "With a picture or video kept: empty keeps it, words change it."})
        req.update({"source": (SOURCES,), "retention": (list(W.RETENTION),), "on_change": (list(W.ON_CHANGE),),
                    "where_in_ref": (list(W.POSITIONS),)})
        return {"required": req, "optional": {"subjects": ("VWM_SUBJECTS",)}}

    RETURN_TYPES = ("VWM_SUBJECTS",)
    RETURN_NAMES = ("subjects",)
    FUNCTION = "run"
    CATEGORY = CAT

    def run(self, noun, noun_text, name, position, source, retention, on_change, where_in_ref, subjects=None, **attrs):
        s = {"noun": noun_text.strip() or ("" if noun == AUTO_ else noun), "name": name, "position": position,
             "source": "" if source == "(none)" else source, "retention": retention, "on_change": on_change,
             "where_in_ref": where_in_ref}
        s.update({a: attrs.get(a, "") for a in W.ATTRS})
        return (list(subjects or []) + [s],)


class VWMReference:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"role": (ROLES,), "soundtrack": (["(none)"] + list(W.AUDIO_ROLES),),
                             "voice_of": (["(none)", "S1", "S2", "S3"],), "layer": (list(W.LAYERS),)},
                "optional": {"refs": ("VWM_REFS",)}}

    RETURN_TYPES = ("VWM_REFS",)
    RETURN_NAMES = ("refs",)
    FUNCTION = "run"
    CATEGORY = CAT

    def run(self, role, soundtrack, voice_of, layer, refs=None):
        kind, _, r = role.partition(" · ")
        ref = {"kind": kind, "role": r}
        if kind == "video" and soundtrack != "(none)":
            ref["soundtrack"] = soundtrack
        if kind == "audio":
            ref["voice_of"] = 0 if voice_of == "(none)" else int(voice_of[1:])
            ref["layer"] = layer
        return (list(refs or []) + [ref],)
