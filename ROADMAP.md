# Roadmap

Where the H3 Prompt Builder is heading, what is done, and where help is wanted.

The redesign is on `main`: all 18 of its tasks are built and pass every test. The checks that need a real ComfyUI
(below) are still open, so a report from a real install is the most useful help right now. The last version before the
redesign, with the audit fixes below already in it, is commit `8b6a0fa`.

## Why a redesign

The Clip and Subjects tabs were thin on options yet cluttered, and the Clip settings were not connected to
ComfyUI's H3 nodes. The goal is a streamlined tool where a few choices each set many things at once, with the
main use in mind: one input picture with two or three people talking.

Full details: [design record](docs/superpowers/specs/2026-12-14-redesign-design.md) and
[build plan](docs/superpowers/plans/2026-12-14-redesign.md) (every task, with wording rules and tests).

## Done

| # | Task | What it gives you |
|---|---|---|
| 1 | Baseline and wording version | Nodes saved before the redesign keep their exact prompts until opened and saved again; 410 recorded cases enforce it |
| 2 | Official layout | MiniMax's own alignment lines for first + last and last-frame modes; `$` and `{}` in typed text are safe |
| 3 | Conversations | Up to 4 spoken lines per shot, each with speaker, verb and language; speaker numbers by who speaks first; off-screen voiceover; lines spoken together |
| 4 | "(as in the picture)" | Image modes add no scene that is not in your picture; on-screen text; a new shot keeps the previous shot's place |
| 5 | References and Config | Image modes show who is in each picture; the Config tab can no longer disagree with the queued prompt |
| 6 | Sockets and sizes | `seconds`, `width`, `height` inputs, a `ref_image_size` output, 768x768 square, 0.3 / 0.4 MP drafts |
| 7 | Cuts as proportions | A wired length can no longer push a cut past the end; cut strip; up to 5 shots with a tab each |
| 8 | Camera and cut chips | Mount, coverage and tempo; same result in any click order; what you set by hand is kept |
| 9 | Look presets | Seven looks that set style, lighting, atmosphere, music, ambience and camera in one click; random runs stay within the look |
| 10 | Graph reading | The editor reads the workflow around the node and previews with the real wired length and size |
| 11 | Wiring card | Shows how the builder is plugged into the H3 node, flags problems, one-click fixes (one Ctrl+Z, never replaces your links) |
| 12 | Cast strip | Subjects becomes "Cast & stage": a coloured card per person, one editor with chips, no dropdowns |
| 13 | Cast wording | Age, build, hair, mood, colours, marks, accent; a group sentence for people who appear together; background extras |
| 14 | Stage, relations and formations | A small stage for placing people (the input picture behind it in image modes); "old friends", "a couple"; "side by side"; what cannot be written is marked and warned, never dropped |
| 15 | Batch dice for the cast | Age, build, hair, mood, colours and marks can vary per run; the editor and the node draw from the same options and count the same combinations; dice only where a draw can change the prompt; "Vary all" marks only those |
| 16 | Saved-character library | Save a person under a name and apply them to any slot of any clip; kept in ComfyUI's user data (browser storage on the stand-alone page, and as a fallback); Export and Import as a JSON file; a file that cannot be read is never written over unseen |
| 17 | Full reference layout | MiniMax's own layout for full reference: each section label on its own line, one definition per line, one retention line per reference with the shots it is used in, the style stated before Shot 1, each shot on its own line, and every `<Subject N>` described where it first appears |
| 18 | Task types, summary, audio | The summary's task types are worked out from what each reference is used for (the guide's six), with the reason for each on the Task card, or picked by hand; a summary that says what the video shows, how long it runs and what each reference does; an audio file can be a speaker's voice or the ambience or score layer; README rewritten |

Each task's section in the build plan says what was built, the exact wording, which tests came first, and, under "As
built", where the result differs from the plan and why.

### Audit fixes

An outside audit of the builder as it was before the redesign found five defects. All five are fixed, in the redesign
too, each with a test that failed first:

1. Varying an identity whose type has no identities left in `prompt_options.json` stops with a message that names the
   subject and the type. It used to crash in step-through.
2. Nobody is drawn into an empty subject slot, whatever is marked to vary there, and Clear takes those marks off. This
   is the one place where a node saved earlier can give a different prompt: 11 of the 410 recorded cases held such a
   draw, and `tests/test_baseline.py` allows that draw to be gone and no other change to a prompt.
3. The soundscape counts the sentences typed in the extra box. Over 4 warns, and stops a strict run.
4. Weight 0 is never drawn. A varied field whose options all have weight 0 stops the run and names the field.
5. The registration test no longer depends on which packages are installed.

### Option packs and the library

