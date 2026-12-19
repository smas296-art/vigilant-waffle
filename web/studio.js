// Studio workspace. Panels move with the viewport; only the sheet and inspectors scroll.
import { arrowOf, frameSVG } from "./board.js";
import { button, css, el } from "./ui.js";

const CSS = `
.vwma-top{flex-wrap:wrap;height:auto;padding:10px 16px;gap:6px}
.vwma-brand{font:600 16px/1 var(--vw-sans);letter-spacing:-.04em}
.vwma-brand i{font:italic 18px/1 var(--vw-serif)}
.vwma-brand small{font:500 10px/1 var(--vw-sans);letter-spacing:.13em;margin-left:10px;color:var(--vw-mute)}
.vwma-main{grid-template-columns:minmax(0,1fr) 10px clamp(320px,var(--prompt,26vw),34vw)}
.vwma-page{display:grid;grid-template-columns:clamp(310px,var(--sheet,29vw),36vw) 10px minmax(0,1fr);padding:0;overflow:hidden}
.vwma-sheet,.vwma-desk{min-width:0;overflow:auto;padding:20px;margin:0;max-width:none;gap:20px;scrollbar-width:thin}
.vwma-sheet,.vwma-out{background:var(--vw-panel)}
.vwma-out{border:0;min-width:0}
.vwma-tabs{padding:0 8px;flex-wrap:wrap;height:auto;min-height:48px}
.vwma-desk{display:flex;flex-direction:column;padding:20px clamp(12px,1.5vw,28px) 36px}
.vwma-sec{display:block;min-width:0;overflow-wrap:anywhere}
.vwma-sec>h3{margin:0 0 10px;display:flex;align-items:center;gap:12px;color:var(--vw-web)}
.vwma-sec>h3 small{margin:0;color:var(--vw-mute)}
.vwma-sheet>.vwma-sec+.vwma-sec,.vwma-desk>.vwma-sec+.vwma-sec{border-top:1px solid var(--vw-line);padding-top:18px}
.vwma-say{font:15px/1.75 var(--vw-sans);letter-spacing:-.01em}
.vwma-dials{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 16px}
.vwma-ratios{grid-column:1/-1;flex-wrap:wrap}
.vwma-dial .hd,.vwma-tools{flex-wrap:wrap}
.vwma-more .grid{grid-template-columns:minmax(0,1fr);gap:6px}
.vwma-frame[draggable=true]{cursor:grab}.vwma-frame.drop .pic{box-shadow:0 0 0 2px var(--vw-mine)}
.vwma-strip{grid-auto-columns:minmax(82px,var(--fw));overflow-x:auto;padding:3px;margin:10px -3px 0;scrollbar-width:thin}
.vwma-refs{grid-template-columns:auto minmax(0,1fr) auto}
.vwma-refs select[style*="hidden"]{display:none}
.vwma-refs b{grid-column:1}
.vwma-refs img{width:52px;height:40px;display:block;object-fit:cover;border-radius:5px;margin-bottom:5px}
.vwma-refs select+select{grid-column:2}
.vwma-refs button{grid-column:3}
.vwma-split{cursor:col-resize;display:grid;place-items:center;touch-action:none;background:var(--vw-panel);border-inline:1px solid var(--vw-line)}
.vwma-split::before{content:"";width:2px;height:36px;background:var(--vw-faint);border-radius:2px}
.vwma-split:is(:hover,:focus-visible,:active)::before{background:var(--vw-mine)}
.vwma.simple :is(.vwma-more,.vwma-hold,.vwma-card,.vwma-who .vwma-tools,.vwma-sheet .vwma-tools,.vwma-refs,.vwma-dial:nth-child(2),.vwma-help){display:none}
.vwma.simple .vwma-dial:first-child{grid-column:1/-1}
@media(max-width:1450px){.vwma-brand{display:none}.vwma-top .vw-btn{padding-inline:7px}}
.vwma-ratios{display:grid;grid-template-columns:repeat(8,minmax(0,1fr))}
.vwma-ratio{width:100%}
.vwma-monitor{display:flex;flex-direction:column;gap:8px;flex:none;background:var(--vw-bg)}
.vwma-monitor.full{position:fixed;inset:0;z-index:5;padding:16px}
.vwma-monitor.full .vwma-stage{flex:1}
.vwma-stage{height:clamp(180px,32vh,480px);container-type:size;display:grid;place-items:center;background:var(--vw-panel);border-radius:8px;overflow:hidden}
.vwma-screen{position:relative;overflow:hidden;background:var(--vw-raise);aspect-ratio:var(--ratio);width:min(100cqw,100cqh * var(--ratio))}
.vwma-screen svg{display:block;width:100%;height:100%;fill:var(--vw-ink)}
.vwma-screen .ground{fill:var(--vw-line)}.vwma-screen .near{fill:var(--vw-panel)}.vwma-screen .cut{fill:var(--vw-raise)}
.vwma-screen:after{content:"";position:absolute;inset:6%;border:1px solid var(--vw-mute);opacity:.35;clip-path:polygon(0 0,100% 0,100% 100%,0 100%,0 0,0 16px,100% 16px,100% calc(100% - 16px),0 calc(100% - 16px))}
.vwma-monitor-bar{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.vwma-monitor-bar b{font:500 12px var(--vw-mono);color:var(--vw-web)}
.vwma-monitor-bar span{flex:1;font-size:12px;color:var(--vw-mute);overflow-wrap:anywhere}
.vwma-monitor-bar .vw-btn{padding:6px 8px}
@media(max-width:1110px){
 .vwma-main{display:block;overflow:auto}.vwma-main>.vwma-split{display:none}
 .vwma-page{height:calc(100dvh - 120px);min-height:640px;grid-template-columns:clamp(300px,var(--sheet,38vw),42vw) 10px minmax(0,1fr)}
 .vwma-out{height:65vh;border-top:1px solid var(--vw-line)}
}
@media(max-width:760px){
 .vwma-page{display:flex;flex-direction:column;height:auto;overflow:visible}.vwma-split{display:none}
 .vwma-sheet,.vwma-desk{overflow:visible;padding:16px}.vwma-desk{order:-1}
 .vwma-top{padding:6px 10px;gap:4px;max-height:40dvh;overflow:auto}.vwma-brand,.vwma-top>.vwma-grow{display:none}
 .vwma-top .vw-btn,.vwma-top .vwma-seg button{padding:7px;font-size:12px}
 .vwma-ruler .tc:not(.start,.end){display:none}
}
`;

