// The app: the full-window editor that "Edit prompt" on the H3 Prompt node opens. It reads like the clip it makes: a
// line for the clip, the cast, the scene as a sentence, the reel as a storyboard strip over a time ruler, and the shot
// you are on. Anything underlined can be changed: dotted amber is the web's pick, solid blue is yours.
// It edits the node's own widgets (and the Subject and Reference nodes chained into it), so what you see is what runs.
import { app as comfy } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { SHORT, arrowSVG, frameSVG, framingOf, ratioOf } from "./board.js";
import { beatTools } from "./beatTools.js";
import { presetBrowser } from "./presets.js";
import { studioLayout } from "./studio.js";
import { shotsToText } from "./shots.js";
import { AUTO, OFF, W, button, chainNodes, closePop, css, el, icon, listPicker, popOpen, setW, subjectCard, theme } from "./ui.js";

const CSS = `
.vwma{position:fixed;inset:0;z-index:9000;display:flex;flex-direction:column;background:var(--vw-bg);color:var(--vw-ink);font:13px/1.45 var(--vw-sans);
  -webkit-font-smoothing:antialiased}
.vwma *{box-sizing:border-box}
.vwma-top{display:flex;gap:8px;align-items:center;padding:0 18px;height:54px;flex:none;border-bottom:1px solid var(--vw-line)}
.vwma-brand{font:17px/1 var(--vw-serif);letter-spacing:.01em;margin-right:14px;white-space:nowrap}
.vwma-brand i{color:var(--vw-web)}
.vwma-grow{flex:1}
.vwma-seg{display:inline-flex;border:1px solid var(--vw-line);border-radius:8px;padding:2px;gap:2px}
.vwma-seg button{font:500 12.5px/1 var(--vw-sans);border:0;background:none;color:var(--vw-mute);padding:6px 10px;border-radius:6px;cursor:pointer}
.vwma-seg button[aria-pressed=true]{background:var(--vw-raise);color:var(--vw-ink)}
.vwma-seed{width:74px;font:500 12.5px/1 var(--vw-mono);color:var(--vw-ink);background:var(--vw-bg);border:1px solid var(--vw-line);border-radius:7px;padding:7px 8px;outline:none;text-align:center}
.vwma-seed:focus{border-color:var(--vw-mine)}
.vwma-take{display:inline-flex;gap:4px;align-items:center}
.vwma-main{flex:1 1 auto;min-height:0;display:grid;grid-template-columns:minmax(0,1fr) minmax(340px,33%)}
.vwma-page{overflow:auto;padding:30px 36px 90px}
.vwma-sheet{max-width:880px;margin:0 auto;display:flex;flex-direction:column;gap:30px}
.vwma-sec{display:grid;grid-template-columns:76px minmax(0,1fr);column-gap:22px;align-items:start}
.vwma-sec>h3{margin:9px 0 0;font:600 10.5px/1.2 var(--vw-sans);letter-spacing:.11em;text-transform:uppercase;color:var(--vw-mute)}
.vwma-sec>h3 small{display:block;margin-top:6px;font:400 11px/1.3 var(--vw-mono);letter-spacing:0;text-transform:none;color:var(--vw-faint)}
.vwma-say{margin:0;font:19px/1.72 var(--vw-serif);text-wrap:pretty}
.vwma-say+.vwma-say{margin-top:2px}
.vw-tok{cursor:pointer;border-radius:4px;padding:1px 1px;text-decoration:underline solid var(--vw-mine);text-decoration-thickness:1.5px;text-underline-offset:5px;
  transition:background .12s;-webkit-box-decoration-break:clone;box-decoration-break:clone}
.vw-tok:hover{background:color-mix(in srgb,var(--vw-ink) 10%,transparent)}
.vw-tok[data-s=auto]{text-decoration-style:dotted;text-decoration-color:var(--vw-web);text-decoration-thickness:2px}
.vw-tok[data-s=ghost]{font:500 12px/1 var(--vw-sans);color:var(--vw-faint);text-decoration:none;border:1px dashed var(--vw-line);border-radius:20px;padding:3px 9px;margin-left:6px;white-space:nowrap;vertical-align:.15em}
.vw-tok[data-s=ghost]:hover{color:var(--vw-ink);border-color:var(--vw-mute)}
.vw-tok.chg{animation:vw-chg 1.1s ease-out}
@keyframes vw-chg{from{background:color-mix(in srgb,var(--vw-web) 38%,transparent)}}
.vwma-hint{margin:8px 0 0;color:var(--vw-faint);font-size:12px}
.vwma-hint b{font-weight:500;color:var(--vw-mute)}
.vwma-hint .a{border-bottom:2px dotted var(--vw-web)}
.vwma-hint .m{border-bottom:1.5px solid var(--vw-mine)}
.vwma-dials{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr) auto;gap:6px 30px;align-items:start}
.vwma-dial .hd{display:flex;align-items:baseline;gap:8px}
.vwma-dial output{font:19px/1.3 var(--vw-serif)}
.vwma-dial label{color:var(--vw-mute);font-size:12px}
.vwma input[type=range]{-webkit-appearance:none;appearance:none;width:100%;height:20px;margin:2px 0 0;background:none;cursor:pointer;--p:50%}
.vwma input[type=range]::-webkit-slider-runnable-track{height:3px;border-radius:2px;background:linear-gradient(to right,var(--vw-ink) var(--p),var(--vw-line) var(--p))}
.vwma input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:15px;height:15px;margin-top:-6px;border-radius:50%;background:var(--vw-ink);border:3px solid var(--vw-bg);box-shadow:0 0 0 1px var(--vw-ink)}
.vwma input[type=range]::-moz-range-track{height:3px;border-radius:2px;background:var(--vw-line)}
.vwma input[type=range]::-moz-range-progress{height:3px;border-radius:2px;background:var(--vw-ink)}
.vwma input[type=range]::-moz-range-thumb{width:11px;height:11px;border-radius:50%;background:var(--vw-ink);border:3px solid var(--vw-bg);box-shadow:0 0 0 1px var(--vw-ink)}
.vwma input[type=range]:focus-visible{outline:2px solid var(--vw-mine);outline-offset:3px;border-radius:4px}
.vwma-ratios{display:flex;gap:4px;align-items:flex-end}
.vwma-ratio{display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:5px;width:38px;height:54px;padding:5px 0;border:1px solid transparent;border-radius:7px;background:none;color:var(--vw-mute);cursor:pointer;font:500 10.5px/1 var(--vw-mono)}
.vwma-ratio i{display:block;border:1.5px solid currentColor;border-radius:2px}
.vwma-ratio:hover{color:var(--vw-ink)}
.vwma-ratio[aria-pressed=true]{color:var(--vw-ink);background:var(--vw-raise);border-color:var(--vw-line)}
.vwma-ratio[aria-pressed=true] i{background:var(--vw-ink)}
.vwma-meta{grid-column:1/-1;font:12px/1 var(--vw-mono);color:var(--vw-mute);margin-top:2px}
.vwma-who{display:grid;grid-template-columns:56px minmax(0,1fr);gap:4px 16px;align-items:start;padding-bottom:14px}
.vwma-who+.vwma-who{border-top:1px solid var(--vw-line);padding-top:14px}
.vwma-thumb{width:56px;height:56px;border-radius:9px;overflow:hidden;background:var(--vw-raise);color:var(--vw-mute);margin-top:4px}
.vwma-thumb img,.vwma-thumb svg{width:100%;height:100%;display:block;object-fit:cover}
.vwma-thumb .figure{fill:currentColor}.vwma-thumb .cut{fill:var(--vw-raise)}.vwma-thumb .ground{fill:var(--vw-line)}
.vwma-tag{font:600 12px/1 var(--vw-mono);color:var(--vw-bg);background:var(--vw-ink);border-radius:4px;padding:3px 5px;vertical-align:.2em;margin-right:2px}
.vwma-hold{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:6px;color:var(--vw-mute);font-size:12.5px}
.vwma-pill{font:500 12px/1 var(--vw-sans);color:var(--vw-mute);background:none;border:1px solid var(--vw-line);border-radius:20px;padding:5px 11px;cursor:pointer}
.vwma-pill:hover{color:var(--vw-ink);border-color:var(--vw-mute)}
.vwma-pill[aria-pressed=true]{color:var(--vw-bg);background:var(--vw-mine);border-color:var(--vw-mine)}
.vwma-in{font:13px/1.3 var(--vw-sans);color:var(--vw-ink);background:var(--vw-bg);border:1px solid var(--vw-line);border-radius:7px;padding:6px 9px;outline:none;min-width:0}
.vwma-in:focus{border-color:var(--vw-mine)}
.vwma-in::placeholder{color:var(--vw-faint)}
.vwma-hold .vwma-in{flex:1 1 240px}
.vwma-tools{display:flex;gap:4px;flex-wrap:wrap;margin-top:8px;margin-left:-8px}
.vwma-card{grid-column:1/-1;margin-top:8px;max-width:460px}
.vwma-card .vwms{height:auto}
.vwma-refs{display:grid;grid-template-columns:auto minmax(0,1.3fr) minmax(0,1fr) minmax(0,1fr) auto;gap:6px 8px;align-items:center;margin-top:10px}
.vwma-refs b{font:600 12px/1 var(--vw-mono)}
.vwma-refs select,.vwma-more select{font:13px/1.3 var(--vw-sans);color:var(--vw-ink);background:var(--vw-bg);border:1px solid var(--vw-line);border-radius:7px;padding:6px 8px;min-width:0;outline:none}
.vwma-strip{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,var(--fw,148px));gap:10px;margin-top:12px;align-items:start}
.vwma-frame{display:block;padding:0;border:0;background:none;color:inherit;text-align:left;cursor:pointer;font:inherit;min-width:0}
.vwma-frame .pic{position:relative;aspect-ratio:var(--ar,16/9);border-radius:6px;overflow:hidden;background:var(--vw-raise);color:var(--vw-mute);
  box-shadow:0 0 0 1px var(--vw-line);transition:box-shadow .12s,color .12s}
.vwma-frame .pic>svg:first-child{width:100%;height:100%;display:block}
.vwma-frame .figure{fill:currentColor}.vwma-frame .cut{fill:var(--vw-raise)}.vwma-frame .ground{fill:color-mix(in srgb,var(--vw-line) 70%,transparent)}.vwma-frame .near{fill:var(--vw-bg)}
.vwma-frame .pic::after{content:"";position:absolute;inset:5px;pointer-events:none;opacity:.55;
  background:linear-gradient(var(--vw-mute),var(--vw-mute)) 0 0/9px 1px,linear-gradient(var(--vw-mute),var(--vw-mute)) 0 0/1px 9px,
    linear-gradient(var(--vw-mute),var(--vw-mute)) 100% 0/9px 1px,linear-gradient(var(--vw-mute),var(--vw-mute)) 100% 0/1px 9px,
    linear-gradient(var(--vw-mute),var(--vw-mute)) 0 100%/9px 1px,linear-gradient(var(--vw-mute),var(--vw-mute)) 0 100%/1px 9px,
    linear-gradient(var(--vw-mute),var(--vw-mute)) 100% 100%/9px 1px,linear-gradient(var(--vw-mute),var(--vw-mute)) 100% 100%/1px 9px;background-repeat:no-repeat}
.vwma-frame .pic .vw-ico{position:absolute;right:9px;bottom:9px;width:15px;height:15px;color:var(--vw-web);stroke-width:2}
.vwma-frame .no{position:absolute;left:9px;top:8px;font:600 11px/1 var(--vw-mono);color:var(--vw-mute)}
.vwma-frame .cap{margin-top:7px;font-size:12px;color:var(--vw-mute);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.vwma-frame:hover .pic{box-shadow:0 0 0 1px var(--vw-mute)}
.vwma-frame[aria-pressed=true] .pic{box-shadow:0 0 0 2px var(--vw-ink);color:var(--vw-ink)}
.vwma-frame[aria-pressed=true] .cap,.vwma-frame[aria-pressed=true] .no{color:var(--vw-ink)}
.vwma-frame.add .pic{display:grid;place-items:center;background:none;box-shadow:none;border:1px dashed var(--vw-line);color:var(--vw-faint)}
.vwma-frame.add .pic::after{display:none}
.vwma-frame.add:hover .pic{color:var(--vw-ink);border-color:var(--vw-mute)}
.vwma-frame.add .vw-ico{position:static!important;width:18px!important;height:18px!important;color:inherit!important}
.vwma-ruler{position:relative;height:34px;margin-top:14px;user-select:none}
.vwma-ruler .bar{position:absolute;left:0;right:0;top:9px;height:6px;border-radius:3px;background:var(--vw-raise);overflow:hidden;display:flex}
.vwma-ruler .seg{height:100%;border-right:2px solid var(--vw-bg);cursor:pointer;background:var(--vw-line)}
.vwma-ruler .seg[aria-pressed=true]{background:var(--vw-ink)}
.vwma-ruler .cutat{position:absolute;top:0;width:15px;margin-left:-8px;height:24px;cursor:ew-resize;touch-action:none}
.vwma-ruler .cutat::before{content:"";position:absolute;left:6px;top:4px;width:3px;height:16px;border-radius:2px;background:var(--vw-mute)}
.vwma-ruler .cutat:hover::before,.vwma-ruler .cutat.drag::before{background:var(--vw-web)}
.vwma-ruler .tc{position:absolute;top:22px;transform:translateX(-50%);font:11px/1 var(--vw-mono);color:var(--vw-faint);white-space:nowrap}
.vwma-ruler .tc.end{transform:translateX(-100%)}
.vwma-ruler .tc.start{transform:none}
.vwma-note{margin:10px 0 0;color:var(--vw-mute);font-size:12.5px;max-width:64ch}
.vwma-beats{display:block;width:100%;margin-top:12px;font:14px/1.6 var(--vw-sans);color:var(--vw-ink);background:var(--vw-panel);border:1px solid var(--vw-line);border-radius:9px;padding:11px 13px;resize:vertical;outline:none;min-height:72px}
.vwma-beats:focus{border-color:var(--vw-mine)}
.vwma-beats::placeholder{color:var(--vw-faint)}
.vwma-at{width:58px;font:500 15px/1 var(--vw-mono);color:var(--vw-ink);background:none;border:0;border-bottom:1.5px solid var(--vw-mine);padding:1px 2px;outline:none;text-align:center;-moz-appearance:textfield}
.vwma-at::-webkit-inner-spin-button{display:none}
.vwma-at::placeholder{color:var(--vw-web)}
.vwma-help{margin:8px 0 0;font:12px/1.7 var(--vw-mono);color:var(--vw-faint);white-space:pre-wrap}
.vwma-more{border-top:1px solid var(--vw-line);padding-top:16px}
.vwma-more summary{cursor:pointer;color:var(--vw-mute);font:600 10.5px/1 var(--vw-sans);letter-spacing:.11em;text-transform:uppercase;list-style:none;display:flex;gap:6px;align-items:center}
.vwma-more summary::-webkit-details-marker{display:none}
.vwma-more[open] summary .vw-ico{transform:rotate(90deg)}
.vwma-more .grid{display:grid;grid-template-columns:150px minmax(0,1fr);gap:9px 16px;align-items:center;margin-top:14px}
.vwma-more label{color:var(--vw-mute)}
.vwma-more textarea{min-height:64px;resize:vertical}
.vwma-out{display:flex;flex-direction:column;min-height:0;border-left:1px solid var(--vw-line);background:var(--vw-panel)}
.vwma-tabs{display:flex;gap:2px;align-items:center;padding:0 14px 0 18px;height:50px;flex:none;border-bottom:1px solid var(--vw-line)}
.vwma-tab{font:500 12.5px/1 var(--vw-sans);border:0;background:none;color:var(--vw-mute);padding:8px 10px;border-radius:6px;cursor:pointer;display:inline-flex;gap:6px;align-items:center}
.vwma-tab[aria-selected=true]{color:var(--vw-ink);background:var(--vw-raise)}
.vwma-tab.warn{color:var(--vw-warn)}
.vwma-stat{padding:12px 20px 0;font:11.5px/1.4 var(--vw-mono);color:var(--vw-faint);flex:none}
.vwma-text{flex:1 1 auto;min-height:0;overflow:auto;padding:10px 20px 40px;font:12.5px/1.65 var(--vw-mono);color:var(--vw-mute);white-space:pre-wrap;word-break:break-word;user-select:text}
.vwma-text h4{margin:16px 0 3px;font:500 11.5px/1.4 var(--vw-mono);color:var(--vw-mine)}
.vwma-text .shot{display:block;margin:0 -10px;padding:5px 10px;border-left:2px solid transparent;cursor:pointer;border-radius:0 6px 6px 0}
.vwma-text .shot:hover{background:color-mix(in srgb,var(--vw-ink) 5%,transparent)}
.vwma-text .shot[aria-current=true]{border-left-color:var(--vw-ink);color:var(--vw-ink);background:color-mix(in srgb,var(--vw-ink) 5%,transparent)}
.vwma-text .shot b{font-weight:600;color:var(--vw-web)}
.vwma-text .new{animation:vw-chg 1.4s ease-out;border-radius:3px}
.vwma-text .n{display:block;margin:0 0 12px;padding-left:14px;text-indent:-14px;color:var(--vw-ink)}
.vwma-text .n::before{content:"• ";color:var(--vw-warn)}
@media (max-width:1000px){.vwma-main{grid-template-columns:1fr;overflow:auto}.vwma-page{overflow:visible;padding:22px 18px 30px}.vwma-out{border-left:0;border-top:1px solid var(--vw-line);min-height:440px}
  .vwma-sec{grid-template-columns:1fr}.vwma-sec>h3{margin:0 0 8px}.vwma-dials{grid-template-columns:1fr 1fr}.vwma-ratios{grid-column:1/-1}}
@media (prefers-reduced-motion:reduce){.vwma *,.vwm-pop{animation:none!important;transition:none!important}}
`;

