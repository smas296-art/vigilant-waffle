// MiniMax H3 Prompt Builder: compact node face + full-screen editor.
// ComfyUI loads every .js in this folder; the editor itself is builder.html next to this file.
import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

const NODE = "H3PromptBuilderUI";
const STATE = "builder_state";
const BUILDER_URL = new URL("./builder.html?embedded=1", import.meta.url).href;
const OVERLAY_ID = "h3pb-overlay";
const FACE_H = 103; // the card's slot on a node: headline, sources line, and two whole lines of the prompt (three under Nodes 2.0)
const OWN_LINES = 3; // of the prompt, where the card's height is its own (Nodes 2.0)
const MAX_LINES = 12; // of the prompt, however tall the card is made
const PREVIEW_MAX = 240; // what the editor saves of the prompt (builder.html: saveToNode)
// the editor's own marks (builder.html: its header's clapperboard, its edit pen)
const SLATE = ["M3 10h18v10H3zM3 10 2 6l18-4 1 4zM7 5l3 3m3-4 3 3M8 10v10"];
const PEN = ["M4 20h4L19 9l-4-4L4 16z", "M13.5 6.5l4 4"];

// Colours come from ComfyUI's theme (frontend 1.59: --base-foreground …; older ones: --input-text …), so the card sits in
// a light or a dark ComfyUI alike. The violet and the orange are the editor's, mixed towards the text colour to stay readable.
function addStyle() {
  if (document.getElementById("h3pb-style")) return;
  const s = document.createElement("style");
  s.id = "h3pb-style";
  s.textContent = `
.h3pb-face{--h3-fg:var(--base-foreground,var(--input-text,#ddd));--h3-bg:var(--component-node-widget-background,var(--comfy-input-bg,#222));
  --h3-mut:var(--muted-foreground,var(--descrip-text,#999));--h3-acc:color-mix(in srgb,#7a69ff 70%,var(--h3-fg));
  --h3-tag:color-mix(in srgb,#f97316 72%,var(--h3-fg));--h3-warn:var(--warning,#f0b429);
  display:flex;flex-direction:column;justify-content:center;gap:5px;box-sizing:border-box;height:100%;min-height:0;overflow:hidden;cursor:pointer;
  font:12px/17px Inter,system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--h3-fg);background:var(--h3-bg);border-radius:8px;padding:7px 10px;
  outline:1px solid transparent;outline-offset:-1px;transition:outline-color .15s}
.h3pb-face:hover{outline-color:var(--h3-acc)}
.h3pb-top{flex:none;display:flex;align-items:center;gap:9px;min-width:0}
.h3pb-ico{flex:none;display:grid;place-items:center;width:26px;height:26px;border-radius:7px;background:var(--h3-acc);color:var(--h3-bg)}
.h3pb-face svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}
.h3pb-hd{flex:1 1 0;min-width:0}
.h3pb-s{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.h3pb-dot,.h3pb-f{font-weight:400;color:color-mix(in srgb,var(--h3-fg) 72%,transparent)}
.h3pb-dot{white-space:pre}
.h3pb-l,.h3pb-e{font-size:11px;line-height:15px;color:var(--h3-mut)}
.h3pb-l{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.h3pb-wired .h3pb-l{color:var(--h3-acc)}
.h3pb-w{flex:none;align-self:flex-start;font-size:10.5px;line-height:17px;font-weight:600;padding:0 7px;border-radius:99px;color:var(--h3-warn);
  background:color-mix(in srgb,var(--h3-warn) 16%,transparent)}
.h3pb-p{position:relative;flex:0 1 auto;height:calc(var(--h3pb-own,2)*16px);min-height:16px;max-height:calc(var(--h3pb-n,2)*16px);overflow:hidden;
  font:11px/16px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;overflow-wrap:anywhere;color:color-mix(in srgb,var(--h3-fg) 76%,transparent)}
.h3pb-long .h3pb-p{flex-grow:1}
.h3pb-x{position:absolute;inset:0 0 auto;max-height:calc(var(--h3pb-n,2)*16px);overflow:hidden;display:-webkit-box;-webkit-box-orient:vertical;
  -webkit-line-clamp:var(--h3pb-n,2)}
.h3pb-none,.h3pb-k{display:none}
.h3pb-t{color:var(--h3-tag)}
.h3pb-foot{display:none}
.h3pb-btn{flex:1;display:inline-flex;align-items:center;justify-content:center;gap:7px;height:32px;margin:0;padding:0 12px;border:0;border-radius:8px;
  cursor:pointer;font:500 13px/1 Inter,system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--h3-fg);
  background:color-mix(in srgb,var(--h3-fg) 9%,transparent);transition:background-color .15s}
.h3pb-btn:hover{background:color-mix(in srgb,var(--h3-fg) 15%,transparent)}
.h3pb-btn:focus-visible{outline:2px solid var(--h3-acc);outline-offset:2px}
.h3pb-face[data-ctx=app]{height:auto;justify-content:flex-start;gap:10px;padding:12px;border-radius:10px}
.h3pb-face[data-ctx=app] .h3pb-top{gap:10px}
.h3pb-face[data-ctx=app] .h3pb-ico{width:34px;height:34px;border-radius:9px}
.h3pb-face[data-ctx=app] .h3pb-ico svg{width:19px;height:19px}
.h3pb-face[data-ctx=app] .h3pb-s{font-size:13px;line-height:18px;white-space:normal}
.h3pb-face[data-ctx=app] .h3pb-m,.h3pb-face[data-ctx=app] .h3pb-f{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.h3pb-face[data-ctx=app] .h3pb-f{font-size:12px;line-height:16px;color:var(--h3-mut)}
.h3pb-face[data-ctx=app] .h3pb-dot,.h3pb-face[data-ctx=app]:not(.h3pb-wired) .h3pb-l{display:none}
.h3pb-face[data-ctx=app] .h3pb-l{margin-top:2px;white-space:normal}
.h3pb-face[data-ctx=app] .h3pb-e{font-size:12px;line-height:16px}
.h3pb-face[data-ctx=app] .h3pb-p{flex:none;height:auto;max-height:112px;padding-top:10px;border-top:1px solid color-mix(in srgb,var(--h3-fg) 12%,transparent)}
.h3pb-face[data-ctx=app] .h3pb-x{position:static;display:block;max-height:none}
.h3pb-face[data-ctx=app] .h3pb-k{display:block;margin-top:6px;font:600 9.5px/16px Inter,system-ui,-apple-system,"Segoe UI",sans-serif;
  letter-spacing:.06em;text-transform:uppercase;color:var(--h3-mut)}
.h3pb-face[data-ctx=app] .h3pb-k:first-child{margin-top:0}
.h3pb-face[data-ctx=app] .h3pb-ln{display:block}
.h3pb-face[data-ctx=app] .h3pb-more::after{content:"";position:absolute;inset:auto 0 0 0;height:36px;pointer-events:none;
  background:linear-gradient(to bottom,transparent,var(--h3-bg))}
.h3pb-face[data-ctx=app] .h3pb-foot{display:flex}
@media (max-width:767px),(pointer:coarse){.h3pb-btn{height:40px;font-size:14px}}
#${OVERLAY_ID}{position:fixed;inset:0;z-index:10000;display:grid;place-items:center;background:rgba(6,7,10,.6);
  backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);animation:h3pb-in .16s ease-out both}
#${OVERLAY_ID} .h3pb-win{position:relative;width:min(96vw,1760px);height:94vh;border-radius:14px;overflow:hidden;background:#f3f5fa;
  box-shadow:0 30px 80px rgba(0,0,0,.55);animation:h3pb-rise .22s cubic-bezier(.2,.8,.2,1) both}
#${OVERLAY_ID}[data-theme=dark] .h3pb-win{background:#101319}
@media (prefers-color-scheme:dark){#${OVERLAY_ID}:not([data-theme]) .h3pb-win{background:#101319}}
#${OVERLAY_ID} iframe{position:absolute;inset:0;width:100%;height:100%;border:0;opacity:0;pointer-events:none;transition:opacity .16s ease-out}
#${OVERLAY_ID}.h3pb-on iframe{opacity:1;pointer-events:auto}
#${OVERLAY_ID} .h3pb-wait{position:absolute;inset:0;display:grid;place-items:center;color:#5145bf}
#${OVERLAY_ID}[data-theme=dark] .h3pb-wait{color:#adabff}
@media (prefers-color-scheme:dark){#${OVERLAY_ID}:not([data-theme]) .h3pb-wait{color:#adabff}}
#${OVERLAY_ID} .h3pb-wait svg{width:34px;height:34px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round;
  animation:h3pb-pulse 1.1s ease-in-out infinite alternate}
#${OVERLAY_ID}.h3pb-on .h3pb-wait{display:none}
#${OVERLAY_ID}.h3pb-out{pointer-events:none;animation:h3pb-out .14s ease-in both}
#${OVERLAY_ID}.h3pb-out .h3pb-win{animation:h3pb-sink .14s ease-in both}
@media (max-width:767px){#${OVERLAY_ID} .h3pb-win{width:100vw;height:100vh;height:100dvh;border-radius:0}}
@keyframes h3pb-in{from{opacity:0}}
@keyframes h3pb-out{to{opacity:0}}
@keyframes h3pb-rise{from{opacity:0;transform:translateY(10px) scale(.985)}}
@keyframes h3pb-sink{to{transform:translateY(6px) scale(.99)}}
@keyframes h3pb-pulse{from{opacity:.35}to{opacity:1}}
@media (prefers-reduced-motion:reduce){#${OVERLAY_ID},#${OVERLAY_ID} *{animation:none!important;transition:none!important}}`;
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
const MAX_UP = 16; // nodes named upstream of one source
const SUBGRAPH_INPUT = "-10"; // SUBGRAPH_INPUT_ID: the origin of a link that comes in through the subgraph's own inputs
// Node classes whose output is the number in their "value" widget and nothing else (comfy_extras/nodes_primitive.py)
const CONSTANT_TYPES = ["PrimitiveInt", "PrimitiveFloat"];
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

// Whether input `i` of `node` has a link: true, false, or null when nothing can tell. node.isInputConnected / getInputLink are
// the calls that last (frontend main keeps links in a store); input.link is a deprecated mirror of that, still read here for
// older frontends. Any of them saying "connected" counts, so a guard built on this errs towards "taken".
function plugged(node, i) {
  let told = false;
  for (const ask of [n => n.isInputConnected(i), n => n.getInputLink(i) != null]) {
    try {
      if (ask(node)) return true;
      told = true;
    } catch {
      // not offered, or the node is in no graph: the next one may tell
    }
  }
  const input = list(node.inputs)[i];
  if (input && typeof input === "object" && "link" in input) {
    if (input.link != null) return true;
    told = true;
  }
  return told ? false : null;
}
// The link in input `i` of `node`, or null: none, or one that cannot be read.
function inputLinkOf(graph, node, i) {
  try {
    const l = node.getInputLink(i);
    if (l && typeof l === "object") return l;
  } catch {
    // fall back to the mirror
  }
  return linkOf(graph, slotsOf(node.inputs)[i]?.link);
}
// The ids of the links leaving output `slot` of `node`: output.links while the frontend has it, else the link store is searched.
function outputLinkIds(graph, node, slot) {
  const out = slotsOf(node.outputs)[slot];
  if (!out) return [];
  if (Array.isArray(out.links)) return out.links.slice(0, MAX_FAN);
  if ("links" in out || !graph.links || typeof graph.links.values !== "function") return [];
  const ids = [];
  let seen = 0;
  for (const l of graph.links.values()) {
    if (++seen > MAX_SCAN * 4 || ids.length >= MAX_FAN) break;
    if (l && typeof l === "object" && l.origin_id === node.id && l.origin_slot === slot) ids.push(l.id);
  }
  return ids;
}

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

const isSubgraph = n => typeof n.isSubgraphNode === "function" && !!n.isSubgraphNode();

// A number the user typed into a constant node, or null: "only known when the workflow runs". Only a node that is known to hand
// on exactly the number in its "value" widget counts (CONSTANT_TYPES), with nothing plugged into it; a control_after_generate
// that is not "fixed" changes the number between runs, so that is not a constant either. A node that merely looks the part is
// not believed: a virtual node (the legacy "Primitive") is never queued and sends nothing to a socket that has no widget, and a
// subgraph node's promoted "value" widget says nothing about what the subgraph works out.
function constantOf(n) {
  if (n.mode != null && n.mode !== 0) return null;
  if (n.isVirtualNode || isSubgraph(n) || !CONSTANT_TYPES.includes(classOf(n))) return null;
  if (slotsOf(n.inputs).some((_, i) => plugged(n, i) !== false) || list(n.outputs).length !== 1) return null;
  const ws = slotsOf(n.widgets), value = ws.find(w => w.name === "value");
  if (!value || ws.some(w => w !== value && !(w.name === "control_after_generate" && w.value === "fixed"))) return null;
  return typeof value.value === "number" && Number.isFinite(value.value) ? value.value : null;
}

// Whether a number source counts seconds or frames, from what it calls itself: {unit, guess}; unit is null when nothing says.
// The output's own name is the best evidence, then a FLOAT (frame counts are whole numbers). After those only the node's
// title and its widget names are left, which the user or another pack chose freely: that is a guess, and is said as one.
function unitOf(n, outSlot) {
  const out = slotsOf(n.outputs)[outSlot] ?? {};
  if (typeof out.type !== "string" || !/^(?:INT|FLOAT|\*)(?:,|$)/i.test(out.type)) return { unit: null, guess: false };
  const by = s => { const sec = /sec|duration/i.test(s), fr = /frame|length/i.test(s); return sec === fr ? null : sec ? "seconds" : "frames"; };
  const sure = by(text(out.name)) ?? by(text(out.label)) ?? (/^FLOAT$/i.test(out.type) ? "seconds" : null);
  if (sure) return { unit: sure, guess: false };
  const unit = by(text(n.title)) ?? by(slotsOf(n.widgets).slice(0, 8).map(w => text(w.name)).join(" "));
  return { unit, guess: unit !== null };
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
  bypassed: false, muted: false, missing: false, outside: false, value: null, unit: null, unitGuess: false, preview: null, up: [], ...more,
});
const NOBODY = { id: null, title: "", type: "", output: "", bypassed: false, muted: false, missing: false, outside: false, value: null, unit: null,
                 unitGuess: false, preview: null, up: [] };
