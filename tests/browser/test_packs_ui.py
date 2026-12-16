"""Option packs in the editor (docs/superpowers/specs/2026-12-16-option-packs-design.md): lists fetched when needed, long lists
kept in memory, the search picker and its worker, and the node drawing what the editor shows.
Needs Playwright:  python tests/browser/test_packs_ui.py [test names]"""
import importlib
import json
import os
import sys

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from serve import serve  # noqa: E402
from _load import load_core, load_package, PKG  # noqa: E402
from test_embed import wait_msg  # noqa: E402

core = load_core()
load_package()
UI = importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI
P = core.packs_mod
INDEX = P.index()
SEP = core.SEP
LIB = core.cfg_for(["library"])
GEN = core.cfg_for(["general", "bodies"])  # what a new node draws from
N_SETTING = len(GEN["fields"]["setting"]) + 1  # manual plain backdrop
WITH_LIB = {"v": 1, "vals": {}, "packs": ["library"]}  # a node with only the niche library on


def node(state, seed=0, pick=0):
    return UI().run(json.dumps(state), seed, core.PICK_MODES[pick], core.CHECKS[0])


def st(vals, vary=(), shots=1, mode="t2va", **extra):
    s = {"v": 1, "wording": 2, "ui": {"mode": mode, "len": 243, "lenMode": "preset", "shots": shots}, "vals": vals, "vary": list(vary)}
    s.update(extra)
    return s


def open_packs(page, base, state, index=INDEX, delay=0):
    """The embedded editor with the packs index, the harness answering its list requests from docs/options/."""
    page.goto(base + "/tests/browser/harness_embed.html")
    page.evaluate("d=>{window.packStore={delay:d}}", delay)
    page.evaluate("openBuilder()")
    wait_msg(page, "h3pb:ready")
    page.evaluate(f"sendInit({json.dumps({'state': state, 'embeddings': [], 'packs': index})})")
    page.frame_locator("#f").locator("#bSave").wait_for(state="visible")
    fr = next(f for f in page.frames if "builder.html" in f.url)
    fr.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    return fr


def saved(page, fr):
    fr.evaluate("saveToNode()")
    wait_msg(page, "h3pb:save")
    return page.evaluate("msgs.filter(m=>m.type==='h3pb:save').pop().state")


def picker_rows(fr):
    return fr.evaluate("[...document.querySelectorAll('#pickL .pr:not(.ph) span')].map(e=>e.textContent)")


def open_picker(fr, id):
    fr.evaluate(f"$('{id}').dispatchEvent(new MouseEvent('mousedown',{{bubbles:true,button:0}}))")
    fr.wait_for_function("PKR&&PKR.os&&!$('pick').hidden")


# ---------- nothing is fetched until it is needed ----------
def test_a_new_node_opens_without_fetching_a_list(page, base):
    fr = open_packs(page, base, {})
    assert page.evaluate("catReqs") == []
    assert fr.evaluate("[...packsOn]") == ["general", "bodies"]  # a new node has the general and bodies packs on, the library off
    assert fr.evaluate("$('s1_setting').options.length") == 2 + len(core.cfg()["fields"]["setting"])  # picture, plain backdrop and core
    st_ = saved(page, fr)
    assert st_["packs"] == ["general", "bodies"]


def test_opening_a_field_fetches_its_list_only(page, base):
    fr = open_packs(page, base, {})
    open_picker(fr, "s1_setting")
    assert page.evaluate("catReqs") == ["general/fields.setting"]
    assert fr.evaluate("PKR.os.length") == N_SETTING
    assert fr.evaluate("$('s1_setting')._lazy")
    assert fr.evaluate("$('s1_setting').options.length") <= 3  # the list stays in memory, not in the page
    assert fr.evaluate("$('s2_setting')._lazy")  # every field of the same list has it now
    open_picker(fr, "s1_lighting")
    assert page.evaluate("catReqs") == ["general/fields.setting", "general/fields.lighting"]


def test_cached_picker_reopens_and_accepts_a_selection(page, base):
    fr = open_packs(page, base, WITH_LIB)
    fr.click("#tabs [data-t=shots]")
    fr.click("#s1_setting")
    fr.wait_for_function("PKR && PKR.os && PKR.os.length")
    fr.press("#pickQ", "Escape")
    fr.click("#s1_setting")
    fr.fill("#pickQ", "space st")
    fr.wait_for_function("PKR && PKR.hits && PKR.q === 'space st'")
    fr.click("#pickAct")
    assert fr.evaluate("v('s1_setting')") == "on a space station"
    assert page.evaluate("catReqs") == ["library/fields.setting"]


