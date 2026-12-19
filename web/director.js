// Director is a different layout of the same editor, not a second copy of its state.
import { button, css, el } from "./ui.js";
import { arrowOf, framingOf, SHORT } from "./board.js";

export const crop = { full: 1.08, medium: 1.55, close: 2.6, detail: 3.6, low: 1.28, high: 1.25, shoulder: 1.7, side: 1.4 };
const clock = (s) => `00:${s.toFixed(1).padStart(4, "0")}`;

export function cameraPose(plate, move, t) {
  const direction = arrowOf(move || "");
  const travel = (t - .5) * 7;
  const side = { right: -travel, left: travel, track: -travel, arc: travel }[direction];
  const vertical = { up: travel, down: -travel }[direction];
  const zoom = direction === "in" ? 1 + .1 * t : direction === "out" ? 1.1 - .1 * t : 1;
  plate.style.translate = `${side || 0}% ${vertical || 0}%`;
  plate.style.scale = side !== undefined || vertical !== undefined ? 1.09 : zoom;
}

export function director({ root, main, reel, shotSec, desk }) {
  css("vwm-director", CSS);
  reel.classList.add("vd-reel");
  shotSec.classList.add("vd-shot");
  const nav = el("div", "vd-nav");
  const monitor = desk.querySelector(".vwma-monitor");
  const bar = monitor.querySelector(".vwma-monitor-bar");
  const stage = monitor.querySelector(".vwma-stage");
  const plate = el("img", "vd-plate");
  plate.alt = "Reference crop, not generated video";
  const badge = el("span", "vd-label");
  const timer = el("span", "vd-time");
  const seek = el("input", "vd-seek");
  Object.assign(seek, { type: "range", min: 0, step: .01, value: 0 });
  seek.setAttribute("aria-label", "Reel position in seconds");
  const play = button("Play reel", null, "Preview the cut timings without rendering", toggle, "vd-play");
  bar.prepend(play, timer, seek);
  stage.append(badge);
  main.append(nav);
  let plan, raf, start, at = 0, advancing = false, failed = null;
  function panel(name) {
    root.dataset.panel = name;
    for (const b of nav.children) b.setAttribute("aria-pressed", b.textContent === name);
  }
  for (const name of ["Shot", "Setup", "Script"]) nav.append(button(name, null, name, () => panel(name)));
  panel("Shot");
  function stop() {
    cancelAnimationFrame(raf);
    raf = 0;
    play.textContent = "Play reel";
  }
  function position(sec) {
    at = sec;
    // A silent crop study only: use the cut clock, not a second animation timer.
    if (plate.isConnected && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const { times, index, res } = plan;
      const t = Math.min(1, Math.max(0, (sec - times[index]) / (times[index + 1] - times[index] || 1)));
      cameraPose(plate, res?.shot_cuts?.[index]?.move, t);
    }
    seek.value = sec;
    timer.textContent = `${clock(sec)} / ${clock(+seek.max)}`;
    seek.style.setProperty("--progress", `${sec * 100 / +seek.max}%`);
  }
  function advance(sec) {
    position(Math.min(sec, +seek.max));
    const i = Math.max(0, plan.times.slice(1).findIndex(t => t > at));
    const next = at >= +seek.max ? plan.shots.length - 1 : i;
    if (next !== plan.index) {
      advancing = true;
      try { plan.select(next); } finally { advancing = false; }
    }
  }
  function tick(now) {
    if (!root.isConnected || document.hidden) return stop();
    advance(Math.max(0, (now - start) / 1000));
    if (at >= +seek.max) return stop();
    raf = requestAnimationFrame(tick);
  }
  function toggle() {
    if (raf) return stop();
    if (!plan) return;
    const original = stage.querySelector(":scope > img");
    if (original && !original.hidden) bar.querySelector(".vd-toggle").click();
    if (at >= +seek.max) advance(0);
    start = performance.now() - at * 1000;
    play.textContent = "Pause reel";
    raf = requestAnimationFrame(tick);
  }
  seek.oninput = () => { stop(); advance(+seek.value); };
  // Do not advance a cut underneath a draft, picker, or drag operation.
  root.addEventListener("pointerdown", e => { if (!play.contains(e.target)) stop(); }, true);
  root.addEventListener("keydown", e => { if (!play.contains(e.target)) stop(); }, true);
  plate.onerror = () => { failed = plate.getAttribute("src"); plate.remove(); badge.textContent = "Framing guide"; };
  function update(next) {
    const { index, source, times, shots, res } = next;
    if (!advancing && (!plan || index !== plan.index || times.join() !== plan.times.join())) {
      stop();
      seek.max = times.at(-1);
      at = times[index];
    }
    plan = next;
    const usePhoto = root.classList.contains("director") && source && source !== failed;
    badge.textContent = usePhoto ? "Reference crop" : "Framing guide";
    const screen = stage.querySelector(".vwma-screen");
    if (usePhoto) {
      if (source !== plate.getAttribute("src")) plate.src = source;
      if (!screen.contains(plate)) screen.append(plate);
    } else plate.remove();
    reel.querySelectorAll(".vwma-frame[data-i]").forEach((frame, i) => {
      const key = framingOf(shots[i].cut?.framing || res?.shot_cuts?.[i]?.framing || "");
      const zoom = crop[key] || 1;
      if (usePhoto) {
        const photo = el("img", "vd-photo");
        photo.alt = "";
        photo.draggable = false;
        photo.onerror = () => photo.remove();
        photo.src = source;
        photo.style.setProperty("--crop", zoom);
        frame.querySelector(".pic svg").after(photo);
        if (i === index) plate.style.setProperty("--crop", zoom);
      }
      const cap = el("div", "vd-cap");
      cap.append(el("span", "", SHORT[key] || "Scene"), el("span", "", `${(times[i + 1] - times[i]).toFixed(1)}s`));
      frame.append(cap);
    });
    position(at);
  }
  return { update, stop, panel };
}

