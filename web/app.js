// The app: the H3 Prompt node's editor, opened full-window over ComfyUI from the node's card ("Edit prompt").
// Everything the node can do is here, with room: the clip (seconds, ratio, megapixels), the cast (Subject and Reference
// nodes of the chain, edited in place, added and removed), the scene as chips (best fits first, clashes greyed), the
// shots and their beats, and the prompt, why and warnings beside it all, live. It edits the node's own widgets, so the
// workflow, the API and a run see exactly what the app shows.
import { app as comfy } from "../../scripts/app.js";
import { AUTO, OFF, rank } from "./rank.js";
import { shotsToText } from "./shots.js";
import { W, chainNodes, closePop, css, el, listPicker, popOpen, setW, subjectCard } from "./ui.js";

const CSS = `
.vwma{position:fixed;inset:0;z-index:9000;display:flex;flex-direction:column;background:var(--bg-color,#18191b);color:var(--input-text,#ddd);
  font:13px/1.4 system-ui,sans-serif}
.vwma *{box-sizing:border-box}
.vwma button,.vwma select,.vwma input,.vwma textarea{font:inherit;color:inherit;background:var(--comfy-input-bg,#222);
  border:1px solid var(--border-color,#444);border-radius:7px;padding:4px 9px;min-width:0}
.vwma button{cursor:pointer}
.vwma button:hover{border-color:#8ab}
.vwma textarea{font:12px/1.45 ui-monospace,Menlo,Consolas,monospace;resize:vertical;width:100%}
.vwma-top{display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:8px 14px;border-bottom:1px solid var(--border-color,#444);
  background:var(--comfy-menu-bg,#202124)}
.vwma-title{font-weight:700;margin-right:6px}
.vwma-title b{color:#8ab4f8}
.vwma-seg{display:inline-flex;border:1px solid var(--border-color,#444);border-radius:7px;overflow:hidden}
.vwma-seg button{border:0;border-radius:0;background:transparent;opacity:.7}
.vwma-seg button[aria-pressed=true]{background:#2c3e50;opacity:1}
.vwma-seed{width:92px}
.vwma-grow{flex:1}
.vwma-done{background:#2d4a33!important;border-color:#4a7!important;font-weight:600}
.vwma-main{flex:1;min-height:0;display:grid;grid-template-columns:minmax(0,1.3fr) minmax(340px,.7fr)}
.vwma-left{overflow:auto;padding:12px 14px 40px;display:flex;flex-direction:column;gap:12px}
.vwma-right{min-height:0;display:flex;flex-direction:column;gap:6px;padding:12px 14px;border-left:1px solid var(--border-color,#444);
  background:var(--comfy-menu-bg,#202124)}
.vwma-sec{border:1px solid var(--border-color,#444);border-radius:10px;padding:10px 12px;background:var(--comfy-menu-bg,#202124)}
.vwma-sec>h3{margin:0 0 8px;font-size:13px;display:flex;gap:8px;align-items:baseline}
.vwma-sec>h3 small{font-weight:400;opacity:.6}
.vwma-sec>h3 .vwma-grow+button{font-weight:400}
.vwma-clip{display:grid;grid-template-columns:86px 1fr auto;gap:8px 10px;align-items:center}
.vwma-clip label{opacity:.7}
.vwma-clip input[type=range]{padding:0;width:100%}
.vwma-clip output{font-variant-numeric:tabular-nums;min-width:150px;text-align:right}
.vwma-chips{display:flex;flex-wrap:wrap;gap:4px}
.vwma-chip{border-radius:14px!important;padding:2px 10px!important;white-space:nowrap}
.vwma-chip[data-s=locked]{background:#2d4a33!important;border-color:#4a7!important;font-weight:600}
.vwma-chip[data-s=auto]{border-style:dashed!important;border-color:#8ab4f8!important;font-style:italic}
.vwma-chip.more{opacity:.65}
.vwma-chip .dot{color:#7fb98a;font-size:10px;margin-left:4px}
.vwma-row{display:grid;grid-template-columns:24px 108px 1fr;gap:6px 8px;align-items:start;padding:4px 0;border-top:1px dashed var(--border-color,#333)}
.vwma-row:first-of-type{border-top:0}
.vwma-row[data-s=off] .vwma-chips{opacity:.35}
.vwma-row .k{opacity:.75;padding-top:3px}
.vwma-row .why{grid-column:3;opacity:.55;font-size:11.5px;margin-top:-2px}
.vwma-st{width:24px;height:24px;padding:0!important}
.vwma-st[data-s=locked]{background:#2d4a33!important;border-color:#4a7!important}
.vwma-st[data-s=off]{opacity:.55}
.vwma-group{font-size:11px;letter-spacing:.06em;text-transform:uppercase;opacity:.5;margin:8px 0 2px}
.vwma-cast{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:10px}
.vwma-card{border:1px solid var(--border-color,#444);border-radius:8px;padding:8px;background:var(--bg-color,#18191b);display:flex;flex-direction:column;gap:6px}
.vwma-card .rm{align-self:flex-end;padding:0 8px!important;opacity:.65;font-size:11.5px}
.vwma-card .vwms{height:auto}
.vwma-note{opacity:.75}
.vwma-refs{display:grid;grid-template-columns:88px 1fr 1fr 1fr 28px;gap:5px 6px;align-items:center;margin-top:8px}
.vwma-refs b{color:#8ab4f8;font-weight:600}
.vwma-shot{border:1px solid var(--border-color,#444);border-radius:8px;padding:8px;margin-bottom:8px;background:var(--bg-color,#18191b)}
.vwma-shot-head{display:grid;grid-template-columns:auto 1.6fr 1fr auto auto auto auto;gap:6px;align-items:center;margin-bottom:6px}
.vwma-shot-head b{color:#8ab4f8;white-space:nowrap}
.vwma-shot-head .at{width:64px}
.vwma-shot-tools{display:flex;gap:4px;justify-content:flex-end;margin-top:4px}
.vwma-shot-tools button{padding:1px 8px}
.vwma-help{opacity:.6;font-size:11.5px;white-space:pre-wrap;margin:6px 0 0}
.vwma-more{display:grid;grid-template-columns:120px 1fr;gap:6px 8px;align-items:center}
.vwma-more label{opacity:.7}
.vwma-tabs{display:flex;gap:2px;align-items:center;border-bottom:1px solid var(--border-color,#444)}
.vwma-tab{border:0!important;border-radius:6px 6px 0 0!important;background:transparent!important;opacity:.65}
.vwma-tab[aria-selected=true]{opacity:1;background:var(--comfy-input-bg,#222)!important}
.vwma-tab.warn{color:#e9b44c}
.vwma-stat{opacity:.75;font-variant-numeric:tabular-nums}
.vwma-out{flex:1 1 auto;min-height:0;overflow:auto;white-space:pre-wrap;word-break:break-word;margin:0;padding:8px 10px;border-radius:8px;
  background:var(--bg-color,#141414);font:12px/1.5 ui-monospace,Menlo,Consolas,monospace;user-select:text}
.vwma-out .h{color:#8ab4f8;font-weight:600}
.vwma-out .s{color:#e9b44c}
@media (max-width:900px){.vwma-main{grid-template-columns:1fr;overflow:auto}.vwma-left{overflow:visible}.vwma-right{border-left:0;min-height:420px}}
`;
const ICON = { auto: "✦", locked: "🔒", off: "⦸" };
const TIP = { auto: "auto: the web fills it", locked: "locked: your pick always wins", off: "off: nothing is written" };
const GROUPS = [
  ["Where and when", ["place", "time", "weather", "light", "mood"]],
  ["Look", ["style"]],
  ["Camera (the first shot's; a shot below can set its own)", ["framing", "lens", "move"]],
  ["Who and what", ["subject", "action"]],
  ["Sound", ["ambience", "music"]],
];
const CHIPS = 7; // how many of the best fits a field shows before "more"
const MOVES = ["static shot", "push in", "pull out", "zoom in", "zoom out", "pan left", "pan right", "truck left", "truck right", "tilt up",
  "tilt down", "pedestal up", "pedestal down", "arc shot", "tracking shot", "pov", "shake slightly", "shake strongly", "roll clockwise",
  "roll counterclockwise"];
