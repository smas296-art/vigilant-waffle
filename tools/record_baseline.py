"""Record what both nodes produce today, so the redesign can prove that old setups keep their text.

Writes tests/data/baseline_redesign.json. It was recorded once, from the code of commit 7b7e95a (the same code
as main), before the redesign changed anything, with:

    python3 tools/record_baseline.py --browser

tests/test_baseline.py replays every recorded input through the current code and compares the outputs.

The inputs are generated with random.Random(20261214) and the editor runs with a seeded Math.random, so on a
checkout of that commit the command above writes the same file byte for byte. On later code do not record
again (the tool refuses to overwrite without --force): use --check, which rebuilds the Python inputs, replays
the recorded editor states and reports any difference from the file.

    python3 tools/record_baseline.py --check            # any commit
    python3 tools/record_baseline.py --check --browser  # baseline commit only: also re-captures the editor states
"""
import argparse
import importlib
import json
import os
import random
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from _load import load_core, load_package, PKG  # noqa: E402

core = load_core()
load_package()
ui = importlib.import_module(PKG + ".h3_ui")

OUT = os.path.join(ROOT, "tests", "data", "baseline_redesign.json")
COMMIT = "7b7e95a"
SEED = 20261214
FROZEN = ("max_shots", "dialogue_format", "headers", "fields", "subjects", "soundscape", "music", "voices")
PER_MODE_UI, PER_MODE_CLASSIC, N_EDITOR = 40, 30, 60

INV = {v: k for k, v in ui.RENAME.items()}
INV_SHOT = {v: k for k, v in ui.RENAME_SHOT.items()}
CLASSIC_SHOT_RE = re.compile(r"^s(\d+)_(.+)$")

LINES = ["Over here", '"Wait for me"', "Look, a light!", "Hello there.", "", "Well... maybe", "“Is anyone home?”",
         "We made it \U0001F600", "It costs $5, right", "'Come on'", "Stay close;", "No."]
LANGS = ["English", "Mandarin", "", "Spanish", "French"]
EXTRAS = ["", "", "", "Leaves drift past the lens.", "There is no one else on the road.",
          'She says "hello" to the camera.', "From 2s to 4s the light fades.", "A sign reads \"OPEN\".",
          "Dust hangs in the air, never settling."]
EXSND = ["", "", "A kettle whistles in the next room.", "No birds are singing.", "Wind, then silence. A door closes."]
SIZES = [("1350", "770"), ("1024", "1024"), ("", "abc"), ("640", "360"), ("4096", "2304"), ("100", "100")]
WIRED = [124, 200, 243, 97, 30, 481, 362, 5]
STEP_SEEDS = [0, 1, 5, 10 ** 6, 2 ** 40]
RANDOM_SEEDS = [0, 7, 123456789]


def editor_id(k):
    """Classic input name -> editor field id: the inverse of h3_ui.map_id."""
    if k in INV:
        return INV[k]
    m = CLASSIC_SHOT_RE.match(k)
    if m and m.group(2) in INV_SHOT:
        return f"s{m.group(1)}_{INV_SHOT[m.group(2)]}"
    return k


def fresh_vals():
    """The values a fresh editor saves: the classic defaults under editor ids, number boxes as text."""
    kw, randomizable = ui.classic_defaults()
    out = {}
    for k, x in kw.items():
        if k in ui.RESERVED:
            continue
        e = editor_id(k)
        if e in ("customLen", "cw", "ch") or e.endswith("_cut"):
            x = str(x)
        if e == "emb":
            x = ""
        out[e] = x
    out["matchType"] = True
    return out, [editor_id(k) for k in kw if k in randomizable]


