# ComfyUI H3 Prompt Builder

ComfyUI custom nodes that build prompts for **MiniMax H3**, so you pick values instead of typing the model's strict prompt format by hand. A seed-based random mode lets one node produce a different prompt each time you queue it.

There are two nodes:

- **MiniMax H3 Prompt Builder**: a small node with a summary and an **Edit prompt…** button. Edit opens the full builder over the canvas (tabs, shot timeline, coloured preview, checker, presets). **Save to node** stores everything in the node, so it travels with the workflow. Start here.
- **MiniMax H3 Prompt Builder (classic dropdowns)**: every setting as its own dropdown (about 100 of them). Use it when you want to wire individual settings from other nodes.

Both produce exactly the same prompt for the same settings.

> Unofficial. Not affiliated with MiniMax. The format follows MiniMax's published prompt-writing guides as closely as I could confirm; see [What isn't confirmed](#what-isnt-confirmed).

## What it does

- **All five modes.** `t2va`, `i2va`, `fl2va` and `l2va` produce the alignment line (where the mode has one) plus `integrated_multimodal_description`, `overall_soundscape` and `non_diegetic_music`. `ref2va` (full reference) produces the six-section format: `subject_definitions`, `summary`, `retention_analysis`, `detailed_description`, `overall_soundscape`, `non_diegetic_music`.
- **Composable subjects.** Up to 3 subjects, each built from identity, appearance, attire, state and prop, plus an optional position (on the left, in the background, …) and voice. Options are grouped by type (human, animal, creature/robot, object/vehicle, crowd). A subject is described in full the first time it appears and referred to briefly after that. See [Several people in one clip](#several-people-in-one-clip).
- **Shots.** Up to 3 shots in the classic node and up to 5 in the editor (`editor_max_shots` in `prompt_options.json`), each with framing, camera motion (official motion vocabulary, with amplitude and speed), place and conditions (setting, time of day, weather, atmosphere, lighting), per-subject actions, dialogue and free text.
- **References.** Up to 9 pictures (roles: frame anchor, subject definition, style reference, multi-panel reference sheet), 3 videos (each with an optional soundtrack) and 3 audio files, the most ComfyUI's reference node accepts, with retention markers such as `fully_preserved` and `fully_copy`. They are numbered the way ComfyUI's **MiniMax H3 Reference to Video** node numbers them, and the editor shows which socket each one plugs into.
- **Prompt checker.** Catches the mistakes ComfyUI's H3 guide warns about (details below). It can warn, stop the run, or stay off. Cut times that are out of order or past the clip length (classic node, and editor nodes saved before the redesign) and a soundscape over 4 sentences always stop the run. A node saved by the new editor keeps each cut as a share of the clip, so its cut times are always in order and inside the clip, whatever the length is.
- **Size, length and embeddings.** Aspect presets in multiples of 32, a custom size that snaps to 32, a custom length that rounds up to 17k+5 frames the same way ComfyUI does, an optional `length` socket for your own duration maths, and a dropdown of the style embeddings in `models/embeddings/`.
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

**Camera and cut chips** (Clip tab). Three rows of chips set many fields in one click:
- **Camera mount** writes a camera move into every shot, in the same camera sentences as the dropdowns and with H3's own motion words: Tripod "The camera holds a static shot.", Dolly "The camera slowly pushes in by a small amount.", Handheld "The camera shakes slightly.", Steadicam "The camera slowly tracks the subject.", Crane "The camera slowly pedestals up.", Drone "The camera slowly moves in an arc around the subject by a large amount." Click the chip again to turn it off.
- **Coverage** sets the framing of each shot in use: wide to close (wide establishing shot, medium shot, close-up, spread over the shots), stay wide, stay close, over the shoulder (a medium shot first, then over-the-shoulder shots), low and high (low-angle and high-angle shots in turn). In a picture mode shot 1 stays "(as in the picture)". If a framing is missing from your `prompt_options.json`, that shot is left as it is and the card says so.
- **Tempo** sets how many shots there are and where they cut: single take, calm (2 shots), dynamic (3), chaotic (5). Moving a cut, or adding or removing a shot, switches it to Custom.

The result is the same whatever order you click them in. A framing or camera move you pick yourself on a shot's own card is kept (it shows a small dot, and the card says "set by hand"); **Reset** on the card hands those fields back to the chips. The same goes for the mode switch: it only fills in look, framing and place you have not set yourself, so a value you picked, or one that came with a saved node, stays even when it equals the default. The node itself only ever sees the resulting values.

**Embeddings.** The embedding box suggests the files in `ComfyUI/models/embeddings/`.

**Options.** The editor loads `prompt_options.json` from the server each time it opens, so edits to that file show up the next time you click Edit. If a saved setting is no longer in the file, the editor keeps it, marks it "(not in config)" and warns you. Inside ComfyUI the Config tab shows that file read-only: the node reads `prompt_options.json` from its own folder when the prompt is queued, so a config typed into the editor would change the preview and not the queued prompt. Edit the file and reopen the editor. The stand-alone page still lets you edit the config and try it out.

If the editor ever fails to load (for example after a ComfyUI update), the node still runs from its saved settings. You'll see a plain `builder_state` text box instead of the summary; please open an issue with the browser console errors.

## Using it with ComfyUI's H3 nodes

Pick the H3 node by mode:

| Builder mode | ComfyUI node | Pictures go to |
|---|---|---|
| `t2va` (text only) | **MiniMax H3 Image to Video** | nothing |
| `i2va` (first frame) | **MiniMax H3 Image to Video** | `first_frame` = `<Picture 1>` |
| `fl2va` (first + last) | **MiniMax H3 Image to Video** | `first_frame` = `<Picture 1>`, `last_frame` = `<Picture 2>` |
| `l2va` (last frame) | **MiniMax H3 Image to Video** | `last_frame` = `<Picture 1>` |
| `ref2va` (full reference) | **MiniMax H3 Reference to Video** | `ref_image_0` … `ref_image_8` |

Wire the builder's `prompt` into the H3 node's `prompt` and `length_frames` into its `length`. Its `width` and `height` can feed the H3 node too, or keep your own resolution node; the prompt text doesn't depend on the size.

**Image modes on the References tab.** In `i2va`, `fl2va` and `l2va` the tab shows only the mode's frame pictures (`first_frame`, `last_frame`), each with the subjects tied to it that appear in a shot; set a subject's source on the Cast & stage tab to tie them to a picture. The counts, videos, audio and task type appear in full reference only, and settings made there are kept while they are out of sight.

**Full reference sockets.** On the editor's References tab, set how many pictures, videos and audio files you plug in. Each card shows its socket:

| In the prompt | Socket on MiniMax H3 Reference to Video | Plug in |
|---|---|---|
| `<Picture n>` | `ref_image_{n-1}` | **Load Image** |
| `<Video k>` | `ref_video_{k-1}` | **Load Video** → **Get Video Components** `images` |
| the soundtrack of `<Video k>` | `ref_video_audio_{k-1}` | the same **Get Video Components** `audio` |
| audio file 1, 2, … (its `<Audio>` number follows the rule below) | `ref_audio_0`, `ref_audio_1`, … | **Load Audio** |

All of these are built into ComfyUI; no extra nodes are needed. Reference videos should be 24 fps and 2–15 seconds long. ComfyUI uses only the first part of each reference video, as long as the clip itself, cut down to 17k+5 frames; the Videos card says how many seconds that is.

**How the node numbers things.** It counts what is actually connected, in socket order. Pictures are `<Picture 1>`, `<Picture 2>`, … in the order of the connected `ref_image_` sockets. Audio is numbered across both kinds: each used video's soundtrack comes first (in video order), then the standalone audio files continue the count. So with one video whose soundtrack you use and one audio file, the soundtrack is `<Audio 1>` and the file is `<Audio 2>`. The editor shows these numbers live.

Two things shift the numbers:
- **Gaps.** If `ref_image_1` is empty but `ref_image_2` is connected, the picture in `ref_image_2` becomes `<Picture 2>`. Fill the sockets from 0 up with no gaps. The checker warns when the editor's slots have a gap.
- **Bypassed loaders.** A bypassed (purple) Load Image sends nothing, so its socket counts as empty and the pictures after it move up a number. The builder can't see this, so bypass from the end, or lower the count in the editor to match.

If a video's soundtrack is set to "(none)" in the editor, leave its `ref_video_audio_` socket empty, or the node will number that soundtrack anyway.

**The `length` socket.** Connect an INT (for example a math node that turns seconds into frames) to the builder's `length` input. It then wins over the editor's length: the builder rounds it up to the next 17k+5 frames (minimum 5) like ComfyUI, uses it for shot timing and the summary, passes it out of `length_frames`, and says so on the node face, in the editor and in `warnings`. A node saved by the new editor keeps each shot cut as a share of the clip, so the cut times move with the connected length (a cut in the middle of a 5-second clip is at 10 seconds of a 20-second one). A node saved before the redesign keeps its cut times in seconds, so if the connected length differs from the editor's, `warnings` names both. H3 was trained on roughly 124–362 frames, so longer clips get a note.

**The `seconds`, `width` and `height` sockets** (compact node only). Connect a FLOAT to `seconds` and the builder turns it into frames itself: 24 frames per second, rounded up to 17k+5 (5 s is 124 frames, 10 s is 243). `length` wins when both are connected, and a value that isn't above 0 is ignored with a note. A connected `width` or `height` replaces that side of the editor's size, snapped to a multiple of 32. A value no node should send (not a number, or infinite) is ignored with a note, and one above what ComfyUI takes is cut down with a note: `seconds` to 3592 frames (the longest 17k+5 length within the H3 nodes' 3600), a side to 16384. The node face and `warnings` say where the length and size come from. These sockets come after `length`, so a workflow saved earlier keeps its links.

**The Wiring card** (compact node, Clip tab, inside ComfyUI only). It lists this node's outputs next to the MiniMax H3 node's inputs and says what doesn't fit: the prompt not connected, the H3 node taking its length or size from somewhere else, a seconds value plugged into a frames input, the wrong H3 node for the mode, a bypassed or muted picture loader, a different number of pictures than the References tab describes, and `ref_image_size` left on "match" at a draft size (ComfyUI then shrinks every reference picture to the clip's pixel count). Where a free input is all that is missing, a button connects it: prompt, `length_frames` to `length`, width and height, `ref_image_size`. Nothing in the workflow changes unless you click one of these buttons. A fix never replaces a link you made, makes all of its links or none, changes the workflow at once (it is not part of Save), and is one Ctrl+Z in ComfyUI after the editor is closed.

**Sizes in the editor.** Once a node is saved by the current editor, its size is a shape (16:9, 9:16, 1:1, 4:3, 3:4, 21:9 or custom), at the native size or at a smaller draft size (about 0.3 or 0.4 megapixels) for quick tests. The square is 768×768. A node that used the earlier 1024×1024 square opens as a custom 1024×1024, with a note that it is above H3's pixel budget (1344×768) and a "Use 768×768" button; nothing changes until you press it. The classic node keeps its `aspect` dropdown as it was.

**The `ref_image_size` output** (compact node only). Wire it into MiniMax H3 Reference to Video's `ref_image_size` to set that from the editor's Video size card in Full reference mode: `match` scales each reference picture down to the video's pixel area, `max` keeps up to 2048 px on the short edge. A node saved with the earlier wording gives `match`.

**Example workflow.** `examples/ref2va_builder.json` is a full-reference graph with the builder wired in, the official model files, a Load Image for `<Picture 1>`, and bypassed Load Video / Get Video Components / Load Audio nodes for when you have a video or audio reference (select them and press Ctrl+B to turn them on). The builder's `seed` is set to `fixed` so ComfyUI can reuse the text encoding when the prompt hasn't changed; switch it to `increment` or `randomize` once you mark fields to vary. `python tools/check_workflow.py your_workflow.json` checks a workflow file for links whose two ends disagree and for widget lists of the wrong length.

## Several people in one clip

H3 has to know which person is which, so the builder ties each person to the picture, keeps their names steady, and says who an action is aimed at.

- **People already in the picture.** In image modes (`i2va`, `fl2va`, `l2va`), set a subject's **source** to Picture 1 (or Picture 2 in first + last) to say they are already in that frame. Subject 1 with no source counts as being in Picture 1, as before. The prompt then reads "the man shown in <Picture 1>" instead of describing a new man, which H3 might add as an extra person. A subject with no source is new to the scene.
- **Position.** Set a position for each person when two look alike: "the woman on the left of <Picture 1>" the first time, then "the woman on the left". In text-only mode it reads "…, on the left of the frame". In full reference it goes into the subject definition. The checker warns when two subjects have the same identity and position, since H3 can't tell them apart.
- **Who an action is aimed at.** Actions like "hands an object to the other subject" name their target. On each shot, every subject has a **toward** choice: leave it on (auto) and, with exactly one other person in the shot, that person is named ("hands an object to <Subject 2>"). With three people, pick who it's toward; otherwise the checker warns.
- **Dialogue.** Spoken lines follow MiniMax's format. In image and text modes: "The man with a deep, steady voice (S2) says: <d>[English] Thank you.</d>"; in full reference: "<Subject 2> (S2) says in a deep, steady voice, <d>[English] Thank you.</d>". The voice is added to a speaker's first line only. "S1,S2" writes both names and "say together". The checker warns when the speaker isn't in the shot or has no identity.
- **Full reference layout.** A node saved by the new editor writes full reference the way MiniMax's full-reference guide lays it out: each of the six labels on its own line with its content below, one definition per line (`<Subject 1> is the woman in <Picture 1>, in a long red wool coat.`; a picture a shot begins from, each video and each audio get a line too), one retention line per reference with where it is used (`<Subject 1> (appears in [Shot 1], [Shot 3]): fully_preserved - …`), the style in a sentence before `[Shot 1]`, and each shot on its own line. A person is described where they first appear (`<Subject 1>, the woman in a long red wool coat, on the left of the frame, smiling faintly, sits and watches.`) and is `<Subject 1>` after that. Someone who is in no shot is marked `(not in any shot)` and the checker says so. Nodes saved before keep their one-line sections.
- **Tip for full reference.** If two people in one photo look alike, crop each into its own picture (Picture 1, Picture 2) and make each the subject definition for one subject. That separates them better than a position alone.

### Saved characters

On the **Cast & stage** tab, **Save** in a person's header keeps that person under a name: who they are, look, wardrobe, expression, what they hold, age, build, hair, mood, colours, marks, voice and accent. It keeps nothing of the scene: no position, no source picture, no retention, no lines and nothing they do in a shot. **Characters** opens the library: click a character to apply it to the person being edited (one undo step; their place, source and lines stay), or rename and delete it (delete has an Undo in the library).

- **Where they are kept.** Inside ComfyUI: in your ComfyUI user data, in the one file `h3_prompt_builder_characters.json` (for the default user that is `ComfyUI/user/default/`), so they are there in every browser. If ComfyUI's user data cannot be reached, the library says "saved in this browser only" and uses the browser's storage until it can; nothing is lost in between. The stand-alone page always uses the browser's storage. The library is not part of the node or the workflow.
- **Export and Import.** **Export** downloads every character as `h3-characters.json`; do this if your ComfyUI machine is wiped between sessions. **Import** merges such a file: a character of the same name (letter case aside) is replaced by the file's, the rest are added, and one Undo takes the import back. An imported file is treated as data: only the known fields are read, as short text, at most 200 characters and 256 KB.
- **An applied character is held as saved.** Inside ComfyUI the "vary" marks on the fields it sets are taken off, so a run does not redraw them; on the stand-alone page those fields are locked, so Shuffle and Batch leave them alone. A value your `prompt_options.json` lacks is kept and flagged "(not in config)".
- **A file that cannot be read** (edited by hand, or cut short) does not stop the editor. The library says so, leaves the file as it is and offers a copy to download; the first change you then make sets the old content aside as `h3_prompt_builder_characters.unreadable.json` before writing.

## Outputs

| Output | Contents |
|---|---|
| `prompt` | The finished H3 prompt. Wire it into your text-encode / H3 prompt input. |
| `length_frames` | The clip length in frames at 24 fps: the editor's length, or the `length` input rounded up to 17k+5 when it's connected. |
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
- **A spoken line with no speaker** (the line is left out), or a speaker with no identity.
- **People H3 can't tell apart:** two subjects with the same identity and position (in full reference: from the same picture or video), "the other subject" with nobody or several people to point at, a "toward" target that is themselves, empty or not in the shot, and an image-mode source the mode doesn't have.
- **Reference mismatches** in full-reference mode, such as a shot anchored to a picture whose role isn't "frame anchor", a subject taken from an unused picture or video, or a gap in the sockets (see [the numbering rules](#using-it-with-comfyuis-h3-nodes)).
- **Notes** that never stop a run: fl2va with more than one shot, a full-reference description under 350 words, snapped sizes and lengths, a length from the `length` input, lengths over H3's trained range (~124–362 frames), a soundtrack set on an unused video, and a speaker who isn't in the shot (the voice may be off-screen).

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
python tools/check_workflow.py examples/ref2va_builder.json   # the example workflow is sound
```

The browser tests serve the repo over a local web server and use a stand-in for ComfyUI laid out the way frontend 1.59.15 (ComfyUI v0.47.0) serves extensions. The Python tests check:
- the envelope for each mode and the six ref2va sections
- the full-reference layout of the new wording: one definition and one retention line per label, shot notes, the style opening, labels described at first appearance (and that the four other modes did not change with it)
- the cut-time and soundscape errors
- that random mode is repeatable, varied, type-aware, follows weights and respects fixed fields
- that step-through covers every combination exactly once and wraps around
- each checker rule, and that strict mode stops while off stays silent
- the size and length snapping maths, and the `length` socket
- the `seconds`, `width` and `height` sockets, the editor's size table, the pixel-budget note and the `ref_image_size` output
- that a workflow saved before those sockets existed keeps every builder link on the same slot
- reference numbering: soundtracks before standalone audio, gaps, unused sources
- several people: picture ties, positions, targets, the dialogue format for each mode, and their warnings
- the example workflow: links agree at both ends, widget counts, and the wiring described above
- where the embedding goes

## What isn't confirmed

These parts are my best reading of the sources, not quotes from MiniMax:

- The `fl2va` and `l2va` alignment lines are paraphrased from the guide's description. Paste the official wording into `headers` in `prompt_options.json`. The `i2va` line is verbatim.
- The cut-time format `At 00:03.000` comes from ComfyUI's H3 guide, not the base guide.
- Camera sentences such as "The camera slowly pushes in" use the official motion vocabulary in my own phrasing.
- In ref2va, the one-line explanation after each retention marker is my wording, except the `fully_copy` audio line. The reference-sheet wording and the video and soundtrack lines are my choices, as are the roles a newly added reference slot starts with (subject definition, structure reference, reference).
- In the new full-reference layout, these are my choices rather than the guide's words: the definition lines of a continuation source, a structure reference and the four audio roles; `partially_preserved` for an editing or continuation source (the guide shows only `weak_reference` for a video's cut and pacing structure); a style picture as a `<Subject N>` with the note `(visual style)`; and giving someone described in words a definition but no retention line.
- Full-reference generation prompts are usually 350–500 words in `detailed_description`. The sample options alone come out much shorter, so use the extra-text inputs or richer options.
- The aspect presets other than 16:9 (1344×768, the documented native size) are my picks at a similar pixel count. So are the editor's draft sizes (about 0.4 and 0.3 megapixels) and treating 1344×768 pixels as the budget a size should stay within.
- Not yet tried in a real ComfyUI: the `ref_image_size` output is typed `COMBO`, which should connect to the reference node's `ref_image_size`; and a workflow saved before the `seconds`, `width` and `height` sockets existed should keep its links (the sockets are appended, and a test checks the slot numbers of the earlier example).
- Which camera move goes with which mount chip, which framings a coverage chip uses, and the shot counts and cut positions of the tempo chips are my choices. They only use the existing camera sentences and framing options.
- Not yet tried in a real ComfyUI: the saved-character library's use of `api.getUserData` and `api.storeUserData`. They were read in the frontend and server sources (December 2026) and are played by the test stand-in; if they fail, the library falls back to the browser's storage and says so.
- Where the embedding goes (first thing in Shot 1, as `embedding:name`) is my choice; the guide only says to use the `embedding:` syntax.
- The position wording ("on the left of <Picture 1>", "on the left of the frame") and the voice list are my choices. The guides show positions only in examples, not as a rule.
- The sample options in `prompt_options.json` are placeholders. Replace them with your own.

## Sources

- MiniMax H3 base prompt guide: [`skills/h3-prompt-writing/references/base-en.txt`](https://github.com/MiniMax-AI/MiniMax-H3/blob/main/skills/h3-prompt-writing/references/base-en.txt)
- MiniMax H3 full-reference guide: [`skills/h3-prompt-writing/references/ref-en.txt`](https://github.com/MiniMax-AI/MiniMax-H3/blob/main/skills/h3-prompt-writing/references/ref-en.txt)
- ComfyUI's H3 prompt guide: <https://docs.comfy.org/tutorials/video/minimax/minimax-h3-prompt-guide>
