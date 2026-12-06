// Stand-in for ComfyUI's /scripts/app.js shim: collects extensions, and has the bits of the real app
// the add-on touches: app.canvas (BaseWidget.setValue reads canvas.graph_mouse) and the active
// workflow's change tracker (captureCanvasState marks the workflow modified and records an undo step).
export const app = {
  extensions: [],
  registerExtension(ext) { this.extensions.push(ext); },
  canvas: { graph_mouse: [0, 0] },
  extensionManager: { workflow: { activeWorkflow: { changeTracker: { captured: 0, captureCanvasState() { this.captured++; } } } } },
};
window.__app = app;