const MOVES = ["static shot", "push in", "pull out", "zoom in", "zoom out", "pan left", "pan right", "truck left", "truck right", "tilt up",
  "tilt down", "pedestal up", "pedestal down", "arc shot", "tracking shot", "pov", "shake slightly", "shake strongly", "roll clockwise",
  "roll counterclockwise"];
const SCENE = [["style"], ["place", "time", "weather", "light", "mood"], ["lens"], ["framing", "move"], ["action"], ["ambience", "music"]];

const KEPT = { fully_preserved: "whole", partially_preserved: "in part", attribute_transfer: "as selected attributes", weak_reference: "loosely" };
const PACE_TIP = { calm: "fewer, longer shots", steady: "about two seconds a shot", brisk: "more, shorter shots" };
const TRANS = [["", "cuts"], ["fade", "fades"], ["cross-dissolve", "cross-dissolves"], ["wipe", "wipes"]];
const BEATS_HELP = `One beat a line, in order:
S1 opens the door slowly        what a subject does
while S2 watches                then / while / as / until / and
. the room falls quiet          a sentence of its own
camera: push in, slow, small    the camera inside a shot
sound: a kettle whistles        a sound
S1 ?                            the web picks an action`;
const an = (word) => (/^[aeiou]/i.test(word) ? "an " : "a ") + word;
const cap = (t) => (t ? t[0].toUpperCase() + t.slice(1) : t);
const tc = (t) => `${String(Math.floor(t / 60)).padStart(2, "0")}:${(t % 60).toFixed(1).padStart(4, "0")}`;
const clone = (x) => JSON.parse(JSON.stringify(x));

