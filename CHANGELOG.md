# Changelog

Every release, newest first. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the version
numbers follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- One look for every view. Director, Simple, Advanced and Take Lab share the palette in `web/ui.js` (warm amber for
  the web's picks, cool blue for yours) in place of three palettes. Small labels are no longer set in capitals.
- The storyboard frames follow the scene. A night market in rain is drawn as a city at night with rain; a kitchen as a
  room with a window; a beach as water. Before, every frame showed the same desert at sunset. It is still a sketch of
  the setting, not of the render.

### Fixed

- Reference to video: beats you wrote yourself keep their style and ambience when `reel` is left on Trailer. Before,
  they lost both and the soundscape read `N/A`. A trailer the app wrote into `beats` stays quiet, as planned.
- A held posture: the close moving shot of In action no longer says an animal "keeps running".

### Changed

- H3 Megastudio opens in Director with a reference-based timing preview, shot controls and a full-width timeline.
  Simple and Advanced retain the illustrated storyboard, reference switch and scene inspector.
- New H3 Prompt nodes and both reference examples start on Trailer: a timed character introduction with sound
  cues. Choose Showcase for the previous reel. Saved Showcase settings and custom beats still work.
- Sequence adds visual and sound cues across existing shots in one edit.
- Searchable Action, Sound and Scene tools and a single button to fill empty shots. Expanded the scene and cast
  library while keeping the default showcase. A saved seed now picks a different place, style or sound in most scenes, because the lists are longer: lock a pick to keep it.
- More room for editing shots, less for the schematic. Drag to select prompt text without jumping shots.
- Scene, subject and framing pickers start with the current wording instead of a blank field.

### Added

- Studio: a resizable workspace with a moving storyboard preview, draggable shots and prompt undo/redo.
- Take Lab: compare four prompt variants, keep shots and scene fields, save favourites for this session and mix
  individual shots without queuing a video. No change to workflow inputs or the default showcase.

### Added
- **Planned reels.** With `beats` empty the web plans the clip: `reel` (`showcase`, `reveal`, `in action`, `portrait`,
  `one take`, or `(off)`), cut for the clip's `seconds` and a `pace` (`calm`, `steady`, `brisk`, or `(auto)` from the
  scene): a showcase is 3 shots at 5 seconds, 5 at 10, 7 at 15. A new take is another scene and another cut of the reel.
  Keep take, or a change to a shot, writes the plan into `beats`, where it is yours.
- **What Subject 1 is.** `subject_kind` (person, animal, vehicle, object, place; `(auto)` reads it from the subject's
  words). The reel has the subject do what it can do: a car sits parked and rolls forward, a tower stands and the
  camera moves in. A vehicle and a place stay outdoors. In text to video the kind you set picks the subject, and the
  subject list gains vehicles, objects and places.
