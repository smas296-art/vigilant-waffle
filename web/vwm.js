// visual-word-magic in ComfyUI.
// The H3 Prompt node shows a compact card: the size, the length, the shots, the prompt as it will run, and an
// "Edit prompt" button that opens the app (web/app.js) full-window. Its scene fields, beats and rarely used inputs are
// folded away into the app; the mode, seconds, ratio, megapixels and seed stay on the node as ordinary widgets.
// The H3 Subject node shows its 17 inputs as one card (web/ui.js).
// The hidden widgets still hold every value, so workflows, the API and other nodes see the same inputs as before.
import { app } from "../../scripts/app.js";
import { openApp } from "./app.js";
import { W, chainNodes, closePop, css, el, hide, noSerialize, post, setW, subjectCard, valuesOf } from "./ui.js";

const graphP = fetch(new URL("./graph.json", import.meta.url)).then((r) => r.json());
const NOTES = new WeakMap(); // node -> its card's state
const KEEP = ["mode", "seconds", "aspect_ratio", "megapixels", "seed", "control_after_generate"]; // widgets that stay on the node
const CSS = `
.vwm{font:12px/1.35 system-ui,sans-serif;color:var(--input-text,#ddd);display:flex;flex-direction:column;gap:6px;height:100%;box-sizing:border-box;padding:2px 2px 4px;min-height:0}
.vwm button{font:inherit;color:inherit;background:var(--comfy-input-bg,#222);border:1px solid var(--border-color,#444);border-radius:6px;padding:3px 9px;cursor:pointer}
.vwm button:hover{border-color:#8ab}
.vwm-bar{display:flex;gap:4px;align-items:center;flex-wrap:wrap}
.vwm-edit{background:#2d4a33!important;border-color:#4a7!important;font-weight:600}
.vwm-size{opacity:.8;font-variant-numeric:tabular-nums;flex:0 0 auto}
.vwm-warn{margin-left:auto;color:#e9b44c;cursor:pointer}
.vwm-warn.ok{color:#7fb98a;cursor:default}
.vwm-who{opacity:.8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex:0 0 auto;min-height:1.35em}
.vwm-out{flex:1 1 auto;min-height:120px;overflow:auto;white-space:pre-wrap;word-break:break-word;margin:0;padding:6px 8px;border-radius:6px;
  background:var(--comfy-input-bg,#1b1b1b);font:11.5px/1.45 ui-monospace,Menlo,Consolas,monospace;user-select:text}
.vwm-out .h{color:#8ab4f8;font-weight:600}
.vwm-out .s{color:#e9b44c}
`;

function payload(node) {
  return {
    prompt: valuesOf(node),
    subjects: chainNodes(node, "subjects").map(valuesOf),
    refs: chainNodes(node, "refs").map(valuesOf),
  };
}

function render(node) {
  const st = NOTES.get(node);
  if (!st) return;
  const { res, ui } = st;
  const n = res?.notes?.length || 0;
  ui.size.textContent = res ? `${res.width}×${res.height} · ${res.seconds} s · ${res.frames} f · ${res.shots} shot${res.shots === 1 ? "" : "s"}` : "…";
  ui.warn.textContent = !res ? "" : n ? `⚠ ${n}` : "✓ checks";
  ui.warn.className = "vwm-warn" + (n ? "" : " ok");
  ui.warn.title = n ? res.notes.map((x) => "• " + x).join("\n") : "No problems found.";
  const who = (res?.subjects || []).map((s) => `S${s.n} ${s.noun || "?"}` + (s.source ? ` (${s.source})` : "")).join(" · ");
  const where = ["place", "time"].map((f) => res?.values?.[f]).filter(Boolean).join(", ");
  ui.who.textContent = [who, where].filter(Boolean).join(" — ");
  ui.who.title = ui.who.textContent;
  ui.out.replaceChildren();
  if (st.error) ui.out.append(el("span", "vwm-err", st.error));
  else if (!res) ui.out.textContent = "…";
  else
    for (const line of res.prompt.split("\n")) {
      const m = line.match(/^([a-z_]+):(.*)$/);
      if (m) ui.out.append(el("span", "h", m[1] + ":"));
      for (const part of (m ? m[2] : line).split(/(\[Shot \d+\])/))
        ui.out.append(/^\[Shot \d+\]$/.test(part) ? el("span", "s", part) : document.createTextNode(part));
      ui.out.append(document.createTextNode("\n"));
    }
  st.app?.paint();
}

