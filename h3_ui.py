"""MiniMax H3 Prompt Builder: the compact node. Its settings live in one JSON widget written by the
embedded builder (js/builder.html); this module turns that JSON into the classic node's inputs and
reuses the classic build, so the queued prompt matches the builder's preview."""
import json
import re

from . import h3_core as core

# builder field id -> classic node input name
RENAME = {"exsnd": "extra_soundscape", "silent": "silent_clip", "nomus": "no_music", "emb": "style_embedding",
          "aspect": "aspect", "cw": "custom_width", "ch": "custom_height", "customLen": "custom_length"}
RENAME_SHOT = {"amp": "amplitude", "spk": "speaker", "line": "dialogue_line", "lang": "dialogue_lang", "cut": "cut_time_s"}
# builder-only fields. The camera and cut chips (mount, coverage, tempo) are the editor's way of setting other fields:
# the node reads those fields' values, never the chips, and never the state's top-level "own" list (the fields the
# user set by hand, which the chips leave alone). "look" and "lookDice" are NOT dropped: build() needs them to keep random
# draws inside the chosen look.
DROP = {"matchType", "mount", "coverage", "tempo"}
SHOT_RE = re.compile(r"^s(\d+)_(.+)$")
BAD_JSON = "builder_state isn't valid JSON — open the editor and press Save"
BAD_SHAPE = "builder_state isn't in the format the editor writes — open the editor and press Save"
RESERVED = {"mode", "length_frames", "shot_count", "seed", "pick_mode", "random_scope", "check_level", "wording",
            "length", "seconds", "width", "height"}  # the last four are sockets: a value typed into the state is not one
DAMAGED = (TypeError, AttributeError, KeyError, IndexError, OverflowError)  # what a damaged state makes Python raise
SLOT_FIELD_RE, SLOT_RE = re.compile(r"subj[0-9]+_source|s[0-9]+_anchor"), re.compile(r"(Picture|Video) [0-9]+")
BUILD_ARGS = {"self", "mode", "length_frames", "shot_count"}  # H3PromptBuilder.build's positional arguments
EMPTY_NOTE = "Open the editor to set things up."
NEWER_NOTE = "Saved by a newer editor; some settings may be ignored."
PACK_NOTE = 'The option pack "{}" is not installed, so a random run does not draw from it.'
WORDING = core.WORDING_MAX  # the newest wording version this node writes


SUBJ_RE = re.compile(r"^(?:s\d+_)?subj(\d+)_")


def off_subject(key, kw):
    """A field of a subject slot that has no identity. The editor shows such a subject as absent and never draws
    one, so a vary mark left on it (for example after Clear) must not bring someone in at run time."""
    m = SUBJ_RE.match(key)
    return bool(m) and not kw.get(f"subj{m.group(1)}_identity")


def map_id(k):
    """Builder field id -> classic input name, or None for builder-only fields."""
    if k in DROP:
        return None
    if k in RENAME:
        return RENAME[k]
    m = SHOT_RE.match(k)
    if m and m.group(2) in RENAME_SHOT:
        return f"s{m.group(1)}_{RENAME_SHOT[m.group(2)]}"
    return k


def classic_defaults():
    """The classic node's widget values for a fresh node, and the inputs that accept (random)."""
    it = core.H3PromptBuilder.INPUT_TYPES()
    kw, randomizable = {}, set()
    for k, spec in list(it["required"].items()) + list(it["optional"].items()):
        if len(spec) > 1 and isinstance(spec[1], dict) and spec[1].get("forceInput"):
            continue  # socket-only input: absent unless connected
        if isinstance(spec[0], list):
            opts = spec[1] if len(spec) > 1 else {}
            kw[k] = opts.get("default", spec[0][0])
            if core.RANDOM in spec[0]:
                randomizable.add(k)
        else:
            kw[k] = spec[1].get("default")
    return kw, randomizable


def num(value, default):
    """Like the builder's `+value || default`: blank, zero or non-numeric falls back to the default."""
    try:
        x = float(value)
    except (TypeError, ValueError):
        return default
    return x if x == x and x != 0 else default


