"""js/h3_builder.js inside a stand-in ComfyUI (tests/browser/fake_comfy) that lays files out the way ComfyUI
serves them: /scripts/app.js, /scripts/api.js, /extensions/h3pb/{h3_builder.js,builder.html}.
Needs Playwright:  python tests/browser/test_extension.py"""
import json
import os
import shutil
import sys
import tempfile

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from serve import serve  # noqa: E402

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


WIRED = "length from the length input"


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
    assert "input" not in face(page)
    page.evaluate(link + "('seconds',8)")
    assert "length from the seconds input" in face(page) and WIRED not in face(page) and "size from" not in face(page), face(page)
    page.evaluate(link + "('height',9)")
    assert "length from the seconds input" in face(page) and "size from the width/height inputs" in face(page), face(page)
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


if __name__ == "__main__":
    n, errors = 0, []
    root = site()
    try:
        with serve(root) as base, sync_playwright() as p:
            browser = p.chromium.launch()
            for name, fn in list(globals().items()):
                if name.startswith("test_") and callable(fn):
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
