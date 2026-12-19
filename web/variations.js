import { shotsToText } from "./shots.js";

// A missing time means the editor spaces this cut automatically, not that it inherits the donor's time.
export function mix(shots, index, donor) {
  const out = structuredClone(shots);
  const at = out[index].cut?.at ?? null;
  const shot = structuredClone(donor);
  if (shot.cut || index) shot.cut = { ...shot.cut, at };
  out[index] = shot;
  return out;
}

// Only pick from fitting options; hidden entries can still identify a stock framing.
function pick(rank, current, turn) {
  const choices = rank.fit.map(([text]) => text).filter(text => text !== current);
  return choices.length ? choices[turn % choices.length] : undefined;
}

function motion(turn) {
  return { speed: turn % 2 ? "fast" : "slow", amount: turn % 4 < 2 ? "large" : "small" };
}

function available(scene, field) {
  return !scene || (!scene[field + "_text"]?.trim() && (!scene[field] || scene[field] === "(auto)"));
}

function vary(shot, current, ranks, planned, strength, turn, scene) {
  const cut = { ...shot.cut };
  const move = pick(ranks.move, current.move, turn);
  if (move && (cut.move || available(scene, "move"))) cut.move = move;
  const { fit, hid } = ranks.framing;
  const stock = !cut.framing || planned || [...fit, ...hid].some(([text]) => text === cut.framing);
  if (strength >= 2 && stock && (cut.framing || available(scene, "framing"))) {
    const framing = pick(ranks.framing, current.framing, turn);
    if (framing) cut.framing = framing;
  }
  if (strength === 3 && cut.move && cut.move !== "static shot") {
    Object.assign(cut, motion(turn));
  }
  if (planned && (cut.move !== current.move || cut.framing !== current.framing)) {
    // Only an untouched reel has generated camera prose. Never strip lines from manual beats.
    shot.lines = shot.lines.filter(line => !line.startsWith(". "))
      .map(line => line.replace(/, as the view (rises from the ground to the very top|moves in from below)$/, ""));
  }
  shot.cut = cut;
}

// Subtle: moves. Balanced: also stock framings. Experimental: also speed and travel.
// offset counts takes, not batches. A restricted pool (including all shots locked) can repeat.
export async function variants(body, res, locked, strength, preview, offset = 0) {
  return Promise.all(Array.from({ length: 4 }, async (_, n) => {
    const payload = structuredClone(body);
    const shots = structuredClone(res.shot_texts);
    const prompt = payload.prompt;
    const turn = offset + n;
    // Keep the seed so implicit actions and automatic cuts remain reproducible.
    // Vary one compatible scene field per take; explicit selections always win.
    const pool = strength === 3 ? ["light", "mood", "place", "weather", "time", "style", "lens", "music", "ambience"] : ["light", "mood"];
    const fields = pool.filter(f => prompt[f] === "(auto)" && available(prompt, f) && res.values[f] && res.ranks[f]?.fit.length);
    if (strength > 1 && fields.length && shots.some((_, i) => !locked.has(i))) {
      const field = fields[turn % fields.length];
      const next = pick(res.ranks[field], res.values[field], Math.floor(turn / fields.length));
      if (next) prompt[field] = next;
    }
    if (!res.planned && !prompt.beats?.trim() && !locked.has(0)) {
      // Even a single shot header would suppress the scene's implicit action.
      for (const field of strength === 1 ? ["move"] : ["move", "framing"]) {
        if (!available(prompt, field)) continue;
        const choice = pick(res.ranks[field], res.shot_cuts[0][field], turn);
        if (choice) prompt[field] = choice;
      }
      if (strength === 3 && available(body.prompt, "move") && prompt.move && prompt.move !== "static shot") {
        const { speed, amount } = motion(turn);
        prompt.move_speed = speed;
        prompt.move_amount = amount;
      }
    } else if (shots.some((_, i) => !locked.has(i))) {
      shots.forEach((shot, i) => {
        const current = res.shot_cuts[i];
        if (!locked.has(i)) {
          vary(shot, current, res.ranks, res.planned, strength, turn + i, i ? null : prompt);
        } else if (i && shot.cut?.auto && !locked.has(i - 1)) {
          // Python avoids repeating the previous camera. Pin this '?' before its neighbour changes.
          Object.assign(shot.cut, current);
        }
      });
      prompt.beats = shotsToText(shots);
    }
    return { body: payload, res: await preview(payload) };
  }));
}