const GONE = { ...NOBODY, missing: true };
const OUTSIDE = { ...NOBODY, outside: true }; // through the inputs of the subgraph this node is in

// What is plugged into input `slot` of `node`, the way the queued prompt will see it: through reroutes and through bypassed
// nodes that hand an input on. null: nothing plugged in. `bypassed` / `muted`: the link ends at a node that hands nothing on,
// so the input gets nothing when the workflow runs. `missing`: the link leads nowhere that can be read. `outside`: it comes in
// through the inputs of the subgraph this node is in, so it is a real source whose value is only known when the workflow runs.
// A value is given only for a constant (constantOf); a chain longer than MAX_HOPS, a ring included, is named but has no value.
function sourceOf(graph, node, slot, picture) {
  const input = slotsOf(node.inputs)[slot];
  if (!list(node.inputs)[slot] || !plugged(node, slot)) return null;
  const want = input.type;
  let link = inputLinkOf(graph, node, slot);
  for (let hop = 0; ; hop++) {
    if (!link) return GONE;
    if (String(link.origin_id) === SUBGRAPH_INPUT) return OUTSIDE;
    const n = nodeOf(graph, link.origin_id), out = link.origin_slot;
    if (!n) return GONE;
    if (n.mode === MUTED) return fact(n, out, { muted: true });
    const through = n.mode === BYPASSED ? bypassSlot(n, out, want) : classOf(n) === "Reroute" ? 0 : null;
    if (through === null) {
      const u = unitOf(n, out);
      return fact(n, out, { value: constantOf(n), unit: u.unit, unitGuess: u.guess, preview: picture ? previewOf(n) : null });
    }
    const next = list(n.inputs)[through] ? plugged(n, through) : false;
    // A bypassed node with nothing plugged into the input it would hand on: the queue resolves that to nothing at all
    // (ExecutableNodeDTO.resolveInput returns for an input without a link, a widget's own value included).
    if (n.mode === BYPASSED && !next) return fact(n, out, { bypassed: true });
    if (!next) return fact(n, out, { missing: true }); // a reroute with nothing behind it
    if (hop >= MAX_HOPS) return fact(n, out);
    link = inputLinkOf(graph, n, through);
  }
}

