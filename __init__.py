import json, os, random

DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(DIR, "prompt_options.json")

MODES = ["t2va", "i2va", "fl2va", "l2va", "ref2va"]
LENGTHS = {"124 (~5.17s)": 124, "243 (~10.13s)": 243, "362 (~15.08s)": 362, "481 (~20.04s)": 481}
FPS = 24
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
# --- reference handling (ref2va + picture roles) ---
PICS = ["(none)", "Picture 1", "Picture 2", "Picture 3", "Picture 4"]
PIC_ROLES = ["(unused)", "frame anchor", "subject definition", "style reference", "reference sheet (multi-panel)"]
RETENTION = ["fully_preserved", "partially_preserved", "attribute_transfer", "weak_reference"]
AUDIO_ROLES = ["(unused)", "fully_copy", "partially_copy", "reference", "weak_reference"]
VIDEO_ROLES = ["(unused)", "editing source", "continuation source", "structure reference"]
TASKS = ["reference generation", "video editing", "video continuation", "audio reuse"]
SOURCES = ["(none)", "Picture 1", "Picture 2", "Picture 3", "Picture 4", "Video 1"]
# --- random mode ---
RANDOM = "(random)"
SCOPES = ["only fields set to (random)", "every dropdown"]
SUBJ_ATTRS = ("appearance", "attire", "state", "prop")


def rl(opts):
    """Dropdown with a (random) choice on top, but keep the first real option as the default."""
    opts = list(opts)
    return ([RANDOM] + opts, {"default": opts[0] if opts else RANDOM})


def cfg():
    with open(CONFIG, "r", encoding="utf-8") as f:
        return json.load(f)


def flat(groups, blank=True):
    out = [""] if blank else []
    for g, items in groups.items():
        out += [f"{g}{SEP}{x}" for x in items]
    return out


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


def explain(marker, label, src):
    return {
        "fully_preserved": f"{label} keeps the look defined by {src} exactly as it appears.",
        "partially_preserved": f"{label} keeps its identity and key features from {src}, while other details may change.",
        "attribute_transfer": f"selected attributes from {src} are transferred onto {label}.",
        "weak_reference": f"{src} is only a loose reference for {label}.",
    }[marker]


