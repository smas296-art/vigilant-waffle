"""The ComfyUI nodes. Small on purpose: one Prompt node, and Subject and Reference nodes you chain into it.

Every scene field has a list and a text box. The list: (auto) lets the web fill it, (off) writes nothing, an option
locks it. The text box, when filled, locks the field to your own words (they join the web through the lexicon).
"""
import random
import re
import zlib

from . import beats as B
from . import check, graph as G, reels as R, size as Z, write as W
from .lexicon import KINDS, kind_of

AUTO_, OFF_ = "(auto)", "(off)"
MODES = ["t2va", "ref2va"]
SPEEDS = ["(default)", "slow", "fast"]
AMOUNTS = ["(default)", "small", "large"]
SOURCES = ["(none)"] + [f"Picture {i}" for i in range(1, 10)] + [f"Video {i}" for i in range(1, 4)]
ROLES = ([f"picture · {r}" for r in W.PIC_ROLES] + [f"video · {r}" for r in W.VIDEO_ROLES]
         + [f"audio · {r}" for r in W.AUDIO_ROLES])
MAX = {"picture": 9, "video": 3, "audio": 3}
OK = "No problems found."
SEC_MIN, SEC_MAX, SEC_DEFAULT = 1.0, 15.0, 10.0
REELS = list(R.REELS) + [R.OFF]
KIND_LIST = [AUTO_] + list(KINDS)
PACE_LIST = [AUTO_] + list(R.PACES)
# The beats default before reels were planned: a showcase of a person in five shots. A workflow saved with it still
# holds this text; left exactly as it was, it counts as "no beats of your own", so the reel is planned for it too.
SHOWCASE = """shot: full shot of S1, arc shot, slow
S1 stands at ease, in full view from top to bottom, and turns slowly toward the camera
. the light slides across S1 as the turn goes on, so the whole silhouette, every colour and every surface shows in turn
cut: close-up of S1, push in, slow, small
S1 looks straight into the lens, holds the look for a moment, then glances away
. the frame stays close and steady, sharp enough to read each small feature exactly as it is
cut: extreme close-up of S1's finest details, pan right, slow, small
. the view glides over textures, edges and markings one after another, each crisp and in focus, with the background soft behind them
cut: low-angle shot of S1, tilt up, slow
S1 holds still, poised, as the view rises from the ground to the very top
. seen from below, S1 fills the frame and stands out clearly against the setting
cut: medium shot of S1, pull out, slow
S1 walks toward the camera, slows down and stops
. the setting opens up around S1 as the frame widens, and S1 stays the clear centre of the picture until the end"""
# With no Subject node in full reference: Subject 1 is whoever Picture 1 shows, kept whole.
MAIN = "main subject"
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
               section_text="", weights="", ban="", subjects=None, refs=None, graph=None, reel=R.OFF, kind="", pace=""):
    """-> {prompt, why, warnings (text), notes (list), frames, values, why_of, states, ...}. fields: {field: (choice,
    text)}. length: frames. reel: a planned reel (vwm/reels.py), used when there are no beats of your own. kind: what
    Subject 1 is ("" reads it from the noun). pace: calm / steady / brisk ("" takes it from the scene)."""
    graph = graph or G.load()
    notes = []
    frames = W.snap_frames(int(length))
    if frames != int(length):
        notes.append(f"H3 lengths are 17k+5 frames; {length} is written as {frames} ({W.seconds(frames)} s).")
    picks = {f: field_state(*(fields or {}).get(f, (AUTO_, ""))) for f in graph.order}
    subs = [dict(s) for s in (subjects or [])]
    refs = [dict(r) for r in (refs or [])]
    main = mode == "ref2va" and not subs  # no Subject node: Subject 1 is who Picture 1 shows, kept whole
    if main:
        st, own_noun = picks["subject"]
        subs = [W.subject(noun=own_noun if st == G.LOCKED else MAIN, source="Picture 1")]
        picks["subject"] = (G.OFF, "")
    if mode == "ref2va" and not any(r["kind"] == "picture" for r in refs):
        # no picture Reference node: the pictures the subjects name are taken to be pictures of them
        named = [int(m.group(1)) for m in (re.match(r"Picture (\d+)$", s.get("source") or "") for s in subs) if m]
        refs[0:0] = [{"kind": "picture", "role": W.PIC_ROLES[0]} for _ in range(min(max(named, default=0), 4))]
    own = beats_text if (beats_text or "").strip() and beats_text.strip() != SHOWCASE.strip() else ""
    if not own and (beats_text or "").strip() and reel == "trailer":
        reel = "showcase"  # a pre-planner workflow with the literal legacy reel
    planned = not own and reel in R.REELS

    def kind_from(noun):
        tags = graph.by_text.get("subject", {}).get(noun)
        return next((k for k in KINDS if tags and k in tags.tags), "") or kind_of(noun)

    # what joins the scene before any pick: the kind of thing Subject 1 is, the reel and a pace you set
    known = subs[0].get("noun", "") if subs else (picks["subject"][1] if picks["subject"][0] == G.LOCKED else "")
    kind = kind if kind in KINDS else ""
    early = kind or kind_from(known)
    first = []
    if early:
        first.append((f"S1: {early}", G.Option(dict(G.KIND_TRAITS[early], t=early))))
    elif picks["subject"][0] == G.AUTO or any(not s.get("noun") for s in subs):
        first.append((G.KIND_DEFAULT[0], G.Option(G.KIND_DEFAULT[1])))
    if planned and R.REELS[reel][1]:
        first.append(("the reel", G.Option({"t": reel, "tags": R.REELS[reel][1]})))
    if pace in ("calm", "brisk"):
        first.append(("the pace", G.Option({"t": pace, "tags": "calm" if pace == "calm" else "kinetic"})))

    beat_notes = []
    beats = [] if planned else B.parse(own, beat_notes)
    extra = [(f"S{i}", " ".join(s.get(a, "") for a in ("noun",) + W.ATTRS)) for i, s in enumerate(subs, 1)]
    raw = own.splitlines()  # a line the planner wrote (a reel you took over) says nothing about what you want
    extra += [(f"beat {b.line}", " ".join((b.verb, b.obj, b.manner, b.text))) for b in beats
              if b.kind not in ("camera", "cut") and not (0 < b.line <= len(raw) and R.is_planned(raw[b.line - 1]))]
    # a field the beats already settle is not written, so the web does not pick it either
    unused = {}
    if planned:
        unused = {"framing": "the reel frames each shot", "move": "the reel moves the camera in each shot",
                  "action": "the reel says what happens"}
    else:
        first_cut, first_beats = B.shots(beats)[0]
        if first_cut is not None and first_cut.text:
            unused["framing"] = "Shot 1 sets its own framing (in the beats)"
        if first_cut is not None and first_cut.verb:
            unused["move"] = "Shot 1 sets its own camera move (in the beats)"
        elif any(b.kind == "camera" for b in first_beats):
            unused["move"] = "your camera beats move the camera"
        if any(b.kind != "cut" for b in beats) and not any(b.auto and b.kind == "act" for b in beats):
            unused["action"] = "your beats say what happens (write S1 ? for a beat the web fills)"
        elif early in ("vehicle", "object", "place"):
            unused["action"] = f"the listed actions are for people and animals: type what the {early} does"
    for f in unused:
        if picks[f][0] == G.AUTO:
            picks[f] = (G.OFF, "")
    # Do not restyle an unknown character or layer random effects over the trailer's own cues.
    # Apply the same policy to a plan materialised as beats by Studio or Take Lab: it still holds planner lines.
    # Beats a person wrote carry no cues of the trailer's, so they keep their style and ambience.
    quiet = {}
    written = bool(own) and any(R.is_planned(ln) for ln in own.splitlines())
    if mode == "ref2va" and reel == "trailer" and (planned or written):
        for field, reason in (("style", "follow Picture 1"), ("ambience", "use shot sounds")):
            if picks[field][0] == G.AUTO:
                picks[field] = (G.OFF, "")
                quiet[field] = reason
    res = G.resolve(graph, picks, fill, seed, weights, ban, extra, first, ("subject",) if kind else ())
    res.why.update(quiet)
    v = dict(res.values)
    for f, reason in unused.items():
        if v.get(f):
            res.rules.insert(0, f"{graph.labels.get(f, f)}: '{v[f]}' is not written; {reason}")
            if f != "move" or planned:
                v[f] = ""

    if not subs and (v.get("subject") or not beats):
        subs = [W.subject(noun=v.get("subject", "") or (kind if kind != "person" else ""))]  # nothing fits: the kind's own word
    for s in subs:  # kept from a picture or a video and not named: whoever it shows
        if not s.get("noun") and mode == "ref2va" and W.leads(W.subject(**s)):
            s["noun"] = MAIN
    blank = [s for s in subs if not s.get("noun")]
    if blank:
        used = {s["noun"] for s in subs if s.get("noun")}
        names = [v.get("subject", "")] if v.get("subject") and v["subject"] not in used else []
        used.update(names)
        names += more_picks(graph, res, "subject", len(blank) - len(names), seed, used)
        for s, nm in zip(blank, names):
            s["noun"] = nm
    subs = {i: W.subject(**dict(s, n=i)) for i, s in enumerate(subs, 1)}

    # the kind and the pace as the plan uses them, and where each came from
    noun1 = subs[1]["noun"] if subs else ""
    if kind:
        kind_why = "you said so"
    elif kind_from(noun1):
        kind, kind_why = kind_from(noun1), f"read from '{noun1}'"
    else:
        kind, kind_why = "person", "assumed: say what Subject 1 is and the reel is worded for it"
    if pace in R.PACES:
        pace_why = "you set it"
    else:
        pace, pace_why = R.pace_of(res.scene)
    plan_text, shot_why = "", []
    if planned:
        held = mode == "ref2va" and bool(subs) and W.leads(subs[1]) and "posture" in subs[1]["hold"]
        plan_text, shot_why = R.plan(reel, kind, pace, frames / W.FPS, seed, res.scene, graph, held=held)
        beats = B.parse(plan_text, beat_notes)
    notes += beat_notes

    if not beats and subs and v.get("action"):
        beats = [B.Beat("act", "then", (1,), auto=True)]
    autos = [b for b in beats if b.auto and b.kind == "act"]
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
    # a cut with ? (or nothing after it): the web picks its framing and its move, none of them twice in a row
    shots = B.shots(beats)
    used_f, used_m = {v.get("framing")}, {v.get("move")}
    for i, (c, _) in enumerate(shots):
        if c is None:
            continue
        if c.auto and i and fill != "none":
            if not c.text:
                c.text = more_picks(graph, res, "framing", 1, seed + i, used_f)[0]
            if not c.verb:
                c.verb = more_picks(graph, res, "move", 1, seed + i, used_m)[0]
        elif c.auto and not i:  # the first shot's ? is the scene's own framing and move
            c.text, c.verb = c.text or v.get("framing", ""), c.verb or ""
        used_f, used_m = {c.text}, {c.verb}

    for f in graph.order:
        check.free_text(f"{graph.labels.get(f, f)} text", (fields or {}).get(f, ("", ""))[1], notes)
    check.free_text("Beats", own, notes)
    check.free_text("Section text", section_text, notes)
    for n, s in subs.items():
        for a in W.ATTRS:
            check.free_text(f"Subject {n} {a}", s[a], notes)
        check.free_text(f"Subject {n} hold words", s["hold_words"], notes)
        if (s["hold"] or s["hold_words"]) and not (mode == "ref2va" and W.leads(s)):
            notes.append(f"Subject {n}: hold is only written for a subject kept from a picture or a video "
                         "(fully or partially preserved, in ref2va).")

    for k, m in MAX.items():
        have = sum(1 for r in refs if r["kind"] == k) + (sum(1 for r in refs if r.get("soundtrack")) if k == "audio" else 0)
        if have > m:
            notes.append(f"{have} {k} references: ComfyUI's H3 reference node takes at most {m}.")
    if mode == "ref2va":
        check.kept_words(subs, beats, section_text, notes)
        prompt = W.ref2va(v, subs, refs, beats, frames, speed, amount, section_text, notes)
    else:
        if refs or any(s["source"] for s in subs.values()):
            notes.append("References and subject sources are only written in ref2va; t2va leaves them out.")
        for s in subs.values():
            s["source"] = ""
        prompt = W.t2va(v, subs, beats, speed, amount, section_text, notes, frames)
    why = G.explain(graph, res)
    if planned:
        art = "an" if kind[0] in "aeiou" else "a"
        why = "\n".join([f"subject 1: {art} {kind}  [{kind_why}]", f"pace: {pace}  [{pace_why}]",
                         f"reel: {reel}, {len(shots)} shot{'' if len(shots) == 1 else 's'}"] + ["  " + x for x in shot_why]) + "\n\n" + why
    values, why_of = dict(res.values), dict(res.why)
    if subjects:  # the Subject nodes say who is in it; the subject field only names those left on (auto)
        values["subject"] = ", ".join(s["noun"] for s in subs.values() if s["noun"])
        why_of["subject"] = "from the Subject nodes" + (" (the web named the (auto) ones)" if blank else "")
    elif main:
        values["subject"] = subs[1]["noun"]
        why_of["subject"] = "whoever <Picture 1> shows, kept whole (add a Subject node to change them)"
    for f, reason in unused.items():
        why_of[f] = "not written: " + reason
    notes = list(dict.fromkeys(notes))
    warn = "\n".join("- " + n for n in notes) or OK
    return {"prompt": prompt, "why": why, "warnings": warn, "notes": notes, "frames": frames, "values": values,
            "why_of": why_of, "states": dict(res.state), "rules": list(res.rules), "shots": len(shots), "unused": unused,
            "subjects": [{"n": n, "noun": s["noun"], "source": s["source"]} for n, s in subs.items()],
            "kind": kind, "kind_why": kind_why, "pace": pace, "pace_why": pace_why, "reel": reel if planned else "",
            "planned": planned, "plan": plan_text, "shot_why": shot_why, "shot_times": W.cut_times(shots, frames, []),
            "shot_cuts": [{"framing": (c.text if c else "") or (v.get("framing", "") if not i else ""),
                           "move": (c.verb if c else "") or (v.get("move", "") if not i and not unused.get("move") else "")}
                          for i, (c, _) in enumerate(shots)],
            "backdrop": backdrop(res.scene), "ranks": G.ranks(graph, res, weights, ban)}


