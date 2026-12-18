# visual-word-magic

MiniMax H3 prompts for ComfyUI from a few linked picks. Pick a place, a time, a light: the other lists re-rank to what
fits, hide what clashes, and anything you leave on `(auto)` fills itself, the same way every time for the same seed.
No AI call, no key: it is a small web of options and offline rules. Every field also takes your own words, and every
part of the prompt can be added to or replaced.

> Unofficial. Not affiliated with MiniMax. The layouts follow MiniMax's published H3 guides; what is confirmed and what
> is my own choice is listed in [docs/H3_FACTS.md](docs/H3_FACTS.md).

Modes: **t2va** (text to video with audio) and **ref2va** (full reference), in one shot or several. A new H3 Prompt node
starts as a **showcase of Subject 1**: a five-shot highlight reel of whoever Picture 1 shows, kept as the picture shows them.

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

- **H3 Subject S1** is kept whole from Picture 1 (`fully_preserved`): every look part reads *kept*, so the clip shows
  the details the picture shows.
- **H3 Prompt** writes the showcase: five shots of S1 (a turn in full view, a close-up, the finest details, a low angle,
  a walk toward the camera) in a scene the web picks around them. 🎲 New take picks another scene.
- The prompt shows live on the H3 Prompt node's card. The prompt, length, width and height feed ComfyUI's **MiniMax H3
  Reference to Video** node, wired to sampling, decode and **Save Video** like the H3 template. Nothing to set by hand.
- A **LoRA loader** sits in the model path, bypassed (purple). Pick your file, select it and press Ctrl+B.

[examples/visual-word-magic_ref2va.app.json](examples/visual-word-magic_ref2va.app.json) is the same workflow saved as a
**ComfyUI app**: App mode hides the graph and shows Picture 1, the Prompt card, seconds, aspect ratio and megapixels,
with the saved video as the result. App mode is marked experimental in ComfyUI 0.47.

## The H3 Prompt node: a card, and the app behind it

The node keeps five ordinary widgets: `mode`, `seconds`, `aspect_ratio`, `megapixels` and `seed`. Under them is a card:

- the size, the length and the shots (`864×480 · 10.1 s · 243 f · 5 shots`), who is in it and where;
- the prompt as it will run, updated as you edit, before you run, with your Subject and Reference nodes included;
- **✎ Edit prompt**, **🎲 New take** (the next seed), **Copy**, and the warning count (click it to read them).

**✎ Edit prompt** opens the app over ComfyUI, full-window. The editor is on the left and the result on the right
(Prompt / Why / ⚠, Copy), live. Esc or **Done** goes back to the graph. Everything it shows is a value of the node, so
a saved workflow, the API and a run see the same thing.

- **Top bar**: text → video or reference → video, 🎲 New take, the seed, 🔒 Keep take (lock everything you see),
  ✦ Free all, and the fill dial.
- **Clip**: seconds (1 to 15), the ratio, megapixels (0.1 to 1.0), each with what it comes to (`10 s → 243 frames`,
  `0.4 MP → 864×480`).
- **Cast**: a card per H3 Subject node of the chain, the same card as on the node (below). **+ Add S2** and
  **+ Add a reference** add the nodes and wire them; **✕ remove** deletes one. With no Subject node, reference → video
  takes S1 to be whoever Picture 1 shows.
- **Scene**: the 13 fields as chips. The dashed chip is what the web picked; the best fits follow (●●●). Click a chip
  to lock it, click a locked chip to free it. **search · your own words** opens the full list, with clashes greyed and
  the reason; press Enter on your own words to lock the field to them. The icon cycles ✦ auto → 🔒 locked → ⦸ off. Under
  each row is why the web picked it, or why it is not written ("Shot 1 sets its own framing").
- **Shots and beats**: a card per shot with its framing, camera move, pace, amount, how it begins (cut, fade...) and
  when; under it, what happens in the shot, one beat a line. **+ Add a shot**, ↑ ↓ ⧉ 🗑, **★ Showcase reel** (the
  default reel again) and **Edit as text** (the beats as the node keeps them).
- **More**: the first shot's camera pace and amount, `+section:` lines, weights and ban.

The seed stays put after a run, so the preview is always the take that runs. The card and the app need ComfyUI's
frontend; in the API every field is still an ordinary input.

## The card on the H3 Subject node

The Subject node's 17 inputs fold into a card (the app's Cast shows the same card):

- **S1** (its number in the chain, as beats call it), **who** (click: the web's list, or type your own words and press
  Enter; `who? the web picks` leaves it to the H3 Prompt node, and someone kept from a picture is whoever it shows), a
  short name, and where they stand.
- **Reference**: the picture or video that shows them, and how firmly it is kept. `in it` (where they are in the
  reference) shows once a source is set; `on change` shows only when it matters: `fully_preserved` with a change.
- **Look**: eight parts. With a reference leading, an empty part reads *kept* and a part you write is a change (framed
  in amber); ✕ keeps it again. Without one, the parts describe them in words.
