// visual-word-magic in ComfyUI. On the H3 Prompt node, the 13 field lists and their text boxes are folded into one
// compact panel: a row per field (auto / locked / off, and its value), a searchable picker with the best fits first and
// clashes greyed, and a live preview of the prompt, why and warnings, updated as you edit, before you run.
// On the H3 Subject node, its 17 inputs fold into a card the same way, with the line the prompt will write for it.
// The hidden widgets still hold every value, so workflows, the API and other nodes see the same inputs as before.
import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { AUTO, OFF, rank } from "./rank.js";

const graphP = fetch(new URL("./graph.json", import.meta.url)).then((r) => r.json());
const NOTES = new WeakMap(); // node -> its panel state
const CSS = `
.vwm{font:12px/1.35 system-ui,sans-serif;color:var(--input-text,#ddd);display:flex;flex-direction:column;gap:6px;height:100%;box-sizing:border-box;padding:2px 2px 4px;min-height:0}
.vwm button{font:inherit;color:inherit;background:var(--comfy-input-bg,#222);border:1px solid var(--border-color,#444);border-radius:6px;padding:2px 8px;cursor:pointer}
.vwm button:hover{border-color:#8ab}
.vwm-bar{display:flex;gap:4px;align-items:center;flex-wrap:wrap}
.vwm-size{margin-left:auto;opacity:.75;font-variant-numeric:tabular-nums}
.vwm-rows{display:grid;grid-template-columns:22px 74px 1fr;gap:1px 6px;align-items:center}
.vwm-st{width:22px;height:20px;padding:0!important;border-radius:5px!important;font-size:11px!important}
.vwm-st[data-s=locked]{background:#2d4a33!important;border-color:#4a7!important}
.vwm-st[data-s=off]{opacity:.55}
.vwm-k{opacity:.7;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.vwm-v{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;cursor:pointer;padding:2px 6px;border-radius:5px;border:1px solid transparent}
.vwm-v:hover{border-color:var(--border-color,#555);background:var(--comfy-input-bg,#222)}
.vwm-v[data-s=auto]{font-style:italic;opacity:.8}
.vwm-v[data-s=off]{opacity:.4}
.vwm-v[data-s=locked]{font-weight:600}
.vwm-more summary{cursor:pointer;opacity:.75;padding:2px 0}
.vwm-mgrid{display:grid;grid-template-columns:84px 1fr;gap:4px 6px;align-items:center;padding:4px 0}
.vwm-mgrid label{opacity:.7}
.vwm-mgrid input,.vwm-mgrid select,.vwm-mgrid textarea{font:inherit;color:inherit;background:var(--comfy-input-bg,#222);border:1px solid var(--border-color,#444);border-radius:6px;padding:3px 6px;min-width:0}
.vwm-mgrid textarea{min-height:44px;resize:vertical;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:11px}
.vwm-tabs{display:flex;gap:2px;align-items:center;border-bottom:1px solid var(--border-color,#444)}
.vwm-tab{border:0!important;border-radius:6px 6px 0 0!important;background:transparent!important;opacity:.65}
.vwm-tab[aria-selected=true]{opacity:1;background:var(--comfy-input-bg,#222)!important}
.vwm-tab.warn{color:#e9b44c}
.vwm-copy{margin-left:auto}
.vwm-out{flex:1 1 auto;min-height:180px;overflow:auto;white-space:pre-wrap;word-break:break-word;margin:0;padding:6px 8px;border-radius:6px;
  background:var(--comfy-input-bg,#1b1b1b);font:11.5px/1.45 ui-monospace,Menlo,Consolas,monospace;user-select:text}
.vwm-out .h{color:#8ab4f8;font-weight:600}
.vwm-err{color:#f28b82}
.vwm-pop{position:fixed;z-index:10000;width:320px;max-height:360px;display:flex;flex-direction:column;background:#1e1f22;color:#ddd;
  border:1px solid #555;border-radius:10px;box-shadow:0 10px 30px #0008;font:12.5px/1.35 system-ui,sans-serif;overflow:hidden}
.vwm-pop input{margin:8px;padding:6px 8px;border-radius:6px;border:1px solid #555;background:#111;color:#eee;font:inherit;outline:none}
.vwm-pop ul{list-style:none;margin:0;padding:0 4px 6px;overflow:auto}
.vwm-pop li{padding:4px 8px;border-radius:6px;cursor:pointer;display:flex;gap:8px;align-items:baseline}
.vwm-pop li[aria-selected=true],.vwm-pop li:hover{background:#2c3e50}
.vwm-pop li .d{margin-left:auto;opacity:.6;font-size:11px;white-space:nowrap}
.vwm-pop li.x{opacity:.45}
.vwm-pop .tip{padding:2px 12px 8px;opacity:.6;font-size:11px}
.vwms{font:12px/1.35 system-ui,sans-serif;color:var(--input-text,#ddd);display:flex;flex-direction:column;gap:6px;height:100%;box-sizing:border-box;padding:2px 2px 4px;min-height:0}
.vwms input,.vwms select{font:inherit;color:inherit;background:var(--comfy-input-bg,#222);border:1px solid var(--border-color,#444);border-radius:6px;padding:3px 6px;min-width:0;box-sizing:border-box}
.vwms button{font:inherit;color:inherit;background:var(--comfy-input-bg,#222);border:1px solid var(--border-color,#444);border-radius:6px;padding:2px 8px;cursor:pointer}
.vwms-head{display:grid;grid-template-columns:auto 1fr 1fr;gap:4px 6px;align-items:center}
.vwms-tag{font-weight:700;color:#8ab4f8;padding:0 2px}
.vwms-who{cursor:pointer;padding:3px 6px;border-radius:6px;border:1px solid var(--border-color,#444);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.vwms-who[data-auto=true]{font-style:italic;opacity:.8}
.vwms-grid{display:grid;grid-template-columns:62px 1fr;gap:3px 6px;align-items:center}
.vwms-grid label{opacity:.7}
.vwms-grid.three{grid-template-columns:62px 1fr 1fr}
.vwms-look{display:grid;grid-template-columns:62px 1fr 22px;gap:3px 6px;align-items:center}
.vwms-look label{opacity:.7}
.vwms-look input[data-k=kept]::placeholder{color:#7fb98a;opacity:.9}
.vwms-look input[data-k=changed]{border-color:#e9b44c}
.vwms-x{width:22px;height:22px;padding:0!important;opacity:.7}
.vwms-x[hidden]{display:block!important;visibility:hidden}
.vwms-sec{opacity:.6;font-size:11px;margin-top:2px;display:flex;gap:6px;align-items:baseline}
.vwms-badge{font-size:10.5px;padding:1px 6px;border-radius:9px;background:#2d4a33;border:1px solid #4a7}
.vwms-badge.partial{background:#4a3d22;border-color:#e9b44c}
.vwms-badge:empty{display:none}
.vwms-out{flex:1 1 auto;min-height:70px;overflow:auto;white-space:pre-wrap;word-break:break-word;margin:0;padding:6px 8px;border-radius:6px;
  background:var(--comfy-input-bg,#1b1b1b);font:11.5px/1.45 ui-monospace,Menlo,Consolas,monospace;user-select:text}
.vwms-out .n{color:#e9b44c}
`;
const MORE = ["move_speed", "move_amount", "sections", "weights", "ban"]; // folded into the panel's More
const MORE_TIP = {
  move_speed: "Camera move speed", move_amount: "Camera move amount",
  sections: "+soundscape: A door creaks.   =music: A lone cello.   (description, soundscape, music; in ref2va also definitions, summary, retention)",
  weights: "neon=3, fog=0.5  (options with these words are picked more or less often)",
  ban: "rain, crowd  (options with these words are never picked)",
};
const ICON = { auto: "✦", locked: "🔒", off: "⦸" };
const TIP = { auto: "auto: the web fills it", locked: "locked: your pick always wins", off: "off: nothing is written" };

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