def convert(key, value):
    if key.endswith("cut_time_s"):
        return num(value, 0.0)  # a blank cut in a used shot then fails the cut-time check with a clear message
    if key in ("custom_width", "custom_height", "custom_length"):
        return int(num(value, {"custom_width": 1344, "custom_height": 768, "custom_length": 124}[key]))
    if key == "style_embedding":
        return (value or "").strip() or "(none)"
    return value


OLD_CUT_RE = re.compile(r"s[2-9]_cut")
CUT_TEXT_RE = re.compile(r"[0-9]+(?:\.[0-9]*)?|\.[0-9]+")  # a plain number as the old "starts at" box held it
OLD_LINE_RE = re.compile(r"^s([0-9]+)_(spk|line|lang)$")
OLD_LINE = {"spk": "who", "line": "text", "lang": "lang"}
# fields the editor writes as text (or, for _off, as true/false) and that are not options-file values
# (the cast's chip fields, a subject's position, the extras, the relation and the formation are in it so that a hand-edited
# value that is not text reads the same on both sides)
TYPED_RE = re.compile(r"^(?:s[0-9]+_(?:l[0-9]+_(who|verb|lang|text|off)|ost|ost_on)"
                      r"|subj[0-9]+_(?:age|build|proportions|hair|mood|palette|marks|accent|position)|extras_(?:who|doing|(pic))|relation|formation)$")


# reference fields that hold one of a fixed list (the classic node's own): a hand-edited value that is not one of the list is
# dropped, so it takes the default ("(none)" or "(unused)"), as the editor's migrate() does. A retention marker that is not
# text too; one that is text but not one of the four is read as fully_preserved, with a note (h3_core.retention_of).
# So are the task picks, an audio file's layer, and the subject an audio file is the voice of ("" or a slot number).
CHOICES = {"source": core.SOURCES, "retention": None, "role": None, "soundtrack": core.SOUNDTRACK, "anchor": core.PICS,
           "layer": core.AUDIO_LAYERS, "task_1": core.TASKS_V2, "task_2": ["(none)"] + core.TASKS_V2}
CHOICE_RE = re.compile(r"^(?:subj[0-9]+_(source|retention)|(pic|video|audio)[0-9]+_role|video[0-9]+_(soundtrack)|s[0-9]+_(anchor)"
                       r"|audio[0-9]+_(layer|voice_of)|(task_1|task_2))$")
ROLES = {"pic": core.PIC_ROLES, "video": core.VIDEO_ROLES, "audio": core.AUDIO_ROLES}
VOICE_OF_RE = re.compile(r"[1-9]?")


def choice_ok(k, x):
    """False for a reference field (CHOICE_RE) whose value is not one it can hold; True for any other field."""
    m = CHOICE_RE.match(k) if isinstance(k, str) else None
    if not m:
        return True
    if not isinstance(x, str):
        return False
    kind = m.group(1) or m.group(3) or m.group(4) or m.group(5) or m.group(6)
    if kind == "voice_of":
        return bool(VOICE_OF_RE.fullmatch(x))
    allowed = ROLES[m.group(2)] if m.group(2) else CHOICES[kind]
    return allowed is None or x in allowed


# the old size dropdown (core.ASPECTS labels) -> the editor's shape. The old square is above the pixel budget, so it
# becomes a custom 1024x1024 (never a silent change of size); any other label was read as a custom size and still is.
OLD_ASPECT = {a: "custom" if a.startswith("1:1") else a.split(" ")[0] for a in core.ASPECTS if a != "custom"}
CAST_DICE_RE = re.compile(r"subj([1-9][0-9]*)_([a-z]+)")
SIZE_FIELDS = ("shape", "tier", "draft", "mp", "refsize")  # text fields of the size card


def own_length(vals, u):
    """-> (frames, custom): the node's own clip length in frames, as build() will see it, and whether it is a custom one."""
    frames = int(num(u.get("len"), 124))
    if u.get("lenMode") == "custom" or frames not in core.LENGTHS.values():
        return core.snap_len(int(num(vals.get("customLen"), frames))), True
    return frames, False


