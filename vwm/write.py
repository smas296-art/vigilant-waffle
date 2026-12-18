"""Resolved picks -> the H3 prompt, in MiniMax's own layouts (see NOTES.md for the source of each rule).

t2va:   integrated_multimodal_description / overall_soundscape / non_diegetic_music, "label: text", blank line between.
ref2va: subject_definitions / summary / retention_analysis / detailed_description / overall_soundscape /
        non_diegetic_music, each label on its own line, its lines under it, a blank line between sections.
"""
import re

from . import beats as B

FPS = 24
ATTRS = ("body", "outfit", "hair", "face", "marks", "colours", "props", "voice")  # what a subject's look is made of
ATTR_NAMES = {"body": "build", "face": "face", "hair": "hair", "outfit": "outfit", "marks": "marks", "colours": "colours",
              "props": "props", "voice": "voice"}
RETENTION = ("fully_preserved", "partially_preserved", "attribute_transfer", "weak_reference")
ON_CHANGE = ("write changes (partial)", "drop changes (full)",
             "changes + full (experimental)")
# What a subject must hold from its reference beyond its look: H3 tends to pull an unusual build or posture back toward
# an ordinary one unless the definition says to keep it (the owner's finding; see docs/H3_FACTS.md).
HOLD = ("(none)", "build", "posture", "build and posture")
HOLD_DEF = {"build": "with the exact build and proportions shown there", "posture": "in the exact posture shown there",
            "build and posture": "with the exact build, proportions and posture shown there"}
HOLD_KEEP = {"build": "its build and proportions", "posture": "its posture",
             "build and posture": "its build, its proportions and its posture"}
POSITIONS = ("(none)", "on the left", "on the right", "in the center", "in the foreground", "in the background")
REF_LOOSE = {"attribute_transfer": "taking selected attributes from {src}", "weak_reference": "loosely based on {src}"}
FOLLOW_REF = " Where the words and {src} differ, follow {src}."
PIC_ROLES = ("subject definition", "style reference", "reference sheet")
VIDEO_ROLES = ("structure reference", "editing source", "continuation source")
AUDIO_ROLES = ("reference", "weak_reference", "fully_copy", "partially_copy")
COPY_ROLES = ("fully_copy", "partially_copy")
LAYERS = ("(not stated)", "ambience and sound effects", "music score")
REF_VIDEO = {  # role -> (definition, retention note, marker)
    "editing source": ("the source video for the target video edit", "source video", "partially_preserved"),
    "continuation source": ("the source video that the target video continues from", "continuation source", "partially_preserved"),
    "structure reference": ("the reference for the target video's camera movement, cuts and rhythm", "cut and pacing structure", "weak_reference"),
}
REF_AUDIO = {
    "fully_copy": "the audio track reused as the target video's complete audio",
    "partially_copy": "an audio track partly reused in the target video",
    "reference": "the reference for the target audio's style and rhythm",
    "weak_reference": "a loose reference for the target audio",
}
AUDIO_LINES = {
    "fully_copy": "{a} is reused 1:1 as the target video's complete final audio track.",
    "partially_copy": "parts of {a} are reused within the target audio track.",
    "reference": "{a} guides the style and rhythm of the target audio.",
    "weak_reference": "{a} is only a loose reference for the target audio.",
}
AUDIO_SUMMARY = {"fully_copy": "{a} is reused as the complete audio track.", "partially_copy": "{a} is partly reused.",
                 "reference": "{a} guides the audio style.", "weak_reference": "{a} is a loose audio reference."}
