"""The embedded builder's preview and the queued prompt from H3PromptBuilderUI must be identical.
60 random setups across all modes. Needs Playwright:  python tests/browser/test_parity_ui.py"""
import difflib
import importlib
import json
import os
import random
import re
import sys

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from serve import serve  # noqa: E402
from _load import load_core, load_package, PKG  # noqa: E402
from test_embed import open_embedded, wait_msg  # noqa: E402

core = load_core()
WN = core.WORDING_MAX  # the wording the editor writes
load_package()
h3_ui = importlib.import_module(PKG + ".h3_ui")
UI = h3_ui.H3PromptBuilderUI
SHAPES = core.SHAPES
# megapixels for every fourth setup, in turn: above the selector's range, the templates' 0.4, one with spaces and an exponent,
# 0.98, one above the pixel budget, 0.3; the last always meets the custom shape, which ignores it
MPS = ["20", "0.4", " 4e-1\n", "0.98", "1", "0.3", "2"]
LINES = ["Over here", '"Wait for me"', "Look, a light!", "Hello there."]
ODD = "It costs $& and $1, {line} or {lang}"  # nothing here may be read as a pattern
AS_PIC = "(as in the picture)"
OST = ['Say "cheese" for $& and $1', "NO ENTRY {line}", '"OPEN"', "50% off $$ \u201ctoday\u201d"]  # on-screen text, verbatim
N = 60
SCENE = [o for k in ("style", "composition", "setting") for o in core.opts_of(core.cfg()["fields"][k])]
LIGHT = [o for k in ("time_of_day", "atmosphere", "lighting") for o in core.opts_of(core.cfg()["fields"][k]) if o]
PIC3 = ("time_of_day", "atmosphere", "lighting")  # what a picture mode also leaves to the picture
NOTE_RE = re.compile(r"^Shot \d(, line \d| on-screen text:| (style|composition|setting|time of day|atmosphere|lighting) is | lasts under 1 second| has \d+ spoken words in )|^\d+×\d+ is above H3's pixel budget"
                     r"|^Custom size |^The clip is too short for |^Subject \d and Subject \d (would both read|are both) |^Subject \d reads |^<Subject \d> (is defined but isn't in any shot|comes from <|has the retention marker )"
                     r"|^Shot \d opens on <Picture \d>, but that picture's role isn't \"frame anchor\"\.$"
                     r"|^<Audio \d> is (the voice reference for|set as the voice of|the ambience layer|the music score)"
                     r"|^\"[^\"]+\" (is for (two|three)( or more)? people, but \d appear together, so it is not written\.$|isn't written)")
CUT_RE = re.compile(r"At (\d\d):(\d\d\.\d{3}), the camera cuts to")
# hand-set cuts for shots 2..5, as the editor saves them: spread out, bunched at the end, even spacing (nothing saved),
# uneven, bunched at the start, and out of order (which both sides must put in order the same way)
CUTP = [["0.2000", "0.3500", "0.6000", "0.7500"], ["0.5000", "0.5000", "0.9000", "0.9999"], ["", "", "", ""],
        ["0.1234", "0.4321", "0.5555", "0.9876"], ["0.0001", "0.0200", "0.0300", "0.6000"], ["0.9000", "0.1000", "0.2000", "0.3000"]]
# a length or seconds input that says something else than the editor's own length (the editor cannot know it)
# (5 frames, 0.21 s, is the shortest clip there is: it has room for three shots, so the four- and five-shot cases lose some)
# the camera and cut chips, in turn (the first of each list is "not set"). A chip takes over the fields it governs unless the
# case keeps them as the user's: the camera moves on every third case, the framings on cases 1, 5, 9 ...; and on every
# fourth case shot 2's framing is set by hand, which a coverage must keep. A tempo sets the shots and cuts of its case.
MOUNT = {"tripod": ("static shot", "(default)", "(default)", "The camera holds a static shot."),
         "dolly": ("push in", "small", "slow", "The camera slowly pushes in by a small amount."),
         "handheld": ("shake slightly", "(default)", "(default)", "The camera shakes slightly."),
         "steadicam": ("tracking shot", "(default)", "slow", "The camera slowly tracks the subject."),
         "crane": ("pedestal up", "(default)", "slow", "The camera slowly pedestals up."),
         "drone": ("arc shot", "large", "slow", "The camera slowly moves in an arc around the subject by a large amount.")}
MOUNTS = [""] + list(MOUNT)
LADDER = ["wide establishing shot", "medium shot", "close-up"]
COVER = {"wide to close": lambda i, n: LADDER[1] if n < 2 else LADDER[int((i - 1) * 2 / (n - 1) + 0.5)],
         "stay wide": lambda i, n: LADDER[0], "stay close": lambda i, n: LADDER[2],
         "over the shoulder": lambda i, n: "medium shot" if i == 1 and n > 1 else "over-the-shoulder shot",
         "low and high": lambda i, n: "low-angle shot" if i % 2 else "high-angle shot"}
COVERS = [""] + list(COVER)
TEMPO = {"single take": [], "calm": ["0.5000"], "dynamic": ["0.3333", "0.6667"], "chaotic": ["0.2000", "0.3500", "0.6000", "0.7500"]}
TEMPO_CASES = [t for t in range(N) if t % 7 < 5 and t % 3 == 1]  # not the cases wired to another length (those need their own shot counts)
HAND = "aerial shot"


# the looks, in turn (the first is "no look"). On two cases in three the look's own fields (style, lighting, atmosphere, music,
# ambience, the score switch) follow it; on the third they stay the user's. On a few cases the look sets the chips too.
LOOKS = core.cfg()["looks"]
LOOK_NAMES = [""] + list(LOOKS)
MUSIC = core.cfg()["music"]


def look_of(t):
    return LOOK_NAMES[t % len(LOOK_NAMES)]


def look_led(t):
    return bool(look_of(t)) and t % 3 != 0


def look_chips(t):
    return bool(look_of(t)) and t % 5 == 3 and t % 7 < 5 and t not in TEMPO_CASES


def chips_of(t):
    """-> (mount, coverage, tempo) of case t"""
    if look_chips(t):
        return tuple(LOOKS[look_of(t)][k] for k in ("mount", "coverage", "tempo"))
    return MOUNTS[t % 7], COVERS[t % 6], list(TEMPO)[TEMPO_CASES.index(t) % 4] if t in TEMPO_CASES else "custom"


# ---- the cast ----
# Every case that is not Full reference gets one of six casts, each of them once in each of the four modes: three people of the
# picture; two women nothing tells apart; a person and a creature; two in the picture and one new; two women told apart by
# wardrobe, hair, look or age, and a man; two men, one with a position, and a creature who come from <Picture 2>. Full
# reference cases keep the people the rest of the setup gives them. Every case sets a rotating subset of the seven further
# fields on each person, and every third case has background extras (every sixth: the other people of the picture).
SEP = core.SEP
WM, MN, CH, ANY = "human" + SEP + "woman", "human" + SEP + "man", "human" + SEP + "child", "?"  # "?": someone who is not a person, drawn by the case
COAT, RAIN = "human" + SEP + "in a long red wool coat", "human" + SEP + "in a yellow raincoat"
CAST_OPTS = {a: [o for o in core.cast_options(core.cfg(), a) if o] for a in core.CAST}
# the built-in list has no proportions (they come from the "bodies" pack): the cases use the pack's, as hand-set values
CAST_OPTS["proportions"] = [o for o in core.cast_options(core.cfg_for(["bodies"]), "proportions") if o][:6]
ADD_PROPS = "()=>{const PROPS=" + json.dumps(CAST_OPTS["proportions"]) + ";" + "for(let j=1;j<=3;j++){const e=$('subj'+j+'_proportions');for(const x of PROPS)if(![...e.options].some(o=>o.value===x))e.add(new Option(x,x))}" + "}"  # makes them options of the field
VISUAL = ("age", "build", "proportions", "hair", "marks", "palette", "mood")
PHRASE = {"age": "{}", "build": "{}", "proportions": "with {}", "hair": "with {}", "marks": "with {}", "palette": "dressed in {}"}
# Relations and formations. Full reference cases take them in turn (the first of each list is "not set"; none is ever written
# there). Every other case has its own pair, GROUP_PLAN: case -> (relation, formation, whether subjects 2 and 3 stay out of
# shot 1). So they meet groups of two and of three, in a picture and in words, where they fit the people who first appear
# together and where they do not (a pair with three, "facing each other" with three, a line of three with two); with subjects
# 2 and 3 out of shot 1, one person at a time (nobody together: nothing can be written), or a first group in shot 2.
RELS, FORMS = [""] + CAST_OPTS["relations"], [""] + CAST_OPTS["formations"]
GROUP_PLAN = {1: ("old friends", "facing each other", False), 2: ("siblings", "seated around a table", True), 5: ("rivals", "side by side", False),
              7: ("old friends", "side by side", True), 10: ("rivals", "seated around a table", True), 11: ("", "standing in a line", False),
              13: ("a couple", "facing each other", False), 17: ("neighbours", "side by side", False), 22: ("a parent and child", "", False),
              23: ("siblings", "facing each other", False), 25: ("old friends", "seated around a table", False), 26: ("strangers", "standing in a line", False),
              31: ("a couple", "walking together", False), 35: ("a parent and child", "seated around a table", False), 37: ("a teacher and student", "", False),
              38: ("a couple", "walking together", True), 41: ("a couple", "standing in a line", False), 43: ("", "standing in a line", False),
              46: ("neighbours", "side by side", True), 47: ("a teacher and student", "standing in a line", False), 50: ("strangers", "walking together", True),
              53: ("", "", False), 55: ("coworkers", "facing each other", False), 58: ("a couple", "facing each other", True)}
assert all(r in RELS and f in FORMS for r, f, _ in GROUP_PLAN.values())
GROUP_TAIL = r"(?: as [^.:;,]+)?(?:, [^.:;]+)?"  # what a relation and a formation add to "appear together"
TOLD_APART = [{"subj1_attire": COAT, "subj2_attire": RAIN},
              {"subj1_attire": COAT, "subj2_attire": COAT, "subj1_hair": "grey hair", "subj2_hair": "braided hair"},
              {"subj1_attire": "", "subj2_attire": "", "subj1_hair": "", "subj2_hair": "", "subj1_appearance": "human" + SEP + "tall", "subj2_appearance": "human" + SEP + "petite"},
              {"subj1_attire": "", "subj2_attire": "", "subj1_hair": "", "subj2_hair": "", "subj1_appearance": "", "subj2_appearance": "",
               "subj1_age": "elderly", "subj2_age": "teenage"}]


def mode_of(t):
    return "ref2va" if t % 3 == 0 or t % 4 == 0 else core.MODES[t % 5]


