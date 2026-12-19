// The storyboard: each shot as a small frame in the clip's own shape, drawn from its words. The kind of thing Subject 1
// is picks the figure, the framing picks how much of it the frame holds, and the camera move gets an arrow.
// Pure (no ComfyUI imports): strings in, SVG markup out, so tests can run it in Node.

// figures, drawn in a 100 x 100 box with the ground at y = 92; "cut" parts are drawn in the background colour
const FIGURES = {
  person: `<circle cx="50" cy="19" r="8.5"/><path d="M50 30c-9 0-14 5-15 13l-2 20h6l2-14v43h7V66h4v26h7V49l2 14h6l-2-20c-1-8-6-13-15-13z"/>`,
  animal: `<path d="M33 53c9-5 33-5 42 0 4 2 5 7 4 13l-2 26h-6l-1-21H46l-1 21h-6l-2-25c-3-4-5-8-4-14z"/>` +
    `<path d="M37 50c-2-8-8-13-16-12l-10 7 3 6 10 1c2 4 6 7 11 7z"/><path d="M25 39l1-10 7 8z"/>` +
    `<path d="M77 55c7-2 10-8 11-15l3 1c-1 9-5 16-13 19z"/>`,
  vehicle: `<path d="M6 76c0-8 4-12 12-13l11-14c2-3 5-4 9-4h24c5 0 8 2 11 6l9 12c8 1 12 5 12 13v4H6z"/>` +
    `<circle cx="27" cy="81" r="10"/><circle cx="73" cy="81" r="10"/>` +
    `<g class="cut"><path d="M32 61l8-10h11v10z"/><path d="M55 51h8c2 0 4 1 5 3l5 7H55z"/><circle cx="27" cy="81" r="4"/><circle cx="73" cy="81" r="4"/></g>`,
  object: `<path d="M41 12h18v8c0 4 13 12 13 31 0 22-9 34-13 41H41c-4-7-13-19-13-41 0-19 13-27 13-31z"/><g class="cut"><path d="M38 23h24v3H38z"/></g>`,
  place: `<path d="M12 92V54l23-19 23 19v38z"/><path d="M58 92V32l12-17 12 17v60z"/>` +
    `<g class="cut"><path d="M30 92V72h10v20z"/><path d="M66 42h8v11h-8z"/><path d="M66 62h8v11h-8z"/><path d="M19 60h8v8h-8z"/><path d="M43 60h8v8h-8z"/></g>`,
};
// where the eye goes on each figure when the frame closes in
const FOCUS = { person: [50, 20], animal: [24, 46], vehicle: [28, 62], object: [50, 46], place: [46, 46] };
// framing -> how far in (1 = the whole box), where it aims ("f" = the figure's focus), and how the figure is seen
const FRAMINGS = {
  wide: { z: 0.5, at: [50, 62] },
  aerial: { z: 0.45, at: [50, 66], squash: 0.6 },
  full: { z: 0.88, at: [50, 52] },
  medium: { z: 1.55, at: ["f", 0.5] },
  side: { z: 1.0, at: [50, 54] },
  close: { z: 2.7, at: ["f", 1] },
  detail: { z: 4, at: ["f", 1] },
  low: { z: 0.8, at: [50, 34], stretch: 1.32 },
  high: { z: 0.95, at: [50, 62], squash: 0.78 },
  shoulder: { z: 1.55, at: ["f", 0.5], shoulder: true },
};
const FRAMING_WORDS = [["extreme close", "detail"], ["finest detail", "detail"], ["macro", "detail"], ["close-up", "close"], ["close up", "close"],
  ["closer view", "close"], ["over-the-shoulder", "shoulder"], ["over the shoulder", "shoulder"], ["low-angle", "low"], ["low angle", "low"],
  ["high-angle", "high"], ["high angle", "high"], ["aerial", "aerial"], ["bird", "aerial"], ["establishing", "wide"], ["wide", "wide"],
  ["long shot", "wide"], ["full", "full"], ["profile", "side"], ["side view", "side"], ["medium", "medium"], ["mid shot", "medium"]];
const ARROWS = {
  in: "M4 4l6 6 M10 6v4H6 M20 4l-6 6 M14 6v4h4 M4 20l6-6 M6 14h4v4 M20 20l-6-6 M18 14h-4v4",
  out: "M10 10L4 4 M4 8V4h4 M14 10l6-6 M16 4h4v4 M10 14l-6 6 M4 16v4h4 M14 14l6 6 M20 16v4h-4",
  left: "M20 12H5 M10 7l-5 5 5 5", right: "M4 12h15 M14 7l5 5-5 5", up: "M12 20V5 M7 10l5-5 5 5", down: "M12 4v15 M7 14l5 5 5-5",
  arc: "M4 16a8.5 8.5 0 0116-4 M20 6v6h-6", track: "M2 12h11 M9 8l4 4-4 4 M17 12h.01 M21 12h.01", still: "M8 8h8v8H8z",
  shake: "M3 12l3-5 3 10 3-10 3 10 3-10 3 5", roll: "M12 4a8 8 0 108 8 M20 5v7h-7", pov: "M2 12s4-6 10-6 10 6 10 6-4 6-10 6S2 12 2 12z M12 10.5v3",
};
const MOVE_WORDS = [["push in", "in"], ["zoom in", "in"], ["pull out", "out"], ["zoom out", "out"], ["left", "left"], ["right", "right"],
  ["tilt up", "up"], ["pedestal up", "up"], ["tilt down", "down"], ["pedestal down", "down"], ["arc", "arc"], ["track", "track"],
  ["static", "still"], ["shake", "shake"], ["roll", "roll"], ["pov", "pov"]];