const CSS = `
.vd-label,.vd-photo,.vd-plate,.vd-nav,.vd-cap,.vd-time,.vwma .vd-seek,.vwma .vd-play{display:none}
.director{--vw-bg:#0c0d0e;--vw-panel:#151617;--vw-raise:#232526;--vw-line:#2c2e30;--vw-web:#cbfa6b;--vw-mine:#c1eafa;--vd-on:#151a11}
:root[data-vwm-theme=light] .director{--vw-web:#426008;--vd-on:white}
.director .vwma-main{display:grid;grid-template-columns:minmax(0,1fr) clamp(348px,27vw,465px);grid-template-rows:54px minmax(0,1fr) auto;grid-template-areas:"stage nav" "stage inspect" "sequence sequence";overflow:hidden}
.director .vwma-page,.director .vwma-desk{display:contents}
.director .vwma-split,.director .vwma-sheet,.director .vwma-out,.director .vd-shot,.director .vwma-frame .cap,.director .vwma-top .quiet:not(.vwl-undo,.vwl-redo){display:none}
.director .vwma-brand{display:flex;letter-spacing:-.6px}
.director .vwma-top{padding:12px 22px;background:var(--vw-bg)}
.director .vwma-top .primary,.director .vd-play{color:var(--vd-on);background:var(--vw-web);border:0;font-weight:650}
.director .vwma-top .vw-btn,.director .vd-play{border-radius:8px;min-height:32px}
.director .vwma-monitor{grid-area:stage;min-width:0;min-height:0;padding:18px 24px 12px;gap:12px}
.director .vwma-stage{height:auto;flex:1;min-height:0;position:relative;border-radius:10px;background:#050606}
.director .vwma-screen{border-radius:3px}
.director .vd-photo,.director .vwma-screen .vd-plate{display:block;position:absolute;inset:0;max-height:none;width:100%;height:100%;object-fit:cover;object-position:50% 33%;transform:scale(var(--crop));transform-origin:50% 33%;pointer-events:none}
.director .vwma-screen:has(.vd-plate) svg,.director .pic:has(.vd-photo)>svg:first-child{visibility:hidden}
.director .vd-label{display:block;position:absolute;top:14px;left:14px;font:500 11px var(--vw-sans);color:white;background:#101112bb;padding:5px 9px;border-radius:5px;pointer-events:none}
.director .vwma-stage:has(.vwma-screen[hidden]) .vd-label{display:none}
.director .vwma-monitor-bar{gap:12px}
.director .vwma-monitor-bar>b,.director .vwma-monitor-bar>span:not(.vd-time),.director .vwma-monitor-bar button[title="Preview camera movement"]{display:none}
.director .vwma-monitor-bar .vd-play{display:flex;background:var(--vw-web);color:var(--vd-on);min-width:90px;justify-content:center}
.director .vd-time{display:block;flex:none;font:12px var(--vw-mono);font-variant-numeric:tabular-nums;color:var(--vw-ink)}
.director .vwma-monitor-bar .vd-seek{display:block;flex:1;min-width:64px;width:auto;margin:0}
.vwma.director input.vd-seek[type=range]::-webkit-slider-runnable-track{background:linear-gradient(to right,var(--vw-web) var(--progress),var(--vw-line) var(--progress))}
.director .vd-nav{display:flex;grid-area:nav;align-items:end;border-left:1px solid var(--vw-line);background:var(--vw-panel);gap:24px;padding:0 20px;border-bottom:1px solid var(--vw-line)}
.director .vd-nav .vw-btn{height:100%;border:none;padding:0 2px;border-radius:0;color:var(--vw-mute);font-size:14px;background:none}
.director .vd-nav [aria-pressed=true]{color:var(--vw-ink);box-shadow:inset 0 -2px var(--vw-web)}
.director[data-panel=Shot] .vd-shot,.director[data-panel=Setup] .vwma-sheet,.director[data-panel=Script] .vwma-out{display:flex;grid-area:inspect;flex-direction:column;min-height:0;overflow:auto;background:var(--vw-panel);border-left:1px solid var(--vw-line);padding:20px;gap:14px}
.director[data-panel=Script] .vwma-out{padding:0;gap:0}
.director .vwma-desk .vd-shot{border-top:none;padding-top:22px}
.director .vd-shot h3{font:600 23px/1.15 var(--vw-sans);letter-spacing:-.04em;justify-content:space-between;margin:0}
.director .vd-camera{display:grid;grid-template-columns:1fr 1fr;gap:9px 12px}
.director .vd-camera>div{min-width:0;display:grid;gap:4px;font-size:12px;color:var(--vw-mute)}
.director .vd-camera :is(.vw-tok,input){width:100%;margin:0;font:13px/1.3 var(--vw-sans);padding:8px 10px;background:var(--vw-raise);color:var(--vw-ink);border:1px solid transparent;border-radius:6px;text-align:left;text-transform:capitalize}
.director .vd-camera .vw-tok{position:relative;padding-right:22px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.director .vd-camera .vw-tok:after{content:"";position:absolute;width:5px;height:5px;right:10px;top:12px;border:solid var(--vw-mute);border-width:0 1px 1px 0;transform:rotate(45deg)}
.director .vd-camera .vw-tok:hover{border-color:var(--vw-mute);text-decoration:none}
.director .vd-shot .vwma-beat-tools button:disabled{display:none}
.director .vd-shot .vwma-beat-tools .vw-btn:not(.quiet){padding:7px 5px;gap:3px;font-size:11px}
.director .vd-shot .vwma-beat-tools .vw-btn:not(.quiet):before{width:8px;height:8px}
.director .vd-shot .vwma-say{font-size:15px;line-height:1.65}
.director .vd-shot .vwma-beats{font:14px/1.6 var(--vw-sans);border-radius:8px;background:var(--vw-bg);padding:14px;min-height:clamp(115px,18vh,218px)}
.director .vd-shot .vwma-tools{margin:14px 0 0;gap:6px;flex-wrap:wrap}
.director .vd-shot .vwma-tools button{font-size:12px;padding:8px}
.director .vd-shot .vwma-note{font-size:12px;line-height:1.5}
.director .vd-reel{grid-area:sequence;position:relative;min-width:0;border-top:1px solid var(--vw-line);background:var(--vw-panel);padding:14px 24px 12px}
.director .vd-reel h3{position:absolute;top:14px;left:24px}
.director .vd-reel .vwma-say{margin-left:56px;font:13px/19px var(--vw-sans);color:var(--vw-mute)}
.director .vwma-strip{gap:12px;grid-auto-columns:minmax(130px,calc((100% + 12px)/var(--frames) - 12px));margin-top:12px}
.director .vwma-frame .pic{width:100%;max-height:clamp(68px,12vh,150px);border-radius:7px}
.director .vwma-frame .pic>svg:first-child{position:absolute;inset:0}
.director .vd-cap{display:flex;align-items:center;justify-content:space-between;gap:4px;color:var(--vw-mute);padding:8px 1px 2px;text-transform:capitalize;font-size:12px}
.director .vd-cap span:last-child{text-transform:none;font:11px var(--vw-mono)}
.director .vwma-frame[aria-pressed=true] .vd-cap{color:var(--vw-web)}
.director .vwma-ruler .seg[aria-pressed=true]{background:var(--vw-web)}
@media(max-width:1200px){.director .vwma-brand,.director .vwl-undo,.director .vwl-redo{display:none}.director .vwma-top{padding:8px}}
@media(max-width:980px){
 .director .vwma-main{grid-template-columns:100%;grid-template-rows:clamp(230px,42vh,460px) auto 50px auto;grid-template-areas:"stage" "sequence" "nav" "inspect";overflow:auto}
 .director .vwma-monitor,.director .vd-reel{padding:12px}.director .vd-reel h3{left:12px;top:12px}
 .director .vwma-monitor-bar{gap:4px}.director .vwma-monitor-bar .vd-seek{order:4;flex-basis:100%}
 .director .vwma-monitor-bar .vd-time{font-size:11px}.director .vwma-monitor-bar button{font-size:11px;padding:6px 4px}
 .director .vwma-out{height:65vh}.director .vwma-top>.vwma-seg:has([data-v]){display:none}
}
`;
