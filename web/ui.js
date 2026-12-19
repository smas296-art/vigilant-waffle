// What the node cards and the app share: small DOM helpers, widget access, the chain of Subject and Reference nodes,
// the search picker, and the Subject card (used on the H3 Subject node and inside the app).
import { api } from "../../scripts/api.js";

export const AUTO = "(auto)", OFF = "(off)";

// The look, shared by the node cards, the pickers and the app. Two voices: what the web picked (amber) and what you
// locked (blue). Words that end up in the prompt are set in the serif; controls in the system sans; times and the
// prompt itself in the mono.
const CSS = `
:root{--vw-bg:#14161a;--vw-panel:#1b1e24;--vw-raise:#252932;--vw-line:#323743;--vw-ink:#ebe7dd;--vw-mute:#a6abb6;--vw-faint:#838a96;
  --vw-web:#f2b866;--vw-mine:#86cfde;--vw-warn:#f0926e;--vw-ok:#93cb9d;--vw-on:#1d1606;--vw-stage:#0b0c0f;--vw-scrim:rgba(11,12,15,.74);--vw-shadow:0 18px 50px rgba(0,0,0,.55);
  --vw-sans:ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",sans-serif;
  --vw-serif:"Iowan Old Style","Palatino Linotype",Palatino,"Book Antiqua","URW Palladio L",Georgia,serif;
  --vw-mono:ui-monospace,"SF Mono","Cascadia Mono",Menlo,Consolas,"Liberation Mono",monospace}
:root[data-vwm-theme=light]{--vw-bg:#f1efe9;--vw-panel:#faf9f5;--vw-raise:#fff;--vw-line:#d9d5cb;--vw-ink:#1e2024;--vw-mute:#585e69;--vw-faint:#757b86;
  --vw-web:#9c5d0b;--vw-mine:#0f6f85;--vw-warn:#b4472a;--vw-ok:#2f7d44;--vw-on:#fff;--vw-stage:#23262d;--vw-scrim:rgba(250,249,245,.84);--vw-shadow:0 18px 50px rgba(40,35,20,.2)}
/* the storyboard plate (board.js): one set of layer colours for each sky, the same in both themes because it is a picture */
.vw-plate{--p-sky:#efd3a6;--p-sun:#fff2cb;--p1:#db9a70;--p2:#b5654e;--p3:#77424a;--p4:#382d3b;--p5:#191a23;--p-fig:#171820;--p-shade:#48323a;--p-rim:#ed9c61;--p-lit:#f6d08a;--p-air:#fff6e6}
.vw-plate[data-sky=day]{--p-sky:#cfe2ea;--p-sun:#fffbe8;--p1:#a8c4c6;--p2:#84a79f;--p3:#5f8479;--p4:#41625a;--p5:#2a423e;--p-fig:#182226;--p-shade:#34494b;--p-rim:#f1e3b4;--p-lit:#33504c;--p-air:#f4fafc}
.vw-plate[data-sky=dawn]{--p-sky:#f2d8d4;--p-sun:#fff3e4;--p1:#d8adb6;--p2:#b189a0;--p3:#85688a;--p4:#56486a;--p5:#2f2a44;--p-fig:#1e1a2b;--p-shade:#463b56;--p-rim:#f6c3a6;--p-lit:#f3c98f;--p-air:#fff4f0}
.vw-plate[data-sky=night]{--p-sky:#1b2440;--p-sun:#e6ebf6;--p1:#2b3659;--p2:#242d4b;--p3:#1c233c;--p4:#151b2f;--p5:#0d1120;--p-fig:#06080f;--p-shade:#1a2138;--p-rim:#8ea2d5;--p-lit:#f3c66c;--p-air:#c9d4ee}
.vw-plate .sky{fill:var(--p-sky)}.vw-plate .sun{fill:var(--p-sun)}.vw-plate .glint{opacity:.55}.vw-plate .lit{fill:var(--p-lit)}
.vw-plate .p1{fill:var(--p1)}.vw-plate .p2{fill:var(--p2)}.vw-plate .p3{fill:var(--p3)}.vw-plate .p4{fill:var(--p4)}.vw-plate .p5{fill:var(--p5)}
svg.vw-plate .figure{fill:var(--p-fig)}svg.vw-plate .figure .shade{fill:var(--p-shade)}svg.vw-plate .figure .rim,svg.vw-plate .figure .cut{fill:var(--p-rim)}
svg.vw-plate .ground{fill:none}svg.vw-plate .near{fill:var(--p-fig)}.vw-plate[data-sky=night] .sun{r:7px}.vw-plate[data-sky=night] .glint{opacity:.25}
.vw-plate .rain path{stroke:var(--p-air);stroke-width:.45;stroke-linecap:round;opacity:.5;fill:none}.vw-plate .snow circle{fill:var(--p-air);opacity:.85}
.vw-plate .fog path{fill:var(--p-air);opacity:.24}
.vw-ico{width:1em;height:1em;flex:none;vertical-align:-.14em;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.vw-btn{font:500 12.5px/1 var(--vw-sans);color:var(--vw-ink);background:var(--vw-raise);border:1px solid var(--vw-line);border-radius:7px;
  padding:7px 11px;cursor:pointer;display:inline-flex;gap:6px;align-items:center;white-space:nowrap;transition:border-color .12s,background .12s}
.vw-btn:hover{border-color:var(--vw-mute)}
.vw-btn:focus-visible,.vw-tok:focus-visible{outline:2px solid var(--vw-mine);outline-offset:2px}
.vw-btn.primary{background:var(--vw-ink);color:var(--vw-bg);border-color:var(--vw-ink);font-weight:600}
.vw-btn.quiet{background:none;border-color:transparent;color:var(--vw-mute)}
.vw-btn.quiet:hover{color:var(--vw-ink);border-color:var(--vw-line)}
.vw-btn.icon{padding:6px}
.vw-btn[disabled]{opacity:.4;cursor:default}
.vwm-err{color:var(--vw-warn)}
.vwm-pop{position:fixed;z-index:10000;width:340px;max-height:400px;display:flex;flex-direction:column;background:var(--vw-raise);color:var(--vw-ink);
  border:1px solid var(--vw-line);border-radius:12px;box-shadow:var(--vw-shadow);font:13px/1.35 var(--vw-sans);overflow:hidden;
  animation:vw-pop .12s ease-out}
@keyframes vw-pop{from{opacity:0;transform:translateY(-4px)}}
.vwm-pop .hd{padding:11px 14px 0;font:600 12px/1 var(--vw-sans);color:var(--vw-mute)}
.vwm-pop .note{padding:6px 14px 0;color:var(--vw-mute);font-size:12px}
.vwm-pop .acts{display:flex;gap:6px;flex-wrap:wrap;padding:10px 12px 0}
.vwm-pop .acts .vw-btn{padding:5px 9px;font-size:12px;background:none}
.vwm-pop input{margin:10px 12px 6px;padding:8px 10px;border-radius:8px;border:1px solid var(--vw-line);background:var(--vw-bg);color:var(--vw-ink);font:inherit;outline:none}
.vwm-pop input:focus{border-color:var(--vw-mine)}
.vwm-pop ul{list-style:none;margin:0;padding:4px 6px 8px;overflow:auto;outline:none}
.vwm-pop li{padding:6px 9px;border-radius:7px;cursor:pointer;display:flex;gap:10px;align-items:baseline}
.vwm-pop li .t{font:15px/1.3 var(--vw-serif)}
.vwm-pop li[aria-selected=true]{background:color-mix(in srgb,var(--vw-mine) 16%,transparent)}
.vwm-pop li:hover{background:color-mix(in srgb,var(--vw-ink) 8%,transparent)}
.vwm-pop li .d{margin-left:auto;color:var(--vw-mute);font-size:11.5px;text-align:right;max-width:55%}
.vwm-pop li .d b{color:var(--vw-ok);font-weight:400;letter-spacing:1px}
.vwm-pop li.x{opacity:.5}
.vwm-pop li.on .t{color:var(--vw-mine)}
.vwm-pop .tip{padding:7px 14px 9px;color:var(--vw-faint);font-size:11px;border-top:1px solid var(--vw-line)}
.vwms{font:12.5px/1.35 var(--vw-sans);color:var(--vw-ink);background:var(--vw-panel);border-radius:9px;display:flex;flex-direction:column;gap:7px;
  height:100%;box-sizing:border-box;padding:11px 12px 12px;min-height:0}
.vwms input,.vwms select{font:inherit;color:inherit;background:var(--vw-bg);border:1px solid var(--vw-line);border-radius:6px;padding:5px 7px;min-width:0;box-sizing:border-box;outline:none}
.vwms input:focus,.vwms select:focus{border-color:var(--vw-mine)}
.vwms-head{display:grid;grid-template-columns:auto 1fr 1fr;gap:6px 8px;align-items:center}
.vwms-tag{font:600 11px/1 var(--vw-mono);color:var(--vw-bg);background:var(--vw-ink);border-radius:4px;padding:4px 5px}
.vwms-who{cursor:pointer;font:16px/1.25 var(--vw-serif);padding:3px 2px;border-bottom:1.5px solid var(--vw-mine);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.vwms-who[data-auto=true]{border-bottom:1.5px dotted var(--vw-web);color:var(--vw-web)}
.vwms-grid{display:grid;grid-template-columns:66px 1fr;gap:5px 8px;align-items:center}
.vwms-grid label,.vwms-look label{color:var(--vw-mute)}
.vwms-grid.three{grid-template-columns:66px 1fr 1fr}
.vwms-look{display:grid;grid-template-columns:66px 1fr 24px;gap:4px 8px;align-items:center}
.vwms-look input[data-k=kept]::placeholder{color:var(--vw-ok);opacity:.9}
.vwms-look input[data-k=changed]{border-color:var(--vw-web)}
.vwms-x{width:24px;height:24px;padding:0;border:0;background:none;color:var(--vw-mute);cursor:pointer;border-radius:5px}
.vwms-x:hover{color:var(--vw-ink);background:var(--vw-raise)}
.vwms-x[hidden]{display:block!important;visibility:hidden}
.vwms-sec{font:600 12px/1 var(--vw-sans);color:var(--vw-mute);margin-top:5px;display:flex;gap:8px;align-items:center}
.vwms-sec small{font:400 11.5px/1.2 var(--vw-sans);letter-spacing:0;text-transform:none;color:var(--vw-faint)}
.vwms-badge{font:500 10.5px/1 var(--vw-mono);letter-spacing:0;text-transform:none;padding:3px 6px;border-radius:4px;color:var(--vw-ok);border:1px solid color-mix(in srgb,var(--vw-ok) 45%,transparent)}
.vwms-badge.partial{color:var(--vw-web);border-color:color-mix(in srgb,var(--vw-web) 45%,transparent)}
.vwms-badge:empty{display:none}
.vwms-out{flex:1 1 auto;min-height:70px;overflow:auto;white-space:pre-wrap;word-break:break-word;margin:0;padding:8px 10px;border-radius:6px;
  background:var(--vw-bg);font:11.5px/1.5 var(--vw-mono);color:var(--vw-mute);user-select:text}
.vwms-out .n{color:var(--vw-web)}
`;

