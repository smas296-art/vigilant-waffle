import json, math, os, random, re
from decimal import Decimal, ROUND_HALF_UP

try:  # inside the package (ComfyUI, tests/_load.py), or on its own
    from . import h3_packs as packs_mod
except ImportError:
    import h3_packs as packs_mod

DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(DIR, "prompt_options.json")

MODES = ["t2va", "i2va", "fl2va", "l2va", "ref2va"]
CUSTOM_LEN = "custom (snaps to 17k+5)"
LENGTHS = {"124 (~5.17s)": 124, "243 (~10.13s)": 243, "362 (~15.08s)": 362, "481 (~20.04s)": 481, CUSTOM_LEN: None}
FPS = 24
# 1344x768 is the documented native size; the others are my picks at a similar pixel count, all multiples of 32.
ASPECTS = {"16:9 · 1344×768 (native)": (1344, 768), "9:16 · 768×1344": (768, 1344), "1:1 · 1024×1024": (1024, 1024),
           "4:3 · 1152×864": (1152, 864), "3:4 · 864×1152": (864, 1152), "21:9 · 1536×640": (1536, 640), "custom": None}
SEP = " · "
MOTIONS = {
    "(none)": "", "static shot": "holds a static shot", "push in": "pushes in", "pull out": "pulls out",
    "zoom in": "zooms in", "zoom out": "zooms out", "pan left": "pans left", "pan right": "pans right",
    "truck left": "trucks left", "truck right": "trucks right", "tilt up": "tilts up", "tilt down": "tilts down",
    "pedestal up": "pedestals up", "pedestal down": "pedestals down", "arc shot": "moves in an arc around the subject",
    "tracking shot": "tracks the subject", "POV": "shows a POV view", "shake slightly": "shakes slightly",
    "shake strongly": "shakes strongly", "roll clockwise": "rolls clockwise", "roll counterclockwise": "rolls counterclockwise",
}
AMPS = ["(default)", "small", "large"]
SPEEDS = ["(default)", "slow", "fast"]
SPEAKERS = ["(none)", "S1", "S2", "S3", "S1,S2"]
# --- several people in one clip (docs/superpowers/specs/2026-12-13-multi-subject-design.md) ---
POSITIONS = ["(none)", "on the left", "on the right", "in the center", "in the foreground", "in the background"]
TARGETS = ["(auto)", "Subject 1", "Subject 2", "Subject 3"]  # who "the other subject" is; one per subject slot
FRAME_PICS = {"i2va": [1], "l2va": [1], "fl2va": [1, 2]}  # the pictures an image mode has
# --- reference handling: mirrors ComfyUI's MiniMaxH3ReferenceToVideo (v0.47.0) ---
# Autogrow TemplatePrefix(max=9/3/3/3) names its sockets f"{prefix}{i}" for i in range(max), so:
# ref_image_0..8 -> <Picture 1..9>; ref_video_0..2 -> <Video 1..3>; a video's soundtrack (ref_video_audio_k)
# takes the next <Audio j> before standalone audio (ref_audio_0..2) continues the count.
MAX_PICS, MAX_VIDEOS, MAX_AUDIOS = 9, 3, 3
PICS = ["(none)"] + [f"Picture {n}" for n in range(1, MAX_PICS + 1)]
PIC_ROLES = ["(unused)", "frame anchor", "subject definition", "style reference", "reference sheet (multi-panel)"]
RETENTION = ["fully_preserved", "partially_preserved", "attribute_transfer", "weak_reference"]
AUDIO_ROLES = ["(unused)", "fully_copy", "partially_copy", "reference", "weak_reference"]
VIDEO_ROLES = ["(unused)", "editing source", "continuation source", "structure reference"]
TASKS = ["reference generation", "video editing", "video continuation", "audio reuse"]  # the classic node's (wording 1)
# wording 2: the guide's six task types (ref-en.txt section 3), in the order the summary prints them
TASKS_V2 = ["video editing", "video continuation", "keyframe completion", "reference generation", "audio reuse", "audio reference"]
AUDIO_LAYERS = ["(not stated)", "ambience and sound effects", "music score"]  # which layer of the sound an audio file is (guide 6)
SOURCES = PICS + [f"Video {k}" for k in range(1, MAX_VIDEOS + 1)]
SOUNDTRACK = ["(none)", "fully_copy", "partially_copy", "reference", "weak_reference"]
AUDIO_LINES = {
    "fully_copy": "{a} is reused 1:1 as the target video's complete final audio track.",
    "partially_copy": "parts of {a} are reused within the target audio track.",
    "reference": "{a} guides the style and rhythm of the target audio.",
    "weak_reference": "{a} is only a loose reference for the target audio.",
}
# --- random / step-through ---
RANDOM = "(random)"
SCOPES = ["only fields set to (random)", "every dropdown"]
PICK_MODES = ["random (seed picks, uses weights)", "step through every combination (seed = index)"]
SUBJ_ATTRS = ("appearance", "attire", "state", "prop")
# --- prompt checker ---
CHECKS = ["warn", "strict: stop on problems", "off"]
NEG_RE = re.compile(r"\b(no|not|don't|dont|do not|never|without|avoid|nothing|nobody|no one)\b", re.I)
QUOTED_SPEECH_RE = re.compile(r"\b(says?|said|asks?|asked|shouts?|shouted|whispers?|whispered|yells?|yelled|replies|replied)\b[^\"“”]{0,25}[\"“]", re.I)
RANGE_RE = re.compile(r"\[?\s*\d+(?:\.\d+)?\s*s?\s*(?:-|–|to)\s*\d+(?:\.\d+)?\s*s(?:ec(?:onds?)?)?\b\s*\]?", re.I)
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐⭕]")


# ---------- option lists: a list (equal weights) or {"option": weight} ----------
def pairs_of(x):
    if isinstance(x, dict):
        out = []
        for k, w in x.items():
            if not isinstance(w, (int, float)) or w < 0:
                raise ValueError(f'prompt_options.json: weight for "{k}" must be a number of 0 or more, got {w!r}')
            out.append((k, float(w)))
        return out
    return [(o, 1.0) for o in x]


def opts_of(x):
    return [k for k, _ in pairs_of(x)]


def flat_pairs(groups, blank=True):
    out = [("", 1.0)] if blank else []
    for g, items in groups.items():
        out += [(f"{g}{SEP}{k}", w) for k, w in pairs_of(items)]
    return out


def flat(groups, blank=True):
    return [k for k, _ in flat_pairs(groups, blank)]


def rl(opts):
    """Dropdown with a (random) choice on top, but keep the first real option as the default."""
    opts = list(opts)
    return ([RANDOM] + opts, {"default": opts[0] if opts else RANDOM})


def cfg():
    """The options every node reads: the base option packs (options/core and your own), with anything you changed by
    hand in prompt_options.json on top. The same dict prompt_options.json held before packs (h3_packs)."""
    return packs_mod.config()


def cfg_for(packs=None):
    """cfg() with the extra option packs a builder node turned on (its state's "packs") added to the lists."""
    c = cfg()
    if not packs or not isinstance(packs, list):
        return c
    st = packs_mod.state()
    ex = [st["extras"][p] for p in dict.fromkeys(packs) if isinstance(p, str) and p in st["extras"]]
    ex.sort(key=lambda p: (p["order"], p["id"]))
    return packs_mod.merged(c, ex) if ex else c


def options_mtime():
    return packs_mod.mtime()


def embedding_list():
    try:
        import folder_paths  # only exists inside ComfyUI
        names = {os.path.splitext(os.path.basename(f))[0] for f in folder_paths.get_filename_list("embeddings")}
        return ["(none)"] + sorted(names)
    except Exception:
        return ["(none)"]


def secs(x, places="0.01"):
    """Seconds as text, rounded half up (10.125 -> 10.13), the same as the browser page."""
    return str(Decimal(repr(float(x))).quantize(Decimal(places), rounding=ROUND_HALF_UP))


def ref_labels(kw):
    """<Audio j> numbers the way the reference node presents them: soundtracks of in-use videos (in video
    order) first, then in-use standalone audio slots. -> {"soundtrack": {video: j}, "audio": {slot: j}}"""
    st, au, j = {}, {}, 0
    for k in range(1, MAX_VIDEOS + 1):
        if kw.get(f"video{k}_role", "(unused)") != "(unused)" and kw.get(f"video{k}_soundtrack", "(none)") != "(none)":
            j += 1
            st[k] = j
    for a in range(1, MAX_AUDIOS + 1):
        if kw.get(f"audio{a}_role", "(unused)") != "(unused)":
            j += 1
            au[a] = j
    return {"soundtrack": st, "audio": au}


def gap_notes(kw):
    """The node numbers connected inputs in order, so a used slot after an unused one changes the numbering."""
    out = []
    for key, n_max, what, sock in (("pic{}_role", MAX_PICS, "<Picture {}>", "ref_image_"),
                                   ("video{}_role", MAX_VIDEOS, "<Video {}>", "ref_video_"),
                                   ("audio{}_role", MAX_AUDIOS, "audio slot {}", "ref_audio_")):
        used = [n for n in range(1, n_max + 1) if kw.get(key.format(n), "(unused)") != "(unused)"]
        if used and max(used) > len(used):
            gap = next(n for n in range(1, max(used)) if n not in used)
            out.append(f"{what.format(gap)} is unused but a later one is set. The node numbers connected inputs in "
                       f"order, so leave no gaps: connect them to {sock}0, {sock}1, … in order.")
    return out


# a number written as text, as JavaScript's Number() reads one and Python's float() too (so no "inf", "2_0" or other digits)
WORDING_RE = re.compile(r"[ \t\n\r]*[+-]?(?:Infinity|(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)[ \t\n\r]*")


def wording_number(value):
    """The number a state's "wording" holds, or None when it is not one. An integer is kept as it is (one too big for a
    float is still above 2); text is read only as the editor's wordingOf() reads it, and then never overflows (inf)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    return float(value.strip(" \t\n\r")) if isinstance(value, str) and WORDING_RE.fullmatch(value) else None


WORDING_MAX = 4  # the newest wording version build() knows


def wording_of(value):
    """The wording version of a saved state: 1 is the text as it was before the redesign, 2 the redesign's rules, 3 the
    body-first rules (body3), 4 the reference-first rules (ref_leads). Missing, non-numeric or below 2 means 1; otherwise
    the whole number below it, and 4 and above (above 4: a newer editor) is read as 4. The editor's wordingOf() is the same."""
    n = wording_number(value)
    if n is None or not n >= 2:  # NaN compares false
        return 1
    return 4 if n >= 4 else 3 if n >= 3 else 2


# --- wording 2 (the redesign): the guide's alignment lines; prompt_options.json "headers_v2" overrides them ---
HEADERS_V2 = {
    "i2va": "For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.",
    "fl2va": "How the reference pictures align with the target video \u2014 Picture 1 (from Shot 1) aligns with the 0.00-second "
             "mark of the target video; Picture 2 (from Shot {last_shot}) aligns with the {end_time}-second mark of the target video.",
    "l2va": "How the reference pictures align with the target video \u2014 <Picture 1> (from [Shot {last_shot}]) aligns with the "
            "{end_time}-second mark of the target video.",
}
SUBST_RE = re.compile(r"\{([A-Za-z_]+)\}")
SPEAKER_RE = re.compile(r"S[1-9][0-9]*(?:,S[1-9][0-9]*)*")


def subst(template, values):
    """Put values into a template's {name} places in one pass. Unlike str.format, any other brace stays as typed
    and text that was put in is not read again. The editor's subst() is the same."""
    return SUBST_RE.sub(lambda m: str(values[m.group(1)]) if m.group(1) in values else m.group(0), template)


def speaker_ids(value, max_subjects):
    """Wording 2: the subject slots of a speaker value ("S1" -> [1], "S1,S2" -> [1, 2]), or None when it is
    anything else: no speaker, a slot past the last subject, a repeat, or text the editor never writes."""
    if not isinstance(value, str) or not SPEAKER_RE.fullmatch(value):
        return None
    ids = [int(x[1:]) for x in value.split(",")]
    return ids if max(ids) <= max_subjects and len(set(ids)) == len(ids) else None


# --- wording 2 conversations: up to MAX_LINES spoken lines per shot, in the fields s{i}_l{k}_who/_verb/_lang/_text/_off ---
MAX_LINES = 4
# singular -> plural ("The two (S1,S2) shout together"); a code constant because the plural is logic
VERBS = {"says": "say", "asks": "ask", "replies": "reply", "whispers": "whisper", "shouts": "shout", "murmurs": "murmur",
         "calls out": "call out", "sings": "sing"}
WHO_RE = re.compile(r"[1-9](?:,[1-9])*")
# White space, spelled out: what str.strip() and JavaScript's trim() take off, put together (they differ: U+FEFF is
# white space to JavaScript only, U+0085 and U+001C..1F to Python only). The editor's WS is the same string.
WS = r"\t-\r\x1c-\x20\x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
WORD_RE = re.compile(f"[^{WS}]+")  # a spoken word: what lies between white space (the editor's WORD_RE)
TRIM_RE = re.compile(f"^[{WS}]+|[{WS}]+$")
LINE_END_RE = re.compile(f"[,;:{WS}]+$")
# --- wording 2: a picture mode can leave the look, the framing and the place to the input picture ---
AS_PIC = "(as in the picture)"  # s1_style, s{i}_composition, _setting, _time_of_day, _atmosphere, _lighting: the field adds no text
# the fields a picture mode can leave to the input picture, in the order a shot writes them (the editor's PIC_KINDS is the same)
PIC_KINDS = ("style", "composition", "setting", "time_of_day", "atmosphere", "lighting")
ONSCREEN = ["a sign"]  # what on-screen text is shown on when prompt_options.json has no "onscreen_text"
QUOTE_RE = re.compile("[\"\u201c\u201d]")
BREAK_RE = re.compile("[\r\n]")


# --- wording 2: look presets. A look is a set of lists: the first entry is what a click in the editor sets, and the whole list
# is what a random run may draw for that field while "Shuffle stays within the look" is on. prompt_options.json "looks"
# overrides these; they are the looks that file ships (tests/test_clip.py keeps the two equal), for an older file without the
# key. Every value is one of the existing options. mount, coverage and tempo are the editor's chips (the node reads the
# fields they set, not the chips). ---
LOOKS = {
    "Conversation": {
        "style": ["cinematic live-action"], "lighting": ["under soft overcast light", "with warm golden-hour light"],
        "atmosphere": [""], "snd_ambient": ["quiet room tone"], "nomus": True,
        "mount": "tripod", "coverage": "over the shoulder", "tempo": "calm"},
    "Warm drama": {
        "style": ["cinematic live-action", "35mm film look"], "lighting": ["with warm golden-hour light", "in dim candlelight"],
        "atmosphere": ["with floating dust motes", ""], "mus_instrumentation": ["soft strings", "solo piano"],
        "mus_tempo": ["slow tempo"], "mus_rhythm": [""], "mus_dynamics": [""], "snd_ambient": ["quiet room tone"],
        "mount": "dolly", "coverage": "wide to close", "tempo": "calm"},
    "Documentary": {
        "style": ["documentary handheld look"], "lighting": ["under soft overcast light", "under harsh fluorescent light"],
        "atmosphere": [""], "snd_ambient": ["distant city traffic", "crowd murmur"], "nomus": True,
        "mount": "handheld", "coverage": "over the shoulder", "tempo": "dynamic"},
    "Neon night": {
        "style": ["cinematic live-action"], "lighting": ["lit by neon signs", "with cold moonlight"],
        "atmosphere": ["with drifting steam", "with a hazy, dreamlike feel"], "mus_instrumentation": ["low synth pads"],
        "mus_tempo": ["moderate tempo", "slow tempo"], "mus_rhythm": ["steady pulse"], "mus_dynamics": [""],
        "snd_ambient": ["distant city traffic", "steady rain"],
        "mount": "steadicam", "coverage": "stay close", "tempo": "dynamic"},
    "Thriller": {
        "style": ["35mm film look", "cinematic live-action"], "lighting": ["with hard backlight", "under harsh fluorescent light"],
        "atmosphere": ["with a tense, quiet mood"], "mus_instrumentation": ["sparse percussion", "low synth pads"],
        "mus_tempo": [""], "mus_rhythm": [""], "mus_dynamics": ["gradually building"], "snd_ambient": ["quiet room tone"],
        "mount": "handheld", "coverage": "low and high", "tempo": "chaotic"},
    "Dreamy": {
        "style": ["35mm film look"], "lighting": ["with warm golden-hour light", "under soft overcast light"],
        "atmosphere": ["with a hazy, dreamlike feel", "with falling leaves"], "mus_instrumentation": ["solo piano", "acoustic guitar"],
        "mus_tempo": ["slow tempo"], "mus_rhythm": [""], "mus_dynamics": [""],
        "snd_ambient": ["light wind through trees", "crashing waves"],
        "mount": "crane", "coverage": "stay wide", "tempo": "single take"},
    "Animated": {
        "style": ["3D animated", "anime", "stop-motion"], "lighting": ["under soft overcast light", "with warm golden-hour light"],
        "atmosphere": [""], "mus_instrumentation": ["acoustic guitar"], "mus_tempo": ["moderate tempo"], "mus_rhythm": [""],
        "mus_dynamics": [""], "snd_ambient": ["light wind through trees"],
        "mount": "tripod", "coverage": "wide to close", "tempo": "dynamic"},
}
LOOK_SHOT_RE = re.compile(r"s[0-9]+_(style|lighting|atmosphere)")  # the per-shot fields a look has a list for


