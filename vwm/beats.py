"""The sequence: an ordered list of beats, one per line, written in this exact order.

A line is one beat. Two ways to write it:

  free:   then S1 opens the door slowly          (joiner, who, then your words as they are)
          while S2 watches from the doorway
          as camera: push in, slow, small        (a camera beat: a move from the official list, speed, amount)
          sound: a kettle starts to whistle      (a sound beat: its own sentence)
          S1 ?                                    (? = the web picks a fitting action for S1)
  exact:  then | S1 | opens | the door | slowly | toward S2 | starts
          joiner | who | verb | object | manner | target | phase   (leave any part empty)

Joiners: then, while, as, until, and, "." (a new sentence). A line with none joins with "then"; the first beat starts the
sentence. who: S1, S2, S3, or several (S1,S2), or camera, or sound. S1-S3 inside your words become the subjects' names.
phase: starts / keeps / stops / finishes ("starts to open", "keeps opening"). Lines starting with # are skipped.

Shots: a line starting with cut begins a new shot; shot: on the first line sets the first shot's framing and camera.

          shot: full shot of S1, arc shot, slow       (framing, an official camera move, its speed and amount)
          cut: close-up of S1, push in, slow, small    (the cut falls at an even share of the clip)
          cut 6.5: wide shot, fade                     (a cut at 6.5 seconds; fade, cross-dissolve or wipe instead of a cut)
          cut: ?                                       (? = the web picks the framing and the move; so does cut alone)
"""
import re

from .lexicon import PHASES, phased

JOINERS = {"then": ", then ", "while": ", while ", "as": " as ", "until": " until ", "and": " and ", ".": None}
WHO_RE = re.compile(r"S([1-9])(?:\s*,\s*S([1-9]))*$", re.I)
S_TOKEN = re.compile(r"\bS([1-9])\b")
PREPS = ("to ", "at ", "toward", "towards", "into ", "onto ", "past ", "through ", "from ", "across ", "around ", "away ")
SPEEDS = {"slow": "slowly", "slowly": "slowly", "fast": "quickly", "quick": "quickly", "quickly": "quickly"}
AMPS = {"small": "by a small amount", "large": "by a large amount", "big": "by a large amount"}
# the official motion vocabulary (MiniMax's guide), each with its sentence verb
MOTIONS = {
    "static shot": "holds a static shot", "push in": "pushes in", "pull out": "pulls out", "zoom in": "zooms in",
    "zoom out": "zooms out", "pan left": "pans left", "pan right": "pans right", "truck left": "trucks left",
    "truck right": "trucks right", "tilt up": "tilts up", "tilt down": "tilts down", "pedestal up": "pedestals up",
    "pedestal down": "pedestals down", "arc shot": "moves in an arc around the subject", "tracking shot": "tracks the subject",
    "pov": "shows a POV view", "shake slightly": "shakes slightly", "shake strongly": "shakes strongly",
    "roll clockwise": "rolls clockwise", "roll counterclockwise": "rolls counterclockwise",
}


# how a shot after the first begins (the base guide, 4.2): a hard cut unless the cut line names another transition
TRANSITIONS = {"cross-dissolve": "the shot cross-dissolves to", "dissolve": "the shot cross-dissolves to",
               "fade": "the shot fades to", "wipe": "the shot wipes to"}
CUT = "the camera cuts to"
CUT_RE = re.compile(r"(cut|shot)\b\s*(?:at\s*)?(\d+(?:\.\d+)?)?\s*s?\s*(?::(.*))?$", re.I)


class Beat:
    """One beat. A cut (kind "cut") begins a shot: text is its framing, verb its camera move (a MOTIONS key), manner and
    obj the move's speed and amount, target the transition, extra the words after the framing, at the cut time."""
    __slots__ = ("kind", "joiner", "who", "verb", "obj", "manner", "target", "phase", "text", "auto", "line", "at", "extra")

    def __init__(self, kind, joiner="then", who=(), verb="", obj="", manner="", target="", phase="", text="", auto=False,
                 line=0, at=None, extra=""):
        self.kind, self.joiner, self.who = kind, joiner, tuple(who)
        self.verb, self.obj, self.manner, self.target, self.phase = verb, obj, manner, target, phase
        self.text, self.auto, self.line, self.at, self.extra = text, auto, line, at, extra

    def __repr__(self):
        return f"Beat({self.kind}, {self.joiner}, {self.who}, {self.verb or self.text!r})"


