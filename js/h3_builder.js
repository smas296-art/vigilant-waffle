// MiniMax H3 Prompt Builder: compact node face + full-screen editor.
// ComfyUI loads every .js in this folder; the editor itself is builder.html next to this file.
import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

const NODE = "H3PromptBuilderUI";
const STATE = "builder_state";
const BUILDER_URL = new URL("./builder.html?embedded=1", import.meta.url).href;
const OVERLAY_ID = "h3pb-overlay";
const FACE_H = 94; // summary, sources line, two lines of preview

function addStyle() {
  if (document.getElementById("h3pb-style")) return;
  const s = document.createElement("style");
  s.id = "h3pb-style";
  s.textContent = `
.h3pb-face{box-sizing:border-box;height:100%;overflow:hidden;cursor:pointer;font:12px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;
  color:var(--input-text,#ddd);background:var(--comfy-input-bg,#222);border:1px solid var(--border-color,#444);border-radius:8px;padding:8px 10px}
.h3pb-face:hover{border-color:#2dd4bf}
.h3pb-face .h3pb-s{font-weight:600}
.h3pb-face .h3pb-w{color:#f0b429;font-weight:600;margin-left:6px}
.h3pb-face .h3pb-l{color:#5eead4;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.h3pb-face .h3pb-p{opacity:.72;margin-top:4px;font:11px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap;word-break:break-word;
  display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.h3pb-face .h3pb-e{opacity:.72;font-style:italic}
#${OVERLAY_ID}{position:fixed;inset:0;z-index:10000;display:grid;place-items:center;background:rgba(0,0,0,.55);
  backdrop-filter:blur(2px);-webkit-backdrop-filter:blur(2px)}
#${OVERLAY_ID} iframe{width:96vw;height:94vh;border:0;border-radius:14px;background:#f5f4f0;box-shadow:0 30px 80px rgba(0,0,0,.6)}`;
  document.head.append(s);
}

const stateWidget = node => (node.widgets ?? []).find(w => w.name === STATE);

function readState(node) {
  const raw = stateWidget(node)?.value;
  try {
    const s = JSON.parse(raw || "{}");
    return s && typeof s === "object" && !Array.isArray(s) ? s : null;
  } catch {
    return null;
  }
}

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

// ---------- the graph around the node: read only, plain data out ----------
// What feeds this node's sockets, where its outputs go, and what is plugged into the MiniMax H3 node. Nothing here changes
// the graph. Names and titles are other people's text: they leave as short strings and are only ever shown with textContent.
const SOCKETS = ["length", "seconds", "width", "height"];
const OUTPUTS = ["prompt", "length_frames", "width", "height", "ref_image_size"];
const H3_TYPES = ["MiniMaxH3ImageToVideo", "MiniMaxH3ReferenceToVideo"];
// the H3 nodes' inputs this add-on cares about (comfy_extras/nodes_minimax_h3.py); autogrow sockets are named "ref_images.ref_image_0"
const H3_INPUT = /^(?:prompt|length|width|height|ref_image_size|first_frame|last_frame|ref_image_\d{1,2}|ref_video_\d{1,2}|ref_video_audio_\d{1,2}|ref_audio_\d{1,2})$/;
const PICTURE_INPUT = /^(?:first_frame|last_frame|ref_image_\d{1,2})$/;
const MAX_HOPS = 8; // reroutes and bypassed nodes followed before giving up on a value
const MAX_SCAN = 5000; // nodes looked at when searching the graph for an H3 node
const MAX_FAN = 32; // links read from one output
const MAX_H3 = 4;
const MUTED = 2, BYPASSED = 4; // LGraphEventMode.NEVER, .BYPASS

const text = x => (typeof x === "string" ? x.slice(0, 120) : "");
const nodeId = x => (typeof x === "number" && Number.isFinite(x)) || (typeof x === "string" && x.length <= 64) ? x : null;
const classOf = n => text(typeof n.comfyClass === "string" ? n.comfyClass : n.type);
const titleOf = n => text(n.title) || classOf(n);
const list = x => (Array.isArray(x) ? x : []);
const slotsOf = x => list(x).map(s => (s && typeof s === "object" ? s : {}));
const graphOf = node => node.graph ?? app.rootGraph ?? app.graph ?? null;

// graph.getLink(id) is the current call; graph.links is a Map in today's frontend and was a plain object before
function linkOf(graph, id) {
  if (id == null || (typeof id !== "number" && typeof id !== "string")) return null;
  let l = typeof graph.getLink === "function" ? graph.getLink(id) : undefined;
  if (l == null && graph.links) l = typeof graph.links.get === "function" ? graph.links.get(id) : graph.links[id];
  return l && typeof l === "object" ? l : null;
}
const nodeOf = (graph, id) => {
  const n = id == null || typeof graph.getNodeById !== "function" ? null : graph.getNodeById(id);
  return n && typeof n === "object" ? n : null;
};