def looks_of(c):
    """The looks on offer: prompt_options.json "looks" when it is a table (an empty one means no looks), else the built-in
    ones. The editor's looksOf() is the same."""
    x = c.get("looks")
    return x if isinstance(x, dict) else LOOKS


def look_of(c, name):
    """The look a state names, or None: no look, a name the options file does not have, or an entry that is not a table."""
    looks = looks_of(c)
    x = looks.get(name) if isinstance(name, str) and name else None  # "" is "no look", also when a file has a look named ""
    return x if isinstance(x, dict) else None


def look_key(field):
    """The key of a look's list for a field: "style", "lighting" and "atmosphere" for a shot's fields, the field's own name
    for the music fields and the ambience. None for a field no look governs. The editor's lookKey() is the same."""
    m = LOOK_SHOT_RE.fullmatch(field)
    if m:
        return m.group(1)
    return field if field.startswith("mus_") or field == "snd_ambient" else None


def look_pool(look, field, pairs):
    """What a random run may draw for `field` under `look`: the field's own options (`pairs`, in the options file's order and
    with its weights) that the look's list names. None when the look says nothing about the field or names nothing the
    field has: then the whole list is drawn from, as without a look. A value the options file lacks is never drawn, so
    a run cannot pick what the editor does not show. An option of weight 0 is never drawn either, so it is no part of the
    pool. When every option the look names has weight 0 there is nothing to draw: the pool is then the first of them alone.
    A pool of one value means "not drawn": the field keeps the value the state holds (look_fixed). The editor's lookPool()
    is the same."""
    key = look_key(field) if look else None
    names = look.get(key) if key else None
    if not isinstance(names, list):
        return None
    names = {x for x in names if isinstance(x, str)}
    inside = [p for p in pairs if p[0] in names]
    return [p for p in inside if p[1] > 0] or inside[:1] or None


def look_fixed(look, field, c):
    """Whether `look` leaves one value for `field` (options file `c`): such a field is not drawn. A random run leaves it as
    the state holds it, so the prompt is the editor's preview, and it is no pick. The editor's lookFixed() is the same."""
    key = look_key(field) if look else None
    if not key:
        return False
    if key == field:
        table = c["soundscape"] if field == "snd_ambient" else c["music"]
        pairs = pairs_of(table.get(field[4:], []))
    else:
        pairs = [p for p in pairs_of(c["fields"].get(key, [])) if p[0] != AS_PIC]
    inside = look_pool(look, field, pairs)
    return bool(inside) and len(inside) == 1


def trim(s):
    """strip() with the one set of white space that the editor uses too."""
    return TRIM_RE.sub("", s)


def one_line(s):
    """Text from one of the editor's one-line boxes. Such a box drops line breaks, so a hand-edited value that has
    one reads the same here as in the editor. The editor's oneLine() is the same."""
    return BREAK_RE.sub("", s)


def onscreen_options(c):
    """The surfaces on-screen text can be shown on: prompt_options.json "onscreen_text" (a list, or {option: weight}),
    or ["a sign"] for an older file without it."""
    x = c.get("onscreen_text")
    opts = [o for o in (x if isinstance(x, (list, dict)) else []) if isinstance(o, str) and o]
    return opts or ONSCREEN


def onscreen_sentence(text, surface, where, notes):
    """'A neon sign reading "OPEN" is clearly visible.' The text is verbatim apart from its quotation marks: a pair
    around it is taken off and one inside becomes ' (the sentence wraps the text in its own). '' when nothing is typed."""
    text = trim(one_line(text)) if isinstance(text, str) else ""
    if len(text) > 1 and text[0] in "\"\u201c" and text[-1] in "\"\u201d":
        text = trim(text[1:-1])
        notes.append((False, f"{where}: removed the quotation marks around it (the sentence adds its own)."))
    if QUOTE_RE.search(text):
        text = QUOTE_RE.sub("'", text)
        notes.append((False, f"{where}: changed the quotation marks inside it to ' (the sentence wraps the text in its own)."))
    return f'{cap(surface)} reading "{text}" is clearly visible.' if text else ""


def parse_who(value, slots):
    """Who speaks a line: "1", "1,2" ... (subject slots) -> the slots among `slots` (those with an identity),
    ascending, no repeats. Anything else gives []. The editor's parseWho() is the same."""
    if not isinstance(value, str) or not WHO_RE.fullmatch(value):
        return []
    return sorted({int(x) for x in value.split(",")} & set(slots))


def clean_line(line, where, notes):
    """A spoken line as it goes into the <d> tag: no wrapping quotation marks, a full stop at the end."""
    if len(line) > 1 and line[0] in "\"“'" and line[-1] in "\"”'":
        line = trim(line[1:-1])
        notes.append((False, f"{where}: removed the quotation marks around the spoken line (the <d> tag marks it)."))
    if "..." in line or "…" in line:
        notes.append((True, f"{where}: the spoken line has an ellipsis, which can make speech harder to understand. End with . ? or !"))
    if EMOJI_RE.search(line):
        notes.append((True, f"{where}: the spoken line has an emoji, which can make speech harder to understand."))
    if line and line[-1] not in ".?!":
        line = LINE_END_RE.sub("", line) + "."
        notes.append((False, f"{where}: added a full stop to the end of the spoken line."))
    return line


def shot_lines(kw, i, slots, check=True, notes=None):
    """The lines of shot i that are written, in order: [(k, slots of the speakers, text)]. A line is written when it
    has text and at least one speaker with an identity; one with text and no such speaker is left out with a
    blocking note, so wording 2 never prints a bare "(S3) says:". check=False (checks off) skips the cleaning."""
    notes = [] if notes is None else notes
    slots, out = list(slots), []
    for k in range(1, MAX_LINES + 1):
        text = kw.get(f"s{i}_l{k}_text")
        text = trim(text) if isinstance(text, str) else ""
        if not text:
            continue
        where, who = f"Shot {i}, line {k}", kw.get(f"s{i}_l{k}_who")
        ids, named = parse_who(who, slots), parse_who(who, range(1, 10))
        if not ids:
            notes.append((True, f"{where}: its speaker has no identity, so it is left out." if named
                          else f"{where} has no speaker, so it is left out."))
            continue
        if check:
            text = clean_line(text, where, notes)
        if not text:
            continue
        for j in named:
            if j not in ids:
                notes.append((True, f"{where}: Subject {j} has no identity, so the line is written without them."))
        out.append((k, ids, text))
    return out


def speaker_numbers(kw, shots, slots, check=True):
    """{subject slot: n of (Sn)}: numbers go by who speaks first, not by slot. Walk the written lines in order
    (shot 1..shots, line 1..MAX_LINES); a slot gets the next number the first time it speaks, and in a joint line
    new speakers are numbered in slot order. Lines that are not written take no number."""
    slots, nums = list(slots), {}
    for i in range(1, shots + 1):
        for _, ids, _ in shot_lines(kw, i, slots, check):
            for j in ids:
                nums.setdefault(j, len(nums) + 1)
    return nums


def voice_phrase(voice, accent, ref=False, timbre=""):
    """How a speaker sounds, on their first line: "with a deep, steady voice and a British accent"; Full reference:
    "in a deep, steady voice with a British accent". Either part may be missing; '' with neither. timbre (Full reference):
    an audio file bound to the speaker, which takes the voice's place: "in the voice timbre referenced from <Audio 1>"."""
    acc = art(accent + " accent") if accent else ""
    if timbre:
        return timbre + (f" with {acc}" if acc else "")
    vc = art(voice + " voice") if voice else ""  # "an elderly, gravelly voice"
    if ref:
        return " ".join(x for x in (f"in {vc}" if vc else "", f"with {acc}" if acc else "") if x)
    if vc:
        return f"with {vc}" + (f" and {acc}" if acc else "")
    return f"with {acc}" if acc else ""


def line_sentence(names, nums, verb, off, tag, voice="", ref=False, lips=False, accent="", timbre="", tone=""):
    """One spoken line in the guide's format. names and nums: the speakers' names and (S) numbers, ascending by
    number. off: an off-screen voiceover (the guide's exact phrase; the verb is not used). lips: every speaker is
    in the shot, so their closed lips are stated. voice, accent and timbre: only for one speaker. tone: how the line is
    said ("with light annoyance"), after the verb and the voice; never in a voiceover, whose phrase is the guide's."""
    sx = "(" + ",".join(f"S{n}" for n in nums) + ")"
    tone = " " + tone if tone and not off else ""
    if len(names) > 1:
        who = ", ".join(names[:-1]) + " and " + names[-1]
        act = "say together in an off-screen voiceover" if off else VERBS[verb] + " together" + tone
        t = f"{who} {sx} {act}, {tag}"
        if off and lips:
            t += " while their lips remain completely closed."
        return cap(t)
    nm, vp = names[0], voice_phrase(voice, accent, ref, timbre)
    if ref:
        act = "says in an off-screen voiceover" if off else verb + (" " + vp if vp else "") + tone
        t = f"{nm} {sx} {act}, {tag}"
    else:
        t = f"{nm}{' ' + vp if vp else ''} {sx} {'says in an off-screen voiceover' if off else verb + tone}: {tag}"
    if off and lips:
        t += f" while {nm}'s lips remain completely closed."
    return cap(t)


# ---- the cast (wording 2). Each function here has a twin of the same name in web_src/builder.html. ----
# What prompt_options.json "cast" holds when the file has no such key (an older file), list by list.
CAST = {"age": ["", "teenage", "twenty-something", "thirty-something", "middle-aged", "sixty-something", "elderly"],
        "build": ["", "slim", "athletic", "stocky", "broad-shouldered", "heavyset", "slight"],
        # wording 3: how the body is put together, written right after who someone is ("with very long legs and a short torso")
        "proportions": [""],
        "hair": ["", "short black hair", "long dark hair", "curly red hair", "shoulder-length blonde hair", "grey hair", "braided hair",
                 "a shaved head", "a short beard"],
        "mood": ["", "cheerful", "nervous", "tired", "serious", "relaxed", "irritated"],
        "palette": ["", "dark tones", "bright colours", "earth tones", "pastel colours", "black and white"],
        "marks": ["", "round glasses", "a scar on the left cheek", "freckles", "a tattoo on the forearm", "a silver necklace"],
        "accent": ["", "British", "American Southern", "French", "Indian", "Australian", "Scottish"],
        # extras: plurals only, so that each of them agrees with each of the verbs of extras_doing ("commuters hurry past")
        "extras": ["", "a few passers-by", "a handful of people", "dozens of people", "other customers", "commuters", "spectators"],
        "extras_doing": ["go about their business", "watch quietly", "talk among themselves", "hurry past"],
        # how the people who first appear together know each other, and how they are arranged (vals "relation", "formation")
        "relations": ["", "old friends", "strangers", "siblings", "coworkers", "rivals", "neighbours", "a couple", "a parent and child",
                      "a teacher and student"],
        "formations": ["", "side by side", "facing each other", "seated around a table", "walking together", "standing in a line"]}
CAST_FIELDS = ("age", "build", "proportions", "hair", "mood", "palette", "marks", "accent")  # subj{j}_*: people only
# the CAST_FIELDS that have dice (wording 2). The proportions and the accent have none, nor have the extras, the relation, the formation or a position.
CAST_ATTRS = ("age", "build", "hair", "mood", "palette", "marks")
PIC_UNWRITTEN = ("build", "marks", "palette")  # never written for someone who is in an input picture, so never drawn for them
HUMAN = "human"
SHORT_ORDER = ("position", "attire", "hair", "appearance", "age")  # what may tell two of the same kind apart, in this order
NUM_WORDS = ["two", "three", "four", "five", "six", "seven", "eight", "nine"]


def cast_options(c, key):
    """A list of prompt_options.json "cast" (a list, or {option: weight}); the built-in one when the file has none."""
    x = c.get("cast")
    x = x.get(key) if isinstance(x, dict) else None
    return [o for o in (x if isinstance(x, (list, dict)) else CAST[key]) if isinstance(o, str)]


def cast_pairs(c, key):
    """A list of "cast" as [(option, weight)]: every option of a list weighs 1, a table gives each its weight. The editor's
    castPairs() is the same."""
    x = c.get("cast")
    x = x.get(key) if isinstance(x, dict) else None
    if isinstance(x, dict):
        return [(o, float(w) if isinstance(w, (int, float)) and not isinstance(w, bool) else 1.0) for o, w in x.items()]
    return [(o, 1.0) for o in (x if isinstance(x, list) else CAST[key]) if isinstance(o, str)]


def cast_pool(c, key):
    """What the dice of a cast field draw from, as the editor's chip row lists it (castList): "" (nothing picked) first, with
    the weight the file gives it or 1 when the file leaves it out, then the file's options in their order."""
    pairs = cast_pairs(c, key)
    none = next((p for p in pairs if p[0] == ""), ("", 1.0))
    return [none] + [p for p in pairs if p[0] != ""]


def human_id(ident):
    return isinstance(ident, str) and ident.startswith(HUMAN + SEP)


def pic_tied(kw, mode, j):
    """The input picture subject j is already in (image modes only), or None: their source, or Picture 1 for subject 1
    with no source, as before. The editor's picOf() is the same."""
    frame_pics = FRAME_PICS.get(mode, [])
    src = kw.get(f"subj{j}_source", "(none)")
    if not frame_pics:
        return None
    k = pic_number(src)
    if k in frame_pics:
        return k
    return 1 if j == 1 else None  # subject 1 stays in Picture 1, as before, even with a leftover source


PIC_SOURCE_RE = re.compile(r"Picture ([0-9]+)")


def pic_number(src):
    """The n of a source "Picture n", or 0 for anything else (a video, no source, a hand-edited value that is no source)."""
    m = PIC_SOURCE_RE.fullmatch(src) if isinstance(src, str) else None
    return int(m.group(1)) if m else 0


def is_human(kw, j):
    x = kw.get(f"subj{j}_identity")
    return isinstance(x, str) and x.startswith(HUMAN + SEP)


def cast_val(kw, j, a):
    """One of the CAST_FIELDS of subject j: '' for anyone who is not a person, whatever the field holds."""
    x = kw.get(f"subj{j}_{a}")
    return trim(x) if isinstance(x, str) and is_human(kw, j) else ""


def mood_phrase(mood):
    return f"in {art(mood + ' mood')}" if mood else ""


def live2(kw, j):
    """What a picture does not fix about someone in it: expression, mood, what they hold."""
    return [x for x in (strip(kw.get(f"subj{j}_state", "")), mood_phrase(cast_val(kw, j, "mood")), strip(kw.get(f"subj{j}_prop", ""))) if x]


def core2(kw, j):
    """Who someone is, without an article: age, build and look before the identity. middle-aged tall woman. An age or a
    look the identity already says, or an age the look says, is left out: an elderly fisherman, not an elderly elderly one."""
    look, age, ident = strip(kw.get(f"subj{j}_appearance", "")), cast_val(kw, j, "age"), strip(kw.get(f"subj{j}_identity", ""))
    said = lambda x, text: bool(x) and f" {x} " in f" {text} "  # noqa: E731  (as whole words)
    look = "" if said(look, ident) else look
    age = "" if age == look or said(age, ident) else age  # both lists have "elderly"
    return " ".join(x for x in (age, cast_val(kw, j, "build"), look, ident) if x)


FITTED = "the clothes fitted to that build"  # wording 3: closes the look of someone with a body set, when they wear something


def has_body(kw, j, w):
    """Wording 3: subject j is a person with a build or proportions set, so their body leads their look (look2)."""
    return w >= 3 and bool(cast_val(kw, j, "build") or cast_val(kw, j, "proportions"))


def body3(kw, j):
    """Wording 3: the body of someone, as each later shot says it again: heavyset, with a barrel chest and thin legs"""
    build, prop = cast_val(kw, j, "build"), cast_val(kw, j, "proportions")
    return ", ".join(x for x in (build, "with " + prop if prop else "") if x)


