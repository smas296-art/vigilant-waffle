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


class Beat:
    __slots__ = ("kind", "joiner", "who", "verb", "obj", "manner", "target", "phase", "text", "auto", "line")

    def __init__(self, kind, joiner="then", who=(), verb="", obj="", manner="", target="", phase="", text="", auto=False, line=0):
        self.kind, self.joiner, self.who = kind, joiner, tuple(who)
        self.verb, self.obj, self.manner, self.target, self.phase = verb, obj, manner, target, phase
        self.text, self.auto, self.line = text, auto, line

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


def parse(text, notes=None):
    """Your beats text -> [Beat]. Lines that cannot be read are noted and skipped."""
    notes = notes if notes is not None else []
    out = []
    for n, raw in enumerate((text or "").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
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