const ICONS = {
  edit: "M4 20h4L19 9l-4-4L4 16v4z M14 6l4 4",
  take: "M4 7h3c4 0 6 10 10 10h3 M17 14l3 3-3 3 M4 17h3c1.4 0 2.6-1 3.6-2.5 M13.4 9.5C14.4 8 15.6 7 17 7h3 M17 4l3 3-3 3",
  lock: "M7 11V8a5 5 0 0110 0v3 M5 11h14v9H5z",
  free: "M7 11V8a5 5 0 019.6-2 M5 11h14v9H5z",
  copy: "M9 9h10v11H9z M5 15V4h10",
  x: "M6 6l12 12 M18 6L6 18",
  plus: "M12 5v14 M5 12h14",
  left: "M15 5l-7 7 7 7",
  right: "M9 5l7 7-7 7",
  up: "M12 19V5 M6 11l6-6 6 6",
  down: "M12 5v14 M6 13l6 6 6-6",
  trash: "M5 7h14 M10 7V4h4v3 M7 7l1 13h8l1-13",
  warn: "M12 4l9 16H3z M12 10v4 M12 17v.4",
  check: "M5 12l5 5 9-10",
  web: "M12 3l2 7 7 2-7 2-2 7-2-7-7-2 7-2z",
  again: "M5 12a7 7 0 107-7H8 M8 2L5 5l3 3",
  text: "M5 6h14 M5 12h14 M5 18h9",
  more: "M9 6l6 6-6 6",
};