def look2(kw, j, w=2):
    """What stays the same about someone described in words:
    a middle-aged tall woman in a long red wool coat with short black hair, with round glasses, dressed in dark tones
    Wording 3, for someone with a build or proportions (has_body): the body first, then the hair, then what they wear, which
    is said to fit that build, so that picks of clothes and marks add to the body instead of standing in for it:
    a heavyset woman with a barrel chest and thin legs, with short black hair, in a long red wool coat, with round glasses,
    dressed in dark tones, the clothes fitted to that build
    Anyone else keeps the wording 2 text."""
    hair, marks, palette = (cast_val(kw, j, a) for a in ("hair", "marks", "palette"))
    t = art2(core2(kw, j))
    attire = strip(kw.get(f"subj{j}_attire", ""))
    if has_body(kw, j, w):
        prop = cast_val(kw, j, "proportions")
        if prop:
            t += " with " + prop
        feats = ("with " + hair if hair else "", attire, "with " + marks if marks else "", "dressed in " + palette if palette else "",
                 FITTED if attire or palette else "")
        return t + "".join((", " if prop or q else " ") + x for q, x in enumerate(x for x in feats if x))
    if attire:
        t += " " + attire
    if hair:
        t += " with " + hair
    return t + "".join(", " + x for x in ("with " + marks if marks else "", "dressed in " + palette if palette else "") if x)


def full2(kw, j, w=2):
    """The full first mention of someone described in words: what stays the same, then what is of the moment:
    a middle-aged tall woman in a long red wool coat with short black hair, with round glasses, smiling faintly"""
    return look2(kw, j, w) + "".join(", " + x for x in live2(kw, j))


LOOK_PILE = 4  # wording 3: this many look details or more on someone with a body set gets a note (look_note)


def look_note(kw, j, w):
    """Wording 3: the note for someone with a build or proportions whose look carries LOOK_PILE details or more besides, or ''."""
    if not has_body(kw, j, w):
        return ""
    n = sum(1 for a in ("appearance", "attire") if strip(kw.get(f"subj{j}_{a}", ""))) + sum(1 for a in ("hair", "marks", "palette") if cast_val(kw, j, a))
    if n < LOOK_PILE:
        return ""
    return (f"Subject {j} has {n} look details on top of their build, so H3 may soften the build behind them. "
            "Two or three keep it firmest.")


# ---- Full reference (wording 2), after MiniMax's ref-en.txt. Each function here has a twin of the same name in web_src/builder.html. ----
# video role -> (the rest of its definition line, the note of its retention line, its retention marker)
REF_VIDEO = {
    "editing source": ("the source video for the target video edit", "source video", "partially_preserved"),
    "continuation source": ("the source video that the target video continues from", "continuation source", "partially_preserved"),
    "structure reference": ("the reference for the target video's camera movement, cuts and rhythm", "cut and pacing structure", "weak_reference"),
}
REF_AUDIO = {  # audio role -> the rest of the definition line of an audio file
    "fully_copy": "the audio track reused as the target video's complete audio",
    "partially_copy": "an audio track partly reused in the target video",
    "reference": "the reference for the target audio's style and rhythm",
    "weak_reference": "a loose reference for the target audio",
}
COPY_ROLES = ("fully_copy", "partially_copy")  # the audio signal itself is reused
# what the source gives someone whose look is not kept from it, by retention marker (the rest of the definition line)
REF_LOOSE = {"attribute_transfer": "taking selected attributes from {src}", "weak_reference": "loosely based on {src}"}
# what the summary says of each audio label, by its role (a soundtrack's or an audio file's)
AUDIO_SUMMARY = {"fully_copy": "{a} is reused as the complete audio track.", "partially_copy": "{a} is partly reused.",
                 "reference": "{a} guides the audio style.", "weak_reference": "{a} is a loose audio reference."}
# an audio file bound to a speaker (guide 2.4, 4.2, 5.4), by its role: (definition, retention line, summary, the phrase of
# their first line). The guide's own words for "reference"; "weak_reference" is said the same way, more loosely.
VOICE_REF = {
    "reference": ("{a} is the voice-timbre reference for {s}{sx}.",
                  "{a}: reference - its vocal timbre guides the dialogue delivery of {s} without copying the original signal.",
                  "{a} is the voice-timbre reference for {s}.", "in the voice timbre referenced from {a}"),
    "weak_reference": ("{a} is a loose voice reference for {s}{sx}.",
                       "{a}: weak_reference - its voice is only a loose reference for the dialogue delivery of {s}.",
                       "{a} is a loose voice reference for {s}.", "in a voice loosely based on {a}"),
}
# an audio file as one layer of the sound (guide 6), by layer and by whether it is copied: the sentence added to that field
LAYER_LINES = {
    ("ambience and sound effects", True): "The copied ambience layer from {a} continues throughout the target video.",
    ("ambience and sound effects", False): "The ambience and sound effects follow the texture of {a}.",
    ("music score", True): "{a} is directly reused as the complete audience-only score.",
    ("music score", False): "The score follows the style of {a}.",
}
VOICE_OF_RE = re.compile(r"[1-9]")  # audio{a}_voice_of: a subject slot ("" for nobody)


def voice_of(kw, a):
    """The subject slot audio file `a` is the voice of: 0 for none, or when its role is not a reference role (a copied
    signal is no one's voice)."""
    x = kw.get(f"audio{a}_voice_of", "")
    if kw.get(f"audio{a}_role") not in VOICE_REF or not isinstance(x, str) or not VOICE_OF_RE.fullmatch(x):
        return 0
    return int(x)


def timbres(kw, slots):
    """{subject slot: the phrase of their first line} for each speaker an audio file is bound to (the lowest label wins)."""
    out = {}
    for a, j in ref_labels(kw)["audio"].items():
        who = voice_of(kw, a)
        if who in slots and who not in out:
            out[who] = subst(VOICE_REF[kw[f"audio{a}_role"]][3], {"a": f"<Audio {j}>"})
    return out


def task_types(kw, slots, shot_count):
    """Wording 2: the task types (guide section 3) -> [(type, why)], in TASKS_V2 order; why: the first reference that calls
    for it (the editor's Task card shows it). A picture is keyframe completion when a written shot begins from it; a subject
    from that picture, or from the video being edited or continued, adds nothing more. Nothing referenced at all:
    reference generation."""
    found, labels = {}, ref_labels(kw)
    label_of = {j: n for n, j in enumerate(slots, 1)}
    vrole = {k: kw.get(f"video{k}_role", "(unused)") for k in range(1, MAX_VIDEOS + 1)}
    for k, r in vrole.items():
        if r == "editing source":
            found.setdefault("video editing", f"<Video {k}> is the source video being edited")
        elif r == "continuation source":
            found.setdefault("video continuation", f"<Video {k}> is the source video being continued")
    anchors = set()
    for i in range(1, shot_count + 1):
        a = kw.get(f"s{i}_anchor", "(none)")
        if isinstance(a, str) and a.startswith("Picture"):
            anchors.add(int(a.split()[1]))
            found.setdefault("keyframe completion", f"[Shot {i}] begins from <{a}>")
    for j in slots:
        src = kw.get(f"subj{j}_source", "(none)")
        if not isinstance(src, str) or not src.startswith(("Picture", "Video")):
            continue
        n = int(src.split()[1])
        if (n in anchors) if src.startswith("Picture") else vrole[n] in ("editing source", "continuation source"):
            continue
        found.setdefault("reference generation", f"<Subject {label_of[j]}> is defined by <{src}>")
    for pn in range(1, MAX_PICS + 1):
        r = kw.get(f"pic{pn}_role", "(unused)")
        if r == "style reference":
            found.setdefault("reference generation", f"<Picture {pn}> sets the visual style")
        elif isinstance(r, str) and r.startswith("reference sheet"):
            found.setdefault("reference generation", f"<Picture {pn}> is a reference sheet")
    for k, r in vrole.items():
        if r == "structure reference":
            found.setdefault("reference generation", f"<Video {k}> guides the camera movement and pacing")
    roles = [(j, kw.get(f"video{k}_soundtrack")) for k, j in labels["soundtrack"].items()]
    roles += [(j, kw.get(f"audio{a}_role")) for a, j in labels["audio"].items()]
    for j, r in roles:
        if r in COPY_ROLES:
            found.setdefault("audio reuse", f"<Audio {j}> is reused")
        else:
            found.setdefault("audio reference", f"<Audio {j}> is referenced, not copied")
    return [(t, found[t]) for t in TASKS_V2 if t in found] or [("reference generation", "nothing is used as a frame, a source video or an audio track")]


def audio_layers(kw, silent, nomus, notes):
    """Wording 2, Full reference: the sentences an audio file adds as a layer of the sound -> (soundscape, music). A layer of a
    silent clip, or a score in a clip with none, is not written, with a note."""
    snd, mus = [], []
    for a, j in ref_labels(kw)["audio"].items():
        layer, lab = kw.get(f"audio{a}_layer"), f"<Audio {j}>"
        if layer not in AUDIO_LAYERS[1:]:
            continue
        if layer == AUDIO_LAYERS[1] and silent:
            notes.append((False, f"{lab} is the ambience layer, but the clip is set to silent, so its sentence is not written."))
        elif layer == AUDIO_LAYERS[2] and nomus:
            notes.append((False, f"{lab} is the music score, but the clip has no score, so its sentence is not written."))
        else:
            (snd if layer == AUDIO_LAYERS[1] else mus).append(subst(LAYER_LINES[layer, kw[f"audio{a}_role"] in COPY_ROLES], {"a": lab}))
    return snd, mus


def retention_of(kw, j):
    """The retention marker of subject j. One that is not one of the guide's four (a hand-edited state) is fully_preserved;
    ref_sections() says so."""
    mk = kw.get(f"subj{j}_retention", "fully_preserved")
    return mk if isinstance(mk, str) and mk in RETENTION else "fully_preserved"


REF_LEAD = ("fully_preserved", "partially_preserved")  # wording 4: the retention markers whose reference leads the words
# wording 4: the look fields a reference that leads holds back, in the order the editor shows them, with the names it gives them
HELD = (("age", "age"), ("build", "build"), ("proportions", "proportions"), ("appearance", "look"), ("hair", "hair"),
        ("marks", "marks"), ("palette", "colours"), ("attire", "wardrobe"))
FOLLOW_REF = " Where the words and {src} differ, follow {src}."  # wording 4: closes the retention line of a reference that leads


def ref_leads(kw, j, w):
    """Wording 4: subject j's look comes from their source (a picture or a video, kept fully or partly), so no words about
    their body or look compete with it. The editor's refLeads()."""
    src = kw.get(f"subj{j}_source", "(none)")
    return (w >= 4 and isinstance(src, str) and src.startswith(("Picture", "Video")) and retention_of(kw, j) in REF_LEAD
)


def held_back(kw, j, w):
    """Wording 4: the names of the look fields of subject j that their reference holds back (ref_leads); [] for anyone else.
    A partly kept look still writes the wardrobe, as a change."""
    if not ref_leads(kw, j, w):
        return []
    part = retention_of(kw, j) == "partially_preserved"
    return [nm for a, nm in HELD if not (part and a == "attire")
            and (strip(kw.get(f"subj{j}_{a}", "")) if a in ("appearance", "attire") else cast_val(kw, j, a))]


def held_note(kw, j, w, ref_max=False):
    """Wording 4: the note for someone whose reference holds back look fields that are set, or ''."""
    held = held_back(kw, j, w)
    if not held:
        return ""
    src = kw.get(f"subj{j}_source")
    return (f"Subject {j} takes their look from <{src}>, so their {listing(held)} {'is' if len(held) == 1 else 'are'} not written. "
            'For the words to lead, set their retention to attribute_transfer or weak_reference.'
            + ("" if ref_max else " For the closest likeness, set Reference size to Max."))


def ref_definition(kw, j, sheet=False, w=2):
    """What <Subject N> is, for subject slot j (the text after "is ", without the full stop). With a picture or a video as
    the source and a look kept from it (fully or partly): who they are in it, then what to follow. sheet: that picture is a
    reference sheet (a position means nothing across its panels). Attributes taken over, or a loose reference: the person in
    words, then what the source gives them (guide 4.2: a marker is chosen within the role the definition gives). With no
    source: the person in words. What is of the moment (expression, mood, what they hold) is not part of a definition:
    ref_first() writes it where the person first appears.
      the woman in <Picture 1>, in a long red wool coat, with short black hair
      the woman on the left of <Picture 1>  /  the red fox across the panels of <Picture 2>  /  a woman, on the left of the frame
      a man in a formal black suit, taking selected attributes from <Picture 1>  /  a man, loosely based on <Video 1>"""
    src, pos = kw.get(f"subj{j}_source", "(none)"), detail_of(kw, j, "position")
    if not isinstance(src, str) or not src.startswith(("Picture", "Video")):
        return look2(kw, j, w) + (f", {pos} of the frame" if pos else "")
    loose = REF_LOOSE.get(retention_of(kw, j))
    if loose:
        return look2(kw, j, w) + (f", {pos} of the frame" if pos else "") + ", " + subst(loose, {"src": f"<{src}>"})
    where = f"across the panels of <{src}>" if sheet else f"{pos} of <{src}>" if pos else f"in <{src}>"
    if ref_leads(kw, j, w):  # wording 4: who they are in it, and nothing their source shows; a partly kept look may change clothes
        attire = strip(kw.get(f"subj{j}_attire", "")) if retention_of(kw, j) == "partially_preserved" else ""
        return f"the {strip(kw.get(f'subj{j}_identity', ''))} {where}" + (", now " + attire if attire else "")
    hair, marks, palette = (cast_val(kw, j, a) for a in ("hair", "marks", "palette"))
    feats = (strip(kw.get(f"subj{j}_attire", "")), "with " + hair if hair else "", "with " + marks if marks else "",
             "dressed in " + palette if palette else "")
    return f"the {core2(kw, j)} {where}" + "".join(", " + x for x in feats if x)


def ref_first(kw, j, w=2):
    """-> (who <Subject N> is, as said where they first appear in the shots; what follows it there: their place in the
    frame, then what is of the moment).  the woman in a long red wool coat; [on the left of the frame, smiling faintly]
    Wording 3, for someone with a body set: the heavyset woman with a barrel chest and thin legs, in a long red wool coat,
    the clothes fitted to that build"""
    attire, pos = strip(kw.get(f"subj{j}_attire", "")), detail_of(kw, j, "position")
    more = ([f"{pos} of the frame"] if pos else []) + live2(kw, j)
    if ref_leads(kw, j, w):  # wording 4: the definition says who they are; here, only what is of the moment
        return "", live2(kw, j)
    if has_body(kw, j, w):
        prop = cast_val(kw, j, "proportions")
        t = f"the {core2(kw, j)}" + (" with " + prop if prop else "")
        return t + ("" if not attire else (", " if prop else " ") + attire + ", " + FITTED), more
    return f"the {core2(kw, j)}" + (" " + attire if attire else ""), more


def shots_note(shots, voice=()):
    """The note of a subject's retention line: the shots they are in; for someone who is in none, the shots they speak in."""
    if shots:
        return "appears in " + ", ".join(f"[Shot {i}]" for i in shots)
    return "voice only, " + ", ".join(f"[Shot {i}]" for i in voice) if voice else "not in any shot"


# how the line before [Shot 1] says a style (the editor has the same three): one said with "in" ("in the style of ...") is
# "The target video is in ..."; one that has its article keeps it; one that ends in the word "look" or "style" gets no second one
STYLE_IN_RE = re.compile(r"in ", re.I)
STYLE_ART_RE = re.compile(r"(?:a|an|the|some) ", re.I)
STYLE_WORD_RE = re.compile(r"(?:^| )(?:look|style)$", re.I)


def style_opening(style, labels):
    """The line before [Shot 1]: the clip's style in words, and the style pictures' labels. '' with neither.
    The target video uses a cinematic live-action style. / ... uses a 35mm film look. / ... is in the style of a 1990s sitcom."""
    t, style = "", trim(style) if isinstance(style, str) else ""
    if style and STYLE_IN_RE.match(style):
        t = f"The target video is {style}."
    elif style:
        t = "The target video uses " + (style if STYLE_ART_RE.match(style) else art(style)) + ("" if STYLE_WORD_RE.search(style) else " style") + "."
    if labels:
        t += (" It follows" if t else "The target video follows") + f" the visual style of {listing(labels)}."
    return t


def detail_of(kw, j, a):
    """One of the SHORT_ORDER details of subject j, '' when not set."""
    if a == "position":  # (a value that is not text is no position: h3_ui.upgrade_vals drops it, as the editor does)
        p = kw.get(f"subj{j}_position", "(none)")
        return "" if not isinstance(p, str) or p in ("(none)", "") else p
    if a in ("attire", "appearance"):
        return strip(kw.get(f"subj{j}_{a}", ""))
    return cast_val(kw, j, a)