Asked for on 2026-12-16 so the options can grow to a library of any size without the editor slowing down. Design record:
[option packs](docs/superpowers/specs/2026-12-16-option-packs-design.md).

1. Pack format v2: options in packs under `options/`, each option with a stable id, earlier wordings as aliases, tags; a
   JSON Schema, `tools/check_packs.py` and a GitHub Actions workflow. `core` is today's options word for word.
2. Lists fetched when needed, from a small index (`/h3pb/packs`, `/h3pb/pack/<pack>/<list>`).
3. A search-as-you-type picker for long lists that draws only the rows on screen; long lists stay out of the page.
4. Search keys prebuilt by `tools/build_packs.py`, searched in a background worker.
5. The **library** pack: 925 more options, on per node. Nodes saved before packs keep drawing from the built-in options.
6. The **general** pack (asked for the same day: the library was "sparse and random and niche"): 832 everyday options
   across every list, on for a new node. The library becomes niche extras, off for a new node, still on for a node saved with it.
7. Seven **indie film packs**, off for a new node: shot grammar, lighting setups, low-budget locations, film looks,
   weather and atmosphere, wardrobe and props, genre kits. Still to come, and likelier to find H3's limits: blocking and
   action, transitions and montage, story beats, fine sound detail.

Next: scene and object cards (a place with its objects, each with material, colour, condition, position and motion),
built on the packs.

### Megapixels row

The Video size card had a Draft switch with two sizes of its own. It now has a Megapixels row: Native, 0.3, 0.4, or a
typed number from 0.1 to 16.

- A number gives the size that ComfyUI's Resolution Selector gives for it with Multiple set to 32. The maths is copied
  from ComfyUI v0.47.0 (`comfy_extras/nodes_resolution.py`): one megapixel is 1024x1024 pixels, each side goes to the
  nearest multiple of 32, and an exact half goes to the even step. It is the same in `h3_core.py` (`mp_size`) and in
  the editor (`mpSize`), and `tests/browser/test_parity_ui.py` compares the two number by number.
- Saved as `tier: "mp"` with the number as text in the new field `mp`. A node saved with the Draft switch on
  (`tier: "draft"`) keeps its exact size, which the old table still gives; the editor shows it as an "Earlier draft"
  chip until another size is picked. The two differ: the earlier 0.4 draft is 832x480 at 16:9, and 0.4 megapixels is
  864x480.
- The note above 1344x768 pixels stays. The classic node is as it was, and no prompt text changes: the size is not
  part of the prompt.

### More to say in a shot

Asked for on 2026-12-17, after the first real H3 runs: the clips were limited because the prompts were. Four additions,
all on fields only the editor saves, so no saved node changes and the wording version stays at 4:

- up to three actions in order per person per shot (`s{i}_subj{j}_action2`, `_action3`);
- what has changed about someone since an earlier shot: clothes, state, prop, place (`s{i}_subj{j}_now_*`);
- a cross-dissolve, fade or wipe into a shot (`s{i}_trans`);
- the user's own words in a list, through a pencil beside its name (the state's `typed` list).

