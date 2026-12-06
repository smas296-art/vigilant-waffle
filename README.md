# ComfyUI H3 Prompt Builder

ComfyUI custom nodes that build prompts for **MiniMax H3**, so you pick values instead of typing the model's strict prompt format by hand. A seed-based random mode lets one node produce a different prompt each time you queue it.

There are two nodes:

- **MiniMax H3 Prompt Builder**: a small node with a summary and an **Edit prompt…** button. Edit opens the full builder over the canvas (tabs, shot timeline, coloured preview, checker, presets). **Save to node** stores everything in the node, so it travels with the workflow. Start here.
- **MiniMax H3 Prompt Builder (classic dropdowns)**: every setting as its own dropdown (about 100 of them). Use it when you want to wire individual settings from other nodes.

Both produce exactly the same prompt for the same settings.

> Unofficial. Not affiliated with MiniMax. The format follows MiniMax's published prompt-writing guides as closely as I could confirm; see [What isn't confirmed](#what-isnt-confirmed).

## What it does

- **All five modes.** `t2va`, `i2va`, `fl2va` and `l2va` produce the alignment line (where the mode has one) plus `integrated_multimodal_description`, `overall_soundscape` and `non_diegetic_music`. `ref2va` (full reference) produces the six-section format: `subject_definitions`, `summary`, `retention_analysis`, `detailed_description`, `overall_soundscape`, `non_diegetic_music`.
- **Composable subjects.** Up to 3 subjects, each built from identity, appearance, attire, state and prop. Options are grouped by type (human, animal, creature/robot, object/vehicle, crowd). A subject is described in full the first time it appears and referred to briefly after that.
- **Shots.** Up to 3 shots, each with framing, camera motion (official motion vocabulary, with amplitude and speed), place and conditions (setting, time of day, weather, atmosphere, lighting), per-subject actions, dialogue and free text.
- **References.** Picture roles (frame anchor, subject definition, style reference, multi-panel reference sheet), `<Video 1>`, `<Audio 1>` and `<Audio 2>`, with retention markers such as `fully_preserved` and `fully_copy`.
- **Prompt checker.** Catches the mistakes ComfyUI's H3 guide warns about (details below). It can warn, stop the run, or stay off. Cut times that are out of order or past the clip length, and a soundscape over 4 sentences, always stop the run.
- **Size, length and embeddings.** Aspect presets in multiples of 32, a custom size that snaps to 32, a custom length that snaps to 17k+5 frames, and a dropdown of the style embeddings in `models/embeddings/`.
- **Your own options.** Every list lives in `prompt_options.json`. Edit it and press **R** in ComfyUI to refresh the dropdowns.

## Install

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/smas296-art/vigilant-waffle ComfyUI-H3-PromptBuilder
```

The last part names the folder; any name works.

Restart ComfyUI, refresh the browser, then add **MiniMax H3 Prompt Builder** from `utils/prompt`. No extra Python packages are needed.

### Updating

```bash
cd ComfyUI/custom_nodes/ComfyUI-H3-PromptBuilder
git pull
```

Then restart ComfyUI (on Vast and other supervisor-based images: `supervisorctl restart comfyui`) and hard-refresh the browser with **Ctrl+Shift+R**. ComfyUI caches extension JavaScript, so a normal refresh can keep the old editor.

## Using the builder node

1. Add **MiniMax H3 Prompt Builder** and click **Edit prompt…** (or click the summary).
2. Set things up in the editor. The preview on the right is exactly what the node will output.
3. Click **Save to node** (Ctrl/Cmd+S). **Cancel** or Esc closes without saving and asks first if you changed something.

The node face shows the mode, length, shots, subjects, how many fields vary, the warning count, and the start of the prompt.

**Varying fields on each run.** Inside ComfyUI, the small icon on each dropdown is a **dice**: click it to make that field vary every time you queue. **Vary all / Vary none** set them in bulk, and **Preview a run** shows one possible result. The node's `seed` and `pick_mode` then work exactly as described under [Making many prompts](#making-many-prompts-random-and-step-through): random picks, or step through every combination of the dice fields.

**Embeddings.** The embedding box suggests the files in `ComfyUI/models/embeddings/`.

**Options.** The editor loads `prompt_options.json` from the server each time it opens, so edits to that file show up the next time you click Edit. If a saved setting is no longer in the file, the editor keeps it, marks it "(not in config)" and warns you.

If the editor ever fails to load (for example after a ComfyUI update), the node still runs from its saved settings. You'll see a plain `builder_state` text box instead of the summary; please open an issue with the browser console errors.

## Outputs

| Output | Contents |
|---|---|
| `prompt` | The finished H3 prompt. Wire it into your text-encode / H3 prompt input. |
| `length_frames` | 124, 243, 362 or 481 (24 fps). |
| `duration_s` | Clip length in seconds. |
| `random_picks` | What random or step-through mode chose this run, one `field = value` per line (step-through starts with "combination k of N"). Handy with a Show Text node. |
| `width`, `height` | The video size to feed your empty-latent node. |
| `warnings` | What the prompt checker found, or "No problems found." |

## Making many prompts: random and step-through

In the builder node, mark fields with the dice (above). In the classic node, most dropdowns have a **`(random)`** choice at the top. New nodes never start on it, so nothing is random until you choose it.

- **`seed`**: decides the random picks. The same seed always gives the same prompt. Set *control after generate* to `randomize` or `increment`, then queue the workflow as many times as you want prompts. Each run gets a new combination.
- **`random_scope`**:
  - `only fields set to (random)`: fields you set to a real value stay fixed. This is the "lock" behaviour.
  - `every dropdown`: everything shufflable varies, including fields you set. Subjects you left empty stay off.
- **Type-aware:** a random attire, state or prop always fits the subject's type, so a fox never gets a chef's uniform. If the identity is random but you fixed an attribute (say, *long red wool coat*), the identity is drawn from that attribute's type.
- **`pick_mode`**:
  - `random`: picks from a seeded generator, using the weights in the config (below).
  - `step through every combination`: the seed becomes a counter. Seeds 0, 1, 2 … N-1 give every combination of the varying fields exactly once, then it wraps around. Set *control after generate* to `increment` and queue N runs. `random_picks` shows "combination k of N" so you know when you're done. Weights don't apply here, and fields in shots beyond `shot_count` or for subjects you left empty aren't counted.
- Timing, speaker, dialogue, reference roles, retention and the alignment line are never randomized.

### Weights

Any option list in `prompt_options.json` can be an object of `"option": weight` instead of a plain list:

```json
"weather": { "": 2, "in light rain": 3, "in heavy rain": 1, "in thick fog": 0 }
```

Here light rain comes up three times as often as heavy rain. A weight of 0 means never: random mode skips it and step-through leaves it out. Plain lists still work and give every option the same weight. This works for subject groups too (`"human": {"woman": 2, "man": 1}`).

## Prompt checker

`check_level` is `warn` (default), `strict: stop on problems` or `off`. It flags:

- **Negative phrasing** in your free text, such as "no", "don't", "without" or "avoid". H3 runs at cfg 1 with no negative branch, so saying "don't include X" can add X.
- **Dialogue in quotation marks** in free text. Spoken lines belong in the dialogue input so they go in `<d>` tags; quotation marks are for on-screen text.
- **Time ranges** like `[2s-4s]`. H3 wants single cut times, so add a shot instead.
- **Ellipses or emoji in a spoken line**, which can make speech harder to understand.
- **A spoken line with no speaker** (the line is left out).
- **Reference mismatches** in full-reference mode, such as a shot anchored to a picture whose role isn't "frame anchor".
- **Notes** that never stop a run: fl2va with more than one shot, a full-reference description under 350 words, snapped sizes and lengths.

It also fixes two things quietly and reports them: it removes quotation marks wrapped around a spoken line, and it adds a full stop if the line doesn't end with `.`, `?` or `!`.

The checker looks for keywords, so it can be wrong. "not far away" counts as negative phrasing, for example. In that case use `warn` and ignore the note.

## Browser builder

`docs/index.html` is a stand-alone page with the same logic (the same file the node opens, at `js/builder.html`; both are generated from `web_src/builder.html` by `python tools/build_pages.py`). It works offline in any browser, and you can turn on GitHub Pages for `/docs` to host it. It has the same random weights, checker and size/length/embedding controls, plus extras the node doesn't have: field locks, batch generation of up to 1,000 prompts at a time (random, or every combination in chunks with a "start at" number), presets, history, undo, and a draggable shot timeline. Presets and history live in your browser only. Its output matches the node's exactly for the same settings.

## Tests

```bash
tests/run_py.sh                          # Python tests, no ComfyUI needed
python tests/browser/test_embed.py       # the builder page, stand-alone and embedded (needs Playwright)
python tests/browser/test_extension.py   # the ComfyUI add-on in a stand-in ComfyUI (needs Playwright)
python tests/browser/test_parity_ui.py   # builder preview == queued prompt, 60 random setups
```

The browser tests serve the repo over a local web server and use a stand-in for ComfyUI laid out the way frontend 1.59.15 (ComfyUI v0.47.0) serves extensions. The Python tests check:
- the envelope for each mode and the six ref2va sections
- the cut-time and soundscape errors
- that random mode is repeatable, varied, type-aware, follows weights and respects fixed fields
- that step-through covers every combination exactly once and wraps around
- each checker rule, and that strict mode stops while off stays silent
- the size and length snapping maths
- where the embedding goes

## What isn't confirmed

These parts are my best reading of the sources, not quotes from MiniMax:

- The `fl2va` and `l2va` alignment lines are paraphrased from the guide's description. Paste the official wording into `headers` in `prompt_options.json`. The `i2va` line is verbatim.
- The cut-time format `At 00:03.000` comes from ComfyUI's H3 guide, not the base guide.
- Camera sentences such as "The camera slowly pushes in" use the official motion vocabulary in my own phrasing.
- In ref2va, the one-line explanation after each retention marker is my wording, except the `fully_copy` audio line. The four-picture limit and the reference-sheet wording are my choices. `<Video 1>` handling is basic.
- Full-reference generation prompts are usually 350–500 words in `detailed_description`. The sample options alone come out much shorter, so use the extra-text inputs or richer options.
- The aspect presets other than 16:9 (1344×768, the documented native size) are my picks at a similar pixel count.
- Where the embedding goes (first thing in Shot 1, as `embedding:name`) is my choice; the guide only says to use the `embedding:` syntax.
- The sample options in `prompt_options.json` are placeholders. Replace them with your own.

## Sources

- MiniMax H3 base prompt guide: [`skills/h3-prompt-writing/references/base-en.txt`](https://github.com/MiniMax-AI/MiniMax-H3/blob/main/skills/h3-prompt-writing/references/base-en.txt)
- MiniMax H3 full-reference guide: [`skills/h3-prompt-writing/references/ref-en.txt`](https://github.com/MiniMax-AI/MiniMax-H3/blob/main/skills/h3-prompt-writing/references/ref-en.txt)
- ComfyUI's H3 prompt guide: <https://docs.comfy.org/tutorials/video/minimax/minimax-h3-prompt-guide>