def detail_name(ident, a, x):
    """The short name that carries detail `a` with the value x: look and age go before the identity, the rest after."""
    if a in ("appearance", "age"):
        return f"the {x} {ident}"
    return f"the {ident} with {x}" if a == "hair" else f"the {ident} {x}"


def short_kind(kw, j, slots):
    """-> (the short name, which detail it carries or ''). "the woman" when nobody else in `slots` (the subjects with an
    identity) is a woman. Otherwise the first detail in SHORT_ORDER that this one has and whose name none of the other
    women could be given by any detail of theirs (look and age print alike: "the elderly woman"):
    the woman on the left / in a long red wool coat / with short black hair; the tall / middle-aged woman."""
    ident = strip(kw.get(f"subj{j}_identity", ""))
    same = [o for o in slots if o != j and strip(kw.get(f"subj{o}_identity", "")) == ident]
    if same:
        taken = {detail_name(ident, b, detail_of(kw, o, b)) for o in same for b in SHORT_ORDER if detail_of(kw, o, b)}
        for a in SHORT_ORDER:
            x = detail_of(kw, j, a)
            if x and detail_name(ident, a, x) not in taken:
                return detail_name(ident, a, x), a
    return f"the {ident}", ""


def short2(kw, j, slots):
    return short_kind(kw, j, slots)[0]


def pic_item(kw, j, slots):
    """-> (how someone who is in an input picture is named there, whether that ends in their position): the short
    name, with the position where the name does not carry it already. the woman on the left; the tall woman on the left"""
    nm, kind = short_kind(kw, j, slots)
    pos = detail_of(kw, j, "position")
    return (f"{nm} {pos}" if pos and kind != "position" else nm), bool(pos)


def same_name_notes(kw, slots):
    """The checker's sentences about subjects that the short names do not tell apart: any two whose names come out the
    same, and one of a kind left with the bare name while another of that kind has a detail."""
    out, done = [], []
    kinds = {j: short_kind(kw, j, slots) for j in slots}
    idents = {j: strip(kw.get(f"subj{j}_identity", "")) for j in slots}
    fix = "Give one of them a position or a different wardrobe."
    for a in slots:
        ident = idents[a]
        if ident in done:
            continue
        done.append(ident)
        group = [j for j in slots if idents[j] == ident]
        if len(group) < 2:
            continue
        for n, p in enumerate(group):
            for q in group[n + 1:]:
                if kinds[p][0] == kinds[q][0]:
                    out.append(f'Subject {p} and Subject {q} would both read "{kinds[p][0]}". {fix}')
        bare = [j for j in group if not kinds[j][1]]
        if len(bare) == 1:
            other = [j for j in group if j != bare[0]][0]
            out.append(f'Subject {bare[0]} reads "the {ident}", and Subject {other} is {art(ident)} too. '
                       f"Give Subject {bare[0]} a position or a different wardrobe.")
    for n, p in enumerate(slots):  # two of different kinds: "the tall woman" and a "tall woman" of a hand-edited options file
        for q in slots[n + 1:]:
            if idents[p] != idents[q] and kinds[p][0] == kinds[q][0]:
                out.append(f'Subject {p} and Subject {q} would both read "{kinds[p][0]}". {fix}')
    return out


def listing(items):
    """A and B; A, B and C; with a comma inside any item: A; B; and C."""
    items = list(items)
    if len(items) < 2:
        return "".join(items)
    if any(", " in x for x in items):
        return "; ".join(items[:-1]) + "; and " + items[-1]
    return ", ".join(items[:-1]) + " and " + items[-1]


def directed_action(get, i, j, action, present, name, named, notes):
    """Combine optional predicates for this shot only, matching directedAction in the editor."""
    def field(key):
        value = get(f"subj{j}_{key}")
        return value.strip() if isinstance(value, str) else ""

    gaze = field("gaze")
    match = re.fullmatch(r"Subject ([0-9]+)", gaze)
    if match:
        target = int(match[1])
        if target == j or target not in present:
            notes.append((False, f"Shot {i}: Subject {j} needs a different visible gaze target."))
            gaze = ""
        else:
            gaze = "looks at " + name(target, False)[0]
            named.add(target)
    if gaze and action.startswith("looks at ") and gaze != action:
        gaze = "then " + gaze
    orientation = field("orientation")
    if orientation and action == "faces the camera":
        action = ""
    parts = (action, orientation, field("posture"), field("movement"), field("gesture"),
             field("expression"), gaze, field("intensity"))
    return listing(dict.fromkeys(x for x in parts if x))


# --- flexible shots: fields only the editor saves, so a node saved before them keeps its text ---
BEATS = ("action", "action2", "action3")  # s{i}_subj{j}_*: what one subject does in a shot, in order
THEN = ", then "  # between two of them
NOW_FIELDS = ("attire", "state", "prop", "position")  # s{i}_subj{j}_now_*: what has changed about a subject since an earlier shot
TRANSITIONS = {"cross-dissolve": "the shot cross-dissolves to", "fade": "the shot fades to", "wipe": "the shot wipes to"}  # s{i}_trans
CUT = "the camera cuts to"


def beats_of(get, j):
    """The second and third thing subject j does in a shot (beatsOf in the editor), without their group names."""
    out = []
    for key in BEATS[1:]:
        value = get(f"subj{j}_{key}")
        out.append(strip(value) if isinstance(value, str) else "")
    return out


def now_phrase(get, j):
    """What has changed about subject j in this shot: "now in a yellow raincoat, looking exhausted" ("" when nothing has).
    The editor's nowPhrase() is the same."""
    out = []
    for key in NOW_FIELDS:
        value = get(f"subj{j}_now_{key}")
        value = strip(value) if isinstance(value, str) else ""
        if value in ("", "(none)"):
            continue
        out.append(value + " of the frame" if key == "position" else value)
    return ("now " + ", ".join(out)) if out else ""


MAX_BEATS = 8
BEAT_KINDS = ("action", "line", "camera", "enter", "exit", "sound")
BEAT_WHO = ("action", "enter", "exit")  # the kinds that are someone's
SIDES = ("left", "right")
DIGIT_RE = re.compile(r"[1-9]")


def shot_beats(kw, i):
    """The beats of shot i, in order, when the shot is written from its beat list (s{i}_beats is true): one dict per
    beat that has a kind. A beat is one thing that happens: an action, a line, the camera move, an entrance, an exit or
    a sound. The editor's shotBeats() is the same."""
    if kw.get(f"s{i}_beats") is not True:
        return []
    out = []
    for k in range(1, MAX_BEATS + 1):
        p = f"s{i}_b{k}_"
        kind = kw.get(p + "kind")
        if kind not in BEAT_KINDS:
            continue
        text = lambda key: kw.get(p + key) if isinstance(kw.get(p + key), str) else ""
        who = text("who")
        out.append({"k": k, "kind": kind, "who": int(who) if DIGIT_RE.fullmatch(who) else 0, "what": text("what"),
                    "toward": text("toward") or "(auto)", "join": text("join")})
    return out


OF_RE = re.compile(r"Subject ([1-9])")  # s{i}_of: a subject slot; any other text is the user's own words


def shot_of(value, i, present, name, named, notes):
    """Who or what shot i is a shot of, as it follows the framing ("a close-up of the woman"): a subject who is in the
    shot by their short name or label, or the user's own words. "" when nothing is set, and for a subject who is not in
    the shot (with a note). The editor's shotOf() is the same."""
    value = trim(one_line(value)) if isinstance(value, str) else ""
    m = OF_RE.fullmatch(value)
    if not m:
        return value
    j = int(m[1])
    if j not in present:
        notes.append((False, f"Shot {i} is a shot of Subject {j}, who isn't in this shot, so the framing names nobody."))
        return ""
    named.add(j)
    return name(j)


def transition_of(value):
    """How a shot after the first begins: a hard cut unless s{i}_trans names another transition (base guide 4.2)."""
    return TRANSITIONS.get(value, CUT) if isinstance(value, str) else CUT


def intro_groups(present, introduced, pic_of):
    """Who first appears together: of the subjects in a shot (`present`, in slot order) that no earlier text has
    named, those in the same input picture, and those in none (0), each as one group when there are two or more.
    -> [(picture or 0, [slots])], in the order of each group's first member."""
    groups = {}
    for j in present:
        if j not in introduced:
            groups.setdefault(pic_of(j) or 0, []).append(j)
    return [(k, g) for k, g in groups.items() if len(g) > 1]


def group_sentence(k, items, humans, relation="", formation=""):
    """The one sentence for a group that first appears together. k: their input picture, or 0 for people described in
    words; items: one text per member; humans: for each, whether they are a person.
      The three people shown in <Picture 1>[, old friends][, seated around a table], keep their appearance and clothing: A, B and C.
      A and B appear together[ as old friends][, side by side].
      Two people appear together[ as ...][, ...]: A, x; and B.      (when an item has a comma of its own)"""
    n = len(items)
    count = NUM_WORDS[n - 2] if 2 <= n < len(NUM_WORDS) + 2 else str(n)
    noun = "people" if all(humans) else "figures"
    if k:
        mid = "".join(", " + x for x in (relation, formation) if x)
        keep = "keep their appearance and clothing" if any(humans) else "keep their appearance"
        return f"The {count} {noun} shown in <Picture {k}>{mid + ',' if mid else ''} {keep}: {listing(items)}."
    tail = (f" as {relation}" if relation else "") + (f", {formation}" if formation else "")
    if any(", " in x for x in items):
        return f"{cap(count)} {noun} appear together{tail}: {listing(items)}."
    return f"{cap(listing(items))} appear together{tail}."


# ---- relation and formation: written into the clip's first group sentence, when the group's size fits ----
PAIR_RE = re.compile(r"an? ", re.I)  # a relation that starts with "a " or "an " names a pair: a couple, a parent and child
FORMATION_SIZE = {"facing each other": (2, 2), "standing in a line": (3, 3)}  # any other formation: two or more


def group_need(kind, value):
    """-> (at least, at most or None): how many people a relation or a formation is for."""
    if kind == "relation":
        return (2, 2) if PAIR_RE.match(value) else (2, None)
    return FORMATION_SIZE.get(value, (2, None))


def group_fits(kind, value, n):
    lo, hi = group_need(kind, value)
    return n >= lo and (hi is None or n <= hi)


def unwritten_note(kind, value, n=0, ref=False):
    """Why a relation or a formation is not in the prompt (never left out without a word). n: the size of the clip's first
    group, 0 when nobody first appears together with someone else; ref: Full reference, which has no group sentence."""
    if ref:
        return f'"{value}" isn\'t written: Full reference names its subjects one by one and has no sentence for people who appear together.'
    if not n:
        return f'"{value}" isn\'t written because nobody first appears together with someone else.'
    lo, hi = group_need(kind, value)
    count = NUM_WORDS[lo - 2] if 2 <= lo < len(NUM_WORDS) + 2 else str(lo)
    return f'"{value}" is for {count}{"" if lo == hi else " or more"} people, but {n} appear together, so it is not written.'


def group_words(kw):
    """-> [("relation", value), ("formation", value)] as set, trimmed; '' when not set or not text."""
    return [(k, trim(kw.get(k)) if isinstance(kw.get(k), str) else "") for k in ("relation", "formation")]


def extras_doing_default(c):
    return next((o for o in cast_options(c, "extras_doing") if trim(o)), CAST["extras_doing"][0])


def extras_sentence(kw, c, pic, others, shot=1, pic_shot=1):
    """Background people, who get no label and no speaker number: the sentence for shot `shot`, '' when it has none.
    pic: the mode's first input picture or 0; others: someone of the cast is in that picture; pic_shot: the shot that
    picture belongs to (1, or the last shot where it is the last frame). The other people of the picture are named in
    that shot; the people the list names are in Shot 1."""
    who, doing = kw.get("extras_who"), kw.get("extras_doing")
    who, doing = (trim(x) if isinstance(x, str) else "" for x in (who, doing))
    doing = doing or trim(extras_doing_default(c))
    if kw.get("extras_pic") is True and pic:
        return f"In the background, the {'other ' if others else ''}people shown in <Picture {pic}> {doing}." if shot == pic_shot else ""
    return f"In the background, {who} {doing}." if who and shot == 1 else ""


def field_label(k):
    """A field id as the editor names it (fieldLabel in builder.html): s2_lighting -> "Shot 2 lighting",
    subj1_appearance -> "Subject 1 appearance", snd_ambient -> "soundscape ambient"."""
    m = re.match(r"^s(\d+)_(?:subj(\d+)_)?(.+)$", k)
    if m:
        return f"Shot {m.group(1)} " + (f"Subject {m.group(2)} " if m.group(2) else "") + m.group(3).replace("_", " ")
    m = re.match(r"^subj(\d+)_(.+)$", k)
    if m:
        return f"Subject {m.group(1)} " + m.group(2).replace("_", " ")
    for pre, name in (("snd_", "soundscape "), ("mus_", "music ")):
        if k.startswith(pre):
            return name + k[len(pre):].replace("_", " ")
    return k.replace("_", " ")


SENTENCE_END = re.compile(r"[.!?]+[ \t\r\n]+")


def sentence_count(text):
    """Sentences in typed text, the same way the editor counts them: a run of . ! or ? followed by a space or a line
    break ends one, and whatever is left after the last one is one more."""
    text = text.strip(" \t\r\n")
    return len([x for x in SENTENCE_END.split(text) if x.strip(" \t\r\n")]) if text else 0


def snap32(x):
    return max(32, int(x / 32.0 + 0.5) * 32)  # round half up, same as the browser page


# --- wording 2: the editor node's own sizes. ASPECTS above stays as it is: it is the classic node's dropdown. ---
# Native sizes are the ASPECTS ones except the square, which is 768x768 here (1024x1024 is above the pixel budget).
# The draft sizes (about 0.4 and 0.3 megapixels, for quick tests) are my picks from before the Megapixels row: the
# editor no longer writes them (tier "draft"), and a node saved with one keeps its size. All multiples of 32.
SHAPES = ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9", "custom"]
SIZES = {"16:9": {"native": (1344, 768), "0.4": (832, 480), "0.3": (736, 416)},
         "9:16": {"native": (768, 1344), "0.4": (480, 832), "0.3": (416, 736)},
         "1:1": {"native": (768, 768), "0.4": (640, 640), "0.3": (576, 576)},
         "4:3": {"native": (1152, 864), "0.4": (736, 544), "0.3": (640, 480)},
         "3:4": {"native": (864, 1152), "0.4": (544, 736), "0.3": (480, 640)},
         "21:9": {"native": (1536, 640), "0.4": (960, 416), "0.3": (832, 352)}}
PIXEL_BUDGET = 1344 * 768  # the native size; a size above it gets a note


# Megapixels (tier "mp", with the number as text in "mp"): the sizes ComfyUI's Resolution Selector gives with its
# Multiple at 32, which is what the H3 guide says to keep. Its box takes 0.1 to 16, and one megapixel is 1024x1024 pixels.
MP_MIN, MP_MAX = 0.1, 16.0
RATIOS = {shape: tuple(int(n) for n in shape.split(":")) for shape in SIZES}


def megapixels_of(mp):
    """The megapixel number a state holds, kept within the selector's range, or None when it is not text that reads
    as a number (read as "wording" is: WORDING_RE). The editor's megapixelsOf() is the same."""
    x = wording_number(mp) if isinstance(mp, str) else None
    return None if x is None else min(MP_MAX, max(MP_MIN, x))


def mp_size(shape, x):
    """ResolutionSelector.execute of ComfyUI v0.47.0 (comfy_extras/nodes_resolution.py) with multiple 32: the same
    steps in the same order, and Python's round(), which sends an exact half to the even step. The editor's mpSize()
    is the same."""
    w_ratio, h_ratio = RATIOS[shape]
    scale = math.sqrt(x * 1024 * 1024 / (w_ratio * h_ratio))
    return round(w_ratio * scale / 32) * 32, round(h_ratio * scale / 32) * 32


def size_of(shape, tier, draft, mp=None):
    """(width, height), or None for a custom size (which ignores the tier). One default per field, for anything the
    editor never writes: shape "16:9", tier "native", draft "0.3"; and megapixels that are not a number give the
    native size. The editor's sizeOf() is the same."""
    if shape == "custom":
        return None
    shape = shape if isinstance(shape, str) and shape in SIZES else "16:9"
    row = SIZES[shape]
    if tier == "mp":
        x = megapixels_of(mp)
        return row["native"] if x is None else mp_size(shape, x)
    return row["native"] if tier != "draft" else row["0.4" if draft == "0.4" else "0.3"]


# What the new sockets (seconds, width, height) may ask for. ComfyUI's H3 nodes take up to 3600 frames, and the longest
# length on the 17k+5 grid within that is 3592; MAX_RESOLUTION is ComfyUI's own largest size (nodes.MAX_RESOLUTION).
MAX_SOCKET_FRAMES = 3592
MAX_RESOLUTION = 16384