class H3PromptBuilder:
    @classmethod
    def INPUT_TYPES(cls):
        c = cfg()
        ms = c["subjects"]["max_subjects"]
        req = {"mode": (MODES,), "length_frames": (list(LENGTHS),),
               "shot_count": ("INT", {"default": 1, "min": 1, "max": c["max_shots"]}),
               "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFFFFFFFFFF, "control_after_generate": True}),
               "random_scope": (SCOPES,)}
        # references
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
                req[p + k] = rl(opts)
            for j in range(1, ms + 1):
                req[f"{p}subj{j}_here"] = ("BOOLEAN", {"default": True})
                req[f"{p}subj{j}_action"] = rl(flat(c["subjects"]["action"]))
            req[p + "motion"] = rl(MOTIONS)
            req[p + "amplitude"] = (AMPS,)
            req[p + "speed"] = (SPEEDS,)
            req[p + "speaker"] = (SPEAKERS,)
        for j in range(1, ms + 1):
            for a in ("identity", "appearance", "attire", "state", "prop"):
                req[f"subj{j}_{a}"] = rl(flat(c["subjects"][a]))
            req[f"subj{j}_source"] = (SOURCES,)
            req[f"subj{j}_retention"] = (RETENTION,)
        for grp, d in c["soundscape"].items():
            req["snd_" + grp] = rl(d)
        req["silent_clip"] = ("BOOLEAN", {"default": False})
        for k, d in c["music"].items():
            req["mus_" + k] = rl(d)
        req["no_music"] = ("BOOLEAN", {"default": False})
        opt = {}
        for i in range(1, c["max_shots"] + 1):
            opt[f"s{i}_extra"] = ("STRING", {"multiline": True, "default": ""})
            opt[f"s{i}_dialogue_lang"] = ("STRING", {"default": "English"})
            opt[f"s{i}_dialogue_line"] = ("STRING", {"multiline": True, "default": ""})
        opt["extra_soundscape"] = ("STRING", {"multiline": True, "default": ""})
        return {"required": req, "optional": opt}

    RETURN_TYPES = ("STRING", "INT", "FLOAT", "STRING")
    RETURN_NAMES = ("prompt", "length_frames", "duration_s", "random_picks")
    FUNCTION = "build"
    CATEGORY = "utils/prompt"

    @classmethod
    def IS_CHANGED(cls, **kw):
        return os.path.getmtime(CONFIG)

    @staticmethod
    def resolve(kw, c, rng, everything=False):
        """Replace (random) picks using rng. Same seed -> same picks. Subject options stay within the subject's type."""
        kw, picks = dict(kw), []
        S, ms = c["subjects"], c["subjects"]["max_subjects"]

        def pick(k, opts):
            opts = [o for o in opts if o != RANDOM]
            kw[k] = rng.choice(opts) if opts else ""
            picks.append(f"{k} = {strip(kw[k]) or '(none)'}")

        for j in range(1, ms + 1):
            ik = f"subj{j}_identity"
            cur = kw.get(ik, "")
            if cur == RANDOM or (everything and cur):
                fixed = [kw.get(f"subj{j}_{a}", "") for a in SUBJ_ATTRS]
                fixed = [x for x in fixed if x and x != RANDOM and SEP in x]
                grp = fixed[0].split(SEP)[0] if (fixed and not everything) else ""
                pick(ik, [o for o in flat(S["identity"], blank=False) if not grp or o.startswith(grp + SEP)])
            ident = kw.get(ik, "")
            t = ident.split(SEP)[0] if SEP in ident else ""
            for a in SUBJ_ATTRS:
                k = f"subj{j}_{a}"
                cur = kw.get(k, "")
                if not ident:
                    if cur == RANDOM:
                        kw[k] = ""  # unused subject stays off
                    continue
                if cur == RANDOM or (everything and k in kw):
                    pick(k, [o for o in flat(S.get(a, {})) if not o or not t or o.startswith(t + SEP)])

        order = []
        for i in range(1, c["max_shots"] + 1):
            p = f"s{i}_"
            order += [(p + k, list(o)) for k, o in c["fields"].items()]
            order.append((p + "motion", list(MOTIONS)))
            order += [(f"{p}subj{j}_action", flat(S["action"])) for j in range(1, ms + 1)]
        order += [("snd_" + k, list(d)) for k, d in c["soundscape"].items()]
        order += [("mus_" + k, list(d)) for k, d in c["music"].items()]
        for k, opts in order:
            if k in kw and (kw[k] == RANDOM or everything):
                pick(k, opts)
        return kw, picks

    def build(self, mode, length_frames, shot_count, **kw):
        c = cfg()
        seed = int(kw.pop("seed", 0))
        scope = kw.pop("random_scope", SCOPES[0])
        kw, picks = self.resolve(kw, c, random.Random(seed), scope == SCOPES[1])
        picks_txt = "\n".join(picks) if picks else "(nothing set to random)"
        ms = c["subjects"]["max_subjects"]
        frames = LENGTHS[length_frames]
        dur = frames / FPS
        ref = mode == "ref2va"
        pic_role = {n: kw.get(f"pic{n}_role", "(unused)") for n in range(1, 5)}

        # active subjects -> sequential <Subject N> labels
        slots = []
        for j in range(1, ms + 1):
            ident = strip(kw.get(f"subj{j}_identity", ""))
            if ident:
                slots.append(j)
        label_of = {j: n for n, j in enumerate(slots, 1)}

        def desc_full(j):
            at = {a: strip(kw.get(f"subj{j}_{a}", "")) for a in ("appearance", "attire", "state", "prop")}
            ident = strip(kw.get(f"subj{j}_identity", ""))
            t = art2(" ".join(x for x in (at["appearance"], ident) if x))
            if at["attire"]:
                t += " " + at["attire"]
            return t + "".join(", " + x for x in (at["state"], at["prop"]) if x)

        # ---- shots ----
        shots, last_cut, introduced = [], 0.0, set()
        for i in range(1, shot_count + 1):
            p = f"s{i}_"
            g = lambda k: kw.get(p + k, "")
            if i > 1:
                ct = float(g("cut_time_s"))
                if ct <= last_cut or ct >= dur:
                    raise ValueError(f"Shot {i}: cut time {ct}s must be > previous cut ({last_cut}s) and < clip length ({dur:.2f}s)")
                last_cut = ct
            comp, style = g("composition"), g("style")
            env = ", ".join(x for x in [g("setting"), g("time_of_day"), g("weather"), g("atmosphere"), g("lighting")] if x)
            env = (env + ".") if env else ""
            subs = []
            for j in slots:
                if not g(f"subj{j}_here"):
                    continue
                ident = strip(kw.get(f"subj{j}_identity", ""))
                first = j not in introduced
                src = kw.get(f"subj{j}_source", "(none)")
                if ref:
                    txt = f"<Subject {label_of[j]}>"
                elif mode != "t2va" and j == 1:
                    state = [strip(kw.get(f"subj1_{a}", "")) for a in ("state", "prop")]
                    txt = ("the subject in <Picture 1>" + "".join(", " + x for x in state if x)) if first else "the subject"
                elif first:
                    txt = desc_full(j)
                else:
                    txt = "the " + ident
                introduced.add(j)
                act = strip(g(f"subj{j}_action"))
                comma = "," if (not ref and (", " in txt or " in the " in txt)) else ""
                subs.append(cap((txt + comma + " " + (act or "is present in the scene")).strip()) + ".")
            if i == 1:
                head = ((cap(style) + ". ") if style else "") + (cap(comp) + ": " if comp else "")
            else:
                head = f"At {mmss(last_cut)}, the camera cuts to " + ((art(comp) + ": ") if comp else "a new view: ")
            if env and not head.rstrip().endswith(":"):
                env = cap(env)
            anchor = g("anchor")
            anc = ""
            if anchor.startswith("Picture"):
                anc = f"This shot opens on the frame shown in <{anchor}>." if ref else ""
            tail = "The final frame matches <Picture 1>." if (mode == "l2va" and i == shot_count) else ""
            parts = [head + " ".join(x for x in [env] + subs if x), anc,
                     camera_phrase(g("motion"), g("amplitude"), g("speed")), kw.get(f"s{i}_extra", "").strip()]
            line = kw.get(f"s{i}_dialogue_line", "").strip()
            spk = g("speaker")
            if line and not spk.startswith("("):
                tag = c["dialogue_format"].format(lang=kw.get(f"s{i}_dialogue_lang", "English"), line=line)
                who = spk
                if ref and spk.startswith("S") and spk[1:].isdigit() and int(spk[1:]) in label_of:
                    who = f"<Subject {label_of[int(spk[1:])]}> ({spk})"
                elif not ref:
                    who = f"({spk})"
                else:
                    who = f"({spk})"
                parts.append(f"{who} says {tag}")
            parts.append(tail)
            shots.append(f"[Shot {i}] " + " ".join(x for x in parts if x))

        # ---- audio ----
        if kw.get("silent_clip"):
            snd = "N/A"
        else:
            sentences = []
            for k in c["soundscape"]:
                v = kw.get("snd_" + k, "")
                if v:
                    sentences.append(cap(v) + ".")
            ex = kw.get("extra_soundscape", "").strip()
            if ex:
                sentences.append(ex)
            if len(sentences) > 4:
                raise ValueError("overall_soundscape allows at most 4 sentences")
            snd = " ".join(sentences) or "N/A"
        if kw.get("no_music"):
            mus = "N/A"
        else:
            bits = [kw.get("mus_" + k, "") for k in c["music"]]
            bits = [b for b in bits if b]
            mus = (cap(bits[0]) + (", " + ", ".join(bits[1:]) if len(bits) > 1 else "") + ".") if bits else "N/A"

        # ---- assemble ----
        if not ref:
            blocks = []
            hdr = c["headers"].get(mode, "")
            if mode != "t2va" and hdr:
                blocks.append(hdr.format(last_shot=shot_count, end_time=f"{dur:.2f}"))
            blocks.append("integrated_multimodal_description: " + " ".join(shots) +
                          "\noverall_soundscape: " + snd + "\nnon_diegetic_music: " + mus)
            return ("\n\n".join(blocks), frames, round(dur, 2), picks_txt)

        # ref2va: six sections
        defs, ret = [], []
        n_sub = len(slots)
        for j in slots:
            n, lab = label_of[j], f"<Subject {label_of[j]}>"
            src = kw.get(f"subj{j}_source", "(none)")
            mk = kw.get(f"subj{j}_retention", "fully_preserved")
            ident = strip(kw.get(f"subj{j}_identity", ""))
            if src.startswith("Picture"):
                pn = int(src.split()[1])
                sheet = pic_role[pn].startswith("reference sheet")
                where = f"across the panels of <{src}>" if sheet else f"in <{src}>"
                d = f"the {ident} shown {where}" if mk == "fully_preserved" else f"{desc_full(j)}, defined by <{src}>"
                ret.append(f"{lab}: {mk} - {explain(mk, lab, '<' + src + '>')}")
            elif src == "Video 1":
                d = f"the {ident} from <Video 1>" if mk == "fully_preserved" else f"{desc_full(j)}, taken from <Video 1>"
                ret.append(f"{lab}: {mk} - {explain(mk, lab, '<Video 1>')}")
            else:
                d = desc_full(j)
            defs.append(f"{lab}: {d}.")
        # style pictures become their own subjects
        for pn in range(1, 5):
            if pic_role[pn] == "style reference":
                n_sub += 1
                defs.append(f"<Subject {n_sub}>: the visual style shown in <Picture {pn}>.")
                ret.append(f"<Subject {n_sub}>: attribute_transfer - {explain('attribute_transfer', f'<Subject {n_sub}>', f'<Picture {pn}>')}")
        for i in range(1, shot_count + 1):
            a = kw.get(f"s{i}_anchor", "(none)")
            if a.startswith("Picture"):
                ret.append(f"<{a}>: fully_preserved - used as the frame anchor for Shot {i}.")
        v1 = kw.get("video1_role", "(unused)")
        if v1 != "(unused)":
            ret.append(f"<Video 1>: partially_preserved - serves as the {v1} for the target video.")
        a_lines = {
            "fully_copy": "<Audio {n}> is reused 1:1 as the target video's complete final audio track.",
            "partially_copy": "parts of <Audio {n}> are reused within the target audio track.",
            "reference": "<Audio {n}> guides the style and rhythm of the target audio.",
            "weak_reference": "<Audio {n}> is only a loose reference for the target audio.",
        }
        for n in (1, 2):
            r = kw.get(f"audio{n}_role", "(unused)")
            if r != "(unused)":
                ret.append(f"<Audio {n}>: {r} - " + a_lines[r].format(n=n))
        tasks = [t for t in (kw.get("task_1"), kw.get("task_2")) if t and not t.startswith("(")]
        tasks = list(dict.fromkeys(tasks))
        env1 = ", ".join(x for x in [kw.get("s1_setting", ""), kw.get("s1_time_of_day", "")] if x)
        labs = ", ".join(f"<Subject {label_of[j]}>" for j in slots)
        summ = f"[{' + '.join(tasks)}] A {dur:.1f}-second video in {shot_count} shot(s)" + (f" featuring {labs}" if labs else "") + (f", {env1}" if env1 else "") + "."
        out = ["subject_definitions: " + (" ".join(defs) if defs else "N/A"),
               "summary: " + summ,
               "retention_analysis: " + (" ".join(ret) if ret else "N/A"),
               "detailed_description: " + " ".join(shots),
               "overall_soundscape: " + snd,
               "non_diegetic_music: " + mus]
        return ("\n".join(out), frames, round(dur, 2), picks_txt)


NODE_CLASS_MAPPINGS = {"H3PromptBuilder": H3PromptBuilder}
NODE_DISPLAY_NAME_MAPPINGS = {"H3PromptBuilder": "MiniMax H3 Prompt Builder (dropdowns)"}