// The nodes a source's value follows from: itself first, then what is plugged into it, breadth first, at most MAX_UP of them
// and MAX_HOPS links deep: [{id, title}]. A muted node hands nothing on, so the walk stops there.
function upstreamOf(graph, id) {
  const first = nodeOf(graph, id);
  if (!first) return [];
  const found = [], seen = new Set([first]);
  let row = [first];
  for (let depth = 0; row.length && depth <= MAX_HOPS && found.length < MAX_UP; depth++) {
    const next = [];
    for (const n of row) {
      if (found.length >= MAX_UP) break;
      found.push({ id: nodeId(n.id), title: titleOf(n) });
      slotsOf(n.inputs).slice(0, 64).forEach((_, i) => {
        if (next.length >= MAX_UP || !plugged(n, i)) return;
        const l = inputLinkOf(graph, n, i), from = l ? nodeOf(graph, l.origin_id) : null;
        if (from && from.mode !== MUTED && !seen.has(from)) { seen.add(from); next.push(from); }
      });
    }
    row = next;
  }
  return found;
}
// For the editor only (not for the node's face, which is drawn often): a live source also says what it follows from.
const traced = (graph, src) => (src && src.id != null && !src.bypassed && !src.muted && !src.missing ? { ...src, up: upstreamOf(graph, src.id) } : src);

// Where output `slot` of `node` goes: [{node, input}], looking through reroutes, at most MAX_FAN of them.
function targetsOf(graph, node, slot) {
  const found = [], seen = new Set();
  const walk = (n, s, depth) => {
    for (const id of outputLinkIds(graph, n, s)) {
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
    if (H3_INPUT.test(name) && !(name in inputs)) inputs[name] = name === "length" ? traced(graph, sourceOf(graph, n, i, false)) : sourceOf(graph, n, i, PICTURE_INPUT.test(name));
  });
  for (const w of slotsOf(n.widgets).slice(0, 64))
    if (["width", "height", "length", "ref_image_size"].includes(w.name) && !(w.name in widgets)) widgets[w.name] = plainValue(w.value);
  return { id: nodeId(n.id), title: titleOf(n), type: classOf(n), mode: typeof n.mode === "number" ? n.mode : 0, inputs, widgets };
}

// The MiniMax H3 nodes the editor's card can be about, in its order: the ones this node's prompt reaches come first; if it
// reaches none, any in the graph are listed. `prompts`: where this node's prompt output goes (targetsOf).
const isH3 = n => !!n && typeof n === "object" && H3_TYPES.includes(classOf(n));
function h3Nodes(graph, prompts) {
  let h3 = [...new Set(prompts.map(t => t.node))].map(id => nodeOf(graph, id)).filter(isH3);
  if (!h3.length) h3 = list(graph._nodes ?? graph.nodes).slice(0, MAX_SCAN).filter(isH3);
  return h3.slice(0, MAX_H3);
}

