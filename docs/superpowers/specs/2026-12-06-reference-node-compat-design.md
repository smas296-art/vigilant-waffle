# Compatibility with ComfyUI's MiniMax H3 nodes (noodle workflows) — design

Date: 2026-12-06 · Status: approved in chat ("bi'ithnillah", 2026-12-06 16:02)

## Why

The user's real workflow (ComfyUI v0.47.0, `vastai/comfy:v0.47.0-cuda-12.9-py312`) feeds a prompt text box, a
Resolution Selector and a duration → frames expression into core **MiniMax H3 Reference to Video**
(`MiniMaxH3ReferenceToVideo`). The builder should drop into that graph in place of the prompt box and label
references exactly as that node presents them. The user wants every reference type (images, videos with
soundtracks, standalone audio), although they don't have video/audio files yet.

## Facts this rests on (ComfyUI v0.47.0 source)

- `MiniMaxH3ReferenceToVideo` inputs: `prompt` (STRING), `width`/`height` (INT, step 32), `length` (INT, 5–3600,
  "trained range is ~124-362"), `ref_image_size`, Autogrow `ref_images` (`ref_image_0`…`ref_image_8`: TemplatePrefix max=9 names `range(max)`),
  `ref_videos` (`ref_video_0`…`2`, IMAGE frames, 24 fps, 2–15 s), `ref_video_audios` (`ref_video_audio_0`…`2`,
  soundtrack of the same-numbered video), `ref_audios` (`ref_audio_0`…`2`). (Corrected after the final review: the first draft said 0…9 and 0…3.)
- Presentation order and labels (`nodes_minimax_h3.py`, `minimax.py` tokenizer): connected images in socket order
  → `<Picture 1..>` (empty or bypassed sockets are skipped, so later pictures move up); then each video in order,
  its soundtrack (if connected) taking the next `<Audio j>` **before** its `<Video k>`; then standalone audio
  continuing the `<Audio>` count. Ordinals are 1-based per type.
- `MiniMaxH3ImageToVideo` covers t2va / i2va / fl2va / l2va: `first_frame`, `last_frame` → `<Picture 1>`,
  `<Picture 2>` (last only → `<Picture 1>`), matching today's alignment lines.
- Length: `align_frame_count` rounds **up** to the next 17k+5 (minimum 5). The user's expression does the same.
- No practical prompt length limit (`max_length=99999999`); `disable_weights=True`, so `(S1)` stays literal.
- Built-in nodes supply the new references with no add-ons: **Load Video** → **Get Video Components** (`images`,
  `audio`) and **Load Audio**.
- Frontend 1.59.15 restores widgets positionally on load (named restore only in a special path), so new classic
  widgets go at the end; `forceInput` inputs add a socket without a widget.

## Goals

- References mirror the node: up to 9 pictures, 3 videos (each with an optional soundtrack), 3 standalone audio.
  Labels are computed with the node's rule, and each card says which socket to plug into.
- Subject "source" and shot "frame anchor" offer every picture/video in use.
- Length snaps up like ComfyUI; lengths over 362 frames get a non-blocking note.
- The builder node gains an optional `length` socket; when wired, the prompt's timing uses it and
  `length_frames` passes it through (snapped up).
- A copy of the user's workflow with the builder wired in, plus bypassed Load Video / Get Video Components /
  Load Audio nodes, delivered privately; a generic example (official model filenames) in the repo.
- Builder preview == queued prompt, as before; old saved states and old classic workflows keep working.

## Non-goals

- App (linear) mode. Inspecting media files (fps, duration) — the builder can't see them.

## Design

**One data model for builder state and classic inputs** (no counts stored; "in use" = role isn't `(unused)`):
- `pic1_role`…`pic9_role` (existing roles; ids 1–4 unchanged).
- `video1_role`…`video3_role` (existing roles); `video{k}_soundtrack`: `(none)` or a retention
  (`fully_copy`, `partially_copy`, `reference`, `weak_reference`).
- `audio1_role`…`audio3_role`: standalone audio slots = `ref_audio_0..2` (ids 1–2 unchanged).
- Subject `source`: `(none)`, `Picture 1..9`, `Video 1..3`. Shot `anchor`: `(none)`, `Picture 1..9`.

**Labels:** `<Picture n>` = picture slot n; `<Video k>` = video slot k; `<Audio j>` numbered over in-use
soundtracks (video order) first, then in-use standalone slots. Old states (no soundtracks) keep their labels.
A gap (slot n unused while a later slot is used) is a warning: "the node numbers connected inputs in order, so
leave no gaps". retention_analysis order: subjects, style pictures, frame anchors, then for each video its line
and its soundtrack line, then standalone audio — today's wording for existing cases is unchanged; a soundtrack
line reads `<Audio j>: r - <Audio j> (the soundtrack of <Video k>) …`.

**Builder References tab:** count selectors (Pictures 0–9, Videos 0–3, Audio 0–3) show that many cards; each card
shows its label and socket (`ref_image_{n-1}`, `ref_video_{k-1}` + `ref_video_audio_{k-1}`, `ref_audio_{j-1}`);
lowering a count sets the hidden slots to `(unused)`. On load the counts come from the highest slot in use.
In i2va/fl2va/l2va the cards keep today's First/Last meaning; video/audio cards are dimmed outside ref2va.

**Classic node:** new widgets appended at the end of `optional`, in this order: `pic5_role`…`pic9_role`,
`video2_role`…`video3_role`, `video1_soundtrack`…`video3_soundtrack`, `audio3_role`; `PICS` and
`SOURCES` widen. Old workflows load with the new widgets at their defaults.

**Length:** `snap_len(n)` = round up to 17k+5, at least 22, at most 481 for the custom box. Optional `length`
input (`INT`, `forceInput`) on both nodes; when connected it wins (rounded up, minimum 5, no 481 cap), and the
warnings output says so ("Length comes from the length input: N frames"). Any length over 362 adds the note
"Longer than H3's trained range (~124–362 frames); untested."

## Approaches considered

- Counts stored as fields vs. derived from roles: derived (no extra classic widgets, old states need no
  migration). Picked.
- Renumbering labels to skip unused slots (mimicking a gap) vs. fixed slot labels + gap warning: fixed labels;
  hidden renumbering would confuse which socket is which. Picked.
- Length override as a builder setting vs. a socket: socket, because the user's duration expression already
  produces it in the graph. Picked.

## Testing

Python tests for labels (soundtrack-first numbering, gaps), new fields, length rounding and the length socket;
browser tests for the References tab (counts, labels, sockets, migration from old states); parity 60/60 with
setups that include videos, soundtracks and standalone audio; a structural validator for workflow JSON (links
match both ends, ids unique, widget counts match the node definitions) run on both workflow files.
