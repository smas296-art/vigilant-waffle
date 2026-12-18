// visual-word-magic in ComfyUI: on the H3 Prompt node, every list re-ranks as you pick. Options that fit what is already
// picked move to the top; options that clash are taken out of the list (a value you already chose stays). The label
// says how many are hidden. The node's "why" output explains every pick when it runs.
import { app } from "../../scripts/app.js";
import { AUTO, OFF, rank } from "./rank.js";

const graphP = fetch(new URL("./graph.json", import.meta.url)).then((r) => r.json());

function refresh(node, graph) {
  const w = Object.fromEntries((node.widgets || []).map((x) => [x.name, x]));
  const picks = {};
  for (const f of graph.order) {
    const text = w[f + "_text"]?.value?.trim();
    if (!text && w[f] && w[f].value !== AUTO && w[f].value !== OFF) picks[f] = w[f].value;
  }
  for (const f of graph.order) {
    const cw = w[f];
    if (!cw) continue;
    const { fitting, hidden } = rank(graph, f, picks);
    const keep = fitting.map(([t]) => t);
    if (!keep.includes(cw.value) && cw.value !== AUTO && cw.value !== OFF) keep.push(cw.value);
    cw.options.values = [AUTO, OFF, ...keep];
    cw.label = hidden.length ? `${graph.labels[f] || f} (${hidden.length} clash)` : graph.labels[f] || f;
  }
  node.setDirtyCanvas?.(true, true);
}

app.registerExtension({
  name: "visual-word-magic.picks",
  async nodeCreated(node) {
    if (node.comfyClass !== "VWMPrompt") return;
    const graph = await graphP;
    for (const x of node.widgets || []) {
      if (!(x.name in graph.lists) && !x.name.endsWith("_text")) continue;
      const cb = x.callback;
      x.callback = function (...a) {
        const r = cb?.apply(this, a);
        refresh(node, graph);
        return r;
      };
    }
    refresh(node, graph);
  },
});
