# Embedded Builder Node Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a compact "MiniMax H3 Prompt Builder" node whose Edit button opens the browser builder inside ComfyUI and saves its settings into the node.

**Architecture:** Python gains `H3PromptBuilderUI`, which takes one JSON `builder_state` widget (plus seed, pick_mode, check_level), maps it to the classic node's keywords and reuses the classic `build`. A frontend extension hides the JSON widget, draws a summary + Edit button, and opens `js/builder.html` in an iframe overlay; the two talk by `postMessage`. One builder template generates both the stand-alone page and the embedded one.

**Tech Stack:** Python 3.12 (stdlib only), ComfyUI v0.47.0 with frontend 1.59.15, vanilla JS (ES modules for the extension, inline script for the builder), Playwright + `python -m http.server` for browser tests.

**Spec:** `docs/superpowers/specs/2026-12-05-embedded-builder-design.md`

## Global Constraints

- Target: image `vastai/comfy:v0.47.0-cuda-12.9-py312` → ComfyUI v0.47.0, `comfyui-frontend-package==1.59.15`, Python 3.12.
- Python imports stdlib only; anything from ComfyUI (`server`, `folder_paths`, `aiohttp`) is imported inside `try` so tests run without ComfyUI.
- Every `.js` in `js/` auto-loads in ComfyUI, so `js/` holds exactly one `.js` (the extension); the builder's script stays inline in `js/builder.html`.
- Widgets: add with `node.addWidget` / `node.addDOMWidget`; never splice `node.widgets`; hide with `widget.hidden = true` (frontend 1.59.15, as core `painter.ts` does); extra widgets set `serialize = false`.
- Queued prompt == builder preview for the same state (exact string match).
- State format: `{"v":1,"ui":{"mode","len","lenMode","shots"},"vals":{…builder ids…},"vary":[…builder ids…],"summary":str,"preview":str,"warnings":int}`; Python ignores `summary`, `preview`, `warnings`, unknown keys and a missing `v`.
- Messages: parent→iframe `{type:"h3pb:init",config,state,embeddings}`, `{type:"h3pb:requestClose"}`; iframe→parent `{type:"h3pb:ready"}`, `{type:"h3pb:save",state}`, `{type:"h3pb:cancel"}`. Parent accepts messages only when `event.source` is its own iframe's window.
- Display names: new `H3PromptBuilderUI` = "MiniMax H3 Prompt Builder"; classic `H3PromptBuilder` = "MiniMax H3 Prompt Builder (classic dropdowns)", behaviour unchanged.

## Review Focus

- Reopening a saved workflow: the summary must show the saved settings and Edit must open them (not defaults). → Task 5 test `reopen_restores_summary_and_editor`.
- Two builder nodes in one workflow: saving in one editor must write only that node. → Task 5 test `two_nodes_save_to_their_own_widget`.
- A saved value that is no longer in `prompt_options.json`: Python must still run with it; the editor must say which fields it couldn't show instead of silently replacing them on Save. → Task 2 test `stale_option_values_pass_through`, Task 4 test `stale_values_are_reported`.
- Hand-edited or broken `builder_state`: queueing must fail with "builder_state isn't valid JSON — open the editor and press Save", not a traceback. → Task 2 test `bad_json_has_clear_error`.
- Extension fails to load (future frontend change): the node must still run, showing the raw JSON box rather than nothing. → covered by design (hiding happens only in JS); Task 7 checklist step 6 asks the user to confirm the face renders.

---

### Task 1: Split the module into files, load it the way ComfyUI does

**Files:**
- Create: `h3_core.py` (everything now in `__init__.py`: constants, helpers, `check_free_text`, class `H3PromptBuilder`)
- Modify: `__init__.py` → only `from .h3_core import H3PromptBuilder`, the two mappings, `__all__`
- Modify: `tests/test_node.py` (loader only)

