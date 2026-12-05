# ComfyUI H3 Prompt Builder

A ComfyUI custom node that builds prompts for **MiniMax H3** from dropdowns, so you pick values instead of typing the model's strict prompt format by hand. A seed-based random mode lets one node produce a different prompt each time you queue it.

> Unofficial. Not affiliated with MiniMax. The format follows MiniMax's published prompt-writing guides as closely as I could confirm; see [What isn't confirmed](#what-isnt-confirmed).

## What it does

- **All five modes.** `t2va`, `i2va`, `fl2va` and `l2va` produce the alignment line (where the mode has one) plus `integrated_multimodal_description`, `overall_soundscape` and `non_diegetic_music`. `ref2va` (full reference) produces the six-section format: `subject_definitions`, `summary`, `retention_analysis`, `detailed_description`, `overall_soundscape`, `non_diegetic_music`.
- **Composable subjects.** Up to 3 subjects, each built from identity, appearance, attire, state and prop. Options are grouped by type (human, animal, creature/robot, object/vehicle, crowd). A subject is described in full the first time it appears and referred to briefly after that.
- **Shots.** Up to 3 shots, each with framing, camera motion (official motion vocabulary, with amplitude and speed), place and conditions (setting, time of day, weather, atmosphere, lighting), per-subject actions, dialogue and free text.
- **References.** Picture roles (frame anchor, subject definition, style reference, multi-panel reference sheet), `<Video 1>`, `<Audio 1>` and `<Audio 2>`, with retention markers such as `fully_preserved` and `fully_copy`.
- **Checks that stop bad prompts.** The node raises an error if shot cut times are out of order or past the clip length, or if the soundscape runs over 4 sentences.
- **Your own options.** Every list lives in `prompt_options.json`. Edit it and press **R** in ComfyUI to refresh the dropdowns.

## Install

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/smas296-art/vigilant-waffle ComfyUI-H3-PromptBuilder
```

The last part names the folder; any name works.

Restart ComfyUI, then add **MiniMax H3 Prompt Builder (dropdowns)** from `utils/prompt`. No extra Python packages are needed.

## Outputs

| Output | Contents |
|---|---|
| `prompt` | The finished H3 prompt. Wire it into your text-encode / H3 prompt input. |
| `length_frames` | 124, 243, 362 or 481 (24 fps). |
| `duration_s` | Clip length in seconds. |
| `random_picks` | What the random mode chose this run, one `field = value` per line. Handy with a Show Text node. |

## Random mode (making many prompts)

Most dropdowns have a **`(random)`** choice at the top. New nodes never start on it, so nothing is random until you choose it.

- **`seed`**: decides the random picks. The same seed always gives the same prompt. Set *control after generate* to `randomize` or `increment`, then queue the workflow as many times as you want prompts. Each run gets a new combination.
- **`random_scope`**:
  - `only fields set to (random)`: fields you set to a real value stay fixed. This is the "lock" behaviour.
  - `every dropdown`: everything shufflable varies, including fields you set. Subjects you left empty stay off.
- **Type-aware:** a random attire, state or prop always fits the subject's type, so a fox never gets a chef's uniform. If the identity is random but you fixed an attribute (say, *long red wool coat*), the identity is drawn from that attribute's type.
- Timing, speaker, dialogue, reference roles, retention and the alignment line are never randomized.

## Browser builder

`docs/index.html` is a stand-alone page with the same logic. It works offline in any browser, and you can turn on GitHub Pages for `/docs` to host it. It adds a few extras the node doesn't have: field locks, batch generation of up to 1,000 prompts, presets, history, undo, and a draggable shot timeline. Presets and history live in your browser only.

## Tests

```bash
python tests/test_node.py
```

These run without ComfyUI and check the envelope for each mode, the six ref2va sections, cut-time and soundscape errors, and that random mode is repeatable, varied, type-aware and respects fixed fields.

## What isn't confirmed

These parts are my best reading of the sources, not quotes from MiniMax:

- The `fl2va` and `l2va` alignment lines are paraphrased from the guide's description. Paste the official wording into `headers` in `prompt_options.json`. The `i2va` line is verbatim.
- The cut-time format `At 00:03.000` comes from ComfyUI's H3 guide, not the base guide.
- Camera sentences such as "The camera slowly pushes in" use the official motion vocabulary in my own phrasing.
- In ref2va, the one-line explanation after each retention marker is my wording, except the `fully_copy` audio line. The four-picture limit and the reference-sheet wording are my choices. `<Video 1>` handling is basic.
- Full-reference generation prompts are usually 350–500 words in `detailed_description`. The sample options alone come out much shorter, so use the extra-text inputs or richer options.
- The sample options in `prompt_options.json` are placeholders. Replace them with your own.

## Sources

- MiniMax H3 base prompt guide: [`skills/h3-prompt-writing/references/base-en.txt`](https://github.com/MiniMax-AI/MiniMax-H3/blob/main/skills/h3-prompt-writing/references/base-en.txt)
- MiniMax H3 full-reference guide: [`skills/h3-prompt-writing/references/ref-en.txt`](https://github.com/MiniMax-AI/MiniMax-H3/blob/main/skills/h3-prompt-writing/references/ref-en.txt)
- ComfyUI's H3 prompt guide: <https://docs.comfy.org/tutorials/video/minimax/minimax-h3-prompt-guide>
