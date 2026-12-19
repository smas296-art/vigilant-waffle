// visual-word-magic in ComfyUI.
// The H3 Prompt node shows a compact card: the reel as a strip of frames, the scene in a sentence, the prompt as it will
// run, and an "Edit" button that opens the app (web/app.js) full-window. Its scene fields, beats and rarely used inputs
// are folded away into the app; the mode, seconds, ratio, megapixels and seed stay on the node as ordinary widgets.
// The H3 Subject node shows its inputs as one card (web/ui.js).
// The hidden widgets still hold every value, so workflows, the API and other nodes see the same inputs as before.
import { app } from "../../scripts/app.js";
import { attachLab } from "./lab.js";
import { openApp } from "./app.js";
import { arrowSVG, frameSVG, ratioOf } from "./board.js";
import { W, button, chainNodes, closePop, css, el, hide, icon, noSerialize, post, setW, subjectCard, theme, valuesOf } from "./ui.js";

const graphP = fetch(new URL("./graph.json", import.meta.url)).then((r) => r.json());
const NOTES = new WeakMap(); // node -> its card's state
const KEEP = ["mode", "seconds", "aspect_ratio", "megapixels", "seed", "control_after_generate"]; // widgets that stay on the node
const CSS = `
.vwm{font:12.5px/1.35 var(--vw-sans);color:var(--vw-ink);background:var(--vw-panel);border-radius:9px;display:flex;flex-direction:column;gap:9px;
  height:100%;box-sizing:border-box;padding:11px 12px 12px;min-height:0}
.vwm-bar{display:flex;gap:6px;align-items:center}
.vwm-bar .grow{flex:1}
.vwm-warn{font:500 11.5px/1 var(--vw-sans);color:var(--vw-warn);cursor:pointer;display:inline-flex;gap:5px;align-items:center;padding:5px 2px}
.vwm-warn.ok{color:var(--vw-ok);cursor:default}
.vwm-strip{display:flex;gap:5px;flex:none;overflow:hidden;cursor:pointer}
.vwm-strip .f{flex:1 1 0;min-width:0;max-width:96px;aspect-ratio:var(--ar,1.78);max-height:76px;position:relative;border-radius:4px;overflow:hidden;
  background:var(--vw-bg);border:1px solid var(--vw-line);color:var(--vw-mute)}
.vwm-strip .f>svg:first-child{position:absolute;inset:0;width:100%;height:100%}
.vwm-strip .f .figure{fill:currentColor}.vwm-strip .f .ground{fill:color-mix(in srgb,var(--vw-line) 70%,transparent)}.vwm-strip .f .near{fill:var(--vw-panel)}
.vwm-strip .f .vw-ico{position:absolute;right:4px;bottom:4px;width:11px;height:11px;color:var(--vw-web);stroke-width:2.2}
.vwm-strip .f i{position:absolute;left:4px;top:3px;font:500 9.5px/1 var(--vw-mono);color:var(--vw-faint);font-style:normal}
.vwm-strip:hover .f{border-color:var(--vw-mute)}
.vwm-size{font:11px/1.2 var(--vw-mono);color:var(--vw-mute);font-variant-numeric:tabular-nums;flex:none}
.vwm-who{font:15px/1.4 var(--vw-serif);flex:none;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:1.4em}
.vwm-who b{font:600 10.5px/1 var(--vw-mono);color:var(--vw-bg);background:var(--vw-ink);border-radius:3px;padding:2px 4px;margin-right:5px;vertical-align:.12em}
.vwm-out{flex:1 1 auto;min-height:96px;overflow:auto;white-space:pre-wrap;word-break:break-word;margin:0;padding:9px 11px;border-radius:6px;
  background:var(--vw-bg);font:11.5px/1.55 var(--vw-mono);color:var(--vw-mute);user-select:text}
.vwm-out .h{color:var(--vw-mine)}
.vwm-out .s{color:var(--vw-web)}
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
  ui.size.textContent = res ? `${res.width} × ${res.height} · ${res.seconds} s · ${res.frames} frames` : "…";
  ui.warn.replaceChildren(...(res ? [icon(n ? "warn" : "check"), n ? `${n} note${n === 1 ? "" : "s"}` : "checked"] : []));
  ui.warn.className = "vwm-warn" + (n ? "" : " ok");
  ui.warn.title = n ? res.notes.map((x) => "• " + x).join("\n") : "The checker found no problems.";
  // the reel, one frame a shot
  const q = ratioOf(W(node, "aspect_ratio")?.value);
  ui.strip.style.setProperty("--ar", String(q));
  ui.strip.replaceChildren(...(res?.shot_cuts || []).slice(0, 8).map((c, i) => {
    const f = el("div", "f");
    f.innerHTML = frameSVG({ framing: c.framing, kind: res.kind, ratio: q }) + arrowSVG(c.move);
    f.append(el("i", "", String(i + 1)));
    f.title = `Shot ${i + 1}: ${[c.framing, c.move].filter(Boolean).join(", ") || "the scene's framing"}`;
    return f;
  }));
  ui.strip.title = res ? (res.planned ? `${res.reel}, ${res.pace} pace: ${res.shots} shot${res.shots === 1 ? "" : "s"}, planned by the web. Click to edit.` : "Your own beats. Click to edit.") : "";
  // who, where, when: the scene in a line
  ui.who.replaceChildren();
  const where = ["place", "time", "weather"].map((f) => res?.values?.[f]).filter(Boolean).join(", ");
  for (const s of res?.subjects || []) ui.who.append(el("b", "", `S${s.n}`), `${s.noun || "?"}${s.source ? ` · ${s.source}` : ""}   `);
  if (where) ui.who.append(where);
  ui.who.title = ui.who.textContent;
  ui.out.replaceChildren();
  if (st.error) ui.out.append(el("span", "vwm-err", st.error));
  else if (!res) ui.out.textContent = "…";
  else
    for (const line of res.prompt.split("\n")) {
      const m = line.match(/^([a-z_]+):\s*(.*)$/);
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
  theme();
  css("vwm-css", CSS);
  for (const w of node.widgets || []) if (w.name && !KEEP.includes(w.name)) hide(w);
  const root = el("div", "vwm");
  root.addEventListener("pointerdown", (e) => e.stopPropagation()); // clicks in the card are not canvas drags
  root.addEventListener("wheel", (e) => e.target.closest(".vwm-out") && e.stopPropagation(), { passive: true });
  const ui = { size: el("div", "vwm-size"), warn: el("span", "vwm-warn"), who: el("div", "vwm-who"), out: el("pre", "vwm-out"), strip: el("div", "vwm-strip") };
  const st = { graph, root, ui, res: null, error: "", sig: "", app: null };
  NOTES.set(node, st);
  const host = {
    payload: () => payload(node),
    res: () => st.res,
    error: () => st.error,
    schedule: (ms) => schedule(node, ms),
    get app() { return st.app; },
    set app(a) { st.app = a; },
  };
  st.open = () => {
    const editor = openApp(node, graph, host);
    editor.lab ??= attachLab(editor, node, host, () => payload(node));
    return editor;
  };
  const edit = button("Edit", "edit", "Open the app: the cast, the scene, the reel and its shots, with the prompt beside them", st.open, "primary vwm-edit");
  const take = button("New take", "take", "The next take: everything the web picked is picked again; what you locked stays",
    () => (setW(node, "seed", (Number(W(node, "seed")?.value) || 0) + 1), schedule(node, 0)), "vwm-take");
  const copy = button("", "copy", "Copy the prompt", () => navigator.clipboard?.writeText(st.res?.prompt || ""), "icon quiet vwm-copy");
  ui.warn.onclick = () => st.res?.notes?.length && ((st.open().tab = "warn"), st.app.inspect("Script"), st.app.paint(true));
  ui.strip.onclick = st.open;
  const bar = el("div", "vwm-bar");
  bar.append(edit, take, copy, el("span", "grow"), ui.warn);
  root.append(bar, ui.strip, ui.who, ui.size, ui.out);
  const card = node.addDOMWidget("vwm_card", "vwm_card", root, { serialize: false, getMinHeight: () => 380 });
  card.label = "Prompt";
  noSerialize(card);
  for (const w of node.widgets || []) {
    if (w === card) continue;
    const cb = w.callback;
    w.callback = function (...a) {
      const r = cb?.apply(this, a);
      schedule(node);
      st.app?.lab?.changed();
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
  node.setSize([Math.max(node.size?.[0] ?? 0, 420), Math.max(node.computeSize?.()[1] ?? 0, 640)]);
  render(node);
  schedule(node, 0);
}

function subjectSetup(node, graph) {
  if (NOTES.has(node)) return;
  theme();
  for (const w of node.widgets || []) if (w.name) hide(w);
  const card = subjectCard(node, graph);
  NOTES.set(node, { card });
  const widget = node.addDOMWidget("vwm_subject", "vwm_subject", card.root, { serialize: false, getMinHeight: () => 640 });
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
  node.setSize([Math.max(node.size?.[0] ?? 0, 360), Math.max(node.computeSize?.()[1] ?? 0, 700)]);
}

app.registerExtension({
  name: "visual-word-magic.panel",
  async nodeCreated(node) {
    if (node.comfyClass === "VWMPrompt") setup(node, await graphP);
    else if (node.comfyClass === "VWMSubject") subjectSetup(node, await graphP);
  },
});