// LiteGraph.isValidConnection, as far as bypassing needs it: same type, a wildcard, or lists that share a type
function typesFit(a, b) {
  if (a === b || a === "*" || b === "*" || a === "" || b === "" || a === 0 || b === 0) return true;
  if (typeof a !== "string" || typeof b !== "string") return false;
  const A = a.toLowerCase().split(","), B = b.toLowerCase().split(",");
  return A.some(x => B.includes(x));
}
// Which input a bypassed node hands on to the given output (the frontend's ExecutableNodeDTO._getBypassSlotIndex): the
// input opposite the output if its type fits, else the first of the wanted type, else the first that fits. -1: none.
function bypassSlot(n, outSlot, want) {
  const ins = slotsOf(n.inputs);
  if (!ins.length) return -1;
  if (want === "*" || want === "") return ins.length > outSlot ? outSlot : 0;
  const outType = slotsOf(n.outputs)[outSlot]?.type, fits = i => typesFit(i.type, outType) && typesFit(i.type, want);
  if (ins[outSlot] && fits(ins[outSlot])) return outSlot;
  const exact = ins.findIndex(i => i.type === want);
  return exact !== -1 ? exact : ins.findIndex(fits);
}

// A number the user typed into a constant node, or null. Only a node that works nothing out counts: nothing plugged into
// it, one output, and a number widget called "value" (ComfyUI's PrimitiveInt / PrimitiveFloat and the like); a
// control_after_generate that is not "fixed" changes the number between runs, so that is not a constant either.
function constantOf(n) {
  if (n.mode != null && n.mode !== 0) return null;
  if (slotsOf(n.inputs).some(i => i.link != null) || list(n.outputs).length !== 1) return null;
  const ws = slotsOf(n.widgets), value = ws.find(w => w.name === "value");
  if (!value || ws.some(w => w !== value && !(w.name === "control_after_generate" && w.value === "fixed"))) return null;
  return typeof value.value === "number" && Number.isFinite(value.value) ? value.value : null;
}

// Whether a number source counts seconds or frames, from what it calls itself; null when nothing says. The output's own
// name is the best evidence, then a FLOAT (frame counts are whole numbers), then the node's title and widget names.
function unitOf(n, outSlot) {
  const out = slotsOf(n.outputs)[outSlot] ?? {};
  if (typeof out.type !== "string" || !/^(?:INT|FLOAT|\*)(?:,|$)/i.test(out.type)) return null;
  const by = s => { const sec = /sec|duration/i.test(s), fr = /frame|length/i.test(s); return sec === fr ? null : sec ? "seconds" : "frames"; };
  return by(text(out.name)) ?? by(text(out.label)) ?? (/^FLOAT$/i.test(out.type) ? "seconds" : null)
    ?? by(text(n.title)) ?? by(slotsOf(n.widgets).slice(0, 8).map(w => text(w.name)).join(" "));
}

// The picture a Load Image node holds, as the address ComfyUI serves it at ("sub/name.png [input]" -> /view?...). null otherwise.
function previewOf(n) {
  if (classOf(n) !== "LoadImage") return null;
  const v = slotsOf(n.widgets).find(w => w.name === "image")?.value;
  if (typeof v !== "string" || !v || v.length > 512) return null;
  const m = /^([^\n]*?)(?: \[(input|output|temp)\])?$/.exec(v);
  if (!m) return null;
  const cut = m[1].lastIndexOf("/");
  const route = `/view?filename=${encodeURIComponent(m[1].slice(cut + 1))}&type=${m[2] || "input"}&subfolder=${encodeURIComponent(cut < 0 ? "" : m[1].slice(0, cut))}`;
  return typeof api.apiURL === "function" ? api.apiURL(route) : "/api" + route;
}

const fact = (n, outSlot, more) => ({
  id: nodeId(n.id), title: titleOf(n), type: classOf(n), output: text(slotsOf(n.outputs)[outSlot]?.name),
  bypassed: false, muted: false, missing: false, value: null, unit: null, preview: null, ...more,
});
const GONE = { id: null, title: "", type: "", output: "", bypassed: false, muted: false, missing: true, value: null, unit: null, preview: null };