def test_search_runs_in_the_worker_and_picks(page, base):
    fr = open_packs(page, base, WITH_LIB)
    assert fr.evaluate("SW!==null")
    open_picker(fr, "s1_setting")
    fr.fill("#pickQ", "space st")
    fr.wait_for_function("PKR.hits&&PKR.q==='space st'")
    assert picker_rows(fr)[0] == "on a space station", picker_rows(fr)
    assert fr.evaluate("swSent.size") >= 1  # the list went to the worker once
    fr.press("#pickQ", "Enter")
    assert fr.evaluate("$('pick').hidden")
    assert fr.evaluate("v('s1_setting')") == "on a space station"
    assert "on a space station" in fr.evaluate("last.plain")


def test_search_finds_tags_and_ranks_starts_first(page, base):
    fr = open_packs(page, base, WITH_LIB)
    open_picker(fr, "s1_lighting")
    fr.fill("#pickQ", "neon")
    fr.wait_for_function("PKR.hits&&PKR.q==='neon'")
    rows = picker_rows(fr)
    assert rows[0] == "lit by neon signs" or "neon" in rows[0], rows  # a word that starts with it
    assert "with a pink and purple neon glow" in rows
    fr.fill("#pickQ", "cyberpunk")  # no option says it: nothing, and no error
    fr.wait_for_function("PKR.hits&&PKR.q==='cyberpunk'")
    assert picker_rows(fr) == []
    fr.fill("#pickQ", "")
    fr.wait_for_function("PKR.hits===null")
    assert fr.evaluate("PKR.view.length") == len(LIB["fields"]["lighting"])


def test_keyboard_opens_moves_and_closes(page, base):
    fr = open_packs(page, base, WITH_LIB)
    fr.evaluate("setTab('shots')")
    fr.focus("#s1_weather")
    page.keyboard.press("h")  # typing on the field opens the picker with what was typed
    fr.wait_for_function("PKR&&PKR.os&&PKR.hits")
    assert fr.evaluate("$('pickQ').value") == "h"
    fr.fill("#pickQ", "hail")
    fr.wait_for_function("PKR.q==='hail'&&PKR.hits")
    page.keyboard.press("Enter")
    assert fr.evaluate("v('s1_weather')") == "in hail"
    assert not fr.evaluate("$('s1_weather')._lazy")  # 26 places: short enough to stay the browser's own list
    open_picker(fr, "s1_setting")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Escape")  # closes the picker, not the editor
    assert fr.evaluate("$('pick').hidden") and fr.evaluate("v('s1_setting')") == "against a plain backdrop"
    assert not any(m.get("type") == "h3pb:cancel" for m in page.evaluate("msgs"))


def test_only_rows_on_screen_are_drawn(page, base):
    fr = open_packs(page, base, WITH_LIB)
    open_picker(fr, "s1_subj1_action")
    total = fr.evaluate("PKR.view.length")
    drawn = fr.evaluate("document.querySelectorAll('#pickL .pr').length")
    assert total > 60 and drawn < 30, (total, drawn)
    # On open the picker scrolls to the current action, which is now in Stillness.
    assert fr.evaluate("$('pickAct').textContent") == "faces the camera"
    assert fr.evaluate("PKR.view.filter(r=>r.h==='stillness').length") == 1
    fr.evaluate("$('pickL').scrollTop=0;drawRows()")
    assert "LOCOMOTION" in fr.evaluate("$('pickL').innerText").upper()  # group headings with no query
    fr.evaluate("$('pickL').scrollTop=99999;drawRows()")
    assert fr.evaluate("document.querySelectorAll('#pickL .pr').length") < 30
    assert fr.evaluate("[...document.querySelectorAll('#pickL .pr span')].pop().textContent") == LIB["subjects"]["action"]["emotive"][-1]