export function icon(name) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 24 24");
  s.setAttribute("class", "vw-ico");
  s.setAttribute("aria-hidden", "true");
  const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
  p.setAttribute("d", ICONS[name] || "");
  s.append(p);
  return s;
}

export function button(label, ico, title, onclick, cls = "") {
  const b = el("button", ("vw-btn " + cls).trim());
  b.type = "button";
  if (ico) b.append(icon(ico));
  if (label) b.append(el("span", "", label));
  if (title) b.title = title;
  if (!label && title) b.setAttribute("aria-label", title);
  b.onclick = onclick;
  return b;
}

export function theme() {
  // ComfyUI's light palettes get the light tokens; everything else the dark ones
  css("vwm-ui-css", CSS);
  const c = getComputedStyle(document.body).backgroundColor.match(/[\d.]+/g) || [0, 0, 0];
  const light = (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255 > 0.6 && (c[3] === undefined || Number(c[3]) > 0.5);
  document.documentElement.dataset.vwmTheme = light ? "light" : "dark";
}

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
  openPop?.cleanup?.();
  openPop?.remove();
  openPop = null;
}
export const popOpen = () => !!openPop;

export function listPicker({ anchor, placeholder = "Search", current = "", items, own = true, search = true, title, note, actions, onPick }) {
  // items: [{t, label, d, dots, x (greyed), on (the current one)}]; onPick(item) or onPick(null, words) for your own
  // words. title and note head the list; actions are buttons above it: [{label, icon, title, run}].
  theme();
  closePop();
  const pop = el("div", "vwm-pop");
  pop.setAttribute("role", "dialog");
  const input = el("input");
  input.placeholder = placeholder;
  // Show current text without filtering the list until the first edit.
  if (search && own) input.value = current;
  let filtering = false, navigating = false;
  const list = el("ul");
  list.tabIndex = -1;
  const tip = el("div", "tip", own ? "Enter picks · type your own words to use them · Esc closes" : "Enter picks · Esc closes");
  if (title) pop.append(el("div", "hd", title));
  if (note) pop.append(el("div", "note", note));
  const editable = search && own && current;
  if (actions?.length || editable) {
    const row = el("div", "acts");
    if (editable) row.append(button("Edit wording", null, "Keep the current words and continue typing", () => {
      input.focus();
      input.setSelectionRange(input.value.length, input.value.length);
    }));
    for (const a of actions || []) row.append(button(a.label, a.icon, a.title, () => (closePop(), a.run())));
    pop.append(row);
  }
  if (search) pop.append(input);
  pop.append(list, tip);
  let sel = Math.max(0, items.findIndex((it) => it.on)), shown = items, ownRow = false;
  const choose = (it) => {
    const words = input.value.trim();
    closePop();
    if (it) onPick(it);
    else if (own && words) onPick(null, words);
  };
  const paint = () => {
    const q = filtering ? input.value.trim().toLowerCase() : "";
    shown = q ? items.filter((it) => (it.label || it.t).toLowerCase().includes(q)) : items;
    list.replaceChildren(...shown.map((it, i) => {
      const li = el("li", (it.x ? "x " : "") + (it.on ? "on" : ""));
      li.setAttribute("aria-selected", i === sel);
      li.dataset.t = it.t;
      const d = el("span", "d");
      if (it.dots) d.append(el("b", "", "●".repeat(it.dots)), " ");
      d.append(it.d || "");
      li.append(el("span", "t", it.label || it.t), d);
      li.title = it.d || "";
      li.addEventListener("mousedown", (e) => (e.preventDefault(), choose(it)));
      return li;
    }));
    ownRow = own && !!q && !shown.some((it) => (it.label || it.t).toLowerCase() === q);
    sel = Math.min(sel, Math.max(0, shown.length - 1 + (ownRow ? 1 : 0)));
    if (ownRow) {
      const li = el("li");
      li.setAttribute("aria-selected", sel === shown.length);
      li.append(el("span", "t", `Use “${input.value.trim()}”`), el("span", "d", "your own words"));
      li.addEventListener("mousedown", (e) => (e.preventDefault(), choose(null)));
      list.append(li);
    }
    list.querySelector("[aria-selected=true]")?.scrollIntoView({ block: "nearest" });
  };
  input.addEventListener("input", () => { filtering = true; navigating = false; sel = 0; paint(); });
  pop.addEventListener("keydown", (e) => {
    e.stopPropagation(); // keep ComfyUI's shortcuts out of the list
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      navigating = true;
    }
    if (e.key === "Escape") closePop(), anchor.focus?.();
    else if (e.key === "ArrowDown") e.preventDefault(), (sel = Math.min(sel + 1, shown.length - (ownRow ? 0 : 1))), paint();
    else if (e.key === "ArrowUp") e.preventDefault(), (sel = Math.max(sel - 1, 0)), paint();
    else if (e.key === "Enter" && !e.target.closest(".acts")) {
      e.preventDefault();
      if (!navigating && input.value && !filtering) closePop();
      else choose(shown[sel] || null);
    }
  });
  const away = (e) => !pop.contains(e.target) && e.target !== anchor && closePop();
  document.addEventListener("pointerdown", away, true);
  pop.cleanup = () => document.removeEventListener("pointerdown", away, true);
  document.body.append(pop);
  const r = anchor.getBoundingClientRect(), h = pop.offsetHeight;
  pop.style.left = Math.max(8, Math.min(r.left, innerWidth - 350)) + "px";
  pop.style.top = (r.bottom + 6 + h < innerHeight ? r.bottom + 6 : Math.max(8, r.top - h - 6)) + "px";
  openPop = pop;
  paint();
  (search ? input : list).focus();
  if (input.value) input.select();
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
  hold: "Say in the definition that the build, the posture or both stay exactly as the reference shows them. For unusual bodies and poses, which H3 otherwise pulls toward ordinary ones",
  hold_words: "What the reference shows, in your words, added to the definition. It is written as it stays, and changes nothing",
};


