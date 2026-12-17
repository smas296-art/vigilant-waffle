"""Seeded random parity: the editor's preview must equal the node's queued prompt for editor states nobody wrote by hand.

test_parity_ui.py checks 60 hand-planned setups, each aimed at a rule. This file adds breadth: every case is drawn from one
seed (mode, shot count, length, every dropdown, the cast card, the group and the extras, lines, on-screen text, look, chips,
size, references, frame anchors, task picks, cut proportions, which fields stay the user's), so a run covers combinations no one thought to plan. The same seed always gives the same cases.

    python tests/browser/test_parity_fuzz.py                 200 cases from seed 1 (what CI runs on every push)
    python tests/browser/test_parity_fuzz.py --n 2000 --seed 99
    H3_FUZZ_N=1000 H3_FUZZ_SEED=random python tests/browser/test_parity_fuzz.py

On a mismatch the case's saved state is written to tests/browser/fuzz_failures/<seed>-<case>.json with both texts, so it can
be turned into a fixed test; the run then goes on and fails at the end with every mismatch listed.
Needs Playwright:  pip install playwright && playwright install chromium"""
import argparse
import difflib
import importlib
import json
import os
import random
import sys

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from serve import serve  # noqa: E402
from _load import load_core, load_package, PKG  # noqa: E402
from test_embed import open_embedded, wait_msg  # noqa: E402

core = load_core()
load_package()
UI = importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI
OUT = os.path.join(HERE, "fuzz_failures")

# what a person might type: plain lines, quotes, and text that must never be read as a pattern
TEXTS = ["Over here", '"Wait for me"', "Look, a light!", "Hello there.", "It costs $& and $1, {line} or {lang}", "Okay.",
         "¿Dónde estás?", "NO ENTRY {line}", "50% off $$ “today”", ""]
LANGS = ["English", "English", "Japanese", "Spanish", "$'"]
WHOS = ["1", "2", "3", "1,2", "2,3", "1,3", "1,2,3", ""]
MPS = ["0.3", "0.4", "0.98", "1", "2", "20", " 4e-1\n", "abc"]
LENS = [124, 243, 362, 481]