def cut_seconds(x):
    """An old cut time as a number, or None when it is not a plain one. The editor's cutSeconds() is the same."""
    if isinstance(x, str):
        return float(x) if CUT_TEXT_RE.fullmatch(x) else None
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    try:
        x = float(x)
    except OverflowError:
        return None
    return x if x == x else None


def upgrade_vals(vals, ui=None, ms=None):
    """Wording 2: fill each new field a state lacks from the old field it replaces, by the same formula as the
    editor's migrate() (the upgrade table in docs/superpowers/plans/2026-12-14-redesign.md). Returns a new dict;
    a new field that is there is never touched. `ms` is the number of subject slots (read from the options file
    when not given).
      s{i}_spk, s{i}_line, s{i}_lang -> s{i}_l1_who, s{i}_l1_text, s{i}_l1_lang
      ("S1" -> "1", "S1,S2" -> "1,2", anything else -> ""; verb and off take their defaults, "says" and off)
      aspect -> shape (by OLD_ASPECT; the old square also sets cw = ch = "1024"; tier and draft take their defaults,
      "native" and "0.3")
      s{i}_cut (seconds) -> s{i}_cutp (the proportion of the node's own length `ui.len`, four decimals, within
      0.0001..0.9999): cut / (len / 24). At that length it prints the same time as before.
    Then a line field, on-screen text field, size field, one of the cast's chip fields (subj{j}_age ... _accent), a
    subject's position, the relation, the formation or an extras field that is not text (the voiceover switch and extras_pic: not true or false)
    is dropped, so it takes its default: a hand-edited state reads the same here and in the editor, before and after Save.
    So is a subject's source, a picture's, video's or audio slot's role, a soundtrack or a frame anchor that is not one of its
    list, and a retention marker that is not text (choice_ok); so are the task picks, an audio file's layer and voice.
      task_1, task_2 and no task_auto (a state saved before the task types were derived) -> task_auto false: it keeps its
      picks. A task_auto that is not true or false is read as missing."""
    out = dict(vals)
    if "aspect" in vals and "shape" not in vals:
        a = vals["aspect"]
        out["shape"] = OLD_ASPECT.get(a, "custom") if isinstance(a, str) else "custom"
        if isinstance(a, str) and OLD_ASPECT.get(a) == "custom":
            out["cw"] = out["ch"] = "1024"
    for k in SIZE_FIELDS:
        if k in out and not isinstance(out[k], str):
            del out[k]
    own = None
    for k, x in vals.items():
        m = OLD_CUT_RE.fullmatch(k) if isinstance(k, str) else None
        cut = cut_seconds(x) if m and k + "p" not in vals else None
        if cut is not None:
            own = own or own_length(vals, ui if isinstance(ui, dict) else {})[0]
            out[k + "p"] = core.cutp_text(cut / (own / 24))
    for k, x in vals.items():
        m = OLD_LINE_RE.match(k) if isinstance(k, str) else None
        if not m:
            continue
        new = f"s{m.group(1)}_l1_{OLD_LINE[m.group(2)]}"
        if new in vals:
            continue
        if m.group(2) == "spk":
            if ms is None:
                ms = core.cfg()["subjects"]["max_subjects"]
            ids = core.speaker_ids(x, ms)
            x = ",".join(str(j) for j in sorted(ids)) if ids else ""
        out[new] = x
    if not isinstance(out.get("task_auto", False), bool):
        del out["task_auto"]
    if "task_auto" not in out and ("task_1" in vals or "task_2" in vals):
        out["task_auto"] = False
    for k in list(out):
        m = TYPED_RE.match(k) if isinstance(k, str) else None
        if (m and not isinstance(out[k], bool if m.group(1) == "off" or m.group(2) == "pic" else str)) or not choice_ok(k, out[k]):
            del out[k]
    return out


EDIT_NOTE = "The prompt is the text edited by hand in the builder. Settings changes don't reach it until you choose Back to generated."


def edited_text(state):
    """The prompt edited by hand in the editor (state.edit.text), or None: an edit that is not text, or only blank space,
    is no edit. The editor's editOf() is the same."""
    e = state.get("edit")
    t = e.get("text") if isinstance(e, dict) else None
    return t if isinstance(t, str) and t.strip() else None