**Interfaces:**
- Produces: package-relative module `h3_core` exposing every name the tests use today (`RANDOM`, `SCOPES`, `PICK_MODES`, `CHECKS`, `ASPECTS`, `CUSTOM_LEN`, `LENGTHS`, `SEP`, `flat`, `opts_of`, `snap_len`, `snap32`, `secs`, `cfg`, `H3PromptBuilder`). `CONFIG` path stays next to `prompt_options.json` in the package root.
- Produces: `tests/_load.py::load_package() -> types.ModuleType` returning `h3_core`, loading `__init__.py` with `spec_from_file_location("h3pb_pkg", path, submodule_search_locations=[root])` and registering it in `sys.modules` before `exec_module`, as ComfyUI's `load_custom_node` does.

- [ ] **Step 1:** Write `tests/_load.py::load_package` and switch `tests/test_node.py` to `m = load_package()`; `with_cfg` patches `m.cfg` on `h3_core` (the module `build` reads from).
- [ ] **Step 2:** Run `python tests/test_node.py` — Expected: still `25 tests passed` against the old single file.
- [ ] **Step 3:** Move the code into `h3_core.py`; `__init__.py` keeps the mappings.
- [ ] **Step 4:** Run `python tests/test_node.py` — Expected: `25 tests passed`.
- [ ] **Step 5:** Commit `refactor: split node code into h3_core, load tests like ComfyUI`.

### Task 2: `H3PromptBuilderUI` — state to keywords

**Files:**
- Create: `h3_ui.py`
- Test: `tests/test_ui_node.py`

**Interfaces:**
- Consumes: `h3_core.H3PromptBuilder.build`, `INPUT_TYPES`, `RANDOM`, `LENGTHS`, `CUSTOM_LEN`, `PICK_MODES`, `CHECKS`.
- Produces: `state_to_kwargs(state: dict, c: dict) -> tuple[str, str, int, dict, list[str]]` returning `(mode, length_label, shot_count, kwargs, notes)`; class `H3PromptBuilderUI` with `INPUT_TYPES` = required `builder_state` (`STRING`, `{"default": "{}"}`), `seed` (same spec as classic), `pick_mode`, `check_level`; same `RETURN_TYPES`/`RETURN_NAMES` as classic; `FUNCTION = "run"`, `CATEGORY = "utils/prompt"`.

Mapping (from the proven parity harness): start from the classic node's widget defaults; then `s{i}_amp→s{i}_amplitude`, `s{i}_spk→s{i}_speaker`, `s{i}_line→s{i}_dialogue_line`, `s{i}_lang→s{i}_dialogue_lang`, `s{i}_cut→s{i}_cut_time_s` (float), `exsnd→extra_soundscape`, `silent→silent_clip`, `nomus→no_music`, `emb→style_embedding` (`""`→`"(none)"`), `aspect→aspect`, `cw→custom_width`, `ch→custom_height`, `customLen→custom_length` (ints), drop `matchType`; other ids pass through. `ui.lenMode=="custom"` or a `len` not in `LENGTHS` → `CUSTOM_LEN` with `custom_length = vals.customLen or ui.len`. `ui.shots` clamped to `1..max_shots`. Each id in `vary` is mapped the same way and set to `RANDOM`. `random_scope` is always `SCOPES[0]`.