export function stateOf(node, f) {
  const text = W(node, f + "_text")?.value?.trim();
  const v = W(node, f)?.value;
  if (text) return ["locked", text];
  if (v === OFF) return ["off", ""];
  if (v === AUTO || v == null) return ["auto", ""];
  return ["locked", v];
}

export function openApp(node, graph, host) {
  // host: {res(), error(), schedule(ms)}: the node card's live preview, shared with the app
  theme();
  css("vwm-app-css", CSS);
  if (host.app) return host.app;
  const root = el("div", "vwma");
  root.setAttribute("role", "dialog");
  root.setAttribute("aria-label", "visual-word-magic: H3 prompt");
  const me = { root, tab: "prompt", cards: new Map(), open: new Set(), shots: null, raw: false, help: false, sel: 0, seen: new Map(), said: null };
  host.app = me;
  const change = (ms = 0) => host.schedule(ms);
  const set = (name, value, ms = 0) => (setW(node, name, value), change(ms));
  const v = (name) => W(node, name)?.value;
  const values = (name) => W(node, name)?.options?.values || [];
  const ref = () => v("mode") === "ref2va";

  // A drag ends with a click too. Repainting the shot would discard the selection.
  function selecting(element) {
    const sel = window.getSelection();
    return sel && !sel.isCollapsed && sel.containsNode(element, true);
  }

  function tok(text, s, title, open, key) {
    // a phrase you can change: s is auto (the web's pick), locked (yours) or ghost (nothing there yet)
    const t = el("span", "vw-tok", text);
    t.setAttribute("role", "button");
    t.tabIndex = 0;
    t.dataset.s = s;
    if (title) t.title = title;
    if (key) {
      t.dataset.k = key;
      if (me.seen.has(key) && me.seen.get(key) !== text) t.classList.add("chg");
      me.seen.set(key, text);
    }
    t.onclick = () => { if (!selecting(t)) open(t); };
    t.onkeydown = (e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), open(t));
    return t;
  }
  const say = (...parts) => {
    const p = el("p", "vwma-say");
    p.append(...parts.filter((x) => x != null && x !== ""));
    return p;
  };
  const choose = (anchor, title, name, items, note, after) =>
    listPicker({ anchor, title, note, own: false, search: false, items: items.map((it) => ({ ...it, on: String(v(name)) === it.t })),
      onPick: (it) => (set(name, it.t), after?.(), paint(true)) });
  const section = (label) => {
    const s = el("section", "vwma-sec");
    s.head = el("h3", "", label);
    s.body = el("div");
    s.append(s.head, s.body);
    return s;
  };

  // ----- top bar -----
  const top = el("div", "vwma-top");
  const brand = el("span", "vwma-brand");
  brand.title = "Visual Word Magic";
  brand.innerHTML = `<svg viewBox="0 0 32 28" aria-hidden="true"><path fill="currentColor" d="M0 3h8l5 18-4 6H7zm11 0h8l4 13-5 11h-1zm11 0h10l-7 10z"/></svg>H3 Megastudio`;
  const modeSeg = el("span", "vwma-seg");
  for (const [val, label] of [["t2va", "Text to video"], ["ref2va", "Reference to video"]]) {
    const b = el("button", "", label);
    b.type = "button";
    b.dataset.v = val;
    b.onclick = () => (set("mode", val), paint(true));
    modeSeg.append(b);
  }
  const seed = el("input", "vwma-seed");
  seed.type = "number";
  seed.min = 0;
  seed.title = "The take: the same number gives the same scene and reel";
  seed.setAttribute("aria-label", "Take number");
  seed.onchange = () => set("seed", Math.max(0, Math.floor(Number(seed.value) || 0)));
  const step = (d) => set("seed", Math.max(0, (Number(v("seed")) || 0) + d));
  const takes = el("span", "vwma-take");
  takes.append(button("", "left", "The take before", () => step(-1), "icon quiet"), seed,
    button("New take", "take", "The next take: everything the web picked is picked again; what you locked stays", () => step(1)));
  const keep = button("Keep take", "lock", "Lock the scene and the reel as they are now, so a new take changes nothing", () => {
    const res = host.res();
    for (const f of graph.order)
      if (stateOf(node, f)[0] === "auto" && (graph.lists[f] || []).some((o) => o.t === res?.values?.[f])) setW(node, f, res.values[f]);
    if (res?.planned) setW(node, "beats", res.plan);
    change();
    paint(true);
  }, "quiet");
  const free = button("Free all", "free", "Hand the scene back to the web: every phrase is picked again (your own words are cleared)", () => {
    for (const f of graph.order) setW(node, f + "_text", ""), setW(node, f, AUTO);
    change();
    paint(true);
  }, "quiet");
  top.append(brand, modeSeg, el("span", "vwma-grow"), takes, keep, free, button("Done", "", "Back to the graph (Esc)", () => close(), "primary"));

  // ----- the clip -----
  const clip = section("Clip");
  const dial = (name, label, min, max, stepBy, fmt) => {
    const box = el("div", "vwma-dial"), hd = el("div", "hd"), out = el("output"), r = el("input");
    r.type = "range";
    Object.assign(r, { min, max, step: stepBy });
    r.dataset.n = name;
    r.setAttribute("aria-label", label);
    const show = () => (r.style.setProperty("--p", ((r.value - min) / (max - min)) * 100 + "%"), (out.textContent = fmt(Number(r.value))));
    r.oninput = () => (show(), set(name, Number(r.value), 120));
    hd.append(out, el("label", "", label));
    box.append(hd, r);
    box.sync = () => (document.activeElement !== r && (r.value = v(name)), show());
    return box;
  };
  const secDial = dial("seconds", "long", 1, 15, 0.5, (x) => `${x} s`);
  const mpDial = dial("megapixels", "megapixels", 0.1, 1, 0.1, (x) => x.toFixed(1));
  const ratios = el("div", "vwma-ratios");
  for (const r of values("aspect_ratio")) {
    const b = el("button", "vwma-ratio"), q = ratioOf(r), box = el("i");
    b.type = "button";
    b.dataset.v = r;
    b.title = r;
    box.style.width = (q >= 1 ? 26 : 26 * q) + "px";
    box.style.height = (q >= 1 ? 26 / q : 26) + "px";
    b.append(box, r.split(" ")[0]);
    b.onclick = () => (set("aspect_ratio", r), paint());
    ratios.append(b);
  }
  const meta = el("div", "vwma-meta");
  const dials = el("div", "vwma-dials");
  dials.append(secDial, mpDial, ratios, meta);
  clip.body.append(dials);
  function paintClip() {
    const res = host.res();
    secDial.sync();
    mpDial.sync();
    for (const b of ratios.children) b.setAttribute("aria-pressed", b.dataset.v === v("aspect_ratio"));
    meta.textContent = res ? `${res.width} × ${res.height} · ${res.frames} frames · ${res.seconds} s` : "";
  }

  // ----- the cast: the Subject and Reference nodes of the chain -----
  const cast = section("Cast");
  function addToChain(type, input, setup) {
    const g = node.graph;
    const n = window.LiteGraph.createNode(type);
    const chain = chainNodes(node, input);
    const last = chain[chain.length - 1];
    n.pos = [node.pos[0] - 420 - (input === "refs" ? 400 : 0), node.pos[1] + chain.length * (input === "refs" ? 190 : 760)];
    g.add(n);
    setup?.(n);
    if (last) last.connect(0, n, n.inputs.findIndex((x) => x.name === input));
    n.connect(0, node, node.inputs.findIndex((x) => x.name === input));
    setTimeout(() => (change(), paint(true)), 60); // its card is built when the node is created
    return n;
  }
  function removeFromChain(n, input) {
    const up = n.getInputNode?.(n.inputs.findIndex((x) => x.name === input));
    const targets = (n.outputs?.[0]?.links || []).map((id) => n.graph.links[id] ?? n.graph.links.get?.(id)).filter(Boolean)
      .map((l) => [n.graph.getNodeById(l.target_id), l.target_slot]);
    me.open.delete(n);
    n.graph.remove(n);
    if (up) for (const [t, slot] of targets) up.connect(0, t, slot);
    change();
    paint(true);
  }
  function pictureOf(source) {
    // the picture wired into ComfyUI's H3 reference node at this number, when there is one to show
    const m = /^Picture (\d+)$/.exec(source || "");
    if (!m) return "";
    for (const n of node.graph?._nodes || [])
      for (const [i, inp] of (n.inputs || []).entries()) {
        if (inp.link == null || !new RegExp(`ref_image_${m[1] - 1}$`).test(inp.name || "")) continue;
        const src = n.getInputNode?.(i), name = String(W(src, "image")?.value || "");
        if (src?.imgs?.[0]?.src) return src.imgs[0].src;
        if (name) {
          const cut = name.lastIndexOf("/");
          return api.apiURL(`/view?filename=${encodeURIComponent(name.slice(cut + 1))}&subfolder=${encodeURIComponent(name.slice(0, Math.max(0, cut)))}&type=input`);
        }
      }
    return "";
  }
  const firstSubject = (setup) => addToChain("VWMSubject", "subjects", (n) => (ref() && setW(n, "source", "Picture 1"), setup?.(n)));
  function who(i, n, res) {
    // one subject as a sentence: who, where their look comes from, what kind of thing they are, what they hold
    const row = el("div", "vwma-who");
    row.dataset.n = i;
    const sub = res?.subjects?.[i - 1], nv = (name) => W(n, name)?.value;
    const source = n ? (nv("source") === "(none)" ? "" : nv("source")) : sub?.source || "";
    const leads = !!source && ref() && (!n || /^(fully|partially)_preserved$/.test(nv("retention")));
    const kind = i === 1 ? res?.kind || "person" : "person";
    const thumb = el("div", "vwma-thumb"), url = ref() ? pictureOf(source) : "";
    const figure = () => (thumb.innerHTML = frameSVG({ framing: "medium", kind, ratio: 1, scenic: true }));
    if (url) {
      const img = el("img");
      img.alt = source;
      img.onerror = figure;
      img.src = url;
      thumb.append(img);
    } else figure();
    // who
    const own = n ? String(nv("noun_text") || "").trim() : stateOf(node, "subject")[0] === "locked";
    const auto = n ? !own && nv("noun") === AUTO : !own;
    const noun = sub?.noun || (n ? own || nv("noun") : "") || "subject";
    const whoTok = tok((leads ? "the " : "") + (leads ? noun : an(noun)), auto ? "auto" : "locked",
      auto ? (leads ? "Whoever the picture shows: name them in your own words if you like" : "The web's pick") : "Yours", (a) => {
        const lock = (it, words) => {
          if (n) it ? (setW(n, "noun_text", ""), setW(n, "noun", it.t)) : (setW(n, "noun", AUTO), setW(n, "noun_text", words));
          else it ? (setW(node, "subject_text", ""), setW(node, "subject", it.t)) : (setW(node, "subject", AUTO), setW(node, "subject_text", words));
          change();
          paint(true);
        };
        const fit = !n && res?.ranks?.subject;
        listPicker({ anchor: a, current: noun, title: `Subject ${i}`, placeholder: "Search, or type your own words",
          note: leads ? "Its look comes from the picture. A name only says what to call it." : "",
          items: [{ t: AUTO, label: leads ? "whoever the picture shows" : "let the web pick", on: auto },
            ...(fit ? fit.fit.map(([t, s, why]) => ({ t, dots: Math.min(3, Math.ceil(s)), d: why ? "fits " + why : "" })) : (graph.lists.subject || []).map((o) => ({ t: o.t }))),
            ...(fit ? fit.hid.map(([t, why]) => ({ t, x: true, d: "clashes: " + why })) : [])],
          onPick: lock });
      }, `who${i}`);
    const line = [el("span", "vwma-tag", `S${i}`), " is ", whoTok];
    if (ref() && n)
      line.push(" ", tok(source ? `in ${source}` : "with no reference", source ? "locked" : "ghost", "The picture or video that shows them", (a) =>
        listPicker({ anchor: a, title: "Shown in", own: false, search: false,
          items: (W(n, "source")?.options?.values || []).map((t) => ({ t, label: t === "(none)" ? "no reference: described in words" : t, on: t === nv("source") })),
          onPick: (it) => (setW(n, "source", it.t), change(), paint(true)) }), `src${i}`));
    else if (ref() && source) line.push(` in ${source}`);
    if (i === 1) {
      const kAuto = v("subject_kind") === AUTO;
      line.push(", ", tok(an(kind), kAuto ? "auto" : "locked", res?.kind_why || "", (a) =>
        choose(a, "Subject 1 is", "subject_kind", [{ t: AUTO, label: "read it from the words" }, ...values("subject_kind").filter((k) => k !== AUTO).map((k) => ({ t: k, label: an(k) }))],
          `${cap(res?.kind_why || "")}. The reel has it do what ${an(kind)} can do.`), "kind"));
    }
    if (leads && n)
      line.push(", kept ", tok(KEPT[nv("retention")] || nv("retention"), "locked", "How firmly the reference is kept", (a) =>
        listPicker({ anchor: a, title: "Kept from the reference", own: false, search: false,
          items: (W(n, "retention")?.options?.values || []).map((t) => ({ t, label: KEPT[t] || t, d: t, on: t === nv("retention") })),
          onPick: (it) => (setW(n, "retention", it.t), change(), paint(true)) }), `ret${i}`));
    else if (leads) line.push(", kept whole");
    line.push(".");
    const text = el("div");
    text.append(say(...line));
    if (leads) {
      // an unusual build or posture: said in subject_definitions, so H3 holds it
      const hold = el("div", "vwma-hold"), cur = n ? String(nv("hold") || "") : "";
      const flip = (part) => {
        const on = new Set(["build", "posture"].filter((p) => cur.includes(p)));
        on.has(part) ? on.delete(part) : on.add(part);
        const val = on.size === 2 ? "build and posture" : [...on][0] || "(none)";
        if (n) setW(n, "hold", val), change(), paint(true);
        else firstSubject((x) => setW(x, "hold", val));
      };
      hold.append("Hold its");
      for (const part of ["build", "posture"]) {
        const b = el("button", "vwma-pill", part);
        b.type = "button";
        b.dataset.hold = part;
        b.setAttribute("aria-pressed", cur.includes(part));
        b.title = `Say in the definition that its ${part} stays exactly as the picture shows it. For unusual ${part === "build" ? "bodies" : "poses"}, which H3 otherwise pulls toward ordinary ones.`;
        b.onclick = () => flip(part);
        hold.append(b);
      }
      if (n) {
        const words = el("input", "vwma-in");
        words.value = nv("hold_words") || "";
        words.placeholder = "and say what the picture shows: a very long neck, bent low";
        words.title = "Added to the definition as it stays. It changes nothing.";
        words.dataset.words = i;
        words.oninput = () => ((W(n, "hold_words").value = words.value), change(300));
        words.onchange = () => setW(n, "hold_words", words.value);
        hold.append(words);
      }
      text.append(hold);
    }
    const tools = el("div", "vwma-tools");
    const openCard = n && me.open.has(n);
    tools.append(button(openCard ? "Hide the look" : "Change the look", "more", "Every part of the look, the place in the frame and the line written", () => {
      if (!n) return void firstSubject((x) => me.open.add(x));
      openCard ? me.open.delete(n) : me.open.add(n);
      paint(true);
    }, "quiet"));
    if (n) tools.append(button("Remove", "x", "Remove this subject (its node is deleted)", () => removeFromChain(n, "subjects"), "quiet"));
    text.append(tools);
    row.append(thumb, text);
    if (openCard) {
      if (!me.cards.has(n)) me.cards.set(n, subjectCard(n, graph));
      const card = el("div", "vwma-card");
      card.append(me.cards.get(n).root);
      row.append(card);
    }
    return row;
  }
  function paintCast() {
    const subs = chainNodes(node, "subjects"), refs = chainNodes(node, "refs"), res = host.res();
    for (const [n, c] of me.cards) if (!subs.includes(n) || !me.open.has(n)) c.destroy(), me.cards.delete(n);
    const rows = subs.length ? subs.map((n, i) => who(i + 1, n, res)) : [who(1, null, res)];
    const tools = el("div", "vwma-tools");
    if (subs.length < 3)
      tools.append(button(subs.length ? `Subject ${subs.length + 1}` : "Subject 2", "plus", "Adds an H3 Subject node to the chain", () =>
        subs.length ? addToChain("VWMSubject", "subjects") : firstSubject(() => setTimeout(() => addToChain("VWMSubject", "subjects"), 80))));
    tools.append(button("Reference", "plus", "Adds an H3 Reference node: a picture, a video or an audio file, numbered as ComfyUI's H3 reference node numbers its sockets", () => addToChain("VWMReference", "refs")));
    const list = el("div", "vwma-refs");
    const count = { picture: 0, video: 0, audio: 0 };
    for (const n of refs) {
      const kind = String(W(n, "role")?.value).split(" · ")[0];
      count[kind]++;
      const sel = (name, show) => {
        const w = W(n, name), s = el("select");
        for (const o of w?.options?.values || []) s.append(new Option(o, o));
        s.value = w?.value;
        s.title = name.replace("_", " ");
        s.style.visibility = show ? "" : "hidden";
        s.onchange = () => (setW(n, name, s.value), change(), paint(true));
        return s;
      };
      const label = el("b", "", kind === "audio" ? "Audio" : `${cap(kind)} ${count[kind]}`);
      const url = kind === "picture" && pictureOf(label.textContent);
      if (url) {
        const img = el("img");
        img.alt = "";
        img.onerror = () => img.remove();
        img.src = url;
        label.prepend(img);
      }
      list.append(label, sel("role", true),
        sel(kind === "video" ? "soundtrack" : "voice_of", kind !== "picture"), sel("layer", kind === "audio"),
        button("", "x", "Remove this reference (its node is deleted)", () => removeFromChain(n, "refs"), "icon quiet"));
    }
    const note = el("p", "vwma-note");
    note.textContent = !ref() ? (refs.length ? "References are written in reference to video only." : "")
      : refs.length ? "Connect the same pictures, videos and audio, in this order, to ComfyUI's MiniMax H3 Reference to Video node."
        : "Picture 1 connects to H3’s ref_image_0.";
    cast.body.replaceChildren(...rows, tools, ...(refs.length ? [list] : []), ...(note.textContent ? [note] : []));
    for (const c of me.cards.values()) c.sync();
  }

  // ----- the scene, as a sentence -----
  const scene = section("Scene");
  const lock = (f, t) => (setW(node, f + "_text", ""), setW(node, f, t), change(), paint(true));
  function pick(f, anchor) {
    const res = host.res(), r = res?.ranks?.[f] || { fit: [], hid: [] }, [s, val] = stateOf(node, f);
    const shown = s === "locked" ? val : res?.values?.[f] || "";
    const fits = r.fit.map(([t]) => t);
    const fitWhy = r.fit.find(([t]) => t === shown)?.[2] || "";
    listPicker({
      anchor, current: shown, title: graph.labels[f] || f, placeholder: "Search, or type your own words",
      note: s === "auto" ? (shown ? "The web's pick" + (fitWhy ? ": it fits " + fitWhy + "." : ", by the take's number: nothing else in the scene points to it.")
        : cap(res?.why_of?.[f] || "nothing fits") + ".") : s === "off" ? "Left out: nothing is written." : "Yours: a new take leaves it alone.",
      actions: [
        s !== "auto" && { label: "Let the web pick", icon: "web", run: () => lock(f, AUTO) },
        s !== "off" && { label: "Leave out", icon: "x", run: () => lock(f, OFF) },
        fits.length > 1 && { label: "Another", icon: "take", title: "Lock the next best fit", run: () => lock(f, fits[(fits.indexOf(shown) + 1) % fits.length]) },
      ].filter(Boolean),
      items: [...r.fit.map(([t, sc, why]) => ({ t, dots: Math.min(3, Math.ceil(sc)), d: why ? "fits " + why : "", on: t === shown })),
        ...r.hid.map(([t, why]) => ({ t, x: true, d: "clashes: " + why, on: t === shown }))],
      onPick: (it, words) => {
        if (it) setW(node, f + "_text", ""), setW(node, f, it.t);
        else setW(node, f, AUTO), setW(node, f + "_text", words);
        change();
        paint(true);
      },
    });
  }
  function paintScene() {
    const res = host.res(), unused = res?.unused || {}, lines = [];
    for (const f of SCENE.flat()) {
      if (!graph.order.includes(f) || unused[f]) continue;
      const [s, val] = stateOf(node, f), label = graph.labels[f] || f;
      const value = s === "locked" ? val : s === "auto" ? res?.values?.[f] : "";
      const row = el("div", "vwma-setting");
      const field = tok(value || (s === "off" ? "None" : res?.why_of?.[f] || "Choose"), value ? s : "ghost",
        `${label}: ${res?.why_of?.[f] || s}`, (a) => pick(f, a), f);
      field.setAttribute("aria-label", `${label}: ${field.textContent}`);
      row.append(el("span", "", cap(label)), field);
      lines.push(row);
    }
    const hint = el("p", "vwma-hint");
    const names = Object.keys(unused).map((f) => graph.labels[f] || f);
    hint.textContent = names.length ? `The ${res?.planned ? "reel" : "beats"} set the ${names.join(", ").replace(/, ([^,]*)$/, " and $1")}.` : "";
    scene.body.replaceChildren(...lines, hint);
  }

  // ----- the reel: a storyboard strip over a time ruler -----
  const reel = section("Reel");
  const shotSec = section("Shot 1");
  const blank = (i) => ({ framing: "", move: "", speed: "", amount: "", trans: "", extra: "", auto: i > 0, at: null });
  const writeShots = (ms = 300) => set("beats", shotsToText(me.shots), ms);
  const cutOf = (i) => me.shots[i].cut || (me.shots[i].cut = blank(i));
  const pinTimes = (res) => me.shots.forEach((s, i) => i && (cutOf(i).at = res?.shot_times?.[i] ?? null));
  function reorder(from, to) {
    if (me.raw || from === to || to < 0 || to >= me.shots.length) return;
    const [shot] = me.shots.splice(from, 1);
    me.shots.splice(to, 0, shot);
    for (const x of me.shots) if (x.cut) x.cut.at = null;
    me.sel = to;
    writeShots(0);
    paint(true);
  }
  function paintReel() {
    const res = host.res();
    const n = me.shots.length, dur = res?.seconds || Number(v("seconds")) || 10;
    const times = (res?.shot_times?.length === n ? res.shot_times : me.shots.map((_, i) => (dur * i) / n)).concat(dur);
    me.sel = Math.min(me.sel, n - 1);
    const beats = String(v("beats") || "").trim();
    let line;
    if (res?.planned) {
      const pAuto = v("pace") === AUTO;
      line = say("A", " ", tok(res.reel, "locked", "The reel the web plans", (a) =>
          choose(a, "Reel", "reel", values("reel").map((t) => ({ t, label: t === OFF ? "no reel" : t, d: res.reel_tips?.[t] || "" }))), "reel"),
        " at ", tok(an(res.pace), pAuto ? "auto" : "locked", res.pace_why, (a) =>
          choose(a, "Pace", "pace", [{ t: AUTO, label: "take it from the scene" }, ...values("pace").filter((p) => p !== AUTO).map((p) => ({ t: p, d: PACE_TIP[p] }))],
            `${cap(res.pace)}: ${res.pace_why}.`), "pace"),
        ` pace: ${n} shot${n === 1 ? "" : "s"}, planned by the web.`);
      if (root.classList.contains("director")) {
        const [preset, pace] = line.querySelectorAll(".vw-tok");
        preset.textContent = cap(res.reel);
        pace.textContent = cap(res.pace) + " pace";
        line.replaceChildren(preset, "   /   ", pace, `   /   ${n} shot${n === 1 ? "" : "s"}`);
      } else line.firstChild.textContent = /^[aeiou]/.test(res.reel) ? "An" : "A";
    } else if (!beats) {
      line = say("No reel. ", tok("Plan one", "ghost", "Choose a reel for the web to plan", (a) =>
        choose(a, "Reel", "reel", values("reel").map((t) => ({ t, label: t === OFF ? "no reel" : t, d: res?.reel_tips?.[t] || "" }))), "reel"));
    } else {
      line = say(`Your own beats: ${n} shot${n === 1 ? "" : "s"}. `, tok("Let the web plan again", "ghost", "Clear your beats, so the reel is planned again", () => {
        if (!confirm("Clear your beats and let the web plan the reel again?")) return;
        me.shots = null;
        if (v("reel") === OFF) setW(node, "reel", "trailer");
        set("beats", "");
        paint(true);
      }, "replan"));
    }
    const strip = el("div", "vwma-strip"), q = ratioOf(v("aspect_ratio"));
    const referenceUrl = ref() ? pictureOf(res?.subjects?.[0]?.source || "Picture 1") : "";
    monitor.reference(referenceUrl);
    strip.style.setProperty("--frames", Math.max(4, n + 1));
    let source = null;
    strip.style.setProperty("--ar", String(q));
    strip.style.setProperty("--fw", q >= 1 ? "148px" : Math.round(132 * q) + 18 + "px");
    me.shots.forEach((s, i) => {
      const c = res?.shot_cuts?.[i] || {}, f = el("button", "vwma-frame"), pic = el("div", "pic");
      const framing = s.cut?.framing || c.framing || "", move = s.cut?.move || c.move || "";
      f.type = "button";
      f.dataset.i = i;
      if (i === me.sel) monitor.show(i, framing, move, res?.kind, q, times[i + 1] - times[i], s.cut);
      f.setAttribute("aria-pressed", i === me.sel);
      f.title = `Shot ${i + 1}: ${framing || "the scene's framing"}${move ? ", " + move : ""}`;
      pic.innerHTML = frameSVG({ framing, kind: res?.kind, ratio: q, scenic: true }) + arrowSVG(move);
      pic.append(el("span", "no", String(i + 1)));
      f.append(pic, el("div", "cap", [framing ? SHORT[framingOf(framing)] : "", move.replace(/ shot$/, "")].filter(Boolean).join(" · ") || "—"));
      f.onclick = () => ((me.sel = i), paint(true));
      f.draggable = !me.raw;
      f.ondragstart = (e) => {
        source = i;
        e.dataTransfer.effectAllowed = "move";
        e.dataTransfer.setData("text/plain", `Shot ${i + 1}`);
      };
      f.ondragover = (e) => {
        if (source === null) return;
        e.preventDefault();
        f.classList.add("drop");
      };
      f.ondragleave = () => f.classList.remove("drop");
      f.ondragend = () => (source = null);
      f.ondrop = (e) => {
        if (source === null) return;
        e.preventDefault();
        f.classList.remove("drop");
        reorder(source, i);
      };
      strip.append(f);
    });
    const add = el("button", "vwma-frame add"), plus = el("div", "pic");
    add.type = "button";
    add.title = "Add a shot at the end: the web picks its framing and camera until you do";
    plus.append(icon("plus"));
    add.append(plus);
    add.onclick = () => {
      me.shots.forEach((s, i) => i && s.cut && (s.cut.at = null));
      me.shots.push({ cut: blank(1), lines: [] });
      me.sel = me.shots.length - 1;
      writeShots(0);
      paint(true);
    };
    strip.append(add);
    // the ruler: each shot's share of the clip; drag a cut to move it
    const ruler = el("div", "vwma-ruler"), bar = el("div", "bar");
    ruler.append(bar, Object.assign(el("span", "tc start", tc(0)), { style: "left:0" }), Object.assign(el("span", "tc end", tc(dur)), { style: "left:100%" }));
    me.shots.forEach((_, i) => {
      const seg = el("div", "seg");
      seg.style.width = ((times[i + 1] - times[i]) / dur) * 100 + "%";
      seg.setAttribute("aria-pressed", i === me.sel);
      seg.title = `Shot ${i + 1}: ${(times[i + 1] - times[i]).toFixed(1)} s`;
      seg.onclick = () => ((me.sel = i), paint(true));
      bar.append(seg);
      if (!i) return;
      const h = el("div", "cutat"), label = el("span", "tc", tc(times[i]));
      h.dataset.i = i;
      h.title = "Drag to move this cut";
      const place = (t) => ((h.style.left = label.style.left = (t / dur) * 100 + "%"), (label.textContent = tc(t)));
      place(times[i]);
      h.onpointerdown = (e) => {
        e.preventDefault();
        h.setPointerCapture(e.pointerId);
        h.classList.add("drag");
        me.dragging = true;
        const box = ruler.getBoundingClientRect();
        let t = times[i];
        h.onpointermove = (ev) => {
          t = Math.round(Math.min(times[i + 1] - 0.5, Math.max(times[i - 1] + 0.5, ((ev.clientX - box.left) / box.width) * dur)) * 10) / 10;
          place(t);
        };
        h.onpointerup = () => {
          h.onpointermove = h.onpointerup = null;
          me.dragging = false;
          pinTimes(res);
          cutOf(i).at = t;
          writeShots(0);
          paint(true);
        };
      };
      ruler.append(h, label);
    });
    reel.body.replaceChildren(line, strip, ruler);
    monitor.player.update({ source: referenceUrl, times, index: me.sel, shots: me.shots, res,
      select: (index) => { me.sel = index; paint(true); } });
    const selected = strip.children[me.sel];
    if (selected) strip.scrollLeft = selected.offsetLeft - strip.firstChild.offsetLeft - (strip.clientWidth - selected.offsetWidth) / 2;
  }
  function paintShot() {
    const res = host.res(), n = me.shots.length, i = me.sel, s = me.shots[i], dur = res?.seconds || 10;
    const times = (res?.shot_times?.length === n ? res.shot_times : me.shots.map((_, k) => (dur * k) / n)).concat(dur);
    shotSec.head.replaceChildren(`Shot ${i + 1}`, el("small", "", `${tc(times[i])} to ${tc(times[i + 1])}`));
    const body = [];
    if (me.raw) {
      const ta = el("textarea", "vwma-beats");
      ta.dataset.raw = "1";
      ta.rows = Math.max(8, shotsToText(me.shots).split("\n").length + 1);
      ta.value = String(v("beats") || "").trim() ? v("beats") : shotsToText(me.shots);
      ta.oninput = () => set("beats", ta.value, 300);
      body.push(say("Every shot, as text."), ta,
        el("p", "vwma-help", BEATS_HELP + "\n\nshot: full shot of S1, arc shot, slow     the first shot's framing and camera\ncut: close-up of S1, push in, slow     a new shot\ncut 6.5: wide shot, fade               at 6.5 seconds, with a fade\ncut: ?                                 the web picks"));
    } else {
      const c = s.cut || blank(i), rc = res?.shot_cuts?.[i] || {};
      const framing = c.framing || rc.framing || "", move = c.move || rc.move || "";
      const mine = (key) => (res?.planned || (c.auto && !c[key]) ? "auto" : "locked");
      const edit = (key, val) => ((cutOf(i)[key] = val), key === "move" || key === "framing" ? (cutOf(i).auto = false) : 0, writeShots(0), paint(true));
      const small = (anchor, title, key, items) =>
        listPicker({ anchor, title, own: false, search: false, items: items.map(([t, label]) => ({ t, label, on: (c[key] || "") === t })), onPick: (it) => edit(key, it.t) });
      const framingTok = tok(framing ? an(framing) : "the scene's framing", framing ? mine("framing") : "ghost", "What the frame holds", (a) =>
        listPicker({ anchor: a, current: framing, title: "Framing", placeholder: "Search, or type your own: close-up of S1's hands",
          actions: i && !res?.planned ? [{ label: "Let the web pick", icon: "web", run: () => ((cutOf(i).framing = ""), (cutOf(i).auto = true), writeShots(0), paint(true)) }] : [],
          items: (graph.lists.framing || []).flatMap((o) => [{ t: o.t + " of S1", on: framing === o.t + " of S1" }, { t: o.t, on: framing === o.t }]),
          onPick: (it, words) => edit("framing", (it ? it.t : words).replace(/,/g, " ").trim()) }), `framing${i}`);
      const moveTok = tok(move || "no camera move", move ? mine("move") : "ghost", "How the camera moves in this shot", (a) =>
        listPicker({ anchor: a, title: "Camera move", own: false, placeholder: "Search",
          items: [{ t: "", label: "no camera move", on: !move }, ...MOVES.map((t) => ({ t, on: t === move }))], onPick: (it) => edit("move", it.t) }), `move${i}`);
      const speedTok = tok(c.speed === "slow" ? "slowly" : c.speed === "fast" ? "quickly" : "pace", c.speed ? mine("speed") : "ghost", "How fast the camera moves", (a) =>
        small(a, "Camera pace", "speed", [["", "as it comes"], ["slow", "slowly"], ["fast", "quickly"]]), `speed${i}`);
      const amountTok = tok(c.amount ? `by a ${c.amount} amount` : "amount", c.amount ? mine("amount") : "ghost", "How far the camera moves", (a) =>
        small(a, "Camera amount", "amount", [["", "as it comes"], ["small", "by a small amount"], ["large", "by a large amount"]]), `amount${i}`);
      let line;
      if (!i) line = say("Opens on ", framingTok, ". Camera: ", moveTok, " ", speedTok, " ", amountTok, ".");
      else {
        const at = el("input", "vwma-at");
        at.type = "number";
        at.step = 0.1;
        at.min = 0;
        at.value = c.at ?? "";
        at.placeholder = times[i].toFixed(1);
        at.title = "When this shot begins, in seconds. Empty: an even share of the clip.";
        at.setAttribute("aria-label", "Cut time in seconds");
        at.onchange = () => ((cutOf(i).at = at.value === "" ? null : Number(at.value)), writeShots(0), paint(true));
        const trans = TRANS.find(([t]) => t === (c.trans || ""))?.[1] || "cuts";
        line = say("At ", at, " s the camera ", tok(trans, c.trans ? mine("trans") : "locked", "How this shot begins", (a) => small(a, "How it begins", "trans", TRANS)), ` to `, framingTok,
          ". Camera: ", moveTok, " ", speedTok, " ", amountTok, ".");
      }
      if (root.classList.contains("director")) {
        const camera = el("div", "vd-camera");
        const controls = [...line.querySelectorAll("input,.vw-tok")];
        const labels = [...(i ? ["Start (s)", "Transition"] : []), "Framing", "Movement", "Speed", "Travel"];
        framingTok.textContent = framing || "Scene";
        speedTok.textContent = c.speed || "Default";
        amountTok.textContent = c.amount || "Default";
        controls.forEach((control, k) => {
          const item = el("div");
          item.append(el("span", "", labels[k]), control);
          camera.append(item);
        });
        line = camera;
      }
      const ta = el("textarea", "vwma-beats");
      ta.rows = Math.max(2, s.lines.length + 1);
      ta.value = s.lines.join("\n");
      ta.placeholder = "What happens in this shot, one beat a line:  S1 turns toward the camera";
      ta.setAttribute("aria-label", `Beats of shot ${i + 1}`);
      ta.oninput = () => ((s.lines = ta.value.split("\n")), writeShots());
      const insert = beatTools({ shots: me.shots, index: i, res, graph,
        commit: () => { writeShots(0); paint(true); } });
      body.push(line, insert, ta);
      if (me.help) body.push(el("p", "vwma-help", BEATS_HELP));
    }
    const swap = (d) => () => reorder(i, i + d);
    const tools = el("div", "vwma-tools");
    if (!me.raw)
      tools.append(button("Earlier", "left", "Move this shot earlier", swap(-1), "quiet"), button("Later", "right", "Move this shot later", swap(1), "quiet"),
        button("Duplicate", "copy", "A copy of this shot, right after it", () => {
          me.shots.forEach((x) => x.cut && (x.cut.at = null));
          me.shots.splice(i + 1, 0, clone({ ...s, cut: { ...(s.cut || blank(1)), at: null } }));
          me.sel = i + 1;
          writeShots(0);
          paint(true);
        }, "quiet"),
        button(n > 1 ? "Delete" : "Clear", "trash", n > 1 ? "Delete this shot" : "Clear this shot", () => {
          me.shots.forEach((x) => x.cut && (x.cut.at = null));
          if (n > 1) me.shots.splice(i, 1);
          else me.shots = [{ cut: null, lines: [] }];
          writeShots(0);
          paint(true);
        }, "quiet"),
        button(me.help ? "Hide help" : "How beats work", "", "The beats grammar", () => ((me.help = !me.help), paint(true)), "quiet"));
    tools.append(button(me.raw ? "Back to shots" : "All shots as text", "text", "Every shot's lines as one text, as the node keeps them", () => ((me.raw = !me.raw), (me.shots = null), paint(true)), "quiet"));
    body.push(tools);
    if (res?.planned && !me.raw) body.push(el("p", "vwma-note", "The web planned this reel. Editing a shot keeps the sequence for future takes."));
    shotSec.body.replaceChildren(...body);
  }

  // ----- more -----
  const more = el("details", "vwma-more");
  const sum = el("summary");
  sum.append(icon("more"), "More controls");
  const grid = el("div", "grid"), moreInputs = {};
  for (const [name, label, tip] of [
    ["fill", "the web fills", "How much the web fills: every phrase, only those something links to, or none"],
    ["move_speed", "camera pace", "With no reel and no beats: the one shot's camera pace"],
    ["move_amount", "camera amount", "With no reel and no beats: the one shot's camera amount"],
    ["sections", "add to a section", "+soundscape: A door creaks.   =music: A lone cello.   (description, soundscape, music; in reference to video also definitions, summary, retention)"],
    ["weights", "weights", "neon=3, fog=0.5   options with these words are picked more or less often"],
    ["ban", "never pick", "rain, crowd   options with these words are never picked"],
  ]) {
    const w = W(node, name);
    if (!w) continue;
    let input;
    if (Array.isArray(w.options?.values)) {
      input = el("select");
      for (const o of w.options.values) input.append(new Option(o, o));
      input.onchange = () => set(name, input.value);
    } else {
      input = el(name === "sections" ? "textarea" : "input", "vwma-in");
      input.placeholder = tip;
      input.oninput = () => ((w.value = input.value), change(300));
      input.onchange = () => setW(node, name, input.value);
    }
    input.title = tip;
    input.dataset.n = name;
    moreInputs[name] = input;
    grid.append(el("label", "", label), input);
  }
  more.append(sum, grid);

  // ----- the result -----
  const out = el("aside", "vwma-out"), tabs = el("div", "vwma-tabs"), stat = el("div", "vwma-stat"), text = el("div", "vwma-text");
  out.append(tabs, stat, text);
  function paintOut() {
    const res = host.res(), err = host.error(), n = res?.notes?.length || 0;
    tabs.replaceChildren();
    for (const [id, label] of [["prompt", "Prompt"], ["why", "Why"], ["warn", n ? `${n} note${n === 1 ? "" : "s"}` : "No notes"]]) {
      const t = el("button", "vwma-tab" + (id === "warn" && n ? " warn" : ""));
      t.type = "button";
      t.dataset.tab = id;
      if (id === "warn") t.append(icon(n ? "warn" : "check"));
      t.append(label);
      t.setAttribute("aria-selected", me.tab === id);
      t.onclick = () => ((me.tab = id), paintOut());
      tabs.append(t);
    }
    const copy = button("Copy", "copy", "Copy the prompt", () => navigator.clipboard?.writeText(res?.prompt || "").then(() => (copy.lastChild.textContent = "Copied")), "quiet");
    tabs.append(el("span", "vwma-grow"), copy);
    stat.textContent = res ? `${res.prompt.split(/\s+/).length} words · ${res.shots} shot${res.shots === 1 ? "" : "s"} · ${res.seconds} s` : "";
    text.replaceChildren();
    if (err) text.append(el("span", "vwm-err", err));
    else if (!res) text.textContent = "…";
    else if (me.tab === "why") text.textContent = res.why;
    else if (me.tab === "warn") n ? text.append(...res.notes.map((x) => el("span", "n", x))) : (text.textContent = "Nothing to note: the checker found no problems.");
    else {
      // the prompt, with each shot a block you can click, and what changed since the last look lit for a moment
      const said = new Set();
      let sec = "";
      const sentences = (chunk, into) => {
        for (const part of chunk.split(/(?<=[.!?])\s+/)) {
          const sp = el("span", me.said && !me.said.has(part) ? "new" : "", part + " ");
          said.add(part);
          into.append(sp);
        }
      };
      for (const line of res.prompt.split("\n")) {
        const m = line.match(/^([a-z_]+):\s*(.*)$/);
        if (m) text.append(el("h4", "", m[1] + ":")), (sec = m[1]);
        const rest = m ? m[2] : line;
        if (!rest.trim()) continue;
        // only the description is cut into shots; "[Shot 2]" elsewhere is a mention
        for (const part of /description$/.test(sec) ? rest.split(/(?=\[Shot \d+\])/) : [rest]) {
          const k = /description$/.test(sec) && part.match(/^\[Shot (\d+)\]\s*/);
          if (!k) {
            const p = el("span");
            sentences(part, p);
            text.append(p, "\n");
            continue;
          }
          const block = el("span", "shot"), i = Number(k[1]) - 1;
          block.dataset.i = i;
          block.setAttribute("aria-current", i === me.sel);
          block.append(el("b", "", `[Shot ${k[1]}] `));
          sentences(part.slice(k[0].length), block);
          block.onclick = () => { if (!selecting(block)) { me.sel = i; paint(true); } };
          text.append(block);
        }
      }
      me.said = said;
    }
  }

  const sheet = el("div", "vwma-sheet");
  sheet.append(clip, cast, scene, more);
  const monitor = studioLayout({ root, top, sheet, reel, shotSec, out, redraw: () => paint(true) });
  me.inspect = monitor.player.panel;
  const presets = presetBrowser(root, host.payload, name => {
    me.raw = false;
    me.sel = 0;
    setW(node, "beats", "");
    set("reel", name);
    me.inspect("Shot");
  });
  reel.head.append(presets.open);

  function paint(force) {
    // typing in a section leaves that section as it is, so the caret stays; everything else follows the preview
    const typing = (sec) => !force && sec.contains(document.activeElement) && /^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName)
      && document.activeElement.type !== "range";
    const res = host.res();
    for (const b of modeSeg.children) b.setAttribute("aria-pressed", v("mode") === b.dataset.v);
    if (document.activeElement !== seed) seed.value = v("seed");
    paintClip();
    if (!typing(cast)) paintCast();
    else for (const c of me.cards.values()) c.sync();
    paintScene();
    if (!typing(shotSec) && !me.dragging) {
      // the shots follow each new result; between results they are what you just did to them
      if (!me.shots || res !== me.from) (me.shots = clone(res?.shot_texts || [{ cut: null, lines: String(v("beats") || "").split("\n") }])), (me.from = res);
      paintReel();
      paintShot();
    }
    for (const [name, input] of Object.entries(moreInputs)) if (document.activeElement !== input) input.value = v(name) ?? "";
    paintOut();
    me.lab?.paint();
  }
  me.paint = paint;

  function close() {
    monitor.player.stop();
    presets.dialog.close();
    me.lab?.close();
    closePop();
    for (const c of me.cards.values()) c.destroy();
    root.remove();
    document.removeEventListener("keydown", onKey, true);
    host.app = null;
    comfy.graph?.setDirtyCanvas?.(true, true);
  }
  me.close = close;
  function onKey(e) {
    if (!root.isConnected) return;
    if (e.key !== "Escape" || popOpen()) return;
    if (me.lab?.active() || presets.dialog.open) return;
    e.stopPropagation();
    e.preventDefault();
    if (!monitor.escape()) close();
  }
  document.addEventListener("keydown", onKey, true);
  root.addEventListener("keydown", (e) => e.stopPropagation()); // ComfyUI's shortcuts stay out of the app
  document.body.append(root);
  paint(true);
  change(0);
  return me;
}