VOICE_REF = {
    "reference": ("{a} is the voice-timbre reference for {s}.",
                  "{a}: reference - its vocal timbre guides the dialogue delivery of {s} without copying the original signal.",
                  "{a} is the voice-timbre reference for {s}."),
    "weak_reference": ("{a} is a loose voice reference for {s}.",
                       "{a}: weak_reference - its voice is only a loose reference for the dialogue delivery of {s}.",
                       "{a} is a loose voice reference for {s}."),
}
LAYER_LINES = {
    ("ambience and sound effects", True): "The copied ambience layer from {a} continues throughout the target video.",
    ("ambience and sound effects", False): "The ambience and sound effects follow the texture of {a}.",
    ("music score", True): "{a} is directly reused as the complete audience-only score.",
    ("music score", False): "The score follows the style of {a}.",
}
TASKS = ["video editing", "video continuation", "keyframe completion", "reference generation", "audio reuse", "audio reference"]
T2VA = ("integrated_multimodal_description", "overall_soundscape", "non_diegetic_music")
REF2VA = ("subject_definitions", "summary", "retention_analysis", "detailed_description", "overall_soundscape", "non_diegetic_music")
SECTION_ALIASES = {"description": ("integrated_multimodal_description", "detailed_description"), "soundscape": ("overall_soundscape",),
                   "music": ("non_diegetic_music",), "definitions": ("subject_definitions",), "summary": ("summary",),
                   "retention": ("retention_analysis",)}
STYLE_IN_RE = re.compile(r"in ", re.I)
STYLE_ART_RE = re.compile(r"(?:a|an|the|some) ", re.I)
STYLE_WORD_RE = re.compile(r"(?:^| )(?:look|style)$", re.I)
COMMA = "\x00"  # after a first mention that has commas in it: becomes ", " before more words, nothing before a stop


def cap(s):
    return s[:1].upper() + s[1:]


def art(x):
    return ("an " if x[:1].lower() in "aeiou" else "a ") + x


def snap_frames(n):
    """H3 lengths are 17k+5 frames (24 fps); the nearest one, at least 22."""
    return max(22, 17 * round((n - 5) / 17) + 5)


def frames_of(secs):
    """Seconds -> the nearest H3 length (17k+5 frames at 24 fps): 5 -> 124, 10 -> 243, 15 -> 362."""
    return snap_frames(round(float(secs) * FPS))


def seconds(frames):
    return f"{frames / FPS:.1f}"


def subject(**kw):
    """A subject with every field present (what the Subject node gives)."""
    s = {"noun": "", "name": "", "position": "", "where_in_ref": "", "source": "", "retention": "fully_preserved",
         "on_change": ON_CHANGE[0], "hold": "", "hold_words": ""}
    s.update({a: "" for a in ATTRS})
    s.update({k: (v.strip() if isinstance(v, str) else v) for k, v in kw.items()})
    if s["position"] == "(none)":
        s["position"] = ""
    if s["where_in_ref"] == "(none)":
        s["where_in_ref"] = ""
    if s["hold"] not in HOLD_DEF:
        s["hold"] = ""
    return s


def hold_clause(s):
    """What the definition adds for a subject that must hold its build or posture: the clause, then your own words for
    what the reference shows ('a very long neck, bent low')."""
    return ": ".join(x for x in (HOLD_DEF.get(s.get("hold", ""), ""), s.get("hold_words", "").strip(" .,;:")) if x)


def _with(x, lead, keep=()):
    """Your phrase with its lead word added unless it already starts with one: hair 'short grey hair' -> 'with short grey hair'."""
    return x if not lead or x.lower().startswith(keep) else f"{lead} {x}"


def attr_phrase(a, x):
    if a == "outfit":
        return _with(x, "in", ("in ", "wearing ", "dressed ", "with "))
    if a == "props":
        return x if x.split(" ")[0].lower().endswith("ing") else "holding " + x
    if a == "colours":
        return _with(x, "dressed in", ("dressed ", "in ", "with "))
    if a in ("hair", "face", "marks", "voice"):
        return _with(x, "with", ("with ", "has ", "in ", "wearing "))
    return x


