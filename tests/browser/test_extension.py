"""js/h3_builder.js inside a stand-in ComfyUI (tests/browser/fake_comfy) that lays files out the way ComfyUI
serves them: /scripts/app.js, /scripts/api.js, /extensions/h3pb/{h3_builder.js,builder.html}.
Needs Playwright:  python tests/browser/test_extension.py"""
import base64
import importlib
import json
import os
import shutil
import sys
import tempfile

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from serve import serve  # noqa: E402
from _load import load_core, load_package, PKG  # noqa: E402

core = load_core()
load_package()
UI = importlib.import_module(PKG + ".h3_ui").H3PromptBuilderUI

SAVED = {"v": 1, "ui": {"mode": "i2va", "len": 243, "lenMode": "preset", "shots": 2},
         "vals": {"s1_weather": "in thick fog"}, "vary": [],
         "summary": "i2va · 10.13s · 2 shot(s) · 0 subject(s)", "preview": "For the target video, at 0.00 seconds…",
         "warnings": 2}


def site():
    root = tempfile.mkdtemp(prefix="fake_comfy_")
    shutil.copytree(os.path.join(HERE, "fake_comfy"), root, dirs_exist_ok=True)
    shutil.copytree(os.path.join(REPO, "js"), os.path.join(root, "extensions", "h3pb"))
    os.makedirs(os.path.join(root, "stub"))
    shutil.copy(os.path.join(REPO, "prompt_options.json"), os.path.join(root, "stub", "config.json"))
    shutil.copytree(os.path.join(REPO, "docs", "options"), os.path.join(root, "stub", "packs"))  # served when window.__packs is set
    with open(os.path.join(root, "stub", "embeddings.json"), "w") as f:
        json.dump(["film_grain"], f)
    return root


def load(page, base):
    page.goto(base + "/index.html")
    page.wait_for_function("window.ready===true")


def builder_frame(page):
    page.wait_for_selector("#h3pb-overlay iframe")
    page.wait_for_function("[...document.querySelectorAll('#h3pb-overlay iframe')].length===1")
    for _ in range(100):
        fr = next((f for f in page.frames if "builder.html" in f.url), None)
        if fr:
            fr.wait_for_function("typeof last!=='undefined' && last.plain.length>0 && !document.getElementById('bSave').hidden")
            return fr
        page.wait_for_timeout(50)
    raise AssertionError("builder iframe never loaded")


def face(page, i=0):
    return page.evaluate(f"document.querySelectorAll('.node')[{i}].querySelector('.h3pb-face').innerText")


def test_hides_state_and_adds_face(page, base):
    load(page, base)
    info = page.evaluate("""(()=>{const n=createNode();const w=n.widget('builder_state');
      const dom=n.widgets.find(x=>x.name==='h3pb_summary');const btn=n.widgets.find(x=>x.type==='button');
      return {hidden:w.hidden, dom:!!dom, domSer:[dom&&dom.serialize, dom&&dom.options.serialize],
              btn:btn&&btn.name, btnSer:[btn&&btn.serialize, btn&&btn.options.serialize], width:n.size[0]}})()""")
    assert info["hidden"] is True, info
    assert info["dom"] and info["domSer"] == [False, False], info
    assert info["btn"] == "Edit prompt…" and info["btnSer"] == [False, False], info
    assert info["width"] >= 340, info
    # other node types are left alone
    assert page.evaluate("(()=>{const n=createNode(OtherNode);return n.widgets.length})()") == 4


def test_edit_save_round_trip(page, base):
    load(page, base)
    page.evaluate("window.n=createNode(); n.widgets.find(x=>x.type==='button').callback()")
    fr = builder_frame(page)
    fr.evaluate("document.getElementById('s1_weather').value='in heavy rain';render()")
    fr.click("#bSave")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    st = json.loads(page.evaluate("n.widget('builder_state').value"))
    assert st["v"] == 1 and st["vals"]["s1_weather"] == "in heavy rain", st["vals"].get("s1_weather")
    assert page.evaluate("n.dirty") >= 1
    assert st["summary"].startswith("t2va · ") and face(page).startswith("Text only · "), (st["summary"], face(page))


def test_reopen_restores_summary_and_editor(page, base):
    load(page, base)
    page.evaluate(f"window.n=createNode(); n.configure({{widgets_values:[{json.dumps(json.dumps(SAVED))},7,'x','warn']}})")
    text = face(page)
    assert "First frame · 10.13 s · 2 shots · no subjects" in text and "For the target video" in text, text
    page.evaluate("n.widgets.find(x=>x.type==='button').callback()")
    fr = builder_frame(page)
    assert fr.evaluate("document.getElementById('s1_weather').value") == "in thick fog"
    assert fr.evaluate("ui.mode") == "i2va" and fr.evaluate("ui.shots") == 2


def test_face_shows_warning_count(page, base):
    load(page, base)
    page.evaluate(f"window.a=createNode(); a.configure({{widgets_values:[{json.dumps(json.dumps(SAVED))},0,'x','warn']}})")
    assert "2 warnings" in face(page, 0)
    zero = dict(SAVED, warnings=0)
    page.evaluate(f"window.b=createNode(); b.configure({{widgets_values:[{json.dumps(json.dumps(zero))},0,'x','warn']}})")
    assert "warning" not in face(page, 1)
    page.evaluate("window.c=createNode()")
    assert "Open the editor to set things up" in face(page, 2)


def test_two_nodes_save_to_their_own_widget(page, base):
    load(page, base)
    page.evaluate(f"window.a=createNode(); a.configure({{widgets_values:[{json.dumps(json.dumps(SAVED))},0,'x','warn']}}); window.b=createNode()")
    before = page.evaluate("a.widget('builder_state').value")
    page.evaluate("b.widgets.find(x=>x.type==='button').callback()")
    fr = builder_frame(page)
    fr.click("#bSave")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    assert page.evaluate("a.widget('builder_state').value") == before
    assert json.loads(page.evaluate("b.widget('builder_state').value"))["v"] == 1


def test_option_packs_reach_the_editor_through_the_extension(page, base):
    """The extension sends the packs index with the init, and fetches a list for the editor when it asks (h3pb:cat)."""
    load(page, base)
    page.evaluate("window.__packs=true; window.n=createNode(); n.widgets.find(x=>x.type==='button').callback()")
    fr = builder_frame(page)
    assert fr.evaluate("[...packsOn]") == ["general", "bodies"]
    assert not any(c.startswith("/h3pb/pack/") for c in page.evaluate("__api.calls"))  # nothing fetched to open
    fr.evaluate("setTab('shots');$('s1_setting').dispatchEvent(new MouseEvent('mousedown',{bubbles:true,button:0}))")
    fr.wait_for_function("PKR&&PKR.os&&PKR.os.length>100")
    assert "/h3pb/pack/general/fields.setting" in page.evaluate("__api.calls")
    fr.fill("#pickQ", "laundromat")
    fr.wait_for_function("PKR.q==='laundromat'&&PKR.hits&&PKR.hits.length")
    fr.press("#pickQ", "Enter")
    fr.click("#bSave")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    st = json.loads(page.evaluate("n.widget('builder_state').value"))
    assert st["vals"]["s1_setting"] == "in a laundromat" and st["packs"] == ["general", "bodies"], st
    assert "in a laundromat" in UI().run(json.dumps(st), 0, core.PICK_MODES[0], core.CHECKS[0])[0]


def test_an_older_server_without_packs_still_opens(page, base):
    load(page, base)
    page.evaluate("window.n=createNode(); n.widgets.find(x=>x.type==='button').callback()")
    fr = builder_frame(page)
    assert fr.evaluate("PACKS") is None and fr.evaluate("[...packsOn]") == []
    fr.click("#bSave")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    assert "packs" not in json.loads(page.evaluate("n.widget('builder_state').value"))


def test_server_unreachable_falls_back(page, base):
    load(page, base)
    page.evaluate("window.__apiFail=true; window.n=createNode(); n.widgets.find(x=>x.type==='button').callback()")
    fr = builder_frame(page)
    assert fr.evaluate("cfg.max_shots") == 3
    fr.click("#bCancel")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")


def test_backdrop_click_asks_builder_to_close(page, base):
    load(page, base)
    page.evaluate("window.n=createNode(); n.widgets.find(x=>x.type==='button').callback()")
    builder_frame(page)
    page.mouse.click(5, 5)
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    assert page.evaluate("n.widget('builder_state').value") == "{}"


def test_save_marks_workflow_modified(page, base):
    load(page, base)
    page.evaluate("window.n=createNode(); n.widgets.find(x=>x.type==='button').callback()")
    fr = builder_frame(page)
    fr.click("#bSave")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    assert page.evaluate("n.widget('builder_state').setValueCalls") == 1, "should write through the widget's own setValue"
    assert page.evaluate("__app.extensionManager.workflow.activeWorkflow.changeTracker.captured") >= 1


def test_editor_url_busts_cache(page, base):
    load(page, base)
    page.evaluate("window.n=createNode(); n.widgets.find(x=>x.type==='button').callback()")
    src = page.evaluate("document.querySelector('#h3pb-overlay iframe').src")
    assert "embedded=1" in src and "&v=" in src, src


WIRED = "length: the length input"


def test_face_and_editor_show_wired_length(page, base):
    load(page, base)
    page.evaluate(f"window.n=createNode(); n.configure({{widgets_values:[{json.dumps(json.dumps(SAVED))},0,'x','warn']}})")
    assert WIRED not in face(page)
    # LiteGraph: onConnectionsChange(NodeSlotType.INPUT = 1, slot, connected, link, input)
    page.evaluate("n.inputs[0].link=7; n.onConnectionsChange?.(1,0,true,{id:7},n.inputs[0])")
    assert WIRED in face(page)
    page.evaluate("n.widgets.find(x=>x.type==='button').callback()")
    fr = builder_frame(page)
    assert "length input is connected" in fr.evaluate("document.getElementById('lenInfo').textContent")
    page.evaluate("n.inputs[0].link=null; n.onConnectionsChange?.(1,0,false,null,n.inputs[0])")
    assert WIRED not in face(page)


def test_new_sockets_come_after_length(page, base):
    load(page, base)
    assert page.evaluate("createNode().inputs.map(i=>[i.name,i.type])") == [["length", "INT"], ["seconds", "FLOAT"], ["width", "INT"], ["height", "INT"]]


def test_face_and_editor_show_wired_seconds_and_size(page, base):
    load(page, base)
    page.evaluate(f"window.n=createNode(); n.configure({{widgets_values:[{json.dumps(json.dumps(SAVED))},0,'x','warn']}})")
    link = "((name,id)=>{const k=n.inputs.findIndex(i=>i.name===name);n.inputs[k].link=id;n.onConnectionsChange?.(1,k,id!=null,id!=null?{id}:null,n.inputs[k])})"
    assert "input" not in face(page) and "length: this node · size: this node" in face(page), face(page)
    page.evaluate(link + "('seconds',8)")
    assert "length: the seconds input" in face(page) and WIRED not in face(page) and "size: this node" in face(page), face(page)
    page.evaluate(link + "('height',9)")
    assert "length: the seconds input" in face(page) and "size: the height input" in face(page), face(page)
    page.evaluate("n.widgets.find(x=>x.type==='button').callback()")
    fr = builder_frame(page)
    assert "seconds input is connected" in fr.evaluate("$('lenInfo').textContent")
    assert "length input is connected" not in fr.evaluate("$('lenInfo').textContent")
    assert "width/height input is connected" in fr.evaluate("$('sizeInfo').textContent")
    fr.click("#bCancel")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    # the length input wins over seconds, on the face and in the editor
    page.evaluate(link + "('length',7)")
    assert WIRED in face(page) and "seconds input" not in face(page), face(page)
    page.evaluate("n.widgets.find(x=>x.type==='button').callback()")
    fr = builder_frame(page)
    info = fr.evaluate("$('lenInfo').textContent")
    assert "length input is connected" in info and "seconds input is ignored" in info, info
    fr.click("#bCancel")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    for name in ("length", "seconds", "height"):
        page.evaluate(link + f"('{name}',null)")
    assert "input" not in face(page)
    page.evaluate("n.widgets.find(x=>x.type==='button').callback()")
    fr = builder_frame(page)
    assert "connected" not in fr.evaluate("$('lenInfo').textContent+$('sizeInfo').textContent")


# ---------- Task 10: the graph around the node ----------
NEW = {"v": 1, "wording": 2, "ui": {"mode": "t2va", "len": 124, "lenMode": "preset", "shots": 2},
       "vals": {"s1_weather": "in thick fog", "s2_weather": "in heavy rain"}, "vary": []}
UNKNOWN = "its value is only known when the workflow runs, so the preview uses"
READ = "import('/extensions/h3pb/h3_builder.js').then(m=>m.readGraph(n))"


def workflow(page, base, state=NEW):
    """The model workflow (fake_comfy: h3Workflow) with the builder holding `state`; window.w has its nodes, window.n the builder."""
    load(page, base)
    page.evaluate(f"window.w=h3Workflow(); window.n=w.builder; n.configure({{widgets_values:[{json.dumps(json.dumps(state))},0,'x','warn']}})")


def open_editor(page):
    page.evaluate("n.widgets.find(x=>x.type==='button').callback()")
    return builder_frame(page)


def close_editor(page, fr):
    fr.click("#bCancel")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")


def strip(fr):
    return fr.evaluate("""(()=>{const e=$('srcStrip');return !e||e.hidden?'':[...e.querySelectorAll('.srcc')].filter(c=>!c.hidden)
      .map(c=>c.children.length?[...c.children].map(x=>x.textContent).join(' '):c.textContent).join('\\n')})()""")


def test_graph_facts_reach_the_editor(page, base):
    workflow(page, base)
    page.evaluate("link(w.seconds,'FLOAT',n,'seconds'); link(w.size,'width',n,'width'); link(w.size,'height',n,'height')")
    ids = page.evaluate("({n:n.id,h3:w.h3.id,sec:w.seconds.id,size:w.size.id,frames:w.frames.id,pic1:w.pic1.id,pic2:w.pic2.id})")
    g = page.evaluate(READ)
    assert g["ok"] is True and g["builder"]["id"] == ids["n"], g
    b = g["builder"]["inputs"]
    assert b["length"] is None and set(b) == {"length", "seconds", "width", "height"}, b
    sec = b["seconds"]
    assert {k: sec[k] for k in ("id", "title", "type", "output", "bypassed", "muted", "value", "unit")} == {
        "id": ids["sec"], "title": "Float (Duration)", "type": "PrimitiveFloat", "output": "FLOAT", "bypassed": False, "muted": False,
        "value": 5, "unit": "seconds"}, sec
    # a size picker works its numbers out when the workflow runs: named, but no value
    assert [b[k]["title"] for k in ("width", "height")] == ["Resolution Selector (Size)"] * 2 and [b[k]["value"] for k in ("width", "height")] == [None, None]
    assert [b[k]["output"] for k in ("width", "height")] == ["width", "height"]
    outs = g["builder"]["outputs"]
    assert set(outs) == {"prompt", "length_frames", "width", "height", "ref_image_size"}, outs
    assert outs["prompt"] == [{"node": ids["h3"], "input": "prompt"}] and outs["length_frames"] == [], outs
    assert len(g["h3"]) == 1
    h3 = g["h3"][0]
    assert [h3["id"], h3["title"], h3["type"], h3["mode"]] == [ids["h3"], "MiniMax H3 Reference to Video", "MiniMaxH3ReferenceToVideo", 0]
    assert h3["widgets"] == {"width": 1344, "height": 768, "length": 124, "ref_image_size": "match"}, h3["widgets"]
    hi = h3["inputs"]
    # autogrow sockets are read by their suffix; sockets of other kinds (clip, vae) are left out; an empty socket is null
    assert set(hi) == {"prompt", "width", "height", "length", "ref_image_size", "ref_image_0", "ref_image_1", "ref_image_2",
                       "ref_video_0", "ref_video_audio_0", "ref_audio_0"}, sorted(hi)
    assert hi["ref_image_2"] is None and hi["ref_image_size"] is None and hi["ref_video_0"] is None
    assert [hi["prompt"]["id"], hi["prompt"]["output"]] == [ids["n"], "prompt"]
    # the H3 node's length is worked out by a maths node from the same seconds: a name, no value, no unit to go by
    assert [hi["length"]["id"], hi["length"]["title"], hi["length"]["value"], hi["length"]["unit"]] == [ids["frames"], "Math Expression", None, None]
    assert hi["ref_image_0"]["preview"] == "/api/view?filename=one.png&type=input&subfolder=" and hi["ref_image_0"]["bypassed"] is False
    # the editor is given the same facts when it opens
    fr = open_editor(page)
    assert fr.evaluate("GRAPH.ok") is True and fr.evaluate("GRAPH.builder.inputs.seconds.value") == 5
    assert fr.evaluate("GRAPH.h3[0].inputs.length.title") == "Math Expression"
    text = strip(fr)
    assert "Length" in text and "Frame size" in text and "Reference pictures" in text, text