def rich(n, mode, rng, c):
    """One busy editor state (ui, vals) and the wired length, chosen by the case number and the generator."""
    S, ms, max_shots = c["subjects"], c["subjects"]["max_subjects"], c["max_shots"]
    v, _ = fresh_vals()
    n_subj, shots = n % 3 + 1, (n // 3) % 3 + 1
    wired = rng.choice(WIRED) if n % 5 == 4 else None

    # length and size
    if n % 4 == 0:
        want = rng.randint(22, 481)
        u = {"mode": mode, "len": core.snap_len(want), "lenMode": "custom", "shots": shots}
        v["customLen"] = str(want)
    elif n % 9 == 5:
        u = {"mode": mode, "len": 209, "lenMode": "preset", "shots": shots}  # not a preset: read as custom
        v["customLen"] = rng.choice(["209", "", "300"])
    else:
        u = {"mode": mode, "len": [124, 243, 362, 481][(n // 2) % 4], "lenMode": "preset", "shots": shots}
    frames = core.align_frames(wired) if wired is not None else \
        (core.snap_len(int(ui.num(v["customLen"], u["len"]))) if (u["lenMode"] == "custom" or u["len"] == 209) else u["len"])
    v["aspect"] = list(core.ASPECTS)[n % len(core.ASPECTS)]
    if v["aspect"] == "custom" or n % 6 == 1:
        v["cw"], v["ch"] = rng.choice(SIZES)
    if n % 3 == 0:
        v["emb"] = rng.choice(["film_grain", " my style ", "a:b"])

    # subjects
    ids = core.flat(S["identity"], blank=False)
    for j in range(1, ms + 1):
        used = j <= n_subj
        ident = rng.choice(ids)
        if j == 2 and n % 7 == 0:
            ident = v["subj1_identity"]
        t = ident.split(core.SEP)[0]
        if used:
            v[f"subj{j}_identity"] = ident
        if used or n % 4 == 1:  # an emptied subject can keep leftover details
            for a in core.SUBJ_ATTRS:
                pool = core.flat(S.get(a, {}))
                if rng.random() < 0.8:
                    pool = [o for o in pool if not o or o.startswith(t + core.SEP)]
                v[f"subj{j}_{a}"] = rng.choice(pool)
            v[f"subj{j}_position"] = rng.choice(core.POSITIONS)
            v[f"subj{j}_voice"] = rng.choice(c.get("voices") or ["(none)"])
            v[f"subj{j}_source"] = rng.choice(core.SOURCES)
            v[f"subj{j}_retention"] = rng.choice(core.RETENTION)

    # shots (unused shots keep values too, as they do in the editor)
    actions = core.flat(S["action"])
    toward = [a for a in actions if "the other subject" in a]
    dur, last = frames / core.FPS, 0.0
    for i in range(1, max_shots + 1):
        p = f"s{i}_"
        if 1 < i <= shots:
            step = dur / shots
            cut = int((step * (i - 1) + rng.uniform(0.2, step * 0.8)) * 10) / 10
            last = cut
            v[p + "cut"] = f"{cut:.1f}"
        for k, opts in c["fields"].items():
            if k == "style" and i > 1:
                continue
            v[p + k] = rng.choice(core.opts_of(opts))
        v[p + "motion"] = rng.choice(list(core.MOTIONS))
        v[p + "amp"] = rng.choice(core.AMPS)
        v[p + "speed"] = rng.choice(core.SPEEDS)
        v[p + "anchor"] = rng.choice(core.PICS) if n % 2 else "(none)"
        for j in range(1, ms + 1):
            v[f"{p}subj{j}_here"] = rng.random() < 0.8
            v[f"{p}subj{j}_action"] = rng.choice(toward) if (toward and rng.random() < 0.3) else rng.choice(actions)
            v[f"{p}subj{j}_target"] = rng.choice(core.TARGETS)
        v[p + "spk"] = core.SPEAKERS[(n + i) % len(core.SPEAKERS)]
        v[p + "line"] = LINES[(n * 3 + i) % len(LINES)]
        v[p + "lang"] = rng.choice(LANGS)
        v[p + "extra"] = rng.choice(EXTRAS)

    # references
    if mode == "ref2va" or n % 6 == 0:
        for k in range(1, core.MAX_PICS + 1):
            v[f"pic{k}_role"] = rng.choice(core.PIC_ROLES) if k <= rng.randint(0, core.MAX_PICS) else "(unused)"
        for k in range(1, core.MAX_VIDEOS + 1):
            v[f"video{k}_role"] = rng.choice(core.VIDEO_ROLES)
            v[f"video{k}_soundtrack"] = rng.choice(core.SOUNDTRACK)
        for k in range(1, core.MAX_AUDIOS + 1):
            v[f"audio{k}_role"] = rng.choice(core.AUDIO_ROLES)
    v["task_1"] = core.TASKS[n % len(core.TASKS)]
    v["task_2"] = (["(none)"] + core.TASKS)[(n // 2) % (len(core.TASKS) + 1)]

    # sound
    for k, d in c["soundscape"].items():
        v["snd_" + k] = rng.choice(core.opts_of(d))
    for k, d in c["music"].items():
        v["mus_" + k] = rng.choice(core.opts_of(d))
    v["exsnd"] = rng.choice(EXSND)
    v["silent"], v["nomus"] = n % 11 == 5, n % 13 == 6
    return u, v, wired


def out_of(fn):
    """The node's full output as a list, or the error it raises."""
    try:
        return list(fn())
    except Exception as e:  # ValueError for the node's own messages; others are today's crashes, pinned as they are
        return {"error": str(e), "type": type(e).__name__}


def run_ui(case):
    return out_of(lambda: ui.H3PromptBuilderUI().run(json.dumps(case["state"]), case["seed"], case["pick_mode"],
                                                     case["check_level"], length=case["length"]))


def run_classic(case):
    return out_of(lambda: core.H3PromptBuilder().build(case["mode"], case["length_frames"], case["shot_count"],
                                                       **case["kw"]))


def ui_cases(rng, c):
    cases = []
    _, vary_ids = fresh_vals()
    for mi, mode in enumerate(core.MODES):
        for n in range(PER_MODE_UI):
            u, v, wired = rich(n, mode, rng, c)
            state = {"v": 1, "ui": u, "vals": v, "vary": []}
            seed, pick, level = n, core.PICK_MODES[0], core.CHECKS[0]
            if n % 4 == 3:
                level = core.CHECKS[2]
            if n in (7, 13):
                level = core.CHECKS[1]
            if 20 <= n < 35:  # fields marked to vary: 10 random runs over 3 seeds, 5 step-through runs
                state["vary"] = rng.sample(vary_ids, rng.randint(1, 12))
                if n % 2 == 0 and "subj1_identity" not in state["vary"]:
                    state["vary"].append("subj1_identity")
                if n % 5 == 0:
                    state["vary"] += ["nope", 5, "s1_spk"]
                if n < 30:
                    seed = RANDOM_SEEDS[n % 3]
                else:
                    seed, pick = STEP_SEEDS[n - 30], core.PICK_MODES[1]
            elif n == 35:
                state = {}
            elif n == 36:  # sparse: what a hand-written or very old state looks like
                state = [{"vals": {"subj1_identity": v["subj1_identity"], "s1_spk": "S1", "s1_line": "Hi"}},
                         {"v": 1, "ui": {"mode": mode}, "vals": {"s1_weather": v["s1_weather"]}, "vary": ["mus_tempo"]},
                         {"ui": {"mode": mode, "shots": 2, "len": 243}, "vals": {"s2_cut": "4.5", "subj2_identity": v["subj1_identity"]}},
                         {"v": 1, "ui": {"mode": mode, "shots": "two", "len": "abc"}, "vals": {"aspect": "custom"}, "vary": "abc"},
                         {"ui": {"mode": mode}, "vals": [1]}][mi]
            elif n == 37:  # values an edited options file no longer has
                v.update(s1_weather="in acid rain", subj1_identity="human" + core.SEP + "astronaut", mus_tempo="breakneck",
                         subj1_voice="robotic", s1_composition="dutch angle", subj1_position="upstage",
                         snd_ambient="a humming reactor", s1_style="claymation")
            elif n == 38:  # cut times the node refuses
                u["shots"] = 3
                v["s2_cut"], v["s3_cut"] = [("4.0", "2.0"), ("0", "3.0"), ("", "3.0"), ("3.0", "99"), ("3.0", "3.0")][mi]
            elif n == 39:  # speaker and motion values the dropdowns do not offer
                v["s1_line"] = "Hello there."
                if mi == 3:
                    v["s1_motion"] = "whip pan"
                else:
                    v["s1_spk"] = ["", "banana", "S9", "", "S1,S9"][mi]
            case = {"state": state, "seed": seed, "pick_mode": pick, "check_level": level, "length": wired}
            case["out"] = run_ui(case)
            cases.append(case)
    return cases


def classic_cases(rng, c):
    cases = []
    _, randomizable = ui.classic_defaults()
    randomizable = sorted(randomizable)
    for mode in core.MODES:
        for n in range(PER_MODE_CLASSIC):
            u, v, wired = rich(n, mode, rng, c)
            # the same settings as classic widget values (number boxes become numbers, as ComfyUI sends them)
            _, label, shots, kw, _ = ui.state_to_kwargs({"ui": u, "vals": v, "vary": []}, c)
            if n % 3:
                for k in rng.sample(randomizable, rng.randint(1, 10)):
                    kw[k] = core.RANDOM
            kw.update(seed=[0, 3, 99, 2 ** 33][n % 4], pick_mode=core.PICK_MODES[(n // 2) % 2],
                      random_scope=core.SCOPES[n % 2], check_level=core.CHECKS[1 if n % 10 == 7 else 2 if n % 4 == 3 else 0])
            if wired is not None:
                kw["length"] = wired
            case = {"mode": mode, "length_frames": label, "shot_count": shots, "kw": kw}
            case["out"] = run_classic(case)
            cases.append(case)
    return cases


# The parity test's setups as they were at the baseline commit (tests/browser/test_parity_ui.py, setup_js).
# Kept here, frozen: later tasks widen the test's copy for new features.
PARITY_LINES = ["Over here", '"Wait for me"', "Look, a light!", "Hello there."]


def setup_js(t):
    aspects = list(core.ASPECTS)
    return f"""(()=>{{
      ui.mode=MODES[{t}%5][0]; ui.shots=1+{t}%3;
      if({t}%4==0){{ui.lenMode='custom';$('customLen').value=150+{t};ui.len=snapLen(150+{t})}}
      else{{ui.lenMode='preset';ui.len=[124,243,362,481][{t}%4]}}
      fixCuts();
      locks=new Set([...document.querySelectorAll('#panels select[data-shuf]')].map(s=>s.id)); shuffleCore(); locks=new Set(); paintLocks();
      $('s1_spk').value='S1'; $('s1_line').value={json.dumps(PARITY_LINES[t % 4])};
      $('aspect').value={json.dumps(aspects[t % len(aspects)])}; $('cw').value=1350; $('ch').value=770;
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
        for(let i=1;i<=3;i++)for(let j=1;j<=3;j++){{
          $('s'+i+'_subj'+j+'_action').value=(i+j+{t})%2?inter[(i*j+{t})%inter.length]:acts[(i+j*3+{t})%acts.length];
          $('s'+i+'_subj'+j+'_target').value=TARGETS[(i+2*j+{t})%TARGETS.length];
          $('s'+i+'_subj'+j+'_here').checked=(i+j+{t})%4!=0}}
        $('s1_spk').value=['S1','S2','S1,S2','S3'][({t}>>1)%4];$('s2_spk').value='S2';$('s2_line').value='Okay.';
      }}
      paintSegs(); fixCuts(); render(); }})()"""


# The editor shuffles with Math.random; a fixed generator (mulberry32) makes the captured states repeatable.
SEEDED_RANDOM = """(()=>{let a=%d>>>0;Math.random=()=>{a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);
  t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}})()""" % SEED


def editor_states():
    """The states today's editor saves for the 60 parity setups (needs Playwright)."""
    from playwright.sync_api import sync_playwright
    sys.path.insert(0, os.path.join(ROOT, "tests", "browser"))
    from serve import serve
    from test_embed import open_embedded, wait_msg
    out, errors = [], []
    with serve() as base, sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1340, "height": 920})
        page.add_init_script(SEEDED_RANDOM)
        page.on("pageerror", lambda e: errors.append(str(e)))
        frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
        for t in range(N_EDITOR):
            fr.evaluate(setup_js(t))
            preview, wh, frames = fr.evaluate("last.plain"), fr.evaluate("last.wh"), fr.evaluate("ui.len")
            frame.locator("#bSave").click()
            out.append((wait_msg(page, "h3pb:save", t + 1)["state"], preview, wh, frames))
        browser.close()
    assert not errors, errors
    return out


def editor_case(t, state):
    case = {"state": state, "seed": 0, "pick_mode": core.PICK_MODES[0], "check_level": core.CHECKS[0],
            "length": 200 + t if t % 5 == 2 else None}  # the length socket, as the parity test wires it
    case["out"] = run_ui(case)
    return case


def record(browser, old):
    c = core.cfg()
    rng = random.Random(SEED)
    data = {"commit": COMMIT, "seed": SEED, "options_snapshot": {k: c[k] for k in FROZEN}}
    data["ui_cases"] = ui_cases(rng, c)
    if browser:
        data["editor_cases"] = []
        for t, (state, preview, wh, frames) in enumerate(editor_states()):
            case = editor_case(t, state)
            o = case["out"]
            assert isinstance(o, list) and o[0] == preview and [o[4], o[5]] == wh and o[1] == frames, \
                f"editor setup {t}: the preview and the node disagree, so this is not a baseline worth keeping"
            data["editor_cases"].append(case)
    else:
        assert old, "no recorded editor states to replay: run with --browser on the baseline commit"
        data["editor_cases"] = [editor_case(t, case["state"]) for t, case in enumerate(old["editor_cases"])]
    data["classic_cases"] = classic_cases(rng, c)
    return data


def dump(data):
    """One case per line, so a change to the file shows up as the cases it touches."""
    one = lambda x: json.dumps(x, ensure_ascii=False, sort_keys=False)
    lines = ["{", f'"commit": {one(data["commit"])},', f'"seed": {one(data["seed"])},',
             f'"options_snapshot": {one(data["options_snapshot"])},']
    for key in ("ui_cases", "editor_cases", "classic_cases"):
        lines.append(f'"{key}": [')
        lines += [one(case) + ("," if k < len(data[key]) - 1 else "") for k, case in enumerate(data[key])]
        lines.append("]," if key != "classic_cases" else "]")
    lines.append("}")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--browser", action="store_true", help="capture the editor's saved states with Playwright")
    ap.add_argument("--check", action="store_true", help="compare with the recorded file instead of writing it")
    ap.add_argument("--force", action="store_true", help="overwrite an existing baseline (baseline commit only)")
    a = ap.parse_args()
    old = None
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            old_text = f.read()
        old = json.loads(old_text)
    text = dump(record(a.browser, old))
    data = json.loads(text)
    for key in ("ui_cases", "editor_cases", "classic_cases"):
        errs = sum(1 for case in data[key] if isinstance(case["out"], dict))
        print(f"{key}: {len(data[key])} cases, {errs} of them errors")
    if a.check:
        assert old is not None, "nothing recorded yet"
        if text != old_text:
            for key in ("options_snapshot", "ui_cases", "editor_cases", "classic_cases"):
                if data[key] != old[key]:
                    bad = [k for k, (x, y) in enumerate(zip(data[key], old[key])) if x != y] if key != "options_snapshot" else []
                    print(f"DIFFERENT: {key} {bad[:10]}")
            sys.exit(1)
        print("identical to", os.path.relpath(OUT, ROOT))
        return
    if old is not None and not a.force:
        sys.exit("baseline_redesign.json exists. It must come from the baseline commit; use --check, or --force there.")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(text)
    print("wrote", os.path.relpath(OUT, ROOT), f"({len(text):,} bytes)")


if __name__ == "__main__":
    main()