export function framingOf(text) {
  const low = String(text || "").toLowerCase();
  for (const [w, k] of FRAMING_WORDS) if (low.includes(w)) return k;
  return "medium";
}

export function arrowOf(move) {
  const low = String(move || "").toLowerCase();
  for (const [w, k] of MOVE_WORDS) if (low.includes(w)) return k;
  return "";
}

export function ratioOf(aspect) {
  const m = String(aspect || "").match(/(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)/);
  return m && Number(m[2]) ? Number(m[1]) / Number(m[2]) : 16 / 9;
}

export function viewBox(framing, kind, ratio) {
  // the part of the 100 x 100 drawing the frame holds: a box of side 100 / z around the aim, grown to the frame's shape
  const f = FRAMINGS[framing] || FRAMINGS.medium, focus = FOCUS[kind] || FOCUS.person;
  const [ax, ay] = f.at[0] === "f" ? [50 + (focus[0] - 50) * f.at[1], focus[1] + (f.at[1] < 1 ? 16 : 0)] : f.at;
  const side = 100 / f.z, w = ratio >= 1 ? side * ratio : side, h = ratio >= 1 ? side : side / ratio;
  return [ax - w / 2, ay - h / 2, w, h].map((x) => Math.round(x * 100) / 100);
}

// A blocking study, not a prediction of the render: the setting behind Subject 1, sketched from what the scene says
// (the node's `backdrop`: its sky, its land and its air). The same plate is cropped by the shot's viewBox in the strip
// and the monitor. Layers carry classes (p1 far ... p5 near); the colours of each sky live with the tokens in ui.js.
const WIDE = "M-500-500H600V600H-500z";
const LANDS = {
  open: `<circle class="sun" cx="78" cy="34" r="18"/>
  <path class="p1" d="M-500 41L-90 8-57 17-33 31-19 29 5 47 15 44 46 60 85 42 94 44 105 38 120 40 149 24 201 44 600 12V300H-500Z"/>
  <path class="p2" d="M-500 44L-74 50-37 39-32 45-4 50 17 63 37 68 55 63 99 55 116 46 129 47 175 20 600 55V300H-500Z"/>
  <path class="p3" d="M-500 38L-49 34-22 54 11 70 50 76 89 70 112 65 142 50 169 55 600 20V300H-500Z"/>
  <path class="p4" d="M-500 51L-52 49-26 65 9 78 44 85 90 84 113 76 131 72 159 51 600 63V300H-500Z"/>
  <path class="p5" d="M-500 39L-64 67-34 77 8 86 41 90 66 91 114 85 171 70 600 50V600H-500Z"/>`,
  water: `<circle class="sun" cx="74" cy="40" r="15"/>
  <path class="p1" d="M-500 60L-120 52-70 55-20 50 30 57 600 54V300H-500Z"/>
  <path class="p3" d="M-500 60H600V600H-500z"/>
  <path class="sun glint" d="M66 62h16l3 6H63zM60 71h28l4 7H56z"/>
  <path class="p2" d="M-500 64h160l20 1h-180zM-60 67h70l12 1h-90zM120 65h90l20 1H110zM-140 75h110l10 1h-130zM150 78h120l12 1H140z"/>
  <path class="p5" d="M-500 88L-60 86 20 90 70 89 140 85 600 88V600H-500Z"/>`,
  urban: `<circle class="sun" cx="80" cy="26" r="12"/>
  <path class="p1" d="M-500 300V46h70V30h40v20h50V22h34v30h60V38h46v14h40V16h30v40h36V34h44v20h40V26h30v30h50V40h40v16h60V30h40v26h50V44h320V300z"/>
  <path class="p3" d="M-500 300V62h110V48h56v18h64V40h50v30h46V54h38v16h50V36h44v38h40V58h52v14h46V46h40v28h70V60h394V300z"/>
  <path class="lit" d="M-222 46h6v5h-6zm0 10h6v5h-6zm12-10h6v5h-6zM-38 60h5v5h-5zm10 0h5v5h-5zM20 42h5v5h-5zm0 10h5v5h-5zm10-10h5v5h-5zm0 20h5v5h-5zM110 64h5v5h-5zm10 0h5v5h-5zM196 52h5v5h-5zm0 10h5v5h-5zm10-10h5v5h-5z"/>
  <path class="p4" d="M-500 82H600v10H-500z"/>
  <path class="p5" d="M-500 89H600V600H-500z"/>`,
  interior: `<path class="p2" d="${WIDE}"/>
  <path class="sky" d="M62 14h34v40H62z"/><circle class="sun" cx="84" cy="30" r="7"/>
  <path class="p4" d="M60 12h38v44H60zm2 2v40h34V14zM78 14h2v40h-2zM62 33h34v2H62z" fill-rule="evenodd"/>
  <path class="p1" d="M-500 12H40v2H-500zM120 12H600v2H120z"/>
  <path class="p4" d="M-500 78H600v3H-500z"/>
  <path class="p5" d="M-500 81H600V600H-500z"/>`,
};
const spread = (n, draw) => Array.from({ length: n }, (_, i) => draw(((i * 73) % 100) * 3.2 - 110, ((i * 41) % 100) * 1.3 - 20, i)).join("");
const AIRS = {
  rain: `<g class="air rain">${spread(70, (x, y) => `<path d="M${x} ${y}l-3 9"/>`)}</g>`,
  snow: `<g class="air snow">${spread(60, (x, y, i) => `<circle cx="${x}" cy="${y}" r="${0.6 + (i % 3) * 0.3}"/>`)}</g>`,
  fog: `<g class="air fog"><path d="M-500 50H600v22H-500z"/><path d="M-500 66H600v40H-500z"/></g>`,
};
const landscape = ({ land = "open" } = {}) =>
  `<g class="landscape"><path class="sky" d="${WIDE}"/>${LANDS[land] || LANDS.open}</g>`;