const WEB = "✦ the web picks";
const BEATS_HELP = `One beat a line, in order:   S1 opens the door slowly  ·  while S2 watches  ·  then / while / as / until / and / . (new sentence)
camera: push in, slow, small  ·  sound: a kettle whistles  ·  S1 ?  (the web picks an action)`;

export function stateOf(node, f) {
  const text = W(node, f + "_text")?.value?.trim();
  const v = W(node, f)?.value;
  if (text) return ["locked", text];
  if (v === OFF) return ["off", ""];
  if (v === AUTO || v == null) return ["auto", ""];
  return ["locked", v];
}

export function lockedPicks(node, graph) {
  const p = {};
  for (const f of graph.order) {
    const [s, v] = stateOf(node, f);
    if (s === "locked") p[f] = v;
  }
  return p;
}

export function openApp(node, graph, host) {
  // host: {res(), error(), schedule(ms), showcase}: the node card's live preview, shared with the app
  css("vwm-app-css", CSS);
  if (host.app) return host.app;
  const root = el("div", "vwma");
  root.setAttribute("role", "dialog");
  root.setAttribute("aria-label", "visual-word-magic: H3 prompt");
  const me = { root, tab: "prompt", cards: new Map(), shots: null, rawBeats: false };
  host.app = me;
  const change = (ms = 0) => host.schedule(ms);
  const set = (name, value, ms = 0) => (setW(node, name, value), change(ms));
  const v = (name) => W(node, name)?.value;
  const btn = (label, title, onclick, cls) => {
    const b = el("button", cls || "", label);
    b.title = title || "";
    b.onclick = onclick;
    return b;
  };
  const seg = (name, values, labels) => {
    const s = el("span", "vwma-seg");
    for (const val of values) {
      const b = btn(labels?.[val] || val, "", () => (set(name, val), paint(true)));
      b.dataset.v = val;
      s.append(b);
    }
    s.sync = () => [...s.children].forEach((b) => b.setAttribute("aria-pressed", String(v(name)) === b.dataset.v));
    return s;
  };

  // ----- top bar -----
  const top = el("div", "vwma-top");
  const title = el("span", "vwma-title");
  title.append(el("b", "", "✦ "), "visual-word-magic");
  const modeSeg = seg("mode", W(node, "mode")?.options?.values || ["t2va", "ref2va"], { t2va: "text → video", ref2va: "reference → video" });
  const fillSeg = seg("fill", W(node, "fill")?.options?.values || ["full", "light", "none"]);
  fillSeg.title = "How much the web fills the auto fields";
  const seed = el("input", "vwma-seed");
  seed.type = "number";
  seed.min = 0;
  seed.title = "The seed: the same seed gives the same take";
  seed.onchange = () => set("seed", Math.max(0, Math.floor(Number(seed.value) || 0)));
  const take = btn("🎲 New take", "Next seed: every auto field picks again; locked ones stay", () => set("seed", (Number(v("seed")) || 0) + 1));
  const keep = btn("🔒 Keep take", "Lock every auto field to what it shows now", () => {
    const res = host.res();
    const isOption = (f, val) => (graph.lists[f] || []).some((o) => o.t === val);
    for (const f of graph.order) if (stateOf(node, f)[0] === "auto" && isOption(f, res?.values?.[f])) setW(node, f, res.values[f]);
    change();
    paint(true);
  });
  const free = btn("✦ Free all", "Every field back to auto (your own words are cleared)", () => {
    for (const f of graph.order) setW(node, f + "_text", ""), setW(node, f, AUTO);
    change();
    paint(true);
  });
  const done = btn("Done", "Back to the graph (Esc)", () => close(), "vwma-done");
  top.append(title, modeSeg, take, seed, keep, free, el("span", "", "fill"), fillSeg, el("span", "vwma-grow"), done);

  // ----- sections -----
  const section = (name, hint) => {
    const s = el("section", "vwma-sec");
    const h = el("h3", "", name);
    if (hint) h.append(el("small", "", hint));
    s.head = h;
    s.body = el("div");
    s.append(h, s.body);
    return s;
  };
  const clip = section("Clip", "how long, what shape, how many pixels");
  const cast = section("Cast", "who is in it and what keeps their look");
  const scene = section("Scene", "click a chip to lock it; the dashed one is what the web picked");
  const shots = section("Shots and beats", "what happens, in order; each shot has its framing and camera");
  const more = section("More", "camera pace, extra lines, weights");
  const left = el("div", "vwma-left");
  left.append(clip, cast, scene, shots, more);

  // clip
  const range = (name, min, max, step) => {
    const r = el("input");
    r.type = "range";
    Object.assign(r, { min, max, step });
    r.oninput = () => set(name, Number(r.value), 120);
    return r;
  };
  const secR = range("seconds", 1, 15, 0.5), secOut = el("output");
  const mpR = range("megapixels", 0.1, 1, 0.1), mpOut = el("output");
  const ratios = el("div", "vwma-chips");
  for (const r of W(node, "aspect_ratio")?.options?.values || []) {
    const b = btn(r.split(" ")[0], r, () => (set("aspect_ratio", r), paintClip()), "vwma-chip");
    b.dataset.v = r;
    ratios.append(b);
  }
  const grid = el("div", "vwma-clip");
  grid.append(el("label", "", "seconds"), secR, secOut, el("label", "", "ratio"), ratios, el("span"), el("label", "", "megapixels"), mpR, mpOut);
  clip.body.append(grid);
  function paintClip() {
    const res = host.res();
    if (document.activeElement !== secR) secR.value = v("seconds");
    if (document.activeElement !== mpR) mpR.value = v("megapixels");
    secOut.textContent = res ? `${Number(v("seconds"))} s → ${res.frames} frames (${res.seconds} s)` : "";
    mpOut.textContent = res ? `${Number(v("megapixels")).toFixed(1)} MP → ${res.width}×${res.height}` : "";
    for (const b of ratios.children) b.dataset.s = b.dataset.v === v("aspect_ratio") ? "locked" : "";
  }

  // cast: the Subject and Reference nodes of the chain
  function addToChain(type, input, setup) {
    const g = node.graph;
    const n = window.LiteGraph.createNode(type);
    const chain = chainNodes(node, input);
    const last = chain[chain.length - 1];
    n.pos = [node.pos[0] - 420 - (input === "refs" ? 400 : 0), node.pos[1] + chain.length * (input === "refs" ? 190 : 720)];
    g.add(n);
    setup?.(n);
    if (last) last.connect(0, n, n.inputs.findIndex((x) => x.name === input));
    n.connect(0, node, node.inputs.findIndex((x) => x.name === input));
    setTimeout(() => (change(), paint(true)), 60); // its card is built when the node is created
  }
  function removeFromChain(n, input) {
    const up = n.getInputNode?.(n.inputs.findIndex((x) => x.name === input));
    const targets = (n.outputs?.[0]?.links || []).map((id) => n.graph.links[id] ?? n.graph.links.get?.(id)).filter(Boolean)
      .map((l) => [n.graph.getNodeById(l.target_id), l.target_slot]);
    n.graph.remove(n);
    if (up) for (const [t, slot] of targets) up.connect(0, t, slot);
    change();
    paint(true);
  }
  function paintCast() {
    const subs = chainNodes(node, "subjects"), refs = chainNodes(node, "refs");
    const res = host.res(), ref = v("mode") === "ref2va";
    const wrap = el("div", "vwma-cast");
    for (const [n, c] of me.cards) if (!subs.includes(n)) c.destroy(), me.cards.delete(n);
    for (const n of subs) {
      if (!me.cards.has(n)) me.cards.set(n, subjectCard(n, graph));
      const card = el("div", "vwma-card");
      card.append(me.cards.get(n).root, btn("✕ remove", "Remove this subject (its node is deleted)", () => removeFromChain(n, "subjects"), "rm"));
      wrap.append(card);
    }
    if (!subs.length) {
      const s1 = res?.subjects?.[0];
      const card = el("div", "vwma-card vwma-note");
      card.textContent = ref
        ? "S1 is whoever Picture 1 shows, kept whole (fully_preserved). Lock the subject field in Scene to name them (\"robot\"), or give S1 its own card to place them, change a part of their look or pick another picture."
        : `S1 is ${s1?.noun ? "the " + s1.noun : "the subject"} from Scene. Give S1 its own card to describe their look.`;
      wrap.append(card);
    }
    const tools = el("div", "vwma-chips");
    tools.style.marginTop = "8px";
    if (subs.length < 3)
      tools.append(btn(subs.length ? `+ Add S${subs.length + 1}` : "+ Give S1 a card", "Adds an H3 Subject node to the chain", () =>
        addToChain("VWMSubject", "subjects", (n) => !subs.length && ref && setW(n, "source", "Picture 1"))));
    tools.append(btn("+ Add a reference", "Adds an H3 Reference node: a picture, a video or an audio file, numbered as ComfyUI's H3 reference node numbers its sockets", () => addToChain("VWMReference", "refs")));
    const rows = el("div", "vwma-refs");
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
      const label = el("b", "", kind === "audio" ? "Audio" : `${kind[0].toUpperCase()}${kind.slice(1)} ${count[kind]}`);
      rows.append(label, sel("role", true), sel(kind === "video" ? "soundtrack" : "voice_of", kind !== "picture"), sel("layer", kind === "audio"),
        btn("✕", "Remove this reference (its node is deleted)", () => removeFromChain(n, "refs")));
    }
    const note = el("div", "vwma-note");
    note.style.marginTop = "6px";
    note.textContent = !ref ? (refs.length ? "References are written in reference → video only." : "")
      : refs.length ? "Connect the same pictures, videos and audio, in this order, to ComfyUI's MiniMax H3 Reference to Video node."
        : "No Reference node: Picture 1 is taken to be a picture of S1. Connect it to ref_image_0 of the H3 Reference to Video node.";
    cast.body.replaceChildren(wrap, tools, ...(refs.length ? [rows] : []), note);
    for (const c of me.cards.values()) c.sync();
  }

  // scene: the web, as chips
  function pick(f, anchor) {
    const others = { ...(host.res()?.values || {}), ...lockedPicks(node, graph) };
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
        change();
        paint(true);
      },
    });
  }
  function paintScene() {
    const res = host.res();
    const all = { ...(res?.values || {}), ...lockedPicks(node, graph) };
    const body = el("div");
    for (const [name, fields] of GROUPS) {
      body.append(el("div", "vwma-group", name));
      for (const f of fields.filter((x) => graph.order.includes(x))) {
        const [s, val] = stateOf(node, f);
        const row = el("div", "vwma-row");
        row.dataset.s = s;
        row.dataset.f = f;
        const st = btn(ICON[s], TIP[s] + " (click to change)", () => {
          const shown = res?.values?.[f];
          if (s === "auto") (graph.lists[f] || []).some((o) => o.t === shown) ? setW(node, f, shown) : pick(f, st);
          else if (s === "locked") setW(node, f + "_text", ""), setW(node, f, OFF);
          else setW(node, f, AUTO);
          change();
          paint(true);
        }, "vwma-st");
        st.dataset.s = s;
        const chips = el("div", "vwma-chips");
        const shown = s === "locked" ? val : s === "auto" ? res?.values?.[f] || "" : "";
        const others = { ...all };
        delete others[f];
        const { fitting, hidden } = rank(graph, f, others);
        if (shown) {
          const c = btn(shown, s === "auto" ? "The web's pick: click to lock it" : "Locked: click to free it", () => {
            if (s === "auto" && (graph.lists[f] || []).some((o) => o.t === shown)) setW(node, f, shown);
            else if (s === "locked") setW(node, f + "_text", ""), setW(node, f, AUTO);
            change();
            paint(true);
          }, "vwma-chip");
          c.dataset.s = s;
          chips.append(c);
        }
        for (const [t, score] of fitting.filter(([t]) => t !== shown).slice(0, CHIPS)) {
          const c = btn(t, score > 0 ? "Fits what is picked: click to lock it" : "Click to lock it", () => (setW(node, f + "_text", ""), setW(node, f, t), change(), paint(true)), "vwma-chip");
          if (score > 0) c.append(el("span", "dot", "●".repeat(Math.min(3, Math.ceil(score)))));
          chips.append(c);
        }
        const rest = Math.max(0, fitting.length - CHIPS - (shown ? 1 : 0)) + hidden.length;
        const m = btn(rest > 0 ? `+${rest} · search · your own words` : "search · your own words",
          hidden.length ? `${hidden.length} clash with what is picked and are greyed in the list` : "", () => pick(f, m), "vwma-chip more");
        chips.append(m);
        row.append(st, el("span", "k", graph.labels[f] || f), chips);
        const unused = res?.unused?.[f];
        const why = unused ? "not written: " + unused : s === "auto" ? res?.why_of?.[f] : "";
        if (why) row.append(el("span", "why", (shown || unused ? "" : "empty: ") + why));
        body.append(row);
      }
    }
    scene.body.replaceChildren(body);
  }

  // shots and beats
  const blank = () => ({ framing: "", move: "", speed: "", amount: "", trans: "", extra: "", auto: true, at: null });
  const writeShots = (ms = 300) => set("beats", shotsToText(me.shots), ms);
  function paintShots() {
    const res = host.res();
    if (!me.shots) me.shots = JSON.parse(JSON.stringify(res?.shot_texts || [{ cut: null, lines: String(v("beats") || "").split("\n") }]));
    const body = el("div");
    const tools = el("div", "vwma-chips");
    tools.style.marginBottom = "8px";
    tools.append(
      btn("+ Add a shot", "A new shot after the last one: the web picks its framing and camera until you do", () => {
        me.shots.push({ cut: blank(), lines: [] });
        writeShots(0);
        paint(true);
      }),
      btn("★ Showcase reel", "Replace the beats with the highlight reel of S1: five shots, one view each", () => {
        if (String(v("beats") || "").trim() && !confirm("Replace the beats with the showcase reel of S1?")) return;
        me.shots = null;
        set("beats", host.showcase());
        paint(true);
      }),
      btn(me.rawBeats ? "Edit as cards" : "Edit as text", "The beats as one text, as the node keeps them", () => {
        me.rawBeats = !me.rawBeats;
        me.shots = null;
        paint(true);
      }),
    );
    body.append(tools);
    if (me.rawBeats) {
      const ta = el("textarea");
      ta.rows = Math.max(8, String(v("beats") || "").split("\n").length + 1);
      ta.value = v("beats") || "";
      ta.oninput = () => (me.shots = null, set("beats", ta.value, 300));
      body.append(ta, el("div", "vwma-help", BEATS_HELP + "\nshot: full shot of S1, arc shot, slow  ·  cut: close-up, push in  ·  cut 6.5: wide shot, fade  ·  cut: ?  (the web picks)"));
      shots.body.replaceChildren(body);
      return;
    }
    const n = me.shots.length, dur = res?.seconds || Number(v("seconds")) || 10;
    me.shots.forEach((s, i) => {
      const c = s.cut || (s.cut = i ? blank() : { ...blank(), auto: false });
      const card = el("div", "vwma-shot");
      const head = el("div", "vwma-shot-head");
      const sel = (key, values, title) => {
        const x = el("select");
        for (const [val, label] of values) x.append(new Option(label, val));
        x.title = title;
        x.value = c[key] ?? "";
        x.onchange = () => {
          if (key === "move") (c.auto = x.value === WEB), (c.move = x.value === WEB ? "" : x.value);
          else c[key] = x.value;
          writeShots(0);
        };
        return x;
      };
      const framing = el("input");
      framing.value = c.framing;
      framing.placeholder = i ? "framing: close-up of S1 (empty: the web picks)" : "framing of the first shot (empty: the Scene's framing)";
      framing.setAttribute("list", "vwma-framings");
      framing.oninput = () => ((c.framing = framing.value.replace(/,/g, " ").trim()), !c.framing && i && (c.auto = true), writeShots());
      const move = sel("move", [...(i ? [[WEB, WEB]] : []), ["", i ? "(no camera move)" : "(the Scene's camera move)"], ...MOVES.map((m) => [m, m])], "The camera move of this shot");
      if (i && c.auto && !c.move) move.value = WEB;
      const at = el("input", "at");
      at.type = "number";
      at.step = 0.1;
      at.min = 0;
      at.disabled = !i;
      at.value = i ? c.at ?? "" : 0;
      at.placeholder = i ? (dur * i / n).toFixed(1) : "0";
      at.title = i ? "When this shot begins, in seconds (empty: an even share of the clip)" : "The first shot begins at 0";
      at.oninput = () => ((c.at = at.value === "" ? null : Number(at.value)), writeShots());
      head.append(el("b", "", `Shot ${i + 1}`), framing, move,
        sel("speed", [["", "pace"], ["slow", "slow"], ["fast", "fast"]], "How fast the camera moves"),
        sel("amount", [["", "amount"], ["small", "small"], ["large", "large"]], "How far the camera moves"),
        i ? sel("trans", [["", "cut"], ["fade", "fade"], ["cross-dissolve", "cross-dissolve"], ["wipe", "wipe"]], "How this shot begins") : el("span"),
        at);
      const ta = el("textarea");
      ta.rows = Math.max(2, s.lines.length + 1);
      ta.value = s.lines.join("\n");
      ta.placeholder = "what happens in this shot, one beat a line:  S1 turns toward the camera";
      ta.oninput = () => ((s.lines = ta.value.split("\n")), writeShots());
      const t = el("div", "vwma-shot-tools");
      const move2 = (d) => () => {
        const j = i + d;
        if (j < 0 || j >= n) return;
        [me.shots[i], me.shots[j]] = [me.shots[j], me.shots[i]];
        for (const x of me.shots) if (x.cut) x.cut.at = null; // the times were of the old order
        writeShots(0);
        paint(true);
      };
      t.append(btn("↑", "Move this shot earlier", move2(-1)), btn("↓", "Move this shot later", move2(1)),
        btn("⧉", "Duplicate this shot", () => (me.shots.splice(i + 1, 0, JSON.parse(JSON.stringify({ ...s, cut: { ...c, at: null } }))), writeShots(0), paint(true))),
        btn("🗑", n > 1 ? "Delete this shot" : "Clear this shot", () => {
          if (n > 1) me.shots.splice(i, 1);
          else me.shots = [{ cut: null, lines: [] }];
          writeShots(0);
          paint(true);
        }));
      card.append(head, ta, t);
      body.append(card);
    });
    const dl = el("datalist");
    dl.id = "vwma-framings";
    for (const o of graph.lists.framing || []) dl.append(new Option(o.t), new Option(o.t + " of S1"));
    body.append(dl, el("div", "vwma-help", BEATS_HELP));
    shots.body.replaceChildren(body);
  }

  // more
  const moreGrid = el("div", "vwma-more");
  const moreInputs = {};
  for (const [name, label, tip] of [
    ["move_speed", "camera pace", "The first shot's camera move: slow or fast"],
    ["move_amount", "camera amount", "The first shot's camera move: small or large"],
    ["sections", "add to a section", "+soundscape: A door creaks.   =music: A lone cello.   (description, soundscape, music; in reference → video also definitions, summary, retention)"],
    ["weights", "weights", "neon=3, fog=0.5  (options with these words are picked more or less often)"],
    ["ban", "ban", "rain, crowd  (options with these words are never picked)"],
  ]) {
    const w = W(node, name);
    if (!w) continue;
    let input;
    if (Array.isArray(w.options?.values)) {
      input = el("select");
      for (const o of w.options.values) input.append(new Option(o, o));
      input.onchange = () => set(name, input.value);
    } else {
      input = el(name === "sections" ? "textarea" : "input");
      if (name === "sections") input.rows = 3;
      input.placeholder = tip;
      input.oninput = () => ((w.value = input.value), change(300));
      input.onchange = () => setW(node, name, input.value);
    }
    input.title = tip;
    moreInputs[name] = input;
    moreGrid.append(el("label", "", label), input);
  }
  more.body.append(moreGrid);

  // ----- the result -----
  const right = el("div", "vwma-right");
  const tabs = el("div", "vwma-tabs"), stat = el("div", "vwma-stat"), out = el("pre", "vwma-out");
  right.append(tabs, stat, out);
  function paintOut() {
    const res = host.res(), err = host.error();
    const n = res?.notes?.length || 0;
    tabs.replaceChildren();
    for (const [id, label] of [["prompt", "Prompt"], ["why", "Why"], ["warn", n ? `⚠ ${n}` : "✓ checks"]]) {
      const t = btn(label, "", () => ((me.tab = id), paintOut()), "vwma-tab" + (id === "warn" && n ? " warn" : ""));
      t.setAttribute("aria-selected", me.tab === id);
      tabs.append(t);
    }
    const copy = btn("Copy", "Copy the prompt", () => navigator.clipboard?.writeText(res?.prompt || "").then(() => (copy.textContent = "Copied")));
    copy.style.marginLeft = "auto";
    tabs.append(copy);
    stat.textContent = res ? `${res.width}×${res.height} · ${res.seconds} s · ${res.frames} frames · ${res.shots} shot${res.shots === 1 ? "" : "s"} · ${res.prompt.split(/\s+/).length} words` : "";
    out.replaceChildren();
    if (err) out.append(el("span", "vwm-err", err));
    else if (!res) out.textContent = "…";
    else if (me.tab === "why") out.textContent = res.why;
    else if (me.tab === "warn") out.textContent = n ? res.notes.map((x) => "• " + x).join("\n\n") : "No problems found.";
    else
      for (const line of res.prompt.split("\n")) {
        const m = line.match(/^([a-z_]+):(.*)$/);
        if (m) out.append(el("span", "h", m[1] + ":"));
        const rest = m ? m[2] : line;
        for (const part of rest.split(/(\[Shot \d+\])/)) out.append(/^\[Shot \d+\]$/.test(part) ? el("span", "s", part) : document.createTextNode(part));
        out.append(document.createTextNode("\n"));
      }
  }

  const main = el("div", "vwma-main");
  main.append(left, right);
  root.append(top, main);

  function paint(force) {
    // typing in a section leaves that section as it is, so the caret stays; everything else follows the preview
    const busy = (sec) => !force && sec.contains(document.activeElement) && /^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName)
      && document.activeElement.type !== "range";
    modeSeg.sync();
    fillSeg.sync();
    if (document.activeElement !== seed) seed.value = v("seed");
    paintClip();
    if (!busy(cast)) paintCast();
    else for (const c of me.cards.values()) c.sync();
    paintScene();
    if (!busy(shots)) {
      if (force || !shots.contains(document.activeElement)) me.shots = null;
      paintShots();
    }
    for (const [name, input] of Object.entries(moreInputs)) if (document.activeElement !== input) input.value = v(name) ?? "";
    paintOut();
  }
  me.paint = paint;

  function close() {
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
    e.stopPropagation();
    e.preventDefault();
    close();
  }
  document.addEventListener("keydown", onKey, true);
  root.addEventListener("keydown", (e) => e.stopPropagation()); // ComfyUI's shortcuts stay out of the app
  document.body.append(root);
  paint(true);
  change(0);
  return me;
}