def test_cast_chips_offer_more_and_keep_types(page, base):
    fr = open_packs(page, base, WITH_LIB)
    fr.evaluate("addPerson()")
    j = fr.evaluate("ui.person")
    chips = fr.evaluate(f"[...$('ch_subj{j}_identity').querySelectorAll('button')].map(b=>b.textContent)")
    assert chips[-1] == "More…", chips  # the library adds to this list: one click away
    fr.evaluate(f"[...$('ch_subj{j}_identity').querySelectorAll('button')].pop().click()")
    fr.wait_for_function("PKR&&PKR.os")
    n = fr.evaluate(f"$('ch_subj{j}_identity').querySelectorAll('button').length")
    assert n <= 14, n  # a long list shows a few chips, then More…
    fr.fill("#pickQ", "astronaut")
    fr.wait_for_function("PKR.q==='astronaut'&&PKR.hits")
    page.keyboard.press("Enter")
    assert fr.evaluate(f"v('subj{j}_identity')") == "human" + SEP + "astronaut"
    # attire keeps to the type: a fox's coat is not offered to the astronaut
    open_picker(fr, f"subj{j}_attire")
    assert all(not r.startswith("with a red collar") for r in picker_rows(fr))
    assert fr.evaluate("PKR.os.every(o=>!o.value||o.value.startsWith('human · '))")


# ---------- old nodes, saved values, the switch ----------
def test_a_node_saved_before_packs_keeps_the_built_in_options(page, base):
    old = st({"s1_setting": "in a cozy cafe"}, vary=["s1_setting"])
    fr = open_packs(page, base, old)
    assert fr.evaluate("[...packsOn]") == []
    assert page.evaluate("catReqs") == []
    assert not fr.evaluate("pickerWanted($('s1_setting'))")  # its own list, the browser's dropdown, as before
    assert fr.evaluate("$('s1_setting').options.length") == 2 + len(core.cfg()["fields"]["setting"])
    assert "saved before option packs" in fr.evaluate("$('packsNote').textContent")
    s = saved(page, fr)
    assert s["packs"] == []
    for seed in range(10):
        assert node(s, seed) == node(old, seed)  # its seeds draw what they drew


def test_a_saved_library_value_is_not_flagged(page, base):
    s = st({"s1_setting": "on a space station", "s1_lighting": "lit by bioluminescent light"}, packs=["library"])
    fr = open_packs(page, base, s)
    assert sorted(page.evaluate("catReqs")) == ["library/fields.lighting", "library/fields.setting"]  # fetched before it opened
    assert not fr.evaluate("[...$('s1_setting').options].some(o=>o.textContent.includes('not in config'))")
    assert not fr.evaluate("last.W.some(w=>w[1].includes('prompt_options.json'))")
    assert fr.evaluate("last.plain") == node(s)[0]


def test_switching_the_library_off_and_on(page, base):
    fr = open_packs(page, base, st({"s1_setting": "on a space station"}, packs=["library"]))
    fr.evaluate("setTab('opts')")
    fr.evaluate("$('pack_library').click()")
    fr.wait_for_function("!packsOn.has('library')")
    assert "(not in config)" in fr.evaluate("$('s1_setting').selectedOptions[0].textContent")
    assert saved(page, fr)["packs"] == []
    fr = open_packs(page, base, st({"s1_setting": "on a space station"}, packs=[]))
    assert "(not in config)" in fr.evaluate("$('s1_setting').selectedOptions[0].textContent")
    fr.evaluate("setTab('opts')")
    fr.evaluate("$('pack_library').click()")
    fr.wait_for_function("packsOn.has('library')&&!stale.has('s1_setting')")
    assert fr.evaluate("v('s1_setting')") == "on a space station"


def test_an_uninstalled_pack_stays_in_the_saved_state(page, base):
    fr = open_packs(page, base, st({"s1_setting": "in a cozy cafe"}, packs=["library", "space-pack"]))
    assert saved(page, fr)["packs"] == ["library", "space-pack"]


# ---------- the editor and the node draw from the same lists ----------
def test_combination_count_matches_the_node(page, base):
    s = st({"subj1_identity": "human" + SEP + "woman", "s1_setting": "in a cozy cafe", "s1_subj1_here": True},
           vary=["s1_setting", "s1_lighting", "subj1_attire", "s1_subj1_action", "subj1_hair"], packs=["library"])
    fr = open_packs(page, base, s)
    total = fr.evaluate("comboSpace().total.toString()")
    info = node(s, 0, 1)[3].splitlines()[0]
    assert info.startswith(f"combination 1 of {int(total):,}"), (info, total)


