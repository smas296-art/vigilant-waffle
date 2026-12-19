// Editor history is scoped to the prompt node. ComfyUI owns graph edits.
import { shotsToText } from "./shots.js";
import { AUTO, button, css, el, post, setW, valuesOf } from "./ui.js";

export function attachLab(editor, node, host, payload) {
  const { root } = editor;
  const history = [JSON.stringify(valuesOf(node))];
  let cursor = 0;
  const undo = button("Undo", "", "Undo prompt edit", () => travel(-1), "quiet vwl-undo");
  const redo = button("Redo", "", "Redo prompt edit", () => travel(1), "quiet vwl-redo");
  root.querySelector(".vwma-take").before(undo, redo);
  function paint() {
    undo.disabled = !cursor;
    redo.disabled = cursor === history.length - 1;
  }
  function record() {
    const next = JSON.stringify(valuesOf(node));
    if (next === history[cursor]) return;
    history.splice(cursor + 1, Infinity, next);
    if (history.length > 51) history.shift();
    cursor = history.length - 1;
    paint();
  }
  function apply(prompt) {
    for (const [name, value] of Object.entries(prompt)) setW(node, name, value);
    host.schedule(0);
  }
  function travel(step) {
    cursor += step;
    apply(JSON.parse(history[cursor]));
    paint();
  }
  paint();
  // One compound action can synchronously change several widgets.
  const panel = comparison(editor, payload, apply);
  return { paint, changed: () => queueMicrotask(record), ...panel };
}
const CSS = `
.vwl-open{color:var(--vw-mine)}
.vwl{width:min(1520px,96vw);max-width:none;max-height:94dvh;margin:auto;padding:0;border:1px solid var(--vw-line);
 background:var(--vw-bg);color:var(--vw-ink);font:13px/1.5 var(--vw-sans);border-radius:12px;overscroll-behavior:contain}
.vwl::backdrop{background:rgb(0 0 0 / .68)}
.vwl .row,.vwl-locks,.vwl-fields{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.vwl .row{padding:14px 18px;border-bottom:1px solid var(--vw-line)}
.vwl .row strong{font:600 20px/1.2 var(--vw-sans);letter-spacing:-.5px;margin-right:auto}
.vwl .row label{display:flex;align-items:center;gap:10px}
.vwl input[type=range]{accent-color:var(--vw-mine);width:110px}
.vwl .vwl-settings{padding:16px 18px;display:grid;gap:12px;background:var(--vw-panel)}
.vwl small{font:600 11px/1.3 var(--vw-sans);letter-spacing:.09em;text-transform:uppercase;color:var(--vw-mute);min-width:96px}
.vwl .vw-btn[aria-pressed=true]{color:var(--vw-mine);border-color:currentColor}
.vwl-status{color:var(--vw-mute);padding:14px 18px}
.vwl-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,285px),1fr));gap:12px;padding:0 18px 18px}
.vwl-card{border:1px solid var(--vw-line);border-radius:8px;min-width:0;background:var(--vw-panel);overflow:hidden}
.vwl-card .row{padding:12px;gap:5px}
.vwl-card .row b{font:600 13px var(--vw-mono);margin-right:auto}
.vwl-card .vw-btn{font-size:12px;padding:7px 9px}
.vwl-card .vwl-mix{display:flex;gap:9px;text-align:left;white-space:normal;width:100%;border-radius:0;border:0;
 background:transparent;border-bottom:1px solid var(--vw-line);line-height:1.35}
.vwl-mix:not(:disabled):hover{background:var(--vw-raise)}
.vwl-mix span:last-child{margin-left:auto;color:var(--vw-mine)}
.vwl-card pre{padding:12px;font:12px/1.6 var(--vw-mono);white-space:pre-wrap;overflow-wrap:anywhere;margin:0;max-height:38vh;overflow:auto}
.vwl-card mark{background:color-mix(in srgb,var(--vw-web) 12%, transparent);color:var(--vw-web)}
.vwl-card details{padding:8px 12px;color:var(--vw-warn)}
`;