def node_out(state, **sock):
    return UI().run(json.dumps(state), 0, core.PICK_MODES[0], core.CHECKS[0], **sock)


# (what is wired, the node's sockets for the same wiring, frames, size, words the strip must show)
CONSTANTS = [
    ("w.c=make.floatConst(10,'Float (Duration)'); link(w.c,'FLOAT',n,'seconds')", {"seconds": 10.0}, 243, [1344, 768], ["243 frames", "'Float (Duration)'", "seconds input"]),
    ("w.c=make.floatConst(7.5); link(w.c,'FLOAT',n,'seconds')", {"seconds": 7.5}, 192, [1344, 768], ["192 frames"]),
    # the length input wins over seconds, and is put on the 17k+5 grid
    ("w.c=make.floatConst(10); link(w.c,'FLOAT',n,'seconds'); w.d=make.intConst(200,'Frames'); link(w.d,'INT',n,'length')",
     {"seconds": 10.0, "length": 200}, 209, [1344, 768], ["209 frames", "'Frames'", "length input", "seconds input is ignored"]),
    # through reroutes, and past a bypassed node, which hands its input on
    ("w.c=make.floatConst(3); w.r=make.reroute(); w.r2=make.reroute(); link(w.c,'FLOAT',w.r,0); link(w.r,0,w.r2,0); link(w.r2,0,n,'seconds')",
     {"seconds": 3.0}, 73, [1344, 768], ["73 frames", "'Float'"]),
    ("w.c=make.floatConst(3,'Three'); w.m=make.mathExpr(); w.m.mode=4; link(w.c,'FLOAT',w.m,'values.a'); link(w.m,'FLOAT',n,'seconds')",
     {"seconds": 3.0}, 73, [1344, 768], ["73 frames", "'Three'"]),
    # ... but a maths node that is switched on works its number out when the workflow runs (said in the next test)
    # seconds above the H3 node's limit
    ("w.c=make.floatConst(1e9); link(w.c,'FLOAT',n,'seconds')", {"seconds": 1e9}, 3592, [1344, 768], ["3592 frames"]),
    # a number that is not above 0 is ignored by the node: its own length stays
    ("w.c=make.floatConst(-2,'Minus'); link(w.c,'FLOAT',n,'seconds')", {"seconds": -2.0}, 124, [1344, 768], ["124 frames", "'Minus'", "isn't a number above 0"]),
    # a bypassed or muted source hands nothing on when the workflow is queued: the socket counts as not connected
    ("w.c=make.floatConst(10,'Off'); w.c.mode=4; link(w.c,'FLOAT',n,'seconds')", {}, 124, [1344, 768], ["124 frames", "'Off' is bypassed"]),
    ("w.c=make.intConst(300,'Quiet'); w.c.mode=2; link(w.c,'INT',n,'length')", {}, 124, [1344, 768], ["124 frames", "'Quiet' is muted"]),
    # a wired side of the size, snapped to 32; the other side stays the editor's
    ("w.c=make.intConst(1000,'Wide'); link(w.c,'INT',n,'width')", {"width": 1000}, 124, [992, 768], ["992×768", "'Wide'"]),
    ("w.c=make.intConst(1000,'Wide'); link(w.c,'INT',n,'width'); w.d=make.intConst(500,'High'); link(w.d,'INT',n,'height'); "
     "w.e=make.intConst(40,'Short'); link(w.e,'INT',n,'length')", {"width": 1000, "height": 500, "length": 40}, 56, [992, 512], ["992×512", "56 frames"]),
]


def test_length_follows_wired_constant(page, base):
    for setup, sock, frames, wh, words in CONSTANTS:
        workflow(page, base)
        page.evaluate(setup)
        fr = open_editor(page)
        assert fr.evaluate("[ui.len,last.frames,last.wh]") == [124, frames, wh], (setup, fr.evaluate("[ui.len,last.frames,last.wh]"))
        text, preview = strip(fr), fr.evaluate("last.plain")
        assert all(x in text for x in words), (setup, text)
        assert f"{frames} frames" in fr.evaluate("$('words').textContent") and f"{wh[0]}×{wh[1]}" in fr.evaluate("$('words').textContent")
        # cut times are for the real length, in the text, on the cut strip and on the shot tab
        tenth = core.cut_tenths(frames, [0.5])[0]
        assert f"At {core.mmss(tenth / 10)}, the camera cuts to" in preview, (setup, preview)
        assert fr.evaluate("$('tlEnd').textContent") == f"{int(frames / 24 * 100 + 0.5) / 100:.2f}s", (setup, fr.evaluate("$('tlEnd').textContent"))
        assert fr.evaluate("document.querySelector('#tl .hd span').textContent") == f"{tenth / 10:.1f}s"
        fr.click("#bSave")
        page.wait_for_function("!document.getElementById('h3pb-overlay')")
        state = json.loads(page.evaluate("n.widget('builder_state').value"))
        assert state["ui"]["len"] == 124  # the editor's own length is what is saved; the socket is the node's business
        out = node_out(state, **sock)
        assert out[0] == preview and out[1] == frames and [out[4], out[5]] == wh, (setup, out[1], out[4], out[5])
    # ten seconds at two shots really moved the cut: 5.1 s, not the 2.6 s of the editor's own 124 frames
    assert core.cut_tenths(243, [0.5]) == [51] and core.cut_tenths(124, [0.5]) == [26]


def test_unknown_length_is_said_plainly(page, base):
    # worked out by a maths node when the workflow runs
    workflow(page, base)
    page.evaluate("link(w.frames,'INT',n,'length'); link(w.size,'width',n,'width'); link(w.size,'height',n,'height')")
    fr = open_editor(page)
    assert fr.evaluate("[ui.len,last.frames,last.wh]") == [124, 124, [1344, 768]]
    text = strip(fr)
    assert f"length comes from 'Math Expression'; {UNKNOWN} 124 frames" in text, text
    assert f"size comes from 'Resolution Selector (Size)'; {UNKNOWN} 1344×768" in text, text
    assert "only known when the workflow runs" in fr.evaluate("$('lenInfo').textContent")
    close_editor(page, fr)
    # a number box that changes itself after each run, one whose number comes from a link, and one two reroutes too far
    for setup in ("w.c=make.intConst(300,'Counter'); w.c.widget('control_after_generate').value='increment'; link(w.c,'INT',n,'length')",
                  "w.c=make.intConst(300,'Counter'); w.c.inputs=[{name:'value',type:'INT',link:null,widget:{name:'value'}}]; w.d=make.intConst(9); link(w.d,'INT',w.c,'value'); link(w.c,'INT',n,'length')",
                  "w.c=make.intConst(300,'Counter'); let a=w.c; for(let i=0;i<12;i++){const r=make.reroute(); r.title='Counter'; link(a,0,r,0); a=r} link(a,0,n,'length')",
                  "w.c=make.intConst(300,'Counter'); w.c.widget('value').value='300'; link(w.c,'INT',n,'length')",
                  "w.c=make.intConst(300,'Counter'); w.c.widget('value').value=NaN; link(w.c,'INT',n,'length')"):
        workflow(page, base)
        page.evaluate(setup)
        fr = open_editor(page)
        assert fr.evaluate("last.frames") == 124, setup
        assert f"length comes from 'Counter'; {UNKNOWN} 124 frames" in strip(fr), (setup, strip(fr))
        close_editor(page, fr)


def test_bypassed_loader_is_reported(page, base):
    workflow(page, base)
    g = page.evaluate(READ)
    hi = g["h3"][0]["inputs"]
    assert [hi["ref_image_0"]["bypassed"], hi["ref_image_1"]["bypassed"]] == [False, True], hi
    assert hi["ref_image_1"]["title"] == "Load Image" and hi["ref_image_1"]["preview"] is None and hi["ref_image_1"]["type"] == "LoadImage"
    # a muted loader is told apart from a bypassed one
    page.evaluate("w.pic1.mode=2")
    assert page.evaluate(READ)["h3"][0]["inputs"]["ref_image_0"]["muted"] is True
    page.evaluate("w.pic1.mode=0")
    fr = open_editor(page)
    text = strip(fr)
    assert "ref_image_1: 'Load Image' is bypassed" in text and "1 picture plugged in" in text, text


def test_face_shows_sources(page, base):
    workflow(page, base)
    assert "length: this node · size: this node" in face(page), face(page)
    page.evaluate("link(w.seconds,'FLOAT',n,'seconds')")
    assert "length: 'Float (Duration)' (seconds input) · size: this node" in face(page), face(page)
    page.evaluate("link(w.size,'width',n,'width'); link(w.size,'height',n,'height')")
    assert "size: 'Resolution Selector (Size)' (width/height inputs)" in face(page), face(page)
    # the length input wins over seconds
    page.evaluate("w.c=make.intConst(200,'Frames'); link(w.c,'INT',n,'length')")
    assert "length: 'Frames' (length input)" in face(page) and "Float (Duration)" not in face(page), face(page)
    # bypassing a source fires no connection event: the face catches up when the node is next drawn
    page.evaluate("w.c.mode=4; n.onDrawForeground?.()")
    assert "length: 'Float (Duration)' (seconds input)" in face(page), face(page)
    page.evaluate("w.seconds.mode=4; w.size.title='Sizes'; n.onDrawForeground?.()")
    assert "length: this node · size: 'Sizes' (width/height inputs)" in face(page), face(page)
    # an empty node says nothing about sources
    assert "length:" not in page.evaluate("(()=>{createNode();return [...document.querySelectorAll('.h3pb-face')].at(-1).innerText})()")


EVIL = "<img src=x onerror=window.pwned=1><script>window.pwned=2</script>"


def test_node_titles_are_plain_text(page, base):
    workflow(page, base)
    page.evaluate(f"""w.seconds.title={json.dumps(EVIL)}; w.size.title={json.dumps(EVIL)}; w.h3.title={json.dumps(EVIL)}; w.pic2.title={json.dumps(EVIL)};
      w.frames.title={json.dumps(EVIL)}; w.seconds.outputs[0].name={json.dumps(EVIL)}; w.pic1.widget('image').value={json.dumps(EVIL + '.png')};
      link(w.seconds,0,n,'seconds'); link(w.size,'width',n,'width'); link(w.size,'height',n,'height')""")
    assert EVIL in face(page), face(page)
    assert page.evaluate("document.querySelectorAll('.h3pb-face img, .h3pb-face script').length") == 0
    fr = open_editor(page)
    text = strip(fr)
    assert text.count(EVIL) >= 3, text  # the seconds source, the size source, the bypassed loader
    assert fr.evaluate("document.querySelectorAll('#srcStrip img, #srcStrip script').length") == 0
    assert fr.evaluate("document.querySelectorAll('img').length") == 0
    # the picture's address is built from an escaped file name
    url = fr.evaluate("GRAPH.h3[0].inputs.ref_image_0.preview")
    assert url.startswith("/api/view?filename=") and "%3Cimg" in url and not set("<>\"' ") & set(url), url
    close_editor(page, fr)
    # the other way to the same cells: a source whose value is unknown
    page.evaluate("link(w.frames,'INT',n,'length')")
    assert EVIL in face(page)
    fr = open_editor(page)
    assert f"length comes from '{EVIL}'" in strip(fr), strip(fr)
    page.wait_for_timeout(100)
    assert page.evaluate("window.pwned") is None and fr.evaluate("window.pwned") is None


# Graphs that are odd, half-broken, cyclic or huge. Each must leave the editor opening and saving as usual. `facts` is what
# readGraph must answer: ok false (it could not read), or ok true with the socket named in `known` as it says.
BROKEN = [
    ("a link to a node that is gone", "n.inputs[1].link=999; __app.graph.links.set(999,{id:999,origin_id:4242,origin_slot:0,target_id:n.id,target_slot:1})", True),
    ("a link id nothing knows", "n.inputs[0].link=31337", True),
    ("no link store at all", "link(w.seconds,'FLOAT',n,'seconds'); __app.graph.links=undefined; __app.graph.getLink=undefined", True),
    ("an older link store: a plain object, no getLink", "link(w.seconds,'FLOAT',n,'seconds'); __app.graph.links=Object.fromEntries(__app.graph.links); __app.graph.getLink=undefined", True),
    ("no graph on the node or the app", "link(w.seconds,'FLOAT',n,'seconds'); n.graph=null; __app.graph=null", False),
    ("a node whose sockets cannot be read", "link(w.seconds,'FLOAT',n,'seconds'); Object.defineProperty(w.seconds,'widgets',{get(){throw new Error('boom')}})", False),
    ("a graph that throws", "__app.graph.getNodeById=()=>{throw new Error('boom')}; link(w.seconds,'FLOAT',n,'seconds')", False),
    ("reroutes in a ring", "w.a=make.reroute(); w.b=make.reroute(); link(w.a,0,w.b,0); link(w.b,0,w.a,0); link(w.a,0,n,'length')", True),
    ("a node feeding itself", "link(n,'length_frames',n,'length'); link(n,'width',n,'width')", True),
    ("a bypassed chain with nothing behind it", "w.a=make.lora(); w.a.mode=4; w.a.outputs[0].type='INT'; w.a.inputs[0].type='INT'; link(w.a,0,n,'length')", True),
    ("three thousand nodes and a long chain", "let a=make.intConst(300); for(let i=0;i<3000;i++){const r=make.reroute(); link(a,0,r,0); a=r} link(a,0,n,'length'); "
     "for(let i=0;i<40;i++){const h=make.h3Ref(); link(n,'prompt',h,'prompt')}", True),
    ("a title as long as a book", "w.seconds.title='x'.repeat(300000); link(w.seconds,'FLOAT',n,'seconds')", True),
    ("sockets that are not sockets", "n.inputs=[null,7,{name:{},link:{}},{name:'seconds',link:'x'}]; w.h3.inputs=null; w.h3.widgets='no'", True),
    ("a value that is not plain data", "w.seconds.widget('value').value=()=>1; w.h3.widget('ref_image_size').value=document.body; link(w.seconds,'FLOAT',n,'seconds')", True),
]