- **Written as**: the line the prompt will write for them (ref2va and t2va), the retention line and its marker, and any
  note, live as you type.

## The three nodes

```
[H3 Subject] -> [H3 Subject] --subjects--> [H3 Prompt] --prompt, length, width, height--> (H3 node)
[H3 Reference] -> [H3 Reference] --refs--/        \--why, warnings
```

### H3 Prompt

| Input | What it does |
|---|---|
| `mode` | `ref2va` (the default) or `t2va` |
| `seconds` | 1 to 15, in halves. H3 lengths are 17k+5 frames at 24 fps, so 5 s is 124 frames, 10 s is 243 (10.1 s), 15 s is 362; the frames are on the `length` output |
| `aspect_ratio`, `megapixels` | the size, with the ratios and the maths of ComfyUI's Resolution Selector (Multiple 32). Megapixels run 0.1 to 1.0 in tenths: 0.4 is a quick draft (864×480 at 16:9), 1.0 is the native 1344×768. Out on `width` and `height` |
| `seed` | picks the `(auto)` fields; the same seed and picks give the same prompt. Stays fixed after a run |
| `fill` | `full`: fill every `(auto)` field · `light`: only fields something you picked links to · `none`: only what you set |
| a list per field | place, time, weather, light, mood, style, framing, lens, camera move, subject, action, ambience, music. `(auto)` lets the web fill it, `(off)` writes nothing, an option locks it |
| `<field>_text` | your own words: lock the field to them. They still join the web: "a flooded tunnel" counts as wet, dark, inside |
| `move_speed`, `move_amount` | slow / fast, small / large for the first shot's camera move |
| `beats` | what happens, in order, and the shots (below). A new node has the showcase reel here |
| `sections` | `+soundscape: A door creaks.` adds to a section; `=music: A lone cello.` replaces it. Names: description, soundscape, music, and in ref2va definitions, summary, retention |
| `weights` | `neon=3, fog=0.5`: options containing the word are picked more or less often; `=0` never |
| `ban` | `rain, crowd`: options containing these are never picked |

Outputs: `prompt`; `why` (every field, what it came from, and what was hidden and why); `warnings`; `length`, `width`,
`height`.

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
| write changes (partial) | `partially_preserved`, and the retention line names what changes |
| drop changes (full) | `fully_preserved`, nothing changed; the warning lists what was dropped |
| changes + full (experimental) | `fully_preserved`, "except its outfit, which changes as described" |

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

### Shots

A line starting with `cut` begins a new shot. `shot:` on the first line sets the first shot's own framing and camera.

```
shot: full shot of S1, arc shot, slow
S1 turns slowly toward the camera
cut: close-up of S1, push in, slow, small
S1 looks into the lens
cut 6.5: wide shot, fade
cut: ?
```

- After the colon, with commas between: a **framing** ("close-up of S1", or your own words), an official **camera
  move** with its pace (`slow`, `fast`) and amount (`small`, `large`), and `fade`, `cross-dissolve` or `wipe` instead of
  a plain cut. Any other words are written after the framing ("cut: wide shot, on the roof").
- `cut 6.5:` puts the cut at 6.5 seconds. Without a time the cuts share the clip evenly. Times that do not rise, or
  that pass the end, are noted and spread evenly; so is a shot under a second.
- `?` lets the web pick what is missing: `cut: ?` (or `cut` alone) picks a framing and a move that fit the scene, never
  the same as the shot before; `cut: close-up of S1, ?` picks only the move.
- It is written as the guides write cuts: `[Shot 2] At 00:02.000, the camera cuts to a close-up of <Subject 1>.`, each
  shot on its own line in reference → video, and the summary says "across 5 shots". A subject's retention line lists
  the shots they are in.
- The first shot's framing and camera move replace the Scene's framing and camera-move fields, which then are not
  written (the app says so on their rows).

### The showcase reel (the default)

A new H3 Prompt node is set to reference → video, 10 seconds, with these beats: five shots of S1, each a different view.
With no Subject node chained, S1 is "the main subject in <Picture 1>", `fully_preserved`, so the words say where to
look and the picture says what is there. Lock the **subject** field to name them ("robot"), or chain a Subject node to
place them or change a part of their look. In text → video the same reel is of whoever the Scene picks.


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

They run without ComfyUI. `tests/browser/test_panel_real.py` runs the card and the app inside the real ComfyUI frontend, served by a
stand-in for ComfyUI's server with no models (`pip install playwright aiohttp comfyui-frontend-package==1.59.15`;
skipped without them). `tests/test_write.py` pins the same text as the earlier builder (`legacy-v1`) for the same scene;
`tests/test_js_parity.py` checks the browser's ranking against Python (needs Node.js).

## What is next

Not in this version, to be worked out first: the image modes (`i2va`, `fl2va`, `l2va`) and spoken lines. The earlier
builder has both, at `legacy-v1`.