const weather = ({ air = "clear" } = {}) => AIRS[air] || "";
const silhouette = `<path d="M43 18Q39 9 48 8q8-2 10 6l-1 3 2 4-2 1-1 4-5 1 1 3 7 4 3 13 3 12-3 3-5-13 5 21-5 1 1 17 5 3-10 1-4-27-5 24 2 3H34l6-5 1-16-8-2 7-22-5 13-3-2 5-22 8-6 1-5z"/>
  <path class="shade" d="M45 31l-5 11 2 7-6 18 9-13 1-16 8-6-3-2zM44 14l6-4 6 3-6-1z"/>
  <path class="rim" d="M53 10l4 3-1 5 2 3-2 1-1 3-4 2 5-1 1-4 2-1-2-4 1-3zM53 31l5 4 3 13 4 11-3-13-3-12z"/>`;
export const SKIES = ["day", "dawn", "dusk", "night"];

export function frameSVG({ framing = "", kind = "person", ratio = 16 / 9, scenic = false, scene = null } = {}) {
  // -> the frame's picture as SVG markup (the ground, the horizon, the figure); colours come from the page's tokens.
  // scenic: with the setting behind the figure, drawn from `scene` ({sky, land, air}); with no scene, an open dusk.
  const key = framingOf(framing), f = FRAMINGS[key], k = FIGURES[kind] ? kind : "person";
  const [x, y, w, h] = viewBox(key, k, ratio);
  const sy = f.stretch || f.squash || 1;
  const form = scenic && k === "person" ? silhouette : FIGURES[k];
  const fig = sy === 1 ? form : `<g transform="translate(50 92) scale(${f.stretch ? 1.08 : 1} ${sy}) translate(-50 -92)">${form}</g>`;
  const ground = f.squash ? 70 : f.stretch ? 95 : 92; // seen from above there is more floor; from below, almost none
  const sky = SKIES.includes(scene?.sky) ? scene.sky : "dusk";
  return `<svg viewBox="${x} ${y} ${w} ${h}" preserveAspectRatio="xMidYMid slice" aria-hidden="true"${scenic ? ` class="vw-plate" data-sky="${sky}"` : ""}>` +
    `<rect x="${x - 1}" y="${ground}" width="${w + 2}" height="${Math.max(0, y + h - ground) + 1}" class="ground"/>` +
    (scenic ? landscape(scene || {}) : "") + `<g class="figure">${fig}</g>` + (scenic ? weather(scene || {}) : "") +
    (f.shoulder ? `<path class="near" d="M${x} ${y + h}v${-h * 0.62}c${w * 0.1} ${-h * 0.2} ${w * 0.26} ${-h * 0.14} ${w * 0.28} ${h * 0.1}l${w * 0.06} ${h * 0.52}z"/>` : "") +
    `</svg>`;
}

export function arrowSVG(move) {
  const k = arrowOf(move);
  return k ? `<svg viewBox="0 0 24 24" class="vw-ico" aria-hidden="true"><path d="${ARROWS[k]}"/></svg>` : "";
}

export const SHORT = { wide: "wide", aerial: "aerial", full: "full", medium: "medium", side: "side", close: "close-up", detail: "detail",
  low: "low angle", high: "high angle", shoulder: "over shoulder" };
