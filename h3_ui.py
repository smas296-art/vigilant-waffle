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
DROP = {"matchType"}
SHOT_RE = re.compile(r"^s(\d+)_(.+)$")
BAD_JSON = "builder_state isn't valid JSON — open the editor and press Save"
BAD_SHAPE = "builder_state isn't in the format the editor writes — open the editor and press Save"
RESERVED = {"mode", "length_frames", "shot_count", "seed", "pick_mode", "random_scope", "check_level", "wording"}
EMPTY_NOTE = "Open the editor to set things up."
NEWER_NOTE = "Saved by a newer editor; some settings may be ignored."
WORDING = 2  # the newest wording version this node writes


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


def state_to_kwargs(state, c):
    """-> (mode, length_label, shot_count, kwargs, notes) for H3PromptBuilder.build."""
    vals = state.get("vals") or {}
    u = state.get("ui") or {}
    if not isinstance(vals, dict) or not isinstance(u, dict):
        raise ValueError(BAD_SHAPE)
    vary = state.get("vary")
    vary = vary if isinstance(vary, list) else []
    notes = [] if vals else [EMPTY_NOTE]
    kw, randomizable = classic_defaults()
    for k in ("mode", "length_frames", "shot_count", "seed", "pick_mode", "random_scope", "check_level"):
        kw.pop(k, None)
    for k, v in vals.items():
        key = map_id(k)
        if key and key not in RESERVED:
            kw[key] = convert(key, v)
    for k in vary:
        key = map_id(k) if isinstance(k, str) else None
        if key in randomizable:
            kw[key] = core.RANDOM
    mode = u.get("mode") if u.get("mode") in core.MODES else core.MODES[0]
    shots = min(max(int(num(u.get("shots"), 1)), 1), c["max_shots"])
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
                "optional": {"length": ("INT", {"forceInput": True})}}

    RETURN_TYPES = core.H3PromptBuilder.RETURN_TYPES
    RETURN_NAMES = core.H3PromptBuilder.RETURN_NAMES
    FUNCTION = "run"
    CATEGORY = "utils/prompt"

    @classmethod
    def IS_CHANGED(cls, **kw):
        return core.H3PromptBuilder.IS_CHANGED(**kw)

    def run(self, builder_state, seed, pick_mode, check_level, length=None):
        try:
            state = json.loads(builder_state or "{}")
        except json.JSONDecodeError:
            raise ValueError(BAD_JSON)
        if not isinstance(state, dict):
            raise ValueError(BAD_JSON)
        mode, label, shots, kw, notes = state_to_kwargs(state, core.cfg())
        kw.update(seed=seed, pick_mode=pick_mode, check_level=check_level, random_scope=core.SCOPES[0])
        # state.wording: absent (every state saved before the redesign) or below 2 keeps the earlier text
        if core.wording_of(state.get("wording")) >= 2:
            kw["wording"] = WORDING
            if float(state["wording"]) > WORDING:
                notes.append(NEWER_NOTE)
        if length is not None:
            kw["length"] = length
        out = list(core.H3PromptBuilder().build(mode, label, shots, **kw))
        if notes:
            lines = "\n".join("- " + n for n in notes)
            out[6] = lines if out[6] == "No problems found." else lines + "\n" + out[6]
        return tuple(out)