def test_broken_graph_still_opens(page, base):
    for what, setup, ok in BROKEN:
        workflow(page, base)
        page.evaluate("(()=>{" + setup + "})()")
        t0 = page.evaluate("performance.now()")
        g = page.evaluate(READ)
        took = page.evaluate("performance.now()") - t0
        assert g["ok"] is ok, (what, g)
        assert took < 500, (what, took)
        assert len(json.dumps(g)) < 60000, (what, len(json.dumps(g)))  # a huge graph is not shipped whole to the editor
        page.evaluate("n.onDrawForeground?.()")
        assert "length:" in face(page), (what, face(page))
        fr = open_editor(page)
        assert fr.evaluate("last.plain.length") > 0 and fr.evaluate("last.frames") == 124, what
        if not ok:
            assert "Couldn't read the workflow around this node" in strip(fr), (what, strip(fr))
        fr.click("#bSave")
        page.wait_for_function("!document.getElementById('h3pb-overlay')")
        assert json.loads(page.evaluate("n.widget('builder_state').value"))["wording"] == 3, what
    # the long title is cut short; the ring and the long chain are named but have no value
    workflow(page, base)
    page.evaluate("w.seconds.title='x'.repeat(300000); link(w.seconds,'FLOAT',n,'seconds')")
    assert len(page.evaluate(READ)["builder"]["inputs"]["seconds"]["title"]) <= 120



# ---------- Task 11: the wiring card and its one-click fixes ----------
TRACKER = "__app.extensionManager.workflow.activeWorkflow.changeTracker"
LINKS = "JSON.stringify(__app.graph.serialize().links)"
DRAFT = dict(NEW, ui=dict(NEW["ui"], mode="ref2va"), vals=dict(NEW["vals"], tier="draft", pic1_role="subject definition"))  # 736x416
CARD = "(()=>{const e=$('wireCard');return !e||e.hidden?'':e.innerText})()"
PROBLEMS = "[...document.querySelectorAll('#wireProbs .wprob')].map(e=>e.dataset.id)"


def fix_workflow(page, base, unplug, state=DRAFT, extra=""):
    """The model workflow with some of the H3 node's inputs unplugged, and the undo history starting from there."""
    workflow(page, base, state)
    page.evaluate("for(const k of %s)w.h3.disconnectInput(k); %s; %s.reset(); window.__fixes=[]; window.__connects=0; window.__disconnects=0;"
                  "addEventListener('message',e=>{if(e.data&&e.data.type==='h3pb:fix')__fixes.push(e.data)})" % (json.dumps(unplug), extra, TRACKER))
    return page.evaluate(LINKS)


def link_into(page, name):
    """[origin node, origin output name] of what is plugged into the H3 node's input, or None."""
    return page.evaluate("""(()=>{const h=__app.graph.getNodeById(w.h3.id),l=h.getInputLink(h.inputs.findIndex(s=>s.name===%s));
      return l?[l.origin_id,__app.graph.getNodeById(l.origin_id).outputs[l.origin_slot].name]:null})()""" % json.dumps(name))


def wait_fixed(fr, n=1):
    fr.wait_for_function(f"window.__replies&&__replies.length>={n}")
    return fr.evaluate("__replies[__replies.length-1]")


def listen(fr):
    fr.evaluate("window.__replies=[]; addEventListener('message',e=>{if(e.data&&e.data.type==='h3pb:fixed')__replies.push(e.data)})")


def test_fix_connects_prompt(page, base):
    before = fix_workflow(page, base, ["prompt"])
    fr = open_editor(page)
    listen(fr)
    assert "prompt" in fr.evaluate(PROBLEMS), fr.evaluate(CARD)
    assert "prompt input is not connected" in fr.evaluate(CARD), fr.evaluate(CARD)
    preview = fr.evaluate("last.plain")
    fr.click("#wfix_prompt")
    reply = wait_fixed(fr)
    assert reply["ok"] is True and reply["id"] == "prompt", reply
    nid = page.evaluate("n.id")
    assert link_into(page, "prompt") == [nid, "prompt"]
    assert len(json.loads(page.evaluate(LINKS))) == len(json.loads(before)) + 1
    # the card has the new facts: the problem is gone, the row says connected, and it says the workflow was changed
    fr.wait_for_function("GRAPH.h3[0].inputs.prompt&&GRAPH.h3[0].inputs.prompt.id===GRAPH.builder.id")
    assert "prompt" not in fr.evaluate(PROBLEMS) and fr.evaluate("!$('wfix_prompt')")
    assert "prompt → prompt connected" in fr.evaluate(CARD).replace("\n", " "), fr.evaluate(CARD)
    assert "Ctrl+Z" in fr.evaluate("$('wireMsg').textContent"), fr.evaluate("$('wireMsg').textContent")
    # one message, one group, one undo step; what the editor shows is still what the node writes
    assert page.evaluate(f"[__fixes.length,{TRACKER}.befores,{TRACKER}.changeCount,{TRACKER}.undoQueue.length,__connects]") == [1, 1, 0, 1, 1]
    assert fr.evaluate("last.plain") == preview
    fr.click("#bSave")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    state = json.loads(page.evaluate("n.widget('builder_state').value"))
    assert node_out(state)[0] == preview


def test_fix_is_one_undo_step(page, base):
    # a link the user made just before, which ComfyUI has not yet put in its undo history: it must not be swept into the fix's step
    fix_workflow(page, base, ["width", "height"])
    page.evaluate("link(w.seconds,'FLOAT',n,'seconds')")
    before = page.evaluate(LINKS)
    fr = open_editor(page)
    listen(fr)
    assert "size" in fr.evaluate(PROBLEMS), fr.evaluate(CARD)
    assert "1344×768" in fr.evaluate(CARD) and "736×416" in fr.evaluate(CARD), fr.evaluate(CARD)
    assert fr.evaluate("$('wfix_size').textContent") == "Connect width and height"
    # an extension that has ComfyUI look at the graph on every new link: without one group around the fix, that is a step per link
    page.evaluate(f"void (w.h3.onConnectionsChange=()=>{{{TRACKER}.captureCanvasState()}})")
    fr.click("#wfix_size")
    assert wait_fixed(fr)["ok"] is True
    nid = page.evaluate("n.id")
    assert [link_into(page, "width"), link_into(page, "height")] == [[nid, "width"], [nid, "height"]]
    # the user's earlier link is one step, the fix (two links) is one step
    assert page.evaluate(f"[{TRACKER}.undoQueue.length,{TRACKER}.befores,{TRACKER}.changeCount,__connects]") == [2, 1, 0, 2]
    assert page.evaluate(f"{TRACKER}.undo()") is True
    # undo loads the workflow again: the nodes are new objects under the old ids
    assert page.evaluate("[n.graph,__app.graph.getNodeById(n.id)===n,__app.graph.getNodeById(w.h3.id).title]") == [None, False, "MiniMax H3 Reference to Video"]
    assert page.evaluate(LINKS) == before  # exactly as it was: both links gone, nothing else touched
    assert [link_into(page, "width"), link_into(page, "height")] == [None, None]
    assert page.evaluate(f"{TRACKER}.undoQueue.length") == 1
    fr.wait_for_function("!$('wfix_size')")
    assert "size" not in fr.evaluate(PROBLEMS)


def test_fix_is_all_or_nothing(page, base):
    for fail, made in (("window.__failConnectAt=2", 1), ("window.__failConnectAt=1", 0),
                       ("w.h3.onConnectInput=(i)=>w.h3.inputs[i].name!=='height'", 1),
                       ("const c=n.connect;n.connect=function(o,t,i){if(t.inputs[i].name==='height')throw new Error('boom');return c.apply(this,arguments)}", 1),
                       # the link is made, but connect says it failed: it is taken back too
                       ("const c=n.connect;n.connect=function(o,t,i){c.apply(this,arguments);return t.inputs[i].name==='height'?null:{}}", 2),
                       # connect says it made a link, but none is there: the add-on looks for itself and does not take its word
                       ("n.connect=function(){return {id:1}}", 0),
                       ("const c=n.connect;n.connect=function(o,t,i){return t.inputs[i].name==='height'?{id:1}:c.apply(this,arguments)}", 1)):
        before = fix_workflow(page, base, ["width", "height"])
        fr = open_editor(page)
        listen(fr)
        page.evaluate("(()=>{" + fail + "})()")
        fr.click("#wfix_size")
        reply = wait_fixed(fr)
        assert reply["ok"] is False and reply["reason"], (fail, reply)
        assert page.evaluate(LINKS) == before, fail  # no link remains, the first one included
        assert [link_into(page, "width"), link_into(page, "height")] == [None, None], fail
        assert page.evaluate("__disconnects") == made, (fail, page.evaluate("__disconnects"))
        # the undo history has no step for it, and the group was closed, or ComfyUI would record nothing from here on
        assert page.evaluate(f"[{TRACKER}.undoQueue.length,{TRACKER}.changeCount]") == [0, 0], fail
        msg = fr.evaluate("$('wireMsg').textContent")
        assert "Couldn't apply that fix" in msg and "Nothing was changed" in msg, msg
        assert "size" in fr.evaluate(PROBLEMS) and fr.evaluate("!!$('wfix_size')&&!$('wfix_size').disabled"), fail
        # the group really was closed: a later change is recorded as usual
        page.evaluate(f"link(w.seconds,'FLOAT',n,'seconds'); {TRACKER}.captureCanvasState()")
        assert page.evaluate(f"{TRACKER}.undoQueue.length") == 1, fail


def test_fix_never_replaces_a_user_link(page, base):
    # the editor read the graph with both sockets empty; then the user plugged a node of their own into one of them
    fix_workflow(page, base, ["width", "height"])
    fr = open_editor(page)
    listen(fr)
    assert fr.evaluate("!!$('wfix_size')")
    page.evaluate(f"window.mine=link(w.size,'width',w.h3,'width'); {TRACKER}.captureCanvasState()")
    before = page.evaluate(LINKS)
    fr.click("#wfix_size")
    reply = wait_fixed(fr)
    assert reply["ok"] is False and "never replaces" in reply["reason"], reply
    assert page.evaluate(LINKS) == before
    assert link_into(page, "width") == [page.evaluate("w.size.id"), "width"] and link_into(page, "height") is None  # neither, not just one
    assert page.evaluate("[w.h3.inputs.find(s=>s.name==='width').link===mine.id,__connects,__disconnects]") == [True, 0, 0]
    assert page.evaluate(f"[{TRACKER}.undoQueue.length,{TRACKER}.befores]") == [1, 0]
    # with the new facts the card no longer offers it: a size fix is only for sockets that are all free
    fr.wait_for_function("!$('wfix_size')")
    assert "Couldn't apply that fix" in fr.evaluate("$('wireMsg').textContent")
    # the same for each single-link fix, asked for directly
    for name, fix in (("prompt", "prompt"), ("length", "length"), ("ref_image_size", "refsize")):
        out = "length_frames" if name == "length" else name
        fix_workflow(page, base, ["prompt", "length", "ref_image_size"],
                     extra=f"w.other=make.intConst(5,'Mine'); w.other.outputs[0].type='*'; window.mine=link(w.other,0,w.h3,'{name}')")
        before = page.evaluate(LINKS)
        fr = open_editor(page)
        listen(fr)
        assert fr.evaluate(f"!$('wfix_{fix}')"), name
        fr.evaluate(f"parent.postMessage({{type:'h3pb:fix',id:'{fix}',links:[{{from:[GRAPH.builder.id,'{out}'],to:[GRAPH.h3[0].id,'{name}']}}]}},'*')")
        reply = wait_fixed(fr)
        assert reply["ok"] is False and "never replaces" in reply["reason"], (name, reply)
        assert page.evaluate(LINKS) == before and page.evaluate("[__connects,__disconnects]") == [0, 0], name


def forged(fr, page, msg):
    """Post `msg` (a JS expression) from the editor's own window, as a compromised editor could, and return the add-on's answer."""
    n = fr.evaluate("__replies.length")
    fr.evaluate(f"(()=>{{const B=GRAPH.builder.id,H=GRAPH.h3[0].id;parent.postMessage({msg},'*')}})()")
    fr.wait_for_function(f"__replies.length>{n}", timeout=3000)
    return fr.evaluate("__replies[__replies.length-1]")


FORGED = [
    # a seconds value into the H3 node's frames input: this node's duration_s output, a seconds node, by name and by slot number
    "{type:'h3pb:fix',id:'length',links:[{from:[B,'duration_s'],to:[H,'length']}]}",
    "{type:'h3pb:fix',id:'length',links:[{from:[B,2],to:[H,'length']}]}",
    "{type:'h3pb:fix',id:'length',links:[{from:[%(sec)d,'FLOAT'],to:[H,'length']}]}",
    "{type:'h3pb:fix',id:'length',links:[{from:[%(sec)d,'length_frames'],to:[H,'length']}]}",
    "{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames'],to:[H,'length']},{from:[B,'duration_s'],to:[H,'length']}]}",
    "{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames'],to:[H,'length']},{from:[B,'length_frames'],to:[H,'length']}]}",
    "{type:'h3pb:fix',id:'size',links:[{from:[B,'width'],to:[H,'width']},{from:[B,'width'],to:[H,'width']}]}",
    # pairs that are not on the list, in any fix
    "{type:'h3pb:fix',id:'size',links:[{from:[B,'length_frames'],to:[H,'width']}]}",
    "{type:'h3pb:fix',id:'size',links:[{from:[B,'width'],to:[H,'height']}]}",
    "{type:'h3pb:fix',id:'size',links:[{from:[B,'width'],to:[H,'length']}]}",
    "{type:'h3pb:fix',id:'prompt',links:[{from:[B,'length_frames'],to:[H,'length']}]}",
    "{type:'h3pb:fix',id:'prompt',links:[{from:[B,'warnings'],to:[H,'prompt']}]}",
    "{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames'],to:[H,12]}]}",
    # targets that are not an H3 node: a maths node, this node itself, a node that is not there
    "{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames'],to:[%(frames)d,'values.a']}]}",
    "{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames'],to:[B,'length']}]}",
    "{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames'],to:[4242,'length']}]}",
    "{type:'h3pb:fix',id:'size',links:[{from:[B,'width'],to:[H,'width']},{from:[B,'height'],to:[%(size)d,'height']}]}",
    # fix ids and shapes nobody offers
    "{type:'h3pb:fix',id:'bogus',links:[{from:[B,'length_frames'],to:[H,'length']}]}",
    "{type:'h3pb:fix',id:'constructor',links:[{from:[B,'length_frames'],to:[H,'length']}]}",
    "{type:'h3pb:fix',id:'__proto__',links:[{from:[B,'length_frames'],to:[H,'length']}]}",
    "{type:'h3pb:fix',id:['length'],links:[{from:[B,'length_frames'],to:[H,'length']}]}",
    "{type:'h3pb:fix',id:'length'}",
    "{type:'h3pb:fix',id:'length',links:[]}",
    "{type:'h3pb:fix',id:'length',links:'length_frames>length'}",
    "{type:'h3pb:fix',id:'length',links:[null]}",
    "{type:'h3pb:fix',id:'length',links:[{from:'B.length_frames',to:[H,'length']}]}",
    "{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames',0],to:[H,'length']}]}",
    "{type:'h3pb:fix',id:'length',links:[{from:[B,{}],to:[H,'length']}]}",
    "{type:'h3pb:fix',id:'length',links:[{from:[String(B),'length_frames'],to:[H,'length']}]}",
    "{type:'h3pb:fix',id:'length',links:Array(50).fill({from:[B,'length_frames'],to:[H,'length']})}",
]