def _opt(d):
    return "" if d in (None, "(default)", "(none)", AUTO_) else d


class VWMPrompt:
    @classmethod
    def INPUT_TYPES(cls):
        g = G.load()
        req = {"mode": (MODES, {"default": "ref2va"}),
               "seconds": ("FLOAT", {"default": SEC_DEFAULT, "min": SEC_MIN, "max": SEC_MAX, "step": 0.5, "round": 0.1,
                                     "tooltip": "How long the clip runs. H3 lengths are 17k+5 frames at 24 fps, so 10 s is "
                                                "243 frames (10.1 s); the length output gives the frames."}),
               "aspect_ratio": (Z.RATIOS, {"tooltip": "The clip's shape, named as ComfyUI's Resolution Selector names them."}),
               "megapixels": ("FLOAT", {"default": Z.MP_DEFAULT, "min": Z.MP_MIN, "max": Z.MP_MAX, "step": Z.MP_STEP, "round": 0.1,
                                        "tooltip": "Size by pixel count, in tenths: 0.4 is a quick draft (864x480 at 16:9), "
                                                   "1.0 the native 1344x768."}),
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
                    "ban": ("STRING", {"default": "", "tooltip": "words, comma separated: options with them are never picked"}),
                    # new inputs go last, so a workflow saved before them keeps every value in its place
                    "reel": (REELS, {"default": "trailer", "tooltip": "The clip planned for you when beats is empty: "
                                     + "; ".join(f"{k}: {t}" for k, t in R.REEL_TIPS.items()) + "."}),
                    "subject_kind": (KIND_LIST, {"tooltip": "What Subject 1 is, so a planned reel has it do what it can do. "
                                                            "(auto) reads it from the subject's words."}),
                    "pace": (PACE_LIST, {"tooltip": "How fast a planned reel cuts: calm has fewer, longer shots; brisk "
                                                    "more, shorter ones. (auto) takes it from the scene."})})
        return {"required": req, "optional": {"subjects": ("VWM_SUBJECTS",), "refs": ("VWM_REFS",)}}

    RETURN_TYPES = ("STRING", "STRING", "STRING", "INT", "INT", "INT")
    RETURN_NAMES = ("prompt", "why", "warnings", "length", "width", "height")
    FUNCTION = "run"
    CATEGORY = CAT

    def run(self, mode, seed, fill, move_speed, move_amount, beats, sections, weights, ban, subjects=None, refs=None,
            seconds=SEC_DEFAULT, aspect_ratio=Z.RATIOS[0], megapixels=Z.MP_DEFAULT, reel="trailer", subject_kind=AUTO_,
            pace=AUTO_, **kw):
        r = prompt_result(dict(kw, mode=mode, seconds=seconds, seed=seed, fill=fill, move_speed=move_speed,
                               move_amount=move_amount, beats=beats, sections=sections, weights=weights, ban=ban,
                               aspect_ratio=aspect_ratio, megapixels=megapixels, reel=reel, subject_kind=subject_kind,
                               pace=pace), subjects, refs)
        return r["prompt"], r["why"], r["warnings"], r["frames"], r["width"], r["height"]