async function refresh(node) {
  const st = NOTES.get(node);
  if (!st) return;
  const body = JSON.stringify(payload(node));
  st.sig = body;
  try {
    const data = await post("/vwm/preview", body);
    if (st.sig !== body) return; // a newer edit is on its way
    st.error = "";
    st.res = data;
    if (data.showcase) st.showcase = data.showcase;
  } catch (e) {
    st.error = "No live preview: " + e.message;
  }
  render(node);
}

function schedule(node, ms = 250) {
  const st = NOTES.get(node);
  if (!st) return;
  clearTimeout(st.t);
  st.t = setTimeout(() => refresh(node), ms);
}

function setup(node, graph) {
  if (NOTES.has(node)) return;
  css("vwm-css", CSS);
  for (const w of node.widgets || []) if (w.name && !KEEP.includes(w.name)) hide(w);
  const root = el("div", "vwm");
  root.addEventListener("pointerdown", (e) => e.stopPropagation()); // clicks in the card are not canvas drags
  root.addEventListener("wheel", (e) => e.target.closest(".vwm-out") && e.stopPropagation(), { passive: true });
  const ui = { size: el("span", "vwm-size"), warn: el("span", "vwm-warn"), who: el("div", "vwm-who"), out: el("pre", "vwm-out") };
  const st = { graph, root, ui, res: null, error: "", sig: "", app: null, showcase: "" };
  NOTES.set(node, st);
  const host = {
    res: () => st.res,
    error: () => st.error,
    schedule: (ms) => schedule(node, ms),
    showcase: () => st.showcase,
    get app() { return st.app; },
    set app(a) { st.app = a; },
  };
  st.open = () => openApp(node, graph, host);
  const edit = el("button", "vwm-edit", "✎ Edit prompt");
  edit.title = "Open the app: the scene, the cast, the shots and beats, with the prompt beside them";
  edit.onclick = st.open;
  const take = el("button", "", "🎲 New take");
  take.title = "Next seed: every auto field picks again; locked fields stay";
  take.onclick = () => (setW(node, "seed", (Number(W(node, "seed")?.value) || 0) + 1), schedule(node, 0));
  const copy = el("button", "", "Copy");
  copy.title = "Copy the prompt";
  copy.onclick = () => navigator.clipboard?.writeText(st.res?.prompt || "").then(() => (copy.textContent = "Copied"));
  ui.warn.onclick = () => st.res?.notes?.length && ((st.open().tab = "warn"), st.app.paint(true));
  const bar = el("div", "vwm-bar");
  bar.append(edit, take, copy, ui.warn);
  root.append(bar, ui.size, ui.who, ui.out);
  const card = node.addDOMWidget("vwm_card", "vwm_card", root, { serialize: false, getMinHeight: () => 250 });
  card.label = "Prompt";
  noSerialize(card);
  for (const w of node.widgets || []) {
    if (w === card) continue;
    const cb = w.callback;
    w.callback = function (...a) {
      const r = cb?.apply(this, a);
      schedule(node);
      return r;
    };
  }
  // a Subject or Reference node up the chain changed: look once a second for a different preview request
  st.tick = setInterval(() => {
    if (document.hidden || !node.graph) return;
    if (JSON.stringify(payload(node)) !== st.sig) schedule(node, 0);
    else if (st.app) for (const c of st.app.cards.values()) c.sync();
  }, 1000);
  const removed = node.onRemoved;
  node.onRemoved = function () {
    clearInterval(st.tick);
    st.app?.close();
    closePop();
    return removed?.apply(this, arguments);
  };
  node.setSize([Math.max(node.size?.[0] ?? 0, 420), Math.max(node.computeSize?.()[1] ?? 0, 470)]);
  render(node);
  schedule(node, 0);
}

function subjectSetup(node, graph) {
  if (NOTES.has(node)) return;
  for (const w of node.widgets || []) if (w.name) hide(w);
  const card = subjectCard(node, graph);
  NOTES.set(node, { card });
  const widget = node.addDOMWidget("vwm_subject", "vwm_subject", card.root, { serialize: false, getMinHeight: () => 600 });
  widget.label = "Subject";
  noSerialize(widget);
  const tick = setInterval(() => !document.hidden && node.graph && card.sync(), 1000);
  const removed = node.onRemoved;
  node.onRemoved = function () {
    clearInterval(tick);
    card.destroy();
    closePop();
    return removed?.apply(this, arguments);
  };
  node.setSize([Math.max(node.size?.[0] ?? 0, 360), Math.max(node.computeSize?.()[1] ?? 0, 660)]);
}

app.registerExtension({
  name: "visual-word-magic.panel",
  async nodeCreated(node) {
    if (node.comfyClass === "VWMPrompt") setup(node, await graphP);
    else if (node.comfyClass === "VWMSubject") subjectSetup(node, await graphP);
  },
});
