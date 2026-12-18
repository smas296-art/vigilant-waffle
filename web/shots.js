// The app's shot cards as beats text. Pure (no ComfyUI imports), so tests/test_js_parity.py can run it against the
// Python reader in vwm/beats.py: what the cards write, the node reads back the same.
export function shotsToText(shots) {
  // the shot cards back into beats text: a shot: or cut line, then the shot's own lines
  const out = [];
  const real = (x) => x.trim() && !x.trim().startsWith("#");
  shots.forEach((s, i) => {
    const c = s.cut;
    const parts = c ? [c.framing, c.move, c.speed, c.amount, c.trans, c.extra].filter(Boolean) : [];
    if (c?.auto && parts.length) parts.push("?");
    const head = (i ? "cut" : "shot") + (i && c && c.at != null && c.at !== "" ? " " + c.at : "");
    // a bare line asks the web; an empty first shot still needs its line, or the next cut would be read as its own
    const bare = i || c?.auto || (shots.length > 1 && !s.lines.some(real));
    if (parts.length) out.push(`${head}: ${parts.join(", ")}`);
    else if (bare) out.push(head);
    out.push(...s.lines);
  });
  return out.join("\n");
}