function noSerialize(w) {
  // workflow files skip widget.serialize === false; queued prompts skip widget.options.serialize === false
  w.serialize = false;
  w.options = w.options || {};
  w.options.serialize = false;
}

function hide(w) {
  w.hidden = true; // frontend 1.x
  w.computeSize = () => [0, -4]; // older litegraph
  if (w.element) w.element.style.display = "none";
}

const W = (node, name) => node.widgets?.find((w) => w.name === name);

function setW(node, name, value) {
  const w = W(node, name);
  if (!w || w.value === value) return;
  w.value = value;
  w.callback?.(value);
  node.graph?.setDirtyCanvas?.(true, true);
}

function stateOf(node, f) {
  const text = W(node, f + "_text")?.value?.trim();
  const v = W(node, f)?.value;
  if (text) return ["locked", text];
  if (v === OFF) return ["off", ""];
  if (v === AUTO || v == null) return ["auto", ""];
  return ["locked", v];
}

function lockedPicks(node, graph) {
  const p = {};
  for (const f of graph.order) {
    const [s, v] = stateOf(node, f);
    if (s === "locked") p[f] = v;
  }
  return p;
}

function chain(node, input) {
  // the Subject or Reference nodes chained into `input`, first in the chain first
  const out = [];
  let n = node, guard = 0;
  while (n && guard++ < 20) {
    const i = n.inputs?.findIndex((x) => x.name === input);
    const up = i >= 0 ? n.getInputNode?.(i) : null;
    if (!up) break;
    if (up.mode !== 4) out.unshift(Object.fromEntries((up.widgets || []).filter((w) => w.name).map((w) => [w.name, w.value])));
    n = up;
  }
  return out;
}

