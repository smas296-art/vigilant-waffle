# visual-word-magic

MiniMax H3 prompts for ComfyUI from a few linked picks. Pick a place, a time, a light: the other lists re-rank to what
fits, hide what clashes, and anything you leave on `(auto)` fills itself, the same way every time for the same seed.
No AI call, no key: it is a small web of options and offline rules. Every field also takes your own words, and every
part of the prompt can be added to or replaced.

> Unofficial. Not affiliated with MiniMax. The layouts follow MiniMax's published H3 guides; what is confirmed and what
> is my own choice is listed in [docs/H3_FACTS.md](docs/H3_FACTS.md).

Modes: **t2va** (text to video with audio) and **ref2va** (full reference), in one shot or several. A new H3 Prompt node
starts as a **trailer for Subject 1**: a reel of whoever or whatever Picture 1 shows, kept as the picture shows it,
planned for the clip's length and for what the subject is (a person, an animal, a vehicle, an object, a place).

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
  the details the picture shows. If the picture shows an unusual build or posture, set **hold** (below).
- **H3 Prompt** plans a ten-second trailer. A character starts in profile, reacts to a cue, breaks into a run,
  changes direction and holds the camera's gaze. **New take** changes the scene, camera choices and sound motif.
  The prompt builder does not inspect pixels: it assumes a person unless the name or kind says otherwise.
- The reel and the prompt show live on the H3 Prompt node's card. The prompt, length, width and height feed ComfyUI's
  **MiniMax H3 Reference to Video** node, wired to sampling, decode and **Save Video** like the H3 template. Nothing to
  set by hand.
- A **LoRA loader** sits in the model path, bypassed (purple). Pick your file, select it and press Ctrl+B.

[examples/visual-word-magic_ref2va.app.json](examples/visual-word-magic_ref2va.app.json) is the same workflow saved as a
**ComfyUI app**: App mode hides the graph and shows Picture 1, the Prompt card, seconds, aspect ratio and megapixels,
with the saved video as the result. App mode is marked experimental in ComfyUI 0.47.

## The H3 Prompt node: a card, and the app behind it

The node keeps five ordinary widgets: `mode`, `seconds`, `aspect_ratio`, `megapixels` and `seed`. Under them is a card:

- **Edit**, **New take** (the next seed), copy, and the checker's result (click a note count to read the notes);
- the reel as a strip of frames, one a shot, each drawn as its framing shows the subject, with its camera move;
- who is in it and where, the size and the length (`864 × 480 · 10.1 s · 243 frames`);
- the prompt as it will run, updated as you edit, before you run, with your Subject and Reference nodes included.

**Edit** opens H3 Megastudio in **Director**. Select a frame and adjust **Shot** controls. Open **Setup** for
clip, cast and scene settings or **Script** for the live prompt, Why and notes. **Play reel** and the scrubber
preview cut timing without queuing a render. With a connected reference, Director animates approximate crops of
that single still, anchored near the upper centre. It does not infer poses, new angles, sound or subject movement.
**View reference** shows the uncropped source. Without a picture the monitor shows a framing illustration. Esc or **Done** goes back to the graph.
**Undo** and **Redo** step through the last 50 prompt edits while Studio is open. They do not change connected nodes
or wires. Applied settings are ordinary node values: saved workflows and API runs need no new inputs.

**Advanced** shows the full workspace; **Simple** pares it back. Drag panel dividers to resize them, or focus one and use the arrow keys. Double-click to reset. Select a shot to see a moving schematic, not a generated video. Pause or expand it for a closer look. Drag a frame onto another to reorder shots; like Earlier/Later, this resets cut times.

The illustrated storyboard shows framing and camera movement, not the generated scenery. With a connected image,
**View reference** switches the monitor to the source. **View storyboard** returns to the camera guide.

In the Scene inspector each setting has its own row. Locked choices are teal. Click a value to change it:
the list opens with the best fits first (●●●) and why they
fit, the clashes greyed with the reason, and a search box that also takes your own words (type, Enter). The field opens with the current wording selected and the full list below it. Press End to append,
click **Edit wording** to continue typing or type over the selection to replace. Esc cancels. Drag over a prompt passage to copy it; a click still selects its shot.

- **Top bar**: text to video or reference to video; the take (its number, the one before, **New take**); **Keep take**
  locks the scene and writes the reel down, so the next take changes nothing; **Free all** hands the scene back.
- **Clip**: seconds (1 to 15), megapixels (0.1 to 1.0) and the ratio, with what they come to
  (`864 × 480 · 243 frames · 10.1 s`).