// What is plugged into input `slot` of `node`, the way the queued prompt will see it: through reroutes and through bypassed
// nodes that hand an input on. null: nothing plugged in. `bypassed` / `muted`: the link ends at a node that hands nothing on,
// so the input gets nothing when the workflow runs. `missing`: the link leads nowhere that can be read. A value is given
// only for a constant (constantOf); a chain longer than MAX_HOPS, a ring included, is named but has no value.
function sourceOf(graph, node, slot, picture) {
  const input = slotsOf(node.inputs)[slot];
  if (!input || input.link == null) return null;
  const want = input.type;
  let link = linkOf(graph, input.link);
  for (let hop = 0; ; hop++) {
    if (!link) return GONE;
    const n = nodeOf(graph, link.origin_id), out = link.origin_slot;
    if (!n) return GONE;
    if (n.mode === MUTED) return fact(n, out, { muted: true });
    const through = n.mode === BYPASSED ? bypassSlot(n, out, want) : classOf(n) === "Reroute" ? 0 : null;
    if (through === null) return fact(n, out, { value: constantOf(n), unit: unitOf(n, out), preview: picture ? previewOf(n) : null });
    const next = slotsOf(n.inputs)[through];
    if (n.mode === BYPASSED && (!next || next.link == null)) {
      // nothing to hand on. (An unlinked input that is a widget would hand its own value on: named, value unknown.)
      return fact(n, out, next?.widget ? {} : { bypassed: true });
    }
    if (!next || next.link == null) return fact(n, out, { missing: true }); // a reroute with nothing behind it
    if (hop >= MAX_HOPS) return fact(n, out);
    link = linkOf(graph, next.link);
  }
}

// Where output `slot` of `node` goes: [{node, input}], looking through reroutes, at most MAX_FAN of them.
function targetsOf(graph, node, slot) {
  const found = [], seen = new Set();
  const walk = (n, s, depth) => {
    for (const id of list(slotsOf(n.outputs)[s]?.links).slice(0, MAX_FAN)) {
      if (found.length >= MAX_FAN || seen.has(id)) return;
      seen.add(id);
      const l = linkOf(graph, id), t = l ? nodeOf(graph, l.target_id) : null;
      if (!t) continue;
      if (classOf(t) === "Reroute") { if (depth < MAX_HOPS) walk(t, 0, depth + 1); continue; }
      found.push({ node: nodeId(t.id), input: text(slotsOf(t.inputs)[l.target_slot]?.name) });
    }
  };
  walk(node, slot, 0);
  return found;
}

const plainValue = x => (typeof x === "number" && Number.isFinite(x) ? x : typeof x === "string" ? text(x) : null);

function h3Facts(graph, n) {
  const inputs = {}, widgets = {};
  slotsOf(n.inputs).slice(0, 64).forEach((input, i) => {
    const name = text(input.name).split(".").pop(); // "ref_images.ref_image_0" -> "ref_image_0"
    if (H3_INPUT.test(name) && !(name in inputs)) inputs[name] = sourceOf(graph, n, i, PICTURE_INPUT.test(name));
  });
  for (const w of slotsOf(n.widgets).slice(0, 64))
    if (["width", "height", "length", "ref_image_size"].includes(w.name) && !(w.name in widgets)) widgets[w.name] = plainValue(w.value);
  return { id: nodeId(n.id), title: titleOf(n), type: classOf(n), mode: typeof n.mode === "number" ? n.mode : 0, inputs, widgets };
}

// -> {ok:true, builder:{id, inputs:{length|seconds|width|height: src|null}, outputs:{prompt|length_frames|width|height|ref_image_size: [{node, input}]}},
//     h3:[{id, title, type, mode, inputs:{name: src|null}, widgets:{width, height, length, ref_image_size}}]}
//    src = {id, title, type, output, bypassed, muted, missing, value, unit, preview}
// or {ok:false} when anything at all goes wrong: an odd graph must never stop the editor from opening.
// The H3 nodes this node's prompt reaches come first; if it reaches none, any in the graph are listed.
export function readGraph(node) {
  try {
    const graph = graphOf(node);
    if (!graph || typeof graph !== "object") return { ok: false };
    const ins = slotsOf(node.inputs), outs = slotsOf(node.outputs);
    const inputs = Object.fromEntries(SOCKETS.map(k => { const i = ins.findIndex(s => s.name === k); return [k, i < 0 ? null : sourceOf(graph, node, i, false)]; }));
    const outputs = Object.fromEntries(OUTPUTS.map(k => { const i = outs.findIndex(s => s.name === k); return [k, i < 0 ? [] : targetsOf(graph, node, i)]; }));
    const isH3 = n => !!n && typeof n === "object" && H3_TYPES.includes(classOf(n));
    let h3 = [...new Set(outputs.prompt.map(t => t.node))].map(id => nodeOf(graph, id)).filter(isH3);
    if (!h3.length) h3 = list(graph._nodes ?? graph.nodes).slice(0, MAX_SCAN).filter(isH3);
    return { ok: true, builder: { id: nodeId(node.id), inputs, outputs }, h3: h3.slice(0, MAX_H3).map(n => h3Facts(graph, n)) };
  } catch (err) {
    console.warn("[H3 Prompt Builder] couldn't read the graph around the node", err);
    return { ok: false };
  }
}

