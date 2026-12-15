# Roadmap

Where the H3 Prompt Builder is heading, what is done, and where help is wanted.

The stable version is on `main`. The redesign lives on the `redesign` branch: all 18 of its tasks are built and pass
every test. The branch awaits its final review and the real-ComfyUI checks below. Nothing from `redesign` is on `main` yet.

## Why a redesign

The Clip and Subjects tabs were thin on options yet cluttered, and the Clip settings were not connected to
ComfyUI's H3 nodes. The goal is a streamlined tool where a few choices each set many things at once, with the
main use in mind: one input picture with two or three people talking.

Full details: [design record](docs/superpowers/specs/2026-12-14-redesign-design.md) and
[build plan](docs/superpowers/plans/2026-12-14-redesign.md) (every task, with wording rules and tests).

## Done (on `redesign`)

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

### Needs someone with a running ComfyUI

These cannot be proven in the test stand-in. Reports from a real install are very welcome:

1. A link from the builder's `ref_image_size` output into the H3 reference node is accepted.
2. Workflows saved from `main` keep all their links after the new sockets appear.
3. A wiring-card fix is exactly one Ctrl+Z.
4. The node face updates under the newer Vue node renderer.
5. Behaviour inside subgraphs and group nodes.
6. Saved characters land in `user/default/h3_prompt_builder_characters.json` (or the signed-in user's folder with `--multi-user`) and are there again after a restart.
7. The stage shows the picture from Load Image's preview address as its backdrop.
8. On a workflow saved before the builder had its `ref_image_size` output, the output appears after a reload, the earlier links stay, and a new link from it into the reference node's `ref_image_size` input survives save and reload.
9. Dragging a person on the stage with a finger (touch screen or tablet) moves them without scrolling the page.
10. In a frontend that turns widgets into input sockets, the links to `length`, `seconds`, `width` and `height` of a saved workflow still land on those sockets (the slots the file stores counted them alone).

### Ideas not in the plan

- MiniMax's base-guide camera phrasing ("pushes in with small amplitude at slow speed"). Today's phrasing was kept on purpose.
- `<scenetrans>` and `<cutoff>` for a line that crosses a cut or the end of the clip.
- Wiring-card fixes for reference sockets (pictures, videos, audio); they are flagged only.
- More looks, and better contents for the seven that exist. They live under `looks` in `prompt_options.json`.

## How to contribute

1. Branch from `redesign`, not `main`.
2. Pick an item above (or open an issue first for anything not listed) and read the related section in the build plan.
3. Write the tests first and see them fail for the right reason.
4. Open a pull request against `redesign`.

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

| Path | What |
|---|---|
| `h3_core.py`, `h3_ui.py` | The nodes and all prompt wording |
| `web_src/builder.html` | The editor source. Run `python3 tools/build_pages.py` to rebuild `js/builder.html` and `docs/index.html` |
| `js/h3_builder.js` | The ComfyUI extension: node face, graph reading, wiring fixes, the saved characters' file in user data |
| `prompt_options.json` | Every option list |
| `tests/` | Python tests; `tests/browser/` holds the Playwright tests and a stand-in ComfyUI |

### Running the tests

```bash
sh tests/run_py.sh                        # Python, no dependencies
pip install playwright && playwright install chromium
python3 tests/browser/test_embed.py       # the editor
python3 tests/browser/test_extension.py   # the ComfyUI extension, against the stand-in
python3 tests/browser/test_parity_ui.py   # editor preview == node output, 60 setups
```

The browser suites accept test names as arguments to run just those.

## Getting to `main`

All 18 tasks are done. `redesign` merges once its final review has passed and the real-ComfyUI checks above have been
confirmed, and only with the owner's word.
