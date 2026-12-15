// Stand-in for ComfyUI's /scripts/app.js shim: collects extensions, and has the bits of the real app
// the add-on touches: app.canvas (BaseWidget.setValue reads canvas.graph_mouse), the active
// workflow's change tracker (captureCanvasState marks the workflow modified and records an undo step; see `tracker` below),
// and a graph the way LiteGraph keeps one in frontend 1.61 (LGraph.ts): _nodes, getNodeById, and the link store
// `links`, a Map that also answers links[id]; getLink(id) is the current way to read it.
export class FakeGraph {
  constructor() {
    this._nodes = [];
    this._nodes_by_id = {};
    this.lastNodeId = 0;
    this.lastLinkId = 0;
    const map = new Map();
    // LGraph.links is a Map behind a Proxy, so the deprecated graph.links[id] still works
    this.links = new Proxy(map, {
      get(t, k) {
        if (k in t) { const x = t[k]; return typeof x === "function" ? x.bind(t) : x; }
        return typeof k === "string" && /^\d+$/.test(k) ? t.get(+k) : undefined;
      },
    });
  }
  get nodes() { return this._nodes; }
  add(node) {
    node.id = ++this.lastNodeId;
    node.graph = this;
    this._nodes.push(node);
    this._nodes_by_id[node.id] = node;
    return node;
  }
  getNodeById(id) { return id != null && Object.hasOwn(this._nodes_by_id, id) ? this._nodes_by_id[id] ?? null : null; }
  getLink(id) { return id == null ? undefined : this.links.get(id); }
  // LGraph.beforeChange / afterChange (LGraph.ts, frontend 1.62): they call the canvas's onBeforeChange / onAfterChange hooks, which
  // nothing in the frontend sets. They do NOT reach the change tracker: only app.canvas.emitBeforeChange / emitAfterChange do.
  beforeChange() { this.beforeChanges = (this.beforeChanges || 0) + 1; app.canvas.onBeforeChange?.(this); }
  afterChange() { app.canvas.onAfterChange?.(this); }
  incrementVersion() { this._version = (this._version || 0) + 1; }
  // What the change tracker compares and restores (graph.serialize() in the real thing): the links, and each node's mode and widget values.
  serialize() {
    return {
      links: [...this.links.values()].map(l => [l.id, l.origin_id, l.origin_slot, l.target_id, l.target_slot, l.type]).sort((a, b) => a[0] - b[0]),
      nodes: this._nodes.map(n => ({ id: n.id, mode: n.mode, widgets_values: n.widgets.filter(w => w.serialize !== false).map(w => w.value) })),
    };
  }
  // Undo in the real frontend loads the earlier workflow again; here the same nodes get their earlier links and values back.
  restore(state) {
    this.links.clear();
    for (const n of this._nodes) { for (const i of n.inputs) i.link = null; for (const o of n.outputs) o.links = null; }
    for (const [id, origin_id, origin_slot, target_id, target_slot, type] of state.links) {
      const a = this.getNodeById(origin_id), b = this.getNodeById(target_id);
      if (!a || !b) continue;
      this.links.set(id, { id, origin_id, origin_slot, target_id, target_slot, type });
      (a.outputs[origin_slot].links ??= []).push(id);
      b.inputs[target_slot].link = id;
    }
    for (const s of state.nodes) {
      const n = this.getNodeById(s.id);
      if (!n) continue;
      n.mode = s.mode;
      n.widgets.filter(w => w.serialize !== false).forEach((w, i) => { if (i < s.widgets_values.length) w.value = s.widgets_values[i]; });
      n.onConfigure?.({});
    }
  }
}
// ChangeTracker (scripts/changeTracker.ts, frontend 1.62): undo is a stack of whole-graph snapshots. captureCanvasState() compares the
// graph with the last snapshot and, if it differs, pushes the earlier one: one undo step. While changeCount is above 0 (between
// beforeChange and afterChange) it captures nothing, and the outermost afterChange captures once: that is what makes several
// changes one Ctrl+Z. The real one is fed by mouse-up and key events in ComfyUI's own window, which an editor in an iframe never fires.
const tracker = {
  captured: 0, changeCount: 0, befores: 0, undoQueue: [], redoQueue: [], activeState: null,
  reset() { this.activeState = JSON.stringify(app.graph.serialize()); this.undoQueue.length = this.redoQueue.length = 0; },
  captureCanvasState() {
    this.captured++;
    if (this.changeCount > 0) return;
    const now = JSON.stringify(app.graph.serialize());
    if (this.activeState === null) { this.activeState = now; return; }
    if (now === this.activeState) return;
    this.undoQueue.push(this.activeState);
    this.redoQueue.length = 0;
    this.activeState = now;
  },
  beforeChange() { this.changeCount++; this.befores++; },
  afterChange() { if (this.changeCount === 0) return; if (!--this.changeCount) this.captureCanvasState(); },
  // Ctrl+Z: back to the snapshot before the last captured change. false when there is nothing to undo.
  undo() {
    const prev = this.undoQueue.pop();
    if (prev == null) return false;
    this.redoQueue.push(this.activeState);
    this.activeState = prev;
    app.graph.restore(JSON.parse(prev));
    return true;
  },
};
// LGraphCanvas.emitBeforeChange / emitAfterChange: a "litegraph:canvas" event on the canvas element, which bubbles to the document,
// where ChangeTracker.init listens and counts the active workflow's tracker up and down.
const canvasEl = document.createElement("canvas");
canvasEl.style.display = "none";
(document.body ?? document.documentElement).append(canvasEl);
const emit = subType => canvasEl.dispatchEvent(new CustomEvent("litegraph:canvas", { bubbles: true, detail: { subType } }));
document.addEventListener("litegraph:canvas", e => {
  if (e.detail.subType === "before-change") tracker.beforeChange();
  else if (e.detail.subType === "after-change") tracker.afterChange();
});
export const app = {
  extensions: [],
  registerExtension(ext) { this.extensions.push(ext); },
  canvas: { graph_mouse: [0, 0], canvas: canvasEl, emitBeforeChange() { emit("before-change"); }, emitAfterChange() { emit("after-change"); } },
  graph: new FakeGraph(),
  extensionManager: { workflow: { activeWorkflow: { changeTracker: tracker } } },
};
window.__app = app;