def state_to_kwargs(state, c, wording=1):
    """-> (mode, length_label, shot_count, kwargs, notes) for H3PromptBuilder.build."""
    vals = state.get("vals") or {}
    u = state.get("ui") or {}
    if not isinstance(vals, dict) or not isinstance(u, dict):
        raise ValueError(BAD_SHAPE)
    if wording >= 2:
        vals = upgrade_vals(vals, u, c["subjects"]["max_subjects"])
    vary = state.get("vary")
    vary = vary if isinstance(vary, list) else []
    notes = [] if vals else [EMPTY_NOTE]
    kw, randomizable = classic_defaults()
    max_shots = c["max_shots"]
    if wording >= 2:  # the editor's shots past the classic widgets start from the last classic shot's defaults
        last, max_shots = f"s{max_shots}_", core.editor_max_shots(c)
        for i in range(c["max_shots"] + 1, max_shots + 1):
            for k in [k for k in kw if k.startswith(last)]:
                kw[f"s{i}_" + k[len(last):]] = kw[k]
                if k in randomizable:
                    randomizable.add(f"s{i}_" + k[len(last):])
    for k in ("mode", "length_frames", "shot_count", "seed", "pick_mode", "random_scope", "check_level"):
        kw.pop(k, None)
    table = core.packs_mod.aliases()
    if table:  # a saved option that has been reworded since: its current words (h3_packs, an option's "aliases")
        vals = {k: core.packs_mod.resolve_alias(k, v, c, table) if isinstance(k, str) else v for k, v in vals.items()}
    for k, v in vals.items():
        key = map_id(k)
        if key and key not in RESERVED:
            kw[key] = convert(key, v)
    # wording 2: a field the look leaves one value for is not drawn. It keeps the value saved here, which is what the
    # editor's preview shows, instead of becoming a random field.
    look = core.look_of(c, kw.get("look")) if wording >= 2 and kw.get("lookDice", True) is not False else None
    cast_vary = []
    for k in vary:
        key = map_id(k) if isinstance(k, str) else None
        if key in randomizable and not off_subject(key, kw) and not (look and core.look_fixed(look, key, c)):
            kw[key] = core.RANDOM
        # wording 2: the cast's own dice (subj{j}_age ... _marks) of a subject who has an identity. The field keeps its saved
        # value here, and build() is told that it is marked: one that is then not drawn stays as the editor shows it.
        m = CAST_DICE_RE.fullmatch(k) if wording >= 2 and isinstance(k, str) else None
        who = vals.get(f"subj{m.group(1)}_identity") if m and m.group(2) in core.CAST_ATTRS else None
        if isinstance(who, str) and who and k not in cast_vary:
            cast_vary.append(k)
    if cast_vary:
        kw["cast_vary"] = cast_vary
    # the fields that hold the user's own words instead of an option: build() checks them as typed text
    typed = state.get("typed")
    if wording >= 2 and isinstance(typed, list):
        marked = [map_id(k) for k in typed if isinstance(k, str)]
        marked = [k for k in dict.fromkeys(marked) if k and k not in RESERVED and isinstance(kw.get(k), str)]
        if marked:
            kw["typed"] = marked
    mode = u.get("mode") if u.get("mode") in core.MODES else core.MODES[0]
    shots = min(max(int(num(u.get("shots"), 1)), 1), max_shots)
    frames = int(num(u.get("len"), 124))
    presets = {f: label for label, f in core.LENGTHS.items() if f}
    if u.get("lenMode") == "custom" or frames not in presets:
        label = core.CUSTOM_LEN
        kw["custom_length"] = int(num(vals.get("customLen"), frames))
    else:
        label = presets[frames]
    return mode, label, shots, kw, notes