- [ ] **Step 1: Write the failing tests** in `tests/test_ui_node.py`:
  - `empty_state_runs_with_defaults`: `run('{}')` returns a prompt starting `integrated_multimodal_description: [Shot 1]`, warnings contain `Open the editor to set things up.`
  - `ids_are_mapped`: a state with `s1_spk:"S1"`, `s1_line:"Hi"`, `s1_lang:"English"`, `emb:"film_grain"`, `aspect:"custom"`, `cw:"1350"`, `ch:"770"` gives `(S1) says <d>[English] Hi.</d>`, `[Shot 1] embedding:film_grain`, width/height `1344,768`.
  - `custom_length_from_ui`: `ui:{lenMode:"custom",len:192}`, `vals:{customLen:"200"}` → `length_frames == 192`.
  - `vary_makes_fields_random`: `vary:["s1_weather"]`, seeds 0..39 give >1 distinct weather; `vary:[]` gives one.
  - `vary_with_step_through`: `pick_mode=PICK_MODES[1]`, `vary:["s1_weather","mus_tempo"]` → `random_picks` first line ends `of 32` (8 weather × 4 tempo in the sample config).
  - `stale_option_values_pass_through`: `s1_weather:"in acid rain"` (not in config) appears in the prompt.
  - `bad_json_has_clear_error`: `run('{oops')` raises `ValueError` whose message is `builder_state isn't valid JSON — open the editor and press Save`.
  - `ui_fields_are_ignored`: `summary`, `preview`, `warnings`, `locks`, `foo` keys and missing `v` change nothing.
- [ ] **Step 2:** Run `python tests/test_ui_node.py` — Expected: FAIL (`h3_ui` missing).
- [ ] **Step 3:** Implement `state_to_kwargs` and `H3PromptBuilderUI.run(self, builder_state, seed, pick_mode, check_level)` in `h3_ui.py`; `run` appends `notes` to the warnings output (element 6), replacing `No problems found.` when notes exist.
- [ ] **Step 4:** Run `python tests/test_ui_node.py` and `python tests/test_node.py` — Expected: all pass.
- [ ] **Step 5:** Commit `feat: H3PromptBuilderUI maps builder state to the classic build`.

### Task 3: Registration, web folder and config route

**Files:**
- Modify: `__init__.py`
- Test: `tests/test_register.py`

**Interfaces:**
- Consumes: `H3PromptBuilder`, `H3PromptBuilderUI`, `h3_core.cfg`.
- Produces: `NODE_CLASS_MAPPINGS = {"H3PromptBuilder": …, "H3PromptBuilderUI": …}`, display names per Global Constraints, `WEB_DIRECTORY = "./js"`, `__all__` listing all three; `config_payload() -> dict` (the parsed `prompt_options.json`); when `server.PromptServer.instance` exists, `GET /h3pb/config` returns `web.json_response(config_payload())`.

- [ ] **Step 1: Write the failing tests:** `mappings_and_web_dir` (both classes, names, `WEB_DIRECTORY == "./js"`); `route_registered_when_server_present` — insert fake `server` and `aiohttp.web` modules in `sys.modules` whose `routes.get(path)` decorator records `path`, load the package, assert `"/h3pb/config"` recorded and the handler's payload equals `config_payload()`; `loads_without_server` — no fake modules, load succeeds.
- [ ] **Step 2:** Run `python tests/test_register.py` — Expected: FAIL.
- [ ] **Step 3:** Implement in `__init__.py` (route block in `try/except ImportError`).
- [ ] **Step 4:** Run all three test files — Expected: all pass.
- [ ] **Step 5:** Commit `feat: register UI node, web folder and /h3pb/config`.

### Task 4: One builder template, embedded mode