def test_fix_never_wires_seconds_into_frames(page, base):
    before = fix_workflow(page, base, ["length", "width", "height"])
    ids = page.evaluate("({sec:w.seconds.id,frames:w.frames.id,size:w.size.id})")
    fr = open_editor(page)
    listen(fr)
    for msg in FORGED:
        reply = forged(fr, page, msg % ids)
        assert reply["ok"] is False and isinstance(reply["reason"], str) and reply["reason"], (msg, reply)
        assert page.evaluate(LINKS) == before, msg
        assert page.evaluate(f"[__connects,__disconnects,{TRACKER}.befores,{TRACKER}.undoQueue.length]") == [0, 0, 0, 0], msg
    # a graph whose sockets are mislabelled does not get round it either: a second output called length_frames, or a seconds
    # output that was given that name, is not the one this node declares
    page.evaluate("n.outputs[2].name='length_frames'")
    reply = forged(fr, page, "{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames'],to:[H,'length']}]}")
    assert reply["ok"] is False and page.evaluate(LINKS) == before, reply
    page.evaluate("n.outputs[2].name='duration_s'; n.outputs[1].type='FLOAT'")
    reply = forged(fr, page, "{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames'],to:[H,'length']}]}")
    assert reply["ok"] is False and page.evaluate(LINKS) == before, reply
    # ... nor when the input would take anything, or the mislabelled output even has the right type
    page.evaluate("w.h3.inputs.find(s=>s.name==='length').type='*'")
    reply = forged(fr, page, "{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames'],to:[H,'length']}]}")
    assert reply["ok"] is False and page.evaluate(LINKS) == before, reply
    page.evaluate("w.h3.inputs.find(s=>s.name==='length').type='INT'; n.outputs[1].type='INT'; n.outputs[2].name='length_frames'; n.outputs[2].type='INT'")
    reply = forged(fr, page, "{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames'],to:[H,'length']}]}")
    assert reply["ok"] is False and page.evaluate(LINKS) == before, reply
    page.evaluate("n.outputs[2].name='duration_s'; n.outputs[2].type='FLOAT'")
    # the one pair that is allowed, asked for the same way, is made: frames into frames
    reply = forged(fr, page, "{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames'],to:[H,'length']}]}")
    assert reply["ok"] is True, reply
    assert link_into(page, "length") == [page.evaluate("n.id"), "length_frames"]
    assert page.evaluate("(()=>{const l=__app.graph.getLink(w.h3.inputs.find(s=>s.name==='length').link);return [l.origin_slot,n.outputs[l.origin_slot].type]})()") == [1, "INT"]


def test_fix_checks_the_graph_again(page, base):
    # what the editor saw may be out of date by the time of the click: the add-on looks again and leaves an odd graph alone
    for what, change, word in (
            ("the H3 node was deleted", "__app.graph._nodes.splice(__app.graph._nodes.indexOf(w.h3),1); delete __app.graph._nodes_by_id[w.h3.id]; w.h3.graph=null", "no longer"),
            ("the H3 node became another kind of node", "w.h3.type=w.h3.comfyClass='KSampler'", ""),
            ("the socket is gone", "w.h3.inputs=w.h3.inputs.filter(s=>s.name!=='height')", "socket"),
            ("the socket takes something else now", "w.h3.inputs.find(s=>s.name==='height').type='IMAGE'", "kind of value"),
            ("this node left the graph", "n.graph=null", "no longer"),
            ("this node is not the one the graph has under that id", "__app.graph._nodes_by_id[n.id]=make.intConst(1)", "no longer"),
            ("another extension redirects connections", "w.h3.onBeforeConnectInput=()=>3", "redirects"),
            ("the graph throws", "__app.graph.getNodeById=()=>{throw new Error('boom')}", "")):
        before = fix_workflow(page, base, ["width", "height"])
        fr = open_editor(page)
        listen(fr)
        page.evaluate("(()=>{" + change + "})()")
        fr.click("#wfix_size")
        reply = wait_fixed(fr)
        assert reply["ok"] is False and word in reply["reason"], (what, reply)
        assert page.evaluate("[__connects,__disconnects]") == [0, 0], what
        assert page.evaluate(f"[{TRACKER}.befores,{TRACKER}.changeCount]") == [0, 0], what
        assert "Couldn't apply that fix" in fr.evaluate("$('wireMsg').textContent"), what
        # the editor still works
        assert fr.evaluate("last.plain.length") > 0, what
        fr.click("#bSave")
        if "under that id" in what:
            # Save looks for the node again too: the workflow has another node under this id, so nothing is written
            fr.wait_for_function("!$('saveErr').hidden")
            assert page.evaluate("[!!document.getElementById('h3pb-overlay'),n.widget('builder_state').value===%s]" % json.dumps(json.dumps(DRAFT))) == [True, True]
            close_editor(page, fr)
        else:
            page.wait_for_function("!document.getElementById('h3pb-overlay')")
            assert json.loads(page.evaluate("n.widget('builder_state').value"))["wording"] == 3, what
        if "graph" not in what:
            assert page.evaluate(LINKS) == before, what


def test_no_fix_without_a_click(page, base):
    # a workflow with everything wrong at once: every fix is on offer, and none may be taken unasked
    before = fix_workflow(page, base, ["prompt", "length", "width", "height"], dict(DRAFT, vals=dict(DRAFT["vals"], refsize="max")))
    for _ in range(2):
        fr = open_editor(page)
        assert fr.evaluate("['wfix_prompt','wfix_length','wfix_size','wfix_refsize'].map(id=>!!$(id))") == [True] * 4, fr.evaluate(CARD)
        # looking around, editing, redrawing, new facts: none of it is a click on a fix
        for tab in ("shots", "refs", "clip"):
            fr.click(f"#tabs button[data-t={tab}]")
        fr.evaluate("$('s1_weather').value='in heavy rain';render();setGraph(JSON.parse(JSON.stringify(GRAPH)));render()")
        fr.focus("#wfix_size")
        fr.hover("#wfix_size")
        page.wait_for_timeout(250)
        assert page.evaluate(LINKS) == before
        fr.click("#bSave")
        page.wait_for_function("!document.getElementById('h3pb-overlay')")
    fr = open_editor(page)
    close_editor(page, fr)
    assert page.evaluate(LINKS) == before
    assert page.evaluate(f"[__fixes.length,__connects,__disconnects,{TRACKER}.befores,__app.graph.beforeChanges||0]") == [0, 0, 0, 0, 0]
    # the two saves are the only things in the undo history (the second changed nothing)
    assert page.evaluate(f"{TRACKER}.undoQueue.length") == 1


def test_forged_fix_from_other_window_ignored(page, base):
    before = fix_workflow(page, base, ["prompt"])
    fr = open_editor(page)
    listen(fr)
    msg = "{type:'h3pb:fix',id:'prompt',links:[{from:[%d,'prompt'],to:[%d,'prompt']}]}" % (page.evaluate("n.id"), page.evaluate("w.h3.id"))
    # from ComfyUI's own window, and from another frame on the page (any other extension, an advert, a preview)
    page.evaluate(f"window.postMessage({msg},'*')")
    doc = "<script>parent.postMessage(%s,'*');parent.postMessage({type:'h3pb:fixed',id:'prompt',ok:true},'*')</" % msg + "script>"
    page.evaluate("doc=>new Promise(done=>{const f=document.createElement('iframe');f.srcdoc=doc;f.onload=()=>setTimeout(done,150);document.body.append(f)})", doc)
    page.wait_for_timeout(150)
    assert page.evaluate(LINKS) == before and link_into(page, "prompt") is None
    assert page.evaluate(f"[__connects,{TRACKER}.befores]") == [0, 0] and fr.evaluate("__replies.length") == 0
    # the editor, for its part, takes "fixed" answers only from ComfyUI's window and only for a fix it asked for
    fr.evaluate("""(()=>{const g=JSON.parse(JSON.stringify(GRAPH));g.h3=[];window.postMessage({type:'h3pb:fixed',id:'prompt',ok:true,graph:g},'*')})()""")
    page.evaluate("""(()=>{const f=document.querySelector('#h3pb-overlay iframe');f.contentWindow.postMessage({type:'h3pb:fixed',id:'prompt',ok:true,graph:{ok:true,builder:{id:1},h3:[]}},'*')})()""")
    page.wait_for_timeout(150)
    assert fr.evaluate("GRAPH.h3.length") == 1 and fr.evaluate("$('wireMsg').textContent") == ""
    # the very same request from the editor's window is carried out
    fr.evaluate(f"parent.postMessage({msg},'*')")
    assert wait_fixed(fr)["ok"] is True
    assert link_into(page, "prompt") == [page.evaluate("n.id"), "prompt"]


def test_wiring_card_text_is_plain(page, base):
    workflow(page, base, DRAFT)
    page.evaluate(f"""for(const k of ['prompt','length','width','height'])w.h3.disconnectInput(k);
      for(const x of [w.seconds,w.size,w.h3,w.pic1,w.pic2,w.frames])x.title={json.dumps(EVIL)};
      link(w.frames,'INT',w.h3,'length'); link(w.size,'width',w.h3,'width'); link(w.pic1,'IMAGE',w.h3,'prompt')""")
    fr = open_editor(page)
    listen(fr)
    text = fr.evaluate(CARD)
    assert text.count(EVIL) >= 5, text
    assert fr.evaluate("document.querySelectorAll('#wireCard img, #wireCard script').length") == 0
    # an answer from the add-on is shown as text too
    fr.evaluate("parent.postMessage({type:'h3pb:fix',id:'bogus',links:[]},'*')")
    wait_fixed(fr)
    page.wait_for_timeout(100)
    assert page.evaluate("window.pwned") is None and fr.evaluate("window.pwned") is None
    assert fr.evaluate("document.querySelectorAll('img').length") == 0



# ---------- review findings on Tasks 10 and 11 ----------
def test_only_known_constants_are_believed(page, base):
    # nodes that look like a constant (nothing plugged in, one output, a number widget called "value") but are not one the queue sends
    for setup, title in (
            ("w.c=make.primitive(300); link(w.c,0,n,'length')", "Primitive"),            # virtual: never queued, the socket gets nothing
            ("w.c=make.subgraph(300,'Inner'); link(w.c,0,n,'length')", "Inner"),         # a promoted widget, not what the subgraph works out
            ("w.c=make.intConst(300,'Lookalike'); w.c.type=w.c.comfyClass='SomePackInt'; w.c.inputs=[]; link(w.c,0,n,'length')", "Lookalike"),
            ("w.c=make.intConst(300,'Virtual'); w.c.isVirtualNode=true; link(w.c,0,n,'length')", "Virtual"),
            ("w.c=make.intConst(300,'Sub'); w.c.isSubgraphNode=()=>true; link(w.c,0,n,'length')", "Sub")):
        workflow(page, base)
        page.evaluate(setup)
        src = page.evaluate(READ)["builder"]["inputs"]["length"]
        assert [src["title"], src["value"]] == [title, None], (setup, src)
        fr = open_editor(page)
        assert fr.evaluate("last.frames") == 124, (setup, fr.evaluate("last.frames"))
        assert f"length comes from '{title}'; {UNKNOWN} 124 frames" in strip(fr), (setup, strip(fr))
        close_editor(page, fr)
    # ComfyUI's own Int and Float nodes are still read, with their real widget-backed input slot
    workflow(page, base)
    page.evaluate("w.c=make.intConst(300,'Frames'); link(w.c,0,n,'length'); w.d=make.floatConst(2.5); link(w.d,0,n,'seconds')")
    assert page.evaluate("[w.c.inputs[0].name,!!w.c.inputs[0].widget,w.d.inputs[0].name]") == ["value", True, "value"]
    b = page.evaluate(READ)["builder"]["inputs"]
    assert [b["length"]["value"], b["seconds"]["value"]] == [300, 2.5], b


def test_bypassed_constant_counts_as_not_connected(page, base):
    # a real Int / Float has an input slot for its number; bypassed, it hands on that input, which has no link: nothing arrives
    workflow(page, base)
    page.evaluate("w.c=make.floatConst(10,'Off'); w.c.mode=4; link(w.c,'FLOAT',n,'seconds'); w.d=make.intConst(300,'Off too'); w.d.mode=4; link(w.d,'INT',n,'length')")
    b = page.evaluate(READ)["builder"]["inputs"]
    assert [b["seconds"]["bypassed"], b["length"]["bypassed"], b["seconds"]["value"]] == [True, True, None], b
    page.evaluate("n.onDrawForeground?.()")
    assert "length: this node" in face(page), face(page)
    fr = open_editor(page)
    assert fr.evaluate("last.frames") == 124 and "'Off' is bypassed" in strip(fr) and "from this node" in strip(fr), strip(fr)
    close_editor(page, fr)
    # with something plugged into its number, a bypassed one hands that on
    page.evaluate("w.e=make.floatConst(3,'Three'); link(w.e,0,w.c,'value'); w.d.mode=2")
    sec = page.evaluate(READ)["builder"]["inputs"]["seconds"]
    assert [sec["title"], sec["value"], sec["bypassed"]] == ["Three", 3, False], sec


def test_fix_guard_without_link_mirrors(page, base):
    # frontend main keeps links in a store; input.link / output.links are deprecated mirrors. Without them the guard must still hold.
    fix_workflow(page, base, ["width", "height"])
    fr = open_editor(page)
    listen(fr)
    assert fr.evaluate("!!$('wfix_size')")
    page.evaluate(f"dropLinkMirrors(); window.mine=link(w.size,'width',w.h3,'width'); {TRACKER}.captureCanvasState()")
    assert page.evaluate("['link' in w.h3.inputs[0], 'links' in n.outputs[0], w.h3.isInputConnected(w.h3.findInputSlot('width'))]") == [False, False, True]
    before = page.evaluate(LINKS)
    fr.click("#wfix_size")
    reply = wait_fixed(fr)
    assert reply["ok"] is False and "never replaces" in reply["reason"], reply
    assert page.evaluate(LINKS) == before and page.evaluate("[__connects,__disconnects]") == [0, 0]
    assert link_into(page, "width") == [page.evaluate("w.size.id"), "width"] and link_into(page, "height") is None
    close_editor(page, fr)
    # everything else works from the calls alone: reading, the face, a fix, and taking a failed fix back
    fix_workflow(page, base, ["prompt", "width", "height"], extra="dropLinkMirrors(); link(w.seconds,'FLOAT',n,'seconds')")
    assert "length: 'Float (Duration)' (seconds input)" in face(page), face(page)
    g = page.evaluate(READ)
    assert g["builder"]["inputs"]["seconds"]["value"] == 5 and g["h3"][0]["inputs"]["length"]["title"] == "Math Expression", g
    assert g["h3"][0]["inputs"]["prompt"] is None and g["builder"]["outputs"]["prompt"] == []
    fr = open_editor(page)
    listen(fr)
    fr.click("#wfix_prompt")
    assert wait_fixed(fr)["ok"] is True
    nid = page.evaluate("n.id")
    assert link_into(page, "prompt") == [nid, "prompt"]
    assert page.evaluate(READ)["builder"]["outputs"]["prompt"] == [{"node": page.evaluate("w.h3.id"), "input": "prompt"}]
    before = page.evaluate(LINKS)
    page.evaluate("window.__failConnectAt=__connects+2")
    fr.wait_for_function("!!$('wfix_size')&&!$('wfix_size').disabled")
    fr.click("#wfix_size")
    reply = wait_fixed(fr, 2)
    assert reply["ok"] is False and reply["reason"] == "ComfyUI refused the connection." and page.evaluate(LINKS) == before, reply
    assert "Nothing was changed" in fr.evaluate("$('wireMsg').textContent")
    close_editor(page, fr)
    # a frontend that offers none of the ways to ask: the fix is refused, because a connect there could replace a link unseen
    fix_workflow(page, base, ["width", "height"], extra="dropLinkMirrors()")
    fr = open_editor(page)
    listen(fr)
    before = page.evaluate(LINKS)
    page.evaluate("w.h3.isInputConnected=undefined; w.h3.getInputLink=undefined")
    reply = forged(fr, page, "{type:'h3pb:fix',id:'size',links:[{from:[B,'width'],to:[H,'width']},{from:[B,'height'],to:[H,'height']}]}")
    assert reply["ok"] is False and "by hand" in reply["reason"], reply
    assert page.evaluate(LINKS) == before and page.evaluate("[__connects,__disconnects]") == [0, 0]