// The node's sockets win over what the editor saved (h3_core.build): length, else seconds, for the clip length, and
// width / height for that side of the size. Found by name, so their order on the node does not matter.
const wiredInputs = node => Object.fromEntries(SOCKETS.map(k => [k, !!list(node.inputs).some(i => i && i.name === k && i.link != null)]));

// Where the length and the size come from, for the node's face: "length: 'Float (Duration)' (seconds input) · size: this node".
// A source that is bypassed or muted hands nothing on, so that socket counts as not connected, as it will when queued.
function sourcesLine(node) {
  const wired = wiredInputs(node);
  let src = {};
  try {
    // only this node's four sockets: this runs whenever the node is drawn
    const graph = graphOf(node), ins = slotsOf(node.inputs);
    if (graph && typeof graph === "object")
      src = Object.fromEntries(SOCKETS.map(k => { const i = ins.findIndex(s => s.name === k); return [k, i < 0 ? null : sourceOf(graph, node, i, false)]; }));
  } catch {
    src = {}; // an odd graph: the sockets are still named
  }
  const on = k => wired[k] && !(src[k] && (src[k].bypassed || src[k].muted));
  const name = (keys, label) => { const s = src[keys[0]], t = s && s.title; return t && keys.every(k => src[k] && src[k].title === t) ? `'${t}' (${label})` : `the ${label}`; };
  const len = on("length") ? name(["length"], "length input") : on("seconds") ? name(["seconds"], "seconds input") : "this node";
  const sides = ["width", "height"].filter(on);
  const size = sides.length === 2 ? name(sides, "width/height inputs") : sides.length ? name(sides, `${sides[0]} input`) : "this node";
  return `length: ${len} · size: ${size}`;
}

function paintFace(node) {
  const face = node.__h3pb?.face;
  if (!face) return;
  const s = readState(node);
  if (s === null) return face.replaceChildren(el("div", "h3pb-e", "builder_state isn't valid JSON — open the editor and press Save"));
  if (!s.vals || !Object.keys(s.vals).length) return face.replaceChildren(el("div", "h3pb-e", "Open the editor to set things up."));
  const head = el("div", "h3pb-s", s.summary || "Saved settings");
  const n = Number(s.warnings) || 0;
  if (n > 0) head.append(el("span", "h3pb-w", `${n} warning${n === 1 ? "" : "s"}`));
  const line = sourcesLine(node);
  node.__h3pb.line = line;
  const sources = el("div", "h3pb-l", line);
  sources.title = line; // the line is cut short when it does not fit
  face.replaceChildren(head, sources, el("div", "h3pb-p", s.preview || ""));
}

function noSerialize(w) {
  // workflow files skip widget.serialize === false; queued prompts skip widget.options.serialize === false
  w.serialize = false;
  w.options = w.options || {};
  w.options.serialize = false;
}

function setup(node) {
  const w = stateWidget(node);
  if (!w || node.__h3pb) return;
  addStyle();
  w.hidden = true;
  const face = el("div", "h3pb-face");
  face.title = "Click to edit";
  face.addEventListener("click", () => openEditor(node));
  node.__h3pb = { face };
  noSerialize(node.addDOMWidget("h3pb_summary", "h3pb_summary", face, { serialize: false, getMinHeight: () => FACE_H, getMaxHeight: () => FACE_H }));
  noSerialize(node.addWidget("button", "Edit prompt…", null, () => openEditor(node), { serialize: false }));
  node.setSize([Math.max(node.size?.[0] ?? 0, 340), node.size?.[1] ?? 120]);
  paintFace(node);
}

function writeState(node, text) {
  const w = stateWidget(node);
  if (!w) return;
  if (typeof w.setValue === "function" && app.canvas) {
    try {
      w.setValue(text, { node, canvas: app.canvas }); // the frontend's own edit path: callbacks + graph version
      return;
    } catch (err) {
      console.warn("[H3 Prompt Builder] setValue failed, assigning directly", err);
    }
  }
  w.value = text;
  w.callback?.(text);
  node.graph?.incrementVersion?.();
}

