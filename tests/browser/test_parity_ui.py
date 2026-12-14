"""The embedded builder's preview and the queued prompt from H3PromptBuilderUI must be identical.
60 random setups across all modes. Needs Playwright:  python tests/browser/test_parity_ui.py"""
import difflib
import importlib
import json
import os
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
load_package()
UI = importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI
ASPECTS = list(core.ASPECTS)
LINES = ["Over here", '"Wait for me"', "Look, a light!", "Hello there."]
ODD = "It costs $& and $1, {line} or {lang}"  # nothing here may be read as a pattern
N = 60


def setup_js(t):
    """Randomise every dropdown (as Batch does), then fix a few fields so each case covers something specific."""
    return f"""(()=>{{
      ui.mode=MODES[{t}%5][0]; ui.shots=1+{t}%3;
      if({t}%4==0){{ui.lenMode='custom';$('customLen').value=150+{t};ui.len=snapLen(150+{t})}}
      else{{ui.lenMode='preset';ui.len=[124,243,362,481][{t}%4]}}
      fixCuts();
      locks=new Set([...document.querySelectorAll('#panels select[data-shuf]')].map(s=>s.id)); shuffleCore(); locks=new Set(); paintLocks();
      /* conversations: 1 to 3 lines in shot 1 and one in shot 2, with mixed speakers, verbs, languages and voiceovers */
      const WHOS=['1','1,2','2','1,2,3','3','','2,3','1,3'],VB=Object.keys(VERBS),n1=1+{t}%3,
        say=(i,k,who,text)=>{{$(`s${{i}}_l${{k}}_who`).value=who;$(`s${{i}}_l${{k}}_text`).value=text}};
      for(let i=1;i<=3;i++)for(let k=1;k<=MAX_LINES;k++){{say(i,k,'','');$(`s${{i}}_l${{k}}_verb`).value='says';
        $(`s${{i}}_l${{k}}_lang`).value='English';$(`s${{i}}_l${{k}}_off`).checked=false}}
      say(1,1,'1',{json.dumps(ODD if t % 3 == 0 else LINES[t % 4])});
      if({t}%6==3)$('s1_l1_lang').value="$'";
      for(let k=2;k<=n1;k++)say(1,k,WHOS[({t}+3*k)%8],{json.dumps(LINES)}[({t}+k)%4]);
      say(2,1,WHOS[({t}>>1)%8],'Okay.');
      for(let k=1;k<=n1;k++)$(`s1_l${{k}}_verb`).value=VB[({t}+k)%VB.length];
      $('s2_l1_verb').value=VB[({t}>>1)%VB.length];
      if({t}%4==1){{$(`s1_l${{1+({t}>>2)%n1}}_off`).checked=true;$('s2_l1_off').checked={t}%8==1}}
      if({t}%5==0){{$(`s1_l${{n1}}_lang`).value='Japanese';$('s2_l1_lang').value='Japanese'}}
      $('aspect').value={json.dumps(ASPECTS[t % len(ASPECTS)])}; $('cw').value=1350; $('ch').value=770;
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
        $('s1_l1_who').value=['1','2','1,2','3','1,2,3','2,3'][({t}>>1)%6];
      }}
      paintSegs(); fixCuts(); render(); }})()"""


def test_preview_equals_queued_prompt(page, base):
    frame, fr = open_embedded(page, base, {"state": {}, "embeddings": []})
    bad, seen = 0, {}
    for t in range(N):
        fr.evaluate(setup_js(t))
        preview, wh, frames = fr.evaluate("last.plain"), fr.evaluate("last.wh"), fr.evaluate("ui.len")
        frame.locator("#bSave").click()
        state = wait_msg(page, "h3pb:save", t + 1)["state"]
        assert state["vary"] == [], state["vary"]
        assert state["wording"] == 2, state.get("wording")  # the editor's own wording, which the node then uses
        desc = next(x for x in preview.split("\n") if "description: " in x)
        shot1 = desc.split("[Shot 2]")[0]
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
                            ("a voice phrase", bool(re.search(r" with a [a-z, ]+ voice \(S\d\)| in a [a-z, ]+ voice, <d>", desc))),
                            ("a line left out", any("left out" in w or "written without them" in w for w in fr.evaluate("last.W.map(w=>w[1])"))),
                            ("full reference dialogue", bool(re.search(r"<Subject \d> \(S\d\) ", desc)))):
            seen[what] = seen.get(what, 0) + bool(there)
        wired = 200 + t if t % 5 == 2 else None  # the length socket: same value the editor previews
        out = UI().run(json.dumps(state), 0, core.PICK_MODES[0], core.CHECKS[0], length=wired)
        if out[0] != preview or [out[4], out[5]] != wh or out[1] != frames:
            bad += 1
            if bad <= 2:
                print(f"MISMATCH case {t} ({state['ui']['mode']}):")
                print("\n".join(difflib.unified_diff(preview.split("\n"), out[0].split("\n"), "builder", "node", lineterm="", n=0)))
                print("size/len builder", wh, frames, "node", out[4], out[5], out[1])
    print(f"parity: {N - bad}/{N} identical")
    print("covered:", ", ".join(f"{k} {n}" for k, n in seen.items()))
    assert bad == 0
    # the setups really hold conversations: each of these occurs in at least three of the sixty
    assert all(n >= 3 for n in seen.values()), {k: n for k, n in seen.items() if n < 3}


if __name__ == "__main__":
    errors = []
    with serve() as base, sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1340, "height": 920})
        page.on("pageerror", lambda e: errors.append(str(e)))
        test_preview_equals_queued_prompt(page, base)
        browser.close()
    assert not errors, errors
    print("\n1 tests passed")
