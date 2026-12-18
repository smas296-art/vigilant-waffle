# visual-word-magic

MiniMax H3 prompts for ComfyUI from a few linked picks. Pick a place, a time, a light: the other lists re-rank to what
fits, hide what clashes, and anything you leave on `(auto)` fills itself, the same way every time for the same seed.
No AI call, no key: it is a small web of options and offline rules. Every field also takes your own words, and every
part of the prompt can be added to or replaced.

> Unofficial. Not affiliated with MiniMax. The layouts follow MiniMax's published H3 guides; what is confirmed and what
> is my own choice is listed in [docs/H3_FACTS.md](docs/H3_FACTS.md).

Modes: **t2va** (text to video with audio) and **ref2va** (full reference). One shot per clip.

## Install

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/smas296-art/vigilant-waffle visual-word-magic
```

Restart ComfyUI and hard-refresh the browser (Ctrl+Shift+R). The nodes are under `prompt/visual-word-magic`. No extra
Python packages are needed.

**Coming from the earlier H3 Prompt Builder (0.9.0)?** This version replaces it, and its nodes are gone. To keep it:
`git checkout legacy-v1` in this folder (or `git checkout 965d412`, the same version), and restart ComfyUI.

## Example workflow

Drag [examples/visual-word-magic_ref2va.json](examples/visual-word-magic_ref2va.json) onto ComfyUI. It is ready to run
once you pick a picture in **Load Image (Picture 1)** and have the MiniMax H3 models. The **Start here** note on the
canvas walks through it:

- **H3 Subject S1** keeps the person from Picture 1 and changes only her outfit.
- **H3 Subject S2** is picked by the web.
- **H3 Prompt** has place and time locked ("on a rainy city street", "at night"); everything else fills to fit them.
- Beats run in order, including a `?` beat, a camera beat and a sound beat.
- The prompt, `why` and `warnings` show in preview boxes. The prompt and length feed ComfyUI's **MiniMax H3 Reference
  to Video** node, wired to sampling, decode and **Save Video** like the H3 template.

Change the seed for another take, or lock or turn off any field.

## The three nodes

```
[H3 Subject] -> [H3 Subject] --subjects--> [H3 Prompt] --prompt--> (H3 node's text)
[H3 Reference] -> [H3 Reference] --refs--/        \--why, warnings, length
```

### H3 Prompt

| Input | What it does |
|---|---|
| `mode` | `t2va` or `ref2va` |
| `length` | frames; snapped to H3's 17k+5 (243 ≈ 10.1 s) and given back on the `length` output |
| `seed` | picks the `(auto)` fields; the same seed and picks give the same prompt |
| `fill` | `full`: fill every `(auto)` field · `light`: only fields something you picked links to · `none`: only what you set |
| a list per field | place, time, weather, light, mood, style, framing, lens, camera move, subject, action, ambience, music. `(auto)` lets the web fill it, `(off)` writes nothing, an option locks it |
| `<field>_text` | your own words: lock the field to them. They still join the web: "a flooded tunnel" counts as wet, dark, inside |
| `move_speed`, `move_amount` | slow / fast, small / large for the camera move |
| `beats` | what happens, in order (below) |
| `sections` | `+soundscape: A door creaks.` adds to a section; `=music: A lone cello.` replaces it. Names: description, soundscape, music, and in ref2va definitions, summary, retention |
| `weights` | `neon=3, fog=0.5`: options containing the word are picked more or less often; `=0` never |
| `ban` | `rain, crowd`: options containing these are never picked |

Outputs: `prompt`; `why` (every field, what it came from, and what was hidden and why); `warnings`; `length`.

In ComfyUI the lists re-rank as you pick: what fits moves up, what clashes is taken out, and the field's label says how
many clash. A value you already chose always stays.

### H3 Subject (chain up to 3; the first is S1)

`noun` from the list or `noun_text` (your own: "lighthouse keeper"); `(auto)` lets the web pick. `name` (used after the
first mention), `position` on the stage, and the look: `body`, `outfit`, `hair`, `face`, `marks`, `colours`, `props`,
`voice`. Write them as you would say them: `short grey hair` becomes "with short grey hair", `a red coat` becomes "in a
red coat".

For **ref2va**: `source` (Picture 1–9 or Video 1–3), `retention`, `on_change`, `where_in_ref`.

**Kept from a reference.** With a source kept `fully_preserved` or `partially_preserved`, the reference owns the look:
every look field you leave empty is kept and nothing is written for it. A field you fill is a **change**:
"<Subject 1> is the woman in <Picture 1>, now in a yellow raincoat." What a change does to `fully_preserved` is
`on_change`:

| on_change | written as |
|---|---|
| partially_preserved (write the changes) | `partially_preserved`, and the retention line names what changes |
| fully_preserved (drop the changes) | `fully_preserved`, nothing changed; the warning lists what was dropped |
| fully_preserved + changes (experimental) | `fully_preserved`, "except its outfit, which changes as described" |

`where_in_ref` says where they are in the picture when it shows several people ("the woman on the left of <Picture 1>");
`position` is where they are in the new video. With `attribute_transfer` or `weak_reference` the words lead, and every
look field is written. Words in your beats that name a kept part ("brushes her blonde hair" while the hair is kept) are
flagged: change it with the field instead.

### H3 Reference (chain them; numbered the way ComfyUI's H3 reference node numbers its sockets)

`role`: a picture (subject definition, style reference, reference sheet), a video (structure reference, editing source,
continuation source) or an audio file (reference, weak_reference, fully_copy, partially_copy). A video's `soundtrack`
takes the next audio number; an audio file can be the `voice_of` a subject, or a `layer` (ambience, music score).

## Beats

One line per beat, written in this order.

```
S1 opens the door slowly
while S2 watches from the doorway
as camera: push in, slow, small
sound: a kettle starts to whistle
. S1 ?
then | S1,S2 | sit | at the table | slowly | | starts
```

- A line can start with a joiner: `then` (the default), `while`, `as`, `until`, `and`, or `.` for a new sentence.
- `S1`–`S3` are the subjects, also inside your words ("S1 hands S2 a cup"); the first mention is in full, later ones
  short. The same subject twice in a row with `then` is not named again ("walks forward, then sits down").
- `camera:` takes an official move with speed and amount; it replaces the camera-move field.
- `sound:` is a sentence of its own.
- `?` lets the web pick a fitting action ("S1 ?").
- The exact form `joiner | who | verb | object | manner | target | phase` sets each part; `phase` is starts, keeps,
  stops or finishes ("starts to open", "keeps running"). A target without a preposition gets "toward".
- Empty: S1 does the action field.

## How the web works

Each option in [web/graph.json](web/graph.json) has `tags` (what it is), `likes` (traits that make it fit better) and
`clash` (traits it cannot stand). Your picks and your own words put traits in the scene; each `(auto)` field, in the
order of the file, takes the options that do not clash, scores them (a liked trait in the scene is a point, a shared tag
half a point) and the seed picks one, leaning hard toward the best fits. Its traits join the scene before the next field.
To add options, edit `web/graph.json`: the tests check it is sound.

## Tests

```bash
pip install pytest
python -m pytest
```

They run without ComfyUI. `tests/test_picks_browser.py` also needs `pip install playwright` and Chromium (skipped without). `tests/test_write.py` pins the same text as the earlier builder (`legacy-v1`) for the same
scene; `tests/test_js_parity.py` checks the live ranking in the browser against Python (needs Node.js).

## What is next

Not in this version, to be worked out first: the image modes (`i2va`, `fl2va`, `l2va`), several shots, and spoken
lines. The earlier builder has all three, at `legacy-v1`.