// -> {ok:true, builder:{id, inputs:{length|seconds|width|height: src|null}, outputs:{prompt|length_frames|width|height|ref_image_size: [{node, input}]}},
//     h3:[{id, title, type, mode, inputs:{name: src|null}, widgets:{width, height, length, ref_image_size}}]}
//    src = {id, title, type, output, bypassed, muted, missing, outside, value, unit, unitGuess, preview, up:[{id, title}]}
//    (`up`, the nodes a source follows from, is filled for this node's length and seconds inputs and the H3 nodes' length)
// or {ok:false} when anything at all goes wrong: an odd graph must never stop the editor from opening.
export function readGraph(node) {
  try {
    const graph = graphOf(node);
    if (!graph || typeof graph !== "object") return { ok: false };
    const ins = slotsOf(node.inputs), outs = slotsOf(node.outputs);
    const inputs = Object.fromEntries(SOCKETS.map(k => {
      const i = ins.findIndex(s => s.name === k), src = i < 0 ? null : sourceOf(graph, node, i, false);
      return [k, k === "length" || k === "seconds" ? traced(graph, src) : src];
    }));
    const outputs = Object.fromEntries(OUTPUTS.map(k => { const i = outs.findIndex(s => s.name === k); return [k, i < 0 ? [] : targetsOf(graph, node, i)]; }));
    return { ok: true, builder: { id: nodeId(node.id), inputs, outputs }, h3: h3Nodes(graph, outputs.prompt).map(n => h3Facts(graph, n)) };
  } catch (err) {
    console.warn("[H3 Prompt Builder] couldn't read the graph around the node", err);
    return { ok: false };
  }
}

// The node's sockets win over what the editor saved (h3_core.build): length, else seconds, for the clip length, and
// width / height for that side of the size. Found by name, so their order on the node does not matter.
const wiredInputs = node => Object.fromEntries(SOCKETS.map(k => [k, list(node.inputs).some((s, i) => !!s && s.name === k && !!plugged(node, i))]));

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

function icon(paths) {
  const NS = "http://www.w3.org/2000/svg", svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  for (const d of paths) {
    const path = document.createElementNS(NS, "path");
    path.setAttribute("d", d);
    svg.append(path);
  }
  return svg;
}

// The editor saves a short code line: "ref2va · 5.17s · 1 shot(s) · 1 subject(s) · 2 vary". The card says it in the editor's
// own words (builder.html: MODES, the Clip tab's figures, "vary per run"). A part it does not know is shown as it was saved.
const MODE_NAMES = new Map([["t2va", "Text only"], ["i2va", "First frame"], ["fl2va", "First + last"], ["l2va", "Last frame"], ["ref2va", "Full reference"]]);
function plainWords(part) {
  let m;
  if ((m = /^(\d+(?:\.\d+)?)s$/.exec(part))) return `${m[1]} s`;
  if ((m = /^(\d+) (shot|subject)\(s\)$/.exec(part))) return m[1] === "0" ? `no ${m[2]}s` : `${m[1]} ${m[2]}${m[1] === "1" ? "" : "s"}`;
  if ((m = /^(\d+) vary$/.exec(part))) return `${m[1]} vary per run`;
  return part;
}
function headline(summary) {
  const parts = typeof summary === "string" ? summary.split(" · ").map(p => p.trim()).filter(Boolean) : [];
  const head = el("div", "h3pb-s");
  head.append(el("span", "h3pb-m", parts.length ? MODE_NAMES.get(parts[0]) ?? plainWords(parts[0]) : "Saved settings"));
  if (parts.length > 1) head.append(el("span", "h3pb-dot", " · "), el("span", "h3pb-f", parts.slice(1).map(plainWords).join(" · ")));
  return head;
}

// The start of the prompt. Its section names (h3_core.py: ref_sections) and its <Subject 1> / [Shot 1] labels are picked out;
// all of it is somebody's text and only ever becomes text.
const SECTIONS = new Set(["subject_definitions", "summary", "retention_analysis", "detailed_description", "overall_soundscape", "non_diegetic_music"]);
const LABELS = /(<(?:Subject|Picture|Video|Audio) \d+>|\[Shot \d+\])/;
function excerpt(preview) {
  const box = el("div", "h3pb-p h3pb-none"), words = el("span", "h3pb-x");
  box.append(words);
  if (typeof preview !== "string") return box;
  const lines = preview.split("\n").map(l => l.trim());
  const blanks = () => { while (lines.length && !lines.at(-1)) lines.pop(); };
  blanks();
  if (preview.length >= PREVIEW_MAX && lines.length) {
    // the editor's cut: a section name it left in two, or with nothing under it, says nothing
    if ([...SECTIONS].some(name => `${name}:`.startsWith(lines.at(-1)))) lines.pop();
    blanks();
    if (lines.length) lines.push(`${lines.pop()} …`);
  }
  let rows = 0;
  for (let line of lines) {
    const m = /^([a-z_]+):(?:\s+|$)/.exec(line);
    if (m && SECTIONS.has(m[1])) {
      words.append(el("span", "h3pb-k", m[1].replaceAll("_", " ")));
      line = line.slice(m[0].length);
    }
    if (!line) continue;
    const row = el("span", "h3pb-ln");
    line.split(LABELS).forEach((piece, i) => piece && row.append(i % 2 ? el("span", "h3pb-t", piece) : piece));
    if (rows++) words.append(" "); // on a node the lines run on as one paragraph
    words.append(row);
  }
  box.classList.toggle("h3pb-none", !words.firstChild);
  return box;
}

// The lines of the excerpt. On a node the classic canvas gives the card its height, and Nodes 2.0 lets the card have its own
// and stretches it when the node is made taller. So the card asks for OWN_LINES of the prompt (fewer when the prompt is
// shorter), takes the room there is, and shows the whole lines that fit: never a part of one, and what is left of the room
// goes evenly above and below. What it asks for does not depend on what it shows, or it could not be made smaller again.
// In an app the card is as tall as it likes: the excerpt has a few lines more, and fades out when the prompt goes on.
function fit(face) {
  const p = face.querySelector(".h3pb-p"), words = p?.firstElementChild;
  if (!words || !p.getClientRects().length) return; // not on screen: it is fitted when it is
  if (face.dataset.ctx === "app") return void p.classList.toggle("h3pb-more", p.scrollHeight > p.clientHeight + 1);
  const line = parseFloat(getComputedStyle(p).lineHeight) || 16;
  face.style.setProperty("--h3pb-n", MAX_LINES);
  const has = Math.max(1, Math.min(MAX_LINES, Math.round(words.offsetHeight / line))); // the lines the excerpt runs to at this width
  face.style.setProperty("--h3pb-own", Math.min(has, OWN_LINES));
  face.classList.toggle("h3pb-long", has > OWN_LINES);
  face.style.setProperty("--h3pb-n", Math.max(1, Math.min(has, Math.floor((p.clientHeight + 0.5) / line))));
}

