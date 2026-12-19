import { button, el, listPicker } from "./ui.js";

// In shot order for Fill empty, also available individually in the picker.
const ACTIONS = {
  person: [
    "steps into view and pauses at the edge of the light",
    "glances off screen as a smile begins to form",
    "turns slowly and meets the camera's gaze",
    "takes a deep breath and lets their shoulders drop",
    "looks back once before walking out of frame",
  ],
  animal: [
    "catches a scent and lifts its head into the breeze",
    "edges forward, stopping to listen",
    "turns sharply toward a sound off screen",
    "darts past the camera in a blur of motion",
    "settles into the shade and closes its eyes",
  ],
  vehicle: [
    "glides into view from the far side of the frame",
    "picks up speed as the background streaks past",
    "banks into a wide turn toward the camera",
    "sweeps past, briefly filling the frame",
    "slows to a stop just beyond the light",
  ],
  object: [
    "catches a narrow strip of light along one edge",
    "turns slowly to reveal the opposite side",
    "comes into sharp focus against a soft background",
    "casts a long shadow that stretches across the frame",
    "fades to a silhouette as the light falls away",
  ],
  place: [
    "emerges from the haze as the air clears",
    "fills the frame as the foreground slips out of view",
    "darkens under a passing cloud",
    "glows in the last low rays of sunlight",
    "recedes into the distance until only its outline remains",
  ],
};
const SOUNDS = {
  person: "footsteps slow and a breath catches",
  animal: "a quick rustle breaks the stillness",
  vehicle: "a low rumble swells and trails away",
  object: "a small click rings out in the quiet",
  place: "wind rises in the distance and rushes past",
};
const SCENES = {
  person: "a band of light moves across S1's face",
  animal: "a flicker of movement draws S1's attention",
  vehicle: "reflections race across the side of S1",
  object: "a shifting reflection reveals the texture of S1",
  place: "the first light of dawn spreads across S1",
};

// Spread the cues across the reel rather than front-loading short scenes.
const sequences = {
  "Storm approaching": [". the sky darkens", "sound: wind rattles a loose shutter", ". rain streaks across the frame", "sound: thunder rolls into the distance"],
  "Dawn breaking": [". a pale line appears on the horizon", "sound: a lone bird calls", ". warm light catches the edges of S1", ". the last of the mist lifts"],
  "Neon city": [". a neon sign flickers to life", "sound: a tram bell rings", ". red reflections ripple across wet pavement", "sound: traffic fades behind a closing door"],
  "Suspense": ["sound: a faint ticking begins", ". a shadow crosses the foreground", "sound: the ticking speeds up", "sound: sudden silence"],
  "Studio reveal": [". only the outline of S1 is visible", ". a narrow beam sweeps across S1", ". the background falls away into darkness", ". soft light reveals S1 in full"],
  "Shifting focus": [". the foreground is sharp and S1 is blurred", ". focus settles on S1", ". the background dissolves into soft circles of light"],
  "Crowd reaction": ["sound: quiet voices overlap", "sound: a collective gasp", "sound: applause builds", "sound: a final whistle cuts through the applause"],
  "Dream transition": [". highlights bloom around S1", "sound: a low chime rings out", ". the edges of the frame soften", ". the image dissolves into white"],
};
const empty = (shot) => shot.lines.every((line) => !line.trim() || line.trimStart().startsWith("#"));
function append(shot, line) {
  if (shot.lines.length && !shot.lines.at(-1).trim()) shot.lines[shot.lines.length - 1] = line;
  else shot.lines.push(line);
}

export function beatTools({ shots, index, res, graph, commit }) {
  const row = el("div", "vwma-tools vwma-beat-tools");
  row.style.marginLeft = "0";
  row.setAttribute("role", "group");
  row.setAttribute("aria-label", `Add a beat to shot ${index + 1}`);
  const kind = res?.kind || "person";
  const cast = res?.subjects?.length ? res.subjects : [{ n: 1 }];
  let subject = cast[0];
  function picker(label, title, items, onPick) {
    const anchor = button(label, null, title, () => {
      listPicker({ anchor, title: anchor.title, own: false, items: items(), onPick });
    });
    anchor.setAttribute("aria-haspopup", "dialog");
    row.append(anchor);
    return anchor;
  }
  function insert(line) {
    append(shots[index], line);
    commit();
  }
  function actions() {
    const match = graph?.lists?.subject?.find((s) => s.t === subject.noun);
    const selected = subject.n === 1 ? kind : subject.kind || match?.tags.split(" ").find((k) => ACTIONS[k]) || "person";
    const items = ACTIONS[selected].map((t) => ({ t }));
    for (const [t, score, why] of res?.ranks?.action?.fit || []) {
      items.push({ t, dots: Math.min(3, Math.ceil(score)), d: why ? "fits " + why : "" });
    }
    return items;
  }
  if (cast.length > 1) {
    const who = picker(`S${subject.n}`, "Subject for the next action", () => cast.map((s) => ({
      t: `S${s.n}`, label: `S${s.n} · ${s.noun}`, on: s === subject, subject: s,
    })), (item) => {
      subject = item.subject;
      who.querySelector("span").textContent = item.t;
      action.title = `Add an action for ${item.t}`;
      who.focus();
    });
  }
  const action = picker("Action", `Add an action for S${subject.n}`, actions, ({ t }) => insert(`S${subject.n} ${t}`));
  picker("Sound", "Add a sound", () => [
    SOUNDS[kind], "a single echo fades into silence", "rain taps softly against glass",
    "a distant voice cuts through the noise", "the music stops on a single sustained note",
  ].map((t) => ({ t })), ({ t }) => insert(`sound: ${t}`));
  picker("Scene", "Add a scene beat", () => [
    SCENES[kind], "a shadow sweeps across the foreground", "dust drifts through a shaft of light",
    "the background slips out of focus", "the light dims until the frame goes dark",
  ].map((t) => ({ t })), ({ t }) => insert(`. ${t}`));
  picker("Sequence", "Add cues across all shots, keeping existing lines", () =>
    Object.entries(sequences).map(([t, cues]) => ({ t, d: cues.join(" · "), cues })), ({ cues }) => {
      const count = Math.min(shots.length, cues.length);
      for (let i = 0; i < count; ++i) {
        const progress = i / Math.max(1, count - 1);
        const shot = shots[Math.round(progress * (shots.length - 1))];
        const cue = cues[Math.round(progress * (cues.length - 1))];
        if (!shot.lines.includes(cue)) append(shot, cue);
      }
      commit();
    });
  const fill = button("Fill empty", null, "Add an S1 action to each empty shot. Keep existing beats.", () => {
    const phrases = ACTIONS[kind];
    const gaps = shots.filter(empty);
    if (!gaps.length) return;
    gaps.forEach((shot, i) => append(shot, `S1 ${phrases[i % phrases.length]}`));
    commit();
  }, "quiet");
  fill.disabled = !shots.some(empty);
  row.append(fill);
  return row;
}