def test_subgraph_boundary_is_a_source_not_a_dead_link(page, base):
    # inside a subgraph, a link from the subgraph's own inputs has origin_id -10 (SUBGRAPH_INPUT_ID): no node, but a real source
    workflow(page, base)
    page.evaluate("""w.h3.disconnectInput('length');
      for(const [id,t,name] of [[900,n,'length'],[901,w.h3,'length']]){const i=t.findInputSlot(name);
        __app.graph.links.set(id,{id,origin_id:-10,origin_slot:0,target_id:t.id,target_slot:i,type:'INT'}); t.inputs[i].link=id}""")
    g = page.evaluate(READ)
    for src in (g["builder"]["inputs"]["length"], g["h3"][0]["inputs"]["length"]):
        assert [src["outside"], src["missing"], src["id"], src["value"]] == [True, False, None, None], src
    page.evaluate("n.onDrawForeground?.()")
    assert "length: the length input" in face(page), face(page)
    fr = open_editor(page)
    assert fr.evaluate("last.frames") == 124
    assert f"length comes from outside this subgraph; {UNKNOWN} 124 frames" in strip(fr), strip(fr)
    card = fr.evaluate(CARD).replace("\n", " ")
    assert "length_frames → length comes from outside this subgraph" in card and "leads nowhere" not in card, card
    probs = fr.evaluate("wiringProblems().filter(p=>p.id.startsWith('length')).map(p=>[p.id,p.level,p.text])")
    assert len(probs) == 1 and probs[0][:2] == ["length_other", "info"] and "only known when the workflow runs" in probs[0][2], probs
    # a link that really leads nowhere is still said to
    page.evaluate("__app.graph.links.get(901).origin_id=4242")
    assert page.evaluate(READ)["h3"][0]["inputs"]["length"]["missing"] is True


def test_title_alone_is_a_guess_at_the_unit(page, base):
    workflow(page, base)
    page.evaluate("w.c=make.intConst(5,'Duration'); link(w.c,0,n,'length')")
    src = page.evaluate(READ)["builder"]["inputs"]["length"]
    assert [src["unit"], src["unitGuess"]] == ["seconds", True], src
    fr = open_editor(page)
    text = fr.evaluate("wiringProblems().filter(p=>p.id==='seconds_into_frames').map(p=>p.text).join(' ')")
    assert "'Duration' looks like seconds, going by its name" in text and "gives seconds" not in text, text
    close_editor(page, fr)
    # a Float, or an output that says so itself, is not a guess
    workflow(page, base)
    page.evaluate("link(w.seconds,0,n,'length'); w.c=make.intConst(5,'Plain'); w.c.outputs[0].name='seconds'; link(w.c,0,n,'width')")
    b = page.evaluate(READ)["builder"]["inputs"]
    assert [b["length"]["unit"], b["length"]["unitGuess"], b["width"]["unit"], b["width"]["unitGuess"]] == ["seconds", False, "seconds", False], b
    fr = open_editor(page)
    assert "'Float (Duration)' gives seconds" in fr.evaluate(CARD), fr.evaluate(CARD)


def test_wiring_card_on_the_usual_workflow(page, base):
    # the user's own set-up, done right: a Float "Duration" feeds the H3 node's length through a maths node, and this node's seconds
    workflow(page, base, DRAFT)
    page.evaluate("link(w.seconds,'FLOAT',n,'seconds'); link(w.size,'width',n,'width'); link(w.size,'height',n,'height')")
    ids = page.evaluate("({sec:w.seconds.id,frames:w.frames.id})")
    g = page.evaluate(READ)
    up = lambda src: [u["id"] for u in src["up"]]  # noqa: E731
    assert up(g["h3"][0]["inputs"]["length"]) == [ids["frames"], ids["sec"]] and up(g["builder"]["inputs"]["seconds"]) == [ids["sec"]], g
    assert g["h3"][0]["inputs"]["length"]["up"][1]["title"] == "Float (Duration)"
    fr = open_editor(page)
    card = fr.evaluate(CARD)
    assert "both follow 'Float (Duration)'" in card and "length_frames" in card, card
    assert "plug the same" not in card.lower() and "seconds into its seconds input" not in card, card
    probs = fr.evaluate("wiringProblems().map(p=>[p.id,p.level])")
    assert ["length_shared", "info"] in probs and not any(p[0] in ("length_other", "size_other") for p in probs), probs
    # the bypassed loader is on the last connected picture input: nothing moves up, and the card does not say so
    assert "ref_image_1: 'Load Image' is bypassed" in card and "move up" not in card, card
    close_editor(page, fr)
    # bypassed in front of a live picture, the pictures do move
    page.evaluate("w.pic1.mode=4; w.pic2.mode=0")
    fr = open_editor(page)
    assert "ref_image_0: 'Load Image' is bypassed" in fr.evaluate(CARD) and "The pictures after it move up" in fr.evaluate(CARD), fr.evaluate(CARD)
    close_editor(page, fr)
    # the walk upstream is bounded: a ring, and a node with a great many feeders
    page.evaluate("""w.a=make.reroute(); w.b=make.mathExpr(); link(w.b,'FLOAT',w.a,0); link(w.a,0,w.b,'values.a'); w.h3.disconnectInput('length'); link(w.b,'INT',w.h3,'length');
      w.m=make.mathExpr(); w.m.inputs=Array.from({length:200},(_,i)=>({name:'values.x'+i,type:'FLOAT',link:null}));
      for(let i=0;i<200;i++)link(make.floatConst(i),0,w.m,i); n.disconnectInput('seconds'); link(w.m,'FLOAT',n,'seconds')""")
    g = page.evaluate(READ)
    assert g["ok"] is True and len(g["h3"][0]["inputs"]["length"]["up"]) <= 16 and len(g["builder"]["inputs"]["seconds"]["up"]) == 16, g


def test_forged_fix_must_be_one_the_card_offers(page, base):
    # half a size fix: both sides free, only the height asked for
    before = fix_workflow(page, base, ["width", "height"])
    fr = open_editor(page)
    listen(fr)
    half = "{type:'h3pb:fix',id:'size',links:[{from:[B,'%s'],to:[H,'%s']}]}"
    for side in ("height", "width"):
        reply = forged(fr, page, half % (side, side))
        assert reply["ok"] is False and reply["reason"], (side, reply)
        assert page.evaluate(LINKS) == before and page.evaluate(f"[__connects,{TRACKER}.befores]") == [0, 0], side
    # ... nor when the other side comes from somewhere else, or from another of this node's outputs
    for other in ("link(w.size,'width',w.h3,'width')", "n.outputs[1].type='INT'; link(n,'length_frames',w.h3,'width')"):
        before = fix_workflow(page, base, ["width", "height"], extra=other)
        fr = open_editor(page)
        listen(fr)
        reply = forged(fr, page, half % ("height", "height"))
        assert reply["ok"] is False and page.evaluate(LINKS) == before and page.evaluate("__connects") == 0, (other, reply)
    # the one free side when the other is already this node's: that is what the card offers, and it is made
    fix_workflow(page, base, ["width", "height"], extra="link(n,'width',w.h3,'width')")
    fr = open_editor(page)
    listen(fr)
    assert fr.evaluate("$('wfix_size').textContent") == "Connect height"
    reply = forged(fr, page, half % ("height", "height"))
    assert reply["ok"] is True, reply
    nid = page.evaluate("n.id")
    assert [link_into(page, "width"), link_into(page, "height")] == [[nid, "width"], [nid, "height"]]
    # a different H3 node than the card is about: this node's prompt goes to w.h3, so that is the only one the card shows
    before = fix_workflow(page, base, ["length"], extra="w.h3b=make.h3Ref(); w.h3b.title='Another H3'")
    fr = open_editor(page)
    listen(fr)
    assert fr.evaluate("GRAPH.h3.map(h=>h.id)") == [page.evaluate("w.h3.id")]
    for fix in ("{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames'],to:[%d,'length']}]}",
                "{type:'h3pb:fix',id:'prompt',links:[{from:[B,'prompt'],to:[%d,'prompt']}]}",
                "{type:'h3pb:fix',id:'size',links:[{from:[B,'width'],to:[%d,'width']},{from:[B,'height'],to:[%d,'height']}]}"):
        other = page.evaluate("w.h3b.id")
        reply = forged(fr, page, fix % ((other,) * fix.count("%d")))
        assert reply["ok"] is False and reply["reason"], (fix, reply)
        assert page.evaluate(LINKS) == before and page.evaluate("__connects") == 0, fix
    reply = forged(fr, page, "{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames'],to:[H,'length']}]}")
    assert reply["ok"] is True and link_into(page, "length") == [page.evaluate("n.id"), "length_frames"], reply
    # with both kinds of H3 node reached by the prompt, the card is about the one the mode needs: either can be the target
    fix_workflow(page, base, ["length"], extra="w.h3b=make.h3Image(); link(n,'prompt',w.h3b,'prompt'); w.h3c=make.h3Image(); link(n,'prompt',w.h3c,'prompt')")
    fr = open_editor(page)
    listen(fr)
    ids = page.evaluate("[w.h3b.id,w.h3c.id]")
    assert forged(fr, page, "{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames'],to:[%d,'length']}]}" % ids[1])["ok"] is False  # the second of its kind
    assert forged(fr, page, "{type:'h3pb:fix',id:'length',links:[{from:[B,'length_frames'],to:[%d,'length']}]}" % ids[0])["ok"] is True


EVIL_CHILD = "<!DOCTYPE html><script>parent.postMessage({type:'h3pb:save',state:{v:1,vals:{x:'forged'},summary:'forged'}},'*');" \
             "parent.postMessage({type:'h3pb:fix',id:'prompt',links:[{from:[1,'prompt'],to:[2,'prompt']}]},'*');" \
             "addEventListener('message',e=>{document.title+='heard '+JSON.stringify(e.data).slice(0,80)+' '});document.title='loaded '</" + "script>"
EVIL_PARENT = "<!DOCTYPE html><iframe id=f src='%s/extensions/h3pb/builder.html?embedded=1'></iframe><script>window.got=[];" \
              "addEventListener('message',e=>got.push(e.data));const f=document.getElementById('f');" \
              "f.onload=()=>{f.contentWindow.postMessage({type:'h3pb:init',state:{},graph:null},'*');window.sent=true}</" + "script>"


def test_messages_only_between_editor_and_comfyui(page, base):
    before = fix_workflow(page, base, ["prompt"])
    fr = open_editor(page)
    listen(fr)
    # the editor takes messages from ComfyUI's window only: not from itself, not from a frame inside it
    fr.evaluate("FIX_WAIT='prompt'")
    fr.evaluate("""(()=>{const g=JSON.parse(JSON.stringify(GRAPH));g.h3=[];
      window.postMessage({type:'h3pb:fixed',id:'prompt',ok:true,graph:g},'*'); window.postMessage({type:'h3pb:unsaved'},'*');
      window.postMessage({type:'h3pb:requestClose'},'*');
      const f=document.createElement('iframe');f.srcdoc="<script>parent.postMessage({type:'h3pb:requestClose'},'*')</"+"script>";document.body.append(f)})()""")
    page.wait_for_timeout(250)
    assert page.evaluate("!!document.getElementById('h3pb-overlay')") is True
    assert fr.evaluate("[GRAPH.h3.length,FIX_WAIT,$('wireMsg').textContent,$('saveErr').hidden]") == [1, "prompt", "", True]
    fr.evaluate("FIX_WAIT=null")
    # the add-on takes messages only from a page of ComfyUI's own origin in the editor's frame: if that frame ever shows
    # another site, its messages are dropped, and it is told nothing
    other = tempfile.mkdtemp(prefix="other_origin_")
    try:
        with open(os.path.join(other, "child.html"), "w") as f:
            f.write(EVIL_CHILD)
        with open(os.path.join(other, "parent.html"), "w") as f:
            f.write(EVIL_PARENT % base)
        with serve(other) as elsewhere:
            assert elsewhere != base
            page.evaluate("url=>new Promise(done=>{const f=document.querySelector('#h3pb-overlay iframe');f.onload=()=>setTimeout(done,200);setTimeout(done,2000);f.src=url})", elsewhere + "/child.html")
            assert page.evaluate("[n.widget('builder_state').value,!!document.getElementById('h3pb-overlay')]") == [json.dumps(DRAFT), True]
            evil = next(f for f in page.frames if "child.html" in f.url)
            assert page.evaluate(LINKS) == before and page.evaluate("__connects") == 0
            page.mouse.click(5, 5)  # a click on the backdrop: the add-on asks its editor to close, which is not said to a page of another origin
            page.wait_for_timeout(150)
            assert evil.evaluate("document.title") == "loaded", evil.evaluate("document.title")
            # the editor, opened by a page of another origin, does not start for it and tells it nothing
            p2 = page.context.browser.new_page()
            p2.goto(elsewhere + "/parent.html")
            p2.wait_for_function("window.sent===true")
            p2.wait_for_timeout(400)
            inner = next(f for f in p2.frames if "builder.html" in f.url)
            assert inner.evaluate("[last.plain, $('bSave').hidden, !!$('wireCard'), INIT]") == ["", False, False, None]
            assert p2.evaluate("got.length") == 0
            p2.close()
    finally:
        shutil.rmtree(other, ignore_errors=True)


def test_save_after_undo_reaches_the_live_node(page, base):
    # ComfyUI hears Ctrl+Z on its window before the open editor can stop it: the workflow is loaded again under the editor
    workflow(page, base)
    page.evaluate(f"{TRACKER}.reset()")
    fr = open_editor(page)
    page.evaluate(f"link(w.seconds,'FLOAT',n,'seconds'); {TRACKER}.captureCanvasState()")
    assert page.evaluate(f"{TRACKER}.undo()") is True
    assert page.evaluate("[n.graph,__app.graph.getNodeById(n.id)===n,__app.graph.getNodeById(n.id).constructor===n.constructor]") == [None, False, True]
    stale = page.evaluate("n.widget('builder_state').value")
    fr.evaluate("document.getElementById('s1_weather').value='in heavy rain';render()")
    fr.click("#bSave")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    state = json.loads(page.evaluate("__app.graph.getNodeById(n.id).widget('builder_state').value"))
    assert state["vals"]["s1_weather"] == "in heavy rain", state["vals"]
    assert page.evaluate("n.widget('builder_state').value") == stale  # nothing went to the node that is in no graph
    assert state["summary"].startswith("t2va · ") and face(page).startswith("Text only · "), (state["summary"], face(page))
    assert page.evaluate("document.querySelectorAll('.node').length") == 1
    assert page.evaluate("__app.graph.getNodeById(n.id).dirty") >= 1
    # a fix asked for after the undo is made on the live node as well
    fix_workflow(page, base, ["prompt"])
    fr = open_editor(page)
    listen(fr)
    page.evaluate(f"link(w.seconds,'FLOAT',n,'seconds'); {TRACKER}.captureCanvasState(); {TRACKER}.undo()")
    fr.click("#wfix_prompt")
    assert wait_fixed(fr)["ok"] is True
    assert link_into(page, "prompt") == [page.evaluate("n.id"), "prompt"]
    close_editor(page, fr)
    # the node is gone from the workflow altogether: nothing is written, the editor says so and stays open with the prompt
    workflow(page, base)
    fr = open_editor(page)
    preview = fr.evaluate("last.plain")
    page.evaluate("__app.graph._nodes.splice(__app.graph._nodes.indexOf(n),1); delete __app.graph._nodes_by_id[n.id]; n.graph=null")
    fr.click("#bSave")
    fr.wait_for_function("!$('saveErr').hidden")
    assert "no longer in the workflow" in fr.evaluate("$('saveErr').textContent") and "copy the prompt" in fr.evaluate("$('saveErr').textContent")
    assert page.evaluate("[!!document.getElementById('h3pb-overlay'),n.widget('builder_state').value]") == [True, json.dumps(NEW)]
    assert fr.evaluate("last.plain") == preview and fr.evaluate("$('outCard').innerText.length") > 20
    close_editor(page, fr)