def case_js(seed):
    """One random editor state, drawn in the page from a seeded generator (Math.random is replaced for the shuffle too)."""
    return f"""(()=>{{
      let a={seed}>>>0;const R=()=>{{a=(a+0x6D2B79F5)>>>0;let t=a;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296}};
      const pick=xs=>xs[Math.floor(R()*xs.length)],coin=p=>R()<p,real=Math.random;Math.random=R;
      try{{
      setGraph(null);
      ui.mode=pick(MODES)[0];ui.shots=1+Math.floor(R()*5);
      if(coin(.3)){{ui.lenMode='custom';const n=60+Math.floor(R()*500);$('customLen').value=n;ui.len=snapLen(n)}}
      else{{ui.lenMode='preset';ui.len=pick({json.dumps(LENS)})}}
      fixCuts();
      /* every dropdown, as Batch draws it; then some fields are emptied again (a person leaves things unset) */
      locks=new Set([...document.querySelectorAll('#panels select[data-shuf]')].map(s=>s.id));shuffleCore();locks=new Set();paintLocks();
      for(const s of document.querySelectorAll('#panels select[data-shuf]'))if(!/_identity$/.test(s.id)&&coin(.15)&&[...s.options].some(o=>o.value===''))s.value='';
      for(let j=1;j<=3;j++){{if(coin(.25)){{$('subj'+j+'_identity').value=''}}filterSubj(j)}}
      /* who is in each shot, positions, targets, voices, sources */
      for(let j=1;j<=3;j++){{$('subj'+j+'_position').value=pick(POSITIONS);$('subj'+j+'_voice').value=pick(cfg.voices);
        for(let i=1;i<=5;i++){{$('s'+i+'_subj'+j+'_here').checked=coin(.75);$('s'+i+'_subj'+j+'_target').value=pick(TARGETS);
          if(coin(.2))$('s'+i+'_subj'+j+'_action').value=''}}}}
      /* conversations */
      for(let i=1;i<=5;i++)for(let k=1;k<=MAX_LINES;k++){{const on=k===1?coin(.6):coin(.3);
        $(`s${{i}}_l${{k}}_who`).value=on?pick({json.dumps(WHOS)}):'';$(`s${{i}}_l${{k}}_text`).value=on?pick({json.dumps(TEXTS)}):'';
        $(`s${{i}}_l${{k}}_verb`).value=pick(Object.keys(VERBS));$(`s${{i}}_l${{k}}_lang`).value=pick({json.dumps(LANGS)});
        $(`s${{i}}_l${{k}}_off`).checked=coin(.15)}}
      /* "(as in the picture)" now and then, mostly where there is a picture */
      const AP='(as in the picture)',pic=!!FRAME_PICS[ui.mode];
      for(let i=1;i<=5;i++)for(const k of['style','composition','setting','time_of_day','atmosphere','lighting']){{const e=$(`s${{i}}_${{k}}`);
        if(e&&[...e.options].some(o=>o.value===AP)&&coin(pic?.35:.05))e.value=AP}}
      /* on-screen text and the extra box */
      for(let i=1;i<=5;i++){{const on=coin(.25),SF=[...$(`s${{i}}_ost_on`).options].map(o=>o.value);
        $(`s${{i}}_ost`).value=on?pick({json.dumps(TEXTS[:-1])}):'';$(`s${{i}}_ost_on`).value=pick(SF)}}
      $('s1_extra').value=coin(.2)?'A voice says "hello" to nobody':'';
      /* size */
      $('shape').value=pick({json.dumps(core.SHAPES)});$('tier').value=pick(['native','native','draft','mp']);$('draft').value=pick(['0.3','0.4']);
      $('mp').value=$('tier').value==='mp'?pick({json.dumps(MPS)}):'';$('refsize').value=pick(['match','max']);
      $('cw').value=pick([1024,1350,640,1920]);$('ch').value=pick([1024,770,480,1080]);
      $('emb').value=pick(['','film_grain']);
      /* references, in full reference mode */
      if(ui.mode==='ref2va'){{setRefCount('pics',Math.floor(R()*6));setRefCount('videos',Math.floor(R()*4));setRefCount('audios',Math.floor(R()*4));
        for(let n=1;n<=refCount('pics');n++)$('pic'+n+'_role').value=pick(PIC_ROLES);
        for(let n=1;n<=refCount('videos');n++)$('video'+n+'_soundtrack').value=pick(SOUNDTRACK);
        for(let n=1;n<=refCount('audios');n++)$('audio'+n+'_role').value=pick(AUD);
        for(let j=1;j<=3;j++)$('subj'+j+'_source').value=pick(SRC.concat(['(none)']))}}
      /* fields without dice, which the shuffle above never sets: the rest of the cast card, the group, the extras, frame
         anchors, an audio file as a voice, the task picks. setv adds an option the list lacks (a pack's, or the user's own):
         "a-list actor" and "the-man" begin like an article and are none (art2) */
      const setv=(id,x)=>{{const e=$(id);if(!e)return;if(e.tagName==='SELECT'&&![...e.options].some(o=>o.value===x)){{const o=document.createElement('option');o.value=x;o.textContent=x;e.append(o)}}e.value=x}};
      const any=id=>{{const e=$(id);if(e&&e.options&&e.options.length)e.value=pick([...e.options].map(o=>o.value))}};
      for(let j=1;j<=3;j++){{setv('subj'+j+'_proportions',pick(['','','very long legs and a short torso','a barrel chest and thin legs']));
        any('subj'+j+'_accent');any('subj'+j+'_retention');
        if(coin(.15))setv('subj'+j+'_identity',pick(['human · a-list actor','human · the-man','human · A-lister']))}}
      any('relation');any('formation');any('extras_who');any('extras_doing');$('extras_pic').checked=coin(.3);
      for(let i=1;i<=5;i++){{any('s'+i+'_anchor');any('s'+i+'_amp');any('s'+i+'_speed')}}
      for(let n=1;n<=3;n++){{any('audio'+n+'_voice_of');any('video'+n+'_role')}}
      $('task_auto').checked=coin(.7);any('task_1');if($('task_2'))any('task_2');
      $('silent').checked=coin(.1);$('nomus').checked=coin(.15);
      /* flexible shots: further actions in order, what has changed about someone since an earlier shot, a transition into a
         shot, and the user's own words in a list (one of them a negative, which both sides must report) */
      typed=new Map();
      const live=e=>optsOf(e).filter(o=>!o.disabled&&!(o.parentElement.tagName==='OPTGROUP'&&o.parentElement.disabled)&&!o.dataset.x).map(o=>o.value),
        mine=(id,x)=>{{typed.set(id,x);ownOpt($(id),x);$(id).value=x}},OWN=['pours tea into two small glasses','walks without a coat','looks at the other subject again','a-frame cabin'];
      for(let i=1;i<=5;i++){{if(i>1)$('s'+i+'_trans').value=pick(TRANS);
        for(let j=1;j<=3;j++){{for(const k of['action2','action3']){{const e=$('s'+i+'_subj'+j+'_'+k);e.value=coin(.3)?pick(live(e)):''}}
          if(i>1)for(const k of NOW_FIELDS){{const e=$('s'+i+'_subj'+j+'_now_'+k);e.value=coin(.25)?pick(live(e)):live(e)[0]}}
          if(coin(.12))mine('s'+i+'_subj'+j+'_'+pick(['action','action2','action3']),pick(OWN))}}
        if(coin(.1))mine('s'+i+'_setting',pick(OWN));
        /* what the shot is of: nobody, someone (in the shot or not), or typed words; how each line is said */
        {{const e=$('s'+i+'_of');if(coin(.15))mine('s'+i+'_of','steam rising from the cup');else e.value=coin(.5)?'':pick(['Subject 1','Subject 2','Subject 3'])}}
        for(let k=1;k<=MAX_LINES;k++)$(`s${{i}}_l${{k}}_tone`).value=coin(.4)?pick(TONES.concat(['without hurry'])):''}}
      /* beats: on some shots the list is on, with rows of every kind in any order, joined any way, some of them empty or
         pointing at someone who is not there; on others rows are filled but the list is off (they must then add nothing) */
      {{const PH=live($('s1_subj1_action')).filter(Boolean).map(x=>x.split(' \u00b7 ').pop()).concat(OWN);
        for(let i=1;i<=5;i++){{$('s'+i+'_beats').checked=coin(.35);
          for(let k=1;k<=MAX_BEATS;k++){{const kind=coin(.55)?pick(BEAT_KINDS):'',P='s'+i+'_b'+k+'_';
            $(P+'kind').value=kind;$(P+'who').value=pick(['','1','2','3','1','2']);$(P+'join').value=pick(['','','then','while']);$(P+'toward').value=pick(TARGETS);
            $(P+'what').value=kind==='action'?pick(PH):kind==='line'?pick(['1','2','3','4','x','']):kind==='sound'?pick(['a door slams behind them','A bell rings twice.','a room without echo','']):pick(['left','right','','up'])}}}}}}
      for(let j=1;j<=3;j++)if(coin(.1))mine('subj'+j+'_attire',pick(['in a green hoodie','without shoes']));
      paintSegs();fixCuts();
      /* cut proportions: even, or hand-set (sometimes out of order, which both sides must sort the same way) */
      if(coin(.5))for(let i=2;i<=5;i++)$(`s${{i}}_cutp`).value=(R()*0.9998+0.0001).toFixed(4);
      /* the look and the chips take over what is not the user's */
      own=new Set(govIds().filter(()=>coin(.5)));
      $('look').value=pick(['',...Object.keys(cfg.looks||{{}})]);$('lookDice').checked=coin(.7);
      $('mount').value=pick(['',...Object.keys(MOUNTS)]);$('coverage').value=pick(['',...Object.keys(COVERAGES)]);$('tempo').value=pick(Object.keys(TEMPOS));
      applyPresets(true);paintSegs();showShot();render();
      }}finally{{Math.random=real}}
    }})()"""