def test_stepping_through_matches_the_node_word_for_word(page, base):
    """With the library on, the editor's combination i is the node's step-through seed i, and a random run's picks give
    the node's prompt for them: both sides draw from the same merged lists, in the same order."""
    s = st({"subj1_identity": "human" + SEP + "woman", "subj2_identity": "animal" + SEP + "red fox", "s1_setting": "in a cozy cafe",
            "s1_subj1_here": True, "s1_subj2_here": True, "snd_ambient": "steady rain"},
           vary=["s1_setting", "s1_lighting", "subj1_attire", "subj2_attire", "s1_subj1_action", "subj1_hair", "subj1_identity",
                 "snd_ambient", "mus_instrumentation"], packs=["library"])
    fr = open_packs(page, base, s)
    n = int(fr.evaluate("comboSpace().total.toString()"))
    assert node(s, 0, 1)[3].splitlines()[0].startswith(f"combination 1 of {n:,}")
    for i in sorted({0, 1, 2, 7, 99, n - 1, n // 2, n // 3, (n * 5) // 7, 123456789 % n}):
        plain = fr.evaluate("i=>{comboSpace().decode(BigInt(i));return composePlaced().plain}", str(i))
        assert plain == node(s, i, 1)[0], i
        fr.evaluate("st=>{restoring=true;setState({ui:st.ui,vals:st.vals,locks:st.vary,own:st.own},true);restoring=false}", s)
    lib_only = set(LIB["fields"]["setting"]) - set(core.cfg()["fields"]["setting"])
    seen = set()
    for _ in range(25):
        plain, drawn = fr.evaluate("(()=>{shuffleCore();const r=composePlaced();return[r.plain,stateForSave()]})()")
        assert plain == node(dict(drawn, vary=[]))[0], drawn["vals"]
        seen.add(drawn["vals"]["s1_setting"])
    assert seen & lib_only, seen  # the preview draws from the library too


def test_general_and_library_together_match_the_node(page, base):
    """A new node (the general pack) with the library turned on too: the preview and the node's random picks agree."""
    s = st({"subj1_identity": "human" + SEP + "woman", "s1_setting": "in a cozy cafe", "s1_subj1_here": True},
           vary=["s1_setting", "s1_lighting", "s1_weather", "s1_time_of_day", "subj1_attire", "subj1_age", "s1_subj1_action",
                 "snd_ambient", "mus_instrumentation", "s1_composition"], packs=["general", "library"])
    fr = open_packs(page, base, s)
    n = int(fr.evaluate("comboSpace().total.toString()"))
    for i in sorted({0, 1, 99, n - 1, n // 2, (n * 5) // 7}):
        plain = fr.evaluate("i=>{comboSpace().decode(BigInt(i));return composePlaced().plain}", str(i))
        assert plain == node(s, i, 1)[0], i
        fr.evaluate("st=>{restoring=true;setState({ui:st.ui,vals:st.vals,locks:st.vary,own:st.own},true);restoring=false}", s)
    gen_only = set(GEN["fields"]["setting"]) - set(core.cfg()["fields"]["setting"])
    seen = set()
    for _ in range(25):
        plain, drawn = fr.evaluate("(()=>{shuffleCore();const r=composePlaced();return[r.plain,stateForSave()]})()")
        assert plain == node(dict(drawn, vary=[]))[0], drawn["vals"]
        seen.add(drawn["vals"]["s1_setting"])
    assert seen & gen_only, seen


def test_marking_a_field_fetches_its_list_first(page, base):
    fr = open_packs(page, base, {})
    fr.evaluate("toggleLock('s1_atmosphere')")
    fr.wait_for_function("locks.has('s1_atmosphere')")
    assert page.evaluate("catReqs") == ["general/fields.atmosphere"]
    s = saved(page, fr)
    assert int(fr.evaluate("comboSpace().total.toString()")) == len(GEN["fields"]["atmosphere"])
    assert node(s, 0, 1)[3].splitlines()[0].endswith(f"of {len(GEN['fields']['atmosphere'])}")


def test_preview_and_queued_prompt_agree_with_library_values(page, base):
    s = st({"subj1_identity": "human" + SEP + "astronaut", "subj1_attire": "human" + SEP + "in a space suit",
            "subj1_hair": "a buzz cut", "s1_setting": "on the bridge of a starship", "s1_subj1_action": "interaction" + SEP + "types on a laptop",
            "s1_subj1_here": True, "s1_lighting": "with red emergency lighting", "snd_ambient": "a spaceship engine hum",
            "mus_instrumentation": "synthwave", "s1_composition": "medium close-up"}, packs=["library"])
    fr = open_packs(page, base, s)
    assert fr.evaluate("last.plain") == node(s)[0]
    assert not fr.evaluate("stale.size")


def test_a_list_that_cannot_be_fetched_leaves_the_built_in_options(page, base):
    page.goto(base + "/tests/browser/harness_embed.html")
    page.evaluate("window.packStore={fail:true}")
    page.evaluate("openBuilder()")
    wait_msg(page, "h3pb:ready")
    page.evaluate(f"sendInit({json.dumps({'state': {}, 'embeddings': [], 'packs': INDEX})})")
    fr = None
    for _ in range(100):
        fr = next((f for f in page.frames if "builder.html" in f.url), None)
        if fr:
            break
        page.wait_for_timeout(50)
    fr.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    fr.evaluate("$('s1_setting').dispatchEvent(new MouseEvent('mousedown',{bubbles:true,button:0}))")
    fr.wait_for_function("PKR&&PKR.os")
    assert fr.evaluate("PKR.os.length") == 1 + len(core.cfg()["fields"]["setting"])
    assert "Couldn't load" in fr.evaluate("$('toast').textContent")


# ---------- the stand-alone page ----------
def test_standalone_fetches_from_docs_options(page, base):
    page.goto(base + "/docs/index.html")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    assert page.evaluate("[...packsOn]") == ["general", "bodies"]
    open_picker(page, "s1_style")
    assert page.evaluate("PKR.os.length") == len(GEN["fields"]["style"])
    page.goto(base + "/docs/index.html?packs=")
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    assert page.evaluate("[...packsOn]") == []
    page.goto(base + "/docs/index.html?packs=library,general")  # the library is off for a new node, but asked for here
    page.wait_for_function("typeof last!=='undefined' && last.plain.length>0")
    assert page.evaluate("[...packsOn]") == ["general", "library"]


def test_everything_loaded_stays_light(page, base):
    """With every list of both packs in, the page holds a few hundred options, not every list times every field."""
    fr = open_packs(page, base, {"v": 1, "vals": {}, "packs": ["general", "library"]})
    fr.evaluate("needCats(allCats())")
    fr.wait_for_function("allCats().every(c=>!catPending(c))")
    in_memory = fr.evaluate("[...document.querySelectorAll('#panels select')].reduce((a,s)=>a+(s._L?s._L.length:0),0)")
    in_page = fr.evaluate("document.querySelectorAll('#panels option').length")
    assert in_memory > 5000 and in_page < in_memory / 2, (in_memory, in_page)
    lazy = fr.evaluate("[...document.querySelectorAll('#panels select')].filter(s=>s._lazy).map(s=>s.options.length)")
    assert len(lazy) > 40 and max(lazy) <= 2, lazy  # a long list keeps only its picked option (and its first) in the page
    ms = fr.evaluate("(()=>{const t=performance.now();for(let k=0;k<20;k++)render();return (performance.now()-t)/20})()")
    assert ms < 60, ms


def test_reworded_option_shows_its_new_words(page, base):
    """An earlier wording in a saved state is shown, saved and run under the option's current words."""
    idx = json.loads(json.dumps(INDEX))
    idx["aliases"] = {"fields.setting": {"": {"in a foggy forest": "in a misty forest"}},
                      "subjects.identity": {"human": {"old fisherman": "elderly fisherman"}}}
    s = st({"s1_setting": "in a foggy forest", "subj1_identity": "human" + SEP + "old fisherman"}, packs=["library"])
    fr = open_packs(page, base, s, index=idx)
    assert fr.evaluate("v('s1_setting')") == "in a misty forest" and not fr.evaluate("stale.size")
    assert fr.evaluate("v('subj1_identity')") == "human" + SEP + "elderly fisherman"
    out = saved(page, fr)
    assert out["vals"]["s1_setting"] == "in a misty forest"


if __name__ == "__main__":
    n, errors, only = 0, [], sys.argv[1:]
    with serve() as base, sync_playwright() as p:
        browser = p.chromium.launch()
        for name, fn in list(globals().items()):
            if name.startswith("test_") and callable(fn) and (not only or any(a in name for a in only)):
                page = browser.new_page(viewport={"width": 1340, "height": 920})
                page.on("pageerror", lambda e: errors.append(str(e)))
                fn(page, base)
                page.close()
                n += 1
                print("ok ", name)
        browser.close()
    assert not errors, errors
    print(f"\n{n} tests passed")