class H3PromptBuilderUI:
    @classmethod
    def INPUT_TYPES(cls):
        classic = core.H3PromptBuilder.INPUT_TYPES()["required"]
        return {"required": {"builder_state": ("STRING", {"default": "{}"}),
                             "seed": classic["seed"], "pick_mode": classic["pick_mode"],
                             "check_level": classic["check_level"]},
                # sockets only. New ones are appended, so "length" stays input 0 and a saved link keeps its slot.
                "optional": {"length": ("INT", {"forceInput": True}), "seconds": ("FLOAT", {"forceInput": True}),
                             "width": ("INT", {"forceInput": True}), "height": ("INT", {"forceInput": True})}}

    # the classic node's seven outputs in their places, then this node's own. "COMBO" is what the H3 reference node's
    # ref_image_size takes (unconfirmed in a real ComfyUI; if it is refused, use ["match", "max"] as the type).
    RETURN_TYPES = core.H3PromptBuilder.RETURN_TYPES + ("COMBO",)
    RETURN_NAMES = core.H3PromptBuilder.RETURN_NAMES + ("ref_image_size",)
    FUNCTION = "run"
    CATEGORY = "utils/prompt"

    @classmethod
    def IS_CHANGED(cls, **kw):
        return core.H3PromptBuilder.IS_CHANGED(**kw)

    def run(self, builder_state, seed, pick_mode, check_level, length=None, seconds=None, width=None, height=None):
        try:
            state = json.loads(builder_state or "{}")
        except json.JSONDecodeError:
            raise ValueError(BAD_JSON)
        if not isinstance(state, dict):
            raise ValueError(BAD_JSON)
        # state.wording: absent (every state saved before the redesign) or below 2 keeps the earlier text
        wording = core.wording_of(state.get("wording"))
        packs = state.get("packs") if isinstance(state.get("packs"), list) else None  # extra option packs (h3_packs)
        try:
            mode, label, shots, kw, notes = state_to_kwargs(state, core.cfg_for(packs), wording)
        except DAMAGED as e:  # a value of a kind no editor writes (1e999 shots, a number as the embedding's name)
            raise ValueError(f"{BAD_SHAPE} ({type(e).__name__}: {e})") from e
        notes += core.packs_mod.problems()  # a pack or an options file that could not be read, and what is used instead
        if packs:
            kw["packs"] = packs
            notes += [PACK_NOTE.format(p) for p in core.packs_mod.unknown(packs) if isinstance(p, str)]
        kw.update(seed=seed, pick_mode=pick_mode, check_level=check_level, random_scope=core.SCOPES[0])
        if wording >= 2:
            kw["wording"] = wording  # 2, 3 or 4: a state keeps the wording it was saved with
            if core.wording_number(state["wording"]) > WORDING:
                notes.append(NEWER_NOTE)
        for k, x in (("length", length), ("seconds", seconds), ("width", width), ("height", height)):
            if x is not None:
                kw[k] = x
        # output 8, for the H3 reference node's ref_image_size; a state with the earlier wording gives that node's default
        refsize = "max" if wording >= 2 and kw.get("refsize") == "max" else "match"
        kw = {k: v for k, v in kw.items() if k not in BUILD_ARGS}  # a state key that is one of build()'s own arguments
        kw["refsize"] = refsize  # build() reads it for a note, and leaves it out of the prompt
        for k, x in kw.items():  # a source or frame anchor "Picture x": build() reads the number after the word
            if isinstance(x, str) and x.startswith(("Picture", "Video")) and SLOT_FIELD_RE.fullmatch(k) and not SLOT_RE.fullmatch(x):
                raise ValueError(f'{BAD_SHAPE} ({k} is "{x}")')
        try:
            out = list(core.H3PromptBuilder().build(mode, label, shots, **kw)) + [refsize]
        except DAMAGED as e:
            # a value of a kind the editor never writes (a number where words belong, a source "Picture x"): say so in
            # words instead of a Python error. ValueError is build()'s own way of stopping a run and passes through.
            raise ValueError(f"{BAD_SHAPE} ({type(e).__name__}: {e})") from e
        edit = edited_text(state)
        if edit is not None:  # the prompt edited by hand in the editor is sent as it is
            out[0] = edit
            notes.append(EDIT_NOTE)
        if notes:
            lines = "\n".join("- " + n for n in notes)
            out[6] = lines if out[6] == "No problems found." else lines + "\n" + out[6]
        return tuple(out)