def words_phrase(s, article="a", skip=()):
    """A subject in words: 'a tall woman in a red coat, with short grey hair, holding a cup'."""
    noun = s["noun"] or "person"
    body = s["body"] if "body" not in skip else ""
    head = f"{body} {noun}" if body else noun
    head = art(head) if article == "a" else f"the {head}"
    parts = [attr_phrase(a, s[a]) for a in ATTRS if a not in ("body",) + tuple(skip) and s[a]]
    if parts and parts[0].startswith("in "):
        head, parts = head + " " + parts[0], parts[1:]
    return ", ".join([head] + parts)


def leads(s):
    """Their look comes from a picture or a video kept fully or partly: the reference leads and kept parts are not written."""
    return s["source"].startswith(("Picture", "Video")) and s["retention"] in ("fully_preserved", "partially_preserved")


def changes(s):
    """The look parts set on a subject whose reference leads: each is written as a change."""
    return [a for a in ATTRS if s[a]] if leads(s) else []


def effective(s, notes):
    """-> (marker, the changes written). Applies on_change to a fully_preserved subject with changes set."""
    ch, mk = changes(s), s["retention"]
    if mk not in RETENTION:
        mk = "fully_preserved"
    if not ch or mk != "fully_preserved":
        return mk, ch
    how = s["on_change"]
    names = B.listing([ATTR_NAMES[a] for a in ch])
    if how == ON_CHANGE[1]:
        notes.append(f"Subject {s['n']} is fully_preserved from <{s['source']}>, so their {names} change is not written. "
                     "Set 'on change' to partially_preserved to write it.")
        return mk, []
    if how == ON_CHANGE[0]:
        verb = "changes" if len(ch) == 1 and not ATTR_NAMES[ch[0]].endswith("s") else "change"
        notes.append(f"Subject {s['n']}: their {names} {verb}, so fully_preserved is written as partially_preserved.")
        return "partially_preserved", ch
    return mk, ch


class Names:
    """What each subject is called: in full the first time, short after."""

    def __init__(self, subs, ref, marks):
        self.subs, self.ref, self.marks, self.seen = subs, ref, marks, set()
        self.short = short_names(subs)

    def __call__(self, n):
        s = self.subs.get(n)
        if not s:
            return f"S{n}"
        first = n not in self.seen
        self.seen.add(n)
        pos = f"{s['position']} of the frame" if s["position"] else ""
        if self.ref:
            label = f"<Subject {s['label']}>"
            if not first:
                return label
            if leads(s):
                return label + (f", {pos}{COMMA}" if pos else "")
            return f"{label}, {words_phrase(s, 'the')}" + (f", {pos}" if pos else "") + COMMA
        if not first:
            return self.short[n]
        full = words_phrase(s) if not s["name"] else f"{s['name']}, {words_phrase(s)}"
        full += (f", {pos}" if pos else "")
        return full + (COMMA if "," in full else "")


    def framed(self, n):
        """Who a framing names ("a close-up of ..."): their label in full reference, where the definitions already say
        who they are; in words, the same as any mention."""
        if self.ref and n in self.subs:
            return f"<Subject {self.subs[n]['label']}>"
        return self(n)


def short_names(subs):
    """'the woman'; with two women: their name, else the first detail that tells them apart."""
    out = {}
    for n, s in subs.items():
        if s["name"]:
            out[n] = s["name"]
            continue
        noun = s["noun"] or "person"
        same = [m for m, t in subs.items() if m != n and (t["noun"] or "person") == noun]
        if not same:
            out[n] = f"the {noun}"
            continue
        for a in ("position", "outfit", "hair", "body"):
            if s[a] and all(subs[m][a] != s[a] for m in same):
                out[n] = f"the {noun} " + (s[a] if a in ("position", "outfit") else attr_phrase(a, s[a])) if a != "body" else f"the {s[a]} {noun}"
                break
        else:
            out[n] = f"the {['first', 'second', 'third'][n - 1]} {noun}" if n <= 3 else f"the {noun}"
    return out


def tidy(text):
    return re.sub(r"\x00(?=[ ,]?[a-z<(])", ",", text).replace(",,", ",").replace(f"{COMMA}", "").replace(" ,", ",")


