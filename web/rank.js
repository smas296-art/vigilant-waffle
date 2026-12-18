// The web's ranking, in the browser: the same rules as vwm/graph.py (rank), for options picked from the lists.
// Pure functions, no imports: picks.js uses them live, tests/test_js_parity.py checks them against Python.
export const AUTO = "(auto)", OFF = "(off)";
const set = (x) => new Set(typeof x === "string" ? x.split(/\s+/).filter(Boolean) : x || []);

export function sceneOf(graph, picks) {
  // picks: {field: chosen text}; (auto), (off) and unknown text add nothing here
  const src = new Map(), forbid = new Map();
  for (const f of graph.order) {
    const o = (graph.lists[f] || []).find((x) => x.t === picks[f]);
    if (!o) continue;
    for (const t of set(o.tags)) src.set(t, [...(src.get(t) || []), f]);
    for (const t of set(o.clash)) forbid.set(t, [...(forbid.get(t) || []), f]);
  }
  return { src, forbid };
}

export function clashOf(scene, o) {
  const bad = [...set(o.clash)].filter((t) => scene.src.has(t)).sort();
  if (bad.length) return `${bad[0]} (${scene.src.get(bad[0]).join(", ")})`;
  const bad2 = [...set(o.tags)].filter((t) => scene.forbid.has(t)).sort();
  if (bad2.length) return `${scene.forbid.get(bad2[0]).join(", ")} rules out ${bad2[0]}`;
  return "";
}

export function fit(scene, o) {
  const likes = [...set(o.likes)].filter((t) => scene.src.has(t));
  const shared = [...set(o.tags)].filter((t) => scene.src.has(t) && !likes.includes(t));
  return likes.length + 0.5 * shared.length;
}

export function rank(graph, field, picks) {
  // -> {fitting: [[text, score]] best first (ties keep list order), hidden: [[text, why]]}
  const others = { ...picks };
  delete others[field];
  const scene = sceneOf(graph, others), fitting = [], hidden = [];
  for (const o of graph.lists[field] || []) {
    const why = clashOf(scene, o);
    if (why) hidden.push([o.t, why]);
    else fitting.push([o.t, fit(scene, o)]);
  }
  fitting.sort((a, b) => b[1] - a[1]);
  return { fitting, hidden };
}