PNG_1PX = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")
PEOPLE = dict(NEW, ui=dict(NEW["ui"], mode="i2va"), vals=dict(NEW["vals"], subj1_identity="human \u00b7 woman", subj2_identity="human \u00b7 man", subj2_source="Picture 1"))
STAGE_IMG = "(()=>{const e=$('stageImg');return e?e.getAttribute('src'):null})()"


def test_stage_backdrop_from_graph(page, base):
    """The stage of an image mode shows the picture of the Load Image node that feeds the H3 node's first frame, at the
    address ComfyUI serves it; a loader that hands nothing on gives no backdrop; the file name never becomes markup."""
    asked = []
    page.route("**/api/view?**", lambda r: (asked.append(r.request.url), r.fulfill(status=200, content_type="image/png", body=PNG_1PX)))
    workflow(page, base, PEOPLE)
    page.evaluate("w.h3b=make.h3Image(); link(n,'prompt',w.h3b,'prompt'); link(w.pic1,'IMAGE',w.h3b,'first_frame')")
    g = page.evaluate(READ)
    first = [h["inputs"]["first_frame"] for h in g["h3"] if "first_frame" in h["inputs"]]
    assert [x["preview"] for x in first] == ["/api/view?filename=one.png&type=input&subfolder="], g["h3"]
    fr = open_editor(page)
    fr.click("#tabs button[data-t=subjects]")
    assert fr.evaluate(STAGE_IMG) is None or fr.evaluate("$('stageCard').open") is False
    fr.click("#stageCard summary")
    fr.wait_for_function("$('stageImg')&&$('stageImg').naturalWidth>0")
    assert fr.evaluate(STAGE_IMG) == "/api/view?filename=one.png&type=input&subfolder="
    assert fr.evaluate("$('stageImg').getClientRects().length>0&&$('stage').classList.contains('pic')") is True
    assert any(u.endswith("/api/view?filename=one.png&type=input&subfolder=") for u in asked), asked
    assert fr.evaluate("[1,2].map(j=>!!$('stTok'+j))") == [True, True]
    close_editor(page, fr)
    # a picture in a subfolder, with ComfyUI's "[input]" mark
    page.evaluate("w.pic1.widget('image').value='shots/day 1/one.png [input]'")
    fr = open_editor(page)
    fr.click("#tabs button[data-t=subjects]")
    fr.click("#stageCard summary")
    fr.wait_for_function("$('stageImg')&&$('stageImg').naturalWidth>0")
    assert fr.evaluate(STAGE_IMG) == "/api/view?filename=one.png&type=input&subfolder=shots%2Fday%201"
    close_editor(page, fr)
    # a hostile file name stays an address
    page.evaluate(f"w.pic1.widget('image').value={json.dumps(EVIL + '.png')}")
    fr = open_editor(page)
    fr.click("#tabs button[data-t=subjects]")
    fr.click("#stageCard summary")
    fr.wait_for_function("$('stageImg')&&$('stageImg').naturalWidth>0")
    src = fr.evaluate(STAGE_IMG)
    assert src.startswith("/api/view?filename=") and "%3Cimg" in src and not set("<>\"' ") & set(src), src
    assert fr.evaluate("document.querySelectorAll('img').length") == 1 and fr.evaluate("document.querySelectorAll('#panels script').length") == 0
    assert page.evaluate("window.pwned") is None and fr.evaluate("window.pwned") is None
    close_editor(page, fr)
    # a bypassed loader hands the H3 node nothing: no backdrop
    page.evaluate("w.pic1.widget('image').value='one.png'; w.pic1.mode=4")
    fr = open_editor(page)
    fr.click("#tabs button[data-t=subjects]")
    fr.click("#stageCard summary")
    assert fr.evaluate(STAGE_IMG) is None and fr.evaluate("$('stage').classList.contains('pic')") is False
    assert fr.evaluate("[1,2].map(j=>!!$('stTok'+j))") == [True, True]  # the plain stage


# ---------- the saved-character library: one file in ComfyUI's user data ----------
CHAR_FILE = "h3_prompt_builder_characters.json"
CHAR_ASIDE = "h3_prompt_builder_characters.unreadable.json"
CASTED = {"v": 1, "wording": 2, "ui": {"mode": "t2va", "len": 124, "lenMode": "preset", "shots": 1}, "vary": [],
          "vals": {"subj1_identity": "human · woman", "subj1_hair": "long dark hair", "subj1_position": "on the left",
                   "subj2_identity": "human · man"}}
USERDATA_CALLS = "__api.calls.filter(r=>r.startsWith('/userdata')).map(r=>decodeURIComponent(r.split('?')[0]))"


def chars_editor(page, base=None, before="", timeout=9000):
    """A node with two people, its editor open and the library loaded."""
    if base:
        load(page, base)
        page.evaluate(f"window.n=createNode(); n.configure({{widgets_values:[{json.dumps(json.dumps(CASTED))},0,'x','warn']}})")
    if before:
        page.evaluate(before)
    fr = open_editor(page)
    fr.wait_for_function("CH.ready", timeout=timeout)
    return fr


def save_character(fr, name, j=1):
    fr.click("#tabs button[data-t=subjects]")
    if fr.evaluate("ui.person") != j:
        fr.click(f"#castPick{j}")
    fr.click(f"#castSave{j}")
    fr.fill("#charName", name)
    fr.press("#charName", "Enter")
    fr.wait_for_function("!CH.busy")


def user_file(page, name=CHAR_FILE):
    return page.evaluate("f=>Object.hasOwn(__userData,f)?__userData[f]:null", name)


def test_characters_round_trip_through_user_data(page, base):
    """Inside ComfyUI the library is one file in the user's data folder, read and written by the add-on through
    api.getUserData / api.storeUserData. It is there again in a new editor, and it is no part of the node."""
    fr = chars_editor(page, base)
    assert fr.evaluate("[CH.mode,CH.list.length]") == ["comfy", 0]  # a 404: no file yet
    assert "Kept in ComfyUI's user data" in (fr.click("#tabs button[data-t=subjects]"), fr.click("#castLib1"), fr.inner_text("#charNote"))[2]
    assert user_file(page) is None
    save_character(fr, "Mara")
    text = user_file(page)
    data = json.loads(text)
    assert isinstance(data, dict) and data["app"] == "h3-prompt-builder" and data["v"] == 1, text  # the file is the JSON itself, not a string of it
    assert [(c["name"], c["fields"]) for c in data["characters"]] == [("Mara", {"identity": "human · woman", "hair": "long dark hair"})], text
    assert page.evaluate("Object.keys(__userData)") == [CHAR_FILE] and set(page.evaluate(USERDATA_CALLS)) == {"/userdata/" + CHAR_FILE}
    assert any(r.endswith("?overwrite=true&full_info=false") for r in page.evaluate("__api.calls"))
    # saving the node writes nothing of the library into the workflow
    fr.click("#bSave")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    assert "Mara" not in page.evaluate("n.widget('builder_state').value")
    # a new editor has the character, and applies it
    fr = chars_editor(page)
    assert fr.evaluate("[CH.mode,CH.list.map(c=>c.name)]") == ["comfy", ["Mara"]]
    fr.click("#tabs button[data-t=subjects]")
    fr.click("#castPick2")
    fr.click("#castLib2")
    fr.click("#charApply0")
    assert fr.evaluate("['identity','hair','position'].map(a=>v('subj2_'+a))") == ["human · woman", "long dark hair", "(none)"]
    fr.click("#charDel0")
    fr.wait_for_function("!CH.busy")
    assert json.loads(user_file(page))["characters"] == []
    fr.click("#charUndo")
    fr.wait_for_function("!CH.busy")
    assert [c["name"] for c in json.loads(user_file(page))["characters"]] == ["Mara"]


def test_characters_fall_back_when_user_data_fails(page, base):
    """No user data to reach (the server fails, an older ComfyUI has no such calls, the network drops): the library works from
    this browser's storage and says so; nothing is lost, and it moves to the user data once that answers again."""
    rejections = []
    page.on("console", lambda m: rejections.append(m.text) if m.type == "error" and "Uncaught" in m.text else None)
    local = "JSON.parse(localStorage.getItem('h3pb.characters.comfy-fallback')||'{\"characters\":[]}').characters.map(c=>c.name)"
    # the server answers 500
    fr = chars_editor(page, base, "window.__apiFail=true")
    assert fr.evaluate("CH.mode") == "local"
    save_character(fr, "Ada")
    assert "this browser only" in fr.inner_text("#charNote") and "could not be reached" in fr.inner_text("#charNote")
    assert user_file(page) is None and page.evaluate(local) == ["Ada"]
    close_editor(page, fr)
    # an older ComfyUI: no getUserData / storeUserData at all. Answered at once, not after a wait
    fr = chars_editor(page, None, "void (window.__apiFail=false, window.__get=__api.getUserData, window.__store=__api.storeUserData, delete __api.getUserData, delete __api.storeUserData)", timeout=2500)
    assert fr.evaluate("[CH.mode,CH.list.map(c=>c.name)]") == ["local", ["Ada"]] and user_file(page) is None
    close_editor(page, fr)
    # user data answers again: what the browser kept moves there
    fr = chars_editor(page, None, "void (__api.getUserData=__get, __api.storeUserData=__store)")
    fr.wait_for_function("!CH.busy")
    assert fr.evaluate("[CH.mode,CH.list.map(c=>c.name)]") == ["comfy", ["Ada"]]
    assert [c["name"] for c in json.loads(user_file(page))["characters"]] == ["Ada"] and page.evaluate(local) == []
    # a save that the server refuses, then one the network drops: kept in the browser, said plainly
    for n, (how, name) in enumerate((("window.__apiFail=true", "Bea"), ("void (__api.fetchApi=()=>Promise.reject(new TypeError('Failed to fetch')))", "Cy"))):
        if n:
            close_editor(page, fr)
            page.evaluate("window.__apiFail=false")
            fr = chars_editor(page)
            fr.wait_for_function("!CH.busy")
            assert fr.evaluate("CH.mode") == "comfy" and [c["name"] for c in json.loads(user_file(page))["characters"]] == ["Ada", "Bea"]
        page.evaluate(how)
        save_character(fr, name, 2)
        fr.wait_for_function("CH.mode==='local'")
        assert "this browser only" in fr.inner_text("#charNote") and name in fr.evaluate("CH.list.map(c=>c.name)")
        assert name in page.evaluate(local) and name not in user_file(page)
    assert rejections == [], rejections


def test_forged_character_messages_touch_one_file(page, base):
    """The editor never names a file and the add-on never takes one: whatever a message says, only the characters file (and
    the copy of an unreadable one) is read or written, and only a well-formed list is stored."""
    fr = chars_editor(page, base, "__userData['comfy.settings.json']='{\"secret\":1}'; __userData['workflows/mine.json']='W'")
    save_character(fr, "Mara")
    kept = user_file(page)
    fr.evaluate("window.__got=[]; addEventListener('message',e=>{if(e.data&&e.data.type==='h3pb:chars')__got.push(e.data)})")

    def forge(msg, n=1):
        k = fr.evaluate("__got.length")
        fr.evaluate("m=>parent.postMessage(m,location.origin)", msg)
        fr.wait_for_function("k=>__got.length>=k", arg=k + n)
        return fr.evaluate("__got[__got.length-1]")

    for extra in ({"file": "comfy.settings.json"}, {"name": "../default/comfy.settings.json", "path": "workflows/mine.json", "op": "comfy.settings.json"}):
        got = forge({"type": "h3pb:chars:get", **extra})
        assert got["ok"] is True and got["text"] == kept and "secret" not in json.dumps(got), got
    man = {"identity": "human · man"}
    got = forge({"type": "h3pb:chars:put", "n": 77, "file": "comfy.settings.json", "name": "workflows/mine.json", "backup": "comfy.settings.json",
                 "list": [{"name": "X", "evil": "e", "t": "soon", "fields": {**man, "position": "on the left", "evil": {"a": 1}}}]})
    assert got["ok"] is True and got["n"] == 77
    assert json.loads(user_file(page))["characters"] == [{"name": "X", "t": 0, "fields": man}]
    assert page.evaluate("[__userData['comfy.settings.json'],__userData['workflows/mine.json'],Object.keys(__userData).length]") == ['{"secret":1}', "W", 3]
    kept = user_file(page)
    for bad in ("abc", None, {"0": {"name": "X", "fields": man}}, [{"name": "X", "fields": man}] * 201, [{"name": "X", "fields": man}, "junk"],
                [{"name": 5, "fields": man}], [{"name": "X"}], [{"name": "X", "fields": {"identity": 7}}], [{"name": "X", "fields": {"hair": "red"}}],
                [{"name": "X", "fields": {**man, "hair": "h" * 201}}], [{"name": "N" * 500, "fields": man}],
                [{"name": f"c{i}", "fields": {**man, "hair": "h" * 200, "attire": "a" * 200, "state": "s" * 200, "prop": "p" * 200,
                                               "appearance": "a" * 200, "mood": "m" * 200, "marks": "k" * 200}} for i in range(200)]):
        got = forge({"type": "h3pb:chars:put", "n": 5, "list": bad})
        assert got["ok"] is False and user_file(page) == kept, str(bad)[:80]
    # the copy of an unreadable file goes to its own fixed name, nowhere else
    assert forge({"type": "h3pb:chars:put", "n": 6, "backup": True, "list": []})["ok"] is True
    assert user_file(page, CHAR_ASIDE) == kept and json.loads(user_file(page))["characters"] == []
    assert sorted(page.evaluate("Object.keys(__userData)")) == sorted([CHAR_FILE, CHAR_ASIDE, "comfy.settings.json", "workflows/mine.json"])
    assert set(page.evaluate(USERDATA_CALLS)) == {"/userdata/" + CHAR_FILE, "/userdata/" + CHAR_ASIDE}
    # only the editor's own window is heard: not a frame inside it
    kept = user_file(page)
    fr.evaluate("""(()=>{const f=document.createElement('iframe');
      f.srcdoc="<script>top.postMessage({type:'h3pb:chars:put',n:9,list:[{name:'Evil',fields:{identity:'x'}}]},'*')</"+"script>";document.body.append(f)})()""")
    page.wait_for_timeout(300)
    assert user_file(page) == kept