def parse_who(s):
    m = WHO_RE.match(s.replace(" ", ""))
    if not m:
        return None
    return tuple(int(x) for x in re.findall(r"[1-9]", s))


def camera_words(s):
    """'push in, slow, small' -> (verb, speed adverb, amount) or None when no official move is named."""
    low = s.lower()
    move = next((m for m in sorted(MOTIONS, key=len, reverse=True) if m in low), None)
    if not move:
        return None
    speed = next((v for k, v in SPEEDS.items() if re.search(rf"\b{k}\b", low)), "")
    amp = next((v for k, v in AMPS.items() if re.search(rf"\b{k}\b", low)), "")
    return MOTIONS[move], speed, amp


def cut_spec(spec):
    """'close-up of S1, push in, slow, small, fade' -> the parts of a cut: framing, move, speed, amount, transition,
    the words left over, and whether a ? asks the web to fill what is missing."""
    out = {"framing": "", "move": "", "speed": "", "amount": "", "trans": "", "extra": [], "auto": not spec.strip()}
    for part in (p.strip() for p in spec.split(",")):
        low = part.lower()
        if not part:
            continue
        if low == "?":
            out["auto"] = True
        elif low in TRANSITIONS:
            out["trans"] = low
        elif low in SPEEDS:
            out["speed"] = SPEEDS[low]
        elif low in AMPS:
            out["amount"] = AMPS[low]
        elif low in MOTIONS and not out["move"]:
            out["move"] = low
        elif not out["framing"]:
            out["framing"] = part
        else:
            out["extra"].append(part)
    return out


def cut_line(line):
    """A cut or shot line -> (kind word, seconds or None, its spec parts), else None."""
    m = CUT_RE.match(line)
    if not m or "|" in line:
        return None
    return m.group(1).lower(), (float(m.group(2)) if m.group(2) else None), cut_spec(m.group(3) or "")