What comes next was planned on 2026-12-17 as a map of decisions (GitHub issue 13, "Map: what the builder must be able to
say next"): what a shot is of and how a line is said (both built: `s{i}_of`, `s{i}_l{k}_tone`), then beats in a shot
(built: `s{i}_beats` and `s{i}_b{k}_*`, up to 8 rows), sound tied to a moment and across a cut, places and their objects,
and the way to a last frame.

Two things in the beat list differ from the design in issue 18, on purpose: the camera move joined to an action uses the
camera sentence the builder already writes (not a new amplitude and speed phrase), and the S-numbers of speakers still
follow the order of the shot's lines, not the order the beats place them in. "while", "as", "enters from" and "exits the
frame" have not been run on H3 yet.

`tests/test_flex.py` holds the sentences; `tests/browser/test_parity_ui.py` compares 30 setups with all four in play, and
the random run draws them too. The owner confirms that H3 follows "then", "now" and the three transitions (2026-12-17).

### Reliability and release readiness (audit phases 2 and 3)

Asked for on 2026-12-16, after the five audit fixes. What option packs had already added (a JSON Schema for the packs, a
GitHub Actions workflow, the editor pages checked against `web_src`) was kept, and the gaps filled:

1. **Parity**: `tests/browser/test_parity_fuzz.py` compares the editor's preview with the node's text, size and length on
   seeded random states (every dropdown, lines, on-screen text, looks, chips, sizes, references, cuts). 200 cases on every
   push; `parity-nightly` runs 2,000 with a new seed each night and attaches any mismatching state.
2. **CI**: the Python job runs on 3.10, 3.11, 3.12 and 3.13; the example workflow is rebuilt and compared like the editor pages.
3. **Options file**: `schemas/prompt_options.schema.json` and `tools/check_config.py` (also the checks a schema can't make:
   template places, lists with every weight 0, looks naming options that don't exist). The same checks run when ComfyUI
   loads the nodes and print any problem in the console.
4. **Versions**: 0.9.0, kept equal in `pyproject.toml`, `__init__.py` and `CHANGELOG.md` by a test; a `release` workflow
   on `v*` tags; rules for what is major, minor and patch in [docs/RELEASING.md](docs/RELEASING.md).
5. **On a real install** (not done yet): `tools/comfy_smoke.py` and the checklist in [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md);
   `tools/h3_eval_set.py` and [docs/H3_VALIDATION.md](docs/H3_VALIDATION.md) for checking prompts against the H3 model.
6. **License**: none for now, by the owner's choice (2026-12-16).

Found while building the H3 set: a spoken line that ends in a full-width stop (`。`) gets an ASCII full stop after it.

### Needs someone with a running ComfyUI

These cannot be proven in the test stand-in. Reports from a real install are very welcome:

1. A link from the builder's `ref_image_size` output into the H3 reference node is accepted.
2. Workflows saved before the redesign keep all their links after the new sockets appear.
3. A wiring-card fix is exactly one Ctrl+Z.
4. With a real ComfyUI behind it: the card under Nodes 2.0, and the example app (`examples/ref2va_builder.app.json`) in App Mode, on a computer and on a phone, with Run generating from the edited prompt. The real frontend 1.59.15 is tested, against a stand-in server (`tests/browser/test_app_mode.py`).
5. Behaviour inside subgraphs and group nodes.
6. Saved characters land in `user/default/h3_prompt_builder_characters.json` (or the signed-in user's folder with `--multi-user`) and are there again after a restart.
7. The stage shows the picture from Load Image's preview address as its backdrop.
8. On a workflow saved before the builder had its `ref_image_size` output, the output appears after a reload, the earlier links stay, and a new link from it into the reference node's `ref_image_size` input survives save and reload.
9. Dragging a person on the stage with a finger (touch screen or tablet) moves them without scrolling the page.
10. In a frontend that turns widgets into input sockets, the links to `length`, `seconds`, `width` and `height` of a saved workflow still land on those sockets (the slots the file stores counted them alone).
11. The same shape and megapixel number give the same `width` and `height` here and in a Resolution Selector node with Multiple 32 (try 0.3, 0.4, 0.98 and 1 in each shape).

### Ideas not in the plan

- MiniMax's base-guide camera phrasing ("pushes in with small amplitude at slow speed"). Today's phrasing was kept on purpose.
- `<scenetrans>` and `<cutoff>` for a line that crosses a cut or the end of the clip.
- Wiring-card fixes for reference sockets (pictures, videos, audio); they are flagged only.
- More looks, and better contents for the seven that exist. They live under `looks` in `prompt_options.json`.

## How to contribute

1. Branch from `main`.
2. Pick an item above (or open an issue first for anything not listed) and read the related section in the build plan.
3. Write the tests first and see them fail for the right reason.
4. Open a pull request against `main`.

### Rules every change must keep

- **The editor preview equals the queued prompt.** Every wording rule exists twice: in Python (`h3_core.py`, behind
  `if W >= 2`) and in the editor (`web_src/builder.html`, `compose()`). Change both in the same pull request and
  widen `tests/browser/test_parity_ui.py` so the new case really occurs.
- **Old saved nodes keep their text.** Never re-record `tests/data/baseline_redesign.json`; `tests/test_baseline.py` must pass.
- **The classic dropdown node does not change.** No new widgets, no wording changes. New options are for the editor node.
- **Existing keys in `prompt_options.json` are frozen.** Add new top-level keys, with a built-in fallback on both sides.
- **Only wording MiniMax's guides support.** No lens, aperture or camera-body terms.
- **Nothing in the user's graph changes without a click.**

### Layout

Where everything lives, and where to go for each kind of task: [AGENTS.md](AGENTS.md). What else has to move with each
kind of change, and which checks prove it: [docs/map/effects.md](docs/map/effects.md).

### Running the tests

```bash
sh tests/run_py.sh                        # Python, no dependencies
pip install playwright && playwright install chromium   # once, for the browser suites
```

Every suite and checker, with what it covers: [Tests](README.md#tests) in the README.

## Status

All 18 tasks and the five audit fixes are on `main`, merged on the owner's word. What is left is the list under "Needs
someone with a running ComfyUI". If one of those fails for you, open an issue and say which ComfyUI and frontend version
you run.
