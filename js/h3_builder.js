// MiniMax H3 Prompt Builder: compact node face + full-screen editor.
// ComfyUI loads every .js in this folder; the editor itself is builder.html next to this file.
import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

const NODE = "H3PromptBuilderUI";
const STATE = "builder_state";
const BUILDER_URL = new URL("./builder.html?embedded=1", import.meta.url).href;
const OVERLAY_ID = "h3pb-overlay";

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
.h3pb-face .h3pb-l{color:#5eead4;font-weight:600}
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

// The node's sockets win over what the editor saved (h3_core.build): length, else seconds, for the clip length, and
// width / height for that side of the size. Found by name, so their order on the node does not matter. Say so where the user looks.
const SOCKETS = ["length", "seconds", "width", "height"];
const wiredInputs = node => Object.fromEntries(SOCKETS.map(k => [k, !!node.inputs?.some(i => i.name === k && i.link != null)]));

function paintFace(node) {
  const face = node.__h3pb?.face;
  if (!face) return;
  const s = readState(node);
  if (s === null) return face.replaceChildren(el("div", "h3pb-e", "builder_state isn't valid JSON — open the editor and press Save"));
  if (!s.vals || !Object.keys(s.vals).length) return face.replaceChildren(el("div", "h3pb-e", "Open the editor to set things up."));
  const head = el("div", "h3pb-s", s.summary || "Saved settings");
  const n = Number(s.warnings) || 0;
  const wired = wiredInputs(node);
  if (wired.length || wired.seconds) head.append(el("span", "h3pb-l", ` · length from the ${wired.length ? "length" : "seconds"} input`));
  if (wired.width || wired.height) head.append(el("span", "h3pb-l", " · size from the width/height inputs"));
  if (n > 0) head.append(el("span", "h3pb-w", `${n} warning${n === 1 ? "" : "s"}`));
  face.replaceChildren(head, el("div", "h3pb-p", s.preview || ""));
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
  noSerialize(node.addDOMWidget("h3pb_summary", "h3pb_summary", face, { serialize: false, getMinHeight: () => 76, getMaxHeight: () => 76 }));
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
      ask({ type: "h3pb:init", config, state: readState(node) || {}, embeddings: Array.isArray(embeddings) ? embeddings : [],
             wired: wiredInputs(node), lengthWired: wiredInputs(node).length });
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
  },
});