// The card is an element of its own so that it knows where ComfyUI puts it, and with what room. ComfyUI's App Mode moves
// a widget's element out of the node into the app's list of inputs, and back when the app is left. Frontend 1.59 marks that
// list three ways (AppModeWidgetList.vue: each input has a test id and its key; LinearControls.vue: the list has a test
// id). Any one of them says "app"; with none, the card is the short one it is on a node, which works anywhere.
const APP_INPUT = '[data-testid="app-mode-widget-item"],[data-testid="builder-widget-item"],[data-widget-key],[data-testid="linear-widgets"]';
class Card extends HTMLElement {
  #watch = null;
  #frame = 0;
  #tick = 0;
  connectedCallback() {
    this.dataset.ctx = this.closest(APP_INPUT) ? "app" : "node";
    // ComfyUI's canvas checks the sources line whenever it draws the node (onDrawForeground, below). Under Nodes 2.0 and in
    // an app it never draws it, so the card checks for itself: now, and once a second for as long as it is on the page.
    this.refresh?.();
    this.#tick = setInterval(() => document.hidden || this.refresh?.(), 1000);
    fit(this);
    // fitted a frame later: a card that changes its own height while it is being measured is an error in the console
    this.#watch ??= new ResizeObserver(() => {
      cancelAnimationFrame(this.#frame);
      this.#frame = requestAnimationFrame(() => fit(this));
    });
    this.#watch.observe(this);
  }
  disconnectedCallback() {
    this.#watch?.disconnect();
    cancelAnimationFrame(this.#frame);
    clearInterval(this.#tick);
  }
}
if (!customElements.get("h3pb-card")) customElements.define("h3pb-card", Card);

const OWN_SOURCES = "length: this node · size: this node";

// A source that is renamed, bypassed or muted fires no connection event on this node, and while a workflow loads the
// nodes behind the links are not all there yet. So the sources line is checked again whenever the node is drawn, and by
// the card itself (a few links followed; nothing is written unless the line changed).
function refreshSources(node) {
  try {
    if (node.__h3pb?.line != null && node.__h3pb.line !== sourcesLine(node)) paintFace(node);
  } catch {
    // drawing must go on
  }
}

function paintFace(node) {
  const face = node.__h3pb?.face;
  if (!face) return;
  const s = readState(node);
  const mark = el("span", "h3pb-ico");
  mark.append(icon(SLATE));
  const hd = el("div", "h3pb-hd"), top = el("div", "h3pb-top");
  top.append(mark, hd);
  face.classList.remove("h3pb-wired");
  const unset = s === null ? ["Can't read the saved prompt", "builder_state isn't valid JSON — open the editor and press Save"]
    : !s.vals || !Object.keys(s.vals).length ? ["No prompt yet", "Open the editor to set things up."] : null;
  // shown in an app only, where there is no node with a button under the card; a click on it is a click on the card
  const edit = el("button", "h3pb-btn"), foot = el("div", "h3pb-foot");
  edit.type = "button";
  edit.append(icon(PEN), "Edit prompt");
  foot.append(edit);
  if (unset) {
    hd.append(el("div", "h3pb-s", unset[0]), el("div", "h3pb-e", unset[1]));
    return face.replaceChildren(top, foot);
  }
  const line = sourcesLine(node);
  node.__h3pb.line = line;
  const sources = el("div", "h3pb-l", line);
  sources.title = line; // the line is cut short when it does not fit
  face.classList.toggle("h3pb-wired", line !== OWN_SOURCES);
  hd.append(headline(s.summary), sources);
  const n = Number(s.warnings);
  if (Number.isInteger(n) && n > 0) top.append(el("span", "h3pb-w", `${n} warning${n === 1 ? "" : "s"}`));
  face.replaceChildren(top, excerpt(s.preview), foot);
  fit(face);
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
  const face = el("h3pb-card", "h3pb-face");
  face.title = "Click to edit";
  face.addEventListener("click", () => openEditor(node));
  face.refresh = () => refreshSources(node);
  node.__h3pb = { face };
  const panel = node.addDOMWidget("h3pb_summary", "h3pb_summary", face, { serialize: false, getMinHeight: () => FACE_H, getMaxHeight: () => FACE_H });
  panel.label = "Prompt"; // what ComfyUI's App Mode lists this input as. Its name stays: saved apps point at it.
  noSerialize(panel);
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

// ---------- one-click wiring fixes: the only place this add-on changes the graph ----------
// The editor (an iframe) asks with {type:"h3pb:fix", id, links:[{from:[nodeId, outputName], to:[nodeId, inputName]}]} when the
// user clicks a fix on its Wiring card. That message is not trusted: everything is checked here, against the graph as it is
// at this moment. A fix may only plug one of THIS node's outputs into the like-named free input of a MiniMax H3 node, by the
// pairs below. So no seconds value can reach a frames input (duration_s and other nodes' outputs are not on the list), and a
// link the user made is never replaced (LGraphNode.connect would replace it without asking).
// The request must also be one the card can show a button for:
//  - the target is an H3 node the card can be about: the first one in readGraph's order, or the first of its kind there (the
//    card picks by the editor's mode, which only the editor knows);
//  - the links are the whole fix: one link for prompt, length and refsize; for size both sides, or just one side when the
//    other already comes from this node. Half a size (one side set here, the other left on the H3 node) is never made.
const FIXES = {
  prompt: [["prompt", "prompt"]],
  length: [["length_frames", "length"]],
  size: [["width", "width"], ["height", "height"]],
  refsize: [["ref_image_size", "ref_image_size"]],
};
const OUTPUT_TYPE = { prompt: "STRING", length_frames: "INT", width: "INT", height: "INT", ref_image_size: "COMBO" }; // h3_ui.RETURN_TYPES
const NO = {
  unknown: "the request isn't one this add-on offers.",
  self: "this node is no longer in the workflow.",
  target: "the MiniMax H3 node is no longer in the workflow.",
  socket: "a socket it needs is no longer there.",
  taken: "the input already has a connection, and a fix never replaces one.",
  type: "the two sockets don't take the same kind of value.",
  redirect: "another extension redirects connections on that node, so it is safer to connect it by hand.",
  api: "this version of ComfyUI doesn't offer the calls it needs.",
  refused: "ComfyUI refused the connection.",
  unreadable: "the workflow couldn't be read.",
  blind: "this version of ComfyUI doesn't say whether the input already has a connection, so it is safer to connect it by hand.",
  stuck: "ComfyUI refused the connection, and a link that was already made couldn't be taken back: check the H3 node's inputs.",
};
const only = (slots, name) => { const hits = slots.map((s, i) => (s.name === name ? i : -1)).filter(i => i >= 0); return hits.length === 1 ? hits[0] : -1; };
// the link in input `inp` of `target` is one this node's output `out` makes
const isOurs = (graph, node, target, out, inp) => {
  const l = inputLinkOf(graph, target, inp);
  return !!l && l.origin_id === node.id && l.origin_slot === out && l.target_id === target.id && l.target_slot === inp;
};

// What the request would do, checked against the graph as it is now: {graph, target, steps:[{out, inp}]} or {no: reason}.
function planFix(node, m) {
  if (!m || typeof m.id !== "string" || !Object.hasOwn(FIXES, m.id)) return { no: NO.unknown };
  const pairs = FIXES[m.id];
  if (!Array.isArray(m.links) || m.links.length < 1 || m.links.length > pairs.length) return { no: NO.unknown };
  const graph = node.graph;
  if (!graph || typeof graph !== "object" || nodeId(node.id) === null || nodeOf(graph, node.id) !== node) return { no: NO.self };
  const outs = slotsOf(node.outputs), steps = [], used = new Set();
  let target = null;
  for (const l of m.links) {
    if (!l || typeof l !== "object" || !Array.isArray(l.from) || !Array.isArray(l.to) || l.from.length !== 2 || l.to.length !== 2) return { no: NO.unknown };
    const [fromId, outName] = l.from, [toId, inName] = l.to;
    if (typeof outName !== "string" || typeof inName !== "string" || !pairs.some(([o, i]) => o === outName && i === inName) || used.has(outName)) return { no: NO.unknown };
    used.add(outName);
    if (fromId !== node.id || nodeId(toId) === null) return { no: NO.unknown }; // only this node's own outputs
    const t = nodeOf(graph, toId);
    if (!t) return { no: NO.target };
    if (t === node || !H3_TYPES.includes(classOf(t)) || (target && t !== target)) return { no: NO.unknown };
    target = t;
    const out = only(outs, outName), inp = only(slotsOf(t.inputs), inName);
    if (out < 0 || inp < 0) return { no: NO.socket };
    const input = slotsOf(t.inputs)[inp];
    // never onto an input that has a link, and never when nothing can say whether it has one
    const taken = plugged(t, inp);
    if (taken === null) return { no: NO.blind };
    if (taken) return { no: NO.taken };
    // the output must be the kind h3_ui declares for that name, and the input must take it
    if (outs[out].type !== OUTPUT_TYPE[outName] || typeof input.type !== "string" || !typesFit(outs[out].type, input.type)) return { no: NO.type };
    steps.push({ out, inp });
  }
  // only an H3 node the card can be about (see above)
  const prompt = only(outs, "prompt"), shown = h3Nodes(graph, prompt < 0 ? [] : targetsOf(graph, node, prompt));
  if (target !== shown[0] && !H3_TYPES.some(type => shown.find(n => classOf(n) === type) === target)) return { no: NO.unknown };
  // the whole fix: a side of the size that is not asked for must already come from this node
  for (const [o, i] of pairs) {
    if (used.has(o)) continue;
    const out = only(outs, o), inp = only(slotsOf(target.inputs), i);
    if (out < 0 || inp < 0 || !isOurs(graph, node, target, out, inp)) return { no: NO.unknown };
  }
  // a node that moves an incoming link to another input (LGraphNode.onBeforeConnectInput) could have it land on a taken one
  if (typeof target.onBeforeConnectInput === "function") return { no: NO.redirect };
  if (typeof node.connect !== "function" || typeof target.disconnectInput !== "function") return { no: NO.api };
  return { graph, target, steps };
}

const changeTracker = () => app.extensionManager?.workflow?.activeWorkflow?.changeTracker;
const quietly = f => { try { return f(); } catch (err) { console.warn("[H3 Prompt Builder]", err); return undefined; } };

// Carry out one fix the editor asked for: all of its links, or none. -> {ok:true} or {ok:false, reason}.
// One Ctrl+Z: ComfyUI's undo keeps whole-graph snapshots (scripts/changeTracker.ts) and takes none between
// canvas.emitBeforeChange() and emitAfterChange(), then one at the end; so the links made here are a single step. What the
// user did just before is put into the history first, so that step holds this fix and nothing else. If a link fails, the
// ones already made are taken out again inside the same group: the graph is as it was, and no step is recorded.
export function applyFix(node, m) {
  let plan;
  try {
    plan = planFix(node, m);
  } catch (err) {
    console.warn("[H3 Prompt Builder] couldn't check the fix against the graph", err);
    plan = { no: NO.unreadable };
  }
  if (plan.no) return { ok: false, reason: plan.no };
  const { graph, target, steps } = plan, canvas = app.canvas, made = [];
  quietly(() => changeTracker()?.captureCanvasState?.());
  let ok = true, clean = true;
  quietly(() => canvas?.emitBeforeChange?.());
  quietly(() => graph.beforeChange?.());
  try {
    for (const s of steps) {
      let link = null;
      try {
        link = node.connect(s.out, target, s.inp);
      } catch (err) {
        console.warn("[H3 Prompt Builder] connect failed", err);
      }
      const landed = isOurs(graph, node, target, s.out, s.inp);
      if (landed) made.push(s);
      if (!link || !landed) { ok = false; break; }
    }
    if (!ok) {
      for (const s of made.reverse()) {
        // only ever a link this call made
        if (isOurs(graph, node, target, s.out, s.inp)) quietly(() => target.disconnectInput(s.inp));
        if (plugged(target, s.inp) !== false) clean = false;
      }
    }
  } finally {
    quietly(() => graph.afterChange?.());
    quietly(() => canvas?.emitAfterChange?.());
  }
  quietly(() => target.setDirtyCanvas?.(true, true));
  markWorkflowChanged(); // a frontend whose undo does not follow the group still gets one step: everything above ran in one go
  return ok ? { ok: true } : { ok: false, reason: clean ? NO.refused : NO.stuck };
}

async function getJSON(route, fallback) {
  try {
    const r = await api.fetchApi(route);
    return r.ok ? await r.json() : fallback;
  } catch {
    return fallback;
  }
}

// ---------- saved characters: one file in ComfyUI's user data ----------
// The editor keeps its library of saved characters in the user's data folder, so it outlives the browser's storage and is
// the same in every browser of that user. It asks with "h3pb:chars:get" and "h3pb:chars:put" and never names a file: the two
// names below are the only ones read or written here, whatever a message says, and what is written is built here from the
// known fields of a well-formed list (a message could be forged; it could then only store a character).
// The calls (frontend main, packages/api-client/src/ComfyApi.ts; ComfyUI master, app/user_manager.py, both read 15 Dec 2026):
//   api.getUserData(file)               -> the Response of GET /userdata/{file}: 404 when there is no such file yet.
//   api.storeUserData(file, data, opts) -> POST /userdata/{file}?overwrite=..; with opts.stringify false `data` is the body as it
//                                          is; with opts.throwOnError false a refusal is a Response to read, not an exception.
// A ComfyUI without them, a server that refuses and a network that drops all end as {ok: false}: the editor then keeps the
// library in the browser's storage and says so.
const CHAR_FILE = "h3_prompt_builder_characters.json";
const CHAR_ASIDE = "h3_prompt_builder_characters.unreadable.json"; // what the file held when the editor could not read it
const CHAR_KEYS = ["identity", "appearance", "attire", "state", "prop", "age", "build", "hair", "mood", "palette", "marks", "voice", "accent"];
const CHAR_MAX = 200, CHAR_BYTES = 256 * 1024, CHAR_NAME = 120, CHAR_VAL = 200; // the editor's own limits (a name: 60 characters)
const CHAR_HAND = 4 * 1024 * 1024; // a file longer than this is not handed to the editor at all
const AS_TEXT = { overwrite: true, stringify: false, throwOnError: false };
const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);

// -> {ok: false} | {ok: true, found: false} | {ok: true, found: true, text}; text is null for a file too long to hand over.
// The text is not parsed here: the editor reads it as untrusted data, and keeps what it cannot read for the user to save.
async function readCharacters() {
  try {
    if (typeof api.getUserData !== "function") return { ok: false };
    const r = await api.getUserData(CHAR_FILE);
    if (r.status === 404) return { ok: true, found: false };
    if (!r.ok) return { ok: false };
    const t = await r.text();
    return { ok: true, found: true, text: t.length <= CHAR_HAND ? t : null };
  } catch {
    return { ok: false };
  }
}

// The list as it is stored: every entry {name, t, fields} with the known fields as short strings, or null for anything else.
function characterList(list) {
  if (!Array.isArray(list) || list.length > CHAR_MAX) return null;
  const out = [];
  for (const c of list) {
    if (!c || typeof c !== "object" || typeof c.name !== "string" || !c.name || c.name.length > CHAR_NAME) return null;
    if (!c.fields || typeof c.fields !== "object" || Array.isArray(c.fields)) return null;
    const fields = {};
    for (const k of CHAR_KEYS) {
      if (!own(c.fields, k)) continue;
      const x = c.fields[k];
      if (typeof x !== "string" || x.length > CHAR_VAL) return null;
      if (x) fields[k] = x;
    }
    if (!fields.identity) return null;
    out.push({ name: c.name, t: typeof c.t === "number" && Number.isFinite(c.t) ? c.t : 0, fields });
  }
  return out;
}

// -> whether the list is now the file. aside: first copy what the file holds to CHAR_ASIDE (the editor could not read it);
// if that copy cannot be made, nothing is written.
async function writeCharacters(list, aside) {
  try {
    const clean = characterList(list);
    if (!clean || typeof api.storeUserData !== "function" || typeof api.getUserData !== "function") return false;
    const body = JSON.stringify({ app: "h3-prompt-builder", kind: "characters", v: 1, characters: clean });
    if (body.length > CHAR_BYTES) return false;
    if (aside === true) {
      const r = await api.getUserData(CHAR_FILE);
      if (r.status !== 404) {
        if (!r.ok) return false;
        const kept = await api.storeUserData(CHAR_ASIDE, await r.text(), AS_TEXT);
        if (kept.status !== 200) return false;
      }
    }
    const done = await api.storeUserData(CHAR_FILE, body, AS_TEXT);
    return done.status === 200;
  } catch {
    return false;
  }
}
let charWrites = Promise.resolve(); // one write at a time, in the order asked

// The node the editor was opened on, as the workflow has it now. An undo in ComfyUI (its change tracker hears Ctrl+Z on the
// window before anything here can stop it) loads the workflow again: the node the editor was opened on is then in no graph,
// and a new node object has its id. -> that live node; null when the workflow no longer has such a node; and the node as it
// was opened when no graph can be asked at all (an odd graph must not stop a save).
function liveNode(node) {
  const id = nodeId(node.id);
  let asked = false;
  if (id !== null) {
    for (const g of new Set([node.graph, app.canvas?.graph, app.rootGraph ?? app.graph])) {
      if (!g || typeof g !== "object" || typeof g.getNodeById !== "function") continue;
      let n;
      try {
        n = g.getNodeById(id);
      } catch {
        continue;
      }
      asked = true;
      if (n === node) return node;
      if (n && typeof n === "object" && classOf(n) === NODE && stateWidget(n)) return n;
    }
  }
  return asked ? null : node;
}

// Light or dark, as ComfyUI's page is now: read from the page's own background, which every colour palette sets. "" when
// the page does not say.
function hostTheme() {
  const m = /^rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:\s*[,/]\s*([\d.]+%?))?/.exec(getComputedStyle(document.body).backgroundColor);
  if (!m || (m[4] !== undefined && parseFloat(m[4]) < (m[4].endsWith("%") ? 50 : 0.5))) return "";
  return 0.2126 * m[1] + 0.7152 * m[2] + 0.0722 * m[3] < 128 ? "dark" : "light";
}