**Files:**
- Create: `web_src/builder.html` (from `/home/claude/page_tpl_v6.html`, config placeholder `__CFG__`)
- Create: `tools/build_pages.py` → writes `docs/index.html` and `js/builder.html` (both with the config inlined as fallback)
- Create: `tests/browser/harness_embed.html` (plays ComfyUI's parent), `tests/browser/test_embed.py` (Playwright, serves repo root with `python -m http.server`)

**Interfaces:**
- Consumes: message contract and state format (Global Constraints).
- Produces (inside the builder, embedded when `location.search` has `embedded`): waits for `h3pb:init`; `cfg = init.config || DEF`; loads `init.state` if it has `vals`, else the worked example; posts `h3pb:ready` on load; Save posts `h3pb:save` with `state = {v:1, ...getState(), vary:[...locks], summary, preview, warnings}` where `summary = "<mode> · <secs>s · <n> shot(s) · <k> subject(s)" + (vary? " · <v> vary" : "")`, `preview` = first 240 chars of `last.plain`, `warnings` = count of non-fix warnings; Cancel / Esc / `h3pb:requestClose` post `h3pb:cancel` after `confirm("Discard your changes?")` when the state differs from what was loaded.

Embedded-mode UI changes: header shows **Cancel** and **Save to node** (Ctrl/Cmd+S saves); Batch and History buttons hidden; padlock becomes a dice toggle meaning "varies on each run" (icon `dice`, tooltip "Vary on each run", `lockInfo` reads "N vary per run"); Shuffle only shuffles varied fields and is labelled "Preview a run"; a "Vary all / none" pair sits next to Shuffle; the embedding input gets a `<datalist>` from `init.embeddings`. Stand-alone mode is unchanged.

- [ ] **Step 1: Write the failing Playwright tests** in `tests/browser/test_embed.py`:
  - `standalone_unchanged`: `docs/index.html` produces the same `last.plain` for the worked example as before this task (hash recorded in Step 2) and still has Batch/History.
  - `embedded_handshake_and_save`: harness gets `h3pb:ready`, sends init with a state (`s1_weather:"in thick fog"`), clicks **Save to node**, receives `h3pb:save` whose `state.vals.s1_weather == "in thick fog"`, `state.v == 1`, `summary` starts `t2va · 5.17s · 1 shot(s)`.
  - `vary_toggles_saved`: clicking the dice on `s1_weather` then Save → `state.vary == ["s1_weather"]`; "Preview a run" changes only `s1_weather`.
  - `cancel_asks_only_when_changed`: Esc with no edits posts `h3pb:cancel` with no dialog; after an edit a dialog appears and accepting posts `h3pb:cancel`.
  - `stale_values_are_reported`: init with `s1_weather:"in acid rain"` shows a warning naming `s1_weather` and Save keeps `"in acid rain"` (builder adds the missing value as an option marked "(not in config)").
  - `embeddings_suggested`: init `embeddings:["film_grain"]` → `#emb` has a datalist option `film_grain`.
- [ ] **Step 2:** Record the stand-alone worked-example hash from the current `docs/index.html`; run the tests — Expected: FAIL (no embedded mode).
- [ ] **Step 3:** Implement in `web_src/builder.html`; write `tools/build_pages.py`; run it.
- [ ] **Step 4:** Run `python tests/browser/test_embed.py` and the earlier stand-alone parity script — Expected: all pass, 60/60.
- [ ] **Step 5:** Commit `feat: one builder template with an embedded mode`.

### Task 5: ComfyUI extension

**Files:**
- Create: `js/h3_builder.js`
- Create: `tests/browser/fake_comfy/` — `scripts/app.js` and `scripts/api.js` stubs plus `index.html`, served so the extension sits at `/extensions/h3pb/h3_builder.js` exactly as ComfyUI serves it
- Create: `tests/browser/test_extension.py`

**Interfaces:**
- Consumes: `app.registerExtension` from `../../scripts/app.js`, `api.fetchApi` from `../../scripts/api.js`; builder messages from Task 4.
- Produces: extension `name: "h3pb.embedded_builder"`, hook `beforeRegisterNodeDef(nodeType, nodeData)` acting when `nodeData.name === "H3PromptBuilderUI"`: wraps `onNodeCreated` (hide `builder_state`, add DOM widget `h3pb_summary` and button widget `Edit prompt…`, both `serialize = false`, min width 340) and `onConfigure` (refresh summary from the widget's JSON). `openEditor(node)` builds the overlay (`position:fixed; inset:0`, iframe 96vw × 94vh, `new URL("./builder.html?embedded=1", import.meta.url)`), answers `h3pb:ready` with init (config from `api.fetchApi("/h3pb/config")`, embeddings from `api.fetchApi("/embeddings")`, each falling back to `null` / `[]` on error), on save sets `widget.value`, calls `widget.callback?.(value)` and `node.setDirtyCanvas(true, true)`, refreshes the summary and closes; backdrop click sends `h3pb:requestClose`.

- [ ] **Step 1: Write the failing tests** with the fake ComfyUI (fake node: `widgets`, `addWidget(type,name,value,cb,opts)`, `addDOMWidget(name,type,el,opts)`, `setDirtyCanvas`, `size`, `setSize`):
  - `hides_state_and_adds_face`: after create, `builder_state.hidden === true`, a `h3pb_summary` DOM widget and an `Edit prompt…` button exist, both with `serialize === false`.
  - `edit_save_round_trip`: click Edit → iframe loads → Save in iframe → `builder_state.value` parses with `v == 1`, summary text updates, overlay removed.
  - `reopen_restores_summary_and_editor`: configure a node with a saved state → summary shows its `summary` and `preview`; Edit → builder shows the saved `s1_weather`.
  - `face_shows_warning_count`: a saved state with `warnings: 2` shows "2 warnings" on the face; `warnings: 0` shows none; an empty `{}` state shows "Open the editor to set things up".
  - `two_nodes_save_to_their_own_widget`: two nodes, edit node B and save → node A's value unchanged.
  - `server_unreachable_falls_back`: `/h3pb/config` and `/embeddings` stubs return 500 → editor still opens with the inlined config.
- [ ] **Step 2:** Run `python tests/browser/test_extension.py` — Expected: FAIL.
- [ ] **Step 3:** Implement `js/h3_builder.js`.
- [ ] **Step 4:** Run it plus `node --input-type=module --check < js/h3_builder.js` — Expected: pass, no syntax errors.
- [ ] **Step 5:** Commit `feat: ComfyUI extension with summary face and editor overlay`.

### Task 6: Embedded builder ↔ UI node parity

**Files:**
- Create: `tests/browser/test_parity_ui.py`

**Interfaces:**
- Consumes: Task 4 harness, `h3_ui.H3PromptBuilderUI`.

- [ ] **Step 1: Write the test:** 60 setups (all 5 modes, 1–3 shots, preset and custom length, aspect presets and custom size, embedding on/off, dialogue lines with and without end punctuation, a ref2va reference-sheet case every fifth run), `vary` empty: shuffle in the iframe, Save, run `H3PromptBuilderUI().run(json.dumps(state), 0, PICK_MODES[0], CHECKS[0])`, compare to the iframe's `last.plain`; also width, height, length.
- [ ] **Step 2:** Run it — Expected: `60/60 identical` (fix any mismatch at its source in Task 2 or Task 4 code, then rerun).
- [ ] **Step 3:** Commit `test: embedded builder and UI node produce identical prompts`.

### Task 7: Docs, publish, push

**Files:**
- Modify: `README.md` (new node first; classic node section; `builder_state`; vary dice; update instructions: `git pull`, `supervisorctl restart comfyui`, hard-refresh the browser with Ctrl+Shift+R because ComfyUI caches extension JS)
- Republish the test-page artifact from `docs/index.html`

- [ ] **Step 1:** Update README; run every test file — Expected: all pass.
- [ ] **Step 2:** Commit `docs: embedded builder node`; `git -c push.negotiate=true push origin main`; confirm the commit on GitHub with `gh api repos/smas296-art/vigilant-waffle/commits/main`.
- [ ] **Step 3:** Republish the artifact.
- [ ] **Step 4:** Give the user the Vast checklist: (1) `cd` to the node folder, `git pull`; (2) `supervisorctl restart comfyui`; (3) Ctrl+Shift+R in the browser; (4) add "MiniMax H3 Prompt Builder"; (5) Edit → change something → Save; (6) confirm the face shows the summary (if it shows a raw JSON box instead, send the browser console errors); (7) wire `prompt` to a text display and queue — it should match the editor's preview.