def parse(text, notes=None):
    """Your beats text -> [Beat]. Lines that cannot be read are noted and skipped."""
    notes = notes if notes is not None else []
    out = []
    for n, raw in enumerate((text or "").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        cut = cut_line(line)
        if cut:
            _, at, c = cut
            out.append(Beat("cut", text=c["framing"], verb=c["move"], manner=c["speed"], obj=c["amount"], target=c["trans"],
                            auto=c["auto"], line=n, at=at, extra=", ".join(c["extra"])))
            continue
        if "|" in line:
            parts = [p.strip() for p in line.split("|")] + [""] * 7
            j, who, verb, obj, manner, target, phase = parts[:7]
            j = (j or "then").lower()
            if j not in JOINERS:
                notes.append(f"Beat line {n}: '{j}' is not a joiner (then, while, as, until, and, .); 'then' is used.")
                j = "then"
            if phase and phase.lower() not in PHASES:
                notes.append(f"Beat line {n}: phase '{phase}' is not one of starts, keeps, stops, finishes; it is left out.")
                phase = ""
            low = who.lower()
            if low == "camera":
                cw = camera_words(" ".join((verb, manner, obj)))
                if not cw:
                    notes.append(f"Beat line {n}: '{verb}' is not an official camera move; the line is skipped.")
                    continue
                out.append(Beat("camera", j, verb=cw[0], manner=cw[1], obj=cw[2], line=n))
            elif low == "sound":
                out.append(Beat("sound", j, text=" ".join(x for x in (verb, obj, manner) if x), line=n))
            else:
                ids = parse_who(who) if who else ()
                if ids is None:
                    notes.append(f"Beat line {n}: who must be S1-S3, camera or sound, not '{who}'; the line is skipped.")
                    continue
                out.append(Beat("act", j, ids, verb, obj, manner, target, phase.lower(), auto=(verb == "?"), line=n))
            continue
        j = "then"
        first, _, rest = line.partition(" ")
        if first.lower() in JOINERS:
            j, line = first.lower(), rest.strip()
        head, colon, body = line.partition(":")
        if colon and head.strip().lower() == "camera":
            cw = camera_words(body)
            if not cw:
                notes.append(f"Beat line {n}: no official camera move in '{body.strip()}'; the line is skipped.")
                continue
            out.append(Beat("camera", j, verb=cw[0], manner=cw[1], obj=cw[2], line=n))
            continue
        if colon and head.strip().lower() == "sound":
            out.append(Beat("sound", j, text=body.strip(), line=n))
            continue
        first, _, rest = line.partition(" ")
        ids = parse_who(first)
        if ids:
            rest = rest.strip()
            out.append(Beat("act", j, ids, auto=(rest == "?"), text="" if rest == "?" else rest, line=n))
        else:
            out.append(Beat("free", j, text=line, line=n))
    return out


def shots(beats):
    """The beats as shots: [(the cut that begins it or None, its beats)]. A cut before anything happens is the first
    shot's own (as shot: is); every later cut begins a new shot."""
    out = [(None, [])]
    for b in beats:
        if b.kind != "cut":
            out[-1][1].append(b)
        elif out[-1][0] is None and not out[-1][1] and len(out) == 1:
            out[-1] = (b, [])
        else:
            out.append((b, []))
    return out


def shot_texts(text):
    """The beats text as the editor shows it: one entry per shot, with its cut line read and its other lines as typed."""
    out = [{"cut": None, "lines": []}]
    for raw in (text or "").splitlines():
        cut = cut_line(raw.strip())
        if not cut:
            out[-1]["lines"].append(raw)
            continue
        c = dict(cut[2], at=cut[1], extra=", ".join(cut[2]["extra"]))
        c["speed"] = {"slowly": "slow", "quickly": "fast"}.get(c["speed"], "")
        c["amount"] = {"by a small amount": "small", "by a large amount": "large"}.get(c["amount"], "")
        if out[-1]["cut"] is None and not any(x.strip() and not x.strip().startswith("#") for x in out[-1]["lines"]) and len(out) == 1:
            out[-1]["cut"] = c
        else:
            out.append({"cut": c, "lines": []})
    return out


def with_s(text, name):
    """S1-S3 inside your words -> the subjects' names (name(n) is called once per mention, so first mentions are full)."""
    return S_TOKEN.sub(lambda m: name(int(m.group(1))), text)


def clause(b, name, drop_who=False):
    """One beat as words, without the joiner. name(n): what subject n is called at this point. drop_who: the same
    people as the beat before, joined by then/and: "walks forward, then sits down"."""
    if b.kind == "camera":
        return " ".join(x for x in ("the camera", b.manner, b.verb, b.obj) if x)
    if b.kind == "sound" or b.kind == "free":
        return with_s(b.text, name)
    if not (b.text or b.verb) or b.verb == "?":  # a ? beat the node has not filled
        return ""
    who = "" if drop_who else listing([name(i) for i in b.who])
    if b.text:  # free words after who
        return " ".join(x for x in (who, with_s(b.text, name)) if x)
    verb = b.verb
    if len(b.who) > 1:
        verb = plural(verb)
    if b.phase:
        verb = phased(verb, b.phase) if len(b.who) == 1 else plural(phased(verb, b.phase))
    target = b.target
    if target:
        target = with_s(target, name)
        if not target.lower().startswith(PREPS):
            target = "toward " + target
    return " ".join(x for x in (who, verb, with_s(b.obj, name), b.manner, target) if x)


def plural(verb):
    """Several people: opens -> open, watches -> watch, starts to open -> start to open."""
    from .lexicon import base_form
    first, sp, rest = verb.partition(" ")
    return base_form(first) + sp + rest


def listing(items):
    items = [x for x in items if x]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def cap(s):
    return s[:1].upper() + s[1:]


def sentences(beats, name):
    """The beats as sentences, in order. A sound beat is always a sentence of its own."""
    out, cur, prev = [], "", None
    for b in beats:
        same = (b.kind == "act" and prev is not None and prev.kind == "act" and prev.who == b.who and b.who
                and b.joiner in ("then", "and") and cur != "")
        prev = b
        c = clause(b, name, same).rstrip(" .")
        if not c:
            continue
        glue = JOINERS.get(b.joiner)
        if b.kind == "sound" or not cur or glue is None:
            if cur:
                out.append(cap(cur) + ".")
            if b.kind == "sound":
                out.append(cap(c) + ".")
                cur = ""
            else:
                cur = c
        else:
            cur += glue + c
    if cur:
        out.append(cap(cur) + ".")
    return " ".join(out)