const preview = (body) => post("/vwm/preview", JSON.stringify(body));
const split = (s) => s.split(/(?=\[Shot \d+\])|(?<=\n)|(?<=[.!?])(?=\s)/);

function comparison(editor, payload, apply) {
  css("vwl-css", CSS);
  const { root } = editor;
  const open = button("Take Lab", "take", "Compare four prompts without rendering", start, "vwl-open");
  root.querySelector(".vwma-take").before(open);
  const dialog = el("dialog", "vwl");
  dialog.setAttribute("aria-label", "Take Lab");
  root.append(dialog);
  const bar = el("div", "row"), settings = el("div", "vwl-settings");
  const status = el("div", "vwl-status"), grid = el("div", "vwl-grid");
  status.setAttribute("role", "status");
  const strength = el("input"), level = el("label"), label = el("span");
  Object.assign(strength, { type: "range", min: 1, max: 3, value: 2 });
  strength.setAttribute("aria-label", "Variation strength");
  level.append(label, strength);
  const roll = button("Compare four", "take", "Preview four alternatives", () => compare(), "primary vwl-roll");
  const shelf = button("Favourites", "", "Saved in this editor session", () => show(favourites), "vwl-saved");
  bar.append(el("strong", "", "Take Lab"), level, roll, shelf, button("Back", "", "Back to Studio", () => dialog.close()));
  dialog.append(bar, settings, status, grid);
  const favourites = [], locked = new Set(), fields = new Set();
  let base, result, version = 0, offset, draft, engine, serial = 0;
  const current = () => JSON.stringify(payload()) === JSON.stringify(base);
  const compatible = (body) => JSON.stringify([body.subjects, body.refs]) === JSON.stringify([base.subjects, base.refs]);
  const say = (message) => { status.textContent = message; };
  dialog.onclose = () => { ++version; };
  function reset() {
    ++version;
    offset = 0;
    grid.replaceChildren();
    shelf.disabled = roll.disabled = !result;
    label.textContent = ["", "Subtle", "Balanced", "Experimental"][strength.value];
    say("Choose what to keep, then compare four prompts. No video will be queued.");
  }
  strength.oninput = reset;
  function toggle(set, key, name) {
    const b = button(name, "", `Keep ${name} in the next batch`, () => {
      if (set.has(key)) set.delete(key); else set.add(key);
      b.setAttribute("aria-pressed", set.has(key));
      reset();
    });
    b.setAttribute("aria-pressed", set.has(key));
    return b;
  }
  async function start() {
    base = payload();
    result = null;
    locked.clear();
    fields.clear();
    settings.replaceChildren();
    reset();
    dialog.showModal();
    const id = version;
    strength.disabled = true;
    say("Reading the current prompt…");
    try {
      const [data, mod] = await Promise.all([preview(base), import("./variations.js")]);
      if (id !== version) return;
      strength.disabled = false;
      result = data;
      engine = mod;
      controls();
      reset();
    } catch (e) { if (id === version) say(`Could not open Take Lab: ${e.message}`); }
  }
  function controls() {
    const shots = el("div", "vwl-locks"), scene = el("div", "vwl-fields");
    shots.append(el("small", "", "Keep shots"));
    result.shot_texts.forEach((s, i) => shots.append(toggle(locked, i, `Shot ${i + 1}`)));
    const selected = Math.min(editor.sel, result.shot_texts.length - 1);
    shots.append(button(`Shuffle shot ${selected + 1}`, "take", "Compare only this shot, then Mix it into your scene", () => {
      locked.clear();
      result.shot_texts.forEach((_, i) => { if (i !== selected) locked.add(i); });
      settings.replaceChildren();
      controls();
      compare();
    }, "vwl-solo"));
    scene.append(el("small", "", "Keep scene"));
    for (const [key, value] of Object.entries(result.values)) {
      if (!value || result.unused[key] || base.prompt[key] !== AUTO || base.prompt[key + "_text"]?.trim()) continue;
      if (!["light", "mood", "place", "weather", "time", "style", "lens", "music", "ambience", "move", "framing"].includes(key)) continue;
      const b = toggle(fields, key, key);
      b.title = value;
      scene.append(b);
    }
    settings.append(shots);
    if (scene.children.length > 1) settings.append(scene);
    settings.append(el("span", "", "Cast, references and your own scene choices stay fixed. Highlighted locks apply to this comparison."));
  }
  async function compare() {
    const id = ++version;
    grid.replaceChildren();
    shelf.disabled = roll.disabled = true;
    say("Planning four takes…");
    try {
      const input = structuredClone(base);
      for (const f of fields) input.prompt[f] = result.values[f];
      const takes = await engine.variants(input, result, new Set(locked), Number(strength.value), preview, offset);
      if (id !== version) return;
      offset += 4;
      for (const take of takes) take.number = ++serial;
      show(takes);
    } catch (e) { if (id === version) say(`Comparison failed: ${e.message}`); }
    finally { if (id === version) shelf.disabled = roll.disabled = false; }
  }
  function use(prompt) {
    if (!current()) return say("The workflow changed. Reopen Take Lab to compare again.");
    apply(prompt);
    editor.tab = "prompt";
    dialog.close();
  }
  function show(takes) {
    grid.replaceChildren();
    draft = result.shot_texts;
    say(takes.length ? "Amber highlights changed text. Use a whole take or mix individual shots into the current scene." : "No favourites yet. Save a take to keep it here until you leave Studio.");
    const mixed = new Map();
    const finish = button("Apply mix", "", "Keep the current scene and use the chosen shots", () =>
      use({ ...base.prompt, beats: shotsToText(draft) }), "primary vwl-finish");
    for (const take of takes) {
      const { body, res } = take;
      const card = el("article", "vwl-card"), head = el("div", "row");
      const save = button(favourites.includes(take) ? "Remove" : "Save", "", "Toggle favourite", () => {
        const i = favourites.indexOf(take);
        if (i < 0) favourites.push(take); else favourites.splice(i, 1);
        save.textContent = i < 0 ? "Remove" : "Save";
        if (takes === favourites) show(favourites);
      }, "quiet vwl-save");
      const choose = button("Use take", "", "Apply the complete prompt settings", () => use(body.prompt), "primary vwl-use");
      choose.disabled = !compatible(body);
      head.append(el("b", "", `Take ${take.number}`), save, choose);
      card.append(head);
      if (choose.disabled) card.append(el("div", "vwl-status", "Cast or references have changed."));
      res.shot_texts.forEach((s, i) => {
        const c = res.shot_cuts[i];
        const b = button(`${i + 1}   ${[c?.framing, c?.move].filter(Boolean).join(" · ") || "Scene"}`, "", `Use shot ${i + 1}`, () => {
          draft = engine.mix(draft, i, s);
          mixed.set(i, take.number);
          say(Array.from(mixed, ([k, number]) => `Shot ${k + 1} from take ${number}`).join("  ·  ") + "  ");
          status.append(finish);
        }, "vwl-mix");
        b.disabled = locked.has(i) || !draft[i] || choose.disabled || body.prompt.mode !== base.prompt.mode;
        b.append(el("span", "", locked.has(i) ? "Kept" : b.disabled ? "—" : "Mix"));
        card.append(b);
      });
      if (res.notes.length) {
        const notes = el("details");
        notes.append(el("summary", "", `Notes (${res.notes.length})`), ...res.notes.map(t => el("div", "", t)));
        card.append(notes);
      }
      const before = new Set(split(result.prompt)), text = el("pre");
      for (const part of split(res.prompt)) text.append(before.has(part) ? part : el("mark", "", part));
      card.append(text);
      grid.append(card);
    }
  }
  return { active: () => dialog.open, close: () => dialog.close() };
}
