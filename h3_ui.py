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
EMPTY_NOTE = "Open the editor to set things up."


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
        if isinstance(spec[0], list):
            opts = spec[1] if len(spec) > 1 else {}
            kw[k] = opts.get("default", spec[0][0])
            if core.RANDOM in spec[0]:
                randomizable.add(k)
        else:
            kw[k] = spec[1].get("default")
    return kw, randomizable


def convert(key, value):
    if key.endswith("cut_time_s"):
        return float(value)
    if key in ("custom_width", "custom_height", "custom_length"):
        return int(float(value))
    if key == "style_embedding":
        return (value or "").strip() or "(none)"
    return value


def state_to_kwargs(state, c):
    """-> (mode, length_label, shot_count, kwargs, notes) for H3PromptBuilder.build."""
    vals = state.get("vals") or {}
    u = state.get("ui") or {}
    notes = [] if vals else [EMPTY_NOTE]
    kw, randomizable = classic_defaults()
    for k in ("mode", "length_frames", "shot_count", "seed", "pick_mode", "random_scope", "check_level"):
        kw.pop(k, None)
    for k, v in vals.items():
        key = map_id(k)
        if key:
            kw[key] = convert(key, v)
    for k in state.get("vary") or []:
        key = map_id(k)
        if key in randomizable:
            kw[key] = core.RANDOM
    mode = u.get("mode") if u.get("mode") in core.MODES else core.MODES[0]
    shots = min(max(int(u.get("shots") or 1), 1), c["max_shots"])
    frames = int(u.get("len") or 124)
    presets = {f: label for label, f in core.LENGTHS.items() if f}
    if u.get("lenMode") == "custom" or frames not in presets:
        label = core.CUSTOM_LEN
        kw["custom_length"] = int(float(vals.get("customLen") or frames))
    else:
        label = presets[frames]
    return mode, label, shots, kw, notes


class H3PromptBuilderUI:
    @classmethod
    def INPUT_TYPES(cls):
        classic = core.H3PromptBuilder.INPUT_TYPES()["required"]
        return {"required": {"builder_state": ("STRING", {"default": "{}"}),
                             "seed": classic["seed"], "pick_mode": classic["pick_mode"],
                             "check_level": classic["check_level"]}}

    RETURN_TYPES = core.H3PromptBuilder.RETURN_TYPES
    RETURN_NAMES = core.H3PromptBuilder.RETURN_NAMES
    FUNCTION = "run"
    CATEGORY = "utils/prompt"

    @classmethod
    def IS_CHANGED(cls, **kw):
        return core.H3PromptBuilder.IS_CHANGED(**kw)

    def run(self, builder_state, seed, pick_mode, check_level):
        try:
            state = json.loads(builder_state or "{}")
        except json.JSONDecodeError:
            raise ValueError(BAD_JSON)
        if not isinstance(state, dict):
            raise ValueError(BAD_JSON)
        mode, label, shots, kw, notes = state_to_kwargs(state, core.cfg())
        kw.update(seed=seed, pick_mode=pick_mode, check_level=check_level, random_scope=core.SCOPES[0])
        out = list(core.H3PromptBuilder().build(mode, label, shots, **kw))
        if notes:
            lines = "\n".join("- " + n for n in notes)
            out[6] = lines if out[6] == "No problems found." else lines + "\n" + out[6]
        return tuple(out)
