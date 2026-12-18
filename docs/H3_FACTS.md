# What the writer knows about H3, and where it came from

Carried over from the earlier builder (`legacy-v1` tag: `h3_core.py`, `README.md` "What isn't confirmed",
`docs/H3_VALIDATION.md`, `docs/COMPATIBILITY.md`). `tests/test_write.py` pins the same text as `legacy-v1` for the
same scene. **Confirmed** means it follows MiniMax's or ComfyUI's published H3 guides; **mine** means it is a choice
made here that H3 has not been proven to need.

## Layouts (confirmed)
- `t2va`: `integrated_multimodal_description`, `overall_soundscape`, `non_diegetic_music`, each `label: text`, a blank
  line between. An empty sound section is `N/A`.
- `ref2va` (full reference): `subject_definitions`, `summary`, `retention_analysis`, `detailed_description`,
  `overall_soundscape`, `non_diegetic_music`; each label on its own line, its lines under it, a blank line between.
- The shot starts with `[Shot 1]`. Full-reference `detailed_description` usually runs 350–500 words (the checker
  notes when it is shorter).

## References (ComfyUI's MiniMax H3 Reference to Video node, v0.47.0)
- Sockets are numbered in order: `ref_image_0..8` are `<Picture 1..9>`, `ref_video_0..2` are `<Video 1..3>`. A video's
  soundtrack takes the next `<Audio n>` before the standalone audio files continue the count. At most 9 pictures,
  3 videos, 3 audio.
- Retention markers: `fully_preserved`, `partially_preserved`, `attribute_transfer`, `weak_reference` (pictures and
  videos); `fully_copy`, `partially_copy`, `reference`, `weak_reference` (audio).
- Task types in the summary, in this order: video editing, video continuation, keyframe completion, reference
  generation, audio reuse, audio reference. Nothing referenced: reference generation.
- Confirmed wording: the `fully_copy` audio line, the voice-timbre lines for `reference`, the copied-layer lines
  ("The copied ambience layer from <Audio 1> continues throughout the target video.", "<Audio 1> is directly reused as
  the complete audience-only score."), "The target video is an edited version of <Video 1>."
- Mine: the other retention explanations, the definition lines of a continuation source, a structure reference and the
  audio roles, `partially_preserved` for an editing or continuation source, a style picture as a `<Subject N>` with
  `(visual style)`, "taking selected attributes from" / "loosely based on".

## A subject kept from a reference
- From the earlier builder (wording 4): when a picture or video is kept fully or partly, the words do not describe the
  look it shows, and the retention line ends "Where the words and <Picture 1> differ, follow <Picture 1>." Its look
  written in words as well competed with the reference.
- New here (mine, not yet run on H3): a change you set is written in the definition after "now" ("the woman in
  <Picture 1>, now in a yellow raincoat"), and the retention line names what changes ("only its outfit changes, as
  described. Everything else follows <Picture 1>."). The checker flags your words that name a kept part.

## Camera, length, size
- The official camera moves: static shot, push in, pull out, zoom in/out, pan left/right, truck left/right, tilt
  up/down, pedestal up/down, arc shot, tracking shot, POV, shake slightly/strongly, roll clockwise/counterclockwise,
  with amount (small, large) and speed (slow, fast). The sentence ("The camera slowly pushes in.") is mine.
- Lengths are 17k+5 frames at 24 fps (124 ≈ 5.2 s, 243 ≈ 10.1 s, 362 ≈ 15.1 s, 481 ≈ 20.0 s). 1344×768 is the
  documented native size.

## The checker (from the guides' warnings)
- No negative prompt in H3: "no", "not", "without", "avoid"... can add the very thing. Describe what is there instead.
- Quoted words after "says", "asks"... read as dialogue; spoken lines belong in `<d>` tags (not in this version).
- Time ranges ("2-4s") are not how H3 takes cuts: single cut times only.

## Joiners in beats (mine)
`, then `, `, while `, ` as `, ` until `, ` and `. The owner confirmed H3 follows "then" and "now" (2026-12-17); the rest
have not been run on H3 yet.

## Not yet checked
- A real ComfyUI install of this version (the tests run the nodes without ComfyUI).
- How H3 follows a fully_preserved subject with a change written ("fully_preserved + changes (experimental)").
- The earlier builder's 12-case run on H3 (`legacy-v1:docs/H3_VALIDATION.md`) has not been redone for this version.
