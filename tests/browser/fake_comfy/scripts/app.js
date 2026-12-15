// Stand-in for ComfyUI's /scripts/app.js shim: collects extensions, and has the bits of the real app
// the add-on touches: app.canvas (BaseWidget.setValue reads canvas.graph_mouse), the active
// workflow's change tracker (captureCanvasState marks the workflow modified and records an undo step),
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
}
export const app = {
  extensions: [],
  registerExtension(ext) { this.extensions.push(ext); },
  canvas: { graph_mouse: [0, 0] },
  graph: new FakeGraph(),
  extensionManager: { workflow: { activeWorkflow: { changeTracker: { captured: 0, captureCanvasState() { this.captured++; } } } } },
};
window.__app = app;