def backdrop(scene):
    """What the storyboard draws behind Subject 1, read from the scene's traits: the sky (day, dawn, dusk, night), the
    land (open, water, urban, interior) and the air (clear, rain, snow, fog). A sketch of the setting, not of the render."""
    has = lambda t, who=None: t in scene.src and (who is None or who in scene.src[t])
    sky = next((t for t in ("night", "dusk", "dawn") if has(t)), "day")
    land = next((t for t in ("interior", "water", "urban") if has(t, "place")), "open")
    air = "snow" if has("white", "weather") else "rain" if has("wet", "weather") else "fog" if has("fog", "weather") else "clear"
    return {"sky": sky, "land": land, "air": air}


def prompt_result(w, subjects=None, refs=None):
    """The Prompt node's whole result from its widget values w (the node's run, and the editor's live preview)."""
    g = G.load()
    fields = {f: (w.get(f, AUTO_), w.get(f + "_text", "")) for f in g.order}
    extra = []
    try:
        secs = float(w.get("seconds", SEC_DEFAULT))
    except (TypeError, ValueError):
        secs = SEC_DEFAULT
    if not SEC_MIN <= secs <= SEC_MAX:  # a linked value can be anything
        extra.append(f"seconds is {secs:g}; it is kept between {SEC_MIN:g} and {SEC_MAX:g}.")
        secs = min(SEC_MAX, max(SEC_MIN, secs))
    mp = w.get("megapixels", Z.MP_DEFAULT)
    if isinstance(mp, (int, float)) and not Z.MP_MIN <= mp <= Z.MP_MAX:
        extra.append(f"megapixels is {mp:g}; it is kept between {Z.MP_MIN:g} and {Z.MP_MAX:g}.")
    r = build_full(w.get("mode", "ref2va"), W.frames_of(secs), int(w.get("seed", 0)), w.get("fill", "full"), fields,
                   _opt(w.get("move_speed")), _opt(w.get("move_amount")), w.get("beats", ""), w.get("sections", ""),
                   w.get("weights", ""), w.get("ban", ""), subjects, refs, g, w.get("reel", "trailer"),
                   _opt(w.get("subject_kind")), _opt(w.get("pace")))
    r["width"], r["height"] = Z.mp_size(w.get("aspect_ratio", Z.RATIOS[0]), mp)
    r["seconds"] = float(W.seconds(r["frames"]))
    r["shot_texts"] = B.shot_texts(r["plan"] if r["planned"] else w.get("beats", ""))
    if extra:
        r["notes"] += extra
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
    out = {k: r[k] for k in ("prompt", "why", "warnings", "notes", "frames", "seconds", "width", "height", "values", "why_of",
                             "states", "shots", "shot_texts", "subjects", "unused", "kind", "kind_why", "pace", "pace_why",
                             "reel", "planned", "plan", "shot_why", "shot_times", "shot_cuts", "backdrop", "ranks")}
    out["reel_tips"] = R.REEL_TIPS
    return out