def node_text(state):
    return UI().run(json.dumps(state), 0, core.PICK_MODES[0], core.CHECKS[0])


def run(n, seed, quiet=False):
    rng = random.Random(seed)
    fails, modes = [], {}
    with serve() as base, sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1340, "height": 920})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
        for t in range(n):
            case_seed = rng.randrange(1, 2 ** 31)
            fr.evaluate(case_js(case_seed))
            preview, wh, frames = fr.evaluate("[last.plain,last.wh,last.frames]")
            frame.locator("#bSave").click()
            state = wait_msg(page, "h3pb:save", t + 1)["state"]
            modes[state["ui"]["mode"]] = modes.get(state["ui"]["mode"], 0) + 1
            try:
                out = node_text(state)
            except ValueError as e:  # the node refuses what the editor previews: a mismatch too
                out = (f"(node raised: {e})", None, None, None, None, None, "")
            problems = []
            if out[0] != preview:
                problems.append("prompt")
            if out[4] is not None and [out[4], out[5]] != wh:
                problems.append(f"size {out[4]}x{out[5]} != {wh[0]}x{wh[1]}")
            if out[1] is not None and out[1] != frames:
                problems.append(f"length {out[1]} != {frames}")
            if problems:
                os.makedirs(OUT, exist_ok=True)
                path = os.path.join(OUT, f"{seed}-{t}.json")
                with open(path, "w", encoding="utf-8") as f:
                    json.dump({"run_seed": seed, "case": t, "case_seed": case_seed, "problems": problems, "state": state,
                               "editor": preview, "node": out[0]}, f, ensure_ascii=False, indent=1)
                fails.append((t, case_seed, problems, path))
                if not quiet:
                    print(f"MISMATCH case {t} (case seed {case_seed}): {', '.join(problems)} -> {path}")
                    print("\n".join(difflib.unified_diff(preview.splitlines(), out[0].splitlines(), "editor", "node", lineterm="", n=1)))
        browser.close()
    assert not errors, errors
    print(f"{n} random cases from seed {seed} ({', '.join(f'{m} {k}' for m, k in sorted(modes.items()))}): {n - len(fails)} match")
    return fails


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    env_seed = os.environ.get("H3_FUZZ_SEED", "1")
    ap.add_argument("--n", type=int, default=int(os.environ.get("H3_FUZZ_N", "200")))
    ap.add_argument("--seed", default=env_seed, help='a number, or "random"')
    a = ap.parse_args()
    seed = random.randrange(1, 10 ** 6) if a.seed == "random" else int(a.seed)
    print("seed", seed)
    fails = run(a.n, seed)
    if fails:
        print(f"\n{len(fails)} of {a.n} cases differ. Re-run one with: python tests/browser/test_parity_fuzz.py --seed {seed} --n {fails[-1][0] + 1}")
        sys.exit(1)
    print("\n1 tests passed")