function markWorkflowChanged() {
  // Save happens inside the iframe, so ComfyUI's own mouse/key listeners never see it. Ask the active
  // workflow's change tracker to look now: that marks the tab modified, saves the draft and records an undo step.
  try {
    const tracker = app.extensionManager?.workflow?.activeWorkflow?.changeTracker;
    if (typeof tracker?.captureCanvasState === "function") tracker.captureCanvasState();
    else tracker?.checkState?.();
  } catch (err) {
    console.warn("[H3 Prompt Builder] couldn't mark the workflow as changed", err);
  }
}

async function getJSON(route, fallback) {
  try {
    const r = await api.fetchApi(route);
    return r.ok ? await r.json() : fallback;
  } catch {
    return fallback;
  }
}

function openEditor(node) {
  if (document.getElementById(OVERLAY_ID)) return;
  addStyle();
  const overlay = el("div");
  overlay.id = OVERLAY_ID;
  const frame = document.createElement("iframe");
  frame.title = "H3 Prompt Builder";
  frame.src = `${BUILDER_URL}&v=${Date.now()}`; // ComfyUI only sends no-store for .js/.css; always load the current editor
  overlay.append(frame);
  document.body.append(overlay);

  const ask = msg => frame.contentWindow?.postMessage(msg, "*");
  const close = () => {
    removeEventListener("message", onMessage);
    removeEventListener("keydown", onKey, true);
    overlay.remove();
  };
  const onKey = e => {
    // keep ComfyUI's shortcuts away while the editor is open
    if (e.key === "Escape") ask({ type: "h3pb:requestClose" });
    e.stopPropagation();
  };
  const onMessage = async e => {
    if (e.source !== frame.contentWindow || !e.data || typeof e.data !== "object") return;
    const m = e.data;
    if (m.type === "h3pb:ready") {
      const [config, embeddings] = await Promise.all([getJSON("/h3pb/config", null), getJSON("/embeddings", [])]);
      const init = { type: "h3pb:init", config, state: readState(node) || {}, embeddings: Array.isArray(embeddings) ? embeddings : [],
                     wired: wiredInputs(node), lengthWired: wiredInputs(node).length };
      try {
        ask({ ...init, graph: readGraph(node) });
      } catch (err) {
        // facts that cannot be posted must not keep the editor shut
        console.warn("[H3 Prompt Builder] couldn't send the graph to the editor", err);
        ask({ ...init, graph: { ok: false } });
      }
      frame.contentWindow?.focus();
    } else if (m.type === "h3pb:save" && m.state) {
      writeState(node, JSON.stringify(m.state));
      node.setDirtyCanvas?.(true, true);
      markWorkflowChanged();
      paintFace(node);
      close();
    } else if (m.type === "h3pb:cancel") {
      close();
    }
  };
  overlay.addEventListener("mousedown", e => { if (e.target === overlay) ask({ type: "h3pb:requestClose" }); });
  addEventListener("message", onMessage);
  addEventListener("keydown", onKey, true);
}

app.registerExtension({
  name: "h3pb.embedded_builder",
  // A workflow has finished loading: every node and link is there now, so the faces can name their sources.
  afterConfigureGraph() {
    try {
      const graph = app.rootGraph ?? app.graph;
      for (const n of list(graph?._nodes ?? graph?.nodes)) if (n?.__h3pb) paintFace(n);
    } catch (err) {
      console.warn("[H3 Prompt Builder] couldn't repaint the node faces", err);
    }
  },
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData?.name !== NODE) return;
    const created = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      const r = created?.apply(this, arguments);
      setup(this);
      return r;
    };
    const connections = nodeType.prototype.onConnectionsChange;
    nodeType.prototype.onConnectionsChange = function (type) {
      const r = connections?.apply(this, arguments);
      if (type === 1) paintFace(this); // NodeSlotType.INPUT: one of the sockets may have been (dis)connected
      return r;
    };
    const configured = nodeType.prototype.onConfigure;
    nodeType.prototype.onConfigure = function () {
      const r = configured?.apply(this, arguments);
      paintFace(this);
      return r;
    };
    // A source that is renamed, bypassed or muted fires no connection event on this node, and while a workflow loads
    // the nodes behind the links are not all there yet. So when the node is drawn, the sources line is checked again
    // (a few links followed; nothing is written unless the line changed).
    const drawn = nodeType.prototype.onDrawForeground;
    nodeType.prototype.onDrawForeground = function () {
      const r = drawn?.apply(this, arguments);
      try {
        if (this.__h3pb?.line != null && this.__h3pb.line !== sourcesLine(this)) paintFace(this);
      } catch {
        // drawing must go on
      }
      return r;
    };
  },
});