function payload(node) {
  const prompt = {};
  for (const w of node.widgets || []) if (w.name && w.serialize !== false && typeof w.value !== "object") prompt[w.name] = w.value;
  return { prompt, subjects: chain(node, "subjects"), refs: chain(node, "refs") };
}

// ---------- the picker ----------
let openPop = null;
function closePop() {
  openPop?.remove();
  openPop = null;
}

function listPicker({ anchor, placeholder, items, own = true, onPick }) {
  // items: [{t, d, x}] (x: greyed); onPick(item) or onPick(null, words) for your own words
  closePop();
  const pop = el("div", "vwm-pop");
  const input = el("input");
  input.placeholder = placeholder;
  const list = el("ul");
  const tip = el("div", "tip", own ? "Enter picks · your own words lock it · Esc closes" : "Enter picks · Esc closes");
  pop.append(input, list, tip);
  let sel = 0, shown = items;
  const choose = (it) => {
    const words = input.value.trim();
    closePop();
    if (it) onPick(it);
    else if (own && words) onPick(null, words);
  };
  const paint = () => {
    const q = input.value.trim().toLowerCase();
    shown = q ? items.filter((it) => it.t.toLowerCase().includes(q)) : items;
    sel = Math.min(sel, Math.max(0, shown.length - 1));
    list.replaceChildren(...shown.map((it, i) => {
      const li = el("li", it.x ? "x" : "");
      li.setAttribute("aria-selected", i === sel);
      li.append(el("span", "", it.t), el("span", "d", it.d || ""));
      li.title = it.d || "";
      li.addEventListener("mousedown", (e) => (e.preventDefault(), choose(it)));
      return li;
    }));
    if (own && q && !shown.some((it) => it.t.toLowerCase() === q)) {
      const li = el("li");
      li.setAttribute("aria-selected", shown.length === 0);
      li.append(el("span", "", `Use “${input.value.trim()}”`), el("span", "d", "your own words"));
      li.addEventListener("mousedown", (e) => (e.preventDefault(), choose(null)));
      list.append(li);
    }
  };
  input.addEventListener("input", () => ((sel = 0), paint()));
  input.addEventListener("keydown", (e) => {
    e.stopPropagation(); // keep ComfyUI's shortcuts out of the search box
    if (e.key === "Escape") closePop();
    else if (e.key === "ArrowDown") (sel = Math.min(sel + 1, shown.length - 1)), paint();
    else if (e.key === "ArrowUp") (sel = Math.max(sel - 1, 0)), paint();
    else if (e.key === "Enter") choose(shown.length ? shown[sel] : null);
  });
  input.addEventListener("blur", () => setTimeout(closePop, 120));
  const r = anchor.getBoundingClientRect();
  pop.style.left = Math.min(r.left, innerWidth - 330) + "px";
  pop.style.top = (r.bottom + 370 < innerHeight ? r.bottom + 4 : Math.max(8, r.top - 364)) + "px";
  document.body.append(pop);
  openPop = pop;
  paint();
  input.focus();
}

