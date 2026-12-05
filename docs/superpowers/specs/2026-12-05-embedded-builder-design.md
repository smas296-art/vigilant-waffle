# Embedded builder for the H3 Prompt Builder node — design

Date: 2026-12-05 · Status: draft for approval

## Why

Installed on Vast, the node renders as ~100 stacked dropdowns that need scrolling. It looks nothing like the browser
builder (tabs, shot timeline, coloured preview) and feels cluttered. The user picked approach C: keep the node small and
open the browser builder inside ComfyUI to edit it.

## Goals

- The node on the canvas is small: a short summary, an **Edit** button, and the few settings that must be ComfyUI
  widgets (seed and friends).
- **Edit** opens the same builder as `docs/index.html` (tabs, timeline, coloured preview, presets, checker, shortcuts)
  over the ComfyUI canvas. **Save** writes the settings back into the node; the workflow file keeps them.
- Queued runs produce exactly what the builder previews for the same settings (same rules as today's 60/60 parity).
- Random and step-through keep working from Python with the seed widget, so "queue 50 runs" still gives 50 prompts.
- The config (`prompt_options.json`) stays the single source of options; the builder in ComfyUI reads it from the server.

## Non-goals

- Wiring individual settings (e.g. one dropdown) from other nodes. The editor-backed node can't expose ~100 inputs as
  sockets; the classic node stays for that.
- Batch generation inside ComfyUI's editor (queueing runs does this).
- Running H3 or any model here.

## Anti-goals (fails even if it "works")

- The node still shows a wall of widgets, or settings silently reset when a workflow is reopened.
- The canvas preview and the queued prompt disagree.
- A ComfyUI frontend update breaks loading the workflow (settings must survive even if the editor can't open).

## Constraints (verified in ComfyUI source / docs, 2026-12-05)

- Frontend JS ships via `WEB_DIRECTORY`; every `.js` file in it loads automatically, so the builder's own script must be
  inline in its HTML. Other files are served at `/extensions/<node folder>/…` (the JS finds its sibling HTML with
  `new URL("./builder.html", import.meta.url)`, so the folder name the user cloned into doesn't matter).
- Widget values now live in a store: add widgets with `addWidget`/`addCustomWidget`/`addDOMWidget`, never splice
  `node.widgets`, names must be unique, `node.widgets` can be undefined at first.
- `GET /embeddings` already returns installed embedding names without extensions.
- Python can add routes through `PromptServer.instance.routes` (import guarded so tests run without ComfyUI).
- I can't run ComfyUI's frontend here (no package installs, no GPU); the extension is first exercised on the user's Vast
  box. Everything else is tested here.

## Approaches considered

- **A. Native v3 hiding** (DynamicCombo + `advanced`): ~20–25 inputs, low risk, still a plain list. Not picked: doesn't
  look like the web preview.
- **B. Split into small chained nodes**: works everywhere, more wiring. Not picked: same reason, plus canvas clutter.
- **C. Embedded builder** (picked): node shows a summary + Edit; the builder opens in a full-screen panel and saves its
  state into the node. Looks like the web preview; biggest build; depends on the frontend extension API.

## Design

### Python (`__init__.py`)

- New node **`H3PromptBuilderUI`**, display name "MiniMax H3 Prompt Builder". Inputs:
  - `builder_state` (STRING): JSON of the builder's state — `{"v":1, "ui":{mode,len,lenMode,shots}, "vals":{…}, "vary":[…]}`.
    `vals` uses the builder's own field ids (the format the page already saves for presets/history).
  - `seed` (INT, control after generate), `pick_mode`, `check_level` — real widgets, because ComfyUI changes the seed
    per run and the user may want to wire it.
- Execution: parse the JSON → translate builder ids to the classic node's keyword names (the mapping already proven in
  the parity harness: `amp→amplitude`, `spk→speaker`, `line→dialogue_line`, `lang→dialogue_lang`, `cut→cut_time_s`,
  `exsnd→extra_soundscape`, `silent→silent_clip`, `nomus→no_music`, `emb→style_embedding`, aspect/cw/ch/customLen) →
  every field listed in `vary` is set to `(random)` → call the existing `build`. Same outputs (7).
- Bad or empty JSON → clear error ("open the editor and press Save"). Unknown future keys are ignored.
- The classic 100-widget node stays, renamed "MiniMax H3 Prompt Builder (classic dropdowns)", unchanged in behaviour.
- Route `GET /h3pb/config` returns `prompt_options.json` (with weights) so the editor always shows the server's options.

### Frontend (`js/h3_builder.js`, `js/builder.html`)

- `beforeRegisterNodeDef` for `H3PromptBuilderUI`: on create, hide the `builder_state` widget (set `hidden = true`
  and a zero `computeSize`, covering old and new frontends), add a summary DOM widget (mode · length · shots ·
  subjects, plus the first ~2 lines of the prompt preview) and an **Edit** button widget. Node default width ~340px.
- **Edit** opens an overlay `<div>` on `document.body` holding an `<iframe src=builder.html?embedded=1>`. The iframe
  isolates the builder's CSS/JS from ComfyUI. Parent ↔ iframe talk by `postMessage`:
  `init {state, embeddings}` → builder; `save {state, summary}` / `cancel` ← builder. Esc and the backdrop cancel
  (with "discard changes?" if edited).
- On save: write `builder_state` via the widget (`widget.value = …` / `setValue`), mark the graph dirty, refresh the
  summary.

### Builder (`docs/index.html` and `js/builder.html` from one source)

- One template; a small build script writes both files: `docs/index.html` with the sample config inlined (stand-alone /
  GitHub Pages), `js/builder.html` that fetches `/h3pb/config` when embedded.
- Embedded mode (`?embedded=1`):
  - Header buttons become **Save to node** / **Cancel**; Batch and History are hidden (queueing replaces them);
    Presets stay (browser storage, same as now).
  - The padlock becomes a **dice** toggle: "vary this on each run". Marked fields are saved in `vary`, show a dice
    badge, and the preview notes "N fields vary per run". A "Vary all / none" control replaces the old random_scope.
  - Embedding field becomes a dropdown from `/embeddings`.
- Stand-alone mode stays exactly as today (locks + Shuffle + Batch).

## Testing

- Python: new tests for state parsing, id mapping, `vary` → random/step-through, bad JSON; existing 25 stay green.
- Parity: builder (embedded mode, served by a fake parent page) vs `H3PromptBuilderUI` for 60 random setups — identical.
- postMessage contract: a harness page plays ComfyUI's part (init → edit → save) in Playwright.
- Extension JS: syntax/lint only here; first real run on the user's Vast ComfyUI, with a short checklist for them.

## Settled while reviewing (my calls, open to change)

- **New node, never edited:** `builder_state` defaults to `{}`. Python treats missing fields as each dropdown's first
  option and no subjects, so a fresh node still runs; the warnings output says "Open the editor to set things up."
- **Summary on reopen:** the builder saves a `preview` string (first ~2 lines of the prompt) and a short `summary` line
  into the state. The node face shows those, so it reads correctly without opening the editor. Python ignores both.
  If the config changes later, the face may be stale until the next Save; the queued prompt is always current.
- **Vary on an empty subject's identity:** allowed and explicit: each run picks a random identity, which turns that
  subject on. Varying any other field of an empty subject does nothing (same rule as the classic node).
- **Warnings on the node face:** the summary shows the checker's problem count from the last Save (e.g. "2 warnings").

## Left to the builder (my calls, open to change)

- Node and widget sizes, summary wording, overlay styling (matches the builder's theme).
- Keeping the classic node registered (costs nothing, keeps socket-wiring possible).
- Version field `v` in the state for future migrations.
