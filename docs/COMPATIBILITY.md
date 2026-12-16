# ComfyUI compatibility

Which ComfyUI versions the builder has been checked on, and how. A row is added for each install someone checks; please add
yours in a pull request or an issue.

## Matrix

| ComfyUI | Frontend | Python | OS | Builder | Result | Date |
|---|---|---|---|---|---|---|
| 0.47.0 (stand-in) | 1.59.15 (stand-in) | 3.10, 3.11, 3.12, 3.13 | Linux (CI) | 0.9.0 | pass: Python tests, browser tests against `tests/browser/fake_comfy` | 2026-12-16 |
| 0.47.0 (stand-in) | 1.59.15 (the real build) | 3.12 | Linux (CI) | after 0.9.0 | pass: `tests/browser/test_app_mode.py` (an app, the classic node, Nodes 2.0); nothing generated | 2026-12-16 |
| *real install* | | | | | **not yet checked** | |

The first two rows are what CI proves on every push. The first: the nodes and their wording on four Python versions, and
the editor and the ComfyUI extension in Chromium against a stand-in laid out the way frontend 1.59.15 serves extensions.
The second: the extension inside the real frontend 1.59.15 (`comfyui-frontend-package`), served by a stand-in for
ComfyUI's server that runs no models. Neither is a real ComfyUI. The rows below them come from real installs only.

## Checking an install

### 1. Automatic: `tools/comfy_smoke.py` (about a minute)

With ComfyUI running and this folder in `custom_nodes`:

```bash
cd ComfyUI/custom_nodes/<this folder>
python tools/comfy_smoke.py                       # or --url http://host:8188 --out report.json
```

It reads ComfyUI's version, checks both nodes are registered with this repository's inputs and outputs in the same order,
that the editor's routes answer, lists the H3 nodes that ComfyUI has, and queues three builder states through ComfyUI's own
executor (no model is loaded), comparing the text with this repository's. It ends with the row to paste into the matrix.
Use the Python that runs ComfyUI (for the portable build: `python_embeded\python.exe tools\comfy_smoke.py`).

### 2. By hand: what a script can't click (about 20 minutes)

Tick each, and put any that fail in the Result column. These are the items under "Needs someone with a running ComfyUI"
in ROADMAP.md.

- [ ] Open `examples/ref2va_builder.json`. No missing-node warning for the builder; the node face shows the prompt.
- [ ] A link from the builder's `ref_image_size` output into the H3 reference node's `ref_image_size` input is accepted,
      and survives save and reload.
- [ ] A workflow saved before the redesign (`tests/data/workflow_before_redesign.json`) keeps all its links after the new sockets appear.
- [ ] On a workflow saved before the builder had `ref_image_size`, the output appears after a reload and earlier links stay.
- [ ] A Wiring-card fix is undone by exactly one Ctrl+Z.
- [ ] With Nodes 2.0 on (where offered), the card on the node shows the prompt, and its second line follows a renamed
      source node within a second.
- [ ] Open `examples/ref2va_builder.app.json`. It opens in App Mode with the inputs Prompt, Picture 1 and Seed; **Edit prompt**
      opens the editor, **Save** updates the card, and Run generates with the edited prompt and shows the video in the app.
- [ ] The same app on a phone: the editor fills the screen, saves and closes.
- [ ] Inside a subgraph and a group node the builder still opens, previews and queues.
- [ ] Save a character, restart ComfyUI: it is still there, and the file is `user/default/h3_prompt_builder_characters.json`
      (or the signed-in user's folder with `--multi-user`).
- [ ] The stage shows the Load Image picture as its backdrop in an image mode.
- [ ] Dragging a person on the stage with a finger moves them without scrolling the page (touch screen or tablet).
- [ ] In a frontend that turns widgets into input sockets, links to `length`, `seconds`, `width` and `height` of a saved
      workflow still land on those sockets.
- [ ] Shape and megapixels give the same `width` and `height` as a Resolution Selector with Multiple 32 (0.3, 0.4, 0.98 and 1 in each shape).
- [ ] Turn the library pack on in a node, pick a library option, queue: the run uses it.

### 3. Report

Add a row: ComfyUI and frontend versions from the script, your OS, the builder version (`__version__` in `__init__.py`),
"pass" or what failed, and the date.