def cast_case(t):
    """-> {"ids": the three identities or None (as the case has them), "vals": field id -> value, set after the identities}"""
    vals, ids, mode = {}, None, mode_of(t)
    for j in (1, 2, 3):
        for q, a in enumerate(a for a in core.CAST_FIELDS if a != "proportions"):  # (the spread the cases had before the proportions)
            vals[f"subj{j}_{a}"] = CAST_OPTS[a][(t + j * 2 + q * 3) % len(CAST_OPTS[a])] if (t + 2 * j + q) % 3 == 0 else ""
        vals[f"subj{j}_proportions"] = CAST_OPTS["proportions"][(t + j) % len(CAST_OPTS["proportions"])] if (t + j) % 5 == 0 else ""
        if t % 6 == 4 or t % 9 == 5:  # the cases with a quiet shot 2: nobody's body said again there, so that it can name nobody
            vals[f"subj{j}_build"] = vals[f"subj{j}_proportions"] = ""
    vals["subj2_source"] = ["Picture 1", "Picture 2", "(none)", "Picture 3"][(t >> 1) % 4]
    vals["subj3_source"] = ["Picture 1", "(none)", "Picture 2", "Picture 1"][(t >> 2) % 4]
    vals.update(extras_who="", extras_doing=CAST_OPTS["extras_doing"][t % 4], extras_pic=False)
    if t % 3 == 2:
        vals.update(extras_who=CAST_OPTS["extras"][t % 6], extras_pic=t % 6 == 5)
    vals.update(relation=RELS[t % len(RELS)], formation=FORMS[(t // 3) % len(FORMS)], silent=False)
    if mode != "ref2va":
        same = [x for x in range(N) if mode_of(x) == mode]
        m, which = same.index(t) % 6, core.MODES.index(mode)
        ids = [[WM, MN, CH], [WM, WM, ""], [WM, ANY, ""], [WM, MN, CH], [WM, WM, MN], [MN, MN, ANY]][m]
        src = [("(none)", "Picture 1", "Picture 1"), ("(none)", "Picture 1", "(none)"), ("(none)", "Picture 1", "(none)"),
               ("(none)", "Picture 1", "(none)"), ("(none)", "(none)", "(none)"), ("Picture 2", "Picture 2", "Picture 2")][m]
        if mode == "fl2va" and m in (0, 2):  # first + last: these casts are in the last frame
            src = ("Picture 2",) * 3
        vals.update({f"subj{j}_source": x for j, x in enumerate(src, 1)})
        vals.update(relation=GROUP_PLAN[t][0], formation=GROUP_PLAN[t][1])
        if m in (1, 4):
            vals.update(subj1_position="(none)", subj2_position="(none)", subj3_position="(none)")
        if m == 1:
            vals.update({f"subj{j}_{a}": "" for j in (1, 2) for a in ("attire", "appearance", "hair", "age")})
        if m == 4:  # ... and nothing that puts a comma into their descriptions
            vals.update({f"subj{j}_{a}": "" for j in (1, 2, 3) for a in ("marks", "palette", "mood", "state", "prop")})
            vals.update(TOLD_APART[(which + 3) % 4])
            if mode == "i2va":  # both in the same place: the wardrobe tells them apart, and the place is still said
                vals.update(subj1_position="on the left", subj2_position="on the left")
        if m == 2 and mode == "l2va":  # nobody in the picture is a person
            ids = [ANY, ANY, ""]
        if m == 5:  # the second man has nothing of his own
            vals.update(subj1_position="on the left", subj2_position="(none)")
            vals.update({f"subj2_{a}": "" for a in ("attire", "appearance", "hair", "age")})
    # who is in which shot: everyone in shot 1 where the case has a cast of its own; otherwise, and in later shots, as the cases
    # with several people set it (an odd case had it from the even case before it)
    te = t - t % 2
    for i in range(1, 6):
        for j in (1, 2, 3):
            vals[f"s{i}_subj{j}_here"] = (i == 1 and ids is not None) or (i + j + te) % 4 != 0
    if ids is not None and GROUP_PLAN[t][2]:
        vals.update(s1_subj2_here=False, s1_subj3_here=False)
    ref_ids, nostyle = None, False
    if mode == "ref2va":
        # Full reference, in turn (q counts its cases): every retention marker, mixed across the cast in every second case; each
        # video role; a picture that opens a later shot, and one that opens two; a single subject with no reference of any kind
        # (nothing to keep, and no style in words where no look leads); three subjects from a picture, a video and words.
        q = [x for x in range(N) if mode_of(x) == mode].index(t)
        for j in (1, 2, 3):
            vals[f"subj{j}_retention"] = core.RETENTION[(q + j) % 4] if q % 2 == 0 else core.RETENTION[(q // 2) % 4]
        if t % 3 == 0:
            vals["video1_role"] = core.VIDEO_ROLES[1 + q % 3]
            vals["audio1_role"] = core.AUDIO_ROLES[1 + q % 4]
        if q % 5 == 2:
            vals.update(s2_anchor="Picture 3", pic3_role="frame anchor")
        if q % 5 == 3:
            vals.update(s1_anchor="Picture 2", s2_anchor="Picture 2", pic2_role="frame anchor")
        if t % 12 == 9:  # (none of these is led by a look)
            ref_ids = [WM, "", ""]
            vals.update({f"pic{n}_role": "(unused)" for n in range(1, 10)})
            vals.update({f"video{k}_role": "(unused)" for k in (1, 2, 3)}, **{f"audio{k}_role": "(unused)" for k in (1, 2, 3)})
            vals.update({f"s{i}_anchor": "(none)" for i in range(1, 6)}, subj1_source="(none)")
            if t % 24 == 9:
                vals.update({f"s{i}_subj1_here": False for i in range(1, 6)})
            nostyle = True  # (set after the look has had its say: a click on a look fills an empty style)
        elif q % 6 == 1:  # a third person from the video, kept (fully or partly), where the marker rotation would not keep them
            ref_ids = [None, None, CH]  # (the first two as the case before left them)
            vals.update(subj3_source="Video 1", subj3_position="on the right" if q % 24 == 19 else "(none)",
                        subj3_retention=["fully_preserved", "partially_preserved"][q % 4 // 2])
            if q % 12 == 1:  # ... and in no shot
                vals.update({f"s{i}_subj3_here": False for i in range(1, 6)})
        elif q % 6 == 4:
            ref_ids = [WM, MN, CH]
            vals.update(subj1_source="Picture 1", subj2_source="Video 1", subj3_source="(none)", subj2_position="on the left" if q % 12 == 10 else "(none)",
                        pic1_role="subject definition")
        # the task types worked out, or picked by hand in every fifth case (any two of the six, the same one twice now and then);
        # each audio file's voice (nobody, someone who speaks or not, a slot with no identity) and its layer of the sound, in turn
        vals.update(task_auto=q % 5 != 4, task_1=core.TASKS_V2[q % 6], task_2=(["(none)"] + core.TASKS_V2)[(q // 2) % 7])
        for k in (1, 2, 3):
            vals[f"audio{k}_voice_of"] = (["2", "", "3", "1", "3"] if k == 1 else ["", "", "1", "", "3"])[(q + k) % 5]
            vals[f"audio{k}_layer"] = core.AUDIO_LAYERS[(q + 2 * k) % 3]
        first = ["1", "2", "1,2", "3", "1,2,3", "2,3"][(t >> 1) % 6] if t % 2 == 0 else "1"  # who speaks shot 1's first line (setup_js)
        if (q % 3 == 0 or q % 6 == 5) and "," not in first:  # ... whose voice that line is then written in
            vals["audio1_voice_of"] = first
        if q % 4 == 1 and t % 12 != 9:  # a second audio file that is only referenced: nobody's voice, or the third person's
            vals.update(audio2_role=["reference", "weak_reference"][q // 4 % 2], audio2_voice_of=["", "", "3"][q // 4 % 3])
        vals["silent"] = q % 7 == 4  # (a layer of a silent clip is not written)
    return {"ids": ids, "ref_ids": ref_ids, "nostyle": nostyle, "vals": vals}


LABELS = ["subject_definitions", "summary", "retention_analysis", "detailed_description", "overall_soundscape", "non_diegetic_music"]


def ref_sections(text):
    """{label: its lines} of a Full reference prompt, which must be laid out as the guide's complete example is."""
    out = {}
    for block in text.split("\n\n"):
        label, _, body = block.partition(":\n")
        assert body and "\n" not in label, block
        out[label] = body.split("\n")
    assert list(out) == LABELS, list(out)
    assert all(len(out[k]) == 1 for k in ("summary", "overall_soundscape", "non_diegetic_music")), text
    return out


PLACE = "(" + "|".join(re.escape(p) for p in core.POSITIONS[1:]) + ")"


def ref_features(sect, vals, slots, written, warns):
    """{feature of the Full reference layout: whether this prompt has it}, with the checks every such prompt must pass."""
    defs, ret, desc = sect["subject_definitions"], sect["retention_analysis"], sect["detailed_description"]
    has = lambda rx, lines: any(re.search(rx, x) for x in lines)  # noqa: E731
    count = lambda rx, lines: sum(bool(re.search(rx, x)) for x in lines)  # noqa: E731
    src = {j: vals[f"subj{j}_source"] for j in slots}
    from_ref = [j for j in slots if src[j] != "(none)"]
    here = {j: [i for i in range(1, written + 1) if vals[f"s{i}_subj{j}_here"]] for j in slots}
    lab = {j: n for n, j in enumerate(slots, 1)}
    styles = [n for n in range(1, 10) if vals[f"pic{n}_role"] == "style reference"]
    anchors = sorted({vals[f"s{i}_anchor"] for i in range(1, written + 1)} - {"(none)"})
    videos = [k for k in (1, 2, 3) if vals[f"video{k}_role"] != "(unused)"]
    audio = core.ref_labels(vals)
    n_audio = len(audio["soundtrack"]) + len(audio["audio"])
    # one line per label, in the order cast, styles, frame pictures, videos, audio; every label that has a retention line is defined
    assert defs == ["N/A"] or all(re.match(r"<(Subject|Picture|Video|Audio) \d> is .*\.$", x) for x in defs), defs
    want = ([f"<Subject {n}>" for n in range(1, len(slots) + len(styles) + 1)] + [f"<{a}>" for a in anchors] + [f"<Video {k}>" for k in videos]
            + [f"<Audio {n}>" for n in range(1, n_audio + 1)])
    assert [x.split(" is ")[0] for x in defs if x != "N/A"] == want, (defs, want)
    kept = [x for x in want if not (x.startswith("<Subject") and int(x[9:-1]) <= len(slots) and src[slots[int(x[9:-1]) - 1]] == "(none)")]
    assert [re.match(r"<[A-Za-z]+ \d>", x).group(0) for x in ret if x != "N/A"] == kept, (ret, kept)
    assert all(re.match(r"<(Subject|Picture|Video) \d> \([^)]+\): (fully_preserved|partially_preserved|attribute_transfer|weak_reference) - .+\.$", x)
               or re.match(r"<Audio \d>: (fully_copy|partially_copy|reference|weak_reference) - .+\.$", x) for x in ret if x != "N/A"), ret
    # speaker numbers belong to the description, and to the definition of an audio file that is someone's voice (guide 2.4)
    assert "(S" not in "\n".join(ret) and all("(S" not in d or re.match(r"<Audio \d> is (the voice-timbre|a loose voice) reference for <Subject \d> \(S\d\)\.$", d) for d in defs), defs
    spoke = {j: [i for i in range(1, written + 1) if any(j in ids for _, ids, _ in core.shot_lines(vals, i, slots))] for j in slots}
    for j in from_ref:  # the shot note is where the person is ticked in, of the shots that are written; or where they are heard
        note = ("appears in " + ", ".join(f"[Shot {i}]" for i in here[j]) if here[j] else
                "voice only, " + ", ".join(f"[Shot {i}]" for i in spoke[j]) if spoke[j] else "not in any shot")
        assert has(rf"^<Subject {lab[j]}> \({re.escape(note)}\): {vals[f'subj{j}_retention']} - ", ret), (j, note, ret)
    for j in slots:
        assert (f"<Subject {lab[j]}> is defined but isn't in any shot. Tick them into a shot." in warns) == (not here[j] and not spoke[j]), (j, warns)
    loose = {j: core.REF_LOOSE.get(vals[f"subj{j}_retention"]) for j in from_ref}
    for j in from_ref:  # kept, fully or partly: the one in the picture or video; else described in words, and what the source gives
        d = next(x for x in defs if x.startswith(f"<Subject {lab[j]}> is "))
        assert d.startswith(f"<Subject {lab[j]}> is the ") != bool(loose[j]), (j, d)
        assert not loose[j] or d.endswith(", " + loose[j].format(src=f"<{src[j]}>") + "."), (j, d)
    # the description: an opening line or none, then a line per shot; a label is described once, in its own first sentence
    shots = [x for x in desc if x.startswith("[Shot ")]
    assert len(shots) == written and desc[-written:] == shots and len(desc) - written in (0, 1), desc
    opening = desc[0] if len(desc) > written else ""
    assert bool(opening) == bool((vals["s1_style"] not in ("", "(as in the picture)")) or styles), (opening, vals["s1_style"], styles)
    assert not opening or re.match(r"The target video (uses an? [^.]+\.( It follows the visual style of [^.]+\.)?|follows the visual style of [^.]+\.)$", opening), opening
    for j in slots:
        first = [i for i, x in enumerate(shots, 1) if re.search(rf"<Subject {lab[j]}>, the ", x)]
        if core.ref_leads(vals, j, core.WORDING_MAX):  # their reference leads: the definition says who they are, a shot does not
            assert not first, (j, shots)
            continue
        assert first == here[j][:1], (j, first, here[j], shots)
        assert sum(x.count(f"<Subject {lab[j]}>, the ") for x in shots) == len(first), (j, shots)
    assert sum(x.count("The shot begins from <Picture ") for x in shots) == sum(vals[f"s{i}_anchor"] != "(none)" for i in range(1, written + 1))
    out = {"ref: one subject": len(slots) == 1, "ref: two subjects": len(slots) == 2, "ref: three subjects": len(slots) == 3,
           "ref: a definition from a picture": has(r"^<Subject \d> is the [^<]* in <Picture \d>", defs),
           "ref: a definition from a video": has(r"^<Subject \d> is the [^<]* in <Video \d>", defs),
           "ref: a position in a picture": has(rf"^<Subject \d> is the [^<]* {PLACE} of <Picture \d>", defs),
           "ref: a position in a video": has(rf"^<Subject \d> is the [^<]* {PLACE} of <Video \d>", defs),
           "ref: a multi-panel sheet": has(r"^<Subject \d> is the [^<]* across the panels of <Picture \d>", defs),
           "ref: a definition in words": has(r"^<Subject \d> is an? (?!visual)", defs),
           "ref: a definition in words with a place in the frame": has(rf"^<Subject \d> is an? .*, {PLACE} of the frame\.$", defs),
           "ref: features after the source": has(r"^<Subject \d> is the [^<]*<(Picture|Video) \d>, ", defs),
           "ref: attributes taken from a picture": has(r"^<Subject \d> is an? .*, taking selected attributes from <Picture \d>\.$", defs),
           "ref: attributes taken from a video": has(r"^<Subject \d> is an? .*, taking selected attributes from <Video \d>\.$", defs),
           "ref: loosely based on a picture": has(r"^<Subject \d> is an? .*, loosely based on <Picture \d>\.$", defs),
           "ref: loosely based on a video": has(r"^<Subject \d> is an? .*, loosely based on <Video \d>\.$", defs),
           "ref: someone who is only heard": has(r"^<Subject \d> \(voice only, \[Shot \d\]", ret),
           "ref: a shot that begins from a picture whose role is another": any(w.endswith("but that picture's role isn't \"frame anchor\".") for w in warns),
           "ref: subjects from a picture, a video and words together": len({src[j][:5] for j in slots}) == 3,
           "ref: a style picture": bool(styles) and has(r"^<Subject \d> is the visual style shown in <Picture \d>\.$", defs) and has(r"^<Subject \d> \(visual style\): attribute_transfer - ", ret),
           "ref: two style pictures": len(styles) >= 2 and ", " not in opening.split("visual style of ")[-1] and " and <Subject " in opening,
           "ref: a frame picture": bool(anchors) and has(r"^<Picture \d> is the first frame of \[Shot \d\]", defs) and has(r"^<Picture \d> \(\[Shot \d\] first frame", ret),
           "ref: a frame picture of a later shot": has(r"^<Picture \d> is the first frame of \[Shot [2-5]\]", defs),
           "ref: one picture that opens two shots": has(r"^<Picture \d> \(\[Shot \d\] first frame, \[Shot \d\] first frame", ret) and has(r"first frame of \[Shot \d\](, \[Shot \d\])* and \[Shot \d\]\.", defs),
           "ref: the anchor sentence": has(r"\. The shot begins from <Picture \d>\.", shots)}
    for role, (is_a, note, mk) in core.REF_VIDEO.items():
        out["ref: video as " + role] = has(rf"^<Video \d> is {re.escape(is_a)}\.$", defs) and has(rf"^<Video \d> \({note}\): {mk} - serves as the {role} for", ret)
    out["ref: a soundtrack that is reused"] = has(r"^<Audio \d> is the synchronized audio track of <Video \d> and is reused in the target video\.$", defs)
    out["ref: a soundtrack that is referenced"] = has(r"^<Audio \d> is the synchronized audio track of <Video \d> and is referenced for the target video\.$", defs)
    for role, is_a in core.REF_AUDIO.items():
        out["ref: audio file as " + role] = has(rf"^<Audio \d> is {re.escape(is_a)}\.$", defs) and has(rf"^<Audio \d>: {role} - (parts of )?<Audio \d> ", ret)
    out["ref: a soundtrack and an audio file"] = bool(audio["soundtrack"]) and bool(audio["audio"])
    for mk in core.RETENTION:
        out["ref: a subject kept as " + mk] = has(rf"^<Subject \d> \((appears in|not in any)[^)]*\): {mk} - ", ret)
    # the summary (Task 18): the task types, then sentences; it names no label that has no definition line
    summ = sect["summary"][0]
    types = summ[1:summ.index("] ")].split(" + ")
    assert set(re.findall(r"<[A-Z][a-z]+ \d>", summ)) <= {x.split(" is ")[0] for x in defs}, (summ, defs)
    assert len(set(types)) == len(types) and set(types) <= set(core.TASKS_V2), types
    if vals["task_auto"]:  # in the guide's order, each there exactly when a reference calls for it
        roles = [vals[f"video{k}_soundtrack"] for k in audio["soundtrack"]] + [vals[f"audio{a}_role"] for a in audio["audio"]]
        assert types == sorted(types, key=core.TASKS_V2.index), types
        assert ("video editing" in types) == ("editing source" in [vals[f"video{k}_role"] for k in videos]), types
        assert ("video continuation" in types) == ("continuation source" in [vals[f"video{k}_role"] for k in videos]), types
        assert ("keyframe completion" in types) == bool(anchors), types
        assert ("audio reuse" in types) == any(r in core.COPY_ROLES for r in roles) and ("audio reference" in types) == any(r not in core.COPY_ROLES for r in roles), types
        assert types == [t for t, _ in core.task_types(vals, slots, written)], types
    else:  # the two picks, in the order picked
        assert types == list(dict.fromkeys(x for x in (vals["task_1"], vals["task_2"]) if x in core.TASKS_V2)), (types, vals["task_1"], vals["task_2"])
    assert ("The target video is an edited version of <Video " in summ) == ("editing source" in [vals[f"video{k}_role"] for k in videos]), summ
    assert re.search(r"It runs \d+\.\d seconds (as a single shot|across \d shots)\.", summ) and ((" as a single shot." in summ) == (written == 1)), summ
    for t in core.TASKS_V2:
        out["ref: task type " + t] = t in types
    out.update({"ref: task types worked out": vals["task_auto"] and len(types) >= 2, "ref: task types picked by hand": not vals["task_auto"],
                "ref: the edited-version sentence": "is an edited version of <Video" in summ,
                "ref: an audio file bound to a speaker": has(r"^<Audio \d> is the voice-timbre reference for <Subject \d> \(S\d\)\.$", defs)
                and has(r"^<Audio \d>: reference - its vocal timbre guides the dialogue delivery of <Subject \d> ", ret),
                "ref: a loose voice reference": has(r"^<Audio \d> is a loose voice reference for <Subject \d>", defs),
                "ref: a line in the referenced voice timbre": has(r"<Subject \d> \(S\d\) [a-z ]+ in the voice timbre referenced from <Audio \d>( with an? [A-Za-z ]+ accent)?, <d>", shots),
                "ref: a line in a voice loosely based on an audio file": has(r"<Subject \d> \(S\d\) [a-z ]+ in a voice loosely based on <Audio \d>", shots),
                "ref: a voice for someone with no line": any(w.endswith("who has no spoken line.") for w in warns),
                "ref: a voice set for a slot with no identity": any(w.endswith("so it is written as a plain audio reference.") for w in warns),
                "ref: an ambience layer": "<Audio " in sect["overall_soundscape"][0],
                "ref: a score layer": "<Audio " in sect["non_diegetic_music"][0],
                "ref: a layer that is not written": any(w.endswith("so its sentence is not written.") for w in warns),
                "ref: a summary sentence for an audio label": bool(re.search(r"<Audio \d> (is reused as|is partly|guides the audio|is a loose audio|is the voice-timbre|is a loose voice)", summ))})
    out.update({
        "ref: mixed retention markers": len({vals[f"subj{j}_retention"] for j in from_ref}) >= 2,
        "ref: a subject in two or more shots": has(r"^<Subject \d> \(appears in \[Shot \d\], \[Shot \d\]", ret),
        "ref: a subject who misses a shot": any(here[j] and len(here[j]) < written for j in from_ref),
        "ref: a subject in no shot": has(r"^<Subject \d> \(not in any shot\): ", ret),
        "ref: someone described in words in no shot": any(not here[j] and src[j] == "(none)" for j in slots),
        "ref: no retention line for someone described in words": any(src[j] == "(none)" for j in slots) and len(ret) < len(defs),
        "ref: nothing kept (N/A)": ret == ["N/A"],
        "ref: the style opening": opening.startswith("The target video uses a"),
        "ref: a look or style that is not doubled": bool(re.match(r"The target video uses an? [^.]*(look|style)\.", opening)) and not opening.split(".")[0].endswith(" style style") and "look" in opening.split(".")[0],
        "ref: the style opening with a style picture": " It follows the visual style of <Subject " in opening,
        "ref: a style picture and no style in words": opening.startswith("The target video follows the visual style of <Subject "),
        "ref: no style opening": not opening,
        "ref: two or more shots, a line each": written >= 2 and len(shots) == written,
        "ref: the embedding first in shot 1": shots[0].startswith("[Shot 1] embedding:"),
        "ref: a label described where it first appears": has(r"<Subject \d>, the [^,.]+, ", shots),
        "ref: a first appearance in a later shot": has(r"<Subject \d>, the ", shots[1:]),
        "ref: a first appearance with a place in the frame": has(rf"<Subject \d>, the [^,.]+, {PLACE} of the frame, ", shots),
        "ref: a first appearance with expression, mood or prop": any(core.live2(vals, j) and has(rf"<Subject {lab[j]}>, the [^.]*, {re.escape(core.live2(vals, j)[-1])}, ", shots) for j in slots),
        "ref: the label alone in a later shot": any(len(here[j]) > 1 and count(rf"<Subject {lab[j]}> [a-z]", shots) >= 1 for j in slots),
        "ref: a label looked at before its own first sentence": has(r" <Subject (\d)>\. .*<Subject \1>, the ", shots),
        "ref: a speaker line after the description": has(r"<Subject (\d)>, the .*<Subject \1> \(S\d\) ", shots)})
    return out


def pic_of(vals, mode, j):
    """h3_core's pic_of: the input picture a subject is in, or None."""
    fp, src = core.FRAME_PICS.get(mode, []), vals.get(f"subj{j}_source", "(none)")
    k = int(src.split()[1]) if src.startswith("Picture") else 0
    return (k if k in fp else 1 if j == 1 else None) if fp else None


OTHER_LEN = [39, 5, 3, 481, 1, 700, 100, 5]
OTHER_SEC = [0.2, 12.5, 0.1, 7, 2.0, 0.05, 3.21, 19.99]


def setup_js(t):
    """Randomise every dropdown (as Batch does), then fix a few fields so each case covers something specific."""
    return f"""(()=>{{
      ui.mode=MODES[{t}%5][0]; ui.shots=1+({t}*3+({t}>>2))%5;
      if({t}%4==0){{ui.lenMode='custom';$('customLen').value=150+{t};ui.len=snapLen(150+{t})}}
      else{{ui.lenMode='preset';ui.len=[124,243,362,481][{t}%4]}}
      fixCuts();
      locks=new Set([...document.querySelectorAll('#panels select[data-shuf]')].map(s=>s.id)); shuffleCore(); locks=new Set(); paintLocks();
      /* conversations: 1 to 3 lines in shot 1 and one in shot 2, with mixed speakers, verbs, languages and voiceovers */
      const WHOS=['1','1,2','2','1,2,3','3','','2,3','1,3'],VB=Object.keys(VERBS),n1=1+{t}%3,
        say=(i,k,who,text)=>{{$(`s${{i}}_l${{k}}_who`).value=who;$(`s${{i}}_l${{k}}_text`).value=text}};
      for(let i=1;i<=5;i++)for(let k=1;k<=MAX_LINES;k++){{say(i,k,'','');$(`s${{i}}_l${{k}}_verb`).value='says';
        $(`s${{i}}_l${{k}}_lang`).value='English';$(`s${{i}}_l${{k}}_off`).checked=false}}
      say(1,1,'1',{json.dumps(ODD if t % 3 == 0 else LINES[t % 4])});
      if({t}%6==3)$('s1_l1_lang').value="$'";
      for(let k=2;k<=n1;k++)say(1,k,WHOS[({t}+3*k)%8],{json.dumps(LINES)}[({t}+k)%4]);
      say(2,1,WHOS[({t}>>1)%8],'Okay.');
      if({t}%3!=0)say(4,1,WHOS[({t}+1)%8],'Four here.');
      if({t}%4!=1){{say(5,1,WHOS[({t}>>2)%8],'Five.');say(5,2,'1','And done')}}
      for(let k=1;k<=n1;k++)$(`s1_l${{k}}_verb`).value=VB[({t}+k)%VB.length];
      $('s2_l1_verb').value=VB[({t}>>1)%VB.length];
      if({t}%4==1){{$(`s1_l${{1+({t}>>2)%n1}}_off`).checked=true;$('s2_l1_off').checked=true}}
      if({t}%5==0){{$(`s1_l${{n1}}_lang`).value='Japanese';$('s2_l1_lang').value='Japanese'}}
      /* "(as in the picture)" on a rotating subset of the three kinds of field: in every picture mode, and now and then
         where there is no input picture (a warning, and still no text). On-screen text in every second setup. */
      const PF=['s1_style','s1_composition','s1_setting','s2_composition','s2_setting','s3_composition','s3_setting','s4_composition','s4_setting','s5_composition','s5_setting'];
      if(FRAME_PICS[MODES[{t}%5][0]]||{t}%7==0)PF.forEach((id,q)=>{{if(({t}+q)%3!=0||{t}%10==1)$(id).value=AS_PIC}});
      /* the time of day, atmosphere and lighting too, on another rotating subset (a look leads them in most cases: there they
         follow the picture in a picture mode, and the look without one) */
      if(FRAME_PICS[MODES[{t}%5][0]]||{t}%7==0)for(let i=1;i<=5;i++)['time_of_day','atmosphere','lighting'].forEach((k,q)=>{{if(({t}+i+q)%4!=0||{t}%10==1)$(`s${{i}}_${{k}}`).value=AS_PIC}});
      /* now and then no conditions in shots 1 to 3: with the place left to the picture, nothing follows the framing */
      if({t}%4==3||{t}%10==1||{t}%7==2)for(const i of [1,2,3])['time_of_day','weather','atmosphere','lighting'].forEach(k=>{{$(`s${{i}}_${{k}}`).value=''}});
      for(let i=1;i<=5;i++){{$(`s${{i}}_ost`).value='';$(`s${{i}}_ost_on`).value=$(`s${{i}}_ost_on`).options[0].value}}
      if({t}%2==1){{const SF=[...$('s1_ost_on').options].map(o=>o.value);
        $('s1_ost').value={json.dumps(OST)}[({t}>>1)%4];$('s1_ost_on').value=SF[{t}%SF.length];
        $('s2_ost').value={json.dumps(OST)}[({t}>>2)%4];$('s2_ost_on').value=SF[({t}>>1)%SF.length];
        $('s5_ost').value={json.dumps(OST)}[({t}>>3)%4]}}
      if({t}%9==4)$('s1_extra').value='A voice says "hello" to nobody';else if({t}%9==5)$('s1_extra').value='';
      /* size: every shape in turn, native and both draft sizes of earlier versions; a custom size that snaps, and now and then the
         old square (above the budget). On every fourth setup megapixels (MPS), and on some of those text that is not a number. */
      $('shape').value={json.dumps(SHAPES[t % len(SHAPES)])}; $('tier').value={t}%3==1?'draft':'native'; $('draft').value={t}%2?'0.4':'0.3';
      if({t}%4==3){{$('tier').value='mp';$('mp').value=({t}>>2)%5==4?'abc':{json.dumps(MPS)}[({t}>>2)%{len(MPS)}]}}else $('mp').value='';
      $('refsize').value={t}%4==2?'max':'match';
      if({t}%14==13){{$('cw').value=1024;$('ch').value=1024}}else{{$('cw').value=1350;$('ch').value=770}}
      $('emb').value={json.dumps(['', 'film_grain'][t % 2])};
      if({t}%5==4){{$('subj1_source').value='Picture 2';$('pic2_role').value='reference sheet (multi-panel)';
                    $('s1_anchor').value='Picture 1';$('pic1_role').value='frame anchor'}}
      if({t}%3==0||{t}%4==0){{ui.mode='ref2va';$('subj1_source').value=SRC[1+{t}%SRC.length-1]||'(none)'}}
      if({t}%3==0){{setRefCount('videos',1+{t}%3);setRefCount('audios',1+({t}>>1)%3);
        for(let k=1;k<=3;k++){{$('video'+k+'_soundtrack').value=SOUNDTRACK[(k+{t})%SOUNDTRACK.length]}}
        for(let k=1;k<=refCount('audios');k++){{$('audio'+k+'_role').value=AUD[1+(k+{t})%(AUD.length-1)]}}}}
      if({t}%4==0){{setRefCount('pics',5+{t}%5);for(let n=1;n<=refCount('pics');n++){{$('pic'+n+'_role').value=PIC_ROLES[1+(n+{t})%(PIC_ROLES.length-1)]}}}}
      if({t}%5==2){{ui.lenMode='custom';$('customLen').value=200+{t};ui.len=snapLen(200+{t})}}
      for(let j=1;j<=3;j++){{$('subj'+j+'_position').value=POSITIONS[(j*7+{t})%POSITIONS.length];
        $('subj'+j+'_voice').value=cfg.voices[(j*5+{t})%cfg.voices.length]}}
      if({t}%2==0){{  // several people: same type now and then, targets, presence, joint and empty speakers
        const ids=['human \\u00b7 woman',{t}%6==0?'human \\u00b7 woman':'human \\u00b7 man','human \\u00b7 child'];
        for(let j=1;j<=3;j++){{$('subj'+j+'_identity').value=(j<3||{t}%4==0)?ids[j-1]:'';filterSubj(j)}}
        $('subj2_source').value=['Picture 1','Picture 2','(none)','Picture 3'][({t}>>1)%4];
        const acts=[...$('s1_subj1_action').options].map(o=>o.value),inter=acts.filter(x=>x.includes('other subject'));
        for(let i=1;i<=5;i++)for(let j=1;j<=3;j++){{
          $('s'+i+'_subj'+j+'_action').value=(i+j+{t})%2?inter[(i*j+{t})%inter.length]:acts[(i+j*3+{t})%acts.length];
          $('s'+i+'_subj'+j+'_target').value=TARGETS[(i+2*j+{t})%TARGETS.length];
          $('s'+i+'_subj'+j+'_here').checked=(i+j+{t})%4!=0}}
        $('s1_l1_who').value=['1','2','1,2','3','1,2,3','2,3'][({t}>>1)%6];
      }}
      /* the cast of this case (cast_case): identities first, so that what follows fits their type */
      const plan={json.dumps(cast_case(t))},others=[...$('subj1_identity').options].map(o=>o.value).filter(x=>x&&!x.startsWith('human'));
      if(plan.ids)for(let j=1;j<=3;j++){{$('subj'+j+'_identity').value=plan.ids[j-1]==='?'?others[({t}*7+j)%others.length]:plan.ids[j-1];filterSubj(j)}}
      if(plan.ref_ids)for(let j=1;j<=3;j++){{if(plan.ref_ids[j-1]===null)continue;$('subj'+j+'_identity').value=plan.ref_ids[j-1];filterSubj(j)}}
      {{const PROPS={json.dumps(CAST_OPTS["proportions"])};for(let j=1;j<=3;j++){{const e=$('subj'+j+'_proportions');for(const x of PROPS)if(![...e.options].some(o=>o.value===x))e.add(new Option(x,x))}}}}  /* (the bodies pack's proportions, as options of the field) */
      for(const[k,x]of Object.entries(plan.vals)){{const e=$(k);if(e.type==='checkbox')e.checked=x;else e.value=x}}
      /* now and then a shot 2 where nobody does or says anything: it names who it shows */
      if({t}%6==4||{t}%9==5)for(let j=1;j<=3;j++){{$('s2_subj'+j+'_action').value='';say(2,j,'','')}}
      paintSegs(); fixCuts();
      /* cuts: hand-set proportions in turn (fixCuts() above reset them to even spacing where the last case left them out of order) */
      {json.dumps(CUTP[t % len(CUTP)])}.forEach((p,q)=>{{$(`s${{q+2}}_cutp`).value=p}});
      /* the look and the chips. Everything set so far is the user's, the chips too; then the look and the chips of this case
         take over what they govern. Where the look sets the chips, they are not the user's. */
      own=new Set(govIds().concat(CHIPS,[1,2,3].map(j=>'subj'+j+'_position')));  // (the places are the user's: no formation moves them)
      const [mount,coverage,tempo]={json.dumps(chips_of(t))};
      $('look').value={json.dumps(look_of(t))};$('lookDice').checked=true;
      $('mount').value=mount;$('coverage').value=coverage;$('tempo').value=tempo;
      if({json.dumps(look_chips(t))})CHIPS.forEach(id=>own.delete(id));
      for(const id of govIds()){{const g=id.match(GOV),k=g?g[2]:'';
        if((mount&&{t}%3!=2&&CAMK.includes(k))||(coverage&&{t}%4!=1&&k==='composition'))own.delete(id);
        if({json.dumps(look_led(t))}&&(lookKey(id)||id==='nomus'))own.delete(id)}}
      if({t}%4==0){{$('s2_composition').value={json.dumps(HAND)};own.add('s2_composition')}}
      applyPresets(true); if(plan.nostyle){{$('s1_style').value='';own.add('s1_style')}} paintSegs(); showShot();  // (true: as a click on the look, which also replaces what the shuffle above drew from its pool)
      render(); }})()"""


# lengths a constant node might hold, for the cases whose graph the editor has been told about
GRAPH_LEN = [{"seconds": 10.0}, {"length": 300}, {"seconds": 7.5}, {"length": 150}, {"seconds": 12.34}]


def graph_facts(sock):
    """What js/h3_builder.js readGraph reports when a constant node feeds each of these sockets of the builder."""
    src = lambda k, x: {"id": 10 + len(k), "title": k.title(), "type": "PrimitiveFloat" if k == "seconds" else "PrimitiveInt",  # noqa: E731
                        "output": "FLOAT" if k == "seconds" else "INT", "bypassed": False, "muted": False, "missing": False,
                        "value": x, "unit": None, "preview": None}
    return {"ok": True, "builder": {"id": 1, "inputs": {k: src(k, sock[k]) if k in sock else None for k in ("length", "seconds", "width", "height")},
                                    "outputs": {}}, "h3": []}


def test_socket_maths_match_the_node(page, base):
    """framesFromSeconds / align / socketSide in the editor are h3_core's frames_from_seconds / align_frames / socket_side."""
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    secs = [0.01, 0.2, 0.2083, 0.21, 1, 2.0, 3.21, 5, 7, 7.5, 7.99, 10, 12.34, 12.5, 19.99, 149.0, 149.6, 149.68, 149.6875, 149.7, 150, 1e9, 1e300,
            0, -1, -0.0, 5 / 24, 22 / 24, 21.5 / 24, 22.5 / 24] + [k / 48 for k in range(1, 400, 7)] + [k * 0.1 for k in range(1, 200, 3)]
    got = fr.evaluate("xs=>xs.map(framesFromSeconds)", secs)
    want = [core.frames_from_seconds(x) for x in secs]
    assert got == want, [(x, a, b) for x, a, b in zip(secs, got, want) if a != b][:5]
    assert None in want and core.MAX_SOCKET_FRAMES in want and 124 in want and 243 in want and len(set(want)) > 15
    assert fr.evaluate("[framesFromSeconds('5'),framesFromSeconds(null),framesFromSeconds(NaN),framesFromSeconds(Infinity),framesFromSeconds(true)]") == [None] * 5
    assert [core.frames_from_seconds(x) for x in ("5", None, float("nan"), float("inf"), True)] == [None] * 5
    lens = [-5, 0, 1, 4.9, 5, 6, 21, 22, 23, 39, 100, 123, 124, 125, 200, 200.7, 243, 481, 700, 3592, 3600, 10 ** 6, 2 ** 31 - 1]
    assert fr.evaluate("xs=>xs.map(align)", lens) == [core.align_frames(x) for x in lens]
    sides = [-99999, -1, 0, 1, 15.9, 16, 31, 32, 47, 48, 49, 100, 500, 767, 768, 784, 1000, 1344, 1350, 16383, 16384, 16385, 99999, 1e12, 640.5]
    got = fr.evaluate("xs=>xs.map(socketSide)", sides)
    want = [core.socket_side(x, "width", []) for x in sides]
    assert got == want, [(x, a, b) for x, a, b in zip(sides, got, want) if a != b][:5]
    assert fr.evaluate("[socketSide('640'),socketSide(null),socketSide(NaN),socketSide(Infinity)]") == [None] * 4
    assert [core.socket_side(x, "width", []) for x in (None, float("nan"), float("inf"))] == [None] * 3
    assert fr.evaluate("[MAX_SOCKET_FRAMES,MAX_RESOLUTION]") == [core.MAX_SOCKET_FRAMES, core.MAX_RESOLUTION]


def test_megapixel_sizes_match_the_node(page, base):
    """megapixelsOf, mpSize, sizeOf and roundEven in the editor are h3_core's megapixels_of, mp_size and size_of and Python's
    round(): the same number for the same text, and the same size for it in every shape."""
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    rnd = random.Random(7)
    texts = (["0.3", "0.4", "0.98", "1", "2", "16", "0.1", "0.10", "0.05", "0", "-3", "20", "16.01", "1e999", "-1e999", "Infinity", "-Infinity",
              "+Infinity", "1e-999", " 0.4\n", "\t.4e0 ", "+0.4", "4e-1", ".4", "1.", "0.40", "", " ", "abc", "0,4", "0.4 MP", "0x1", "1_0", "nan",
              "NaN", "inf", "\u0660.\u0664", "0.4.0", "--1", "1e", "e1", ".", "+", "\u00a00.4", "0.4\u00a0", "0.4\x0b", "0.4\x0c", "\uff19"]
             + ["0.410400390625", "0.2308502197265625", "0.451416015625"]      # exactly half a step of 32
             + [f"{k / 100:.2f}" for k in range(10, 1601)]                      # every number the selector's own box can hold
             + [repr(rnd.uniform(0.05, 17)) for _ in range(3000)]               # long ones
             + [repr((2 * k + 1) ** 2 / 4096) for k in range(5, 120)]           # exact halves in a square
             + [repr((3 * (2 * k + 1) / 256) ** 2) for k in range(5, 120)])     # exact halves at 16:9
    got = fr.evaluate("ts=>ts.map(megapixelsOf)", texts)
    want = [core.megapixels_of(t) for t in texts]
    assert got == want, [(t, a, b) for t, a, b in zip(texts, got, want) if a != b][:5]
    assert want.count(None) >= 20 and 0.1 in want and 16.0 in want and len(texts) > 4800
    plain = lambda wh: None if wh is None else list(wh)  # noqa: E731
    shapes = core.SHAPES[:-1] + ["custom", "5:4", ""]
    got = fr.evaluate("([ts,shapes])=>shapes.map(sh=>ts.map(t=>sizeOf(sh,'mp','0.3',t)))", [texts, shapes])
    for sh, row in zip(shapes, got):
        want = [plain(core.size_of(sh, "mp", "0.3", t)) for t in texts]
        assert row == want, (sh, [(t, a, b) for t, a, b in zip(texts, row, want) if a != b][:5])
    assert len({tuple(x) for x in got[0]}) > 150  # many different sizes, not one
    # the rounding on its own: Python's round() for every half and its neighbours
    xs = [k / 2 for k in range(800)] + [k + d for k in range(300) for d in (0.49999999999999994, 0.5000000000000001)] + [rnd.uniform(0, 600) for _ in range(2000)]
    assert fr.evaluate("xs=>xs.map(roundEven)", xs) == [round(x) for x in xs]
    assert [round(x) for x in (0.5, 1.5, 2.5, 20.5, 21.5)] == [0, 2, 2, 20, 22]  # an exact half goes to the even one
    # megapixels that are not text, and the other tiers, as the node reads them
    odd = [None, 0.4, 1, True, ["0.4"], {"mp": "0.4"}]
    assert fr.evaluate("xs=>xs.map(megapixelsOf)", odd) == [core.megapixels_of(x) for x in odd] == [None] * 6
    tiers = [("native", "0.3", "2"), ("draft", "0.4", "2"), ("draft", "0.3", "0.4"), ("mp", "0.4", "0.3"), ("MP", "0.3", "0.4"), ("", "", ""), ("mp", "0.3", "")]
    got = fr.evaluate("([tiers,shapes])=>shapes.map(sh=>tiers.map(([t,d,m])=>sizeOf(sh,t,d,m)))", [tiers, shapes])
    assert got == [[plain(core.size_of(sh, t, d, m)) for t, d, m in tiers] for sh in shapes]
    assert fr.evaluate("[MP_MIN,MP_MAX,PIXEL_BUDGET]") == [core.MP_MIN, core.MP_MAX, core.PIXEL_BUDGET]


def test_cast_functions_match_the_node(page, base):
    """The cast's wording, function by function: each of the editor's against h3_core's of the same name, on the same input."""
    import random
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    c, rnd = core.cfg(), random.Random(13)
    A, B, C = "the woman", "a man in a suit, smiling", "the stray dog on the left"
    lists = [[], [A], [A, C], [A, B], [B, A], [A, C, "the child"], [A, B, C], [B, B, B], ["x,y", "z"], [A, C, "p", "q", "r"]]
    assert fr.evaluate("xs=>xs.map(listing)", lists) == [core.listing(x) for x in lists]
    seen = set()
    for items in lists[2:]:
        for k in (0, 1, 2):
            for humans in ([True] * len(items), [False] * len(items), [True] + [False] * (len(items) - 1)):
                for rel, form in (("", ""), ("old friends", ""), ("", "side by side"), ("a couple", "seated around a table")):
                    got = fr.evaluate("a=>groupSentence(...a)", [k, items, humans, rel, form])
                    assert got == core.group_sentence(k, items, humans, rel, form), (got, core.group_sentence(k, items, humans, rel, form))
                    seen.add(got)
        assert fr.evaluate("a=>groupSentence(...a)", [1, items, [True] * len(items)]) == core.group_sentence(1, items, [True] * len(items))
    assert "The three people shown in <Picture 1>, old friends, keep their appearance and clothing: the woman, the stray dog on the left and the child." in seen
    assert "The two figures shown in <Picture 2> keep their appearance: the woman and the stray dog on the left." in seen
    assert "The woman and the stray dog on the left appear together as a couple, seated around a table." in seen
    assert "Five people appear together: the woman, the stray dog on the left, p, q and r." not in seen and len(seen) > 150, len(seen)
    # who a relation or a formation is for, and the note when it is not written
    values = ["old friends", "a couple", "A couple", "an aunt and nephew", "An odd pair", "allies", "acquaintances", "a", "an", "a  pair", "strangers",
              "facing each other", "standing in a line", "side by side", "in a circle", "", "toString", "constructor", "__proto__"]
    for kind in ("relation", "formation"):
        for x in values:
            assert fr.evaluate("a=>groupNeed(...a)", [kind, x]) == list(core.group_need(kind, x)), (kind, x)
            for n in range(0, 6):
                assert fr.evaluate("a=>groupFits(...a)", [kind, x, n]) == core.group_fits(kind, x, n), (kind, x, n)
                for isref in (False, True):
                    assert fr.evaluate("a=>unwrittenNote(...a)", [kind, x, n, isref]) == core.unwritten_note(kind, x, n, isref), (kind, x, n, isref)
    assert fr.evaluate("[PAIR_RE.source,PAIR_RE.flags,FORMATION_SIZE]") == ["^an? ", "i", {k: list(x) for k, x in core.FORMATION_SIZE.items()}]
    assert core.PAIR_RE.pattern == "an? " and core.PAIR_RE.flags & re.I
    assert fr.evaluate("CAST") == core.CAST
    many = fr.evaluate("groupSentence(0,Array(11).fill('a, b'),Array(11).fill(true))")  # past the number words
    assert many == core.group_sentence(0, ["a, b"] * 11, [True] * 11) and many.startswith("11 people appear together: a, b; a, b; "), many
    # who first appears together: by picture, in the order of each group's first member
    for _ in range(60):
        present = sorted(rnd.sample(range(1, 8), rnd.randint(0, 7)))
        intro = rnd.sample(range(1, 8), rnd.randint(0, 3))
        pics = {str(j): rnd.choice([0, 0, 1, 2, None]) for j in range(1, 8)}
        got = fr.evaluate("([p,i,pics])=>introGroups(p,new Set(i),j=>pics[j])", [present, intro, pics])
        want = [[k, g] for k, g in core.intro_groups(present, set(intro), lambda j: pics[str(j)])]
        assert got == want, (present, intro, pics, got, want)
        seen.add(json.dumps(want))
    pics = {"1": 2, "2": 0, "3": 2, "4": 1, "5": 1, "6": None, "7": 0}
    assert fr.evaluate("pics=>introGroups([1,2,3,4,5,6,7],new Set([6]),j=>pics[j])", pics) == [[2, [1, 3]], [0, [2, 7]], [1, [4, 5]]]
    assert core.intro_groups([1, 2, 3, 4, 5, 6, 7], {6}, lambda j: pics[str(j)]) == [(2, [1, 3]), (0, [2, 7]), (1, [4, 5])]
    for voice in ("", "deep, steady", "small child's", "elderly, gravelly", "excited, high-pitched"):
        for accent in ("", "British", "Indian", "American Southern"):
            for ref in (False, True):
                assert fr.evaluate("a=>voicePhrase(...a)", [voice, accent, ref]) == core.voice_phrase(voice, accent, ref)
                for off in (False, True):
                    args = [["the man"], [2], "asks", off, "<d>[English] Hi.</d>", voice, ref, True, accent]
                    assert fr.evaluate("a=>lineSentence(...a)", args) == core.line_sentence(*args), args
    assert fr.evaluate("['','tired','irritated'].map(moodPhrase)") == [core.mood_phrase(x) for x in ("", "tired", "irritated")]
    assert fr.evaluate("[CAST,CAST_FIELDS,SHORT_ORDER,NUM_WORDS,HUMAN]") == [core.CAST, list(core.CAST_FIELDS), list(core.SHORT_ORDER), core.NUM_WORDS, core.HUMAN]
    # the lists of the options file, whatever shape "cast" has
    for cast in (None, [], "x", {}, {"age": None}, {"age": []}, {"age": ["", "old", 5, ["a", 2], None, "young"]}, {"age": {"": 1, "old": 0, "new": 3}},
                 {"age": "old", "extras_doing": [""]}, {"extras_doing": ["", " ", "sit still", "wave"]}, {"extras_doing": {"dance": 2}}, {"extras_doing": 3}):
        got = fr.evaluate("c=>{const was=cfg;cfg={...cfg,cast:c};try{return[Object.keys(CAST).map(castOpts),extrasDoingDefault()]}finally{cfg=was}}", cast)
        cc = dict(c, cast=cast)
        assert got == [[core.cast_options(cc, k) for k in core.CAST], core.extras_doing_default(cc)], (cast, got)
    # the functions that read the cast's fields: the same people set in the editor and handed to the node's functions
    ident = [WM, MN, CH, "animal" + SEP + "stray dog", "object/vehicle" + SEP + "vintage car", ""]
    pools = {"position": core.POSITIONS, "attire": ["", COAT, RAIN], "appearance": ["", "human" + SEP + "tall", "human" + SEP + "elderly"],
             "state": ["", "human" + SEP + "smiling faintly"], "prop": ["", "human" + SEP + "holding a violin"]}
    pools.update({a: [""] + CAST_OPTS[a][:3] for a in core.CAST_FIELDS})
    pools["age"] = ["", "elderly", "teenage"]
    kinds, notes, names, piles = set(), set(), set(), 0
    for q in range(70):
        vals = {}
        for j in (1, 2, 3):
            vals[f"subj{j}_identity"] = ident[rnd.randrange(6)] if q % 4 else ident[rnd.randrange(2)]
            for a, pool in pools.items():
                vals[f"subj{j}_{a}"] = rnd.choice(pool[:2] if q % 4 == 0 and a != "position" else pool) if rnd.random() < (0.35 if q % 4 == 0 else 0.6) else pool[0]
        vals.update(extras_who=rnd.choice(["", "dozens of people"]), extras_doing=rnd.choice(CAST_OPTS["extras_doing"]), extras_pic=rnd.random() < 0.5)
        fr.evaluate(ADD_PROPS)
        fr.evaluate("""vals=>{$('matchType').checked=false;for(const[k,x]of Object.entries(vals)){const e=$(k);if(e.type==='checkbox')e.checked=x;else e.value=x}
          for(let j=1;j<=3;j++)filterSubj(j)}""", vals)
        kw = fr.evaluate("getState().vals")
        assert {k: kw[k] for k in vals} == vals, {k: (kw[k], x) for k, x in vals.items() if kw[k] != x}
        slots = [j for j in (1, 2, 3) if kw[f"subj{j}_identity"]]
        got = fr.evaluate("""slots=>[slots.map(j=>[full2(j),shortKind(j,slots),short2(j,slots),picItem(j,slots),live2(j),isHuman(j),SHORT_ORDER.map(a=>detailOf(j,a)),CAST_FIELDS.map(a=>castVal(j,a)),lookNote(j),body3(j)]),
          sameNameNotes(slots),[0,1,2].flatMap(p=>[false,true].map(o=>extrasSentence(p,o)))]""", slots)
        want = [[[core.full2(kw, j, WN), list(core.short_kind(kw, j, slots)), core.short2(kw, j, slots), list(core.pic_item(kw, j, slots)), core.live2(kw, j), core.is_human(kw, j),
                  [core.detail_of(kw, j, a) for a in core.SHORT_ORDER], [core.cast_val(kw, j, a) for a in core.CAST_FIELDS],
                  core.look_note(kw, j, WN), core.body3(kw, j)] for j in slots],
                core.same_name_notes(kw, slots), [core.extras_sentence(kw, c, p, o) for p in (0, 1, 2) for o in (False, True)]]
        assert got == want, (q, kw, [(a, b) for a, b in zip(got, want) if a != b])
        piles += sum(1 for x in want[0] if x[-2])  # someone with a build and four or more look details
        kinds |= {x[1][1] for x in got[0]}
        notes |= {re.sub(r"\d", "N", n).split('"')[0] for n in got[1]}
        names |= {x[0] for x in got[0]} | set(got[2])
    assert kinds == {"", "position", "attire", "hair", "appearance", "age"}, kinds
    assert notes == {"Subject N and Subject N would both read ", "Subject N reads "}, notes
    assert piles >= 3, piles
    assert any("dressed in" in x and "with " in x for x in names) and any(x.startswith("In the background, the other people shown in <Picture 2>") for x in names), names
    fr.evaluate("$('matchType').checked=true")


# the shapes a definition takes (ref_definition), each of which the function-level test below must meet
REF_DEF_KINDS = {"in a picture": r"^the [^<]* in <Picture \d>", "in a video": r"^the [^<]* in <Video \d>", "placed in a picture": r"^the [^<]* of <Picture \d>",
                 "placed in a video": r"^the [^<]* of <Video \d>", "across a sheet": r"^the [^<]* across the panels of <Picture \d>",
                 "features after the source": r"^the [^<]*<(Picture|Video) \d>, ", "in words": r"^an? [^<]*$", "in words, placed": r"^an? [^<]*, [a-z ]+ of the frame$",
                 "attributes from a picture": r"^an? .*, taking selected attributes from <Picture \d>$", "attributes from a video": r"^an? .*, taking selected attributes from <Video \d>$",
                 "loosely based on a picture": r"^an? .*, loosely based on <Picture \d>$", "loosely based on a video": r"^an? .*, loosely based on <Video \d>$",
                 "placed, then attributes taken": r"of the frame, taking selected attributes from <", "an elderly fisherman, once": r"^(an|the) elderly fisherman\b"}


def test_ref_functions_match_the_node(page, base):
    """Full reference, function by function: each of the editor's against h3_core's of the same name, on the same input."""
    import random
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    rnd = random.Random(17)
    assert fr.evaluate("[REF_VIDEO,REF_AUDIO,COPY_ROLES,AUDIO_LINES]") == [{k: list(x) for k, x in core.REF_VIDEO.items()}, core.REF_AUDIO, list(core.COPY_ROLES), core.AUDIO_LINES]
    assert set(core.REF_VIDEO) == set(core.VIDEO_ROLES[1:]) and set(core.REF_AUDIO) == set(core.AUDIO_ROLES[1:]) == set(core.AUDIO_LINES)
    for mk in core.RETENTION:
        assert fr.evaluate("a=>explain(...a)", [mk, "<Subject 2>", "<Video 3>"]) == core.explain(mk, "<Subject 2>", "<Video 3>")
    shots = [[], [1], [2], [1, 3], [1, 2, 3, 4, 5], [5]]
    pairs = [[a, b] for a in shots for b in shots]
    assert fr.evaluate("xs=>xs.map(([a,b])=>shotsNote(a,b))", pairs) == [core.shots_note(a, b) for a, b in pairs]
    assert fr.evaluate("xs=>xs.map(x=>shotsNote(x))", shots) == [core.shots_note(x) for x in shots]
    assert core.shots_note([]) == "not in any shot" and core.shots_note([1, 3]) == "appears in [Shot 1], [Shot 3]"
    assert core.shots_note([], [2]) == "voice only, [Shot 2]" and core.shots_note([1], [2]) == "appears in [Shot 1]"
    styles = ["", "cinematic live-action", "35mm film look", "anime", "my own style", "a look", "Look", "outlook ", "stylee", "look\n", "STYLE", "8-bit", "x.y",
              "in the style of a 1990s sitcom", "In Noir", "inky", "an  old look", "The Wes Anderson style", "\ufeffwatercolor\u3000", "a-frame", "some style"]
    labels = [[], ["<Subject 2>"], ["<Subject 2>", "<Subject 3>"], ["<Subject 4>", "<Subject 5>", "<Subject 6>"]]
    got = fr.evaluate("([ss,ls])=>ss.flatMap(x=>ls.map(l=>styleOpening(x,l)))", [styles, labels])
    assert got == [core.style_opening(x, l) for x in styles for l in labels], [(a, b) for a, b in zip(got, [core.style_opening(x, l) for x in styles for l in labels]) if a != b]
    assert {"", "The target video uses a 35mm film look.", "The target video uses an anime style. It follows the visual style of <Subject 2>.",
            "The target video follows the visual style of <Subject 4>, <Subject 5> and <Subject 6>.", "The target video uses a Look.",
            "The target video uses a look.", "The target video uses an outlook style.", "The target video uses a STYLE.", "The target video uses a stylee style.",
            "The target video is in the style of a 1990s sitcom.", "The target video is In Noir.", "The target video uses an inky style.",
            "The target video uses The Wes Anderson style.", "The target video uses a watercolor style.", "The target video uses an a-frame style.",
            "The target video uses some style."} <= set(got), sorted(set(got))
    # the functions that read a subject: the same people set in the editor and handed to the node's functions
    ident = [WM, MN, CH, "animal" + SEP + "stray dog", "object/vehicle" + SEP + "vintage car", "", "human" + SEP + "elderly fisherman"]
    pools = {"position": core.POSITIONS, "attire": ["", COAT, RAIN], "appearance": ["", "human" + SEP + "tall", "human" + SEP + "elderly"],
             "state": ["", "human" + SEP + "smiling faintly"], "prop": ["", "human" + SEP + "holding a violin"], "source": core.SOURCES}
    pools.update({a: [""] + CAST_OPTS[a][:3] for a in core.CAST_FIELDS})
    pools["age"] = ["", "elderly", "teenage"]
    pools["retention"] = core.RETENTION
    seen = set()
    for q in range(60):
        vals = {}
        for j in (1, 2, 3):
            vals[f"subj{j}_identity"] = ident[rnd.randrange(len(ident))]
            for a, pool in pools.items():
                vals[f"subj{j}_{a}"] = rnd.choice(pool) if rnd.random() < 0.6 else pool[0]
        fr.evaluate(ADD_PROPS)
        fr.evaluate("""vals=>{$('matchType').checked=false;for(const[k,x]of Object.entries(vals)){const e=$(k);if(e.type==='checkbox')e.checked=x;else e.value=x}
          for(let j=1;j<=3;j++)filterSubj(j)}""", vals)
        kw = fr.evaluate("getState().vals")
        assert {k: kw[k] for k in vals} == vals, {k: (kw[k], x) for k, x in vals.items() if kw[k] != x}
        slots = [j for j in (1, 2, 3) if kw[f"subj{j}_identity"]]
        got = fr.evaluate("slots=>slots.map(j=>[core2(j),look2(j),full2(j),refDefinition(j),refDefinition(j,true),refFirst(j)])", slots)
        want = [[core.core2(kw, j), core.look2(kw, j, WN), core.full2(kw, j, WN), core.ref_definition(kw, j, w=WN), core.ref_definition(kw, j, True, WN),
                 list(core.ref_first(kw, j, WN))] for j in slots]
        assert got == want, (q, kw, [(a, b) for a, b in zip(got, want) if a != b])
        for x in got:
            assert x[2] == x[1] + "".join(", " + y for y in fr.evaluate("j=>live2(j)", slots[got.index(x)])), x  # the full mention: what stays, then the moment
            for d in (x[3], x[4]):
                seen |= {k for k, rx in REF_DEF_KINDS.items() if re.search(rx, d)}
    assert seen == set(REF_DEF_KINDS), set(REF_DEF_KINDS) - seen
    fr.evaluate("$('matchType').checked=true")


def test_task_types_and_audio_match_the_node(page, base):
    """Task 18, function by function: the task types and their reasons, the voices bound to speakers and the layers of the
    sound, on random reference setups, against h3_core's of the same name."""
    import random
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    rnd = random.Random(18)
    assert fr.evaluate("[TASKS_V2,AUDIO_LAYERS,AUDIO_SUMMARY,VOICE_REF]") == [core.TASKS_V2, core.AUDIO_LAYERS, core.AUDIO_SUMMARY, {k: list(x) for k, x in core.VOICE_REF.items()}]
    assert fr.evaluate("LAYER_LINES") == {f"{a}|{str(b).lower()}": x for (a, b), x in core.LAYER_LINES.items()}
    pools = {"pic{}_role": (range(1, 10), core.PIC_ROLES), "video{}_role": ((1, 2, 3), core.VIDEO_ROLES), "video{}_soundtrack": ((1, 2, 3), core.SOUNDTRACK),
             "audio{}_role": ((1, 2, 3), core.AUDIO_ROLES), "audio{}_voice_of": ((1, 2, 3), ["", "1", "2", "3"]), "audio{}_layer": ((1, 2, 3), core.AUDIO_LAYERS),
             "s{}_anchor": (range(1, 6), core.PICS[:5]), "subj{}_source": ((1, 2, 3), core.SOURCES)}
    seen, kinds = set(), set()
    for q in range(80):
        vals = {k.format(n): (pool[0] if rnd.random() < 0.5 else rnd.choice(pool)) for k, (ns, pool) in pools.items() for n in ns}
        vals.update({f"subj{j}_identity": rnd.choice(["", WM, MN]) for j in (1, 2, 3)})
        fr.evaluate("""vals=>{for(const[k,x]of Object.entries(vals)){const e=$(k);if(e.type==='checkbox')e.checked=x;else e.value=x}}""", vals)
        kw = fr.evaluate("getState().vals")
        assert {k: kw[k] for k in vals} == vals
        slots = [j for j in (1, 2, 3) if kw[f"subj{j}_identity"]]
        for n in (1, 2, 5):
            got = fr.evaluate("([s,n])=>taskTypes(s,n)", [slots, n])
            assert got == [list(x) for x in core.task_types(kw, slots, n)], (q, n, kw, got)
            seen |= {t for t, _ in got}
            kinds |= {why.split("> ")[-1].split(" <")[0] if "<" in why else why for _, why in got}
        assert fr.evaluate("s=>timbres(s)", slots) == {str(j): x for j, x in core.timbres(kw, slots).items()}, q
        for silent, nomus in ((False, False), (True, False), (False, True)):
            got = fr.evaluate("([a,b])=>{const W=[];return[audioLayers(a,b,W),W.map(w=>w[1])]}", [silent, nomus])
            notes = []
            want = core.audio_layers(kw, silent, nomus, notes)
            assert got == [[list(want[0]), list(want[1])], [m for _, m in notes]], (q, silent, nomus, got, want, notes)
    assert seen == set(core.TASKS_V2), seen
    assert len(kinds) >= 10, kinds


def test_wording_of_matches_the_node(page, base):
    """The wording version of a saved state, as the editor (wordingOf, which decides the old-state note) and the node
    (wording_of) read it from the same JSON, hand-edited values included."""
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    texts = ["2", "1", "3", "2.0", "1.9", "-3", "0", "1e400", "-1e400", "9" * 400, "-" + "9" * 400, "true", "null", "[2]", "{}",
             '"2"', '"3"', '"x"', '""', '" 2.5\\n"', '"Infinity"', '"-Infinity"', '"NaN"', '"inf"', '"2_0"', '"0x10"', '"2x"', '"1."', '".5e1"',
             '"\\u0662"', '"\\u00a02"', '"' + "9" * 400 + '"', '"1e400"', '"+2"', '"2 2"', '" "']
    got = fr.evaluate("ts=>ts.map(t=>wordingOf(JSON.parse(t)))", texts)
    want = [core.wording_of(json.loads(t)) for t in texts]
    assert got == want, [(t, a, b) for t, a, b in zip(texts, got, want) if a != b]
    assert want.count(2) == 5 and want.count(3) == 2 and want.count(4) == 6, want  # 13 read as 2 or above


def test_preview_equals_queued_prompt(page, base):
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    bad, seen, graphed = 0, {}, 0
    for t in range(N):
        fr.evaluate("setGraph(null)")  # the case before may have left its graph
        fr.evaluate(setup_js(t))
        preview, wh, frames = fr.evaluate("last.plain"), fr.evaluate("last.wh"), fr.evaluate("ui.len")
        frame.locator("#bSave").click()
        state = wait_msg(page, "h3pb:save", t + 1)["state"]
        assert state["vary"] == [], state["vary"]
        assert state["wording"] == WN, state.get("wording")  # the editor's own wording, which the node then uses
        assert AS_PIC not in preview, preview
        # the sockets. Wired to what the editor previews: the length socket; the seconds socket (a round number of
        # seconds below the frame count, as a duration node would give); width and height before snapping to 32.
        # Wired to another length than the editor's own: the node's text must then be what the editor composes for
        # that real length, cut times included, from the same saved proportions.
        sock, own = {}, frames
        if t % 7 == 5:
            sock["length"] = OTHER_LEN[t // 7 % len(OTHER_LEN)]
            frames = core.align_frames(sock["length"])
        elif t % 7 == 6:
            sock["seconds"] = OTHER_SEC[t // 7 % len(OTHER_SEC)]
            frames = core.frames_from_seconds(sock["seconds"])
        elif t % 5 == 2:
            sock["length"] = 200 + t
        elif t % 7 == 3:
            sock["seconds"] = (frames - 3) / 24
        if t % 9 == 7:
            sock.update(width=wh[0] + 10, height=wh[1] - 6)
        if t % 5 == 0:
            # Every fifth case the add-on has read the graph: constants feed the sockets, so the editor's own preview (text,
            # cut times, size, length) is already for what the node will be given. Cases with no socket yet get one here.
            if not {"length", "seconds"} & set(sock):
                sock.update(GRAPH_LEN[t // 5 % len(GRAPH_LEN)])
            if t % 10 == 0 and "width" not in sock:
                sock.update(width=1000 + t, height=500 - t)
            frames = core.align_frames(sock["length"]) if "length" in sock else core.frames_from_seconds(sock["seconds"])
            wh = [core.socket_side(sock.get(k), k, []) or wh[i] for i, k in enumerate(("width", "height"))]
            fr.evaluate(f"setGraph({json.dumps(graph_facts(sock))})")
            preview, wh2, frames2 = fr.evaluate("[last.plain,last.wh,last.frames]")
            assert wh2 == wh and frames2 == frames and fr.evaluate("ui.len") == own == state["ui"]["len"], (t, sock, wh2, frames2)
            assert fr.evaluate("JSON.stringify(stateForSave())===LOADED")  # facts about the graph are not settings
            graphed += 1
        elif frames != own:
            preview, wh2 = fr.evaluate(f"(()=>{{const r=compose({frames});last=r;return [r.plain,r.wh]}})()")
            assert wh2 == wh and fr.evaluate("ui.len") == own == state["ui"]["len"]
        warns = fr.evaluate("last.W.map(w=>w[1])")
        # Full reference: the label of each section on its own line, a line per definition, per retention line and per shot
        sect = ref_sections(preview) if state["ui"]["mode"] == "ref2va" else None
        desc = "detailed_description: " + " ".join(sect["detailed_description"]) if sect else next(x for x in preview.split("\n") if "description: " in x)
        shot1 = desc.split("[Shot 2]")[0]
        # look, framing and place all left to the picture: shot 1 then has none of the words those lists could add
        bare = state["ui"]["mode"] in core.FRAME_PICS and all(state["vals"][k] == AS_PIC for k in ("s1_style", "s1_composition", "s1_setting"))
        if bare:
            assert not [o for o in SCENE if o and o.lower() in shot1.lower()], shot1
        light = state["ui"]["mode"] in core.FRAME_PICS and all(state["vals"]["s1_" + k] == AS_PIC for k in PIC3)
        if light:  # time of day, atmosphere and lighting left to the picture: none of their words in shot 1
            assert not [o for o in LIGHT if o.lower() in shot1.lower()], shot1
        # a framing is followed by a colon only when the place or the conditions follow it; else it ends with a full stop
        assert not re.search(r": (?!<d>)[A-Z<]", desc.split(": ", 1)[1]), (t, desc)
        stops = [i for i, x in enumerate(desc.split("[Shot ")[1:], 1) if state["vals"][f"s{i}_composition"] not in ("", AS_PIC) and (
            (core.cap(state["vals"][f"s{i}_composition"]) if i == 1 else core.art(state["vals"][f"s{i}_composition"])) + ". ") in x]
        seen["a framing that ends with a full stop"] = seen.get("a framing that ends with a full stop", 0) + bool(stops)
        seen["a later shot's framing that ends with a full stop"] = seen.get("a later shot's framing that ends with a full stop", 0) + any(i > 1 for i in stops)
        # someone already introduced who does nothing in a shot has no sentence of their own; a shot that names nobody in it
        # says who it shows (never in shot 1, where everyone is introduced)
        assert "The shot shows " not in shot1, (t, shot1)
        cast = [j for j in (1, 2, 3) if state["vals"][f"subj{j}_identity"]]
        for what in ("someone introduced before, quiet and not named", "a shot that says who it shows", "a group sentence with no filler after it"):
            seen.setdefault(what, 0)
        quiet = [(i, x) for i, x in enumerate(desc.split("[Shot ")[1:], 1) if "present in the scene" not in x and any(
            state["vals"][f"s{i}_subj{j}_here"] and not core.strip(state["vals"][f"s{i}_subj{j}_action"]) for j in cast)]
        seen["someone introduced before, quiet and not named"] += any("The shot shows " not in x for _, x in quiet)
        seen["a shot that says who it shows"] += any("The shot shows " in x for _, x in quiet)
        seen["a group sentence with no filler after it"] += any(" appear together" in x or " keep their appearance" in x for _, x in quiet)
        is_mp = state["vals"]["tier"] == "mp" and state["vals"]["shape"] != "custom"
        mp_x = core.megapixels_of(state["vals"]["mp"])
        for what, there in (("two or more lines in shot 1", shot1.count("<d>") >= 2), ("three lines in shot 1", shot1.count("<d>") == 3),
                            ("a line in shot 2", "[Shot 2]" in desc and "<d>" in desc.split("[Shot 2]")[1].split("[Shot 3]")[0]),
                            ("two speakers together", bool(re.search(r"\(S\d,S\d\) \w+( out)? together, <d>", desc))),
                            ("three speakers together", bool(re.search(r"\(S1,S2,S3\) [a-z ]+, <d>", desc))),
                            ("voiceover", " says in an off-screen voiceover" in desc),
                            ("voiceover together", " say together in an off-screen voiceover, " in desc),
                            ("closed lips", "lips remain completely closed." in desc),
                            ("voiceover without lips", bool(re.search(r"off-screen voiceover[:,] <d>[^<]*</d>(?! while)", desc))),
                            ("a second speaker number", "(S2) " in desc), ("a third speaker number", "(S3) " in desc),
                            ("a verb other than says", bool(re.search(r"\(S\d\) (asks|replies|whispers|shouts|murmurs|calls out|sings)[:, ]", desc))),
                            ("a plural verb", bool(re.search(r"\) (ask|reply|whisper|shout|murmur|call out|sing) together", desc))),
                            ("Japanese", "<d>[Japanese] " in desc), ("the odd line", ODD in desc), ("the odd language", "<d>[$'] " in desc),
                            ("a voice phrase", bool(re.search(r" with an? [a-z, ]+ voice \(S\d\)| in an? [a-z, ]+ voice, <d>", desc))),
                            ("a line left out", any("left out" in w or "written without them" in w for w in fr.evaluate("last.W.map(w=>w[1])"))),
                            ("full reference dialogue", bool(re.search(r"<Subject \d> \(S\d\) ", desc))),
                            ("as in the picture, in a picture mode", state["ui"]["mode"] in core.FRAME_PICS and AS_PIC in state["vals"].values()),
                            ("a picture-mode shot 1 with no look, framing or place", bare),
                            ("a picture-mode shot 1 with no time of day, atmosphere or lighting", light),
                            ("time of day left to the picture in a later shot", state["ui"]["mode"] in core.FRAME_PICS and any(
                                state["vals"][f"s{i}_time_of_day"] == AS_PIC for i in range(2, desc.count("[Shot ") + 1))),
                            ("as in the picture without an input picture", any(AS_PIC in w for w in warns)),
                            ("on-screen text", ' reading "' in desc and '" is clearly visible.' in desc),
                            ("on-screen text in shot 2", "[Shot 2]" in desc and "clearly visible" in desc.split("[Shot 2]")[1].split("[Shot 3]")[0]),
                            ("on-screen quotation marks changed", any("on-screen text: changed the quotation marks" in w for w in warns)),
                            ("on-screen quotation marks removed", any("on-screen text: removed the quotation marks" in w for w in warns)),
                            ("a dollar sign in on-screen text", bool(re.search(r' reading "[^"]*\$[&$]', desc))),
                            ("quoted speech in the extra text", any("on-screen text box" in w for w in warns)),
                            ("a note about a spoken line", any(NOTE_RE.search(w) and ", line" in w for w in warns)),
                            ("more spoken words than fit in a shot", any(re.match(r"Shot \d has \d+ spoken words in \d+\.\d s; about \d+ fit at 2\.5 words a second\. ", w) for w in warns)),
                            ("a draft size", state["vals"]["tier"] == "draft" and state["vals"]["shape"] != "custom"
                             and wh == list(core.SIZES[state["vals"]["shape"]][state["vals"]["draft"]])),
                            ("a native size other than 16:9", state["vals"]["tier"] == "native" and state["vals"]["shape"] not in ("custom", "16:9")
                             and wh == list(core.SIZES[state["vals"]["shape"]]["native"])),
                            ("a megapixel size", is_mp and mp_x is not None and wh == list(core.size_of(state["vals"]["shape"], "mp", None, state["vals"]["mp"]))),
                            ("megapixels that are not a number", is_mp and mp_x is None and wh == list(core.SIZES[state["vals"]["shape"]]["native"])),
                            ("megapixels above the pixel budget", is_mp and mp_x is not None and wh[0] * wh[1] > core.PIXEL_BUDGET
                             and any("is above H3's pixel budget" in w for w in warns)),
                            ("a custom size that snaps", any(w.startswith("Custom size 1350×770 snapped") for w in warns)),
                            ("a size above the pixel budget", any("is above H3's pixel budget" in w for w in warns)),
                            ("reference pictures at max", state["vals"]["refsize"] == "max")):
            seen[what] = seen.get(what, 0) + bool(there)
        assert "aspect" not in state["vals"] and not [k for k in state["vals"] if k.endswith("_cut")]
        # the chips: saved as they were set, and the fields they govern hold exactly what the chips say
        mount, cover, tempo = chips_of(t)
        vals, n, pic = state["vals"], state["ui"]["shots"], state["ui"]["mode"] in core.FRAME_PICS
        assert [vals["mount"], vals["coverage"], vals["tempo"]] == [mount, cover, tempo], (t, vals["mount"], vals["coverage"], vals["tempo"])
        assert state["own"] == sorted(state["own"]) and all(isinstance(x, str) for x in state["own"])
        cam_led, frame_led = bool(mount) and t % 3 != 2, bool(cover) and t % 4 != 1
        # the look: saved by name, and the fields it leads hold its first values in every shot (the style only where
        # there is no input picture); the music line is the look's
        lk = look_of(t)
        L = LOOKS.get(lk)
        assert vals["look"] == lk and vals["lookDice"] is True, (t, vals["look"])
        music = "non_diegetic_music: " + sect["non_diegetic_music"][0] if sect else next(x for x in preview.split("\n") if x.startswith("non_diegetic_music: "))
        music = re.sub(r" (The score follows the style of <Audio \d>|<Audio \d> is directly reused as the complete audience-only score)\.", "", music)  # (an audio file's layer)
        if look_led(t):  # (in a picture mode the style, lighting and atmosphere are the picture's)
            assert vals["s1_style"] == (AS_PIC if pic else L["style"][0]), (t, vals["s1_style"])
            for i in range(1, 6):
                assert [vals[f"s{i}_lighting"], vals[f"s{i}_atmosphere"]] == ([AS_PIC] * 2 if pic else [L["lighting"][0], L["atmosphere"][0]]), (t, i)
            assert vals["snd_ambient"] == L["snd_ambient"][0] and vals["nomus"] is (L.get("nomus") is True), (t, lk)
            bits = [x for x in (L[k][0] if k in L else core.opts_of(MUSIC[k[4:]])[0] for k in ("mus_" + m for m in MUSIC)) if x]
            assert [vals["mus_" + m] for m in MUSIC] == [L["mus_" + m][0] if "mus_" + m in L else core.opts_of(MUSIC[m])[0] for m in MUSIC], (t, lk)
            assert music == "non_diegetic_music: " + ("N/A" if L.get("nomus") else core.cap(bits[0]) + "".join(", " + x for x in bits[1:]) + "."), (t, music)
            assert not [x for x in state["own"] if x.startswith(("mus_", "snd_ambient", "nomus")) or x.endswith(("_lighting", "_atmosphere", "_style"))], state["own"]
        for name in LOOKS:
            seen["look: " + name] = seen.get("look: " + name, 0) + bool(look_led(t) and lk == name and (pic or (
                f"The target video uses {core.art(L['style'][0])}" in sect["detailed_description"][0] if sect else core.cap(L["style"][0]) + ". " in shot1)))
        for what, there in (("a look whose fields stay the user's", bool(lk) and not look_led(t) and "s1_lighting" in state["own"]),
                            ("a look that sets the chips", look_chips(t) and not {"mount", "coverage", "tempo"} & set(state["own"])),
                            ("chips kept from a look", bool(lk) and not look_chips(t) and {"mount", "coverage"} <= set(state["own"])),
                            ("a look in a picture mode, style left to the picture", look_led(t) and pic and vals["s1_style"] == AS_PIC),
                            ("a look in a picture mode, lighting and atmosphere left to the picture", look_led(t) and pic and not any(
                                x in desc for x in L["lighting"] + L["atmosphere"] if x) and AS_PIC == vals["s1_lighting"] == vals["s2_atmosphere"]),
                            ("a look's lighting without a picture", look_led(t) and not pic and bool(L["lighting"][0]) and L["lighting"][0] in desc.lower()),
                            ("a look with no score", look_led(t) and music.endswith(": N/A") and vals["nomus"] is True)):
            seen[what] = seen.get(what, 0) + bool(there)
        if cam_led:
            assert all([vals[f"s{i}_{k}"] for k in ("motion", "amp", "speed")] == list(MOUNT[mount][:3]) for i in range(1, 6)), (t, mount)
            assert not [x for x in state["own"] if x.endswith(("_motion", "_amp", "_speed"))], state["own"]
        want = [AS_PIC if pic and i == 1 else HAND if t % 4 == 0 and i == 2 else COVER[cover](i, n) for i in range(1, n + 1)] if frame_led else None
        if frame_led:
            assert [vals[f"s{i}_composition"] for i in range(1, n + 1)] == want, (t, cover, n, [vals[f"s{i}_composition"] for i in range(1, n + 1)])
        if tempo != "custom":
            assert n == len(TEMPO[tempo]) + 1 and [vals[f"s{i}_cutp"] for i in range(2, n + 1)] == TEMPO[tempo], (t, tempo, n)
        parts = desc.split("[Shot ")[1:]
        for name in MOUNT:
            seen["mount: " + name] = seen.get("mount: " + name, 0) + bool(
                cam_led and mount == name and all(x.count("The camera ") == 1 and MOUNT[name][3] in x for x in parts))
        for name in COVER:
            seen["coverage: " + name] = seen.get("coverage: " + name, 0) + bool(
                frame_led and cover == name and len(parts) > 1 and all(
                    any((" the camera cuts to a" + ("n " if w[0] in "aeiou" else " ") + w + end) in x for end in (": ", ". ")) for w, x in list(zip(want, parts))[1:]))
        for name in TEMPO:
            seen["tempo: " + name] = seen.get("tempo: " + name, 0) + (tempo == name)
        for what, there in (("a camera move kept from a mount", bool(mount) and not cam_led and any(k.endswith("_motion") for k in state["own"])),
                            ("a framing set by hand, kept under a coverage", frame_led and t % 4 == 0 and len(parts) > 1 and f" an {HAND}: " in parts[1]),
                            ("coverage leaves shot 1 to the picture", frame_led and pic and vals["s1_composition"] == AS_PIC and n > 1),
                            ("framings kept from a coverage", bool(cover) and not frame_led and [vals[f"s{i}_composition"] for i in range(1, n + 1)]
                             != [COVER[cover](i, n) for i in range(1, n + 1)])):
            seen[what] = seen.get(what, 0) + bool(there)
        out = UI().run(json.dumps(state), 0, core.PICK_MODES[0], core.CHECKS[0], **sock)
        # cut times: read back from the text, always in order and inside the real clip
        n, written = state["ui"]["shots"], desc.count("[Shot ")
        cp = [state["vals"][f"s{i}_cutp"] for i in range(2, n + 1)]
        tenths = [round((int(m) * 60 + float(x)) * 10) for m, x in CUT_RE.findall(desc)]
        assert len(tenths) == written - 1 and all(a < b for a, b in zip([0] + tenths, tenths)) and all(x * 24 < frames * 10 for x in tenths), (t, tenths)
        assert tenths == core.cut_tenths(frames, [core.cutp_of(p, i, n) for i, p in enumerate(cp, 2)]), (t, tenths)
        even = core.cut_tenths(frames, [(i - 1) / n for i in range(2, n + 1)])
        for what, there in (("the seconds socket", "seconds" in sock and "Length comes from the seconds input: " in out[6]),
                            ("three shots", written == 3), ("four shots", written == 4), ("five shots", written == 5),
                            ("a cut moved from even spacing", written == n and tenths != even),
                            ("even default cuts", n > 1 and not any(cp)),
                            ("cuts put in order", n > 2 and "" not in cp and cp != sorted(cp)),
                            ("a line in shot 4", "[Shot 4]" in desc and "<d>" in desc.split("[Shot 4]")[1].split("[Shot 5]")[0]),
                            ("a line in shot 5", "[Shot 5]" in desc and "<d>" in desc.split("[Shot 5]")[1]),
                            ("on-screen text in shot 5", "[Shot 5]" in desc and "clearly visible" in desc.split("[Shot 5]")[1]),
                            ("a length input that differs from the editor's length", "length" in sock and frames != own),
                            ("a seconds input that differs from the editor's length", "seconds" in sock and frames != own),
                            ("a different wired length with cuts", frames != own and written > 1),
                            ("shots dropped by a short wired length", written < n and any(w.startswith("The clip is too short for ") for w in warns)),
                            ("a shot under one second", any("lasts under 1 second" in w for w in warns)),
                            ("the width and height sockets", "width" in sock and f"Size comes from the width/height inputs: {wh[0]}×{wh[1]}." in out[6])):
            seen[what] = seen.get(what, 0) + bool(there)
        assert out[7] == state["vals"]["refsize"], (t, out[7])
        # the cast: the further fields, the names, the group sentences, the extras. What is expected comes from the saved state.
        mode, isref = state["ui"]["mode"], state["ui"]["mode"] == "ref2va"
        assert mode == mode_of(t), (t, mode)
        assert {k: vals[k] for k in cast_case(t)["vals"]} == cast_case(t)["vals"], (t, {k: vals[k] for k, x in cast_case(t)["vals"].items() if vals[k] != x})
        slots = [j for j in (1, 2, 3) if vals[f"subj{j}_identity"]]
        human = {j: core.is_human(vals, j) for j in slots}
        inshot = [j for j in slots if any(vals[f"s{i}_subj{j}_here"] for i in range(1, written + 1))]
        tied = [j for j in inshot if pic_of(vals, mode, j)]
        kinds = {j: core.short_kind(vals, j, slots) for j in slots}
        defs = "\n".join(sect["subject_definitions"]) if isref else ""
        for a in VISUAL:  # each field: written for someone who is described in words (never for someone who is not a person)
            ph = lambda j: core.mood_phrase(vals[f"subj{j}_{a}"]) if a == "mood" else PHRASE[a].format(vals[f"subj{j}_{a}"])  # noqa: E731
            seen["cast field: " + a] = seen.get("cast field: " + a, 0) + any(
                human[j] and vals[f"subj{j}_{a}"] and ph(j) in preview for j in slots)
            for j in slots:  # (unless a person of the cast has the very same value)
                if vals[f"subj{j}_{a}"] and not human[j] and not any(  # (... or a look that reads the same: "middle-aged")
                        human[o] and vals[f"subj{j}_{a}"] in (vals[f"subj{o}_{a}"], core.strip(vals[f"subj{o}_appearance"])) for o in slots):
                    assert ph(j) not in preview, (t, j, a, preview)
                    seen["a field of someone who is not a person, left out"] = seen.get("a field of someone who is not a person, left out", 0) + 1
        # someone who is in an input picture gets no look the picture may not have: no build, marks or colours of theirs,
        # and an age, hair, look or wardrobe only as the detail of a short name
        kept_out = False
        for j in tied:
            for a in ("build", "proportions", "marks", "palette", "age", "hair"):
                x = vals[f"subj{j}_{a}"]
                if not x or not human[j] or kinds[j][1] == a or any(o != j and x in (vals[f"subj{o}_{a}"], core.strip(vals[f"subj{o}_appearance"])) for o in slots):
                    continue
                assert (PHRASE[a].format(x) if a != "age" and a != "build" else " " + x + " ") not in desc, (t, j, a, x, desc)
                kept_out = True
        picgroup = re.findall(r"The (two|three) (people|figures) shown in <Picture (\d)>(?:, [^:.]+,)? keep their appearance(?: and clothing)?: ", desc)
        fresh = any(core.cap(kinds[j][0]) + ", " + core.live2(vals, j)[0] + ", " in desc or core.cap(kinds[j][0]) + ", " + core.live2(vals, j)[0] + " " in desc
                    for j in tied if core.live2(vals, j)) and bool(picgroup)
        for what, there in (("a body said again in a later shot", ", still " in desc), ("clothes fitted to a build", core.FITTED in desc),
                            ("a group sentence for two people of a picture", any(g[0] == "two" for g in picgroup)),
                            ("a group sentence for three people of a picture", any(g[0] == "three" for g in picgroup)),
                            ("a group in the second picture", any(g[2] == "2" for g in picgroup)),
                            ("a group with someone who is not a person", bool(re.search(r"(The|Two|Three|two|three) figures (shown in|appear together)", desc))
                             or (" appear together" in desc and not isref and len([j for j in inshot if not human[j]]) > 0 and bool(re.search(r"[A-Z][^.:]* and an? [^.:]* appear together" + GROUP_TAIL + r"\.", desc)))),
                            ("a group sentence for people described in words", bool(re.search(r"[A-Z][^.:;]* and [^.:;]* appear together" + GROUP_TAIL + r"\.", desc)
                                                                                     or re.search(r"(?:Two|Three) (?:people|figures) appear together" + GROUP_TAIL + ":", desc))),
                            ("a group sentence with semicolons", bool(re.search(r"(Two|Three) (people|figures) appear together" + GROUP_TAIL + r": [^.]*; and ", desc))),
                            ("three described in words together", bool(re.search(r"Three (people|figures) appear together" + GROUP_TAIL + r": |[A-Z][^.:;]*, [^.:;]* and [^.:;]* appear together" + GROUP_TAIL + r"\.", desc))),
                            ("a group of the picture and someone new", bool(picgroup) and len(tied) < len(inshot)),
                            ("someone of the picture alone and a group in words", not picgroup and bool(tied) and " appear together" in desc),
                            ("the first own sentence after a picture's group adds expression, mood or prop", fresh),
                            ("a look kept out for someone in the picture", kept_out),
                            ("a position tells two apart", not isref and any(k[1] == "position" and (k[0] in desc or core.cap(k[0]) in desc) for k in kinds.values())),
                            ("wardrobe, hair, look or age tells two apart", not isref and any(k[1] not in ("", "position") and (k[0] in desc or core.cap(k[0]) in desc) for k in kinds.values())),
                            ("two names that read the same", any("would both read" in w for w in warns)),
                            ("one of two with nothing to tell them apart", any(re.search(r"^Subject \d reads ", w) for w in warns)),
                            ("no position in the name of the only one of a kind", not isref and any(
                                k[1] == "" and core.detail_of(vals, j, "position") and re.search(re.escape(core.cap(k[0])) + r"( with an? [^(]*)? \(S\d", desc) for j, k in kinds.items())),
                            ("an accent on a speaker's line", bool(re.search(r" accent \(S\d\) ", desc))),
                            ("a voice and an accent", bool(re.search(r" with an? [a-z', -]+ voice and an? [A-Za-z ]+ accent \(S\d\) ", desc))),
                            ("a voice that takes \"an\"", bool(re.search(r" (with|in) an [a-z', -]+ voice[ ,]", desc)) and " a elderly" not in desc and " a excited" not in desc),
                            ("an accent in Full reference", isref and bool(re.search(r"<Subject \d> \(S\d\) \w+( out)? (in an? [a-z', -]+ voice )?with an? [A-Za-z ]+ accent, <d>", desc))),
                            ("the further fields in a Full reference definition", isref and any(
                                human[j] and vals[f"subj{j}_{a}"] and PHRASE[a].format(vals[f"subj{j}_{a}"]) in defs for j in slots for a in ("hair", "marks", "palette"))),
                            ("extras", bool(re.search(r"In the background, (?!the (other )?people shown)[^.]+\.", desc))),
                            ("extras from the picture", bool(re.search(r"In the background, the (other )?people shown in <Picture \d> ", desc))),
                            ("extras in Full reference", isref and "In the background, " in desc),
                            ("the picture switch for extras where there is no picture", vals["extras_pic"] and mode not in core.FRAME_PICS and "people shown in" not in desc)):
            seen[what] = seen.get(what, 0) + bool(there)
        # Full reference: the guide's layout. What is expected comes from the saved state; each feature is counted where it is really written.
        for what, there in ref_features(sect, vals, slots, written, warns).items() if isref else ():
            seen[what] = seen.get(what, 0) + bool(there)
        # the relation and the formation: in the clip's first group sentence when its size fits, else a note, never neither
        rel, form, stage = vals["relation"], vals["formation"], fr.evaluate("last.stage")
        gn, wrote = stage["n"], {}
        for kind, x in (("relation", rel), ("formation", form)):
            noted = [w for w in warns if w.startswith(f'"{x}" is')]
            wrote[kind] = bool(x) and bool(re.search(r"(shown in <Picture \d>,[^:]* |appear together[^.:]* )" + re.escape(x) + r"[,.:]", desc))
            assert len(noted) + wrote[kind] == bool(x), (t, kind, x, noted, desc)
            assert stage["notes"][kind] == (noted[0] if noted else ""), (t, stage)
            assert not wrote[kind] or (core.group_fits(kind, x, gn) and not isref), (t, kind, x, gn)
        assert gn in (0, 2, 3) and (not isref or gn == 0), (t, stage)
        pair = bool(core.PAIR_RE.match(rel))
        for what, there in (("a relation for two", wrote["relation"] and gn == 2), ("a relation for three", wrote["relation"] and gn == 3),
                            ("a relation for the people of a picture", wrote["relation"] and bool(re.search(r"The (two|three) \w+ shown in <Picture \d>, " + re.escape(rel) + ",", desc))),
                            ("a relation for people described in words", wrote["relation"] and f" appear together as {rel}" in desc),
                            ("a pair relation, written for two", wrote["relation"] and pair and gn == 2),
                            ("a formation for two", wrote["formation"] and gn == 2), ("a formation for three", wrote["formation"] and gn == 3),
                            ("a formation for the people of a picture", wrote["formation"] and bool(re.search(r"shown in <Picture \d>,( [^:,]+,)? " + re.escape(form) + ", keep", desc))),
                            ("a formation for people described in words", wrote["formation"] and bool(re.search(" appear together( as [^.:;,]+)?, " + re.escape(form) + "[.:]", desc))),
                            ("a relation and a formation in one sentence", wrote["relation"] and wrote["formation"] and (f", {rel}, {form}, keep" in desc or f" appear together as {rel}, {form}" in desc)),
                            ("a relation or a formation before the colon", bool(re.search(r"(Two|Three) (people|figures) appear together( as [^.:;,]+|, [^.:;]+| as [^.:;,]+, [^.:;]+): ", desc))),
                            ("a group sentence with neither, though one is set", gn > 0 and bool(rel or form) and not wrote["relation"] and not wrote["formation"]),
                            ("a group sentence in a later shot that carries them", stage["shot"] > 1 and (wrote["relation"] or wrote["formation"])),
                            ("a pair relation with three people, not written", pair and gn == 3 and f'"{rel}" is for two people, but 3 appear together, so it is not written.' in warns),
                            ("a formation for two with three people, not written", form == "facing each other" and '"facing each other" is for two people, but 3 appear together, so it is not written.' in warns),
                            ("a formation for three with two people, not written", form == "standing in a line" and '"standing in a line" is for three people, but 2 appear together, so it is not written.' in warns),
                            ("a relation with nobody together, not written", not isref and f'"{rel}" isn\'t written because nobody first appears together with someone else.' in warns),
                            ("a formation with nobody together, not written", not isref and f'"{form}" isn\'t written because nobody first appears together with someone else.' in warns),
                            ("a relation in Full reference, not written", isref and any(w.startswith(f'"{rel}" isn\'t written: Full reference') for w in warns)),
                            ("a formation in Full reference, not written", isref and any(w.startswith(f'"{form}" isn\'t written: Full reference') for w in warns)),
                            ("one written and the other not", wrote["relation"] != wrote["formation"] and bool(rel) and bool(form)),
                            ("neither set", not rel and not form)):
            seen[what] = seen.get(what, 0) + bool(there)
        assert ("In the background, " in desc) == bool(vals["extras_who"] or (vals["extras_pic"] and mode in core.FRAME_PICS)), (t, desc)
        for j in slots:  # an accent is a person's
            assert human[j] or not vals[f"subj{j}_accent"] or vals[f"subj{j}_accent"] + " accent" not in desc or any(
                human[o] and vals[f"subj{o}_accent"] == vals[f"subj{j}_accent"] for o in slots), (t, j, desc)
        assert isref or not re.search(r"<Subject \d>", desc), (t, desc)  # the label is Full reference's
        assert not isref or (not picgroup and " appear together" not in desc), (t, desc)
        # the notes about spoken lines, on-screen text and "(as in the picture)": the same sentences in the same order
        mine = [w for w in warns if NOTE_RE.search(w)]
        theirs = [n[2:] for n in out[6].split("\n") if n.startswith("- ") and NOTE_RE.search(n[2:])]
        if out[0] != preview or [out[4], out[5]] != wh or out[1] != frames or mine != theirs:
            bad += 1
            if bad <= 2:
                print(f"MISMATCH case {t} ({state['ui']['mode']}):")
                print("\n".join(difflib.unified_diff(preview.split("\n"), out[0].split("\n"), "builder", "node", lineterm="", n=0)))
                print("size/len builder", wh, frames, "node", out[4], out[5], out[1])
                print("\n".join(difflib.unified_diff(mine, theirs, "builder notes", "node notes", lineterm="", n=0)))
    # A cut that lands exactly on the end of the clip: 192 frames are 8.0 s, so tenth 80 is the end itself and the last
    # cut time inside the clip is 7.9 s. Once as the editor's own length, once from a length input the editor cannot see.
    for q, (own, sock) in enumerate(((192, {}), (124, {"length": 192}), (124, {"seconds": 7.99}), (396, {}))):
        fr.evaluate(f"""(()=>{{ui.mode='t2va';ui.shots=3;ui.lenMode='custom';$('customLen').value={own};ui.len=snapLen({own});
          paintSegs();$('s2_cutp').value='0.9999';$('s3_cutp').value='0.9999';render()}})()""")
        frames = 192 if sock else own
        preview = fr.evaluate(f"(()=>{{const r=compose({frames});last=r;return r.plain}})()")
        frame.locator("#bSave").click()
        state = wait_msg(page, "h3pb:save", N + 1 + q)["state"]
        assert state["ui"]["len"] == own == fr.evaluate("ui.len")
        out = UI().run(json.dumps(state), 0, core.PICK_MODES[0], core.CHECKS[0], **sock)
        end = frames * 10 // 24  # 80 or 165: the end of the clip, in tenths
        want = [f"At {core.mmss((end - 2) / 10)}, the camera cuts to", f"At {core.mmss((end - 1) / 10)}, the camera cuts to"]
        assert out[1] == frames and frames * 10 == end * 24, (out[1], frames)
        for text in (preview, out[0]):
            assert [m.group(0) for m in re.finditer(r"At [0-9:.]+, the camera cuts to", text)] == want, (own, sock, text)
        if out[0] != preview:
            bad += 1
            print(f"MISMATCH in the cut-on-the-end case {own} {sock}")
    assert graphed == N // 5, graphed
    print(f"parity: {N - bad}/{N} identical ({graphed} with the length and size read from the graph)")
    print("covered:", ", ".join(f"{k} {n}" for k, n in seen.items()))
    assert bad == 0
    # the setups really hold conversations: each of these occurs in at least three of the sixty
    assert all(n >= 3 for n in seen.values()), {k: n for k, n in seen.items() if n < 3}


DICE_CASES = [1, 2, 3, 5, 6, 7, 9, 11, 12, 15]  # ten setups, every look at least once
PICK_RE = re.compile(r"^combination ([0-9,]+) of ([0-9,]+)")


# ---- flexible shots: actions in order, changes between shots, transitions, the user's own words ----
FLEX_N = 30
FLEX_NOTE_RE = re.compile(r"^Shot \d: Subject \d's changes are left out, because this is the first shot they are in\.$"
                          r"|^Shot \d, beat \d"
                          r"|^Shot \d is a shot of Subject \d, who isn't in this shot, so the framing names nobody\.$|^Shot \d, line \d delivery says "
                          r"|^(Shot \d (Subject \d )?|Subject \d )(?!extra text)[a-z0-9 ]+ says \"")  # (the extra box has its own place in the order)
TRANS_WORDS = {"cross-dissolve": "the shot cross-dissolves to", "fade": "the shot fades to", "wipe": "the shot wipes to", "cut": "the camera cuts to"}
OWN_WORDS = ["pours tea into two small glasses", "walks without a coat", "looks at the other subject again", "ties a shoelace"]


def flex_js(t):
    """On top of setup_js(t): a second and third action, changes in later shots, a transition into each later shot, and
    own words in a few lists. Each rotates with the case, so every one occurs with every mode."""
    return f"""(()=>{{
      typed=new Map();
      const live=e=>optsOf(e).filter(o=>!o.disabled&&!(o.parentElement.tagName==='OPTGROUP'&&o.parentElement.disabled)&&!o.dataset.x).map(o=>o.value),
        mine=(id,x)=>{{typed.set(id,x);ownOpt($(id),x);$(id).value=x}},OWN={json.dumps(OWN_WORDS)};
      for(let i=1;i<=5;i++){{if(i>1)$('s'+i+'_trans').value=TRANS[(i+{t})%TRANS.length];
        for(let j=1;j<=3;j++){{
          const a2=$('s'+i+'_subj'+j+'_action2'),a3=$('s'+i+'_subj'+j+'_action3'),A=live(a2).filter(Boolean);
          a2.value=(i+j+{t})%3?A[(i*5+j+{t})%A.length]:'';a3.value=(i+2*j+{t})%4==0?A[(i+j*7+{t})%A.length]:'';
          if(i>1)NOW_FIELDS.forEach((k,q)=>{{const e=$('s'+i+'_subj'+j+'_now_'+k),L=live(e);e.value=(i+j+q+{t})%3==0?L[1+(i+j+{t})%(L.length-1)]:L[0]}});
          else NOW_FIELDS.forEach(k=>{{const e=$('s1_subj'+j+'_now_'+k);if(e)e.value=live(e)[0]}})}}}}
      /* what each shot is of (nobody, each person in turn, typed words), and how the lines of shots 1 and 2 are said */
      for(let i=1;i<=5;i++){{const q=(i+{t})%5;if(q==4)mine('s'+i+'_of','steam rising from the cup');else $('s'+i+'_of').value=q?'Subject '+q:''}}
      for(let i=1;i<=5;i++)for(let k=1;k<=MAX_LINES;k++)$(`s${{i}}_l${{k}}_tone`).value=i<3&&(i+k+{t})%2?['with light annoyance','without hurry','at an easy conversational pace'][(k+{t})%3]:'';
      /* beats: off on every third case; otherwise shots 1 and 2 are written from a list that the case rotates through
         (an entrance, actions joined by then and while, the camera, a line, a sound, an exit, someone who is not there) */
      {{const PH=live($('s1_subj1_action')).filter(Boolean).map(x=>x.split(' \u00b7 ').pop()),
          put=(i,k,o)=>{{for(const a of['kind','who','what','join','toward'])$('s'+i+'_b'+k+'_'+a).value=o[a]??(a==='toward'?'(auto)':'')}},
          PLAN=[{{kind:'enter',who:'2',what:'left'}},{{kind:'action',who:'1',what:PH[{t}%PH.length]}},{{kind:'action',who:'1',what:{t}%3==1?OWN[({t}>>1)%4]:PH[({t}+3)%PH.length],join:'then'}},
            {{kind:'action',who:'2',what:PH[({t}+5)%PH.length],join:'while'}},{{kind:'line',what:'1'}},{{kind:'camera',join:{t}%2?'while':''}},
            {{kind:'sound',what:{t}%4==1?'a room without echo':'a door slams behind them'}},{{kind:'exit',who:String(1+{t}%3),what:'right'}}];
        for(let i=1;i<=5;i++){{$('s'+i+'_beats').checked={t}%3!=0&&i<3;
          for(let k=1;k<=MAX_BEATS;k++)put(i,k,i<3?PLAN[(k-1+(i-1)*5+{t})%PLAN.length]:{{}})}}
        if({t}%6==2)put(1,1,{{kind:'camera'}}),put(1,2,{{kind:'action',who:'1',what:PH[0],join:'while'}})}}
      if({t}%3==0)mine('s1_subj1_action',OWN[{t}%4]);
      if({t}%3==1)mine('s2_subj1_action2',OWN[({t}>>1)%4]);
      if({t}%4==2)mine('s1_setting','a rooftop garden without a railing');
      if({t}%5==1)mine('subj1_attire','in a green hoodie');
      if({t}%6==5)mine('s2_subj1_now_attire','in a soaked shirt');
      render(); }})()"""


def test_flexible_shots_match_the_node(page, base):
    """The preview equals the queued prompt, and the notes about changes and typed words are the same, with a second and third
    action, changes between shots, the three transitions and the user's own words in play."""
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    seen, bad = {}, 0
    for t in range(FLEX_N):
        fr.evaluate("setGraph(null)")
        fr.evaluate(setup_js(t))
        fr.evaluate(flex_js(t))
        preview, wh, frames = fr.evaluate("[last.plain,last.wh,last.frames]")
        warns = fr.evaluate("last.W.map(w=>w[1])")
        frame.locator("#bSave").click()
        state = wait_msg(page, "h3pb:save", t + 1)["state"]
        out = UI().run(json.dumps(state), 0, core.PICK_MODES[0], core.CHECKS[0])
        mine = [w for w in warns if FLEX_NOTE_RE.search(w)]
        theirs = [n[2:] for n in out[6].split("\n") if n.startswith("- ") and FLEX_NOTE_RE.search(n[2:])]
        if out[0] != preview or [out[4], out[5]] != wh or out[1] != frames or mine != theirs:
            bad += 1
            if bad <= 2:
                print(f"MISMATCH flexible case {t} ({state['ui']['mode']}):")
                print("\n".join(difflib.unified_diff(preview.split("\n"), out[0].split("\n"), "builder", "node", lineterm="", n=0)))
                print("notes builder", mine, "node", theirs)
        # the saved state says which fields hold the user's own words, and a reload shows them as such
        typed = state.get("typed", [])
        assert typed == sorted(typed) and all(isinstance(state["vals"][k], str) and state["vals"][k] for k in typed), typed
        assert fr.evaluate("typedIds()") == typed, typed
        assert not any("isn't in prompt_options.json" in w and any(k in w for k in typed) for w in warns), warns
        desc = preview
        later = [i for i in range(2, 6) if f"[Shot {i}] At " in desc]  # the shots after the first that are written
        for what, there in (("a second action", bool(re.search(r"[a-z>], then [a-z<]", desc))),
                            ("three actions in a row", bool(re.search(r", then [^.]*, then ", desc))),
                            ("a change since an earlier shot", bool(re.search(r", now [a-z]", desc))),
                            ("two changes at once", bool(re.search(r", now [^.,]+, [^.,]+, [a-z]", desc))),
                            ("a new place in the frame", bool(re.search(r", now [^.]*of the frame", desc))),
                            ("a change in full reference", bool(re.search(r"<Subject \d>, now ", desc))),
                            ("a change left out with a note", any("changes are left out" in w for w in mine)),
                            ("own words in the prompt", any(state["vals"][k].split(SEP)[-1] in desc for k in typed)),
                            ("own words reported for a negative", any(' says "without"' in w for w in mine)),
                            ("own words that point at the other subject", "looks at the other subject again" not in desc and any(
                                v == OWN_WORDS[2] for v in state["vals"].values()) and re.search(r"looks at .+ again", desc) is not None),
                            ("a shot of someone", bool(re.search(r"(?:shot|close-up|view) of (?:the [a-z]|<Subject \d>)[^.:]*[:.] ", desc))),
                            ("a shot of typed words", " of steam rising from the cup" in desc),
                            ("a shot of someone who is not in it", any("so the framing names nobody" in w for w in mine)),
                            ("a delivery", bool(re.search(r"\) [a-z]+(?: together)?(?: in an? [^<]+ voice[^<]*)? (?:with light annoyance|at an easy conversational pace)[:,] <d>", desc))),
                            ("a delivery reported for a negative", any(", line " in w and 'delivery says "without"' in w for w in mine)),
                            ("a beat list", any(state["vals"][f"s{i}_beats"] for i in (1, 2))),
                            ("an entrance", " enters from the left" in desc),
                            ("an exit", " exits the frame to the right" in desc),
                            ("two beats joined by while", bool(re.search(r"[a-z>] while (?:the|a|an|<Subject) ", desc))),
                            ("the camera joined to an action", bool(re.search(r"The camera [^.]* as (?:the|a|an|<Subject) ", desc)) or " while the camera " in desc),
                            ("a sound beat", "A door slams behind them." in desc),
                            ("a sound beat reported for a negative", any(re.match(r'Shot \d, beat \d says "without"', w) for w in mine)),
                            ("a beat of someone who is not there", any("so the beat is left out" in w for w in mine)),
                            ("own clothes on the cast card", "in a green hoodie" in desc),
                            ("own clothes as a change", "now in a soaked shirt" in desc)):
            seen[what] = seen.get(what, 0) + bool(there)
        for value, words in TRANS_WORDS.items():
            seen["transition: " + value] = seen.get("transition: " + value, 0) + any(
                state["vals"][f"s{i}_trans"] == value and f", {words} " in desc.split(f"[Shot {i}] At ")[1][:60] for i in later)
        for i in later:  # every later shot begins with its own transition
            assert f", {TRANS_WORDS[state['vals'][f's{i}_trans']]} " in desc.split(f"[Shot {i}] At ")[1][:60], (t, i, desc)
    assert bad == 0, f"{bad} of {FLEX_N} flexible setups differ between builder preview and node output"
    print("flexible shots:", ", ".join(f"{k} {n}" for k, n in seen.items()))
    assert all(n >= 1 for n in seen.values()), seen


def field_pairs(c, k):
    """The options a field draws from, as the node lists them: [(value, weight)]."""
    if k.startswith("mus_"):
        return core.pairs_of(c["music"][k[4:]])
    if k == "snd_ambient":
        return core.pairs_of(c["soundscape"]["ambient"])
    return [p for p in core.pairs_of(c["fields"][k.split("_", 1)[1]]) if p[0] != AS_PIC]


def test_look_dice_match_the_node(page, base):
    """Random runs under a look: the editor and the node draw each field from the same pool, count the same fields as
    varying and count the same number of combinations. Ten of the sixty setups, with fields marked to vary."""
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    c, seen = core.cfg(), {}
    for q, t in enumerate(DICE_CASES):
        fr.evaluate(setup_js(t))
        lk, n, dice = look_of(t), fr.evaluate("ui.shots"), q % 5 != 4
        L = LOOKS[lk]
        gov = ["s1_style", "snd_ambient"] + ["mus_" + m for m in MUSIC] + [f"s{i}_{k}" for i in range(1, n + 1) for k in ("lighting", "atmosphere")]
        plain = ["s1_weather", "s1_motion", "snd_action_sfx", f"s{n}_time_of_day", "subj1_state"]
        vary = sorted(set(gov[q % 3::2] + gov[:2] + plain[q % 2::2]))
        fr.evaluate(f"(()=>{{if(!{json.dumps(dice)})$('lookDice').checked=false;locks=new Set({json.dumps(vary)});paintLocks();render()}})()")
        total, info = fr.evaluate("String(comboSpace().total)"), fr.evaluate("$('lockInfo').textContent")
        pools = fr.evaluate("Object.fromEntries(Object.keys(FRESH).filter(id=>lookKey(id)).map(id=>[id,lookPool(id)]))")
        frame.locator("#bSave").click()
        state = wait_msg(page, "h3pb:save", q + 1)["state"]
        assert state["vary"] == vary and state["vals"]["look"] == lk and state["vals"]["lookDice"] is dice, (t, state["vary"])
        # the same pools, field for field (every shot, in use or not): the node's look_pool against the editor's lookPool
        look = core.look_of(c, lk) if dice else None
        assert set(pools) == set(gov) | {f"s{i}_{k}" for i in range(1, 6) for k in ("lighting", "atmosphere")}, sorted(pools)
        for k, mine in pools.items():
            theirs = core.look_pool(look, k, field_pairs(c, k))
            assert mine == (None if theirs is None else [p[0] for p in theirs]), (t, k, mine, theirs)
        fixed = [k for k in vary if pools.get(k) and len(pools[k]) == 1]
        drawn = [k for k in vary if k not in fixed]
        assert info == f"{len(drawn)} vary per run", (t, info, drawn)
        assert state["summary"].endswith(f" · {len(drawn)} vary"), state["summary"]
        # the node: the same number of combinations, the same fields as picks, and every pick inside the editor's pool
        got = {k: set() for k in drawn}
        for step in (False, True):
            for seed in range(40):
                out = UI().run(json.dumps(state), seed, core.PICK_MODES[1 if step else 0], core.CHECKS[0])
                lines = out[3].split("\n")
                if step:
                    m = PICK_RE.match(lines.pop(0))
                    assert m and m.group(2).replace(",", "") == total, (t, out[3].split("\n")[0], total)
                picks = dict(x.split(" = ", 1) for x in lines)
                assert sorted(picks) == drawn, (t, sorted(picks), drawn)
                for k, x in picks.items():
                    got[k].add(x)
                    assert not pools.get(k) or x in [p or "(none)" for p in pools[k]], (t, k, x, pools[k])
        # the editor's own draws: Preview a run stays in the same pools and leaves a fixed field as it is, like the node
        was = dict(zip(vary, fr.evaluate(f"{json.dumps(vary)}.map(v)")))
        kw = h3_ui.state_to_kwargs(state, c, 2)[3]  # what the node hands its prompt builder
        for k in vary:  # a fixed field goes in as the state holds it; every other one as "(random)"
            assert kw[h3_ui.map_id(k)] == (state["vals"][k] if k in fixed else core.RANDOM), (t, k, kw[h3_ui.map_id(k)])
        for _ in range(25):
            fr.evaluate("shuffleCore()")
            now = fr.evaluate(f"{json.dumps(vary)}.map(v)")
            for k, x in zip(vary, now):
                assert x == was[k] if k in fixed else not pools.get(k) or x in pools[k], (t, k, x, was[k], pools.get(k))
                if k in got:
                    got[k].add("ed:" + x)
        for k in drawn:
            if pools.get(k):  # both sides reach every value of a look's pool
                assert {x for x in got[k] if not x.startswith("ed:")} == {p or "(none)" for p in pools[k]}, (t, k, got[k])
                assert {x[3:] for x in got[k] if x.startswith("ed:")} == set(pools[k]), (t, k, got[k])
        for what, there in (("the switch off", not dice), ("a field the look fixes", bool(fixed) and dice),
                            ("a pool of two or more", any(pools.get(k) and len(pools[k]) > 1 for k in drawn)),
                            ("a field no look governs", any(k not in pools for k in drawn)),
                            ("more than a thousand combinations", int(total) > 1000)):
            seen[what] = seen.get(what, 0) + bool(there)
        seen["look: " + lk] = seen.get("look: " + lk, 0) + 1
        fr.evaluate("(()=>{locks=new Set();paintLocks();render()})()")
    print("look dice:", ", ".join(f"{k} {n}" for k, n in seen.items()))
    assert set(LOOKS) == {k[6:] for k in seen if k.startswith("look: ")} and all(n >= 1 for n in seen.values()), seen
    assert seen["the switch off"] == 2 and seen["a field the look fixes"] >= 3 and seen["a pool of two or more"] >= 5, seen


DOG, CAR = "animal" + SEP + "stray dog", "object/vehicle" + SEP + "vintage car"
WALKS, WAITS = "locomotion" + SEP + "walks slowly forward", "stillness" + SEP + "waits patiently"
DICE = core.CAST_ATTRS
ALL6 = lambda j: [f"subj{j}_{a}" for a in DICE]  # noqa: E731


def dice_state(mode="t2va", shots=1, vary=(), **vals):
    base = {"subj1_identity": WM, "s1_subj1_action": WALKS, "s1_subj2_action": WAITS, "s1_subj3_action": WALKS, "s2_subj1_action": WAITS}
    base.update(vals)
    return {"v": 1, "wording": WN, "ui": {"mode": mode, "len": 243, "lenMode": "preset", "shots": shots}, "vals": base, "vary": sorted(vary)}


def weighted_cast(c):
    c["cast"]["age"] = {"teenage": 3, "": 0, "elderly": 1, "ancient": 0}  # weights, and options that are never drawn
    c["cast"]["build"] = {"": 0, "slim": 1}  # one option: nothing to draw
    c["cast"]["hair"] = ["grey hair"]  # a list without "": nothing picked is still the first option
    c["cast"]["mood"] = {"": 0, "calm": 0}  # every weight 0: nothing to draw (weight 0 is never drawn, audit finding 4)
    c["cast"]["marks"] = [""]  # nothing at all


# (what it is about, options-file change or None, state, the cast fields the node must list as picks)
DICE_SETUPS = [
    ("a person, an animal and an empty slot",
     None, dice_state(subj2_identity=DOG, subj2_age="elderly", subj3_age="teenage", vary=ALL6(1) + ALL6(2) + ALL6(3) + ["s1_weather", "subj1_attire", "subj2_prop"]),
     ALL6(1)),
    ("people tied to the input picture and one who is new to it",
     None, dice_state("i2va", subj1_identity=MN, subj1_build="slim", subj2_identity=WM, subj2_source="Picture 1", subj2_marks="freckles", subj3_identity=CH,
                      vary=ALL6(1) + ALL6(2) + ALL6(3) + ["subj2_attire", "s1_time_of_day"]),
     ["subj1_age", "subj1_hair", "subj1_mood", "subj2_age", "subj2_hair", "subj2_mood"] + ALL6(3)),
    ("a look on, Shuffle stays within the look",
     None, dice_state(shots=2, look="Warm drama", subj1_mood="tired",
                      vary=["s1_lighting", "s1_style", "s2_lighting", "mus_tempo", "snd_ambient", "subj1_mood", "subj1_palette", "s2_weather"]),
     ["subj1_mood", "subj1_palette"]),
    ("the same look with the switch off",
     None, dice_state(look="Warm drama", lookDice=False, vary=["s1_lighting", "s1_style", "mus_tempo", "subj1_hair", "subj1_marks"]),
     ["subj1_hair", "subj1_marks"]),
    ("an identity that varies across every type",
     None, dice_state(subj1_age="elderly", vary=["subj1_identity", "subj1_age", "subj1_marks", "subj1_state"]),
     ["subj1_age", "subj1_marks"]),
    ("identities that vary within a type: people stay people, an animal stays one",
     None, dice_state(subj2_identity=MN, subj2_attire=COAT, subj3_identity=DOG, subj3_appearance="animal" + SEP + "scruffy",
                      vary=["subj2_identity", "subj2_build", "subj2_hair", "subj3_identity", "subj3_age", "subj3_mood"]),
     ["subj2_build", "subj2_hair"]),
    ("weights, weight 0, a field with one option, a list with nothing",
     weighted_cast, dice_state(subj1_build="slim", subj1_marks="", subj2_identity=MN, vary=ALL6(1) + ["subj2_age", "subj2_build", "s1_weather"]),
     ["subj1_age", "subj1_hair", "subj1_palette", "subj2_age"]),
    ("extras, a relation, a formation that places people, an accent, a position: none of them has dice",
     None, dice_state(subj2_identity=WM, subj1_accent="British", subj1_position="in the foreground", extras_who="a few passers-by", relation="old friends",
                      formation="side by side", s1_l1_who="1", s1_l1_text="Hello there.",
                      vary=["extras_who", "extras_doing", "relation", "formation", "subj1_accent", "subj1_position", "subj2_position", "subj1_hair",
                            "subj2_hair", "subj2_age", "subj1_identity"]),
     ["subj1_hair", "subj2_hair", "subj2_age"]),
    ("first + last: one person in each picture",
     None, dice_state("fl2va", subj2_identity=MN, subj2_source="Picture 2", subj2_palette="dark tones", subj3_identity=CH, subj3_source="Picture 3",
                      vary=ALL6(1) + ALL6(2) + ALL6(3)),
     ["subj1_age", "subj1_hair", "subj1_mood", "subj2_age", "subj2_hair", "subj2_mood"] + ALL6(3)),
    ("Full reference: a source is no input picture of the scene",
     None, dice_state("ref2va", subj1_source="Picture 1", pic1_role="subject definition", subj2_identity=CAR, vary=ALL6(1) + ALL6(2) + ["subj2_appearance"]),
     ALL6(1)),
    ("three shots, someone who is not in the second, two of a kind told apart by what is drawn",
     None, dice_state("i2va", shots=3, subj2_identity=WM, subj2_source="Picture 1", s2_subj1_here=False, s3_subj1_action=WALKS, s3_subj2_action=WAITS,
                      vary=["subj1_age", "subj1_hair", "subj2_age", "subj2_hair", "subj2_build", "s2_subj1_action", "s3_motion"]),
     ["subj1_age", "subj1_hair", "subj2_age", "subj2_hair"]),
    ("an options file from before the cast lists",
     lambda c: c.pop("cast"), dice_state(subj2_identity=CH, vary=["subj1_age", "subj2_mood", "subj2_marks", "subj1_prop"]),
     ["subj1_age", "subj2_mood", "subj2_marks"]),
]


def node_with(change, state, seed=0, step=False):
    real = core.cfg

    def fake():
        c = real()
        if change:
            change(c)
        return c
    core.cfg = fake
    try:
        return UI().run(json.dumps(state), seed, core.PICK_MODES[1 if step else 0], core.CHECKS[0])
    finally:
        core.cfg = real


def test_cast_dice_match_the_node(page, base):
    """The cast's own dice (age, build, hair, mood, colours, marks): the editor and the node draw each field from the same
    options, in the same order, with the same weights; count the same fields as varying; count the same combinations; and
    step through them in the same order. A drawn run's preview is the node's prompt for the same picks."""
    seen = {}
    for q, (what, change, state, want) in enumerate(DICE_SETUPS):
        c = core.cfg()
        if change:
            change(c)
        frame, fr = open_embedded(page, base, {"state": state, "embeddings": [], "config": c})
        mode = state["ui"]["mode"]
        cast_ids = [k for k in state["vary"] if re.fullmatch(r"subj\d_(%s)" % "|".join(DICE), k)]
        # what the editor says: the picks it counts, the combinations, and each cast field's pool with its weights
        mine = fr.evaluate("[...locks].filter(id=>drawn(id)&&!lookFixed(id)).sort()")
        info, total = fr.evaluate("$('lockInfo').textContent"), fr.evaluate("String(comboSpace().total)")
        assert sorted(k for k in mine if k in cast_ids) == sorted(want), (what, mine, want)
        pools = fr.evaluate("""ids=>Object.fromEntries(ids.map(id=>{const m=id.match(/^subj(\\d+)_(.+)$/);
          return[id,castDice(m[1],m[2])?drawable($(id)).map(o=>[o.value,+o.dataset.w]):null]}))""", cast_ids)
        assert info == f"{len(mine)} vary per run", (what, info, mine)
        assert fr.evaluate("$('comboInfo').textContent") == f" · {int(total):,} combination" + ("s" if int(total) > 1 else ""), (what, fr.evaluate("$('comboInfo').textContent"), total)
        # the dice in sight are the ones that do something now; a useless mark stays in sight so that it can be taken off
        useful = fr.evaluate("ids=>ids.filter(diceUseful)", cast_ids)
        assert set(useful) <= set(want), (what, useful, want)
        frame.locator("#bSave").click()
        saved = wait_msg(page, "h3pb:save")["state"]
        assert saved["summary"].endswith(f" · {len(mine)} vary"), saved["summary"]
        assert [k for k in saved["vary"] if k in cast_ids] == cast_ids, (what, saved["vary"])
        # the node's pools: the same options in the same order with the same weights
        for k in cast_ids:
            j, a = int(k[4]), k.split("_", 1)[1]
            pairs = core.cast_pool(c, a)
            pairs = [p for p in pairs if p[1] > 0]
            theirs = [[o, w] for o, w in pairs] if k in want else None
            assert pools[k] == theirs, (what, k, pools[k], theirs)
        # the node: the same picks and the same number of combinations, each pick inside the pool
        got = {k: set() for k in want}
        fixed_text = node_with(change, dict(saved, vary=[]))[0]
        for step in (False, True):
            for seed in range(30):
                out = node_with(change, saved, seed, step)
                lines = out[3].split("\n")
                if step:
                    m = PICK_RE.match(lines.pop(0))
                    assert m and m.group(2).replace(",", "") == total, (what, out[3].split("\n")[0], total)
                picks = dict(x.split(" = ", 1) for x in lines if " = " in x)
                assert sorted(picks) == mine, (what, sorted(picks), mine)
                for k in want:
                    assert picks[k] in [o or "(none)" for o, _ in pools[k]], (what, k, picks[k], pools[k])
                    got[k].add(picks[k])
        # stepping through: the editor's combination i is the node's seed i, word for word
        n = int(total)
        for i in sorted(set(list(range(min(n, 20))) + [n - 1, n // 2, n // 3, (n * 5) // 7])):
            plain = fr.evaluate("i=>{comboSpace().decode(BigInt(i));return composePlaced().plain}", str(i))
            out = node_with(change, saved, i, True)
            if plain != out[0]:
                print(f"STEP MISMATCH {what} #{i}:")
                print("\n".join(difflib.unified_diff(plain.split("\n"), out[0].split("\n"), "builder", "node", lineterm="", n=0)))
            assert plain == out[0], (what, i)
            fr.evaluate("st=>{restoring=true;setState({ui:st.ui,vals:st.vals,locks:st.vary,own:st.own,held:st.held},true);restoring=false}", saved)
        assert fr.evaluate("last.plain") == fixed_text, what
        # a random run as Batch makes it (shuffleCore, then the prompt without render()): the preview is the node's prompt
        # for the very same picks; what is not drawn keeps its value; every drawn value is inside the pool
        was = fr.evaluate("ids=>ids.map(v)", cast_ids)
        for _ in range(25):
            plain, drawn_state = fr.evaluate("(()=>{shuffleCore();const r=composePlaced();return[r.plain,stateForSave()]})()")
            assert plain == node_with(change, dict(drawn_state, vary=[]))[0], (what, drawn_state["vals"])
            human = {j: str(drawn_state["vals"][f"subj{j}_identity"]).startswith("human" + SEP) for j in (1, 2, 3)}
            for k, x0 in zip(cast_ids, was):
                x = drawn_state["vals"][k]
                if k not in want:
                    assert x == x0, (what, k, x, x0)
                elif not human[int(k[4])]:
                    assert x == "", (what, k, x)
                else:
                    assert x in [o for o, _ in pools[k]], (what, k, x)
                    got[k].add("ed:" + (x or "(none)"))
        for k in want:  # both sides reach every value of the pool that weighs something, and nothing else
            reach = {o or "(none)" for o, w in pools[k] if w > 0 or all(w2 <= 0 for _, w2 in pools[k])}
            ed = {x[3:] for x in got[k] if x.startswith("ed:")}
            node = {x for x in got[k] if not x.startswith("ed:")}
            assert node - {"(none)"} <= reach | {"(none)"} and ed <= reach | {"(none)"}, (what, k, got[k], reach)
            if len(reach) <= 4:
                assert ed >= reach and node >= reach, (what, k, got[k], reach)
        # "Vary all" marks what a run can draw and nothing else: the count is the node's, and every mark is a useful one
        fr.evaluate("st=>{restoring=true;setState({ui:st.ui,vals:st.vals,locks:st.vary,own:st.own,held:st.held},true);restoring=false}", saved)
        frame.locator("#varyAll").click()
        marks = fr.evaluate("[...locks].sort()")
        n_all = len(marks)
        assert fr.evaluate("$('lockInfo').textContent") == f"{n_all} vary per run" and fr.evaluate("$('toast').textContent") == f"{n_all} fields vary per run"
        assert fr.evaluate("ids=>ids.every(id=>diceUseful(id)&&!lookFixed(id))", marks), what
        all_state = fr.evaluate("stateForSave()")
        for step in (False, True):
            out = node_with(change, all_state, 4, step)
            assert sorted(x.split(" = ")[0] for x in out[3].split("\n") if " = " in x) == marks, (what, out[3], marks)
        assert PICK_RE.match(node_with(change, all_state, 4, True)[3]).group(2).replace(",", "") == fr.evaluate("String(comboSpace().total)"), what
        humans = [j for j in (1, 2, 3) if str(state["vals"].get(f"subj{j}_identity", "")).startswith("human" + SEP)]
        for j in (1, 2, 3):
            tied = pic_of(state["vals"], mode, j)
            for a in DICE:
                on = f"subj{j}_{a}" in marks
                can = j in humans and not (tied and a in core.PIC_UNWRITTEN) and len([p for p in core.cast_pool(c, a) if p[1] > 0]) > 1
                assert on == can, (what, j, a, on, can)
        for k, there in (("an animal", any(str(state["vals"].get(f"subj{j}_identity", "")).startswith("animal") for j in (1, 2, 3))),
                         ("a person in a picture", any(pic_of(state["vals"], mode, j) for j in humans)),
                         ("a look that holds the dice", bool(state["vals"].get("look")) and state["vals"].get("lookDice") is not False),
                         ("an empty slot marked", any(not state["vals"].get(f"subj{k[4]}_identity") for k in cast_ids)),
                         ("a marked field that is not drawn", len(want) < len(cast_ids)),
                         ("its own options file", bool(change)), ("extras", bool(state["vals"].get("extras_who"))),
                         ("a varying identity", any(k.endswith("_identity") for k in state["vary"])),
                         ("more than a thousand combinations", n > 1000)):
            seen[k] = seen.get(k, 0) + bool(there)
    print("cast dice:", ", ".join(f"{k} {n}" for k, n in seen.items()))
    assert len(DICE_SETUPS) >= 12 and all(n >= 1 for n in seen.values()), seen


if __name__ == "__main__":
    n, errors = 0, []
    with serve() as base, sync_playwright() as p:
        browser = p.chromium.launch()
        for name, fn in list(globals().items()):  # test-name filters as arguments, like test_embed.py
            if name.startswith("test_") and callable(fn) and (len(sys.argv) < 2 or any(a in name for a in sys.argv[1:])):
                page = browser.new_page(viewport={"width": 1340, "height": 920})
                page.on("pageerror", lambda e: errors.append(str(e)))
                fn(page, base)
                page.close()
                n += 1
        browser.close()
    assert not errors, errors
    print(f"\n{n} tests passed")