function picker(node, graph, f, anchor) {
  // rank against the whole take as it stands: what the web filled, and what you locked
  const st = NOTES.get(node);
  const others = { ...(st?.res?.values || {}), ...lockedPicks(node, graph) };
  delete others[f];
  const { fitting, hidden } = rank(graph, f, others);
  listPicker({
    anchor,
    placeholder: `Search ${graph.labels[f] || f}, or type your own words`,
    items: [
      { t: AUTO, d: "the web fills it" },
      { t: OFF, d: "write nothing" },
      ...fitting.map(([t, s]) => ({ t, d: s > 0 ? "●".repeat(Math.min(3, Math.ceil(s))) + " fits" : "" })),
      ...hidden.map(([t, why]) => ({ t, d: "clashes: " + why, x: true })),
    ],
    onPick: (it, words) => {
      if (it) setW(node, f + "_text", ""), setW(node, f, it.t);
      else setW(node, f, AUTO), setW(node, f + "_text", words);
      schedule(node, 0);
    },
  });
}

// ---------- the panel ----------
function render(node) {
  const st = NOTES.get(node);
  if (!st?.graph) return;
  const { graph, res, tab, root } = st;
  const bar = el("div", "vwm-bar");
  const take = el("button", "", "🎲 New take");
  take.title = "Next seed: every auto field picks again; locked fields stay";
  take.onclick = () => setW(node, "seed", (Number(W(node, "seed")?.value) || 0) + 1) || schedule(node, 0);
  const lock = el("button", "", "🔒 Keep this take");
  lock.title = "Lock every auto field to what it shows now";
  lock.onclick = () => {
    // only values that are options of the list: a subject named by a Subject node stays with that node
    const isOption = (f, v) => (graph.lists[f] || []).some((o) => o.t === v);
    for (const f of graph.order) if (stateOf(node, f)[0] === "auto" && isOption(f, res?.values?.[f])) setW(node, f, res.values[f]);
    schedule(node, 0);
  };
  const free = el("button", "", "✦ Free all");
  free.title = "Every field back to auto (your own words are cleared)";
  free.onclick = () => {
    for (const f of graph.order) setW(node, f + "_text", ""), setW(node, f, AUTO);
    schedule(node, 0);
  };
  const size = el("span", "vwm-size", res ? `${res.width}×${res.height} · ${res.frames} f` : "");
  bar.append(take, lock, free, size);

  const rows = el("div", "vwm-rows");
  for (const f of graph.order) {
    const [s, v] = stateOf(node, f);
    const shown = s === "auto" ? (res ? res.values?.[f] || "— " + (res.why_of?.[f] || "empty") : "…") : s === "off" ? "off" : v;
    const b = el("button", "vwm-st", ICON[s]);
    b.dataset.s = s;
    b.title = TIP[s] + " (click to change)";
    b.onclick = () => {
      if (s === "auto") (graph.lists[f] || []).some((o) => o.t === res?.values?.[f]) ? setW(node, f, res.values[f]) : picker(node, graph, f, b);
      else if (s === "locked") setW(node, f + "_text", ""), setW(node, f, OFF);
      else setW(node, f, AUTO);
      schedule(node, 0);
    };
    const k = el("span", "vwm-k", graph.labels[f] || f);
    const val = el("span", "vwm-v", shown);
    val.dataset.s = s;
    val.title = (s === "auto" ? `auto: ${res?.why_of?.[f] || ""}` : TIP[s]) + "\nClick to choose";
    val.onclick = () => picker(node, graph, f, val);
    rows.append(b, k, val);
  }

  const more = el("details", "vwm-more");
  more.open = !!st.moreOpen;
  more.ontoggle = () => {
    if (st.moreOpen === more.open) return;
    st.moreOpen = more.open;
    const h = (grid.getBoundingClientRect().height / (app.canvas?.ds?.scale || 1) || 150) + 8;
    st.extra = more.open ? h : 0; // the panel asks for this much more room (getMinHeight), so the preview keeps its own
    node.setSize([node.size[0], node.size[1] + (more.open ? h : -h)]);
    node.graph?.setDirtyCanvas?.(true, true);
  };
  const sum = el("summary", "", "More: camera speed, add to a section, weights, ban");
  const grid = el("div", "vwm-mgrid");
  for (const name of MORE) {
    const w = W(node, name);
    if (!w) continue;
    let input;
    if (Array.isArray(w.options?.values)) {
      input = el("select");
      for (const v of w.options.values) input.append(new Option(v, v, false, v === w.value));
      input.onchange = () => setW(node, name, input.value);
    } else {
      input = el(name === "sections" ? "textarea" : "input");
      input.value = w.value ?? "";
      input.placeholder = MORE_TIP[name];
      input.oninput = () => (w.value = input.value, schedule(node, 400));
      input.onchange = () => setW(node, name, input.value);
      input.addEventListener("keydown", (e) => e.stopPropagation());
    }
    input.title = MORE_TIP[name];
    grid.append(el("label", "", name.replace("_", " ")), input);
  }
  more.append(sum, grid);

  const tabs = el("div", "vwm-tabs");
  const n = res?.notes?.length || 0;
  for (const [id, label] of [["prompt", "Prompt"], ["why", "Why"], ["warn", n ? `⚠ ${n}` : "✓ checks"]]) {
    const t = el("button", "vwm-tab" + (id === "warn" && n ? " warn" : ""), label);
    t.setAttribute("aria-selected", tab === id);
    t.onclick = () => ((st.tab = id), render(node));
    tabs.append(t);
  }
  const copy = el("button", "vwm-copy", "Copy");
  copy.title = "Copy the prompt";
  copy.onclick = () => navigator.clipboard?.writeText(res?.prompt || "").then(() => (copy.textContent = "Copied"));
  tabs.append(copy);

  const out = el("pre", "vwm-out");
  if (st.error) out.append(el("span", "vwm-err", st.error));
  else if (!res) out.textContent = "…";
  else if (tab === "why") out.textContent = res.why;
  else if (tab === "warn") out.textContent = n ? res.notes.map((x) => "• " + x).join("\n\n") : "No problems found.";
  else
    for (const line of res.prompt.split("\n")) {
      const m = line.match(/^([a-z_]+):(.*)$/);
      if (m) out.append(el("span", "h", m[1] + ":"), document.createTextNode(m[2] + "\n"));
      else out.append(document.createTextNode(line + "\n"));
    }
  if (root.contains(document.activeElement) && document.activeElement.closest(".vwm-more")) {
    // typing in More: leave the panel as it is, so the caret stays; only the preview below changes
    root.querySelector(".vwm-out")?.replaceWith(out);
    root.querySelector(".vwm-tabs")?.replaceWith(tabs);
    return;
  }
  root.replaceChildren(bar, rows, more, tabs, out);
}

