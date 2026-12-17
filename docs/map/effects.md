# What moves with it: read before you change something

One job: for each kind of change, name what else has to move, what must stay still, and which checks prove it. A section
lists only what the change touches directly; follow the code for the rest. Read the sections your change touches (often
one, sometimes two or three) and skip the others. Where a section and the code disagree, the code is right: fix the
section. Paths are counted from the repository root; `file::name` is a definition in that file.

Before any change, and before any check:

- Look at what is there. Search for the thing you were asked to add: part of it often exists already, and then the
  change is smaller than its section.
- Build, then test. After a change to `web_src/builder.html` or to `options/`, run `python tools/build_packs.py` (for
  options), then `python tools/build_pages.py`. The browser suites open the built pages, not the source.
- A section's Run line names the checks aimed at that kind of change. It is not everything that can fail: other tests
  hold the same names, lists and counts. Before you push, run them all ([Tests](../../README.md#tests)), or let CI.
- Install what the checks need. The browser suites need Playwright with its Chromium. Three more packages are passed
  over with one printed line when missing, so a green run can have checked less than CI does: jsonschema (without it the
  two checkers leave out their schema part), and aiohttp with the ComfyUI frontend at the version CI installs
  (`.github/workflows/tests.yml`; without them `tests/browser/test_app_mode.py` is skipped).

## The words of the prompt, or its numbers (sizes, lengths, cut times)

- Find it first: search `h3_core.py` and `web_src/builder.html` for a few words of the sentence. Most sentences are put
  together by small helpers, called from `h3_core.py::H3PromptBuilder.build` and
  `h3_core.py::H3PromptBuilder.ref_sections` in Python and from `web_src/builder.html::compose` in the editor.
- Moves with it: the same rule on the other side, in the same pull request. Most helpers exist twice, and many of the
  Python ones name their twin in their first lines. The editor's preview must equal the queued prompt, so widen
  `tests/browser/test_parity_ui.py` until the new case really occurs.
- A sentence that a saved node can already write does not change. The new text is a new wording version, and a node
  keeps the version it was saved with (`docs/RELEASING.md` says which changes count). For a new version: raise
  `h3_core.py::WORDING_MAX` and `web_src/builder.html::WORDING`; teach the two readers the new number
  (`h3_core.py::wording_of`, `web_src/builder.html::wordingOf`); in Python put the rule behind the new number; the editor
  writes only the newest, and tells a node saved with the one before (`web_src/builder.html::OLD3_TEXT` is the pattern).
  Three test files hold the newest number (`tests/test_wording.py`, `tests/browser/test_embed.py`,
  `tests/browser/test_extension.py`), and the first two use the one after it as their "saved by a newer editor" case.
  This map holds it too.
- Also: the manual, which counts the wordings near its top and shows each in its own section;
  [What isn't confirmed](../../README.md#what-isnt-confirmed) if the text is not a quote from a guide; `CHANGELOG.md`.
- Must not move: the classic node's text, and the text of any node saved earlier. `tests/test_baseline.py` replays the
  classic node and nodes saved before the redesign; `tests/test_ref_format.py` replays 40 whole prompts of the text and
  image modes in wording 2. A recording never changes: if a replay differs, the change is wrong. Full reference in
  wording 2, and every later wording, have no recording of whole prompts. Their tests hold only the sentences they
  name, so an edit to one of those can pass every check and still change saved nodes.
- Run: `sh tests/run_py.sh`, `python tests/browser/test_parity_ui.py`, `python tests/browser/test_parity_fuzz.py`,
  `python tests/browser/test_embed.py`; for a new wording version also `python tests/browser/test_extension.py`.

## The checker (a warning, a note, a stop)

- Find it first: search both long files for a few words of a note. In Python a note is a pair (does it stop a strict
  run, the message) added to the `notes` list of `h3_core.py::H3PromptBuilder.build`, by `build` or by a helper that is
  handed the list: `h3_core.py::check_free_text` for what a user typed into a free-text box, `h3_core.py::shot_lines`
  for spoken lines. A few notes are the builder node's own (`h3_ui.py::NEWER_NOTE` and its neighbours). In the editor a
  note is pushed to `W` with its tab, in `web_src/builder.html::compose` and in the twins of those helpers.
- Moves with it: both sides. `tests/browser/test_parity_ui.py` compares the prompt, the size, the length and the notes
  its pattern matches (`tests/browser/test_parity_ui.py::NOTE_RE`); the random run compares the first three. A note the
  pattern does not match is compared nowhere, so add yours to it, with a case in which the note occurs. The manual
  lists the rules under [Prompt checker](../../README.md#prompt-checker): add yours there too.
- Must not move: the notes of the classic node and of nodes saved before the redesign. The recordings hold the
  `warnings` output next to the prompt (`tests/test_baseline.py`; `tests/test_ref_format.py` for its 40 cases), so a new
  note goes behind a wording number, as `h3_core.py::look_note` does. Whether a node saved with a later wording may gain
  a note is written down nowhere: ask the owner.
- Run: `sh tests/run_py.sh`, `python tests/browser/test_parity_ui.py`, `python tests/browser/test_embed.py`.

## How the editor looks or behaves (not the words)

- Open: `web_src/builder.html` only.
- Moves with it: `js/builder.html` and `docs/index.html`, by `python tools/build_pages.py`; commit them with the source.
- Must not move: the Python, or the saved state. If a field id or a key changes, the next section applies.
- Run: `python tests/browser/test_embed.py`; for lists and pickers also `python tests/browser/test_packs_ui.py`.

## The saved state (a field's id, a key of `builder_state`)

- Open: `web_src/builder.html::stateForSave` and `web_src/builder.html::migrate`; `h3_ui.py::state_to_kwargs`,
  `h3_ui.py::upgrade_vals`, `h3_ui.py::RENAME`. `web_src/builder.html::saveToNode` adds what the card shows.
- Moves with it: the table from a field to its option list, which exists twice (`h3_packs.py::FIELD_CATS`,
  `web_src/builder.html::catOf`); the saved states written out in `tools/make_example_workflow.py`,
  `tools/h3_eval_set.py` and `tools/comfy_smoke.py`; the random states of `tests/browser/test_parity_fuzz.py`, which only
  cover the fields they know.
- A dropdown that takes the user's own words (`web_src/builder.html::setOwn`) is listed in the state's `typed`, which the
  node reads only to check that text (`h3_ui.py::state_to_kwargs`). A new list that should take them gets `own:true`.
- A shot's beat list (`h3_core.py::shot_beats`, `web_src/builder.html::shotBeats`) is written by a block of its own in the
  build and in `compose()`: a new kind of beat, or a new way to join two, is added to both, to `tests/test_flex.py` and to
  the beat plan in `tests/browser/test_parity_ui.py::flex_js`.
- Must not move: how a state saved so far is read. Add a key; never rename one or give one a new meaning.
- Run: `python tests/test_ui_node.py`, `python tests/browser/test_parity_ui.py`, `python tests/browser/test_parity_fuzz.py`.

## A node's sockets, widgets or outputs

- Open: `h3_ui.py::H3PromptBuilderUI`.
- Moves with it, because each holds its own copy: the add-on (`js/h3_builder.js::SOCKETS` for the input sockets;
  `js/h3_builder.js::OUTPUTS` and `js/h3_builder.js::OUTPUT_TYPE` for the outputs its Wiring card connects, so a new
  output joins those two only if the card should wire it); the fake frontend's node
  (`tests/browser/fake_comfy/index.html`); `tools/make_example_workflow.py::BUILDER_IN` and
  `tools/make_example_workflow.py::BUILDER_OUT`, then the examples; for a widget, `tools/check_workflow.py::KNOWN`; the
  tests that count the outputs (`tests/test_baseline.py::run_ui`, `tests/test_clip.py::test_ref_image_size_output`); the
  [Outputs](../../README.md#outputs) table; and the by-hand check for an output that appears on a workflow saved before
  it existed (`docs/COMPATIBILITY.md`). `tools/comfy_smoke.py` compares names and order on a real install.
- Must not move: anything that exists. A saved link stores the position of its socket, so a new socket or output goes
  at the end. The classic node gets no new widget, ever. In `tests/test_baseline.py` only that count moves, never the
  recording.
- Run: `python tests/test_workflows.py`, `python tests/test_length.py`, `python tests/test_clip.py`,
  `python tests/test_baseline.py`, `python tests/browser/test_extension.py`.

## An option, or an option pack

- Open: the pack's folder under `options/`, and `options/schema.json`. An everyday option goes in `options/general/`, a
  niche one in `options/library/`, or in a pack of its own; [Option packs](../../README.md#option-packs) has the format.
- First read the test for your pack in `tests/test_packs.py`: it holds how an option's words must fit the sentence they
  go into, and that nothing repeats a built-in option.
- Moves with it: `docs/options/`, by `python tools/build_packs.py` (and `prompt_options.json`, which is built from the
  `core` pack alone); then the two built pages, by `python tools/build_pages.py`, which carry the options file and the
  index of the packs. A pack's number of options is written by hand: in its own description
  (`options/general/pack.json`), and in the manual, the roadmap and the changelog. Search for the old number.
- To reword an option keep its `id` and put the old words in `aliases`, so saved workflows still find it.
- New options change what a seed draws for a field marked to vary, in every node that has the pack on. That is allowed;
  a field set by hand never moves (`docs/RELEASING.md`).
- Must not move: the built-in lists that `tests/test_baseline.py::test_frozen_option_lists` holds, word for word and in
  order. A new kind of list is a new top-level key of the options file. Give it a built-in fallback in the Python and in the
  editor, because an options file someone edited by hand before your change does not have it; add it to
  `schemas/prompt_options.schema.json`, and put what a schema cannot check into `h3_config.py::semantic_problems`.
- Run: `python tools/check_packs.py`, `python tools/check_config.py`, `python tests/test_packs.py`,
  `python tests/browser/test_packs_ui.py`.

## A look, or a camera and cut chip

- Open: the looks are a table in the core pack (`options/core/pack.json::looks`), with the same table built into the
  Python as a fallback (`h3_core.py::LOOKS`; `tests/test_clip.py` holds the two equal). The chips are the editor's
  (`web_src/builder.html::MOUNTS`).
- Moves with it: `prompt_options.json` and the two built pages, by the two build commands at the top of this page. A
  look's name is also listed in two tests (`tests/test_clip.py`, `tests/browser/test_embed.py::LOOK_NAMES`) and has its
  colour bar in the editor's styles (search `web_src/builder.html` for `data-look`); the manual and the roadmap say how
  many looks there are.
- A saved state names its look, and the node reads the look when it runs: a field marked to vary is drawn inside the
  look's lists (`h3_core.py::look_pool`, `web_src/builder.html::lookPool`). So a change to a look that exists changes
  what a seed draws in every node saved with it. `docs/RELEASING.md` names only a new look as a change that leaves saved
  workflows as they were: ask the owner before you change one that exists, and keep its name.
- A chip is different. It fills ordinary fields in the editor, and the node reads those fields and never the chip
  (`h3_ui.py::DROP`), so a chip can only write what a dropdown can.
- Must not move: a look names only fields and options that exist. `python tools/check_config.py` says when one does not.
- Run: `python tests/test_clip.py`, `python tests/browser/test_parity_ui.py`, `python tests/browser/test_embed.py`.

## The card on the node, the editor window, wiring fixes, App Mode

- Open: `js/h3_builder.js`. The card is drawn by `js/h3_builder.js::paintFace` and styled in
  `js/h3_builder.js::addStyle`, from what the editor saved with the state (`web_src/builder.html::saveToNode`: a summary,
  the start of the prompt, the number of warnings). What is saved already needs only the add-on; anything more is a
  change to the editor and to the saved state as well.
- Moves with it: the messages between the add-on and the editor, named on both sides (the add-on and
  `web_src/builder.html`): `h3pb:init`, `h3pb:ready`, `h3pb:save`, `h3pb:cancel`, `h3pb:requestClose`, `h3pb:unsaved`,
  `h3pb:fix`, `h3pb:fixed`, `h3pb:cat` and those that start `h3pb:chars`. The page that plays the add-on in the editor's
  tests (`tests/browser/harness_embed.html`) sends the first and answers the last two itself.
- What only a real ComfyUI can show goes on the by-hand list in `docs/COMPATIBILITY.md`, and on the two lists that
  repeat it for their readers: [Needs someone with a running ComfyUI](../../ROADMAP.md#needs-someone-with-a-running-comfyui)
  in the roadmap and [What isn't confirmed](../../README.md#what-isnt-confirmed) in the manual. Add it to all three.
- Must not move: the queued prompt (the node runs from its saved state even when the add-on fails to load), and
  nothing in the user's graph without a click.
- Run: `python tests/browser/test_extension.py` (a fake frontend) and `python tests/browser/test_app_mode.py` (the real
  frontend, behind a fake server).

## The routes the editor reads

- Open: `__init__.py` (`/h3pb/config`, `/h3pb/packs`, `/h3pb/pack/...`) and `js/h3_builder.js::getJSON`.
- Moves with it: the fake frontend's answers in `tests/browser/fake_comfy/scripts/api.js`; `tools/comfy_smoke.py`, which
  asks a real install for them. The stand-alone page reads `docs/options/` instead, so it does not move.
- Run: `python tests/test_register.py`, `python tests/browser/test_extension.py`.

## The example workflow or the example app

- Open: `tools/make_example_workflow.py`. Never the files in `examples/`.
- Run: `python tools/make_example_workflow.py`, then
  `python tools/check_workflow.py examples/ref2va_builder.json examples/ref2va_builder.app.json` and `python tests/test_workflows.py`.

## The ComfyUI or frontend version the nodes are built for

- Open: `docs/COMPATIBILITY.md`.
- Moves with it: the version CI installs (`.github/workflows/tests.yml`); the fake frontend, laid out the way that version
  serves add-ons (`tests/browser/fake_comfy/`); the page markers App Mode is found by (`js/h3_builder.js::APP_INPUT`); the
  maths copied from ComfyUI's own source (`h3_core.py::mp_size`, `h3_core.py::align_frames`).
- Run: `python tests/browser/test_extension.py`, `python tests/browser/test_app_mode.py`.

## A release

- Open: `docs/RELEASING.md`.
- Moves with it: the version, equal in `pyproject.toml`, `__init__.py` and `CHANGELOG.md` (`tests/test_version.py`).
- A version tag such as v1.2.3 publishes a release (`.github/workflows/release.yml`), so no tag without the owner's word.

## The checks themselves, CI, a dependency

- The nodes need no package beyond what ComfyUI brings: `pyproject.toml` lists none and the manual promises it. Tools
  and tests may need more: say so under [Tests](../../README.md#tests) and install it in `.github/workflows/tests.yml`.
- `tests/run_py.sh` runs every file matching `tests/test_*.py` once, so a new Python test needs nothing else.
- `tests/test_map.py` reads the line of `.github/workflows/tests.yml` that compares the generated files. Keep that
  line's shape, or change the test with it.

## The manual, the roadmap, this map

- A user-visible change updates its section of `README.md` and adds a line under
  [Unreleased](../../CHANGELOG.md#unreleased).
- What is planned or still unchecked lives in `ROADMAP.md`. What was never tried in a real ComfyUI is said, never left out.
- A new file or name that someone would look for goes on `docs/map/CONTEXT.md`. Then run `python tests/test_map.py`.
