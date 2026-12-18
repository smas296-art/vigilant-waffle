// What the node cards and the app share: small DOM helpers, widget access, the chain of Subject and Reference nodes,
// the search picker, and the Subject card (used on the H3 Subject node and inside the app).
import { api } from "../../scripts/api.js";

export const AUTO = "(auto)", OFF = "(off)";

const CSS = `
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

export function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

export function css(id, text) {
  if (document.getElementById(id)) return;
  const s = el("style");
  s.id = id;
  s.textContent = text;
  document.head.append(s);
}

export function noSerialize(w) {
  // workflow files skip widget.serialize === false; queued prompts skip widget.options.serialize === false
  w.serialize = false;
  w.options = w.options || {};
  w.options.serialize = false;
}

export function hide(w) {
  w.hidden = true; // frontend 1.x
  w.computeSize = () => [0, -4]; // older litegraph
  if (w.element) w.element.style.display = "none";
}

export const W = (node, name) => node.widgets?.find((w) => w.name === name);

export function setW(node, name, value) {
  const w = W(node, name);
  if (!w || w.value === value) return;
  w.value = value;
  w.callback?.(value);
  node.graph?.setDirtyCanvas?.(true, true);
}

export function valuesOf(node) {
  const out = {};
  for (const w of node.widgets || []) if (w.name && w.serialize !== false && typeof w.value !== "object") out[w.name] = w.value;
  return out;
}

export function chainNodes(node, input) {
  // the Subject or Reference nodes chained into `input`, first in the chain first; bypassed ones are skipped
  const out = [];
  let n = node, guard = 0;
  while (n && guard++ < 20) {
    const i = n.inputs?.findIndex((x) => x.name === input);
    const up = i >= 0 ? n.getInputNode?.(i) : null;
    if (!up) break;
    if (up.mode !== 4) out.unshift(up);
    n = up;
  }
  return out;
}

export async function post(path, body) {
  const r = await api.fetchApi(path, { method: "POST", headers: { "Content-Type": "application/json" }, body });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || `${path} failed (${r.status})`);
  return data;
}

// ---------- the picker ----------
let openPop = null;
export function closePop() {
  openPop?.remove();
  openPop = null;
}
export const popOpen = () => !!openPop;

export function listPicker({ anchor, placeholder, items, own = true, onPick }) {
  // items: [{t, d, x}] (x: greyed); onPick(item) or onPick(null, words) for your own words
  css("vwm-ui-css", CSS);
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
  pop.style.left = Math.max(8, Math.min(r.left, innerWidth - 330)) + "px";
  pop.style.top = (r.bottom + 370 < innerHeight ? r.bottom + 4 : Math.max(8, r.top - 364)) + "px";
  document.body.append(pop);
  openPop = pop;
  paint();
  input.focus();
}

// ---------- the Subject card ----------
// One subject: who (picker), name, where; what keeps their look (a picture or video, and how firmly); and eight look
// parts. With a reference leading, an empty part is kept from it and words write a change; without one, the words
// describe them. The line at the bottom is what the prompt will say about them, live.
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


export function subjectCard(node, graph) {
  // -> {root, sync(), destroy()}: a card bound to this Subject node's widgets. sync() repaints it and asks for its line
  // again when anything it shows has changed (here, on the node's other card, or up the chain).
  css("vwm-ui-css", CSS);
  const root = el("div", "vwms");
  root.addEventListener("pointerdown", (e) => e.stopPropagation());
  const st = { res: null, sig: "", error: "", t: 0 };
  const ui = {};
  const number = () => chainNodes(node, "subjects").length + 1;
  const payload = () => JSON.stringify({ subject: valuesOf(node), n: number() });
  const schedule = (ms = 250) => {
    clearTimeout(st.t);
    st.t = setTimeout(refresh, ms);
  };
  const select = (name) => {
    const w = W(node, name);
    const sel = el("select");
    for (const v of w?.options?.values || []) sel.append(new Option(v, v));
    sel.value = w?.value;
    sel.title = SUB_TIP[name] || "";
    sel.onchange = () => (setW(node, name, sel.value), schedule(0));
    ui[name] = sel;
    return sel;
  };
  const text = (name, placeholder) => {
    const w = W(node, name);
    const input = el("input");
    input.value = w?.value ?? "";
    input.placeholder = placeholder;
    input.title = SUB_TIP[name] || "";
    input.oninput = () => (w && (w.value = input.value), schedule(300));
    input.onchange = () => setW(node, name, input.value);
    input.addEventListener("keydown", (e) => e.stopPropagation());
    ui[name] = input;
    return input;
  };

  const head = el("div", "vwms-head");
  ui.tag = el("span", "vwms-tag", "S1");
  ui.tag.title = "Its number in the chain: beats call it S1, S2...";
  ui.who = el("span", "vwms-who");
  ui.who.title = "Who: pick from the web, or type your own words";
  ui.who.onclick = () =>
    listPicker({
      anchor: ui.who,
      placeholder: "Who? Search, or type your own words",
      items: [{ t: AUTO, d: "the web picks; kept from a picture: whoever it shows" }, ...(graph.lists.subject || []).map((o) => ({ t: o.t }))],
      onPick: (it, words) => {
        if (it) setW(node, "noun_text", ""), setW(node, "noun", it.t);
        else setW(node, "noun", AUTO), setW(node, "noun_text", words);
        schedule(0);
      },
    });
  head.append(ui.tag, ui.who, text("name", "short name (optional)"));
  const pos = el("div", "vwms-grid");
  pos.append(el("label", "", "stands"), select("position"));
  const ref = el("div", "vwms-grid three");
  ref.append(el("label", "", "kept from"), select("source"), select("retention"));
  ui.whereRow = [el("label", "", "in it"), select("where_in_ref")];
  ui.whereRow[1].style.gridColumn = "span 2";
  ui.changeRow = [el("label", "", "on change"), select("on_change")];
  ui.changeRow[1].style.gridColumn = "span 2";
  ref.append(...ui.whereRow, ...ui.changeRow);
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
    x.onclick = () => ((input.value = ""), setW(node, a, ""), schedule(0));
    ui.x[a] = x;
    look.append(el("label", "", a), input, x);
  }
  ui.out = el("pre", "vwms-out");
  root.append(head, pos, el("div", "vwms-sec", "reference"), ref, ui.lookHead, look, el("div", "vwms-sec", "written as"), ui.out);

  function paint() {
    // update the card in place, so typing keeps its caret
    const { res } = st;
    const v = (name) => W(node, name)?.value ?? "";
    ui.tag.textContent = "S" + number();
    const own = String(v("noun_text")).trim();
    const auto = !own && v("noun") === AUTO;
    ui.who.dataset.auto = auto;
    for (const name of ["name", ...ATTRS]) if (document.activeElement !== ui[name]) ui[name].value = v(name);
    for (const name of ["position", "source", "retention", "where_in_ref", "on_change"]) ui[name].value = v(name);
    const src = v("source"), hasSrc = src && src !== "(none)";
    const leads = res ? res.leads : hasSrc && /^(Picture|Video)/.test(src) && /^(fully|partially)_preserved$/.test(v("retention"));
    ui.who.textContent = own || (auto ? (leads ? `whoever ${src} shows` : "who? the web picks") : v("noun"));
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

  async function refresh() {
    const body = payload();
    st.sig = body;
    try {
      const data = await post("/vwm/subject", body);
      if (st.sig !== body) return;
      st.error = "";
      st.res = data;
    } catch (e) {
      st.error = "No live preview: " + e.message;
    }
    paint();
  }

  paint();
  schedule(0);
  return {
    root,
    node,
    sync: () => (payload() !== st.sig ? schedule(0) : paint()),
    destroy: () => clearTimeout(st.t),
  };
}