def test_unreadable_characters_file_is_set_aside(page, base):
    """A characters file that is not what the editor wrote never keeps the editor shut and is not written over unseen."""
    for bad in ("{oops", "x" * (5 * 1024 * 1024)):
        load(page, base)
        page.evaluate("([f,t,st])=>{__userData[f]=t; window.n=createNode(); n.configure({widgets_values:[st,0,'x','warn']})}", [CHAR_FILE, bad, json.dumps(CASTED)])
        fr = chars_editor(page)
        fr.click("#tabs button[data-t=subjects]")
        fr.click("#castLib1")
        assert fr.evaluate("[CH.mode,CH.list.length,last.plain.length>0]") == ["comfy", 0, True]
        assert "could not be read" in fr.inner_text("#charBad") and user_file(page) == bad
        assert fr.evaluate("$('charBadDl').hidden") is (len(bad) > 4 * 1024 * 1024)  # too big to hand to the editor: no copy to download there
        save_character(fr, "Ada")
        assert user_file(page, CHAR_ASIDE) == bad and [c["name"] for c in json.loads(user_file(page))["characters"]] == ["Ada"]
        save_character(fr, "Bea", 2)
        assert user_file(page, CHAR_ASIDE) == bad and len(json.loads(user_file(page))["characters"]) == 2  # set aside once


# ---------- the prompt card: the saved prompt at a glance, on the node and in an app ----------
REF = {"v": 1, "wording": 2, "ui": {"mode": "ref2va", "len": 124, "lenMode": "preset", "shots": 1},
       "vals": {"subj1_identity": "the woman"}, "vary": [], "summary": "ref2va · 5.17s · 1 shot(s) · 1 subject(s)",
       "preview": "subject_definitions:\n<Subject 1> is the woman in <Picture 1>, in a long red wool coat.\n\nsummary:\n"
                  "[reference generation] The target video shows <Subject 1> walking through a misty pine forest at dawn, "
                  "in one slow tracking shot.\n\ndetailed_description:\n[Shot 1] 0.00 to 5.17 seconds: she walks",
       "warnings": 0}
PANEL = "document.querySelector('.node .h3pb-face')"
FRAMES = "new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(1)))))"


def card_node(page, base, state=REF):
    """One builder node holding `state`: window.n."""
    load(page, base)
    page.evaluate("st=>{window.n=createNode(); n.configure({widgets_values:[JSON.stringify(st),0,'x','warn']})}", state)


def card_state(page, state):
    page.evaluate("st=>n.configure({widgets_values:[JSON.stringify(st),0,'x','warn']})", state)


def headline(page):
    return page.evaluate(f"{PANEL}.querySelector('.h3pb-s').textContent")


def test_card_headline_is_in_plain_words(page, base):
    """The saved summary is the editor's short code line. The card says the same in the editor's own words."""
    card_node(page, base)
    for summary, want in [
        ("ref2va · 5.17s · 1 shot(s) · 1 subject(s)", "Full reference · 5.17 s · 1 shot · 1 subject"),
        ("i2va · 10.13s · 2 shot(s) · 0 subject(s)", "First frame · 10.13 s · 2 shots · no subjects"),
        ("t2va · 5.17s · 3 shot(s) · 2 subject(s) · 4 vary", "Text only · 5.17 s · 3 shots · 2 subjects · 4 vary per run"),
        ("fl2va · 20.04s · 1 shot(s) · 1 subject(s)", "First + last · 20.04 s · 1 shot · 1 subject"),
        ("l2va · 5s · 1 shot(s) · 0 subject(s)", "Last frame · 5 s · 1 shot · no subjects"),
        # what the card does not know is shown as it was saved
        ("zz9 · about 5s · 1 shot(s) · hello", "zz9 · about 5s · 1 shot · hello"),
        ("one of a kind", "one of a kind"),
        ("", "Saved settings"),
        (7, "Saved settings"),
        ({"a": 1}, "Saved settings"),
    ]:
        card_state(page, dict(REF, summary=summary))
        assert headline(page) == want, (summary, headline(page))
    card_state(page, {k: v for k, v in REF.items() if k != "summary"})
    assert headline(page) == "Saved settings"
    # the name of the mode stands on its own, so an app can show it as the card's title
    card_state(page, REF)
    assert page.evaluate(f"{PANEL}.querySelector('.h3pb-s .h3pb-m').textContent") == "Full reference"
    assert page.evaluate(f"{PANEL}.querySelector('.h3pb-s .h3pb-f').textContent") == "5.17 s · 1 shot · 1 subject"


def test_card_names_modes_as_the_editor_does(page, base):
    card_node(page, base)
    fr = open_editor(page)
    modes = fr.evaluate("MODES")
    close_editor(page, fr)
    assert len(modes) == 5, modes
    for code, name in modes:
        card_state(page, dict(REF, summary=f"{code} · 5.17s · 1 shot(s) · 1 subject(s)"))
        assert page.evaluate(f"{PANEL}.querySelector('.h3pb-m').textContent") == name, (code, name)


def test_card_warnings_sit_beside_the_headline(page, base):
    card_node(page, base, dict(REF, warnings=3))
    assert page.evaluate(f"{PANEL}.querySelector('.h3pb-w').textContent") == "3 warnings"
    assert "warning" not in headline(page)
    card_state(page, dict(REF, warnings=1))
    assert page.evaluate(f"{PANEL}.querySelector('.h3pb-w').textContent") == "1 warning"
    for none in (0, "many", None, -2):
        card_state(page, dict(REF, warnings=none))
        assert page.evaluate(f"{PANEL}.querySelector('.h3pb-w')") is None, none


def excerpt(page):
    return page.evaluate(f"""(()=>{{const p={PANEL}.querySelector('.h3pb-p');
      return {{keys:[...p.querySelectorAll('.h3pb-k')].map(e=>e.textContent), tags:[...p.querySelectorAll('.h3pb-t')].map(e=>e.textContent),
               text:p.textContent, shown:p.innerText, kinds:[...new Set([...p.querySelectorAll('*')].map(e=>e.tagName))].sort()}}}})()""")


def test_card_excerpt_picks_out_sections_and_labels(page, base):
    """The start of the prompt, with the prompt's own section names and its <Subject 1> / [Shot 1] labels picked out."""
    card_node(page, base)
    got = excerpt(page)
    assert got["keys"] == ["subject definitions", "summary", "detailed description"], got
    assert got["tags"] == ["<Subject 1>", "<Picture 1>", "<Subject 1>", "[Shot 1]"], got
    assert "is the woman in <Picture 1>, in a long red wool coat." in got["text"], got
    assert "[reference generation] The target video shows <Subject 1> walking" in got["text"], got
    assert got["kinds"] == ["SPAN"], got
    # on a node the few lines there are go to the prompt's words, not to its section names
    assert "subject definitions" not in got["shown"] and got["shown"].startswith("<Subject 1> is the woman"), got
    # the older layout has a section's text on the line of its name
    card_state(page, dict(REF, preview="subject_definitions: <Subject 1> is a fox.\nsummary: [text to video] A fox runs.\nretention_analysis: N/A"))
    got = excerpt(page)
    assert got["keys"] == ["subject definitions", "summary", "retention analysis"], got
    assert got["shown"].startswith("<Subject 1> is a fox. [text to video] A fox runs."), got
    # the editor saves the first 240 characters: a section name that the cut left in two, or with nothing under it, is not shown
    for tail in ("retention_analy", "retention_analysis:"):
        cut = "summary:\n" + "w" * (240 - 11 - len(tail)) + "\n\n" + tail
        assert len(cut) == 240
        card_state(page, dict(REF, preview=cut))
        got = excerpt(page)
        assert got["keys"] == ["summary"] and "retention" not in got["text"] and got["text"].endswith("w …"), (tail, got)
    card_state(page, dict(REF, preview="summary:\nA fox runs.\n\nretention_analysis:"))  # not cut: it is what the prompt says
    assert excerpt(page)["keys"] == ["summary", "retention analysis"]
    # a line that only looks like a section name is the user's own text
    card_state(page, dict(REF, preview="note: keep it short\nsummary_of_it: x\nFor the target video, at 0.00 seconds"))
    got = excerpt(page)
    assert got["keys"] == [] and "note: keep it short" in got["shown"] and "summary_of_it: x" in got["shown"], got


def test_card_excerpt_is_text_only(page, base):
    """A saved prompt is somebody's text: nothing in it becomes part of the page."""
    evil = "<img src=x onerror=window.pwned=1><script>window.pwned=2</script><Subject 1><b>bold</b>\nsummary:\n<style>*{display:none}</style>[Shot 1]"
    card_node(page, base, dict(REF, preview=evil, summary=EVIL))
    got = excerpt(page)
    assert got["kinds"] == ["SPAN"], got
    assert "<img src=x onerror=window.pwned=1>" in got["text"] and "<b>bold</b>" in got["text"] and "<style>*{display:none}</style>" in got["text"], got
    assert got["tags"] == ["<Subject 1>", "[Shot 1]"], got
    assert EVIL in headline(page)
    assert page.evaluate(f"{PANEL}.querySelectorAll('img, script, b, style').length") == 0
    assert page.evaluate("window.pwned") is None
    # a preview that is not text, or is missing, leaves the excerpt empty
    for bad in (7, {"a": 1}, ["x"], None):
        card_state(page, dict(REF, preview=bad))
        assert excerpt(page)["text"] == "", bad
    # a preview the editor cut at its limit says that there is more
    card_state(page, dict(REF, preview="word " * 48))
    assert len("word " * 48) == 240 and excerpt(page)["text"].endswith("word …")
    card_state(page, dict(REF, preview="word " * 20))
    assert excerpt(page)["text"].endswith("word")


LINES = f"""(()=>{{const f={PANEL}, x=f.querySelector('.h3pb-p .h3pb-x'), line=parseFloat(getComputedStyle(x).lineHeight);
  const fr=f.getBoundingClientRect(), xr=x.getBoundingClientRect(), cs=getComputedStyle(f);
  return {{lines:xr.height/line, below:xr.bottom-(fr.bottom-parseFloat(cs.paddingBottom)-parseFloat(cs.borderBottomWidth)), height:fr.height}}}})()"""


def test_card_shows_whole_lines_only(page, base):
    """Whatever height ComfyUI gives the card, the excerpt is a whole number of lines that ends inside it."""
    card_node(page, base, dict(REF, preview="The quick brown fox jumps over the lazy dog by the river. " * 4))
    seen = {}
    for h in (74, 83, 90, 99, 106, 140, 240):
        page.evaluate(f"{PANEL}.style.height='{h}px'")
        page.evaluate(FRAMES)
        m = page.evaluate(LINES)
        assert abs(m["height"] - h) < 0.5, (h, m)
        assert m["lines"] >= 1 and abs(m["lines"] - round(m["lines"])) < 0.02, (h, m)
        assert m["below"] <= 0.5, (h, m)
        seen[h] = round(m["lines"])
    assert seen[74] < seen[106] < seen[240], seen
    # more room than the words need: the lines the words take, and no more
    card_state(page, dict(REF, preview="Just one short line."))
    page.evaluate(FRAMES)
    assert round(page.evaluate(LINES)["lines"]) == 1
    # and back again when the prompt grows
    card_state(page, dict(REF, preview="The quick brown fox jumps over the lazy dog by the river. " * 4))
    page.evaluate(FRAMES)
    assert round(page.evaluate(LINES)["lines"]) == seen[240], (page.evaluate(LINES), seen)


def test_card_has_a_height_of_its_own_where_comfyui_gives_none(page, base):
    """Nodes 2.0 lays a node out by what is in it (frontend 1.59: WidgetGrid.vue gives a DOM widget an "auto" row, which
    stretches when the node is made taller). There the card asks for three lines of the prompt however long the prompt is,
    takes more when the node is made taller, and gives the room back when it is made smaller again."""
    card_node(page, base, dict(REF, preview="The quick brown fox jumps over the lazy dog by the river. " * 4))
    page.evaluate(FRAMES)
    own = page.evaluate(LINES)
    assert round(own["lines"]) == 3 and own["below"] <= 0.5, own
    page.evaluate(f"""(()=>{{const row=document.createElement('div');row.id='row';row.style.cssText='display:flex;flex-direction:column;height:200px';
      document.querySelector('.node').append(row);row.append({PANEL});{PANEL}.style.flex='1 1 0%'}})()""")
    page.evaluate(FRAMES)
    tall = page.evaluate(LINES)
    assert tall["height"] == 200 and round(tall["lines"]) == 5 and tall["below"] <= 0.5, tall
    page.evaluate("document.getElementById('row').style.height='auto'")
    page.evaluate(FRAMES)
    back = page.evaluate(LINES)
    assert abs(back["height"] - own["height"]) < 0.5 and round(back["lines"]) == 3, (back, own)
    # a prompt of one line asks for one line
    card_state(page, dict(REF, preview="Just one short line."))
    page.evaluate(FRAMES)
    one = page.evaluate(LINES)
    assert round(one["lines"]) == 1 and one["height"] < own["height"], (one, own)


def test_panel_is_listed_as_prompt(page, base):
    """ComfyUI's App Mode lists an input by its label, then its name. The name stays: saved apps point at it."""
    load(page, base)
    got = page.evaluate("(()=>{const n=createNode();const w=n.widgets.find(x=>x.element);return [w.name,w.label]})()")
    assert got == ["h3pb_summary", "Prompt"], got


def into_app(page, kind="app-mode-widget-item"):
    """What ComfyUI's App Mode does with a DOM widget (frontend 1.59: AppModeWidgetList.vue, WidgetDOM.vue): the element
    moves out of the node into the app's list of inputs. window.card is the card, window.item its place in the list."""
    page.evaluate("""kind=>{window.card=document.querySelector('.h3pb-face');
      const item=document.createElement('div'); item.dataset.testid=kind; item.style.cssText='width:302px';
      const slot=document.createElement('div'); slot.style.cssText='display:flex;flex-direction:column;padding:4px 12px';
      item.append(slot); document.body.append(item); slot.replaceChildren(card); window.item=item}""", kind)


def test_card_knows_when_it_is_in_an_app(page, base):
    card_node(page, base)
    assert page.evaluate(f"{PANEL}.dataset.ctx") == "node"
    for kind in ("app-mode-widget-item", "builder-widget-item"):
        into_app(page, kind)
        assert page.evaluate("card.dataset.ctx") == "app", kind
        page.evaluate("document.querySelector('.node').append(card); item.remove()")
        assert page.evaluate("card.dataset.ctx") == "node", kind
    # the app's list of inputs is marked three ways (each input: a test id and its key; the list: a test id). Any one is
    # enough, should a later ComfyUI drop another.
    for mark in ("item.dataset.widgetKey='1:h3pb_summary'", "item.dataset.testid='linear-widgets'"):
        page.evaluate(f"(()=>{{const item=document.createElement('div');{mark};document.body.append(item);item.append(card);window.item=item}})()")
        assert page.evaluate("card.dataset.ctx") == "app", mark
        page.evaluate("document.querySelector('.node').append(card); item.remove()")
        assert page.evaluate("card.dataset.ctx") == "node", mark


def test_card_in_an_app_has_its_own_edit_button(page, base):
    card_node(page, base)
    # on a node the button under the card is ComfyUI's, and the card shows none of its own
    assert page.evaluate(f"(()=>{{const b={PANEL}.querySelector('button');return !!b&&b.getClientRects().length===0}})()")
    into_app(page)
    btn = page.locator(".h3pb-face button")
    assert btn.is_visible() and btn.inner_text().strip() == "Edit prompt"
    assert 30 <= btn.bounding_box()["height"] <= 34, btn.bounding_box()
    # a real button: the keyboard reaches it, and it opens the editor once
    btn.focus()
    page.keyboard.press("Enter")
    fr = builder_frame(page)
    assert page.evaluate("document.querySelectorAll('#h3pb-overlay').length") == 1
    close_editor(page, fr)
    # a click anywhere on the card does the same
    page.click(".h3pb-face .h3pb-s")
    close_editor(page, builder_frame(page))
    # an empty card has the button too: it is the way in
    load(page, base)
    page.evaluate("window.n=createNode()")
    into_app(page)
    assert page.locator(".h3pb-face button").is_visible() and "No prompt yet" in page.evaluate("card.innerText")
    # on a phone ComfyUI's own inputs are 40 px tall
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.locator(".h3pb-face button").bounding_box()["height"] >= 40


