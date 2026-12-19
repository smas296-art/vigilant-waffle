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
- The first shot starts with `[Shot 1]`. The guides' full-reference examples run 350–500 words of
  `detailed_description`. Mine: the checker notes a description only under 120 words; the reels planned here run 150 to
  400, and the owner reported good clips from the default showcase, which is in that range (December 2026).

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
- Mine: the `seconds` input runs 1 to 15 (15.1 s, 362 frames, is the top of the range H3 was trained on) and is written
  as the nearest 17k+5 length. The earlier builder rounded a seconds socket up to the grid; for 5, 10 and 15 seconds
  both give 124, 243 and 362.
- Mine: `megapixels` runs 0.1 to 1.0 in tenths with ComfyUI's Resolution Selector maths (Multiple 32), except that 1.0
  at 16:9 gives the native 1344×768 where that sum gives 1376×768, so the top of the dial is the size H3 was trained at.

## Shots
- A shot after the first opens with its cut time and what the camera cuts to: `[Shot 2] At 00:05.100, the camera cuts
  to a close-up of <Subject 1>.` The cut is hard unless another transition is asked for (`the shot fades to`,
  `cross-dissolves to`, `wipes to`): the base guide, 4.2. This is the earlier builder's wording, kept equal.
- In t2va the shots follow each other in `integrated_multimodal_description`; in ref2va each shot is a line of
  `detailed_description`. The summary reads "It runs 10.1 seconds across 5 shots." and a subject's retention line
  lists the shots they are in ("appears in [Shot 1], [Shot 3]"). All as the earlier builder wrote them.
- Differs from the earlier builder: there each shot had its own setting fields, written after the framing ("a
  close-up: in a cozy cafe."). Here the scene is set once, in Shot 1; a later shot writes only its framing, unless you
  put words after it on the cut line ("cut: wide shot, on the roof" -> "a wide shot: on the roof."). The fewer
  repeated words is my choice; whether H3 holds a place better when every shot names it is not tested.
- Mine: cuts without a time share the clip evenly, to a tenth of a second (the earlier builder did the same); a framing
  names a subject by their label in ref2va; `?` on a cut line lets the web pick a framing and a move, never the same as
  the shot before.

## The default: a trailer for Subject 1 (mine)
- A new H3 Prompt node is in ref2va with a planned trailer for S1. With no Subject node chained, Subject 1 is
  "the main subject in <Picture 1>", `fully_preserved`, and a picture reference is taken as given. The reel's words say
  where to look and what moves, not what the subject wears or looks like. The five-shot arc (opening, signal,
  launch, pivot, hero) and seeded sound cues are editorial choices, not H3 requirements. Short cuts retain the
  ending. Auto style and ambience are omitted for reference trailers; manual picks win. The planner reads text,
  not image pixels. The retention line asks H3 to prefer the picture, not a guarantee of identity.
- A subject kept from a picture or video and not named is written the same way ("the main subject in <Picture 2>").
- The owner reported good clips on H3 from version 2.0's default (December 2026: "the clips are perfect"). That
  default was the five-shot showcase; the planned showcase for a person at ten seconds and a steady pace, with each
  shot's first camera, is the same text word for word (`tests/test_reels.py`). Which subjects and settings those clips
  used is not recorded here.
- Not tested on H3: whether "the main subject" picks the right one in a picture of several. Name the subject, or say
  where they are in the picture, when it shows more than one.

## Planned reels, kinds and pace (mine)

Suspense, Pursuit and Luxury Reveal use weighted cuts rounded to tenths. Each reserves 1.2 seconds per shot
before distributing spare time. The framing choices, timed sounds and choreography are editorial suggestions,
not H3 requirements or guarantees. Applying one does not analyse the picture or generate video.

- The other reels (`reveal`, `in action`, `portrait`, `one take`), the lines for an animal, a vehicle, an object and a
  place, the shot counts for other lengths and paces (about two seconds a shot; calm ×1.3, brisk ×0.75; never under
  1.2 seconds), and the choice among two or three camera moves a shot: all my choices, none run on H3 yet. They are
  built from the same parts as the showcase that was: one framing, one thing the subject does, one or two sentences on
  what the view shows, one official camera move.
- The kind is read from the subject's words (the last known word before a preposition: "a woman on a horse" is a
  person). Not known: a person, and the app says it is assumed.
- A vehicle and a place rule out indoor options; a set kind rules out subjects of the other kinds.

## Holding an unusual build or posture
- The owner's finding (December 2026): H3 does not reliably keep an abnormal build or posture from a reference, and
  wording in `subject_definitions` can make it.
- Mine, not yet run on H3: the wording. The definition ends ", with the exact build and proportions shown there" /
  ", in the exact posture shown there" / ", with the exact build, proportions and posture shown there", then a colon
  and the owner's own words for what the picture shows. The retention line adds "<Subject 1> holds its build and
  proportions as <Picture 1> shows them, in every shot." The marker stays `fully_preserved`: nothing changes, so
  nothing is a change. With the posture held, a planned reel of a person or an animal names no posture ("keeps its own
  posture", "moves toward the camera in its own way of moving").
- To check on H3: whether saying it once in the definition is enough, whether the retention line helps or is noise,
  and whether naming the trait ("a very long neck") works better than "exactly as shown".

## The checker (from the guides' warnings)
- No negative prompt in H3: "no", "not", "without", "avoid"... can add the very thing. Describe what is there instead.
- Quoted words after "says", "asks"... read as dialogue; spoken lines belong in `<d>` tags (not in this version).
- Time ranges ("2-4s") are not how H3 takes cuts: single cut times only.

## Joiners in beats (mine)
`, then `, `, while `, ` as `, ` until `, ` and `. The owner confirmed H3 follows "then" and "now" (2026-12-17); the rest
have not been run on H3 yet.

## Not yet checked
- The planned reels other than the person showcase, and the hold wording (above).
- How H3 follows a fully_preserved subject with a change written ("changes + full (experimental)").
- The earlier builder's 12-case run on H3 (`legacy-v1:docs/H3_VALIDATION.md`) has not been redone for this version.