function splitter(root, key, label, side, panel) {
  const grip = el("div", "vwma-split");
  grip.tabIndex = 0;
  grip.setAttribute("role", "separator");
  grip.setAttribute("aria-label", label);
  grip.setAttribute("aria-orientation", "vertical");
  grip.title = `${label} · Drag or use arrow keys · Double-click to reset`;
  const resize = (width) => {
    root.style.setProperty(key, `${width}px`);
    grip.setAttribute("aria-valuenow", Math.round(panel.offsetWidth / root.clientWidth * 100));
  };
  grip.onpointerdown = (e) => {
    grip.setPointerCapture(e.pointerId);
    const start = panel.offsetWidth;
    grip.onpointermove = (ev) => resize(start + side * (ev.clientX - e.clientX));
  };
  grip.onlostpointercapture = () => (grip.onpointermove = null);
  grip.ondblclick = () => root.style.removeProperty(key);
  grip.onkeydown = (e) => {
    if (!["ArrowLeft", "ArrowRight"].includes(e.key)) return;
    e.preventDefault();
    resize(panel.offsetWidth + side * (e.key === "ArrowLeft" ? -24 : 24));
  };
  return grip;
}

export function studioLayout({ root, top, sheet, reel, shotSec, out }) {
  css("vwm-studio-css", CSS);
  top.querySelector(".vwma-brand").append(el("small", "", "STUDIO"));
  const modes = el("span", "vwma-seg");
  for (const label of ["Simple", "Advanced"]) {
    const b = el("button", "", label);
    b.type = "button";
    b.setAttribute("aria-pressed", label === "Advanced");
    b.onclick = () => {
      root.classList.toggle("simple", label === "Simple");
      for (const item of modes.children) item.setAttribute("aria-pressed", item === b);
    };
    modes.append(b);
  }
  top.querySelector(".vwma-grow").before(modes);
  const main = el("div", "vwma-main"), page = el("div", "vwma-page"), desk = el("div", "vwma-desk");
  desk.append(reel, shotSec);
  page.append(sheet, splitter(root, "--sheet", "Scene width", 1, sheet), desk);
  main.append(page, splitter(root, "--prompt", "Prompt width", -1, out), out);
  root.append(top, main);
  return monitor(desk);
}
// Approximate the camera, not the generated video. Translate the scenery opposite the lens.
function motion(move, amount) {
  const d = amount === "small" ? 4 : amount === "large" ? 12 : 8;
  const zoom = `scale(${1 + d / 30})`;
  const slide = (x, y) => `translate(${x * d}%,${y * d}%) ${zoom}`;
  switch (arrowOf(move)) {
    case "in": return ["scale(1)", zoom];
    case "out": return [zoom, "scale(1)"];
    case "left": return [slide(-1, 0), slide(1, 0)];
    case "right": case "track": return [slide(1, 0), slide(-1, 0)];
    case "up": return [slide(0, -1), slide(0, 1)];
    case "down": return [slide(0, 1), slide(0, -1)];
    case "arc": return [slide(1, 0), slide(0, .35), slide(-1, 0)];
    case "roll": return [zoom, `${zoom} rotate(${move.includes("counter") ? d : -d}deg)`];
    case "pov": return [slide(0, 0), slide(.2, .2), slide(-.2, 0), slide(0, -.2), slide(0, 0)];
    case "shake": {
      const a = move.includes("strong") ? .45 : .14;
      return Array.from({ length: 25 }, (_, i) => slide(a * Math.sin(i * 2), a * Math.sin(i * 3)));
    }
    default: return [];
  }
}

