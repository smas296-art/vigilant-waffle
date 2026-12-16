# MiniMax H3 Prompt Builder: start here

ComfyUI custom nodes that write prompts for the MiniMax H3 video model: two nodes, an editor that opens over the canvas,
and the same editor as a stand-alone page. A user installs it by cloning this whole repository into ComfyUI's custom
nodes folder, so everything here ships. This file only routes: with the two pages of the map it tells you where to go,
and the code tells you the rest.

## Where things live

| Path | What it holds |
|---|---|
| `h3_core.py` | the classic node, and every sentence of the prompt either node writes |
| `h3_ui.py` | the builder node: reads the editor's saved state and runs the same build |
| `h3_packs.py`, `h3_config.py` | reading the option packs; checks on the options file |
| `__init__.py` | what ComfyUI loads: both nodes, the `js/` folder, the routes the editor reads |
| `web_src/` | the editor's source, one page |
| `js/` | what ComfyUI serves: the add-on `js/h3_builder.js` and the built editor |
| `options/`, `prompt_options.json`, `schemas/` | the option packs, the options file built from them, and its schema |
| `tools/` | builders, checkers and two tools for a real install; each says what it does in its first lines |
| `tests/` | Python tests; the browser tests and the stand-ins for ComfyUI are in `tests/browser/` |
| `examples/` | the example workflow and the example app |
| `docs/` | the built stand-alone page, compatibility, releasing, design records, and the map in `docs/map/` |
| `.github/workflows/` | CI: the tests on every push, a nightly comparison, a release on a version tag |
| `README.md`, `ROADMAP.md`, `CHANGELOG.md`, `pyproject.toml` | the manual; the plan and the rules; what changed; the version |

## Route by what you are doing

| If you are | Read | Then |
|---|---|---|
| new here, or unsure what a name means | [what is what](docs/map/CONTEXT.md) | come back to this table |
| about to change something | your sections of [what moves with it](docs/map/effects.md) | run the checks they name |
| picking up where someone stopped | the open pull requests, newest first, and what each says is left | carry on in that branch |
| choosing what to do next | [Status](ROADMAP.md#status), then [ideas not in the plan](ROADMAP.md#ideas-not-in-the-plan) | ask the owner before starting one |
| checking what is already done | [CHANGELOG.md](CHANGELOG.md), newest first | the merged pull requests show anything newer |
| asking why something is the way it is | the design record whose name fits, in `docs/superpowers/specs/` | where it and the code differ, the code is right |
| asking what a user sees | that feature's section of [README.md](README.md), not the whole file | |
| running the checks | [Tests](README.md#tests) | |
| releasing | [docs/RELEASING.md](docs/RELEASING.md) | |

## Before you push

- Read [how to contribute](ROADMAP.md#how-to-contribute): tests first, and the rules every change must keep.
- Work on a branch and open a pull request. Nothing reaches `main` until the repository's owner says so.
- Nothing personal goes in: nobody's own workflows, pictures, or model and LoRA names.
- If you stop before the work is finished, write into its pull request what is done, what is left and what was not
  checked. The next session starts from there, not from a chat.