- **Cast**: a sentence per subject: *S1 is the main subject in Picture 1, a person, kept whole.* Who they are, the
  picture that shows them, **what kind of thing S1 is** and how firmly the reference is kept are phrases you click.
  **Hold its build / posture** tells H3 to keep an unusual body or pose exactly as the picture shows it, with a box for
  what the picture shows in your words. **Change the look** opens the Subject card (below). **Subject 2** and
  **Reference** add the nodes and wire them; **Remove** deletes one. With no Subject node, reference to video takes S1
  to be whoever Picture 1 shows; the first thing you set gives S1 its node.
- **Scene**: the style; the place, time, weather, light and mood; the lens; the sound and the music. Each list has
  **Let the web pick**, **Leave out** and **Another** (lock the next best fit). A field the reel or your beats already
  settle (framing, camera move, action) is not asked.
- **Reel**: *A trailer at a steady pace: 5 shots, planned by the web.* The reel and the pace are phrases you click.
  Under it is the storyboard, one frame a shot in the clip's shape, and a ruler with each shot's share of the clip:
  click a frame to select the shot, drag a cut along the ruler to move it, **+** adds a shot.
- **Shot n**: the selected shot as a sentence (how it begins and when, its framing, its camera move, pace and amount)
  and what happens in it, one beat a line. Earlier, Later, Duplicate, Delete; **All shots as text** shows the beats as
  the node keeps them. Changing a shot of a planned reel makes the reel yours (it is written into `beats`), and a new
  take then leaves the shots alone; **Let the web plan again** clears them.
- **Sequence** layers cues across the reel, even when the shots already have text. Try *Storm approaching* for
  changing light, rain and thunder. It keeps your lines and timing. Undo removes the whole sequence in one step.
- **Action**, **Sound** and **Scene** add a line to the selected shot. With several subjects, choose S1, S2, etc.
  before adding an action. **Fill empty** adds an S1 action to every shot without beats, preserving comments and
  existing lines. These edits use the same beats as typing. Undo reverses the whole fill in one step.
- **More controls**: the fill dial, the camera pace and amount of a single shot, `+section:` lines, weights and ban.

The seed stays put after a run, so the preview is always the take that runs. The card and the app need ComfyUI's
frontend; in the API every field is still an ordinary input. They follow ComfyUI's light or dark theme.

### Direction presets

Click **Presets** beside Reel and **Play all** to compare four silent timing studies side by side.
The bars show relative shot lengths. Trailer keeps its even cuts. Suspense holds the opening before tightening;
Pursuit accelerates through a turn and holds the stop; Luxury Reveal moves from texture to a longer full view.
Each uses the current reference crop or a framing guide, not generated video. Applying a plan asks before
replacing manual beats. Undo restores the previous sequence. You can also choose these reels in the regular list.

### Take Lab

Select a storyboard frame, then open **Take Lab**. Try **Shuffle shot 2** with the second frame selected, for example.
It keeps the other shots and previews alternatives. Click **Mix** on the version you like, then **Apply mix** to
change that shot without taking a new scene. For a larger edit:

1. Select the shots and automatic scene fields to keep. Your own scene selections and connected nodes stay put.
2. **Subtle** varies moves. **Balanced** adds stock framing and automatic lighting or mood. **Experimental** adds
   speed, travel and a wider range of scene fields. **Compare four** numbers the alternatives within the session,
   keeping the seed. Limited choices can repeat. Amber marks new text. These are prompts, not renders; the
   comparison sends only preview requests and leaves the workflow untouched. Compare again for the next batch.
3. **Use take** applies the whole alternative, including its scene settings. Or click **Mix** on shots from different
   columns and **Apply mix**. A mix writes editable beats with the current timing. The last pick for each slot wins.
4. **Save** puts a candidate in **Favourites** for this Studio session. **Back** or Esc discards an unapplied mix.
   Comparison locks are local to this visit to Take Lab, not the card's **New take** button.

## The card on the H3 Subject node

The Subject node's inputs fold into a card (**Change the look** in the app shows the same card):

- **S1** (its number in the chain, as beats call it), **who** (click: the web's list, or type your own words and press
  Enter; left to the web, someone kept from a picture is whoever it shows), a short name, and where they stand.
- **Kept from**: the picture or video that shows them, and how firmly it is kept. `in it` (where they are in the
  reference) shows once a source is set; `on change` shows only when it matters: `fully_preserved` with a change;
  `hold` (build, posture or both) and what the picture shows show when the reference leads.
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
| `beats` | what happens, in order, and the shots (below). Empty on a new node: the reel is planned |
| `reel` | the clip planned for you while `beats` is empty: `trailer`, `suspense`, `pursuit`, `luxury reveal`, `showcase`, `reveal`, `in action`, `portrait`, `one take`, or `(off)` (below) |
| `subject_kind` | what Subject 1 is: person, animal, vehicle, object or place. `(auto)` reads it from the subject's words |
| `pace` | how fast a planned reel cuts: `calm`, `steady`, `brisk`. `(auto)` takes it from the scene |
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