def setting_line(v):
    where = ", ".join(x for x in (v.get("place"), v.get("time"), v.get("weather"), v.get("mood"), v.get("light")) if x)
    frame = ", ".join(x for x in (v.get("framing"), v.get("lens")) if x)
    if frame and where:
        return f"{cap(frame)}: {where}."
    return cap(frame or where) + "." if (frame or where) else ""


def camera_line(move, speed, amount, beats):
    """The camera sentence of a shot; none when its beats move the camera."""
    if any(b.kind == "camera" for b in beats):
        return ""
    m = (move or "").lower()
    if m not in B.MOTIONS:
        return f"The camera {move}." if move else ""
    adv = {"slow": "slowly", "fast": "quickly"}.get(speed, speed if speed in ("slowly", "quickly") else "")
    amt = {"small": "by a small amount", "large": "by a large amount"}.get(amount, amount if amount.startswith("by ") else "")
    return " ".join(x for x in ("The camera", adv, B.MOTIONS[m], amt) if x) + "."


def mmss(t):
    """A cut time as the guides write it: 00:05.000."""
    m, sec = divmod(t, 60)
    return f"{int(m):02d}:{sec:06.3f}"


def cut_times(shots, frames, notes):
    """When each shot begins, in seconds: the time on its cut line, else an even share of the clip, to a tenth."""
    n, dur = len(shots), frames / FPS
    even = [round(dur * i / n, 1) for i in range(n)]
    if shots[0][0] is not None and shots[0][0].at:
        notes.append(f"Beat line {shots[0][0].line}: the first shot starts at 0; its time is left out.")
    times = [0.0] + [c.at if c.at is not None else even[i] for i, (c, _) in enumerate(shots) if i]
    if any(b <= a for a, b in zip(times, times[1:])) or times[-1] >= dur:
        if any(c.at is not None for c, _ in shots[1:]):
            notes.append(f"The cut times must rise and stay under the clip's {dur:.1f} s; the cuts are spread evenly instead.")
        times = even
    for i, (a, b) in enumerate(zip(times, times[1:] + [dur]), 1):
        if n > 1 and b - a < 1:
            notes.append(f"Shot {i} lasts under 1 second.")
    return times


def style_opening(style, labels):
    """The line before [Shot 1] in ref2va: the clip's style in words, then the style pictures' labels."""
    t = ""
    if style and STYLE_IN_RE.match(style):
        t = f"The target video is {style}."
    elif style:
        t = "The target video uses " + (style if STYLE_ART_RE.match(style) else art(style)) + ("" if STYLE_WORD_RE.search(style) else " style") + "."
    if labels:
        t += (" It follows" if t else "The target video follows") + f" the visual style of {B.listing(labels)}."
    return t


def shot_texts(v, shots, subs, names, speed, amount, ref, frames, notes):
    """Each shot as its line: [Shot 1] with the style and the setting, then what happens and the camera; a later shot
    opens with its cut time and what the camera cuts to."""
    times = cut_times(shots, frames, notes)
    anywhere = people(b for _, bs in shots for b in bs) | people(c for c, _ in shots if c)
    out = []
    for i, (cut, beats) in enumerate(shots, 1):
        framing = B.with_s(cut.text, names.framed) if cut and cut.text else ""
        parts = []
        if i == 1:
            if not ref and v.get("style"):
                parts.append(cap(v["style"]) + ".")
            parts.append(setting_line(dict(v, framing=framing or v.get("framing"))))
            move, sp, am = (cut.verb, cut.manner, cut.obj) if cut and cut.verb else (v.get("move"), speed, amount)
        else:
            head = f"At {mmss(times[i - 1])}, {B.TRANSITIONS.get(cut.target, B.CUT)} " + (framing if framing[:2].lower() in ("a ", "an") or framing[:4].lower() == "the " else art(framing or "new view"))
            parts.append(head + (f": {cut.extra}." if cut.extra else "."))
            move, sp, am = cut.verb, cut.manner, cut.obj
        if i == 1 and cut and cut.extra:
            parts.append(cap(cut.extra) + ".")
        parts.append(B.sentences(beats, names))
        if i == 1:
            for n in subs:
                if n not in names.seen and n not in anywhere:
                    parts.append(cap(names(n)) + " is present in the scene.")
        parts.append(camera_line(move, sp, am, beats))
        out.append(tidy(f"[Shot {i}] " + " ".join(p for p in parts if p)))
    return out