// The theme the editor will come up in: its own setting when that is light or dark (builder.html keeps it in this origin's
// storage), else ComfyUI's. The window waits in that colour, so nothing flashes when the editor appears.
function editorTheme(host) {
  try {
    const own = JSON.parse(localStorage.getItem("h3pb.theme") ?? "null");
    if (own === "light" || own === "dark") return own;
  } catch {
    // no storage, or not the editor's: ComfyUI's theme it is
  }
  return host;
}

function openEditor(node) {
  const up = document.getElementById(OVERLAY_ID);
  if (up && !up.classList.contains("h3pb-out")) return; // one editor at a time
  up?.remove(); // a window on its way out makes room at once
  addStyle();
  const card = node.__h3pb?.face, host = hostTheme(), theme = editorTheme(host);
  const from = document.activeElement; // where the keyboard was: it goes back there
  const overlay = el("div"), win = el("div", "h3pb-win"), wait = el("div", "h3pb-wait");
  overlay.id = OVERLAY_ID;
  overlay.setAttribute("role", "dialog");
  overlay.setAttribute("aria-modal", "true");
  overlay.setAttribute("aria-label", "H3 Prompt Builder");
  if (theme) overlay.dataset.theme = theme;
  wait.append(icon(SLATE));
  const frame = document.createElement("iframe");
  frame.title = "H3 Prompt Builder";
  // ComfyUI only sends no-store for .js/.css; always load the current editor. It is told ComfyUI's theme, and whether it
  // was opened from an app's list of inputs, where nobody need know what a node is.
  frame.src = `${BUILDER_URL}&v=${Date.now()}${host ? `&theme=${host}` : ""}${card?.dataset.ctx === "app" ? "&host=app" : ""}`;
  win.append(wait, frame);
  overlay.append(win);
  document.body.append(overlay);

  // The editor is served by ComfyUI itself, next to this file: messages go only to, and are taken only from, a page of this
  // origin in that frame. Should the frame ever show another site, it hears nothing and is not listened to.
  const ask = msg => frame.contentWindow?.postMessage(msg, location.origin);
  let ready = false, sent = false, closed = false;
  // The window appears when the editor has the node's settings: no empty page, no settings that change under the eye.
  const show = () => overlay.classList.add("h3pb-on");
  frame.addEventListener("load", () => setTimeout(() => ready || show(), 1500)); // a page that is not the editor is shown as it is
  const close = () => {
    if (closed) return;
    closed = true;
    removeEventListener("message", onMessage);
    removeEventListener("keydown", onKey, true);
    // the keyboard goes back to where it was. A Save has drawn the card anew: then that is the card's new button.
    const back = from?.isConnected ? from : from?.matches?.(".h3pb-btn") ? card?.querySelector(".h3pb-btn") : null;
    if (back && back !== document.body) back.focus?.({ preventScroll: true });
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return overlay.remove();
    overlay.classList.add("h3pb-out"); // a short fade; ComfyUI's keys are its own again already
    overlay.addEventListener("animationend", e => e.target === overlay && overlay.remove());
    setTimeout(() => overlay.remove(), 400); // should the fade never end
  };
  // Asked to close: the editor answers, after asking about unsaved changes. Before it has the settings there is nothing to
  // lose and maybe nobody to answer, so the window just closes.
  const leave = () => (sent ? ask({ type: "h3pb:requestClose" }) : close());
  const onKey = e => {
    // keep ComfyUI's shortcuts away while the editor is open
    if (e.key === "Escape") leave();
    e.stopPropagation();
  };
  const onMessage = async e => {
    if (e.source !== frame.contentWindow || e.origin !== location.origin || !e.data || typeof e.data !== "object") return;
    const m = e.data;
    if (m.type === "h3pb:ready") {
      ready = true;
      // the index of the extra option packs is small; each of their lists is fetched when the editor asks (h3pb:cat)
      const [config, embeddings, packs] = await Promise.all([getJSON("/h3pb/config", null), getJSON("/embeddings", []), getJSON("/h3pb/packs", null)]);
      const init = { type: "h3pb:init", config, packs, state: readState(node) || {}, embeddings: Array.isArray(embeddings) ? embeddings : [],
                     wired: wiredInputs(node), lengthWired: wiredInputs(node).length };
      if (closed) return;
      try {
        ask({ ...init, graph: readGraph(node) });
      } catch (err) {
        // facts that cannot be posted must not keep the editor shut
        console.warn("[H3 Prompt Builder] couldn't send the graph to the editor", err);
        ask({ ...init, graph: { ok: false } });
      }
      sent = true;
      frame.contentWindow?.focus();
      requestAnimationFrame(() => requestAnimationFrame(show)); // two frames: the editor has drawn the settings
    } else if (m.type === "h3pb:save" && m.state) {
      // written to the node the workflow has now, which after an undo is not the object the editor was opened on
      const live = liveNode(node);
      if (!live) return ask({ type: "h3pb:unsaved" }); // the editor stays open and says so: the prompt can still be copied
      writeState(live, JSON.stringify(m.state));
      live.setDirtyCanvas?.(true, true);
      markWorkflowChanged();
      paintFace(live);
      close();
    } else if (m.type === "h3pb:fix") {
      // asked by a click on the editor's Wiring card; checked and carried out in applyFix, answered with the graph as it now is
      const live = liveNode(node);
      const result = live ? applyFix(live, m) : { ok: false, reason: NO.self };
      const answer = { type: "h3pb:fixed", id: text(m.id), ...result };
      try {
        ask({ ...answer, graph: readGraph(live ?? node) });
      } catch (err) {
        console.warn("[H3 Prompt Builder] couldn't send the graph to the editor", err);
        ask({ ...answer, graph: { ok: false } });
      }
    } else if (m.type === "h3pb:cat") {
      // one list of an extra option pack, with its prebuilt search keys; null when the server has no such list
      const ok = typeof m.pack === "string" && typeof m.category === "string";
      const data = ok ? await getJSON(`/h3pb/pack/${encodeURIComponent(m.pack)}/${encodeURIComponent(m.category)}`, null) : null;
      ask({ type: "h3pb:cat", id: m.id, data });
    } else if (m.type === "h3pb:chars:get") {
      ask({ type: "h3pb:chars", op: "get", ...(await readCharacters()) });
    } else if (m.type === "h3pb:chars:put") {
      const n = typeof m.n === "number" && Number.isFinite(m.n) ? m.n : 0;
      const turn = charWrites.then(() => writeCharacters(m.list, m.backup)); // (writeCharacters does not throw)
      charWrites = turn;
      ask({ type: "h3pb:chars", op: "put", n, ok: (await turn) === true });
    } else if (m.type === "h3pb:cancel") {
      close();
    }
  };
  overlay.addEventListener("mousedown", e => { if (e.target === overlay) leave(); });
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
    const drawn = nodeType.prototype.onDrawForeground;
    nodeType.prototype.onDrawForeground = function () {
      const r = drawn?.apply(this, arguments);
      refreshSources(this);
      return r;
    };
  },
});
