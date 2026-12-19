# visual-word-magic: start here

ComfyUI custom nodes that write prompts for the MiniMax H3 video model from a few linked picks. A user installs it by
cloning this whole repository into ComfyUI's custom nodes folder, so everything here ships. The earlier, much larger
builder is kept whole at the `legacy-v1` tag: read from it, do not bring it back.

## Where things live

| Path | What it holds |
|---|---|
| `__init__.py` | what ComfyUI loads: the three nodes and the `web/` folder |
| `vwm/graph.py` | the option web: traits, ranking, clashes, seeded fill, the why notes |
| `vwm/lexicon.py` | your own words -> traits; what kind of thing a subject's words name; verb forms for phases; the words of each look part |
| `vwm/beats.py` | the beats: parsing, joiners, camera and sound beats, and the cut lines that begin shots |
| `vwm/reels.py` | the planned reels: how many shots fit the seconds and the pace, and what each says for a person, an animal, a vehicle, an object or a place |
| `vwm/write.py` | the prompt: t2va and ref2va layouts, subjects, references, kept looks and changes |
| `vwm/check.py` | the checker |
| `vwm/node.py` | the nodes, `build()` that ties it together, and the default showcase reel |
| `web/graph.json` | the options and their traits (the one data file) |
| `web/vwm.js` | the cards on the H3 Prompt and H3 Subject nodes, and the live preview |
| `web/app.js` | the app: the full-window screen that Edit opens (clip, cast, the scene as a sentence, the storyboard and the selected shot, the prompt beside them) |
| `web/ui.js` | the shared look (`--vw-*` colours and type, light and dark), drawn icons, the list picker, widget and chain helpers, and the Subject card |
| `web/studio.js` | the Studio layout of the app: resizable panes, the moving monitor, the Simple and Advanced views |
| `web/director.js` | the Director view the app opens in: the reference crop per framing, Play reel, the Shot, Setup and Script panels |
| `web/lab.js`, `web/variations.js` | undo and redo, and Take Lab: four variants side by side, kept shots and scene fields, favourites, mixing single shots |
| `web/beatTools.js` | the Action, Sound, Scene and Sequence pickers on a shot, and Fill empty |
| `web/board.js`, `web/shots.js` | pure helpers: `board.js` draws a storyboard frame from a framing, a kind, a ratio and the scene's backdrop (sky, land, air; colours per sky in `ui.js`); `shots.js` writes the app's shots as beats text |
| `examples/` | the example workflow and the same as a ComfyUI app; widget values follow the nodes' input order (`tests/test_example_workflow.py`) |
| `vwm/size.py` | width and height from aspect ratio and megapixels (ComfyUI's Resolution Selector maths) |
| `tests/` | pytest; `test_write.py` pins text equal to `legacy-v1`; `tests/browser/` runs the card and the app in the real frontend |
| `docs/H3_FACTS.md` | what is confirmed about H3 and what is a choice made here |
| `README.md`, `CHANGELOG.md`, `pyproject.toml` | the manual; what changed; the version |

## What moves together

- A ranking rule in `vwm/graph.py` -> nothing in the browser: the node sends every list ranked (`ranks` in the preview).
- A framing or camera move a reel or a list can write -> `web/board.js` draws it (`tests/test_js_parity.py`).
- A line a reel writes (`vwm/reels.py`) -> it says where to look, never what is there; all five kinds; `tests/test_reels.py`;
  `docs/H3_FACTS.md`. The showcase for a person at a steady pace stays word for word the default of 2.0, which gave the owner good clips.
- A colour, a font or a spacing -> the `--vw-*` tokens in `web/ui.js`, for both themes; no emoji as icons.
- A sentence in `vwm/write.py` -> `docs/H3_FACTS.md` (confirmed or mine) and the README if a user sees it.
- A sentence the earlier builder also wrote -> keep it equal, or say in `docs/H3_FACTS.md` why it differs.
- An option in `web/graph.json` -> tags, likes and clash from the traits already used; run the tests.
- A node input added, removed or moved -> `examples/*.json` widget values in the same order (both files).
- Anything a person sees on a card or in the app (`web/vwm.js`, `web/app.js`, `web/ui.js`) -> `tests/browser/test_panel_real.py` and the README's card and app sections.
- The beats grammar (`vwm/beats.py`) -> its docstring (the node's tooltip), the README's Beats section, and the shot editor in `web/app.js`, which writes the same lines through `web/shots.js` (`tests/test_js_parity.py`).
- A reel the planner can write (`REELS` in `vwm/reels.py`) -> a held line (`HELD`) for every role that names a posture or
  a gait (`tests/test_reels.py`), the node's `reel` tooltip, the README, and `CHANGELOG.md` if a new node starts on it.
- The quiet rule (no style, no ambience in reference to video) belongs to the trailer's own lines, planned or written
  into `beats` by the app; beats a person wrote keep both (`vwm/node.py`, `tests/test_reels.py`).
- A view of the app (`web/studio.js`, `web/director.js`, `web/lab.js`, `web/beatTools.js`) -> its test in `tests/browser/`
  and the README; its colours come from the `--vw-*` tokens in `web/ui.js`, not from new hex values.
- An option added to `web/graph.json` changes what a saved seed picks -> say so in `CHANGELOG.md`.
- A sky, a land or an air the node can send (`backdrop` in `vwm/node.py`) -> `web/board.js` draws it and `web/ui.js` colours it
  (`tests/test_js_parity.py`, `tests/test_reels.py`).
- A version -> `pyproject.toml`, `__init__.py` and the top of `CHANGELOG.md` together (`tests/test_version.py`).

## Before you push

- Tests first; `python -m pytest` green. A syntax check of a web file needs a `.mjs` copy: `node --check x.js` lets a
  module's syntax error through (`tests/test_js_parity.py` does this for all of them).
- Work on a branch and open a pull request. Nothing reaches `main` until the repository's owner says so.
- Nothing personal goes in: nobody's own workflows, pictures, or model and LoRA names.
- If you stop before the work is finished, write into its pull request what is done, what is left and what was not
  checked. The next session starts from there, not from a chat.