For **ref2va**: `source` (Picture 1–9 or Video 1–3), `retention`, `on_change`, `where_in_ref`, `hold`, `hold_words`.
With no picture Reference node in the chain, a picture a subject names is taken to be a picture of them.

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

**Hold: an unusual build or posture.** H3 tends to pull a body toward ordinary proportions and an ordinary stance. With
a reference leading, `hold` says in `subject_definitions` that the build, the posture or both stay as shown, and the
retention line repeats it for every shot; the marker stays `fully_preserved`:

```
<Subject 1> is the main subject in <Picture 1>, with the exact build, proportions and posture shown there: very long
arms, a short torso, bent low.
```

The words after the colon are `hold_words`: what the picture shows, in your words. With the posture held, a planned
reel of a person or an animal stops naming postures ("stands at ease" becomes "keeps its own posture"), so the beats
do not pull against the picture. This wording is new and has not been run on H3 yet.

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
  written (the app says so under the scene).

### Planned reels (the default)

While `beats` is empty the web plans the clip. A new H3 Prompt node is set to reference to video, 10 seconds, reel
`trailer`. In reference mode, automatic style and ambience are left out for Trailer so the picture and shot cues
lead. You can still choose either explicitly. Saved Showcase reels keep their old direction. To try Trailer in an
existing workflow, choose **Trailer** with empty beats; save a copy before clearing manual shots.

What it plans from:

- **The reel.** `showcase`: Subject 1 from every side (the full view, a close-up, the details, a low angle, a last
  walk in). `reveal`: the details first, the whole last. `in action`: Subject 1 moving (in, at full pace, close, a
  turn, a stop). `portrait`: few, long, quiet shots that stay close. `one take`: a single unbroken shot that travels
  all the way around. `(off)`: one shot from the Scene's framing, camera move and action.
- **The seconds and the pace.** A showcase shot runs about two seconds at a `steady` pace: 3 shots at 5 seconds, 5 at
  10, 7 at 15. `calm` has fewer, longer shots and `brisk` more, shorter ones; on `(auto)` the scene decides (brisk when
  two or more things in it move, calm when everything in it is quiet).
- **What Subject 1 is.** A person stands, looks into the lens and walks in; an animal stands alert and trots; a
  vehicle sits parked and rolls forward; an object rests and the camera travels; a place stands and the camera moves
  in. A vehicle and a place stay outdoors. The kind is read from the subject's words ("red sports car", "lighthouse
  keeper"); when the words do not say, it is taken to be a person, and the app says so: click the kind to set it. In
  text to video, with the subject left to the web, the kind you set picks the subject (a vehicle, an object, a place),
  and the scene follows it.
- **The take.** Each shot has two or three camera moves that suit it; the seed and the scene choose among them, never
  the same move twice running. A new take is another scene and another cut of the same reel.

The plan is ordinary beats text. `why` lists it ("Shot 2: close, push in"), and **Keep take** or any change to a shot
writes it into `beats`, where it is yours. The lines the planner writes say where to look, never what is there, and
they add nothing to the scene: only your own beats do.

With no Subject node chained, S1 is "the main subject in <Picture 1>", `fully_preserved`, so the words say where to
look and the picture says what is there. Name them in the app ("robot"), or chain a Subject node to place them or
change a part of their look. In text to video the same reel is of whoever the web picks.

A workflow saved before planned reels keeps working: its untouched default beats are read as "no beats of your own",
and its other beats are yours as before.

## How the web works

Each option in [web/graph.json](web/graph.json) has `tags` (what it is), `likes` (traits that make it fit better) and
`clash` (traits it cannot stand). Your picks and your own words put traits in the scene; each `(auto)` field, in the
order of the file, takes the options that do not clash, scores them (a liked trait in the scene is a point, a shared tag
half a point) and the seed picks one, leaning hard toward the best fits. Its traits join the scene before the next field.
Before any field, three things join the scene: what kind of thing Subject 1 is, the reel, and a pace you set. The
lists in the app are ranked by the node itself, each against the scene without its own pick, so the browser shows
exactly what a run would choose from.
To add options, edit `web/graph.json`: the tests check it is sound.

## Tests

```bash
pip install pytest
python -m pytest
```

They run without ComfyUI. `tests/browser/test_panel_real.py` runs the card and the app inside the real ComfyUI frontend, served by a
stand-in for ComfyUI's server with no models (`pip install playwright aiohttp comfyui-frontend-package==1.59.15`;
skipped without them). `tests/test_write.py` pins the same text as the earlier builder (`legacy-v1`) for the same scene;
`tests/test_js_parity.py` checks that the app's shots write beats the node reads back the same, and that the storyboard
draws every framing the reels and the lists can produce (needs Node.js).

## What is next

Not in this version, to be worked out first: the image modes (`i2va`, `fl2va`, `l2va`) and spoken lines. The earlier
builder has both, at `legacy-v1`.