- **Hold an unusual build or posture.** `hold` and `hold_words` on the H3 Subject node: with a reference leading, the
  definition says the build, the posture or both stay exactly as shown ("with the exact build, proportions and posture
  shown there: very long arms, bent low"), the retention line repeats it for every shot, and a planned reel stops naming
  postures. The marker stays `fully_preserved`. Not yet run on H3.
- **The app is one screen that reads like the clip.** The cast and the scene are sentences whose phrases you click
  (dotted: the web's pick; solid: yours); each list shows the best fits and why, the clashes and why, and takes your
  own words. The reel is a storyboard, one drawn frame a shot in the clip's shape, over a ruler where cuts are dragged;
  the selected shot is a sentence and its beats. The prompt beside it marks the selected shot and lights what changed.
- The card on the node shows the reel as frames. The card, the app and the pickers share one look, with drawn icons, and
  follow ComfyUI's light or dark theme.
- **The app.** ✎ Edit prompt on the H3 Prompt node opens a full-window editor over ComfyUI: the clip (seconds, ratio,
  megapixels), the cast (the Subject and Reference nodes of the chain, edited in place, added and removed), the scene as
  chips (best fits first, clashes greyed with the reason, your own words), the shots and their beats, and the prompt,
  why and warnings beside it all, live. It edits the node's own values, so workflows and the API are unchanged.
- **Shots.** A beats line starting with `cut` begins a new shot, with its framing, camera move, pace and amount, a
  transition (`fade`, `cross-dissolve`, `wipe`) and an optional time (`cut 6.5: wide shot`). `?` lets the web pick the
  framing and the move. Written as the earlier builder wrote cuts: `[Shot 2] At 00:02.000, the camera cuts to a
  close-up of <Subject 1>.`; the summary says "across N shots" and each retention line lists the subject's shots.
- **The default is a showcase of Subject 1**: a new H3 Prompt node is in reference → video with a five-shot reel of S1.
  With no Subject node, S1 is "the main subject in <Picture 1>", kept whole.
- `examples/visual-word-magic_ref2va.app.json`: the example as a ComfyUI app (App mode).

### Changed
- `beats` is empty on a new node (the reel is planned). A workflow saved with the earlier default reel untouched is
  planned again; any other beats are yours as before. New inputs come last, so saved workflows keep their values.
- The lines a planned reel writes add nothing to the scene. Before, the default reel's own words could: "sharp enough
  to read" counted as indoors, which left the weather empty and hid outdoor options.
- With no picture Reference node, a picture a subject names is taken to be a picture of them (no note asks for a
  Reference node). The app's lists are ranked by the node; `web/rank.js` is gone.
- The "short description" note fires under 120 words (it was 350): a planned reel runs 150 to 400.
- **The H3 Prompt node shows a compact card** in place of the panel of rows: the size, length and shots, the prompt
  as it will run, ✎ Edit prompt, 🎲 New take and Copy. The rows and the picker moved into the app.
- **`seconds` replaces `length`** as the input: 1 to 15 in halves, written as the nearest H3 length (10 s → 243 frames).
  The `length` output still gives the frames.
- **`aspect_ratio` replaces `shape`**, with the ratio names of ComfyUI's Resolution Selector. **`megapixels` runs 0.1 to
  1.0 in tenths**; 1.0 at 16:9 is the native 1344×768.
- `mode` starts on `ref2va`. The example is the showcase: S1 kept whole from Picture 1.
- A field the beats already settle is not picked by the web: the Scene's framing and camera move when the first shot
  sets its own, and the action when the beats say what happens. `why` says so.
- A subject kept from a picture and left on `(auto)` is "the main subject" of that picture, not a pick of the web.
- A workflow saved before this has `length` and `shape` values in the places of `seconds` and `aspect_ratio`: set those
  two once after opening it.

The entries below this line describe the node as it was before the app.

### Changed
- **The H3 Prompt node has one panel instead of 26 widgets.** It shows a row per field (auto, locked or off), a picker
  (search, best fits first, clashes greyed with the reason, your own words on Enter), and the live prompt, why and
  warnings on the node itself, before you run. New take, Keep this take and Free all buttons. The rarely used inputs
  are under More. The hidden widgets still hold every value, so saved workflows and the API are unchanged.
- **The H3 Subject node is a card instead of 17 widgets**: who (a picker with your own words), name and where; the
  reference and how firmly it is kept; eight look parts that read *kept* while a reference leads and turn into changes
  as you write them (✕ keeps one again); and the line the prompt will write for them, live. `on change` shows only when
  it applies.
- The seed stays fixed after a run, so the preview is the take that runs.
- `on_change` values are shorter: `write changes (partial)`, `drop changes (full)`, `changes + full (experimental)`.
  A Subject node saved with an old value (only yesterday's example had one) stops the queue with "Value not in list":
  pick the new value once.
- With Subject nodes chained in, the subject field shows who they are instead of a pick nobody uses.

### Added
- **Size from a megapixel dial**: `shape` and `megapixels` on H3 Prompt (0.4 = 864×480 draft, 0.98 = native
  1344×768), out on `width` and `height`, using the maths of ComfyUI's Resolution Selector with Multiple 32.
- The example workflow wires length, width and height into the H3 node and has a LoRA loader in the model path,
  bypassed until you pick a file. Its preview boxes are gone: the prompt is on the node.
- `POST /vwm/preview`: the panel's live preview, the same build as a run. `POST /vwm/subject`: the Subject card's line.
- `tests/browser/`: the panel in the real ComfyUI frontend 1.59.15 against a stand-in server (from `legacy-v1`).
- An example workflow, `examples/visual-word-magic_ref2va.json`: a subject kept from a picture with one change, a
  subject the web picks, beats, and the prompt wired into ComfyUI's MiniMax H3 Reference to Video and on to Save Video.
  `tests/test_example_workflow.py` checks its links and runs its nodes.

## [2.0.0] - 2026-12-18

Rebuilt from the ground up as **visual-word-magic**: a few linked picks instead of about 100 dropdowns and a large
editor. The earlier builder (0.9.0 and the unreleased work after it, below) is kept whole at the `legacy-v1` tag.

### Changed (breaking)
- New nodes: **H3 Prompt**, **H3 Subject** and **H3 Reference** (category `prompt/visual-word-magic`). The old nodes
  (`H3PromptBuilder`, `H3PromptBuilderUI`) are gone, so a workflow saved with them shows them as missing; to keep using
  them, check out `legacy-v1` (see the README).
- Modes: `t2va` and `ref2va` only. `i2va`, `fl2va` and `l2va` are left for later, after research.
- One shot per clip; spoken lines (`<d>` tags) are not in this version.

### Added
- **The option web** (`web/graph.json`, `vwm/graph.py`): every option has traits. A pick adds its traits to the scene;
  the other lists rank by fit, hide what clashes, and `(auto)` fields fill in order, seeded. The `why` output says what
  each pick came from and what was hidden.
- **Manual controls on every field**: a list with `(auto)`, `(off)` and the options, and a text box that locks the field
  to your own words (they join the web through a small keyword lexicon). A fill dial (full / light / none), per-word
  weights, a ban list, and `+section:` / `=section:` lines to add to or replace any part of the prompt.
- **Beats**: an ordered list, one per line, with joiners (then, while, as, until, and, .), camera and sound beats,
  `?` for a beat the web fills, and an exact form `joiner | who | verb | object | manner | target | phase`.
- **Subjects kept from a reference**: each look part (build, outfit, hair, face, marks, colours, props, voice) is kept
  unless you write a change in it; what a change does to `fully_preserved` is your choice (lower to
  `partially_preserved`, drop the change, or keep both). The checker flags your words that restate a kept part.
- In ComfyUI, the lists re-rank live as you pick (`web/picks.js`, `web/rank.js`).

### Kept from the earlier builder
- The H3 layouts, the reference numbering of ComfyUI's reference node, the definition, retention, summary and audio
  lines, the official camera moves, the 17k+5 frame rule and the checker's rules, with tests that pin the same text as
  `legacy-v1` for the same scene. See `docs/H3_FACTS.md`.

## Legacy, after 0.9.0 (never released; kept at the legacy-v1 tag)


### Added
- **Beats in a shot** (step 3 of the plan in issue 13). A shot can be written from an ordered list of up to 8 beats: an
  action, a spoken line, the camera move, someone coming in or leaving, a sound. Rows join as a new sentence, with
  "then", or with "while"; **Turn into beats** fills the list from the shot's fields in today's order. New fields only
  (`s{i}_beats`, `s{i}_b{k}_kind|who|what|toward|join`), so no saved node's text changes and the wording version stays
  at 4. See "More to say in a shot" in the README.
- **A shot of, and how a line is said** (steps 1 and 2 of the plan in issue 13). A shot's framing can name who or what
  it is on ("a close-up of the woman", or your own words), and each spoken line can say how it is delivered ("shouts
  with light annoyance"). Both are new fields (`s{i}_of`, `s{i}_l{k}_tone`), so no saved node's text changes.
- **More to say in a shot** (asked for after the first real H3 runs: the clips were limited by the prompts). Up to three
  actions in order per person per shot ("walks slowly forward, then sits and watches"); what has changed about someone
  since an earlier shot, for that shot only ("the woman, now in a yellow raincoat, looking exhausted"); a cross-dissolve,
  fade or wipe into a shot beside the hard cut; and your own words in a list, typed through the pencil beside its name
  and written where a pick would be. All four sit on fields a saved node does not have, so no saved node's text changes
  and there is no new wording version. The saved state gains a `typed` list (the fields that hold your own words), which
  the node uses only to check them as typed text. See "More to say in a shot" in the README.
- **App Mode.** In a ComfyUI app the builder is one input called **Prompt**: a card with the mode, the length, the start of
  the prompt under its section names, and an **Edit prompt** button that opens the editor over the app (where it says
  **Save**). `examples/ref2va_builder.app.json` is the example workflow saved as an app, with the inputs Prompt, Picture 1
  and Seed. See "In an app (App Mode)" in the README.
- Wording 4: a reference leads the words. In Full reference, someone whose source is a picture or a video kept as
  fully_preserved is written only as who they are in it ("<Subject 1> is the woman in <Picture 1>."); their age, build,
  proportions, look, hair, marks, colours and wardrobe are held back, and a shot adds only their expression, mood and what
  they hold. partially_preserved does the same but writes a wardrobe that is set as a change ("now in a long red wool
  coat"). Their retention line ends "Where the words and <Picture 1> differ, follow <Picture 1>." A note lists what is held
  back and suggests Reference size Max. attribute_transfer and weak_reference keep the words. Nodes saved with wording 2
  or 3 keep their text until they are saved again (the editor says so when it matters).
- **Edit by hand** on the Prompt panel: edit the whole final prompt; the node sends that text as it is (saved as
  `state.edit`). A note says when the settings have changed since; **Back to generated** drops the edit.
- The **general** option pack: 832 everyday options across every list (places, times, weather, light, framings, camera,
  styles, people, clothes, actions, sounds, music, voices, the cast's details), on for every new builder node.
- `"default": false` in a pack's `pack.json` keeps it off for new nodes.
- Seven indie film packs (418 options), off for a new node: shot grammar, lighting setups, low-budget locations, film
  looks, weather and atmosphere, wardrobe and props, and genre kits.
- Wording 3: a person's body holds up under clothes and cosmetics. When a build or proportions are set, the build and
  proportions come right after who they are, then the hair, then what they wear, closed by "the clothes fitted to that
  build"; every later shot says the body again ("The woman, still heavyset, with a barrel chest and thin legs, ...");
  someone with a build and four or more look details gets a note. People with no build set read as before. Nodes saved
  with wording 2 keep their text until they are saved again (the editor says so when it matters).
- A **Proportions** row under More details, and the **bodies** pack (on for a new node): 18 stronger builds, 24
  proportions for people, and 14 body shapes for animals and creatures.
- A map of the repository for coding agents and new contributors. `AGENTS.md` says where things live and where to go for
  each kind of task; `docs/map/CONTEXT.md` says what each name means, what is generated and what never changes;
  `docs/map/effects.md` says, for each kind of change, what else has to move and which checks prove it. Codex reads
  `AGENTS.md` by itself, and the one-line `CLAUDE.md` sends Claude Code to it. The roadmap's layout table and test list
  now point there and at the README.

### Changed
- The summary on the builder node is now a card: the mode by its name and the facts in plain words (`Full reference · 5.17 s ·
  1 shot · 1 subject`), the warning count beside them, and the start of the prompt in whole lines with its tags picked
  out. Under Nodes 2.0 it keeps its height however long the prompt is, and its line about where the length and the size
  come from stays right without a canvas redraw. Saved workflows are read as before, and nothing about the queued text changes.
- The editor window fades in once the editor is ready (no white flash), opens in ComfyUI's light or dark theme unless
  you picked one in the editor, fills the screen on a phone, closes with Esc or a click beside it even while it loads, and
  gives the keyboard focus back to where it was opened.
- The **library** pack is now "niche extras" and is off for a new node. A node saved with it on keeps it on.
- The library's ages "in their forties" and "in their fifties" read "forty-something" and "fifty-something", so they
  fit before a noun ("A forty-something woman" instead of "A in their forties woman"). A saved node with the old words is
  read with the new ones, and its random picks are the same options as before.

### Fixed
- The editor's preview and the queued prompt now agree for a person or thing whose name starts like an article and is
  none ("a-list actor", "the-man"): the editor wrote "a-list actor ..." where the node wrote "An a-list actor ...". The
  node's text is unchanged; the editor now reads the first word as the node does.
- The editor no longer asks Google Fonts for its typefaces, so opening it makes no request outside your computer. It uses
  the fonts already on the system, as it did whenever the request failed.
- A mistake in one of your own option packs, or in `prompt_options.json`, no longer stops both nodes from loading. The
  broken pack is left out (the built-in options are used for a broken `prompt_options.json`), and the startup log and the
  node's warnings say which file and what to fix. A broken built-in (core) pack is still an error.
- A `builder_state` damaged by hand or cut off (a number where words belong, a source "Picture x", a length of 1e999)
  stops the run with "builder_state isn't in the format the editor writes" instead of a Python error.
- Docs: the general pack has 832 options (not 835), and CI runs four Python versions.

### Tests
- `tests/browser/test_app_mode.py`: the extension inside the real ComfyUI frontend 1.59.15 (an app with Run, the classic
  node, Nodes 2.0), served by a stand-in for ComfyUI's server. CI runs it. `tools/check_workflow.py` also checks an app's
  inputs and outputs.
- The random parity check now also draws the rest of the cast card, the group, the extras, frame anchors, audio voices,
  task picks and names that start like an article. It finds the mismatch above in 28 of 200 cases without the fix.
- `tests/run_py.sh` runs each test file once (it ran each twice).
- `tests/test_map.py`: the map fails the build when it names a file, a function or a heading that is no longer there,
  when a generated file or a top-level folder is missing from it, or when `CLAUDE.md` holds more than its one line.

## [0.9.0] - 2026-12-16

The first numbered version. It is everything on `main` up to this date; earlier work was not versioned. It stays below 1.0.0
until the checks that need a real ComfyUI ([docs/COMPATIBILITY.md](docs/COMPATIBILITY.md)) and a real H3 model
([docs/H3_VALIDATION.md](docs/H3_VALIDATION.md)) have been run.

### Added
- The editor node (MiniMax H3 Prompt Builder) next to the classic dropdown node, with a live preview that is the queued prompt.
- The redesign's 18 tasks (see ROADMAP.md): conversations, "(as in the picture)", references and Config, `seconds` /
  `width` / `height` sockets and a `ref_image_size` output, cuts as proportions, camera and cut chips, seven looks, graph
  reading, the Wiring card, Cast & stage with relations and formations, batch dice for the cast, the saved-character
  library, MiniMax's full reference layout, task types, the summary and audio roles.
- The Megapixels row (Native, 0.3, 0.4 or a typed number), with ComfyUI v0.47.0's Resolution Selector maths.
- Option packs (format 2): stable ids, aliases, tags, a JSON Schema and `tools/check_packs.py`; lists fetched when needed,
  a search picker, and the **library** pack of 925 more options, on per node.
- Reliability (audit phase 2): a seeded random parity test (`tests/browser/test_parity_fuzz.py`, 200 cases on every push
  and 2,000 with a new seed every night); a JSON Schema for `prompt_options.json` with `tools/check_config.py`, also run
  when ComfyUI loads the nodes so a broken hand edit is reported in the console; CI on Python 3.10, 3.11, 3.12 and 3.13; the
  example workflow checked against the script that writes it.
- Release readiness (audit phase 3): this changelog, version numbers (`__version__`, `pyproject.toml` for the Comfy
  Registry), `tools/comfy_smoke.py` for a real ComfyUI, `tools/h3_eval_set.py` for checking prompts against the H3 model.

### Fixed
- The nodes did not load on Python 3.10 or 3.11 (a quote inside an f-string that only Python 3.12 and newer accept, in the
  full-reference summary). Found by the new CI matrix.
- The five defects of the outside audit (ROADMAP.md, "Audit fixes"), each with a test that failed first.

### Compatibility
- Nodes saved before the redesign keep their exact prompts (410 recorded cases), except that nobody is drawn into an
  empty subject slot any more (11 of those cases).
- Nodes saved before option packs keep drawing from the built-in options.

[Unreleased]: https://github.com/smas296-art/vigilant-waffle/compare/v0.9.0...HEAD
[0.9.0]: https://github.com/smas296-art/vigilant-waffle/releases/tag/v0.9.0