export function subjectCard(node, graph) {
  // -> {root, sync(), destroy()}: a card bound to this Subject node's widgets. sync() repaints it and asks for its line
  // again when anything it shows has changed (here, on the node's other card, or up the chain).
  theme();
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
      anchor: ui.who, current: W(node, "noun_text")?.value || (W(node, "noun")?.value === AUTO ? "" : W(node, "noun")?.value),
      title: "Who",
      placeholder: "Search, or type your own words",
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
  ref.append(el("label", "", "source"), select("source"), select("retention"));
  ui.whereRow = [el("label", "", "in it"), select("where_in_ref")];
  ui.whereRow[1].style.gridColumn = "span 2";
  ui.changeRow = [el("label", "", "on change"), select("on_change")];
  ui.changeRow[1].style.gridColumn = "span 2";
  ui.holdRow = [el("label", "", "hold"), select("hold"), text("hold_words", "what it shows: a long neck, bent low")];
  ref.append(...ui.whereRow, ...ui.changeRow, ...ui.holdRow);
  ui.lookHead = el("div", "vwms-sec");
  ui.lookTitle = el("span", "", "look");
  ui.badge = el("span", "vwms-badge");
  ui.lookHead.append(ui.lookTitle, ui.badge);
  const look = el("div", "vwms-look");
  ui.x = {};
  for (const a of ATTRS) {
    const input = text(a, LOOK[a]);
    const x = el("button", "vwms-x");
    x.type = "button";
    x.append(icon("x"));
    x.title = "Clear it (with a reference leading: keep it as the reference shows it)";
    x.onclick = () => ((input.value = ""), setW(node, a, ""), schedule(0));
    ui.x[a] = x;
    look.append(el("label", "", a), input, x);
  }
  ui.out = el("pre", "vwms-out");
  root.append(head, pos, el("div", "vwms-sec", "kept from"), ref, ui.lookHead, look, el("div", "vwms-sec", "written as"), ui.out);

  function paint() {
    // update the card in place, so typing keeps its caret
    const { res } = st;
    const v = (name) => W(node, name)?.value ?? "";
    ui.tag.textContent = "S" + number();
    const own = String(v("noun_text")).trim();
    const auto = !own && v("noun") === AUTO;
    ui.who.dataset.auto = auto;
    for (const name of ["name", "hold_words", ...ATTRS]) if (document.activeElement !== ui[name]) ui[name].value = v(name);
    for (const name of ["position", "source", "retention", "where_in_ref", "on_change", "hold"]) ui[name].value = v(name);
    const src = v("source"), hasSrc = src && src !== "(none)";
    const leads = res ? res.leads : hasSrc && /^(Picture|Video)/.test(src) && /^(fully|partially)_preserved$/.test(v("retention"));
    ui.who.textContent = own || (auto ? (leads ? `whoever ${src} shows` : "who? the web picks") : v("noun"));
    ui.retention.disabled = ui.where_in_ref.disabled = !hasSrc;
    for (const e of ui.whereRow) e.style.display = hasSrc ? "" : "none";
    const changed = ATTRS.filter((a) => String(v(a)).trim());
    const showChange = leads && v("retention") === "fully_preserved" && changed.length > 0;
    for (const e of ui.changeRow) e.style.display = showChange ? "" : "none";
    for (const e of ui.holdRow) e.style.display = leads ? "" : "none";
    ui.lookTitle.replaceChildren("look ", el("small", "", leads ? `empty parts are kept from ${src}; words write a change` : "in words"));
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