def seconds_too_long(s):
    """Whether the seconds input asks for more frames than MAX_SOCKET_FRAMES (for a number above 0; any size of number)."""
    return s * 24 >= MAX_SOCKET_FRAMES + 0.5  # the same as floor(s * 24 + 0.5) > MAX_SOCKET_FRAMES, and safe for a huge whole number


def frames_from_seconds(s):
    """The seconds input as frames: 24 fps, rounded half up, then up to the 17k+5 grid (5 -> 124, 10 -> 243), and never
    more than MAX_SOCKET_FRAMES. None when it is not a number above 0."""
    if isinstance(s, bool) or not isinstance(s, (int, float)) or not 0 < s < math.inf:
        return None
    if seconds_too_long(s):
        return MAX_SOCKET_FRAMES
    return align_frames(math.floor(s * 24 + 0.5))


def socket_side(x, name, notes):
    """The width or height input as a size, or None when it is not connected or not a finite number (said in a note).
    A side above MAX_RESOLUTION is cut down to it, with a note; then multiples of 32, never below 32, as before."""
    if x is None:
        return None
    if isinstance(x, bool) or not isinstance(x, (int, float)) or x != x or not abs(x) < math.inf:
        notes.append((False, f"The {name} input isn't a number, so it is ignored."))
        return None
    if x > MAX_RESOLUTION:
        notes.append((False, f"The {name} input is above {MAX_RESOLUTION} (ComfyUI's largest size), so {MAX_RESOLUTION} is used."))
        x = MAX_RESOLUTION
    return snap32(max(x, 0))  # anything below 16 is 32 anyway; a huge negative whole number does not fit a float


# --- wording 2: shot cuts are saved as proportions of the clip, s{i}_cutp for shot i >= 2 ("0.5000") ---
CUTP_RE = re.compile(r"0\.[0-9]{4}")


def editor_max_shots(c):
    """How many shots the editor node allows: prompt_options.json "editor_max_shots" (a whole number from 1 to 9), or
    max(max_shots, 5) for an older file without it. "max_shots" itself is the classic node's widgets and stays.
    The editor's editorMaxShots() is the same."""
    x = c.get("editor_max_shots")
    if isinstance(x, (int, float)) and not isinstance(x, bool) and 1 <= x <= 9 and x == int(x):
        return int(x)
    return max(c["max_shots"], 5)


def cutp_of(value, i, shots):
    """Where shot i (2..shots) starts, as a proportion of the clip: the saved text when it is what the editor
    writes ("0." and four digits), otherwise the one default, even spacing. The editor's cutpOf() is the same."""
    if isinstance(value, str) and CUTP_RE.fullmatch(value):
        return float(value)
    return (i - 1) / shots


def cutp_text(p):
    """A proportion as it is saved: four decimals, rounded half up in whole numbers, kept within 0.0001..0.9999.
    The editor's cutpText() is the same."""
    q = math.floor(min(max(p, 0.0), 1.0) * 10000 + 0.5)
    return "0." + str(min(max(q, 1), 9999)).rjust(4, "0")


def cut_tenths(frames, ps):
    """Cut times in whole tenths of a second for a clip of `frames` frames, from the proportions `ps` (one per shot
    after the first): strictly rising and strictly inside the clip, whatever the proportions and the length are.
    Cuts that have no tenth left are dropped (the result is shorter than ps). The editor's cutTenths() is the same."""
    limit = (frames * 10 - 1) // 24  # the largest tenth strictly inside the clip
    n = min(len(ps), limit)
    out, prev = [], 0
    for k in range(n):
        x = math.floor(ps[k] * frames * 10 / 24 + 0.5)
        x = min(max(x, prev + 1), limit - (n - 1 - k))
        out.append(x)
        prev = x
    return out


def seconds_text(s):
    """Seconds for a note, to two places without trailing zeros: 10 -> "10", 7.5 -> "7.5". Round half up with
    floor(x + 0.5), then the shortest text of that number, as JavaScript's String() gives."""
    t = repr(math.floor(s * 100 + 0.5) / 100)
    return t[:-2] if t.endswith(".0") else t


def align_frames(n):
    """ComfyUI's align_frame_count(max(5, n)): round up to the model's 17k+5 frame grid."""
    n = max(5, int(n))
    return n + (5 - n % 17) % 17


def snap_len(n):
    """The custom length box: round up like ComfyUI, kept within 22..481 frames."""
    return min(max(align_frames(n), 22), 481)


def strip(v):
    return v.split(SEP, 1)[-1].strip() if v else ""


def cap(x):
    return x[:1].upper() + x[1:]


def art(x):
    return ("an " if x[:1].lower() in "aeiou" else "a ") + x


def art2(x):
    if not x or x.split()[0].lower() in ("a", "an", "the", "some"):
        return x
    return art(x)


def mmss(t):
    m, s = divmod(t, 60)
    return f"{int(m):02d}:{s:06.3f}"


def camera_phrase(motion, amp, speed):
    verb = MOTIONS[motion]
    if not verb:
        return ""
    adv = {"slow": " slowly", "fast": " quickly"}.get(speed, "")
    amt = {"small": " by a small amount", "large": " by a large amount"}.get(amp, "")
    return f"The camera{adv} {verb}{amt}."


STYLE_KEPT = "the visual style of {src} is applied to the target video."  # a style picture's retention line (ref-en 4.1): not "onto" itself


def explain(marker, label, src):
    return {
        "fully_preserved": f"{label} keeps the look defined by {src} exactly as it appears.",
        "partially_preserved": f"{label} keeps its identity and key features from {src}, while other details may change.",
        "attribute_transfer": f"selected attributes from {src} are transferred onto {label}.",
        "weak_reference": f"{src} is only a loose reference for {label}.",
    }[marker]


def check_free_text(where, text, notes, W=1):
    """Mistakes the ComfyUI H3 guide warns about, in text the user typed. W: the wording version."""
    m = NEG_RE.search(text)
    if m:
        notes.append((True, f'{where} says "{m.group(0)}". H3 runs without a negative prompt, so this can add the very thing '
                            "you want to exclude. Describe what should be there instead."))
    if QUOTED_SPEECH_RE.search(text) and W >= 2:  # wording 2 has a box for text that is seen in the picture
        notes.append((True, f"{where} looks like dialogue in quotation marks. Put a spoken line in the shot's dialogue lines "
                            "so it goes in <d> tags, and text that is seen in the picture in the shot's on-screen text box."))
    elif QUOTED_SPEECH_RE.search(text):
        notes.append((True, f"{where} looks like dialogue in quotation marks. Put spoken lines in a dialogue line so they go "
                            "in <d> tags; quotation marks are for on-screen text."))
    if RANGE_RE.search(text):
        notes.append((True, f"{where} has a time range. H3 wants single cut times: add a shot and set where it starts."))


