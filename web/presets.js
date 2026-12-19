import { button, css, el, post } from "./ui.js";
import { framingOf, frameSVG, SHORT } from "./board.js";
import { cameraPose, crop } from "./director.js";

const choices = ["trailer", "suspense", "pursuit", "luxury reveal"];

export function presetBrowser(root, payload, apply) {
  css("vwm-presets", CSS);
  const dialog = el("dialog", "vp-dialog"), grid = el("div", "vp-grid");
  const title = el("div", "vp-title"), note = el("p");
  dialog.setAttribute("aria-label", "Direction presets");
  title.append(el("strong", "", "Direction presets"), button("Close", "", "Back to Studio", () => dialog.close()));
  dialog.append(title, note, grid);
  root.append(dialog);
  let version = 0, raf;
  dialog.onclose = () => { ++version; cancelAnimationFrame(raf); };
  function openLibrary() {
    const snapshot = payload(), original = JSON.stringify(snapshot), id = ++version;
    const url = root.querySelector(".vd-plate")?.src;
    note.textContent = "Compare silent timing studies at the current clip length. Nothing is queued.";
    grid.replaceChildren();
    dialog.showModal();
    const tracks = [];
    for (const name of choices) {
      const card = el("article", "vp-card", "Planning…");
      grid.append(card);
      const prompt = { ...snapshot.prompt, beats: "", reel: name };
      post("/vwm/preview", JSON.stringify({ ...snapshot, prompt })).then(res => {
        if (!dialog.open || version !== id) return;
        const use = button("Apply", "", `Use ${name}`, () => {
          if (JSON.stringify(payload()) !== original) {
            note.textContent = "The workflow changed. Close and reopen Presets to refresh.";
            return;
          }
          if (snapshot.prompt.beats.trim() && !confirm("Replace your edited shots with this preset? Undo restores them.")) return;
          apply(name);
          dialog.close();
        }, "vp-apply");
        tracks.push(study(card, res, url, use));
      }).catch(e => { if (id === version) card.textContent = `${name}: ${e.message}`; });
    }
    const play = button("Play all", null, "Compare cut timing", () => {
      if (raf) { cancelAnimationFrame(raf); raf = 0; play.textContent = "Play all"; return; }
      const start = performance.now();
      play.textContent = "Stop";
      const tick = now => {
        if (!dialog.open || id !== version || !dialog.isConnected) return;
        for (const draw of tracks) draw((now - start) / 1000);
        raf = requestAnimationFrame(tick);
      };
      raf = requestAnimationFrame(tick);
    }, "primary");
    raf = 0;
    note.prepend(play);
  }
  return { dialog, open: button("Presets", "", "Compare cinematic directions", openLibrary, "vp-open") };
}

function study(card, res, url, use) {
  const { reel, seconds, shot_cuts: cuts, shot_times: times } = res;
  const stage = el("div", "vp-stage"), bar = el("div", "vp-bar"), label = el("span", "vp-label");
  const name = el("div", "vp-name"), image = url && el("img");
  const guide = el("div", "vp-guide");
  stage.append(guide);
  if (image) {
    image.alt = "Reference crop";
    image.onerror = () => image.remove();
    image.src = url;
    stage.append(image);
  }
  name.append(el("strong", "", reel), el("span", "", `${cuts.length} shots`), use);
  card.replaceChildren(stage, bar, name, el("p", "", res.reel_tips[reel]), label);
  const ends = [...times.slice(1), seconds];
  const parts = times.map((start, i) => {
    const part = el("span");
    part.style.flex = `${ends[i] - start} 1 0`;
    part.title = `Shot ${i + 1}: ${(ends[i] - start).toFixed(1)} s`;
    bar.append(part);
    return part;
  });
  let last = -1;
  function draw(time) {
    const sec = Math.max(0, time) % seconds;
    const i = ends.findIndex(end => end > sec), cut = cuts[i];
    if (last !== i) {
      const key = framingOf(cut.framing || "");
      if (image) image.style.transform = `scale(${crop[key] || 1})`;
      guide.innerHTML = frameSVG({ framing: cut.framing, kind: res.kind, scenic: true });
      label.textContent = `${i + 1} / ${cuts.length}   ·   ${SHORT[key] || "scene"}   ·   ${cut.move || "still"}`;
      parts.forEach((p, j) => p.classList.toggle("on", i === j));
      last = i;
    }
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
      cameraPose(image?.isConnected ? image : guide, cut.move, (sec - times[i]) / (ends[i] - times[i]));
    }
  }
  draw(0);
  return draw;
}

const CSS = `
.vwma .vp-open{font:600 12px var(--vw-sans);padding:5px 10px;color:var(--vw-web);letter-spacing:0}
.director .vd-reel h3{top:9px;gap:10px}
.director .vd-reel .vwma-say{margin-left:144px}
.vp-dialog{width:min(920px,94vw);max-height:94dvh;overflow:auto;color:var(--vw-ink);background:var(--vw-bg);border:1px solid var(--vw-line);padding:22px;border-radius:14px;margin:auto;font:14px/1.45 var(--vw-sans)}
.vp-dialog::backdrop{background:#030405ce}
.vp-title,.vp-name,.vp-dialog>p{display:flex;align-items:center;gap:12px}
.vp-title strong{font-size:21px;letter-spacing:-.03em;margin-right:auto}
.vp-dialog p{color:var(--vw-mute);font-size:13px}
.vp-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}
.vp-card{min-width:0}
.vp-stage{position:relative;aspect-ratio:2.4;overflow:hidden;border-radius:7px;background:#111}
.vp-guide,.vp-stage img,.vp-guide svg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 33%;transform-origin:50% 33%;fill:#171820}
.vp-bar{display:flex;gap:4px;margin:7px 0 10px}
.vp-bar span{height:4px;background:var(--vw-line)}.vp-bar .on{background:var(--vw-web)}
.vp-name strong{font-size:16px;text-transform:capitalize}.vp-name span,.vp-label{color:var(--vw-mute);font-size:12px}
.vp-card p{margin:4px 0}.vp-name .vp-apply{margin-left:auto;color:var(--vw-web)}
@media(max-width:680px){.vp-grid{grid-template-columns:1fr}.director .vd-reel .vwma-say{margin-left:132px}.vp-dialog{padding:14px}}
`;