async function refresh(node) {
  const st = NOTES.get(node);
  if (!st) return;
  const body = JSON.stringify(payload(node));
  st.sig = body;
  try {
    const r = await api.fetchApi("/vwm/preview", { method: "POST", headers: { "Content-Type": "application/json" }, body });
    const data = await r.json();
    if (st.sig !== body) return; // a newer edit is on its way
    st.error = r.ok ? "" : data.error || `preview failed (${r.status})`;
    if (r.ok) st.res = data;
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
  if (!document.getElementById("vwm-css")) {
    const s = el("style");
    s.id = "vwm-css";
    s.textContent = CSS;
    document.head.append(s);
  }
  for (const name of MORE) {
    const w = W(node, name);
    if (w) hide(w);
  }
  for (const f of graph.order) for (const name of [f, f + "_text"]) {
    const w = W(node, name);
    if (w) hide(w);
  }
  const root = el("div", "vwm");
  root.addEventListener("pointerdown", (e) => e.stopPropagation()); // clicks in the panel are not canvas drags
  root.addEventListener("wheel", (e) => e.target.closest(".vwm-out") && e.stopPropagation(), { passive: true });
  const st = { graph, root, tab: "prompt", res: null, error: "", sig: "" };
  NOTES.set(node, st);
  const panel = node.addDOMWidget("vwm_panel", "vwm_panel", root, { serialize: false, getMinHeight: () => 680 + (st.extra || 0) });
  noSerialize(panel);
  for (const w of node.widgets || []) {
    if (w === panel) continue;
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
  }, 1000);
  const removed = node.onRemoved;
  node.onRemoved = function () {
    clearInterval(st.tick);
    closePop();
    return removed?.apply(this, arguments);
  };
  node.setSize([Math.max(node.size?.[0] ?? 0, 440), Math.max(node.computeSize?.()[1] ?? 0, 900)]);
  render(node);
  schedule(node, 0);
}

