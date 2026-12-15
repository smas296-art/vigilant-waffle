"""js/h3_builder.js inside a stand-in ComfyUI (tests/browser/fake_comfy) that lays files out the way ComfyUI
serves them: /scripts/app.js, /scripts/api.js, /extensions/h3pb/{h3_builder.js,builder.html}.
Needs Playwright:  python tests/browser/test_extension.py"""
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
    assert st["summary"] in face(page), face(page)


def test_reopen_restores_summary_and_editor(page, base):
    load(page, base)
    page.evaluate(f"window.n=createNode(); n.configure({{widgets_values:[{json.dumps(json.dumps(SAVED))},7,'x','warn']}})")
    text = face(page)
    assert SAVED["summary"] in text and "For the target video" in text, text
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
        assert json.loads(page.evaluate("n.widget('builder_state').value"))["wording"] == 2, what
    # the long title is cut short; the ring and the long chain are named but have no value
    workflow(page, base)
    page.evaluate("w.seconds.title='x'.repeat(300000); link(w.seconds,'FLOAT',n,'seconds')")
    assert len(page.evaluate(READ)["builder"]["inputs"]["seconds"]["title"]) <= 120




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