class H3PromptBuilder:
    @classmethod
    def INPUT_TYPES(cls):
        c = cfg()
        S, ms = c["subjects"], c["subjects"]["max_subjects"]
        req = {"mode": (MODES,), "length_frames": (list(LENGTHS),),
               "custom_length": ("INT", {"default": 124, "min": 22, "max": 481, "step": 1}),
               "aspect": (list(ASPECTS),),
               "custom_width": ("INT", {"default": 1344, "min": 256, "max": 4096, "step": 32}),
               "custom_height": ("INT", {"default": 768, "min": 256, "max": 4096, "step": 32}),
               "shot_count": ("INT", {"default": 1, "min": 1, "max": c["max_shots"]}),
               "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFFFFFFFFFF, "control_after_generate": True}),
               "pick_mode": (PICK_MODES,),
               "random_scope": (SCOPES,),
               "check_level": (CHECKS,)}
        for n in range(1, 5):
            req[f"pic{n}_role"] = (PIC_ROLES,)
        req["video1_role"] = (VIDEO_ROLES,)
        for n in (1, 2):
            req[f"audio{n}_role"] = (AUDIO_ROLES,)
        req["task_1"] = (TASKS,)
        req["task_2"] = (["(none)"] + TASKS,)
        for i in range(1, c["max_shots"] + 1):
            p = f"s{i}_"
            if i > 1:
                req[p + "cut_time_s"] = ("FLOAT", {"default": 3.0 * (i - 1), "min": 0.1, "max": 20.0, "step": 0.1})
            req[p + "anchor"] = (PICS,)
            for k, opts in c["fields"].items():
                if k == "style" and i > 1:
                    continue
                req[p + k] = rl(opts_of(opts))
            for j in range(1, ms + 1):
                req[f"{p}subj{j}_here"] = ("BOOLEAN", {"default": True})
                req[f"{p}subj{j}_action"] = rl(flat(S["action"]))
            req[p + "motion"] = rl(MOTIONS)
            req[p + "amplitude"] = (AMPS,)
            req[p + "speed"] = (SPEEDS,)
            req[p + "speaker"] = (SPEAKERS,)
        for j in range(1, ms + 1):
            for a in ("identity",) + SUBJ_ATTRS:
                req[f"subj{j}_{a}"] = rl(flat(S.get(a, {})))
            req[f"subj{j}_source"] = (SOURCES,)
            req[f"subj{j}_retention"] = (RETENTION,)
        for grp, d in c["soundscape"].items():
            req["snd_" + grp] = rl(opts_of(d))
        req["silent_clip"] = ("BOOLEAN", {"default": False})
        for k, d in c["music"].items():
            req["mus_" + k] = rl(opts_of(d))
        req["no_music"] = ("BOOLEAN", {"default": False})
        opt = {"style_embedding": (embedding_list(),)}
        for i in range(1, c["max_shots"] + 1):
            opt[f"s{i}_extra"] = ("STRING", {"multiline": True, "default": ""})
            opt[f"s{i}_dialogue_lang"] = ("STRING", {"default": "English"})
            opt[f"s{i}_dialogue_line"] = ("STRING", {"multiline": True, "default": ""})
        opt["extra_soundscape"] = ("STRING", {"multiline": True, "default": ""})
        # added after v1 of this node: appended so saved classic workflows keep their positional widget values
        for n in range(5, MAX_PICS + 1):
            opt[f"pic{n}_role"] = (PIC_ROLES,)
        for k in range(2, MAX_VIDEOS + 1):
            opt[f"video{k}_role"] = (VIDEO_ROLES,)
        for k in range(1, MAX_VIDEOS + 1):
            opt[f"video{k}_soundtrack"] = (SOUNDTRACK,)
        for n in range(3, MAX_AUDIOS + 1):
            opt[f"audio{n}_role"] = (AUDIO_ROLES,)
        opt["length"] = ("INT", {"forceInput": True})  # socket only (e.g. from a duration expression); last so saved links keep slots
        # added for multi-subject scenes, after "length" so it keeps its slot
        for j in range(1, c["subjects"]["max_subjects"] + 1):
            opt[f"subj{j}_position"] = (POSITIONS,)
            opt[f"subj{j}_voice"] = (c.get("voices") or ["(none)"],)  # an older options file has no voices
        for i in range(1, c["max_shots"] + 1):
            for j in range(1, c["subjects"]["max_subjects"] + 1):
                opt[f"s{i}_subj{j}_target"] = (TARGETS,)
        return {"required": req, "optional": opt}

    RETURN_TYPES = ("STRING", "INT", "FLOAT", "STRING", "INT", "INT", "STRING")
    RETURN_NAMES = ("prompt", "length_frames", "duration_s", "random_picks", "width", "height", "warnings")
    FUNCTION = "build"
    CATEGORY = "utils/prompt"

    @classmethod
    def IS_CHANGED(cls, **kw):
        return options_mtime()

    # ---------------- random and step-through ----------------
    @staticmethod
    def resolve(kw, c, seed=0, everything=False, step=False, shot_count=None, wording=1, look=None, mode=None, cast_vary=()):
        """Fill in (random) fields. Random mode: weighted picks from a seeded RNG (same seed, same prompt).
        Step mode: the seed is an index into every combination of the varying fields, so seeds 0..N-1 give
        each combination exactly once. Subject options always stay within the subject's type.
        look (wording 2): the chosen look when random runs stay inside it. A field it governs is drawn from look_pool();
        a pool of one value is not drawn: the field keeps its value (h3_ui does not mark such a field random) and is not a pick.
        cast_vary (wording 2): the subj{j}_{CAST_ATTRS} fields marked to vary (h3_ui sends them of subjects that have an identity;
        one that holds (random) counts too). They keep their saved values in `kw`, so one that is not drawn stays as it is.
        One is drawn when it can change the prompt: the subject is a person, or may be drawn as one; it has two options
        or more (weight 0 does not count); and it is not one of PIC_UNWRITTEN of someone who is in an input picture of
        `mode`. It is drawn after the subject's four attributes, and only then, so a setup that marks none of them draws as
        it did before they had dice. Someone drawn as anything but a person gets "". The editor's castDice() is the same."""
        kw, varied = dict(kw), []
        S, ms = c["subjects"], c["subjects"]["max_subjects"]
        rng = random.Random(seed)
        shot_count = shot_count or c["max_shots"]

        def live(pairs, what):  # weight 0 means "never": leave it out of step-through too
            alive = [p for p in pairs if p[1] > 0]
            if pairs and not alive:
                raise ValueError(f"Every option for {what} has weight 0 in prompt_options.json, so a run can't pick one. "
                                 f"Give one option a weight above 0, or stop varying {what}.")
            return alive

        def wpick(pairs, what):
            pairs = [p for p in pairs if p[0] != RANDOM]
            if not pairs:
                return ""
            live(pairs, what)  # never draw an option of weight 0, even when it is the only kind left
            vals, ws = zip(*pairs)
            return rng.choices(vals, weights=ws)[0]

        def pool(pairs):  # wording 2: "(as in the picture)" is never drawn, even if the options file lists it
            if wording < 2:
                return pairs
            return [p for p in pairs if p[0] != AS_PIC] or [("", 1.0)]

        dims = []  # (count, apply(index)) for step mode

        # subjects: identity first, then attributes that fit its type
        for j in range(1, ms + 1):
            ik = f"subj{j}_identity"
            cur = kw.get(ik, "")
            id_var = cur == RANDOM or (everything and bool(cur))
            if id_var:
                fixed = [kw.get(f"subj{j}_{a}", "") for a in SUBJ_ATTRS]
                fixed = [x for x in fixed if x and x != RANDOM and SEP in x]
                grp = fixed[0].split(SEP)[0] if (fixed and not everything) else ""
                id_pairs = live([p for p in flat_pairs(S["identity"], blank=False) if not grp or p[0].startswith(grp + SEP)],
                                f"Subject {j} identity")
                if not id_pairs:
                    kind = f"{grp} identities" if grp else "identities"
                    raise ValueError(f"Subject {j} is set to vary its identity"
                                     + (f" among {grp} options" if grp else "")
                                     + f", but prompt_options.json has no {kind}. Pick an identity for Subject {j}, "
                                     + (f"or add {grp} identities to the options file." if grp else "or add identities to the options file."))
                varied.append(ik)
            else:
                id_pairs = [(cur, 1.0)]
            attr_var = {a: kw.get(f"subj{j}_{a}", "") == RANDOM or (everything and f"subj{j}_{a}" in kw) for a in SUBJ_ATTRS}

            def attr_pairs(ident, a, j=j, attr_var=attr_var):
                k = f"subj{j}_{a}"
                if not ident:
                    return [("", 1.0)]  # unused subject stays off
                if attr_var[a]:
                    t = ident.split(SEP)[0] if SEP in ident else ""
                    return live([p for p in flat_pairs(S.get(a, {})) if not p[0] or not t or p[0].startswith(t + SEP)],
                                f"Subject {j} {a}")
                return [(kw.get(k, ""), 1.0)]

            # wording 2: the cast's own dice, drawn after the four attributes and only when marked
            cast_pools = {}
            if wording >= 2 and cur and any(human_id(p[0]) for p in id_pairs):
                for a in CAST_ATTRS:
                    k = f"subj{j}_{a}"
                    if (k in cast_vary or kw.get(k) == RANDOM) and not (a in PIC_UNWRITTEN and pic_tied(kw, mode, j)):
                        pairs = [p for p in cast_pool(c, a) if p[1] > 0]  # weight 0 is never drawn; under two left: not drawn
                        if len(pairs) > 1:
                            cast_pools[a] = pairs
            for a in CAST_ATTRS:  # (random) with nothing to draw: nothing picked
                if wording >= 2 and a not in cast_pools and kw.get(f"subj{j}_{a}") == RANDOM:
                    kw[f"subj{j}_{a}"] = ""
            attrs = SUBJ_ATTRS + tuple(cast_pools)

            def cast_list(ident, a, cast_pools=cast_pools):
                return cast_pools[a] if human_id(ident) else [("", 1.0)]

            if not step:
                ident = wpick(id_pairs, f"Subject {j} identity") if id_var else cur
                kw[ik] = ident
                for a in SUBJ_ATTRS:
                    if attr_var[a] or not ident:
                        kw[f"subj{j}_{a}"] = wpick(attr_pairs(ident, a), f"Subject {j} {a}")
                for a in cast_pools:
                    kw[f"subj{j}_{a}"] = wpick(cast_list(ident, a), f"Subject {j} {a}")
            else:
                per_id = [(ident, [attr_pairs(ident, a) for a in SUBJ_ATTRS] + [cast_list(ident, a) for a in cast_pools]) for ident, _ in id_pairs]
                counts = []
                for _, lists in per_id:
                    n = 1
                    for lst in lists:
                        n *= max(1, len(lst))
                    counts.append(n)

                def apply(idx, j=j, ik=ik, per_id=per_id, counts=counts, attrs=attrs):
                    for (ident, lists), n in zip(per_id, counts):
                        if idx < n:
                            kw[ik] = ident
                            for a, lst in zip(attrs, lists):
                                kw[f"subj{j}_{a}"] = lst[idx % len(lst)][0] if lst else ""
                                idx //= max(1, len(lst))
                            return
                        idx -= n
                dims.append((sum(counts), apply))
            varied += [f"subj{j}_{a}" for a in SUBJ_ATTRS if attr_var[a] and (kw.get(ik) or id_var)]
            varied += [f"subj{j}_{a}" for a in cast_pools]

        # everything else, in a stable order
        order = []
        for i in range(1, shot_count + 1):  # fields of unused shots change nothing, so leave them alone
            p = f"s{i}_"
            order += [(p + k, pool(pairs_of(o))) for k, o in c["fields"].items()]
            order.append((p + "motion", [(m, 1.0) for m in MOTIONS]))
            order += [(f"{p}subj{j}_action", flat_pairs(S["action"])) for j in range(1, ms + 1)
                      if kw.get(f"subj{j}_identity") and kw.get(f"{p}subj{j}_here", True)]
        order += [("snd_" + k, pairs_of(d)) for k, d in c["soundscape"].items()]
        order += [("mus_" + k, pairs_of(d)) for k, d in c["music"].items()]
        for k, pairs in order:
            if k in kw and (kw[k] == RANDOM or everything):
                inside = look_pool(look, k, pairs) if wording >= 2 else None
                if inside and len(inside) == 1:  # the look leaves no choice: not drawn, not counted, left as it is
                    if kw[k] == RANDOM:  # no saved value to keep (h3_ui never sends this)
                        kw[k] = inside[0][0]
                    continue
                pairs = inside or pairs
                varied.append(k)
                what = field_label(k)
                if not step:
                    kw[k] = wpick(pairs, what)
                else:
                    pairs = live(pairs, what)

                    def apply(idx, k=k, pairs=pairs):
                        kw[k] = pairs[idx][0]
                    dims.append((max(1, len(pairs)), apply))

        info = ""
        if step:
            total = 1
            for n, _ in dims:
                total *= n
            idx = seed % total
            for n, apply in reversed(dims):  # the last field changes fastest
                apply(idx % n)
                idx //= n
            info = f"combination {seed % total + 1:,} of {total:,}" + (" (seed has wrapped around)" if seed >= total else "")
        picks = [f"{k} = {strip(kw.get(k, '')) or '(none)'}" for k in dict.fromkeys(varied)]
        return kw, picks, info

    # ---------------- build ----------------
    def build(self, mode, length_frames, shot_count, **kw):
        c = cfg_for(kw.pop("packs", None))  # the builder node's extra option packs (h3_ui); the classic node sends none
        notes = []  # (blocking, message)
        # Only the editor node sends "wording". Every rule added by the redesign sits behind `if W >= 2`, so the
        # classic node and states saved before it (W == 1) keep their text; tests/test_baseline.py pins that.
        W = wording_of(kw.pop("wording", 1))
        ref_max = kw.pop("refsize", None) == "max"  # the editor node's Reference size (h3_ui), for a note only
        level = kw.pop("check_level", CHECKS[0])
        seed = int(kw.pop("seed", 0))
        scope = kw.pop("random_scope", SCOPES[0])
        step = kw.pop("pick_mode", PICK_MODES[0]) == PICK_MODES[1]
        # wording 2: the editor's look and its "Shuffle stays within the look" switch (on unless it is false). They are
        # settings of the random draws only; the classic node never sends them.
        look, look_dice = kw.pop("look", None), kw.pop("lookDice", True)
        look = look_of(c, look) if W >= 2 and look_dice is not False else None
        typed = kw.pop("typed", ())  # the fields that hold the user's own words instead of an option (h3_ui): checked as typed text
        cast_vary = kw.pop("cast_vary", ())  # wording 2: the cast fields marked to vary (h3_ui); their values stay in kw
        kw, picks, info = self.resolve(kw, c, seed, scope == SCOPES[1], step, shot_count, W, look, mode, cast_vary if W >= 2 else ())
        picks_txt = "\n".join(([info] if info else []) + picks) if (picks or info) else "(nothing set to random)"

        # size and length. The length socket wins over the seconds socket, which wins over the node's own length.
        # "seconds", "width" and "height" are sockets of the editor node only (h3_ui.run); the classic node never sends them.
        wired = kw.pop("length", None)
        wired_s = kw.pop("seconds", None)
        from_s = frames_from_seconds(wired_s) if wired is None else None
        if wired_s is not None and wired is None and from_s is None:
            notes.append((False, "The seconds input isn't a number above 0, so it is ignored."))
        frames = LENGTHS.get(length_frames)
        if frames is None:
            want = int(kw.pop("custom_length", 124))
            frames = snap_len(want)
            if frames != want and wired is None and from_s is None:
                notes.append((False, f"Custom length {want} snapped to {frames} frames (lengths must be 17k+5)."))
        else:
            kw.pop("custom_length", None)
        if wired is not None or from_s is not None:
            if wired is not None:
                own, frames = frames, align_frames(wired)
                msg = f"Length comes from the length input: {frames} frames"
                msg += "; the seconds input is ignored." if wired_s is not None else "."
            else:
                own, frames = frames, from_s
                if seconds_too_long(wired_s):
                    msg = f"The seconds input is above the H3 node's limit of 3600 frames, so the length is {frames} frames."
                else:
                    msg = f"Length comes from the seconds input: {seconds_text(wired_s)} s -> {frames} frames."
            if own != frames and W < 2:  # cut times were typed against the node's own length (wording 2 places them for the real one)
                msg += f" This node's own length is {own} frames, and shot cut times were placed for that length."
            notes.append((False, msg))
        aspect = kw.pop("aspect", next(iter(ASPECTS)))
        cw, ch = int(kw.pop("custom_width", 1344)), int(kw.pop("custom_height", 768))
        shape, tier, draft, mp = kw.pop("shape", None), kw.pop("tier", None), kw.pop("draft", None), kw.pop("mp", None)
        # wording 2: the editor's shape, tier, draft size and megapixels (h3_ui.upgrade_vals fills the shape from an old aspect)
        wh = size_of(shape, tier, draft, mp) if W >= 2 else ASPECTS.get(aspect)
        if wh is None:
            wh = (snap32(cw), snap32(ch))
            if wh != (cw, ch):
                notes.append((False, f"Custom size {cw}×{ch} snapped to {wh[0]}×{wh[1]} (sizes must be multiples of 32)."))
        width, height = wh
        # a wired side replaces that side of the size
        sides = [socket_side(kw.pop(k, None), k, notes) for k in ("width", "height")]
        if sides != [None, None]:
            width, height = sides[0] or width, sides[1] or height
            notes.append((False, f"Size comes from the width/height inputs: {width}×{height}."))
        if W >= 2 and width * height > PIXEL_BUDGET:
            notes.append((False, f"{width}×{height} is above H3's pixel budget (1344×768 = 1,032,192 pixels)."))
        if frames > 362:
            notes.append((False, "Longer than H3's trained range (~124–362 frames); untested."))
        dur = frames / FPS
        cuts = []
        if W >= 2:  # cut times follow the real length; a shot that has no tenth of a second left is not written
            asked = shot_count
            cuts = cut_tenths(frames, [cutp_of(kw.get(f"s{i}_cutp"), i, asked) for i in range(2, asked + 1)])
            shot_count = len(cuts) + 1
            if shot_count < asked:
                notes.append((True, f"The clip is too short for {asked} shots; only {shot_count} are written."))
            for i in range(1, shot_count + 1):  # in 240ths of a second, so the last shot is exact too
                if (cuts[i - 1] * 24 if i < shot_count else frames * 10) - (cuts[i - 2] * 24 if i > 1 else 0) < 240:
                    notes.append((False, f"Shot {i} lasts under 1 second."))
        ms = c["subjects"]["max_subjects"]
        ref = mode == "ref2va"
        pic_role = {n: kw.get(f"pic{n}_role", "(unused)") for n in range(1, MAX_PICS + 1)}
        emb = kw.get("style_embedding", "(none)") or "(none)"

        if level != CHECKS[2]:
            for i in range(1, shot_count + 1):
                check_free_text(f"Shot {i} extra text", kw.get(f"s{i}_extra", ""), notes, W)
            check_free_text("Extra soundscape", kw.get("extra_soundscape", ""), notes, W)
            for k in typed if W >= 2 else ():
                if isinstance(kw.get(k), str):
                    check_free_text(field_label(k), kw[k], notes, W)
            if mode == "fl2va" and shot_count > 1:
                notes.append((False, "First + last (fl2va) usually uses a single shot, per the official guide."))

        slots = [j for j in range(1, ms + 1) if strip(kw.get(f"subj{j}_identity", ""))]
        label_of = {j: n for n, j in enumerate(slots, 1)}

        def desc_full(j):
            at = {a: strip(kw.get(f"subj{j}_{a}", "")) for a in SUBJ_ATTRS}
            ident = strip(kw.get(f"subj{j}_identity", ""))
            t = art2(" ".join(x for x in (at["appearance"], ident) if x))
            if at["attire"]:
                t += " " + at["attire"]
            return t + "".join(", " + x for x in (at["state"], at["prop"]) if x)

        frame_pics = FRAME_PICS.get(mode, [])

        def pos_of(j):
            if W >= 2:
                return detail_of(kw, j, "position")
            p = kw.get(f"subj{j}_position", "(none)")
            return "" if p in ("(none)", "") else p

        def pic_of(j):
            return pic_tied(kw, mode, j)

        def short(j):
            if W >= 2:  # a detail only when someone else has the same identity
                return short2(kw, j, slots)
            return " ".join(x for x in ("the", strip(kw.get(f"subj{j}_identity", "")), pos_of(j)) if x)

        def short_or_label(j):
            """Subject j as a framing names them: the label in Full reference, otherwise the short name."""
            return f"<Subject {label_of[j]}>" if ref else short(j)

        def worded(j):
            """Wording 3: subject j's body is described in words, not taken from an input picture or a reference source."""
            src = kw.get(f"subj{j}_source", "(none)")
            return not pic_of(j) and not (ref and isinstance(src, str) and src.startswith(("Picture", "Video")))

        def describe(j):
            return full2(kw, j, W) if W >= 2 else desc_full(j)

        def name(j, own=True):
            """(text, comma before the verb): <Subject N> in Full reference; otherwise the first mention once per
            clip, then the short name. own: this opens the subject's own sentence (not someone's action toward them)."""
            if ref:
                if W >= 2 and own and j not in introduced:  # the label is described where it first appears (guide 5.3)
                    introduced.add(j)
                    who, more = ref_first(kw, j, W)
                    rest = [x for x in [who] + more if x]
                    return f"<Subject {label_of[j]}>" + "".join(", " + x for x in rest), bool(rest)
                return f"<Subject {label_of[j]}>", False
            if j in introduced:
                if own and j in fresh:  # wording 2: named by a picture's group sentence, and this is their own first sentence
                    fresh.discard(j)
                    extra = live2(kw, j)
                    return short(j) + "".join(", " + x for x in extra), bool(extra)
                return short(j), False
            introduced.add(j)
            ident, pos, k = strip(kw.get(f"subj{j}_identity", "")), pos_of(j), pic_of(j)
            if k and W >= 2:  # by the short name, so that two of a kind are told apart from the first mention on
                t, placed = pic_item(kw, j, slots)
                extra = live2(kw, j)
                return t + (f" of <Picture {k}>" if placed else f" shown in <Picture {k}>") + "".join(", " + x for x in extra), bool(extra)
            if k:
                t = f"the {ident} {pos} of <Picture {k}>" if pos else f"the {ident} shown in <Picture {k}>"
                extra = [x for x in (strip(kw.get(f"subj{j}_{a}", "")) for a in ("state", "prop")) if x]
                return t + "".join(", " + x for x in extra), bool(extra)
            t = describe(j)
            comma = ", " in t or " in the " in t
            if pos:
                t, comma = t + f", {pos} of the frame", True
            return t, comma

        if level != CHECKS[2]:
            if W >= 3:  # a pile of look details on top of a body set in words
                notes += [(False, m) for m in (look_note(kw, j, W) for j in slots if worded(j)) if m]
            if W >= 4 and ref:  # look fields that a reference holds back
                notes += [(False, m) for m in (held_note(kw, j, W, ref_max) for j in slots) if m]
            if W >= 2 and not ref:  # the short names carry any detail that tells two apart, not only a position
                notes += [(True, m) for m in same_name_notes(kw, slots)]
            for a_i, a in enumerate(slots if W < 2 or ref else []):
                for b in slots[a_i + 1:]:
                    ident, pa, pb = strip(kw.get(f"subj{a}_identity", "")), pos_of(a), pos_of(b)
                    if ident != strip(kw.get(f"subj{b}_identity", "")) or (pa and pb and pa != pb):
                        continue
                    where = ""
                    if ref:
                        src = kw.get(f"subj{a}_source", "(none)")
                        if src == "(none)" or src != kw.get(f"subj{b}_source", "(none)"):
                            continue
                        where = f" from <{src}>"
                    if pa == pb:
                        notes.append((True, f'Subject {a} and Subject {b} are both "{ident}"{where} with the same position, '
                                            "so H3 can't tell them apart. Set a different position for each."))
                    else:
                        notes.append((True, f'Subject {a} and Subject {b} are both "{ident}"{where}, but only one has a '
                                            "position, so H3 can't tell them apart. Set a position for each."))
            if frame_pics:
                have = " and ".join(f"<Picture {k}>" for k in frame_pics)
                either = " or ".join(f"<Picture {k}>" for k in frame_pics)
                for j in slots:
                    src = kw.get(f"subj{j}_source", "(none)")
                    if src in ("(none)", ""):
                        if j != 1:
                            notes.append((False, f"Subject {j} has no source, so it's written as someone new to the scene. "
                                                 f"If they're already in {either}, set their source to that picture."))
                    elif pic_number(src) not in frame_pics:
                        if j == 1:
                            notes.append((False, f"Subject 1's source <{src}> isn't in {mode}, so they stay tied to <Picture 1>."))
                        else:
                            notes.append((True, f"Subject {j} comes from <{src}>, but {mode} only has {have}."))

        # ---- shots ----
        shots, last_cut, introduced, voiced, fresh = [], 0.0, set(), set(), set()
        style1 = ""  # wording 2, Full reference: shot 1's style, which is written before [Shot 1]
        grouped = False  # the clip's first group sentence is written: it carries the relation and the formation
        checking = level != CHECKS[2]
        nums = speaker_numbers(kw, shot_count, slots, checking) if W >= 2 else {}
        timbre = timbres(kw, slots) if W >= 2 and ref else {}  # Full reference: audio files bound to a speaker
        for i in range(1, shot_count + 1):
            p = f"s{i}_"
            g = lambda k: kw.get(p + k, "")
            if i > 1 and W >= 2:
                last_cut = cuts[i - 2] / 10
            elif i > 1:
                ct = float(g("cut_time_s"))
                if ct <= last_cut or ct >= dur:
                    raise ValueError(f"Shot {i}: cut time {ct}s must be > previous cut ({last_cut}s) and < clip length ({secs(dur)}s)")
                last_cut = ct
            comp, style, place = g("composition"), g("style"), g("setting")
            tod, atmo, light = g("time_of_day"), g("atmosphere"), g("lighting")
            if W >= 2:  # "(as in the picture)": the field adds no text; without an input picture it needs a value
                for what in ("style",) * (i == 1) + PIC_KINDS[1:]:
                    if g(what) == AS_PIC and not frame_pics and checking:
                        notes.append((True, f'Shot {i} {what.replace("_", " ")} is "{AS_PIC}", but {mode} has no input picture. Pick a value.'))
                comp, style, place, tod, atmo, light = ("" if x == AS_PIC else x for x in (comp, style, place, tod, atmo, light))
            env = ", ".join(x for x in [place, tod, g("weather"), atmo, light] if x)
            env = (env + ".") if env else ""
            subs = []
            present = [j for j in slots if g(f"subj{j}_here")]
            before = set(introduced)  # wording 3: who an earlier shot has named, whose body this shot says again
            named, bare = set(), []  # wording 2: who this shot names; the names of those it has nothing new to say about
            beats = shot_beats(kw, i) if W >= 2 else []  # the shot is written from its beat list
            beat_people = {b["who"] for b in beats if b["kind"] in BEAT_WHO and b["who"] in present}
            entering, first = set(), set()  # who comes into the shot: their first beat is an entrance, so they are not there at its start
            for b in beats:
                if b["kind"] in BEAT_WHO and b["who"] in present and b["who"] not in first:
                    first.add(b["who"])
                    if b["kind"] == "enter":
                        entering.add(b["who"])
            if W >= 2 and not ref:  # one sentence for those who first appear together, ahead of their own sentences
                for k, members in intro_groups([j for j in present if j not in entering], introduced, pic_of):
                    items = []
                    for j in members:
                        pos = pos_of(j)
                        items.append(pic_item(kw, j, slots)[0] if k else full2(kw, j, W) + (f", {pos} of the frame" if pos else ""))
                    words = []  # the relation and the formation: in the clip's first group sentence, when its size fits
                    for kind, x in ([] if grouped else group_words(kw)):
                        ok = not x or group_fits(kind, x, len(members))
                        words.append(x if ok else "")
                        if not ok and checking:
                            notes.append((False, unwritten_note(kind, x, len(members))))
                    grouped = True
                    subs.append(group_sentence(k, items, [is_human(kw, j) for j in members], *words))
                    introduced.update(members)
                    named.update(members)
                    if k:
                        fresh.update(members)
            for j in present:
                if j in beat_people:  # their sentences come from the beats
                    continue
                known = j in introduced
                txt, comma = name(j)
                if j in before and has_body(kw, j, W) and worded(j):  # wording 3: the body again, in every later shot
                    txt, comma = txt + ", still " + body3(kw, j), True
                act = "" if beats else strip(g(f"subj{j}_action"))  # (with a beat list, actions are beats)
                then = beats_of(g, j) if W >= 2 and not beats else []  # what they do after that, in order
                if W >= 2 and j in present:
                    now = now_phrase(g, j)
                    if now and j in before:  # what has changed since an earlier shot
                        txt, comma = txt + ", " + now, True
                    elif now and checking:
                        notes.append((False, f"Shot {i}: Subject {j}'s changes are left out, because this is the first shot they are in."))
                if any("the other subject" in a for a in [act] + then):
                    who, tgt, others = None, g(f"subj{j}_target") or "(auto)", [k for k in present if k != j]
                    if tgt == "(auto)":
                        if len(others) == 1:
                            who = others[0]
                        elif others:
                            notes.append((True, f'Shot {i}: Subject {j}\'s action points at "the other subject", but '
                                                f"{len(others)} other subjects are in this shot. Pick who it's toward."))
                        else:
                            notes.append((True, f'Shot {i}: Subject {j}\'s action points at "the other subject", but '
                                                "nobody else is in this shot."))
                    else:
                        k = int(tgt.split()[1])
                        if k == j:
                            notes.append((True, f"Shot {i}: Subject {j}'s action is toward themselves."))
                        elif k not in slots:
                            notes.append((True, f"Shot {i}: Subject {j}'s action is toward Subject {k}, who has no identity."))
                        else:
                            who = k
                            if k not in present:
                                notes.append((True, f"Shot {i}: Subject {j}'s action is toward Subject {k}, who isn't in this shot."))
                    if who:
                        other = name(who, False)[0]
                        act = act.replace("the other subject", other)
                        then = [a.replace("the other subject", other) for a in then]
                        named.add(who)
                if W >= 2:
                    act = directed_action(g, i, j, act, present, name, named, notes)
                    act = THEN.join(a for a in [act] + then if a)
                if W >= 2 and known and not act and not comma:  # introduced already and nothing new: no "is present in the scene"
                    bare.append(txt)
                    continue
                named.add(j)
                subs.append(cap((txt + ("," if comma else "") + " " + (act or "is present in the scene")).strip()) + ".")
            # ---- the beats: what happens in the shot, in its order. A line beat is filled in below, when the lines are written.
            beat_parts, cam_beat = [], False
            if beats:
                opened, directed, cur = set(), set(), None  # cur: [the sentence so far, its kind, whose it is]
                cam = camera_phrase(g("motion"), g("amplitude"), g("speed"))

                def who_text(j):
                    """Subject j at the head of a clause: on their first beat of the shot as a subject sentence opens
                    (described where they first appear; what has changed about them), after that by name."""
                    if j in opened:
                        return name(j, False)[0], False
                    opened.add(j)
                    txt, comma = name(j)
                    if j in before and has_body(kw, j, W) and worded(j):
                        txt, comma = txt + ", still " + body3(kw, j), True
                    now = now_phrase(g, j)
                    if now and j in before:
                        txt, comma = txt + ", " + now, True
                    elif now and checking:
                        notes.append((False, f"Shot {i}: Subject {j}'s changes are left out, because this is the first shot they are in."))
                    return txt, comma

                for b in beats:
                    k, kind, j, join = b["k"], b["kind"], b["who"], b["join"]
                    if kind == "line":
                        if cur:
                            beat_parts.append(cap(cur[0]) + ".")
                        cur = None
                        beat_parts.append(("line", int(b["what"]) if DIGIT_RE.fullmatch(b["what"]) else 0))
                        continue
                    if kind == "sound":
                        text = trim(one_line(b["what"]))
                        if not text:
                            continue
                        if checking:
                            check_free_text(f"Shot {i}, beat {k}", text, notes, W)
                        if cur:
                            beat_parts.append(cap(cur[0]) + ".")
                        cur = None
                        beat_parts.append(cap(text) if text[-1] in ".!?" else cap(text) + ".")
                        continue
                    if kind == "camera":
                        if not cam or cam_beat:  # no camera move is set, or it is written already
                            continue
                        cam_beat = True
                        if join == "while" and cur:
                            cur[0] += " while t" + cam[1:-1]
                        else:
                            if cur:
                                beat_parts.append(cap(cur[0]) + ".")
                            cur = [cam[:-1], "camera", 0]
                        continue
                    if j not in present:
                        if checking:
                            notes.append((False, f"Shot {i}, beat {k}: Subject {j} isn't in this shot, so the beat is left out."
                                          if j else f"Shot {i}, beat {k} has nobody to do it, so it is left out."))
                        continue
                    if kind == "action":
                        verb = strip(b["what"])
                        if "the other subject" in verb:
                            who, others = None, [x for x in present if x != j]
                            m = re.fullmatch(r"Subject ([1-9])", b["toward"])
                            if m and int(m[1]) != j and int(m[1]) in present:
                                who = int(m[1])
                            elif not m and len(others) == 1:
                                who = others[0]
                            if who:
                                verb = verb.replace("the other subject", name(who, False)[0])
                                named.add(who)
                            else:
                                notes.append((True, f'Shot {i}, beat {k}: the action points at "the other subject". '
                                                    "Pick someone else in this shot for it to be toward."))
                        if j not in directed:  # their directions (gaze, posture ...) go with their first action
                            directed.add(j)
                            verb = directed_action(g, i, j, verb, present, name, named, notes)
                        if not verb:
                            continue
                    else:
                        side = b["what"] if b["what"] in SIDES else ""
                        verb = ("enters" + (f" from the {side}" if side else "")) if kind == "enter" else ("exits the frame" + (f" to the {side}" if side else ""))
                    named.add(j)
                    if join == "then" and cur and cur[1] in BEAT_WHO and cur[2] == j:  # the same person goes on
                        cur[0] += THEN + verb
                        continue
                    txt, comma = who_text(j)
                    clause = txt + ("," if comma else "") + " " + verb
                    if join == "while" and cur:
                        cur[0] += (" as " if cur[1] == "camera" else " while ") + clause
                        cur[1], cur[2] = kind, j
                    else:
                        if cur:
                            beat_parts.append(cap(cur[0]) + ".")
                        cur = [clause, kind, j]
                if cur:
                    beat_parts.append(cap(cur[0]) + ".")
            of = shot_of(g("of"), i, present, short_or_label, named, notes if checking else []) if W >= 2 else ""
            if bare and not named.intersection(present) and not any(j in present for _, ids, _ in shot_lines(kw, i, slots, checking, []) for j in ids):
                subs.append(f"The shot shows {listing(bare)}.")  # nobody in it is named otherwise: one sentence says who it shows
            if W >= 2:  # background extras: the last of the subject sentences, in Shot 1 or in the shot their picture belongs to
                fp1 = frame_pics[0] if frame_pics else 0
                subs.append(extras_sentence(kw, c, fp1, any(pic_of(j) == fp1 for j in slots), i, shot_count if mode == "l2va" else 1))
            if i == 1:
                if W >= 2 and ref:  # Full reference states the style before [Shot 1] (style_opening)
                    style1, style = style, ""
                framed = (comp or "shot") + " of " + of if of else comp
                head = ((cap(style) + ". ") if style else "") + (cap(art(framed) if of and not comp else framed) + ": " if framed else "")
                if emb != "(none)":
                    head = f"embedding:{emb} " + head  # my placement: first thing in Shot 1, space-separated
            else:
                head = f"At {mmss(last_cut)}, {transition_of(g('trans')) if W >= 2 else CUT} " + ((art((comp or "shot") + " of " + of) + ": ") if of else (art(comp) + ": ") if comp else "a new view: ")
            if W >= 2 and not env and head.endswith(": "):  # nothing follows the framing (the place left to the picture): a full stop
                head = head[:-2] + ". "
            if env and not head.rstrip().endswith(":"):
                env = cap(env)
            anchor = g("anchor")
            anc = ""
            if ref and anchor.startswith("Picture"):
                anc = f"The shot begins from <{anchor}>." if W >= 2 else f"This shot opens on the frame shown in <{anchor}>."
                if pic_role[int(anchor.split()[1])] != "frame anchor" and level != CHECKS[2]:
                    notes.append((True, f"Shot {i} opens on <{anchor}>, but that picture's role isn't \"frame anchor\"."))
            tail = "The final frame matches <Picture 1>." if (mode == "l2va" and i == shot_count) else ""
            if W >= 2 and mode == "fl2va" and i == shot_count:
                tail = "The final frame matches <Picture 2>."  # my wording, after the l2va sentence
            ost = ""
            if W >= 2:  # on-screen text: after the frame-anchor sentence, before the camera
                on = kw.get(f"s{i}_ost_on")
                ost = onscreen_sentence(kw.get(f"s{i}_ost"), on if isinstance(on, str) and on else onscreen_options(c)[0],
                                        f"Shot {i} on-screen text", notes if checking else [])
            body = " ".join(x for x in [env] + subs if x)
            if W >= 2 and not body:  # (no space left over before the next sentence)
                head = head.rstrip(" ")
            parts = [head + body, anc, ost,
                     camera_phrase(g("motion"), g("amplitude"), g("speed")), kw.get(f"s{i}_extra", "").strip()]
            said = {}  # the sentence of each written line, by its number
            if W >= 2:  # conversations: new fields only (h3_ui.upgrade_vals fills them from the old ones)
                spoken = 0  # the words of the shot's lines (inside <d>, the language tag not counted)
                for k, ids, text in shot_lines(kw, i, slots, checking, notes):
                    spoken += len(WORD_RE.findall(text))
                    pk = f"s{i}_l{k}_"
                    off, lang, verb = kw.get(pk + "off") is True, kw.get(pk + "lang"), kw.get(pk + "verb")
                    lang = (one_line(lang) if isinstance(lang, str) else "") or "English"
                    verb = verb if isinstance(verb, str) and verb in VERBS else "says"
                    ids = sorted(ids, key=nums.get)
                    tone = kw.get(pk + "tone")  # how the line is said: typed text
                    tone = trim(one_line(tone)) if isinstance(tone, str) else ""
                    if tone and checking:
                        check_free_text(f"Shot {i}, line {k} delivery", tone, notes, W)
                    if not off:  # for a voiceover it is no problem that the speaker is out of the shot
                        for j in ids:
                            if j not in present:
                                notes.append((False, f"Shot {i}, line {k}: Subject {j} speaks but isn't in this shot. "
                                                     "Tick them in, or make the line an off-screen voiceover."))
                    voice = accent = tb = ""
                    if len(ids) == 1 and not (ref and off):  # that sentence has no place for a voice, so it waits
                        if ids[0] not in voiced:  # the voice and the accent go on a speaker's first line only
                            voice = kw.get(f"subj{ids[0]}_voice", "(none)")
                            voice = "" if voice in ("(none)", "") or not isinstance(voice, str) else voice
                            accent = cast_val(kw, ids[0], "accent")
                            tb = timbre.get(ids[0], "")
                        voiced.add(ids[0])
                    said[k] = line_sentence([f"<Subject {label_of[j]}>" if ref else short(j) for j in ids],
                                               [nums[j] for j in ids], verb, off,
                                               subst(c["dialogue_format"], {"lang": lang, "line": text}),
                                               voice, ref, all(j in present for j in ids), accent, tb, tone)
                if beats:  # the beats in their order, each line where its beat is; a line with no beat follows them
                    placed = []
                    for q, b in enumerate(beat_parts):  # (a line is written once, at its first beat)
                        if isinstance(b, tuple):
                            beat_parts[q] = "" if b[1] in placed else said.get(b[1], "")
                            placed.append(b[1])
                    parts = parts[:3] + beat_parts + \
                        ([] if cam_beat else parts[3:4]) + parts[4:] + [t for k, t in said.items() if k not in placed]
                else:
                    parts += list(said.values())
                span = (cuts[i - 1] * 24 if i < shot_count else frames * 10) - (cuts[i - 2] * 24 if i > 1 else 0)  # in 240ths of a second
                if spoken * 96 > span:  # more than 2.5 words a second: the lines can't be said in the shot
                    tenths = (span * 10 + 120) // 240
                    notes.append((False, f"Shot {i} has {spoken} spoken words in {tenths // 10}.{tenths % 10} s; about {span // 96} fit at "
                                         "2.5 words a second. Shorten the lines, give one to another shot or make the shot longer."))
            else:  # wording 1: one line per shot, the slot number printed
                line = kw.get(f"s{i}_dialogue_line", "").strip()
                spk = g("speaker")
                if line and level != CHECKS[2]:
                    if len(line) > 1 and line[0] in "\"“'" and line[-1] in "\"”'":
                        line = line[1:-1].strip()
                        notes.append((False, f"Shot {i}: removed the quotation marks around the spoken line (the <d> tag marks it)."))
                    if "..." in line or "…" in line:
                        notes.append((True, f"Shot {i}: the spoken line has an ellipsis, which can make speech harder to understand. End with . ? or !"))
                    if EMOJI_RE.search(line):
                        notes.append((True, f"Shot {i}: the spoken line has an emoji, which can make speech harder to understand."))
                    if line and line[-1] not in ".?!":
                        line = line.rstrip(",;: ") + "."
                        notes.append((False, f"Shot {i}: added a full stop to the end of the spoken line."))
                    if spk.startswith("("):
                        notes.append((True, f"Shot {i} has a spoken line but no speaker, so the line is left out."))
                if line and not spk.startswith("("):
                    lang = kw.get(f"s{i}_dialogue_lang", "English") or "English"
                    tag = c["dialogue_format"].format(lang=lang, line=line)
                    ids = [int(x[1:]) for x in spk.split(",")]
                    for sj in ids:
                        if sj not in slots:
                            notes.append((True, f"Shot {i}: S{sj} speaks, but Subject {sj} has no identity."))
                        elif not g(f"subj{sj}_here"):
                            notes.append((False, f"Shot {i}: S{sj} speaks, but Subject {sj} isn't in this shot. Tick them in, "
                                                 "or say in the extra text that the voice is off-screen."))
                    names = [f"<Subject {label_of[sj]}>" if ref else short(sj) for sj in ids if sj in slots]
                    voice = ""
                    if len(ids) == 1 and ids[0] in slots:
                        if ids[0] not in voiced:  # the voice goes on a speaker's first line only
                            voice = kw.get(f"subj{ids[0]}_voice", "(none)")
                            voice = "" if voice in ("(none)", "") else voice
                        voiced.add(ids[0])
                    who = " and ".join(names)
                    if voice and not ref:
                        who += f" with a {voice} voice"
                    who = (who + " " if who else "") + f"({spk})"
                    verb = "say together" if len(ids) > 1 else "says" + (f" in a {voice} voice" if voice and ref else "")
                    parts.append(cap(f"{who} {verb}{', ' if ref else ': '}{tag}"))
            parts.append(tail)
            shots.append(f"[Shot {i}] " + " ".join(x for x in parts if x))

        if W >= 2 and not grouped and checking:  # never left out without a word
            notes += [(False, unwritten_note(kind, x, 0, ref)) for kind, x in group_words(kw) if x]

        # ---- audio ----
        lay_snd, lay_mus = audio_layers(kw, kw.get("silent_clip"), kw.get("no_music"), notes if checking else []) if ref and W >= 2 else ([], [])
        if kw.get("silent_clip"):
            snd = "N/A"
        else:
            sentences = [cap(kw["snd_" + k]) + "." for k in c["soundscape"] if kw.get("snd_" + k)]
            ex = kw.get("extra_soundscape", "").strip()
            if ex:
                sentences.append(ex)
            sentences += lay_snd  # (an audio file's layer: wording 2 only)
            if len(sentences) > 4:
                raise ValueError("overall_soundscape allows at most 4 sentences")
            said = len(sentences) - (1 if ex else 0) + sentence_count(ex)
            if said > 4:  # the extra box can hold several sentences on its own
                notes.append((True, f"overall_soundscape has {said} sentences; H3 takes at most 4. "
                                    "Shorten the extra sentence or clear a sound."))
            snd = " ".join(sentences) or "N/A"
        if kw.get("no_music"):
            mus = "N/A"
        else:
            bits = [kw.get("mus_" + k, "") for k in c["music"]]
            bits = [b for b in bits if b]
            mus = (cap(bits[0]) + (", " + ", ".join(bits[1:]) if len(bits) > 1 else "") + ".") if bits else "N/A"
            if lay_mus:
                mus = " ".join(([] if mus == "N/A" else [mus]) + lay_mus)

        def finish(text):
            if level == CHECKS[2]:
                return (text, frames, float(secs(dur)), picks_txt, width, height, "(checks off)")
            blocking = [m for b, m in notes if b]
            if level == CHECKS[1] and blocking:
                raise ValueError("H3 prompt check failed (set check_level to warn to continue anyway):\n- " + "\n- ".join(blocking))
            warn_txt = "\n".join("- " + m for _, m in notes) if notes else "No problems found."
            return (text, frames, float(secs(dur)), picks_txt, width, height, warn_txt)

        # ---- assemble ----
        if not ref and W >= 2:  # the guide's layout: alignment line, then the three fields, a blank line between each
            hv = c.get("headers_v2")  # an older options file has no headers_v2
            hdr = (hv if isinstance(hv, dict) else HEADERS_V2).get(mode, "")
            blocks = [subst(hdr, {"last_shot": shot_count, "end_time": secs(dur)})] if mode != "t2va" and hdr else []
            blocks += ["integrated_multimodal_description: " + " ".join(shots), "overall_soundscape: " + snd,
                       "non_diegetic_music: " + mus]
            return finish("\n\n".join(blocks))
        if not ref:
            blocks = []
            hdr = c["headers"].get(mode, "")
            if mode != "t2va" and hdr:
                blocks.append(hdr.format(last_shot=shot_count, end_time=secs(dur)))
            blocks.append("integrated_multimodal_description: " + " ".join(shots) +
                          "\noverall_soundscape: " + snd + "\nnon_diegetic_music: " + mus)
            return finish("\n\n".join(blocks))

        if W >= 2:
            return finish(self.ref_sections(kw, slots, shot_count, shots, style1, secs(dur, "0.1"), snd, mus, notes, checking, nums, W))

        # ref2va: six sections
        defs, ret = [], []
        n_sub = len(slots)
        for j in slots:
            lab = f"<Subject {label_of[j]}>"
            src = kw.get(f"subj{j}_source", "(none)")
            mk = kw.get(f"subj{j}_retention", "fully_preserved")
            ident = strip(kw.get(f"subj{j}_identity", ""))
            if src.startswith("Picture"):
                pn = int(src.split()[1])
                sheet = pic_role[pn].startswith("reference sheet")
                where = f"across the panels of <{src}>" if sheet else f"in <{src}>"
                pos = pos_of(j)
                if mk == "fully_preserved":
                    d = f"the {ident} {pos} of <{src}>" if pos and not sheet else f"the {ident} shown {where}"
                else:
                    d = f"{describe(j)}, defined by <{src}>" + (f", {pos}" if pos else "")
                ret.append(f"{lab}: {mk} - {explain(mk, lab, '<' + src + '>')}")
                if pic_role[pn] == "(unused)" and level != CHECKS[2]:
                    notes.append((True, f"{lab} comes from <{src}>, but that picture's role is still \"unused\"."))
            elif src.startswith("Video"):
                pos = pos_of(j)
                if mk == "fully_preserved":
                    d = f"the {ident} {pos} of <{src}>" if pos else f"the {ident} from <{src}>"
                else:
                    d = f"{describe(j)}, taken from <{src}>" + (f", {pos}" if pos else "")
                ret.append(f"{lab}: {mk} - {explain(mk, lab, '<' + src + '>')}")
                if kw.get(f"video{src.split()[1]}_role", "(unused)") == "(unused)" and level != CHECKS[2]:
                    notes.append((True, f"{lab} comes from <{src}>, but that video's role is still \"unused\"."))
            else:
                d = describe(j) + (f", {pos_of(j)} of the frame" if pos_of(j) else "")
            defs.append(f"{lab}: {d}.")
        for pn in range(1, MAX_PICS + 1):
            if pic_role[pn] == "style reference":
                n_sub += 1
                defs.append(f"<Subject {n_sub}>: the visual style shown in <Picture {pn}>.")
                ret.append(f"<Subject {n_sub}>: attribute_transfer - {explain('attribute_transfer', f'<Subject {n_sub}>', f'<Picture {pn}>')}")
        for i in range(1, shot_count + 1):
            a = kw.get(f"s{i}_anchor", "(none)")
            if a.startswith("Picture"):
                ret.append(f"<{a}>: fully_preserved - used as the frame anchor for Shot {i}.")
        labels = ref_labels(kw)
        for k in range(1, MAX_VIDEOS + 1):
            role, st = kw.get(f"video{k}_role", "(unused)"), kw.get(f"video{k}_soundtrack", "(none)")
            if role == "(unused)":
                if st != "(none)" and level != CHECKS[2]:
                    notes.append((False, f"<Video {k}> has a soundtrack set but the video itself is unused, so the soundtrack is ignored."))
                continue
            ret.append(f"<Video {k}>: partially_preserved - serves as the {role} for the target video.")
            if k in labels["soundtrack"]:
                j = labels["soundtrack"][k]
                ret.append(f"<Audio {j}>: {st} - " + AUDIO_LINES[st].format(a=f"<Audio {j}> (the soundtrack of <Video {k}>)"))
        for n, j in labels["audio"].items():
            r = kw[f"audio{n}_role"]
            ret.append(f"<Audio {j}>: {r} - " + AUDIO_LINES[r].format(a=f"<Audio {j}>"))
        if level != CHECKS[2]:
            notes += [(True, g) for g in gap_notes(kw)]
        tasks = list(dict.fromkeys(t for t in (kw.get("task_1"), kw.get("task_2")) if t and not t.startswith("(")))
        place1 = kw.get("s1_setting", "")
        env1 = ", ".join(x for x in ["" if W >= 2 and place1 == AS_PIC else place1, kw.get("s1_time_of_day", "")] if x)
        labs = ", ".join(f"<Subject {label_of[j]}>" for j in slots)
        summ = f"[{' + '.join(tasks)}] A {secs(dur, '0.1')}-second video in {shot_count} shot(s)" + (f" featuring {labs}" if labs else "") + (f", {env1}" if env1 else "") + "."
        desc = " ".join(shots)
        words = len(desc.split())
        if words < 350 and level != CHECKS[2]:
            notes.append((False, f"detailed_description is {words} words; full-reference generation prompts usually run 350-500."))
        out = ["subject_definitions: " + (" ".join(defs) if defs else "N/A"),
               "summary: " + summ,
               "retention_analysis: " + (" ".join(ret) if ret else "N/A"),
               "detailed_description: " + desc,
               "overall_soundscape: " + snd,
               "non_diegetic_music: " + mus]
        return finish("\n".join(out))

    @staticmethod
    def ref_sections(kw, slots, shot_count, shots, style, seconds, snd, mus, notes, checking, nums=None, w=2):
        """Wording 2: the six sections of Full reference in MiniMax's layout (ref-en.txt): each label on its own line, its
        content below it, a blank line between sections; one definition and one retention line per label. The order of
        both: the cast, the style pictures, the frame pictures, the videos, the audio (as the reference node numbers it).
        shots: the text of each written shot; style: shot 1's style in words; nums: the speaker numbers. The summary: the
        task types, what the video shows, how long it runs, then a sentence per reference role in label order; it names no
        label that has no definition line (guide 3). The editor's compose() is the same."""
        nums = nums or {}
        defs, ret, said = [], [], []  # said: the summary's sentences of each role
        pic_role = {n: kw.get(f"pic{n}_role", "(unused)") for n in range(1, MAX_PICS + 1)}
        label_of = {j: n for n, j in enumerate(slots, 1)}
        lines = {i: shot_lines(kw, i, slots, checking) for i in range(1, shot_count + 1)}
        for j in slots:
            lab, src, mk = f"<Subject {label_of[j]}>", kw.get(f"subj{j}_source", "(none)"), kw.get(f"subj{j}_retention", "fully_preserved")
            src = src if isinstance(src, str) else "(none)"  # (h3_ui.upgrade_vals gives a source that is not one of the list "(none)")
            here = [i for i in range(1, shot_count + 1) if kw.get(f"s{i}_subj{j}_here")]
            spoke = [i for i in range(1, shot_count + 1) if any(j in ids for _, ids, _ in lines[i])]  # heard, if not seen
            sheet = src.startswith("Picture") and pic_role[int(src.split()[1])].startswith("reference sheet")
            defs.append(f"{lab} is {ref_definition(kw, j, sheet, w)}.")
            if src.startswith(("Picture", "Video")):  # someone described in words keeps nothing from a reference: no line
                if isinstance(mk, str) and mk not in RETENTION and checking:
                    notes.append((False, f'{lab} has the retention marker "{mk}", which isn\'t one of the guide\'s four, so fully_preserved is used.'))
                mk = retention_of(kw, j)
                ret.append(f"{lab} ({shots_note(here, spoke)}): {mk} - {explain(mk, lab, '<' + src + '>')}"
                           + (subst(FOLLOW_REF, {"src": f"<{src}>"}) if ref_leads(kw, j, w) else ""))
                what = "picture" if src.startswith("Picture") else "video"
                role = pic_role[int(src.split()[1])] if what == "picture" else kw.get(f"video{src.split()[1]}_role", "(unused)")
                if role == "(unused)" and checking:
                    notes.append((True, f"{lab} comes from <{src}>, but that {what}'s role is still \"unused\"."))
            if not here and not spoke and checking:
                notes.append((False, f"{lab} is defined but isn't in any shot. Tick them into a shot."))
        styles = []
        for pn in range(1, MAX_PICS + 1):
            if pic_role[pn] == "style reference":
                lab = f"<Subject {len(slots) + len(styles) + 1}>"
                styles.append(lab)
                defs.append(f"{lab} is the visual style shown in <Picture {pn}>.")
                said.append(f"{lab} sets the visual style.")
                ret.append(f"{lab} (visual style): attribute_transfer - " + subst(STYLE_KEPT, {"src": f"<Picture {pn}>"}))
        for pn in range(1, MAX_PICS + 1):  # a picture that a shot begins from gets a line of its own (guide 2.2)
            opens = [f"[Shot {i}]" for i in range(1, shot_count + 1) if kw.get(f"s{i}_anchor", "(none)") == f"Picture {pn}"]
            if opens:
                defs.append(f"<Picture {pn}> is the first frame of {listing(opens)}.")
                said.append(f"{listing(opens)} {'begins' if len(opens) == 1 else 'begin'} from <Picture {pn}>.")
                ret.append(f"<Picture {pn}> ({', '.join(x + ' first frame' for x in opens)}): fully_preserved - "
                           + ("the shot opens on this frame." if len(opens) == 1 else "each of these shots opens on this frame."))
        labels = ref_labels(kw)
        audio = []  # (definition, retention, summary)
        for k in range(1, MAX_VIDEOS + 1):
            role, st = kw.get(f"video{k}_role", "(unused)"), kw.get(f"video{k}_soundtrack", "(none)")
            if role == "(unused)":
                if st != "(none)" and checking:
                    notes.append((False, f"<Video {k}> has a soundtrack set but the video itself is unused, so the soundtrack is ignored."))
                continue
            # (h3_ui.upgrade_vals makes a role that is not one of the three "(unused)"; this only meets one when build() is called directly)
            is_a, note, mk = REF_VIDEO.get(role) or (f"the {role} for the target video", role, "partially_preserved")
            defs.append(f"<Video {k}> is {is_a}.")
            ret.append(f"<Video {k}> ({note}): {mk} - serves as the {role} for the target video.")
            said.append({"continuation source": f"It continues from the end of <Video {k}>.",
                         "structure reference": f"<Video {k}> guides the camera movement and pacing."}.get(role, ""))
            if k in labels["soundtrack"]:
                a = f"<Audio {labels['soundtrack'][k]}>"
                audio.append((f"{a} is the synchronized audio track of <Video {k}> and is "
                              f"{'reused in' if st in COPY_ROLES else 'referenced for'} the target video.",
                              f"{a}: {st} - " + subst(AUDIO_LINES[st], {"a": f"{a} (the soundtrack of <Video {k}>)"}),
                              subst(AUDIO_SUMMARY[st], {"a": a})))
        for n, j in labels["audio"].items():
            r, a, who = kw[f"audio{n}_role"], f"<Audio {j}>", voice_of(kw, n)
            if who in slots:  # bound to a speaker (guide 2.4): (Sn) only for someone who speaks; never in the retention line
                v = {"a": a, "s": f"<Subject {label_of[who]}>", "sx": f" (S{nums[who]})" if who in nums else ""}
                audio.append(tuple(subst(x, v) for x in VOICE_REF[r][:3]))
                if who not in nums and checking:
                    notes.append((False, f"{a} is the voice reference for Subject {who}, who has no spoken line."))
                continue
            if who and checking:
                notes.append((False, f"{a} is set as the voice of Subject {who}, who has no identity, so it is written as a plain audio reference."))
            audio.append((f"{a} is {REF_AUDIO[r]}.", f"{a}: {r} - " + subst(AUDIO_LINES[r], {"a": a}), subst(AUDIO_SUMMARY[r], {"a": a})))
        defs += [d for d, _, _ in audio]
        ret += [r for _, r, _ in audio]
        said += [x for _, _, x in audio]
        if checking:
            notes += [(True, g) for g in gap_notes(kw)]
        if kw.get("task_auto", True) is not False:  # derived (guide 3); off: the two picks, in the order picked
            tasks = [t for t, _ in task_types(kw, slots, shot_count)]
        else:
            tasks = list(dict.fromkeys(t for t in (kw.get("task_1"), kw.get("task_2")) if isinstance(t, str) and t in TASKS_V2)) or [TASKS_V2[3]]
        place1, tod1 = kw.get("s1_setting", ""), kw.get("s1_time_of_day", "")
        place1, tod1 = ("" if x == AS_PIC or not isinstance(x, str) else x for x in (place1, tod1))
        shown = [f"<Subject {label_of[j]}>" for j in slots if any(kw.get(f"s{i}_subj{j}_here") for i in range(1, shot_count + 1))]
        edited = [f"<Video {k}>" for k in range(1, MAX_VIDEOS + 1) if kw.get(f"video{k}_role") == "editing source"]
        summ = " ".join([f"[{' + '.join(tasks)}]"] + ([f"The target video is an edited version of {listing(edited)}."] if edited else []) + [
            f"The target video shows {listing(shown) or 'the scene'}" + (f" {place1}" if place1 else "") + (f", {tod1}" if tod1 and isinstance(tod1, str) else "") + ".",
            f"It runs {seconds} seconds " + ("as a single shot." if shot_count == 1 else f"across {shot_count} shots.")] + [x for x in said if x])
        desc = [x for x in [style_opening(style, styles)] + shots if x]
        words = len(" ".join(desc).split())
        if words < 350 and checking:
            notes.append((False, f"detailed_description is {words} words; full-reference generation prompts usually run 350-500."))
        out = [("subject_definitions", defs or ["N/A"]), ("summary", [summ]), ("retention_analysis", ret or ["N/A"]),
               ("detailed_description", desc), ("overall_soundscape", [snd]), ("non_diegetic_music", [mus])]
        return "\n\n".join(k + ":\n" + "\n".join(lines) for k, lines in out)