def people(beats):
    """The subjects a run of beats names: who acts, and S1-S3 inside the words (a cut's framing included)."""
    out = set()
    for b in beats:
        out |= set(b.who) | {int(m) for m in B.S_TOKEN.findall(" ".join((b.text, b.obj, b.target, b.extra)))}
    return out


def sound_lines(v, beats_sound=()):
    amb = cap(v["ambience"]) + "." if v.get("ambience") else ""
    mus = cap(v["music"]) + "." if v.get("music") else ""
    return amb, mus


def apply_sections(sections, text, notes):
    """'+soundscape: A door creaks.' adds to a section; '=music: Only a cello.' replaces it."""
    for n, raw in enumerate((text or "").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        op = line[0] if line[0] in "+=" else "+"
        body = line[1:] if line[0] in "+=" else line
        key, colon, words = body.partition(":")
        targets = [k for k in SECTION_ALIASES.get(key.strip().lower(), (key.strip().lower(),)) if k in sections]
        if not colon or not targets:
            notes.append(f"Section line {n}: start it with +description:, +soundscape:, +music: (or =... to replace); "
                         f"in full reference also definitions, summary, retention.")
            continue
        for k in targets:
            words = words.strip()
            if op == "=":
                sections[k] = [words] if words else ["N/A"]
            elif words:
                cur = [x for x in sections[k] if x != "N/A"]
                if k in ("subject_definitions", "retention_analysis"):
                    sections[k] = cur + [words]
                else:
                    sections[k] = [((cur[-1] + " ") if cur else "") + words] if len(cur) <= 1 else cur[:-1] + [cur[-1] + " " + words]
    return sections


def t2va(v, subs, beats, speed="", amount="", section_text="", notes=None, frames=243):
    notes = notes if notes is not None else []
    names = Names(subs, False, {})
    amb, mus = sound_lines(v)
    shots = B.shots(beats)
    secs = {"integrated_multimodal_description": [" ".join(shot_texts(v, shots, subs, names, speed, amount, False, frames, notes))],
            "overall_soundscape": [amb or "N/A"], "non_diegetic_music": [mus or "N/A"]}
    secs = apply_sections(secs, section_text, notes)
    return "\n\n".join(f"{k}: {' '.join(secs[k])}" for k in T2VA)


def ref_numbers(refs):
    """Each reference with its label, numbered the way ComfyUI's MiniMax H3 Reference to Video node numbers its sockets:
    pictures 1..9, videos 1..3, then audio: each video's soundtrack first, in video order, then the audio files."""
    pics = [r for r in refs if r["kind"] == "picture"]
    vids = [r for r in refs if r["kind"] == "video"]
    auds = [r for r in refs if r["kind"] == "audio"]
    for i, r in enumerate(pics, 1):
        r["label"] = f"Picture {i}"
    for i, r in enumerate(vids, 1):
        r["label"] = f"Video {i}"
    a = 0
    for r in vids:
        if r.get("soundtrack"):
            a += 1
            r["audio_label"] = f"Audio {a}"
    for r in auds:
        a += 1
        r["label"] = f"Audio {a}"
    return pics, vids, auds


def define(s, mk, ch, sheet=False):
    """What <Subject N> is (after "is", without the stop): who they are in their reference and what changes, or the
    person in words with what a loose reference gives them, or the person in words."""
    src = s["source"]
    where = (f"across the panels of <{src}>" if sheet else
             f"{s['where_in_ref']} of <{src}>" if s["where_in_ref"] else f"in <{src}>")
    if leads(s):
        d = f"the {s['noun'] or 'person'} {where}"
        d += ", " + hold_clause(s) if hold_clause(s) else ""
        return d + (", now " + ", ".join(attr_phrase(a, s[a]) for a in ch) if ch else "")
    if src:
        return words_phrase(s) + ", " + REF_LOOSE.get(mk, "loosely based on {src}").format(src=f"<{src}>")
    return words_phrase(s)


def ref2va(v, subs, refs, beats, frames, speed="", amount="", section_text="", notes=None):
    notes = notes if notes is not None else []
    pics, vids, auds = ref_numbers(refs)
    by_label = {r["label"]: r for r in refs}
    for n, s in subs.items():
        s["label"] = n
    nxt = len(subs) + 1
    defs, ret, said, styles, found = [], [], [], [], {}
    shots = B.shots(beats)
    where = [people(bs) | people([c] if c else []) for c, bs in shots]  # who each shot names
    in_shot = set().union(*where)
    for n, s in subs.items():
        lab, src = f"<Subject {n}>", s["source"]
        r = by_label.get(src)
        if src and not r:
            notes.append(f"Subject {n} takes their look from <{src}>, but no reference is <{src}>. Add a Reference node for it.")
        mk, ch = effective(s, notes)
        defs.append(f"{lab} is {define(s, mk, ch, bool(r and r.get('role') == 'reference sheet'))}.")
        if src:
            here = [f"[Shot {i}]" for i, who in enumerate(where, 1) if n in who]
            note = "appears in " + ", ".join(here) if here else "not in any shot"
            ret.append(f"{lab} ({note}): {mk} - " + explain(mk, lab, f"<{src}>", ch, s["hold"] if leads(s) else ""))
            found.setdefault("reference generation", True)
    for r in pics:
        if r["role"] == "style reference":
            lab = f"<Subject {nxt}>"
            nxt += 1
            styles.append(lab)
            defs.append(f"{lab} is the visual style shown in <{r['label']}>.")
            ret.append(f"{lab} (visual style): attribute_transfer - the visual style of <{r['label']}> is applied to the target video.")
            said.append(f"{lab} sets the visual style.")
            found.setdefault("reference generation", True)
        elif not any(s["source"] == r["label"] for s in subs.values()):
            notes.append(f"<{r['label']}> is a {r['role']} but no subject takes their look from it.")
    audio = []
    for r in vids:
        is_a, note, mk = REF_VIDEO[r["role"]]
        defs.append(f"<{r['label']}> is {is_a}.")
        ret.append(f"<{r['label']}> ({note}): {mk} - serves as the {r['role']} for the target video.")
        said.append({"continuation source": f"It continues from the end of <{r['label']}>.",
                     "structure reference": f"<{r['label']}> guides the camera movement and pacing."}.get(r["role"], ""))
        found.setdefault({"editing source": "video editing", "continuation source": "video continuation"}.get(r["role"], "reference generation"), True)
        st = r.get("soundtrack")
        if st:
            a = f"<{r['audio_label']}>"
            audio.append((f"{a} is the synchronized audio track of <{r['label']}> and is "
                          f"{'reused in' if st in COPY_ROLES else 'referenced for'} the target video.",
                          f"{a}: {st} - " + AUDIO_LINES[st].format(a=f"{a} (the soundtrack of <{r['label']}>)"),
                          AUDIO_SUMMARY[st].format(a=a)))
            found.setdefault("audio reuse" if st in COPY_ROLES else "audio reference", True)
    snd_extra, mus_extra = [], []
    for r in auds:
        a, role, who = f"<{r['label']}>", r["role"], r.get("voice_of", 0)
        found.setdefault("audio reuse" if role in COPY_ROLES else "audio reference", True)
        if who and role in VOICE_REF and who in subs:
            audio.append(tuple(x.format(a=a, s=f"<Subject {who}>") for x in VOICE_REF[role]))
            continue
        if who:
            notes.append(f"{a} is set as the voice of S{who}, " + ("but only reference and weak_reference can be a voice."
                         if who in subs else "who is not a subject.") + " It is written as a plain audio reference.")
        audio.append((f"{a} is {REF_AUDIO[role]}.", f"{a}: {role} - " + AUDIO_LINES[role].format(a=a), AUDIO_SUMMARY[role].format(a=a)))
        layer = r.get("layer", "")
        if layer in LAYERS[1:]:
            (snd_extra if layer == LAYERS[1] else mus_extra).append(LAYER_LINES[layer, role in COPY_ROLES].format(a=a))
    defs += [d for d, _, _ in audio]
    ret += [x for _, x, _ in audio]
    said += [x for _, _, x in audio]
    tasks = [t for t in TASKS if t in found] or ["reference generation"]
    edited = [f"<{r['label']}>" for r in vids if r["role"] == "editing source"]
    shown = [f"<Subject {n}>" for n in subs if n in in_shot or not any(b.kind != "cut" for b in beats)]
    place = ", ".join(x for x in (v.get("place"), v.get("time")) if x)
    summ = " ".join([f"[{' + '.join(tasks)}]"] + ([f"The target video is an edited version of {B.listing(edited)}."] if edited else [])
                    + [f"The target video shows {B.listing(shown) or 'the scene'}" + (f" {place}" if place else "") + ".",
                       f"It runs {seconds(frames)} seconds " + ("as a single shot." if len(shots) == 1 else f"across {len(shots)} shots.")] + [x for x in said if x])
    names = Names(subs, True, {})
    desc = [x for x in [style_opening(v.get("style", ""), styles)] + shot_texts(v, shots, subs, names, speed, amount, True, frames, notes) if x]
    amb, mus = sound_lines(v)
    amb = " ".join(x for x in [amb] + snd_extra if x)
    mus = " ".join(x for x in [mus] + mus_extra if x)
    secs = {"subject_definitions": defs or ["N/A"], "summary": [summ], "retention_analysis": ret or ["N/A"],
            "detailed_description": desc, "overall_soundscape": [amb or "N/A"], "non_diegetic_music": [mus or "N/A"]}
    secs = apply_sections(secs, section_text, notes)
    words = len(" ".join(secs["detailed_description"]).split())
    if words < 120:
        notes.append(f"detailed_description is {words} words, which leaves H3 little to go on (a planned reel runs "
                     "150 to 400). Add beats or +description: lines for more.")
    return "\n\n".join(k + ":\n" + "\n".join(secs[k]) for k in REF2VA)


def explain(mk, lab, src, ch=(), hold=""):
    """The retention line after the marker. ch: the look parts that change (written in the definition). hold: what the
    subject must hold beyond its look (HOLD)."""
    what = B.listing([ATTR_NAMES[a] for a in ch])
    verb = "changes" if len(ch) == 1 and not ATTR_NAMES[ch[0]].endswith("s") else "change"
    held = f" {lab} holds {HOLD_KEEP[hold]} as {src} shows them, in every shot." if hold in HOLD_KEEP else ""
    held = held.replace("shows them", "shows it") if hold == "posture" else held
    if mk == "fully_preserved":
        if ch:
            return f"{lab} keeps the look defined by {src} exactly as it appears, except its {what}, which {verb} as described." + held
        return f"{lab} keeps the look defined by {src} exactly as it appears." + held + FOLLOW_REF.format(src=src)
    if mk == "partially_preserved":
        if ch:
            return (f"{lab} keeps its identity and key features from {src}; only its {what} {verb}, as described. "
                    f"Everything else follows {src}.") + held
        return f"{lab} keeps its identity and key features from {src}, while other details may change." + held + FOLLOW_REF.format(src=src)
    if mk == "attribute_transfer":
        return f"selected attributes from {src} are transferred onto {lab}."
    return f"{src} is only a loose reference for {lab}."
