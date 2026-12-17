# What is what: the map of this repository

One job: tell someone with no memory of this code what a name means, what may change and what must not, before they open
a source file. The code, the tests and the manual stay the truth; this page points at them and repeats nothing. A path
in backticks is counted from the repository root, and `file::name` is a definition in that file.

## What to read, and what to leave closed

- Every time: `AGENTS.md`, this page, and the sections of `docs/map/effects.md` your change touches.
- For the change itself: start with the files those sections name, and follow the code from there.
- Search, do not read: `h3_core.py` and `web_src/builder.html` are too long to read whole. Search them for a name, or for
  a few words of the sentence you are after.
- Leave closed, and out of a search: `js/builder.html` and `docs/index.html` (built copies of the editor, over 4,000
  lines each), `tests/data/` (recordings, the largest 2.6 MB), `docs/options/` (a built copy of `options/`).

## Names that collide

| You will read | It means | Where |
|---|---|---|
| builder node, compact node, "the node" | MiniMax H3 Prompt Builder: one saved state, set up in the editor | `h3_ui.py::H3PromptBuilderUI` |
| classic node | MiniMax H3 Prompt Builder (classic dropdowns): about 100 dropdowns; it never changes | `h3_core.py::H3PromptBuilder` |
| `h3_core.py` | more than the classic node: the builder node runs the same build, so the prompt of both is written here | `h3_core.py::H3PromptBuilder.build` |
| editor, builder page, embedded builder | the page that opens over ComfyUI | `web_src/builder.html`, built to `js/builder.html` |
| stand-alone page, browser builder | the same page by itself, with extras the node lacks (batch, presets, history) | built to `docs/index.html` |
| add-on, extension | the script ComfyUI loads: the card on the node, the editor window, wiring fixes, App Mode | `js/h3_builder.js` |
| card, node face | the summary on the builder node, drawn from what the editor saved. The manual also calls a panel of the editor a card (the Wiring card, the Look card) | `js/h3_builder.js::paintFace`, `web_src/builder.html::saveToNode` |
| state, `builder_state` | the JSON the editor saves into the builder node; it travels inside the workflow. The first name writes it and shows its keys, the second reads it | `web_src/builder.html::stateForSave`, `h3_ui.py::state_to_kwargs` |
| wording 1 to 4 | versions of the prompt text, listed in the first name. A node keeps the one it was saved with until Save to node is pressed in its editor again | `h3_core.py::wording_of`, `h3_core.py::WORDING_MAX`, `web_src/builder.html::WORDING` |
| options, config | `prompt_options.json`, built from the `core` pack; what a user changed in their own copy still wins | `h3_core.py::cfg` |
| pack, category | an option pack is a folder under `options/`: `core` holds the built-in options, every other pack is an extra pack and only adds. A category is one list in a pack, named for where it goes (`fields.setting`) | `h3_packs.py::read_pack` |
| look | a named table: lists for style, lighting, atmosphere, ambient sound and music (or no music), and a setting for each chip. A saved state names its look, and the node draws the fields marked to vary from inside it unless that is switched off | `h3_core.py::look_of` |
| chip | camera mount, coverage, tempo: the editor's shortcuts, which fill ordinary fields. The node reads those fields and never the chip | `h3_ui.py::DROP` |
| mode | several things. The four that get mixed up: H3's input mode (`t2va` to `ref2va`), ComfyUI's App Mode, `pick_mode` (random or step-through), and a ComfyUI node that is bypassed or muted | `h3_core.py::MODES` |
| subject, person, slot | a cast slot (`subj1`, `subj2` ...) is not its number in the prompt: `<Subject N>` counts the slots in use, and `(S1)` goes by who speaks first | `h3_core.py::speaker_numbers` |
| length | frames at 24 a second, rounded up to 17k+5; the editor's seconds and the `seconds` socket are turned into frames | `h3_core.py::align_frames`, `h3_core.py::frames_from_seconds` |
| direction | what one subject does in one shot (gaze, posture ...); not the camera's motion | `h3_core.py::directed_action` |
| stand-in | three fakes of ComfyUI in the tests: a fake frontend, a fake server behind the real frontend, and a page that plays the add-on's side of the messages | `tests/browser/fake_comfy/`, `tests/browser/real_comfy.py`, `tests/browser/harness_embed.html` |
| baseline | recordings of what earlier setups wrote, replayed on every test run | `tests/data/`, `tests/test_baseline.py` |

## What may change and what may not