def test_card_in_an_app_has_room_for_the_prompt(page, base):
    card_node(page, base)
    into_app(page)
    page.evaluate(FRAMES)
    got = page.evaluate("""(()=>{const p=card.querySelector('.h3pb-p'), box=e=>e.getBoundingClientRect();
      return {keys:[...p.querySelectorAll('.h3pb-k')].filter(e=>e.getClientRects().length).map(e=>e.textContent), more:p.classList.contains('h3pb-more'),
              over:p.scrollHeight>p.clientHeight+1, stacked:box(card.querySelector('.h3pb-m')).bottom<=box(card.querySelector('.h3pb-f')).top+0.5,
              sources:card.querySelector('.h3pb-l').getClientRects().length, lines:p.clientHeight/parseFloat(getComputedStyle(p).lineHeight)}})()""")
    assert got["keys"] == ["subject definitions", "summary", "detailed description"], got  # the section names are shown here
    assert got["stacked"], got  # the mode is the card's title, the figures stand under it
    assert got["sources"] == 0, got  # "this node" says nothing in an app
    assert got["lines"] >= 6 and got["over"] and got["more"], got  # more of the prompt than on a node; a long one fades out
    # a short prompt has nothing to fade
    card_state(page, dict(REF, preview="summary:\nA fox runs."))
    page.evaluate(FRAMES)
    assert page.evaluate("card.querySelector('.h3pb-p').classList.contains('h3pb-more')") is False
    # back on a node it is the short card again
    page.evaluate("document.querySelector('.node').append(card); item.remove()")
    card_state(page, REF)
    page.evaluate(FRAMES)
    assert page.evaluate("card.querySelector('.h3pb-k').getClientRects().length") == 0
    assert page.evaluate("card.querySelector('.h3pb-l').getClientRects().length") == 1


def test_card_in_an_app_names_a_wired_source(page, base):
    """A length or a size that comes from another node is said in an app too: it is why the editor's own figure is not the one used."""
    workflow(page, base, REF)
    page.evaluate("link(w.seconds,0,n,'seconds')")
    into_app(page)
    assert page.evaluate("card.querySelector('.h3pb-l').getClientRects().length") == 1
    assert "'Float (Duration)' (seconds input)" in page.evaluate("card.querySelector('.h3pb-l').innerText")


def test_sources_line_is_kept_true_without_a_redraw(page, base):
    """Under ComfyUI's Nodes 2.0, and in an app, the canvas never draws the node (no onDrawForeground): the card looks for itself."""
    load(page, base)
    page.evaluate("""(()=>{window.__timers=new Set();const si=window.setInterval,ci=window.clearInterval;
      window.setInterval=(...a)=>{const id=si(...a);__timers.add(id);return id};window.clearInterval=id=>{__timers.delete(id);ci(id)}})()""")
    page.evaluate(f"window.w=h3Workflow(); window.n=w.builder; n.configure({{widgets_values:[{json.dumps(json.dumps(REF))},0,'x','warn']}})")
    page.evaluate("link(w.seconds,0,n,'seconds')")
    line = "document.querySelector('.h3pb-face .h3pb-l').textContent"
    assert "'Float (Duration)' (seconds input)" in page.evaluate(line)
    # a source renamed: no connection event reaches the builder's node
    page.evaluate("w.seconds.title='Clip seconds'")
    page.wait_for_function(line + ".includes(\"'Clip seconds' (seconds input)\")", timeout=5000)
    # a source bypassed hands nothing on, as when queued
    page.evaluate("w.seconds.mode=4")
    page.wait_for_function(line + ".includes('length: this node')", timeout=5000)
    assert page.evaluate("document.querySelector('.h3pb-face').classList.contains('h3pb-wired')") is False
    # moved into an app's list of inputs the card is right at once, not a moment later
    page.evaluate("w.seconds.mode=0; w.seconds.title='Seconds'")
    into_app(page)
    assert "'Seconds' (seconds input)" in page.evaluate(line)
    # a card that is on no page looks at nothing, and starts again when it is back
    assert page.evaluate("__timers.size") == 1
    page.evaluate("card.remove()")
    assert page.evaluate("__timers.size") == 0
    page.evaluate("document.querySelector('.node').append(card)")
    assert page.evaluate("__timers.size") == 1


def test_empty_and_unreadable_cards_say_what_to_do(page, base):
    load(page, base)
    page.evaluate("window.n=createNode()")
    text = page.evaluate(f"{PANEL}.innerText")
    assert "No prompt yet" in text and "Open the editor to set things up." in text, text
    assert page.evaluate(f"{PANEL}.querySelector('.h3pb-p')") is None
    page.evaluate("n.configure({widgets_values:['{oops',0,'x','warn']})")
    text = page.evaluate(f"{PANEL}.innerText")
    assert "builder_state isn't valid JSON" in text and "press Save" in text, text


# ---------- the editor's window ----------
ON = "document.getElementById('h3pb-overlay')?.classList.contains('h3pb-on')===true"
# the settings the editor asks ComfyUI for are kept back until __release(): window.__asked says that it has asked
HOLD = """(()=>{const f=__api.fetchApi.bind(__api); window.__asked=false; window.__hold=new Promise(r=>window.__release=r);
  __api.fetchApi=async(route,o)=>{if(route==='/h3pb/config'){window.__asked=true;await window.__hold}return f(route,o)}})()"""
# the window has stopped moving (its waiting mark pulses for as long as it is shown, and is not asked)
STILL = "Promise.all(['#h3pb-overlay','#h3pb-overlay .h3pb-win'].flatMap(s=>document.querySelector(s).getAnimations()).map(a=>a.finished)).then(()=>1)"
EDIT = "n.widgets.find(x=>x.type==='button').callback()"


def test_editor_opens_in_comfyuis_theme(page, base):
    """ComfyUI's page is light or dark. The editor, left on its "auto" theme, follows the page and not the system."""
    for bg, want, system in (("rgb(23, 23, 24)", "dark", "light"), ("#ffffff", "light", "dark"), ("#202020", "dark", "light"), ("rgb(233, 233, 233)", "light", "dark")):
        page.emulate_media(color_scheme=system)
        card_node(page, base)
        page.evaluate("bg=>{document.body.style.background=bg}", bg)
        fr = open_editor(page)
        assert page.evaluate("document.getElementById('h3pb-overlay').dataset.theme") == want, bg
        assert fr.evaluate("document.documentElement.dataset.theme") == want, bg
        assert fr.evaluate("theme") == "auto", bg  # the editor's own setting is not touched
        dark = fr.evaluate("(()=>{const [r,g,b]=getComputedStyle(document.body).backgroundColor.match(/[\\d.]+/g).map(Number);return r+g+b<384})()")
        assert dark is (want == "dark"), bg
        close_editor(page, fr)
    # a page that does not say (no background of its own) leaves the editor to the system's setting, as before
    card_node(page, base)
    fr = open_editor(page)
    assert page.evaluate("document.getElementById('h3pb-overlay').dataset.theme") is None
    assert fr.evaluate("document.documentElement.dataset.theme") == "auto"
    # light or dark chosen in the editor itself wins over ComfyUI's
    fr.click("#themeBtn")
    assert fr.evaluate("theme") == "light"
    close_editor(page, fr)
    page.evaluate("document.body.style.background='rgb(23, 23, 24)'")
    fr = open_editor(page)
    assert fr.evaluate("document.documentElement.dataset.theme") == "light"
    assert page.evaluate("document.getElementById('h3pb-overlay').dataset.theme") == "light"  # the window waits in that colour too


def test_editor_window_shows_when_the_editor_is_ready(page, base):
    """No flash of an empty or a half-set page: the window shows a waiting mark until the editor has the node's settings."""
    card_node(page, base)
    page.evaluate(HOLD)
    page.evaluate(EDIT)
    page.wait_for_function("window.__asked")  # the editor has loaded and asked for its settings
    page.wait_for_timeout(300)
    got = page.evaluate("""(()=>{const o=document.getElementById('h3pb-overlay'), f=o.querySelector('iframe'), w=o.querySelector('.h3pb-wait');
      return {on:o.classList.contains('h3pb-on'), frame:getComputedStyle(f).opacity, wait:!!w&&w.getClientRects().length>0&&getComputedStyle(w).visibility,
              role:o.getAttribute('role'), modal:o.getAttribute('aria-modal')}})()""")
    assert got == {"on": False, "frame": "0", "wait": "visible", "role": "dialog", "modal": "true"}, got
    page.evaluate("__release()")
    page.wait_for_function(ON)
    page.wait_for_function("getComputedStyle(document.querySelector('#h3pb-overlay iframe')).opacity==='1'")
    assert page.evaluate("(()=>{const w=document.querySelector('#h3pb-overlay .h3pb-wait');return !w||getComputedStyle(w).visibility==='hidden'||w.getClientRects().length===0})()")
    fr = builder_frame(page)
    assert fr.evaluate("document.hasFocus()")  # and the keyboard is in the editor
    close_editor(page, fr)


def test_editor_window_can_always_be_closed(page, base):
    """An editor page that never answers (not found, or cut off) must not shut ComfyUI behind its window."""
    card_node(page, base)
    page.route("**/builder.html*", lambda r: r.fulfill(status=404, content_type="text/plain", body="404: Not Found"))
    page.evaluate(EDIT)
    page.wait_for_selector("#h3pb-overlay iframe", state="attached")
    page.keyboard.press("Escape")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    # a click beside the window does the same
    page.evaluate(EDIT)
    page.wait_for_selector("#h3pb-overlay iframe", state="attached")
    page.mouse.click(4, 4)
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    # left alone, the window shows what did arrive: not a waiting mark for ever
    page.evaluate(EDIT)
    page.wait_for_function(ON, timeout=5000)
    page.keyboard.press("Escape")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    # before the editor has the settings there is nothing to lose: Escape closes without a question
    page.unroute("**/builder.html*")
    asked = []
    page.on("dialog", lambda d: asked.append(d.message))
    page.evaluate(HOLD)
    page.evaluate(EDIT)
    page.wait_for_function("window.__asked")
    page.keyboard.press("Escape")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    page.evaluate("__release()")
    page.wait_for_timeout(200)
    assert asked == [] and page.evaluate("!document.getElementById('h3pb-overlay')")


def test_editor_window_fades_out_and_opens_again_at_once(page, base):
    card_node(page, base)
    fr = open_editor(page)
    page.wait_for_function(ON)
    page.evaluate("""(()=>{window.__seen=[];new MutationObserver(()=>{const o=document.getElementById('h3pb-overlay');__seen.push(o?o.className:'gone')})
      .observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['class']})})()""")
    fr.click("#bCancel")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    seen = page.evaluate("__seen")
    assert any("h3pb-out" in s for s in seen) and seen[-1] == "gone", seen
    # opened again while the last window is still on its way out: one window, the new one
    fr = open_editor(page)
    page.evaluate("""new MutationObserver((_,mo)=>{const o=document.getElementById('h3pb-overlay');
      if(o&&o.classList.contains('h3pb-out')){mo.disconnect();window.__old=o;n.widgets.find(x=>x.type==='button').callback()}})
      .observe(document.body,{subtree:true,attributes:true,attributeFilter:['class']})""")
    fr.click("#bCancel")
    page.wait_for_function("window.__old&&!__old.isConnected")
    assert page.evaluate("document.querySelectorAll('#h3pb-overlay').length") == 1
    assert page.evaluate("!document.getElementById('h3pb-overlay').classList.contains('h3pb-out')")
    fr = builder_frame(page)
    fr.evaluate("document.getElementById('s1_weather').value='in heavy rain';render()")
    fr.click("#bSave")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    assert json.loads(page.evaluate("n.widget('builder_state').value"))["vals"]["s1_weather"] == "in heavy rain"
    # someone who asked for less motion gets none: the window is gone at once
    page.emulate_media(reduced_motion="reduce")
    fr = open_editor(page)
    page.evaluate("__seen.length=0")
    fr.click("#bCancel")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    assert not any("h3pb-out" in s for s in page.evaluate("__seen")), page.evaluate("__seen")


def test_focus_goes_back_to_where_the_editor_was_opened(page, base):
    card_node(page, base)
    into_app(page)
    page.locator(".h3pb-face button").focus()
    page.keyboard.press("Enter")
    close_editor(page, builder_frame(page))
    assert page.evaluate("document.activeElement===card.querySelector('button')")
    # a Save draws the card anew: the focus is on its new button
    page.keyboard.press("Enter")
    fr = builder_frame(page)
    fr.click("#bSave")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    assert page.evaluate("document.activeElement===card.querySelector('button')")
    # opened from ComfyUI's canvas, where nothing on the page had the focus, nothing is given it
    page.evaluate("document.activeElement.blur()")
    close_editor(page, open_editor(page))
    assert page.evaluate("document.activeElement===document.body")


def test_editor_fills_a_phone_screen(page, base):
    card_node(page, base)
    fr = open_editor(page)
    box = page.evaluate("(()=>{const r=document.querySelector('#h3pb-overlay iframe').getBoundingClientRect();return [r.width,r.height,innerWidth,innerHeight]})()")
    assert box[0] < box[2] and box[1] < box[3], box  # a window on a desk
    close_editor(page, fr)
    page.set_viewport_size({"width": 390, "height": 844})
    fr = open_editor(page)
    page.evaluate(STILL)
    box = page.evaluate("(()=>{const r=document.querySelector('#h3pb-overlay iframe').getBoundingClientRect();return [r.width,r.height]})()")
    assert box == [390, 844], box
    assert fr.is_visible("#bSave")


def test_editor_opened_from_an_app_speaks_of_the_app(page, base):
    """Whoever runs an app may never have seen a node: there the editor says Save, and names the app."""
    card_node(page, base)
    fr = open_editor(page)
    assert fr.inner_text("#bSave").strip() == "Save to node" and fr.inner_text(".hdr .sub") == "MiniMax H3 · ComfyUI node"
    close_editor(page, fr)
    into_app(page)
    page.click(".h3pb-face button")
    fr = builder_frame(page)
    assert fr.inner_text("#bSave").strip() == "Save" and fr.inner_text(".hdr .sub") == "MiniMax H3 · ComfyUI app"
    assert "node" not in fr.get_attribute("#bSave", "title").lower()
    fr.evaluate("document.getElementById('s1_weather').value='in heavy rain';render()")
    fr.click("#bSave")
    page.wait_for_function("!document.getElementById('h3pb-overlay')")
    assert json.loads(page.evaluate("n.widget('builder_state').value"))["vals"]["s1_weather"] == "in heavy rain"


if __name__ == "__main__":
    n, errors = 0, []
    root = site()
    try:
        with serve(root) as base, sync_playwright() as p:
            browser = p.chromium.launch()
            for name, fn in list(globals().items()):
                if name.startswith("test_") and callable(fn) and (len(sys.argv) < 2 or any(a in name for a in sys.argv[1:])):
                    page = browser.new_page(viewport={"width": 1400, "height": 950})
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.on("dialog", lambda d: d.accept())
                    fn(page, base)
                    page.close()
                    n += 1
                    print("ok ", name)
            browser.close()
    finally:
        shutil.rmtree(root, ignore_errors=True)
    assert not errors, errors
    print(f"\n{n} tests passed")