// ---------- the Subject panel ----------
// One subject on a card: who (picker), name, where; what keeps their look (a picture or video, and how firmly); and
// eight look parts. With a reference leading, an empty part is kept from it and words write a change; without one,
// the words describe them. The line at the bottom is what the prompt will say about them, live.
const LOOK = {
  body: "tall, slight", outfit: "a yellow raincoat", hair: "short grey hair", face: "a freckled face",
  marks: "a scar over one eye", colours: "deep blues", props: "a paper lantern", voice: "a low, calm voice",
};
const ATTRS = Object.keys(LOOK);
const SUB_TIP = {
  source: "The picture or video that shows them (as the MiniMax H3 Reference to Video node numbers its inputs)",
  retention: "How firmly the reference is kept: fully or partially preserved leads the look; attribute transfer and weak reference only borrow",
  where_in_ref: "Where they are in the reference, when it shows more than one",
  on_change: "fully_preserved with a change: write it as partially_preserved, drop the change, or write both (untested on H3)",
  position: "Where they stand in this clip's frame",
  name: "A short name used after the first mention (optional)",
};

function subjectSetup(node, graph) {
  if (NOTES.has(node)) return;
  if (!document.getElementById("vwm-css")) {
    const css = el("style");
    css.id = "vwm-css";
    css.textContent = CSS;
    document.head.append(css);
  }
  for (const w of node.widgets || []) if (w.name) hide(w);
  const root = el("div", "vwms");
  root.addEventListener("pointerdown", (e) => e.stopPropagation());
  const st = { graph, root, res: null, sig: "", ui: {} };
  NOTES.set(node, st);
  const ui = st.ui;
  const keep = (input) => input.addEventListener("keydown", (e) => e.stopPropagation());
  const select = (name) => {
    const w = W(node, name);
    const sel = el("select");
    for (const v of w?.options?.values || []) sel.append(new Option(v, v));
    sel.value = w?.value;
    sel.title = SUB_TIP[name] || "";
    sel.onchange = () => (setW(node, name, sel.value), subjectSchedule(node, 0));
    ui[name] = sel;
    return sel;
  };
  const text = (name, placeholder) => {
    const w = W(node, name);
    const input = el("input");
    input.value = w?.value ?? "";
    input.placeholder = placeholder;
    input.title = SUB_TIP[name] || "";
    input.oninput = () => (w && (w.value = input.value), subjectSchedule(node, 300));
    input.onchange = () => setW(node, name, input.value);
    keep(input);
    ui[name] = input;
    return input;
  };

  // who
  const head = el("div", "vwms-head");
  ui.tag = el("span", "vwms-tag", "S1");
  ui.tag.title = "Its number in the chain: the prompt calls it S1, S2... in beats";
  ui.who = el("span", "vwms-who");
  ui.who.title = "Who: pick from the web, or type your own words";
  ui.who.onclick = () =>
    listPicker({
      anchor: ui.who,
      placeholder: "Who? Search, or type your own words",
      items: [{ t: AUTO, d: "the web picks on the H3 Prompt node" }, ...(graph.lists.subject || []).map((o) => ({ t: o.t }))],
      onPick: (it, words) => {
        if (it) setW(node, "noun_text", ""), setW(node, "noun", it.t);
        else setW(node, "noun", AUTO), setW(node, "noun_text", words);
        subjectSchedule(node, 0);
      },
    });
  head.append(ui.tag, ui.who, text("name", "short name (optional)"));
  const pos = el("div", "vwms-grid");
  pos.append(el("label", "", "stands"), select("position"));

  // kept from
  const ref = el("div", "vwms-grid three");
  ref.append(el("label", "", "kept from"), select("source"), select("retention"));
  ui.whereRow = [el("label", "", "in it"), select("where_in_ref")];
  ui.whereRow[1].style.gridColumn = "span 2";
  ui.changeRow = [el("label", "", "on change"), select("on_change")];
  ui.changeRow[1].style.gridColumn = "span 2";
  ref.append(...ui.whereRow, ...ui.changeRow);

  // look
  ui.lookHead = el("div", "vwms-sec");
  ui.lookTitle = el("span", "", "look");
  ui.badge = el("span", "vwms-badge");
  ui.lookHead.append(ui.lookTitle, ui.badge);
  const look = el("div", "vwms-look");
  ui.x = {};
  for (const a of ATTRS) {
    const input = text(a, LOOK[a]);
    const x = el("button", "vwms-x", "✕");
    x.title = "Clear it (with a reference leading: keep it as the reference shows it)";
    x.onclick = () => ((input.value = ""), setW(node, a, ""), subjectSchedule(node, 0));
    ui.x[a] = x;
    look.append(el("label", "", a), input, x);
  }

  ui.out = el("pre", "vwms-out");
  const outHead = el("div", "vwms-sec", "written as");
  root.append(head, pos, el("div", "vwms-sec", "reference"), ref, ui.lookHead, look, outHead, ui.out);

  const panel = node.addDOMWidget("vwm_subject", "vwm_subject", root, { serialize: false, getMinHeight: () => 600 });
  noSerialize(panel);
  for (const w of node.widgets || []) {
    if (w === panel) continue;
    const cb = w.callback;
    w.callback = function (...a) {
      const r = cb?.apply(this, a);
      subjectSchedule(node);
      return r;
    };
  }
  st.tick = setInterval(() => {
    if (document.hidden || !node.graph) return;
    if (JSON.stringify(subjectPayload(node)) !== st.sig) subjectSchedule(node, 0);
  }, 1000);
  const removed = node.onRemoved;
  node.onRemoved = function () {
    clearInterval(st.tick);
    closePop();
    return removed?.apply(this, arguments);
  };
  node.setSize([Math.max(node.size?.[0] ?? 0, 360), Math.max(node.computeSize?.()[1] ?? 0, 660)]);
  subjectPaint(node);
  subjectSchedule(node, 0);
}