| | What | Treat it as |
|---|---|---|
| kept | every sentence a saved node can already write (wordings 1 to 4, and the classic node as a whole); the order of sockets, widgets and outputs; the keys of the saved state; the built-in option lists; the earlier draft sizes (`h3_core.py::SIZES`); the recordings in `tests/data/` | what saved workflows rely on. Add beside it; a changed sentence is a new wording |
| live | how the editor looks and behaves, the add-on, the extra option packs, the tools, the tests, the manual | yours to change, by [the rules](../../ROADMAP.md#rules-every-change-must-keep) |
| records | the design records in `docs/superpowers/specs/` (why) and the build plans in `docs/superpowers/plans/` (how each task went, and where the result differs) | read them; where one and the code differ, the code is right |
| named, not built | scene and object cards, four more indie packs, `<scenetrans>` and `<cutoff>`; and there is no license file, by the owner's choice | in `ROADMAP.md` and `README.md` only; nothing in the code |

## Generated: never edit by hand

| File | Made from | By |
|---|---|---|
| `prompt_options.json`, `docs/options/` | `options/` | `python tools/build_packs.py` |
| `js/builder.html`, `docs/index.html` | `web_src/builder.html`, `prompt_options.json`, `docs/options/index.json` | `python tools/build_pages.py`, after the one above |
| `examples/ref2va_builder.json`, `examples/ref2va_builder.app.json` | the graph and the saved state written out in `tools/make_example_workflow.py` | `python tools/make_example_workflow.py` |
| `tests/data/baseline_redesign.json` | recorded once, before the redesign | nothing: it is never recorded again |

CI rebuilds or checks the first three rows and fails on any difference, so commit the built files with their source.
Three commands rewrite what must stay as it is. Leave them alone: `python tools/record_baseline.py --force`,
`python tools/build_packs.py --split`, and `python tests/test_ref_format.py --record-base` (that one is for the day the
text and image modes change on purpose).

## Outside the tree

These rely on the repository. A change that breaks one fails where no test here can see it.

| Who | Relies on |
|---|---|
| every workflow saved so far | the two node names (`__init__.py::NODE_CLASS_MAPPINGS`); the order of each node's widgets, sockets and outputs; the shape of `builder_state`; in a saved app, the card's widget name `h3pb_summary` |
| ComfyUI | `__init__.py::WEB_DIRECTORY`: it loads every script in `js/` as an add-on, so only the add-on and the built editor live there |
| a user's ComfyUI and browser | their saved characters (`js/h3_builder.js::CHAR_FILE`, and `js/h3_builder.js::CHAR_ASIDE` when that file could not be read) and, in the browser, whatever is stored under a name that starts `h3pb.` (characters, presets, history, directions, theme) |

And the repository relies on these:

| What | Where it shows |
|---|---|
| the ComfyUI frontend, at the version CI installs (`.github/workflows/tests.yml`) | App Mode is recognised by that version's page markers (`js/h3_builder.js::APP_INPUT`); the fake frontend is laid out the way that version serves add-ons |
| ComfyUI's own maths for sizes and lengths | copied into `h3_core.py::mp_size` and `h3_core.py::align_frames` |
| MiniMax's and ComfyUI's H3 guides | the wording follows them: [Sources](../../README.md#sources) |

## Keeping the map true

1. Most changes touch no page of the map. One that adds a top-level folder, a generated file, a wording version, a
   message between the editor and the add-on, a name stored on a user's machine, or a kind of change the effects page
   has no section for, updates the map in the same pull request.
2. One home per fact. Where `README.md` or `ROADMAP.md` already says it, link to it.
3. Check: `python tests/test_map.py`, which CI runs with the other Python tests. It fails when a path or a cited name on
   the map is no longer there, when a link lands on a missing heading, when a generated file or a top-level folder is not
   on the map, when the map counts the wordings wrongly, and when what one task reads outgrows one reading.

## Why the map is this small

It follows the Interpretable Context Methodology (Van Clief and McDermott), in the System map form of the
[icm-architect](https://github.com/RinDig/icm-architect) skill, at the smallest size that method allows: an entry file,
this page and an index of effects. There is no note per noun, on purpose: the source files are few and describe
themselves best. Add one only when a section of the effects page no longer fits on one screen. Two departures from the
method: the check is a test that CI runs, and the entry file holds three working rules besides its routes, because they
must be seen by someone who reads nothing else. `CLAUDE.md` is one line that sends Claude Code to `AGENTS.md`, for the
versions that do not read it by themselves; it never holds a second copy.