def subject_preview(payload):
    """The Subject panel's line: {"subject": its widget values, "n": its place in the chain} -> how it is written."""
    n = int(payload.get("n") or 1)
    raw = VWMSubject().run(**_fill(VWMSubject, payload.get("subject") or {}))[0][0]
    s = W.subject(**dict(raw, n=n))
    notes = []
    if not s["noun"] and W.leads(s):
        s["noun"] = MAIN  # as the Prompt node writes someone kept from a reference and not named
    elif not s["noun"]:
        notes.append("Who it is: the web picks on the H3 Prompt node; 'person' stands in here.")
    mk, ch = W.effective(s, notes)
    lab = f"<Subject {n}>"
    out = {"leads": W.leads(s), "marker": mk if s["source"] else "", "changes": ch, "notes": notes,
           "t2va": W.cap(W.words_phrase(s)) + (f", {s['position']} of the frame" if s["position"] else "") + ".",
           "ref2va": f"{lab} is {W.define(s, mk, ch)}."}
    if s["source"]:
        out["retention"] = f"{lab}: {mk} - " + W.explain(mk, lab, f"<{s['source']}>", ch, s["hold"] if W.leads(s) else "")
    return out


def _fill(cls, vals):
    """A node's inputs from saved values, each missing or unknown one at its default."""
    out = {}
    for k, spec in cls.INPUT_TYPES()["required"].items():
        v = vals.get(k)
        if isinstance(spec[0], list):
            out[k] = v if v in spec[0] else (spec[1].get("default", spec[0][0]) if len(spec) > 1 else spec[0][0])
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
                    "where_in_ref": (list(W.POSITIONS),),
                    "hold": (list(W.HOLD), {"tooltip": "With a picture or video kept: say in the definition that the build, "
                                                       "the posture or both stay exactly as shown. For unusual bodies and "
                                                       "poses, which H3 otherwise pulls toward ordinary ones."}),
                    "hold_words": ("STRING", {"default": "", "tooltip": "What the reference shows, in your words, added to "
                                                                        "the definition: a very long neck, bent low. It is "
                                                                        "written as it stays, and changes nothing."})})
        return {"required": req, "optional": {"subjects": ("VWM_SUBJECTS",)}}

    RETURN_TYPES = ("VWM_SUBJECTS",)
    RETURN_NAMES = ("subjects",)
    FUNCTION = "run"
    CATEGORY = CAT

    def run(self, noun, noun_text, name, position, source, retention, on_change, where_in_ref, subjects=None,
            hold="(none)", hold_words="", **attrs):
        s = {"noun": noun_text.strip() or ("" if noun == AUTO_ else noun), "name": name, "position": position,
             "source": "" if source == "(none)" else source, "retention": retention, "on_change": on_change,
             "where_in_ref": where_in_ref, "hold": hold, "hold_words": hold_words}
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