function monitor(desk) {
  const view = el("div", "vwma-monitor"), stage = el("div", "vwma-stage"), screen = el("div", "vwma-screen");
  const bar = el("div", "vwma-monitor-bar"), label = el("b"), caption = el("span");
  let previous, animation, paused = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const play = button("Play", "", "Preview camera movement", () => {
    paused = !paused;
    if (paused) animation.pause(); else animation.play();
    play.textContent = paused ? "Play" : "Pause";
  });
  const full = button("Fullscreen", "", "Expand schematic preview (Esc to return)", () => {
    const expanded = view.classList.toggle("full");
    full.textContent = expanded ? "Exit fullscreen" : "Fullscreen";
    full.focus();
  }, "quiet");
  bar.append(label, caption, play, full);
  stage.append(screen);
  view.append(stage, bar);
  desk.prepend(view);
  return {
    escape() {
      if (!view.classList.contains("full")) return false;
      full.click();
      return true;
    },
    show(i, framing, move, kind, ratio, duration, cut) {
      const key = JSON.stringify([i, framing, move, kind, ratio, duration, cut?.speed, cut?.amount]);
      if (previous === key) return;
      previous = key;
      label.textContent = `Shot ${i + 1}`;
      caption.textContent = `Schematic · ${framing || "Scene"} · ${move || "still"}`;
      screen.style.setProperty("--ratio", ratio);
      screen.innerHTML = frameSVG({ framing, kind, ratio });
      animation?.cancel();
      const transform = motion(move, cut?.amount);
      play.disabled = !transform.length;
      play.textContent = !transform.length ? "Still" : paused ? "Play" : "Pause";
      if (!transform.length) return;
      const speed = cut?.speed === "fast" ? .65 : cut?.speed === "slow" ? 1.5 : 1;
      animation = screen.firstChild.animate({ transform }, { duration: Math.max(600, duration * speed * 1000), iterations: Infinity });
      if (paused) animation.pause();
    },
  };
}