function subjectPayload(node) {
  const subject = {};
  for (const w of node.widgets || []) if (w.name && w.serialize !== false && typeof w.value !== "object") subject[w.name] = w.value;
  return { subject, n: chain(node, "subjects").length + 1 };
}

function subjectPaint(node) {
  // update the card in place, so typing keeps its caret
  const st = NOTES.get(node);
  if (!st) return;
  const { ui, res } = st;
  const v = (name) => W(node, name)?.value ?? "";
  const n = chain(node, "subjects").length + 1;
  ui.tag.textContent = "S" + n;
  const own = String(v("noun_text")).trim();
  const auto = !own && v("noun") === AUTO;
  ui.who.textContent = own || (auto ? "who? the web picks" : v("noun"));
  ui.who.dataset.auto = auto;
  for (const name of ["name", ...ATTRS]) if (document.activeElement !== ui[name]) ui[name].value = v(name);
  for (const name of ["position", "source", "retention", "where_in_ref", "on_change"]) ui[name].value = v(name);
  const src = v("source"), hasSrc = src && src !== "(none)";
  const leads = res ? res.leads : hasSrc && /^(Picture|Video)/.test(src) && /^(fully|partially)_preserved$/.test(v("retention"));
  ui.retention.disabled = ui.where_in_ref.disabled = !hasSrc;
  for (const e of ui.whereRow) e.style.display = hasSrc ? "" : "none";
  const changed = ATTRS.filter((a) => String(v(a)).trim());
  const showChange = leads && v("retention") === "fully_preserved" && changed.length > 0;
  for (const e of ui.changeRow) e.style.display = showChange ? "" : "none";
  ui.lookTitle.textContent = leads ? `look · empty parts are kept from ${src}; words write a change` : "look · in words";
  for (const a of ATTRS) {
    const input = ui[a], has = String(v(a)).trim() !== "";
    input.dataset.k = leads ? (has ? "changed" : "kept") : "";
    input.placeholder = leads ? "kept" : LOOK[a];
    ui.x[a].hidden = !has;
  }
  ui.badge.textContent = res?.marker || "";
  ui.badge.className = "vwms-badge" + (res?.marker && res.marker !== v("retention") ? " partial" : "");
  ui.badge.title = res?.marker && res.marker !== v("retention") ? "Written with this marker, because of the change" : "The retention marker written";
  ui.out.replaceChildren();
  if (st.error) ui.out.append(el("span", "vwm-err", st.error));
  else if (!res) ui.out.textContent = "…";
  else {
    ui.out.append(document.createTextNode("ref2va: " + res.ref2va + "\n"));
    if (res.retention) ui.out.append(document.createTextNode(res.retention + "\n"));
    ui.out.append(document.createTextNode("t2va:   " + res.t2va + "\n"));
    for (const note of res.notes || []) ui.out.append(el("span", "n", "• " + note + "\n"));
  }
  node.graph?.setDirtyCanvas?.(true, false);
}

async function subjectRefresh(node) {
  const st = NOTES.get(node);
  if (!st) return;
  const body = JSON.stringify(subjectPayload(node));
  st.sig = body;
  try {
    const r = await api.fetchApi("/vwm/subject", { method: "POST", headers: { "Content-Type": "application/json" }, body });
    const data = await r.json();
    if (st.sig !== body) return;
    st.error = r.ok ? "" : data.error || `preview failed (${r.status})`;
    if (r.ok) st.res = data;
  } catch (e) {
    st.error = "No live preview: " + e.message;
  }
  subjectPaint(node);
}

function subjectSchedule(node, ms = 250) {
  const st = NOTES.get(node);
  if (!st) return;
  clearTimeout(st.t);
  st.t = setTimeout(() => subjectRefresh(node), ms);
}

app.registerExtension({
  name: "visual-word-magic.panel",
  async nodeCreated(node) {
    if (node.comfyClass === "VWMPrompt") setup(node, await graphP);
    else if (node.comfyClass === "VWMSubject") subjectSetup(node, await graphP);
  },
});
