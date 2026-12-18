# visual-word-magic: start here

ComfyUI custom nodes that write prompts for the MiniMax H3 video model from a few linked picks. A user installs it by
cloning this whole repository into ComfyUI's custom nodes folder, so everything here ships. The earlier, much larger
builder is kept whole at the `legacy-v1` tag: read from it, do not bring it back.

## Where things live

| Path | What it holds |
|---|---|
| `__init__.py` | what ComfyUI loads: the three nodes and the `web/` folder |
| `vwm/graph.py` | the option web: traits, ranking, clashes, seeded fill, the why notes |
| `vwm/lexicon.py` | your own words -> traits; verb forms for phases; the words of each look part |
| `vwm/beats.py` | the beats: parsing, joiners, camera and sound beats |
| `vwm/write.py` | the prompt: t2va and ref2va layouts, subjects, references, kept looks and changes |
| `vwm/check.py` | the checker |
| `vwm/node.py` | the nodes, and `build()` that ties it together |
| `web/graph.json` | the options and their traits (the one data file) |
| `web/vwm.js`, `web/rank.js` | the panel on the H3 Prompt node (picks, picker, live preview) and the H3 Subject card; `rank.js` mirrors `graph.rank` |
| `examples/` | the example workflow; its widget values follow the nodes' input order (`tests/test_example_workflow.py`) |
| `vwm/size.py` | width and height from shape and megapixels (ComfyUI's Resolution Selector maths) |
| `tests/` | pytest; `test_write.py` pins text equal to `legacy-v1`; `tests/browser/` runs the panel in the real frontend |
| `docs/H3_FACTS.md` | what is confirmed about H3 and what is a choice made here |
| `README.md`, `CHANGELOG.md`, `pyproject.toml` | the manual; what changed; the version |

## What moves together

- A ranking rule in `vwm/graph.py` -> the same in `web/rank.js` (`tests/test_js_parity.py`).
- A sentence in `vwm/write.py` -> `docs/H3_FACTS.md` (confirmed or mine) and the README if a user sees it.
- A sentence the earlier builder also wrote -> keep it equal, or say in `docs/H3_FACTS.md` why it differs.
- An option in `web/graph.json` -> tags, likes and clash from the traits already used; run the tests.
- A node input added, removed or moved -> `examples/*.json` widget values in the same order.
- Anything a person sees on the panel (`web/vwm.js`) -> `tests/browser/test_panel_real.py` and the README's panel and card sections.
- A version -> `pyproject.toml`, `__init__.py` and the top of `CHANGELOG.md` together (`tests/test_version.py`).

## Before you push

- Tests first; `python -m pytest` green.
- Work on a branch and open a pull request. Nothing reaches `main` until the repository's owner says so.
- Nothing personal goes in: nobody's own workflows, pictures, or model and LoRA names.
- If you stop before the work is finished, write into its pull request what is done, what is left and what was not
  checked. The next session starts from there, not from a chat.
