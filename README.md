# ComfyUI H3 Prompt Builder

ComfyUI custom nodes that build prompts for **MiniMax H3**, so you pick values instead of typing the model's strict prompt format by hand. A seed-based random mode lets one node produce a different prompt each time you queue it.

**Editor navigation.** Choose an input mode at the top. Use the section buttons to move between clip settings, references, cast, shots, audio and config. In a wide window, the shot list shows the current cut times. Click a time to edit that shot. In the formatted prompt, click a field heading to open the corresponding section, or use its copy icon to copy that field. In a narrow window, switch between **Prompt** and **Editor** in the bottom bar. These navigation controls leave your prompt and saved node settings alone.

There are two nodes:

- **MiniMax H3 Prompt Builder**: a small node with a summary and an **Edit prompt…** button. Edit opens the full editor over the canvas (tabs, cut strip, coloured preview, checker, presets). **Save to node** stores everything in the node, so it travels with the workflow. Start here.
- **MiniMax H3 Prompt Builder (classic dropdowns)**: every setting as its own dropdown (about 100 of them). Use it when you want to wire individual settings from other nodes.

**The two nodes and the two wordings.** The classic node writes the earlier wording ("wording 1") and always will: its dropdowns, outputs and text do not change. The builder node writes the new wording ("wording 2") once it has been saved by the current editor: MiniMax's own layout and alignment lines, conversations, the cast's richer descriptions, the full-reference layout and the rest of this page. A builder node saved before the redesign keeps its exact text (wording 1) until you open it and press **Save to node**; the editor then shows the note "Saved with the earlier wording. Save to node switches this node to the new format; Cancel leaves it as it is." Saving turns the old cut times (seconds, placed for the node's own length) into shares of the clip at that length. With a `length` or `seconds` input that gives another length, the cuts therefore move on Save (a cut at 3.0 s of a node's own 124 frames lands at 11.6 s of a connected 481 frames), and the note says so, naming the first cut that moves. So the two nodes give the same prompt for the same settings only until a builder node is saved by the new editor. The new wording has grown twice since, and the [changelog](CHANGELOG.md) numbers the steps: wording 3 (a person's build is written first) and wording 4 (a reference leads the words). A builder node saved before one of them keeps its text until its next **Save to node**, and the editor says so when it matters.

> Unofficial. Not affiliated with MiniMax. The format follows MiniMax's published prompt-writing guides as closely as I could confirm; see [What isn't confirmed](#what-isnt-confirmed).

## What it does

- **All five modes.** `t2va`, `i2va`, `fl2va` and `l2va` produce the alignment line (where the mode has one, in MiniMax's own words) plus `integrated_multimodal_description`, `overall_soundscape` and `non_diegetic_music`, separated by blank lines. `ref2va` (full reference) produces the six sections in the layout of MiniMax's full-reference guide: `subject_definitions`, `summary`, `retention_analysis`, `detailed_description`, `overall_soundscape`, `non_diegetic_music`, each label on its own line.
- **A cast.** Up to 3 people (or animals, creatures, objects, crowds), each built from identity, look, wardrobe, expression, what they hold, age, build, hair, mood, colours, marks, voice and accent, with a position on a small stage, a relation ("old friends", "a couple") and a formation ("side by side"). Someone is described in full where they first appear and called by a short name after that; people who appear together get one group sentence. People can be saved as characters and used again in any clip.
- **Conversations.** Up to 4 spoken lines per shot, each with its speaker (or several speaking together), verb, language and an off-screen switch. Speaker numbers `(S1)`, `(S2)` follow who speaks first.
- **Shots.** Up to 3 in the classic node and up to 5 in the editor (`editor_max_shots` in `prompt_options.json`), each with framing, camera motion (official motion vocabulary, with amplitude and speed), place and conditions, what each person does (up to three actions in order) and toward whom, what has changed about them since an earlier shot, on-screen text, spoken lines and free text. A later shot begins with a hard cut, a cross-dissolve, a fade or a wipe. Any list on the Shots tab, and a person's look, wardrobe, expression and prop, also take your own words. Cuts are kept as a share of the clip, so they stay in order and inside the clip at any length.
- **Looks and chips.** Seven looks set style, lighting, atmosphere, music, ambience and camera in one click; camera mount, coverage and tempo chips set the camera moves, framings and cuts of every shot. What you set by hand is kept.
- **References.** Up to 9 pictures (roles: frame anchor, subject definition, style reference, multi-panel reference sheet), 3 videos (each with an optional soundtrack) and 3 audio files, the most ComfyUI's reference node accepts, with retention markers such as `fully_preserved` and `fully_copy`. They are numbered the way ComfyUI's **MiniMax H3 Reference to Video** node numbers them, and the editor shows which socket each one plugs into. The task types in the summary are worked out from what each reference is used for; an audio file can be a speaker's voice or a layer of the sound.
- **Connected to the H3 nodes.** `length`, `seconds`, `width` and `height` inputs, a `ref_image_size` output, and (inside ComfyUI) a source strip and a Wiring card that read the workflow around the node, preview with the real wired length and size, and offer one-click fixes.
- **Prompt checker.** Catches the mistakes MiniMax's and ComfyUI's H3 guides warn about (details below). It can warn, stop the run, or stay off.
- **Option packs.** The lists live in option packs under `options/`: the built-in options (`core`), a **general** pack of 832 everyday options for every list (ordinary places indoors and out, the usual times, weather, light, framings, camera moves, styles, people, clothes, actions, sounds, music and voices), on for every new node, a **library** of 925 niche extras (off unless you turn it on) with more places, times, weather, light, framings, styles, people, animals, creatures, vehicles, looks, clothes, actions, sounds, music, voices and cast details, and any pack of your own. A long list opens a search-as-you-type picker instead of a giant dropdown, and a pack's lists are only fetched when one is needed. See [Option packs](#option-packs).
- **Your own options.** Add a pack of your own, or edit `prompt_options.json` as before; press **R** in ComfyUI to refresh the dropdowns.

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

1. Add **MiniMax H3 Prompt Builder** and click **Edit prompt…** (or click the card on the node).
2. Pick a mode at the top, then set things up on the tabs. The preview on the right is exactly what the node will output.
3. Click **Save to node** (Ctrl/Cmd+S). **Cancel** or Esc closes without saving and asks first if you changed something.

The card on the node says what is set up in plain words (`Full reference · 5.17 s · 1 shot · 1 subject`, plus how many fields vary per run), with the warning count beside it. Under that it says where the length and the size come from (`length: this node · size: this node`, or the node that feeds the socket) and shows the start of the prompt in whole lines.

The editor has six tabs: **Clip**, **References**, **Cast & stage**, **Shots**, **Audio** and **Config**. The preview colours each person's mentions in their card's colour; **Formatted** and **Plain** switch how it is shown, and each section has its own Copy button.

### In an app (App Mode)

ComfyUI's App Mode hides the graph and shows a workflow as a short list of inputs with a Run button. The builder is one of those inputs, called **Prompt**: a card with the mode, the length, the start of the prompt under its section names, and an **Edit prompt** button. The button opens the editor over the app, in ComfyUI's light or dark theme, and full screen on a phone. **Save** puts the new prompt on the card, and Run queues it.

- **Try it.** Open `examples/ref2va_builder.app.json`. It is the example workflow saved as an app, with three inputs (Prompt, Picture 1 and Seed) and the saved video as its result.
- **Your own workflow.** Switch it to App Mode and click **Build app**. On step 1 (Inputs), tick the builder's card: it is added as **Prompt**, and ticking it does not open the editor. Tick what else the person running the app should set, such as the pictures and the seed. On step 2 (Outputs), pick the node that saves the video. Step 3 shows the app as it will look, and **Save as** saves it. The card is all the app needs from the builder: everything else is behind **Edit prompt**.

The app builder switches ComfyUI to Nodes 2.0. The card on the node works there as well.

### Subject intro and shot presets

A new editor opens with one person facing a fixed camera in a medium shot against a plain backdrop. It uses quiet room tone, no score and no random fields. Select a frame mode to let the picture provide the setting and framing. For Full reference, assign the picture and subject source as usual. Existing saved scenes retain their values.

Open **Shot presets** from Clip, or select **Shots** and a shot number. Use **Add shot** first to keep the original introduction and make a variation in a new shot.

| Preset | Framing and camera | Lead action |
|---|---|---|
| Subject intro | Medium, fixed | Faces camera |
| Portrait | Close-up, slow push in | Faces camera |
| Profile turn | Medium, fixed | Turns into profile |
| Walk forward | Medium, slow tracking | Walks forward |
| Wide reveal | Wide, slow pull back | Stands still |
| Look at partner | Over the shoulder, fixed | Looks toward the selected partner |

Choose the **Lead** from the subjects included in the shot. With two or more, **Partner** selects the target of **Look at partner**. The other subjects keep their own actions. Presets leave references, dialogue, cut times and setting intact. They replace framing, camera motion, speed, amplitude and the lead’s action and target for that shot. In ComfyUI they also clear variation on those fields. Undo reverses the whole edit.

The plain backdrop, generic person and introduction actions are manual choices with zero weight. They do not expand the existing random or step-through pools.

### Clip

**Jump to** stays above the scrolling controls. Use it to reach a picture, the current shot’s dialogue, cast details or a section of Clip. **Top of section** returns to the first controls. In ComfyUI the **Wiring** shortcut shows the number of warnings and jumps to the connections and fixes.

- **Video size.** A shape (16:9, 9:16, 1:1, 4:3, 3:4, 21:9 or custom), then **megapixels**: Native, 0.3, 0.4, or any number from 0.1 to 16 typed into the box. A number gives the size that ComfyUI's Resolution Selector gives for it with Multiple set to 32, so 0.4 is 864×480 at 16:9 (what ComfyUI's H3 templates open at) and 0.98 is 1344×768; the line under the row shows the size. Native is 1344×768 at 16:9 and 768×768 for the square. A size above 1344×768 pixels gets a note. In full reference the card also sets the H3 node's `ref_image_size` (**Match video** or **Max 2048 px**). In a narrow window, select the dimensions by the title for details.
- **Length.** Chips for 5, 10 and 15 seconds (inside a bracket marked "H3's trained range"), 20 seconds and Custom. A custom length rounds up to 17k+5 frames the same way ComfyUI does. Under it is the **cut strip**: a segment per shot; drag a marker to move where a shot starts, or press **Even spacing**.
- **Shots.** Set the count inside Length, directly above the cut strip. Drag markers to adjust timing.
- **Look.** Seven looks (Conversation, Warm drama, Documentary, Neon night, Thriller, Dreamy, Animated). A click sets shot 1's style, the lighting and atmosphere of every shot, the music, the ambience, "no score" for some, and the three camera chips below; in a picture mode it leaves the style, lighting and atmosphere to the picture. The style dropdown lives on this card. With **Shuffle stays within the look** on, the dice and the node's random runs draw only from the look's own values for those fields; a field the look leaves one value for is not drawn at all.
- **Camera and cut** chips:
  - **Camera mount** writes a camera move into every shot, in the same camera sentences as the dropdowns and with H3's own motion words: Tripod "The camera holds a static shot.", Dolly "The camera slowly pushes in by a small amount.", Handheld "The camera shakes slightly.", Steadicam "The camera slowly tracks the subject.", Crane "The camera slowly pedestals up.", Drone "The camera slowly moves in an arc around the subject by a large amount." Click the chip again to turn it off.
  - **Coverage** sets the framing of each shot in use: wide to close (wide establishing shot, medium shot, close-up, spread over the shots), stay wide, stay close, over the shoulder (a medium shot first, then over-the-shoulder shots), low and high (low-angle and high-angle shots in turn). In a picture mode shot 1 stays "(as in the picture)". If a framing is missing from your `prompt_options.json`, that shot is left as it is and the card says so.
  - **Tempo** sets how many shots there are and where they cut: single take, calm (2 shots), dynamic (3), chaotic (5). Moving a cut, or adding or removing a shot, switches it to Custom.
- **Style embedding.** Added as `embedding:name` at the start of Shot 1. Inside ComfyUI the box suggests the files in `ComfyUI/models/embeddings/`.
- **Source strip** (inside ComfyUI). Length, frame size and the reference-picture setting the clip will really use, and where each comes from: this node, or the title of the node wired into the socket. When a length comes from a node whose value is only known at run time, the strip says so and the preview uses this node's own length.
- **Wiring card** (inside ComfyUI). See [Using it with ComfyUI's H3 nodes](#using-it-with-comfyuis-h3-nodes).

The result is the same whatever order you click looks and chips in. A field you set yourself (a framing, a camera move, a style, a lighting) is kept: it shows a small dot and the card says "set by hand"; **Reset** on the Camera and cut card hands those fields back to the chips, and **Reset to look** on the Look card hands everything back to the look. The mode switch works the same way: entering a picture mode sets the style, framing, place, time of day, atmosphere and lighting you have not set yourself to "(as in the picture)", and leaving it sets them back. In a picture mode a look sets the music, ambience and camera chips but not the style, lighting or atmosphere, and the dice draw none of those six. The node itself only ever sees the resulting values.

### Cast & stage

- **Type filter.** The switch at the top limits choices to the subject’s type.
- **Cast strip.** A coloured card per person, with their type, identity, slot and, when they speak, the speaker number the prompt uses (`S1`). **Add** adds the next person; each card can be removed (nobody else moves; their lines wait for a new speaker).
- **The person editor** (one at a time, for the selected card). Chips for who they are, look, wardrobe, expression, what they hold, position, source and retention, filtered by type so a fox never gets a chef's uniform (switch this off at the bottom). **More details** holds age, build, hair, mood, colours, marks, voice and accent; these apply to people only. **Save**, **Characters** and **Clear** sit in the person's header; Clear resets everything about the person and their part in every shot (their spoken lines stay with that place in the cast and are left out until someone is picked).
- **Stage, relation and formation** (closed until you open it). Drag a person to the left, center, right, foreground or background (or click a place for the selected person; the arrow keys work too). In picture modes the stage shows the mode's first picture behind it: the Load Image node wired to the H3 node inside ComfyUI, or the image dropped on that picture's card on the References tab. **Relation** ("old friends", "strangers", "siblings", "coworkers", "rivals", "neighbours", "a couple", "a parent and child", "a teacher and student") and **Formation** ("side by side", "facing each other", "seated around a table", "walking together", "standing in a line") are written in the clip's first group sentence when its size fits (a relation that starts with "a" is for two; "facing each other" for two; "standing in a line" for three). A formation also places the people of that group who are described in words, unless you placed them yourself; people in an input picture are where the picture has them. Full reference names its subjects one by one and has no group sentence, so there neither is written. What can't be written is marked "not written" and the checker says why; it is never dropped silently.
- **Background extras.** "In the background, a few passers-by go about their business." In picture modes it can be "the other people shown in <Picture 1>" instead.
- **Saved characters.** See [Saved characters](#saved-characters).

### Shots

A tab per shot. **Add shot** adds one after the last (it takes the second half of the last shot and copies its place and conditions); the trash button removes one (later shots move up, and the removed shot's lines are gone). Each shot has framing and camera, place and conditions, the people in the shot with what each does and toward whom, the frame anchor (full reference), on-screen text, spoken lines and extra text.

#### Directing a subject

On **Shots**, choose a shot and open **Direction** on a subject's card. Identity, reference and wardrobe come from Cast & stage. Direction belongs to this subject in this shot. Empty fields add no words.

- Set expression, gaze, orientation, posture, movement, gesture or intensity. Use **Toward** for the recipient of an action and **Gaze** for the person being watched. A gaze target must appear in this shot. Removing someone clears gazes aimed at their slot.
- Select a direction and press **Apply**. The ten starting points include Subtle reaction, Candid observation and Character turnaround. **Save as** stores a combination in this browser. The applied values travel with the workflow. If browser storage is unavailable the library lasts for the session.
- Pin values to protect them during preset changes, inheritance and clearing. Direct edits are still possible. **Inherit from Shot** copies just that subject's direction. **Inherit direction** copies it for everyone present in both shots. Both take a snapshot of the preceding shot.
- **Duplicate** appends a copy of the selected shot, including dialogue, notes, direction and variation marks. It splits the final shot's time. **Lock shot** protects the shot’s own fields from random and step-through draws. Shared cast and audio remain independent. In ComfyUI this clears the shot’s variation marks. Undo restores the previous marks.
- **Preview** shows the generated shot including timing and reference labels. **Copy shot** copies that text. While **Edit by hand** is active, the node continues to send your manual prompt.

Optional packs can extend the flat lists `direction.expression`, `direction.gaze`, `direction.orientation`, `direction.posture`, `direction.movement`, `direction.gesture` and `direction.intensity`. Use a singular verb phrase like `raises an eyebrow` without final punctuation. These are fixed directions. The existing action field retains its dice.

#### More to say in a shot

- **Actions in order.** Under a person's action are **then** and **and then**: up to three things they do, written in that order (`A woman walks slowly forward, then sits and watches, then smiles faintly.`). An empty one is passed over. The directions (gaze, posture and the rest) stay with the first action. Only the first action has dice.
- **Changes since an earlier shot.** From Shot 2 on, a person's card has what they are **wearing now**, their **state now**, what they are **holding now** and their **position now**, for that shot only. They are written after the name: `The woman, now in a yellow raincoat, looking exhausted, on the left of the frame, sits and watches.` In the first shot someone is in there is nothing to change from, so they are left out there, with a note: set those on Cast & stage.
- **Transition into this shot.** From Shot 2 on: `cut` (the default, `the camera cuts to`), `cross-dissolve` (`the shot cross-dissolves to`), `fade` (`the shot fades to`) or `wipe` (`the shot wipes to`). MiniMax's guide allows the last three when they are asked for.
- **A shot of.** Who or what the framing is on: someone in the shot, or your own words through the pencil. It follows the framing: `Medium shot of the woman: …`, `the camera cuts to a close-up of steam rising from the cup`. With no framing picked it reads "a shot of …". Someone who is not in the shot is left out, with a note.
- **How it is said.** Each spoken line has a box for its delivery, with suggestions and room for any words: `The woman (S1) shouts with light annoyance: <d>[English] Watch your dog!</d>`. In full reference it follows the voice (`says in a deep, steady voice with an amused cadence, <d>…`). A voiceover keeps the guide's exact phrase and takes none. The checker reads it as typed text.
- **Your own words.** The pencil beside a list's name opens a box: what you type goes into the sentence exactly where a pick would, and shows in the list as "(your words)". It is on every list of a shot's place, conditions and framing, on the actions and the changes, and on a person's look, wardrobe, expression and prop on Cast & stage. Write it the way the list's options read ("pours tea into two small glasses" for an action, "in a green hoodie" for clothes). The [prompt checker](#prompt-checker) reads it as typed text. Dice never draw it; picking an option ends it, and it stays in the list to come back to.
- **Beats: what happens, in order.** A shot's fields are written in a fixed order: what each person does, the camera, then the lines. The beat list writes them in yours. Each row is one thing that happens: an **action** (who, what, toward whom), a **spoken line** (one of the shot's lines, by its number), the **camera move** (the one picked above), someone who **comes in** or **leaves** (from or to the left or right), or a **sound** in your own words. A row joins the one before it as a new sentence, with **then**, or with **while** in the same sentence: `A man enters from the left. A woman walks slowly forward, then sits and watches while the man pulls the dog back. The woman (S1) says: <d>…</d> A door slams behind them.` The camera move at the same time as an action reads `The camera slowly pushes in as the woman …`. **Turn into beats** fills the list from the shot's actions, camera move and lines in today's order, so the text starts out the same and you only move what you want moved. The arrows move a row, the bin removes it, **Add beat** gives up to 8.
  With the list on, the action boxes above it are not read (they are dimmed and kept, so switching the list off brings the old text back). The gaze, posture and the other directions stay with someone's first action. People in the shot who have no beat are still named; a line with no beat follows the list; the camera move with no beat follows the beats as before. A beat of someone who is not in the shot, or one with nobody to do it, is left out with a note; a line beat whose number the shot has no line for is passed over. The checker reads a sound as typed text.

A node saved before these existed has none of them, so its text is unchanged.

#### Lines and text

- **Spoken lines.** **Add line** gives up to 4 per shot. Each line has a speaker (a person, or several: "Woman + Man", "Everyone"), a verb (says, asks, replies, whispers, shouts, murmurs, calls out, sings), a language and an **Off-screen voiceover** switch. See [Several people in one clip](#several-people-in-one-clip).
- **"(as in the picture)".** In picture modes, shot 1's style and each shot's framing, place, time of day, atmosphere and lighting can be "(as in the picture)", and they start there: the field adds no words, so the prompt describes no scene, light or hour your picture doesn't show. When nothing follows the framing, it ends with a full stop (`Close-up. The woman shown in <Picture 1> walks slowly forward.`), not a colon. It is never drawn by the dice. In text-only and full reference it has no picture to refer to; a state that still holds it adds nothing and the checker asks you to pick a value.
- **On-screen text.** Words that are seen in the picture, written verbatim on a surface you pick (a sign, a neon sign, a banner, a label, a poster, a subtitle, a phone screen, a chalkboard): `A neon sign reading "OPEN" is clearly visible.` A `"` inside the text becomes `'`, with a note. The negative-phrasing check leaves this text alone.

### Audio and Config

The **Audio** tab starts with **Mute soundscape** and **No score**. Each affects only its own section. The controls below adjust `overall_soundscape` (ambient, action and non-verbal sound, an extra sentence) and `non_diegetic_music` (instrumentation, tempo, rhythm, dynamics).

The **Config** tab has a switch per option pack (general, library) for this node, then `prompt_options.json`. Inside ComfyUI the file is read-only: the node reads `prompt_options.json` from its own folder when the prompt is queued, so a config typed into the editor would change the preview and not the queued prompt. Edit the file and reopen the editor; it is loaded each time the editor opens. If a saved setting is no longer in the file, the editor keeps it, marks it "(not in config)" and warns you. The stand-alone page still lets you edit the config and try it out.

**Varying fields on each run.** Inside ComfyUI, the small icon on each dropdown or chip row is a **dice**: click it to make that field vary every time you queue. It shows only where a draw can change the prompt. **Vary all / Vary none** set them in bulk, the footer counts "N vary per run · M combinations", and **Preview a run** shows one possible result. The node's `seed` and `pick_mode` then work as described under [Making many prompts](#making-many-prompts-random-and-step-through).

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

Wire the builder's `prompt` into the H3 node's `prompt` and `length_frames` into its `length`. Its `width` and `height` can feed the H3 node too, or keep your own resolution node; the prompt text doesn't depend on the size. In full reference, wire `ref_image_size` into the reference node's `ref_image_size`.

**The Wiring card** (builder node, Clip tab, inside ComfyUI only). It lists this node's outputs next to the MiniMax H3 node's inputs and says what doesn't fit: the prompt not connected, the H3 node taking its length or size from somewhere else, a seconds value plugged into a frames input, the wrong H3 node for the mode, a bypassed or muted picture loader, a different number of pictures than the References tab describes, and `ref_image_size` left on "match" at a draft size (ComfyUI then shrinks every reference picture to the clip's pixel count). Where a free input is all that is missing, a button connects it: prompt, `length_frames` to `length`, width and height, `ref_image_size`. Nothing in the workflow changes unless you click one of these buttons. A fix never replaces a link you made, makes all of its links or none, changes the workflow at once (it is not part of Save), and is one Ctrl+Z in ComfyUI after the editor is closed. Problems with the reference sockets (pictures, videos, audio) are flagged only.

**Image modes on the References tab.** In `i2va`, `fl2va` and `l2va` the tab shows only the mode's frame pictures (`first_frame`, `last_frame`), each with the people tied to it who appear in a shot; set a person's source on the Cast & stage tab to tie them to a picture. The counts, videos, audio and task type appear in full reference only, and settings made there are kept while they are out of sight.

**Full reference sockets.** On the References tab, set how many pictures, videos and audio files you plug in. Each card shows its socket:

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
- **Bypassed loaders.** A bypassed (purple) Load Image sends nothing, so its socket counts as empty and the pictures after it move up a number. The Wiring card reports a bypassed picture loader; bypass from the end, or lower the count in the editor to match.

If a video's soundtrack is set to "(none)" in the editor, leave its `ref_video_audio_` socket empty, or the node will number that soundtrack anyway.

**Audio files.** Each audio file has a retention role (`fully_copy`, `partially_copy`, `reference`, `weak_reference`) and two more choices:
- **Voice of** (for `reference` and `weak_reference`): the person whose voice it is. The definition then reads `<Audio 1> is the voice-timbre reference for <Subject 2> (S1).`, the retention line `<Audio 1>: reference - its vocal timbre guides the dialogue delivery of <Subject 2> without copying the original signal.`, and that person's first spoken line on screen `<Subject 2> (S1) says in the voice timbre referenced from <Audio 1>, <d>[English] …</d>` in place of the voice from the person's dropdown (an accent is kept). With `weak_reference` it is "a loose voice reference" and "in a voice loosely based on <Audio 1>". The checker says when that person never speaks, or when the slot has nobody in it (the file is then written as a plain audio reference).
- **Layer of the sound**: "ambience and sound effects" adds `The copied ambience layer from <Audio 1> continues throughout the target video.` to `overall_soundscape` (or `The ambience and sound effects follow the texture of <Audio 1>.` for a referenced file); "music score" adds `<Audio 1> is directly reused as the complete audience-only score.` (or `The score follows the style of <Audio 1>.`) to `non_diegetic_music`. The ambience sentence counts toward the soundscape's four. In a silent clip, or one with no score, the sentence is not written and the checker says so.

**Task type.** The summary starts with the task types in brackets, from the guide's six: video editing, video continuation, keyframe completion, reference generation, audio reuse, audio reference. With **Work the task types out from the references** on (the default), the card lists each type with the reason for it: a video being edited or continued; a written shot that begins from a picture; a person, style picture, reference sheet or structure video that guides the clip without being its frame or its edited or continued source; an audio track (a file or a soundtrack) that is copied, or only referenced. With nothing referenced at all it is reference generation. Switched off, pick one or two types yourself. A node saved before this existed keeps the types it had, with the switch off.

**The `length` socket.** Connect an INT (for example a math node that turns seconds into frames) to the builder's `length` input. It then wins over the editor's length: the builder rounds it up to the next 17k+5 frames (minimum 5) like ComfyUI, uses it for shot timing and the summary, passes it out of `length_frames`, and says so on the node face, in the editor and in `warnings`. A node saved by the new editor keeps each shot cut as a share of the clip, so the cut times move with the connected length (a cut in the middle of a 5-second clip is at 10 seconds of a 20-second one); a clip too short for its shots writes the shots that fit and says so. A node saved before the redesign keeps its cut times in seconds, so if the connected length differs from the editor's, `warnings` names both; once saved by the new editor, its cuts follow the connected length too (see [the two wordings](#comfyui-h3-prompt-builder)). H3 was trained on roughly 124–362 frames, so longer clips get a note.

**The `seconds`, `width` and `height` sockets** (builder node only). Connect a FLOAT to `seconds` and the builder turns it into frames itself: 24 frames per second, rounded up to 17k+5 (5 s is 124 frames, 10 s is 243). `length` wins when both are connected, and a value that isn't above 0 is ignored with a note. A connected `width` or `height` replaces that side of the editor's size, snapped to a multiple of 32. A value no node should send (not a number, or infinite) is ignored with a note, and one above what ComfyUI takes is cut down with a note: `seconds` to 3592 frames (the longest 17k+5 length within the H3 nodes' 3600), a side to 16384. The node face and `warnings` say where the length and size come from. These sockets come after `length`, so a workflow saved earlier keeps its links.

**Sizes.** Once a node is saved by the current editor, its size is a shape at the native size or at a number of megapixels (see [Clip](#clip)). The megapixel maths is ComfyUI's own (`ResolutionSelector` in `comfy_extras/nodes_resolution.py`, ComfyUI v0.47.0): one megapixel is 1024×1024 pixels, each side is rounded to the nearest multiple of 32, and an exact half goes to the even step. So the builder's `width` and `height` are what a Resolution Selector with the same shape, the same number and Multiple 32 would send. A node saved with the earlier Draft switch keeps its exact size (832×480 at 16:9, where 0.4 megapixels is 864×480): the editor shows it as an "Earlier draft" chip until you pick another. A node that used the earlier 1024×1024 square opens as a custom 1024×1024, with a note that it is above H3's pixel budget (1344×768) and a "Use 768×768" button; nothing changes until you press it. The classic node keeps its `aspect` dropdown as it was.

**The `ref_image_size` output** (builder node only). Wire it into MiniMax H3 Reference to Video's `ref_image_size` to set that from the editor's Video size card in full reference: `match` scales each reference picture down to the video's pixel area, `max` keeps up to 2048 px on the short edge. A node saved with the earlier wording gives `match`.

**Example workflow.** `examples/ref2va_builder.json` is a full-reference graph with the builder wired in (`prompt`, `length_frames`, `width`, `height`, `ref_image_size`), the official model files, a Load Image for `<Picture 1>`, and bypassed Load Video / Get Video Components / Load Audio nodes for when you have a video or audio reference (select them and press Ctrl+B to turn them on). The builder's `seed` is set to `fixed` so ComfyUI can reuse the text encoding when the prompt hasn't changed; switch it to `increment` or `randomize` once you mark fields to vary. `python tools/check_workflow.py your_workflow.json` checks a workflow file for links whose two ends disagree and for widget lists of the wrong length.

## Several people in one clip

H3 has to know which person is which, so the builder ties each person to the picture, keeps their names steady, and says who an action is aimed at and who speaks.

- **People already in the picture.** In image modes (`i2va`, `fl2va`, `l2va`), set a person's **source** to Picture 1 (or Picture 2 in first + last) to say they are already in that frame. Subject 1 with no source counts as being in Picture 1. The prompt then reads "the man shown in <Picture 1>" instead of describing a new man, which H3 might add as an extra person. Two or three people of one picture are named together: `The two people shown in <Picture 1> keep their appearance and clothing: the woman on the left and the man on the right.` A person with no source is new to the scene.
- **Described in words.** Someone new is described in full where they first appear (`a middle-aged tall woman in a long red wool coat with short black hair, with round glasses, smiling faintly, holding a steaming cup`) and by a short name after that. Two or three who first appear together get one sentence: `A tall woman in a long red wool coat and a man in a formal black suit appear together as old friends, side by side.`
- **Someone who does nothing in a shot.** A person ticked into a shot with no action and no line is named only where that introduces them (`A man is present in the scene.`). Once a group sentence or an earlier shot has introduced them, a shot where they do nothing adds no sentence for them, unless it has something new to say (`The woman, smiling faintly, is present in the scene.` after a picture's group sentence). When that leaves a shot naming none of the people in it (none of them acts or speaks, and none is new), one sentence says who it shows: `The shot shows the woman and the man.` The guide asks a cut to show something new about its subject; without that sentence H3 would not know who the shot is of.
- **Short names.** "the woman" when she is the only woman. With two of a kind, the name takes the first detail that tells them apart: position, wardrobe, hair, look or age ("the woman on the left", "the woman in a long red wool coat", "the tall woman"). The checker warns when two would read the same.
- **Who an action is aimed at.** Actions like "hands an object to the other subject" name their target. On each shot, every person has a **toward** choice: leave it on (auto) and, with exactly one other person in the shot, that person is named. With three people, pick who it's toward; otherwise the checker warns.
- **Conversations.** Spoken lines follow MiniMax's format. Speaker numbers go by who speaks first, not by the slot: if the man speaks first he is `(S1)`. In image and text modes: `The man with a deep, steady voice (S1) says: <d>[English] Thank you.</d> The woman (S2) replies: <d>[English] You're welcome.</d>`; in full reference: `<Subject 2> (S1) says in a deep, steady voice, <d>[English] Thank you.</d>`. The voice and accent go on a speaker's first line only. Several speakers: `The woman and the man (S1,S2) shout together, <d>[English] Wait for us!</d>`.
- **Voiceover.** A line with **Off-screen voiceover** on uses the guide's own phrase, `The woman (S1) says in an off-screen voiceover: <d>[English] I still remember that road.</d>`, and adds ` while the woman's lips remain completely closed.` when she is in the shot. In full reference someone who is only heard is marked `(voice only, [Shot 2])` on their retention line.
- **Tip for full reference.** If two people in one photo look alike, crop each into its own picture (Picture 1, Picture 2) and make each the subject definition for one person. That separates them better than a position alone.

### Full reference layout

A node saved by the new editor writes full reference the way MiniMax's full-reference guide lays it out. For two people from pictures, one described in words, a style picture, an audio file that is the man's voice, two shots and a two-line conversation:

```
subject_definitions:
<Subject 1> is the woman on the left of <Picture 1>, in a long red wool coat.
<Subject 2> is the man in <Picture 2>, in a formal black suit.
<Subject 3> is a child with curly red hair.
<Subject 4> is the visual style shown in <Picture 3>.
<Audio 1> is the voice-timbre reference for <Subject 2> (S1).

summary:
[reference generation + audio reference] The target video shows <Subject 1>, <Subject 2> and <Subject 3> in a cozy cafe, at dusk. It runs 10.1 seconds across 2 shots. <Subject 4> sets the visual style. <Audio 1> is the voice-timbre reference for <Subject 2>.

retention_analysis:
<Subject 1> (appears in [Shot 1], [Shot 2]): fully_preserved - <Subject 1> keeps the look defined by <Picture 1> exactly as it appears.
<Subject 2> (appears in [Shot 1]): partially_preserved - <Subject 2> keeps its identity and key features from <Picture 2>, while other details may change.
<Subject 4> (visual style): attribute_transfer - the visual style of <Picture 3> is applied to the target video.
<Audio 1>: reference - its vocal timbre guides the dialogue delivery of <Subject 2> without copying the original signal.

detailed_description:
The target video uses a cinematic live-action style. It follows the visual style of <Subject 4>.
[Shot 1] Medium shot: in a cozy cafe, at dusk. <Subject 1>, the woman in a long red wool coat, on the left of the frame, sits and watches. <Subject 2>, the man in a formal black suit, looks at <Subject 1>. <Subject 2> (S1) says in the voice timbre referenced from <Audio 1>, <d>[English] Is this seat taken?</d> <Subject 1> (S2) replies, <d>[English] It's all yours.</d>
[Shot 2] At 00:05.100, the camera cuts to a close-up: in a cozy cafe. <Subject 1> walks slowly forward. <Subject 3>, the child, smiling faintly, sits and watches.

overall_soundscape:
Quiet room tone.

non_diegetic_music:
N/A
```

- **Definitions.** One line per label, in the order the cast, style pictures, frame pictures, videos, audio. Someone from a picture or video whose look is kept (`fully_preserved`, `partially_preserved`) is "the woman in <Picture 1>"; with `attribute_transfer` or `weak_reference` they are described in words, then what the source gives them (`a man in a formal black suit, taking selected attributes from <Picture 1>`, `a man, loosely based on <Video 1>`). A picture a shot begins from (`<Picture 2> is the first frame of [Shot 1] and [Shot 3].`), each video and each audio label get a line too.
- **Summary.** The task types, then `The target video is an edited version of <Video 1>.` when a video is edited, what the video shows (the people in a written shot, the place and time of shot 1), how long it runs, and one sentence per reference in label order (`[Shot 1] begins from <Picture 2>.`, `It continues from the end of <Video 1>.`, `<Video 2> guides the camera movement and pacing.`, `<Audio 1> is reused as the complete audio track.` …). It names no label that has no definition line.
- **Retention lines.** One per reference, with where it is used: `(appears in [Shot 1], [Shot 3])`, `(voice only, [Shot 2])` or `(not in any shot)`; someone described in words keeps nothing from a reference and has no line. A retention marker that isn't one of the guide's four is read as `fully_preserved`, with a note.
- **Description.** The style in a sentence before `[Shot 1]` (`The target video uses a 35mm film look.`, `The target video is in the style of a 1990s sitcom.`), then each shot on its own line. A person is described where they first appear and is `<Subject 1>` after that. A shot that begins from a picture says `The shot begins from <Picture 2>.`
- Nodes saved before the redesign keep their one-line sections and their summary.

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
| `length_frames` | The clip length in frames at 24 fps: the editor's length, or the `length` (or `seconds`) input rounded up to 17k+5 when it's connected. |
| `duration_s` | Clip length in seconds. |
| `random_picks` | What random or step-through mode chose this run, one `field = value` per line (step-through starts with "combination k of N"). Handy with a Show Text node. |
| `width`, `height` | The video size to feed your empty-latent node. |
| `warnings` | What the prompt checker found, or "No problems found." |
| `ref_image_size` | Builder node only: `match` or `max`, for MiniMax H3 Reference to Video's `ref_image_size`. |

## Making many prompts: random and step-through

In the builder node, mark fields with the dice (above). In the classic node, most dropdowns have a **`(random)`** choice at the top. New nodes never start on it, so nothing is random until you choose it.

- **`seed`**: decides the random picks. The same seed always gives the same prompt. Set *control after generate* to `randomize` or `increment`, then queue the workflow as many times as you want prompts. Each run gets a new combination.
- **`random_scope`**:
  - `only fields set to (random)`: fields you set to a real value stay fixed. This is the "lock" behaviour.
  - `every dropdown`: everything shufflable varies, including fields you set. Subjects you left empty stay off.
- **Type-aware:** a random attire, state or prop always fits the subject's type, so a fox never gets a chef's uniform. If the identity is random but you fixed an attribute (say, *long red wool coat*), the identity is drawn from that attribute's type. Age, build, hair, mood, colours and marks are drawn for people only, and build, marks and colours not for someone in an input picture (the picture shows them).
- **Within the look:** with a look picked and "Shuffle stays within the look" on, the fields the look sets are drawn from the look's own values only.
- **`pick_mode`**:
  - `random`: picks from a seeded generator, using the weights in the config (below).
  - `step through every combination`: the seed becomes a counter. Seeds 0, 1, 2 … N-1 give every combination of the varying fields exactly once, then it wraps around. Set *control after generate* to `increment` and queue N runs. `random_picks` shows "combination k of N" so you know when you're done; the editor shows the same N. Weights don't apply here, and fields in shots beyond `shot_count` or for subjects you left empty aren't counted.
- Timing, speakers, spoken lines, accents, relations, formations, reference roles, retention, task types and the alignment line are never randomized.

### Weights

Any option list in `prompt_options.json` can be an object of `"option": weight` instead of a plain list:

```json
"weather": { "": 2, "in light rain": 3, "in heavy rain": 1, "in thick fog": 0 }
```

Here light rain comes up three times as often as heavy rain. A weight of 0 means never: random mode skips it and step-through leaves it out. If every option of a field you vary has weight 0, nothing can be picked, so the run stops and names the field. Plain lists still work and give every option the same weight. This works for subject groups too (`"human": {"woman": 2, "man": 1}`).

## Option packs

The options come in packs, folders under `options/`, each with a `pack.json` and one file per list (a **category**, named after where the list sits: `fields.setting`, `subjects.identity`, `cast.hair`, ...).

- **core** holds the built-in options, word for word what `prompt_options.json` always held. That file is now made from `core` by `python tools/build_packs.py`, and the nodes still read it: anything in it that you changed by hand wins over `core`, so a `prompt_options.json` you edited keeps working.
- **general** and **library** are *extra* packs: they only add options, written to fit the sentences they go into, and each is on or off **per node**. **general** (832 options) is the everyday base: the common places, times, weather, light, framings, people, clothes, actions, sounds and music a scene usually needs. **library** (925 options) is niche extras: space stations, creatures, period dress and the like. A new builder node has general on and the library off (a pack says so with `"default": false` in its `pack.json`). A node saved before packs existed has both off, so its seeds keep drawing exactly what they drew, and a node saved with the library on keeps it; turn a pack on in the Config tab if you want that node to draw from it too. The node saves its choice (`"packs": ["general"]` in its state), and the queued prompt draws from the same lists the editor shows. The classic dropdown node only ever has the built-in options.
- **Indie film packs**, off for a new node, each a switch in the Config tab: **shot grammar** (62 framings and angles: clean and dirty singles, cowboy shot, split diopter, walk-and-talk), **lighting setups** (57: Rembrandt, butterfly, motivated window light, practicals like a laptop screen or headlights), **low-budget locations** (65 places you can usually get: a parked car, a motel room, a laundromat at night, a church basement), **film looks** (44 stocks, formats and grades: Super 16, Portra, bleach bypass, Hi8, Dogme 95), **weather and atmosphere** (61 weather, times and air that set a mood), **wardrobe and props** (68 with a story in them) and **genre kits** (61 places, light, air, looks and music tagged noir, horror, western, sci-fi, romance, crime, coming of age, comedy; type the genre in a picker to see its kit).
- **Fetched when needed.** The editor first gets a small index of the packs. A pack's list is fetched the first time something needs it: its picker opening, marking its field to vary, Vary all, Shuffle, Preview a run, or a saved value that is in it. A list that can't be fetched leaves the built-in options and says so.
- **The picker.** A list longer than 30 options keeps only the picked option in the page and opens a picker: type to search (by the words, earlier wordings and tags; a word that starts with what you typed comes first), arrow keys and Enter to pick, Esc to close. It draws only the rows on screen, and the search runs in a background worker with each option's search key prebuilt by `tools/build_packs.py`, so a list of any size stays smooth. The cast's chip rows show their first options and **More…**.
- **Stand-alone page.** `docs/index.html` fetches the packs from `docs/options/`. `?packs=` in its address turns every pack off; `?packs=general,library` turns on just those.

**An option** is its words, or an object:

```json
{"id": "in-a-misty-forest", "text": "in a misty forest", "w": 2, "aliases": ["in a foggy forest"], "tags": ["outdoor", "nature"]}
```

`id` stays the same when you reword the option: change `text` and put the old words in `aliases`. A workflow saved with the old words then shows, saves and runs them as the new words (in the editor and the builder node; the classic node's dropdowns are not reworded). `w` is the weight (1 when left out), `tags` are search words.

**Your own pack.** Make a folder `options/mine/` with `pack.json` (`{"format": 2, "id": "mine", "title": "Mine"}`) and a file per list (`{"format": 2, "category": "fields.setting", "options": [...]}`, or `"groups": {"human": [...]}` for a grouped list). A pack is a base pack unless it says `"base": false`: a base pack is always on and can also change an earlier option by its `id` or hide it (`{"id": "on-a-desert-highway", "hide": true}`); an extra pack only adds. Then run `python tools/check_packs.py`: it checks every file against `options/schema.json`, ids, aliases, what an extra pack may do, and whether `prompt_options.json` and `docs/options/` are up to date (`python tools/build_packs.py` rewrites them). GitHub Actions runs it on every push.

## Prompt checker

`check_level` is `warn` (default), `strict: stop on problems` or `off`. It flags:

- **Negative phrasing** in your free text (the extra boxes, and your own words in a list), such as "no", "don't", "without" or "avoid". H3 runs at cfg 1 with no negative branch, so saying "don't include X" can add X.
- **Dialogue in quotation marks** in free text. Spoken lines belong in a shot's lines so they go in `<d>` tags; words seen in the picture belong in the on-screen text box.
- **Time ranges** like `[2s-4s]`. H3 wants single cut times, so add a shot instead.
- **Ellipses or emoji in a spoken line**, which can make speech harder to understand.
- **A spoken line with no speaker, or whose speaker has no identity**: the line is left out, never written as a bare `(S3) says`.
- **People H3 can't tell apart:** two people whose short names would read the same, "the other subject" with nobody or several people to point at, a "toward" target that is themselves, empty or not in the shot, and an image-mode source the mode doesn't have.
- **Reference mismatches** in full reference, such as a shot that opens on a picture whose role isn't "frame anchor", someone taken from an unused picture or video, or a gap in the sockets (see [the numbering rules](#using-it-with-comfyuis-h3-nodes)).
- **"(as in the picture)"** where the mode has no input picture.
- **More spoken words than a shot can hold** (a note, never a stop): the words of all the lines in a shot, voiceovers included, against about 2.5 words a second of that shot's length. Only the words inside `<d>` count, not the language tag, and a word is whatever lies between spaces, so text written without spaces (Japanese, Chinese) counts as one word and is rarely flagged. `Shot 2 has 14 spoken words in 3.0 s; about 7 fit at 2.5 words a second. Shorten the lines, give one to another shot or make the shot longer.`
- **A soundscape over 4 sentences.** The sentences typed in the extra soundscape box are counted one by one, together with the sounds picked from the lists. `overall_soundscape has 6 sentences; H3 takes at most 4. Shorten the extra sentence or clear a sound.`
- **Notes** that never stop a run: fl2va with more than one shot, a full-reference description under 350 words, snapped sizes and lengths, a length or size from a socket, lengths over H3's trained range (~124–362 frames), a shot under one second, a shot whose lines can't be said in its time, a soundtrack set on an unused video, someone defined but in no shot, a speaker who isn't in the shot, a relation or formation that can't be written, a voice file for someone who never speaks or for an empty slot, an audio layer in a silent clip or one with no score, and a retention marker that isn't one of the guide's four.

It also fixes two things quietly and reports them: it removes quotation marks wrapped around a spoken line, and it adds a full stop if the line doesn't end with `.`, `?` or `!`.

Some problems always stop the run, whatever the level: cut times that are out of order or past the clip length (classic node, and builder nodes saved before the redesign; the new editor's cuts can't be) and a soundscape with more than 4 parts (the picked sounds, the extra box and any audio layers).

The checker looks for keywords, so it can be wrong. "not far away" counts as negative phrasing, for example. In that case use `warn` and ignore the note.

## Browser builder

`docs/index.html` is a stand-alone page with the same logic (the same file the node opens, at `js/builder.html`; both are generated from `web_src/builder.html` by `python tools/build_pages.py`). It works offline in any browser, and you can turn on GitHub Pages for `/docs` to host it. It writes the new wording, with the same random weights, checker and controls, plus extras the node doesn't have: field locks, batch generation of up to 1,000 prompts at a time (random, or every combination in chunks with a "start at" number), presets, history and undo. Presets, history and saved characters live in your browser only. It has no source strip or Wiring card (there is no workflow to read). Its output matches the builder node's exactly for the same settings.

## Tests

```bash
sh tests/run_py.sh                        # Python tests, no ComfyUI needed
python tests/browser/test_embed.py        # the editor, stand-alone and embedded (needs Playwright)
python tests/browser/test_extension.py    # the ComfyUI add-on in a stand-in ComfyUI (needs Playwright)
python tests/browser/test_app_mode.py     # the add-on in the real ComfyUI frontend: an app, classic nodes, Nodes 2.0 (see below)
python tests/browser/test_parity_ui.py    # editor preview == queued prompt, 60 random setups, and function by function
python tests/browser/test_packs_ui.py     # option packs in the editor: fetched when needed, the picker and its worker, parity
python tests/browser/test_parity_fuzz.py  # editor preview == queued prompt on 200 seeded random states (--n, --seed)
python tools/check_packs.py               # the option packs: schema, ids, aliases, generated files up to date
python tools/check_config.py              # prompt_options.json: schema, templates, looks (also takes a path to your own copy)
python tools/check_workflow.py examples/ref2va_builder.json examples/ref2va_builder.app.json   # the example workflow and the example app are sound
```

On a real install, `python tools/comfy_smoke.py` checks the builder inside a running ComfyUI ([docs/COMPATIBILITY.md](docs/COMPATIBILITY.md)),
and `python tools/h3_eval_set.py` writes a set of prompts to check against the H3 model ([docs/H3_VALIDATION.md](docs/H3_VALIDATION.md)).
Versions and releases: [CHANGELOG.md](CHANGELOG.md) and [docs/RELEASING.md](docs/RELEASING.md).

The browser suites accept test names as arguments to run just those. They serve the repo over a local web server and use a stand-in for ComfyUI laid out the way frontend 1.59.15 (ComfyUI v0.47.0) serves extensions. `test_app_mode.py` is the exception: it loads the real frontend, the build ComfyUI v0.47.0 installs (`pip install aiohttp comfyui-frontend-package==1.59.15`), from a stand-in for ComfyUI's server that runs no models (`tests/browser/real_comfy.py`; run that file by itself to look around by hand). Without those two packages it is skipped. The Python tests check:
- that nodes saved before the redesign, and the classic node, keep their exact text (`tests/test_baseline.py`, 410 recorded cases, random and step-through included). One change is on purpose: nobody is drawn into an empty subject slot any more, which 11 of the recorded cases did
- the envelope for each mode, MiniMax's alignment lines and the blank lines between fields
- conversations: speaker numbers by first speaker, voiceover, lines spoken together, lines left out
- "(as in the picture)", on-screen text, the cast's descriptions, short names, group sentences, relations, formations and extras
- the full-reference layout: one definition and one retention line per label, shot notes, the style opening, labels described at first appearance, the task types, the summary, voices and audio layers (and that the four other modes did not change with it)
- cuts as shares of the clip at any length, five shots, and the cut-time and soundscape errors
- that random mode is repeatable, varied, type-aware, follows weights, stays within a look and respects fixed fields; that step-through covers every combination exactly once and wraps around
- each checker rule, and that strict mode stops while off stays silent
- the size and length maths, the `length`, `seconds`, `width` and `height` sockets, the size table, megapixel sizes against the Resolution Selector's formula (every number its box can hold, in every shape), the pixel-budget note and the `ref_image_size` output
- that a workflow saved before those sockets existed keeps every builder link on the same slot
- reference numbering: soundtracks before standalone audio, gaps, unused sources, hand-edited values
- option packs: `core` compiles to `prompt_options.json` byte for byte, a node without packs draws exactly as before, the library only adds, layering and hiding by id, rewording through aliases, a hand-edited `prompt_options.json`, and the checker catching its mistakes (`tests/test_packs.py`)
- the example workflow: links agree at both ends, widget counts, and the preview saved in it; and that the example app is the same graph with its inputs and its output named
- the map for agents (`AGENTS.md`, `docs/map/`): every file, function and heading it points at is still there, and every generated file and top-level folder is on it (`tests/test_map.py`)

## What isn't confirmed

These parts are my best reading of the sources, or my own choices, not quotes from MiniMax:

**Wording**
- The classic node's (wording 1) `fl2va` and `l2va` alignment lines are paraphrased from the guide's description. The builder node uses the guide's own lines (`headers_v2` in `prompt_options.json`). The `i2va` line is verbatim in both.
- `The final frame matches <Picture 2>.` at the end of the last shot in first + last mode is my choice, matching the last-frame mode's sentence.
- In first + last, the alignment line writes `Picture 1` and `Picture 2` without angle brackets, as the guide's own line does; the description keeps `<Picture 1>` and `<Picture 2>` like every other mode, although the guide's first + last example writes them bare there too.
- In Full reference, a style picture's retention line (`<Subject 4> (visual style): attribute_transfer - the visual style of <Picture 3> is applied to the target video.`) follows the reference guide's description of a style taken over by the video; the marker is still `attribute_transfer`, the closest of the guide's four.
- The cut-time format `At 00:03.000` comes from ComfyUI's H3 guide, not the base guide.
- Camera sentences such as "The camera slowly pushes in" use the official motion vocabulary in my own phrasing.
- The voiceover sentence is the guide's, with the person's name in place of "his" (`while the woman's lips remain completely closed`).
- The accent wording (`with a deep, steady voice and a British accent`; in full reference `in a deep, steady voice with a British accent`), the position wording ("on the left of <Picture 1>", "on the left of the frame") and the voice list are my choices. The guides show positions only in examples, not as a rule.
- "of" after a framing follows the guides' examples ("a close-up of steam rising from the sliced bread", "a close-up of `<Subject 4>`"); "a shot of" where no framing is picked is mine. The delivery after the verb follows the reference guide's example ("exclaims with light annoyance"); its suggestions beyond the guide's three are mine.
- The transition sentences (`At 00:05.000, the shot cross-dissolves to`, `the shot fades to`, `the shot wipes to`) are my wording: the base guide says a cross-dissolve, fade or wipe "may also be used" when asked for, and shows no sentence for one. So are `, then ` between someone's actions and `, now …` for what has changed about them. The owner confirms H3 follows all three (2026-12-17).
- In a beat list, `while` between two actions, `as` between the camera move and an action, `enters from the left` and `exits the frame to the right` are my wording; the guides show actions happening together and people coming in only inside examples. A sound beat is written as typed, as a sentence of its own. None of these has been run on H3 yet.
- The on-screen text sentence (`A neon sign reading "OPEN" is clearly visible.`) and its list of surfaces are mine; the guide only asks for the words verbatim.
- The group sentences (`The two people shown in <Picture 1> keep their appearance and clothing: …`, `… appear together as old friends, side by side.`), the extras sentence (`In the background, …`), `The shot shows …` and how short names pick a detail are my wording.
- Where the embedding goes (first thing in Shot 1, as `embedding:name`) is my choice; the guide only says to use the `embedding:` syntax.

**Full reference**
- The one-line explanation after each retention marker is my wording, except the `fully_copy` audio line. The reference-sheet wording, the video and soundtrack lines, and the roles a newly added reference slot starts with (subject definition, structure reference, reference) are my choices.
- My choices rather than the guide's words: the definition lines of a continuation source, a structure reference and the four audio roles; `partially_preserved` for an editing or continuation source (the guide shows only `weak_reference` for a video's cut and pacing structure); a style picture as a `<Subject N>` with the note `(visual style)`; giving someone described in words a definition but no retention line; and how a definition says what an `attribute_transfer` or `weak_reference` source gives ("taking selected attributes from", "loosely based on").
- The summary's sentences are mine, except `The target video is an edited version of <Video 1>.` and the voice-timbre sentence, which follow the guide. So are the reasons on the Task card.
- Reading of guide section 3: a person taken from the picture a shot begins from, or from the video being edited or continued, does not add "reference generation" (that picture or video is the frame or the source); a video's soundtrack counts for audio reuse or audio reference like an audio file.
- For an audio file that is someone's voice, the `reference` lines are the guide's; the `weak_reference` ones ("a loose voice reference", "in a voice loosely based on") are mine.
- The audio-layer sentences for a copied file are the guide's (`The copied ambience layer from <Audio 1> continues throughout the target video.`, `<Audio 1> is directly reused as the complete audience-only score.`); the ones for a referenced file (`The ambience and sound effects follow the texture of <Audio 1>.`, `The score follows the style of <Audio 1>.`) are mine.
- Full-reference generation prompts are usually 350–500 words in `detailed_description`. The sample options alone come out much shorter, so use the extra-text inputs or richer options.

**Options and presets**
- The aspect presets other than 16:9 (1344×768, the documented native size) are my picks at a similar pixel count. So are the 0.3 megapixel chip (0.4 is what ComfyUI's H3 templates open at), the draft sizes that earlier versions saved, and treating 1344×768 pixels as the budget a size should stay within. The megapixel maths itself is ComfyUI's, copied from its source.
- Which camera move goes with which mount chip, which framings a coverage chip uses, and the shot counts and cut positions of the tempo chips are my choices. They only use the existing camera sentences and framing options.
- The seven looks and what each sets are my choices, from the existing options.
- The lists for age, build, hair, mood, colours, marks, accents, extras, relations and formations, the sizes a relation or formation needs, and where a formation places people are my choices.
- The sample options in `prompt_options.json` are placeholders. Replace them with your own.
- The general pack's and the library's options are my choices. They are written to fit the sentences they go into, but H3 has not been tried with each one.

**Not yet tried in a real ComfyUI** (the tests run against a stand-in; reports welcome)
- The megapixel sizes next to a real Resolution Selector with Multiple 32: the same shape and number should give the same `width` and `height`. The maths was copied from ComfyUI v0.47.0's source and gives the three sizes ComfyUI's H3 guide names (0.4 is 864×480 at 16:9 and 640×640 at 1:1; 0.98 is 1344×768 at 16:9), but the two have not been run side by side.
- A link from the `ref_image_size` output (typed `COMBO`) into the reference node's `ref_image_size` is accepted.
- A workflow saved before the redesign keeps all its links after the new `seconds`, `width` and `height` sockets appear (they are appended, and a test checks the slot numbers of the earlier example).
- The link store and node calls the source strip and the Wiring card read (`graph.links` / `getLink`, `node.inputs`, `node.mode`, widget values), and behaviour inside subgraphs and group nodes.
- App Mode and Nodes 2.0 with a real ComfyUI behind them. `tests/browser/test_app_mode.py` runs the real frontend 1.59.15 (the card in an app, the editor opened from it, Run queuing the edited prompt, the card on a classic node and under Nodes 2.0), but its server is a stand-in: nothing was generated, so a result arriving in the app has not been seen, and no other frontend version was tried. Where a frontend marks an app's inputs in another way than 1.59 does, the card stays the short one it is on a node, which still opens the editor.
- A new name given to the **Prompt** input in the app builder is probably lost on reload: frontend 1.59 keeps such a name on the widget's input socket, and the card has none (read in the frontend source, not tried).
- A Wiring-card fix is exactly one Ctrl+Z after the editor is closed (read in the frontend source, not yet clicked).
- The saved-character library's use of `api.getUserData` and `api.storeUserData`, read in the frontend and server sources (December 2026) and played by the stand-in: the file should land in `user/default/h3_prompt_builder_characters.json` (or the signed-in user's folder with `--multi-user`) and be there after a restart. If the calls fail, the library falls back to the browser's storage and says so.
- The stage's backdrop from Load Image's `/view` preview address.
- Connecting the `ref_image_size` output on a workflow saved before the builder had it: after a reload the output appears last, the earlier outputs keep their links, and a new link from it into MiniMax H3 Reference to Video's `ref_image_size` input is kept through save and reload.
- Dragging a person on the stage with a finger (touch screen or tablet): the stage uses pointer events and `touch-action: none`, so the drag should move the person and not scroll the page. The tests drag with a mouse only.
- Slot order in frontends that turn widgets into input sockets (newer ComfyUI frontends can show `builder_state`, `seed`, `pick_mode` and `check_level` as inputs too): a saved workflow's links to `length`, `seconds`, `width` and `height` should still land on those sockets. The Wiring card looks the sockets up by name, but the saved links count slots.

## Not done

- MiniMax's base-guide camera form ("pushes in with small amplitude at slow speed"): today's camera sentences were kept on purpose.
- `<scenetrans>` and `<cutoff>` for a line that crosses a cut or the end of the clip.
- The style at the start of `[Shot 1]` in the base modes ("Live-action, cinematic, a medium-wide shot frames …"): today's "Style. Composition: …" opening stays.
- Fixes for reference sockets (pictures, videos, audio) on the Wiring card: they are flagged only.

## Sources

- MiniMax H3 base prompt guide: [`skills/h3-prompt-writing/references/base-en.txt`](https://github.com/MiniMax-AI/MiniMax-H3/blob/main/skills/h3-prompt-writing/references/base-en.txt)
- MiniMax H3 full-reference guide: [`skills/h3-prompt-writing/references/ref-en.txt`](https://github.com/MiniMax-AI/MiniMax-H3/blob/main/skills/h3-prompt-writing/references/ref-en.txt)
- ComfyUI's H3 prompt guide: <https://docs.comfy.org/tutorials/video/minimax/minimax-h3-prompt-guide>
- ComfyUI's H3 guide, "Setting the output resolution" (Multiple 32, the templates' 0.4 megapixels, 0.98 for 1344×768): <https://docs.comfy.org/tutorials/video/minimax/minimax-h3>
- ComfyUI's Resolution Selector: [`comfy_extras/nodes_resolution.py` at v0.47.0](https://github.com/comfyanonymous/ComfyUI/blob/v0.47.0/comfy_extras/nodes_resolution.py) and <https://docs.comfy.org/built-in-nodes/ResolutionSelector>
