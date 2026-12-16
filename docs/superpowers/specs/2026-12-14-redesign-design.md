# Redesign: Clip, Cast & stage, format fixes (design record)

Approved by the user in chat on 2026-12-14 ("go", with the default picks below). This record was rewritten from the
chat after the first build of this branch was lost with its machine before being pushed. The three detailed design
documents and the first 18-task plan were lost too; where this record is silent, the builder decides, guided by
MiniMax's guides and the constraints at the end. **Push this branch after every task.**

## What the user asked for
"The clip and subject tabs are lacking yet look cluttered. Subjects tab needs a bunch of options with smooth multi
subject integration. This tool must be streamlined and novel like Higgsfield tools." And: "Clip is not well
connected to current H3 nodes." Main use: one input picture with two or three people talking.

Lesson taken from Higgsfield: a few smart choices that each set many things at once, not more dropdowns. No camera
body, lens or aperture: MiniMax's guides have no wording for them, so only H3's official camera and shot words.

## The user's picks
1. Existing nodes keep today's exact wording until opened and saved in the new editor (a wording-version setting in
   the state; old states have none and mean "today's wording"). A recorded baseline of old setups enforces this.
2. The wiring card may fix a graph problem with one click; it must be a single Ctrl+Z, all-or-nothing, and never
   act without a click.
3. Saved characters live in ComfyUI's user data with Export and Import; the stand-alone page uses browser storage.
4. Three speakers, plus background people as "extras".
5. Draft size 0.3 MP by default, 0.4 MP as an option. (Replaced on 2026-12-16, on the user's "go", by a Megapixels
   row: Native, 0.3, 0.4 or a typed number, with ComfyUI's Resolution Selector maths. See the build plan, "After the
   plan: the Megapixels row".)
6. New options live in the editor node only. The classic dropdown node keeps its size and wording.
7. Camera wording stays as it is today (no switch to other phrasing without asking).
8. Speaker numbers (S1, S2, S3) follow who speaks first, as MiniMax's guide does, not the subject slot.

## Phase 1: format and correctness
- Wording-version setting (pick 1). Official wording for the first + last frame and last-frame modes' alignment
  lines. Safety fixes for speakers and for "$" in typed text.
- Conversations: several spoken lines per shot, each with its own speaker, verb and language. Per-line on-screen /
  off-screen voiceover switch; off-screen voiceover adds the guide's "lips remain completely closed" sentence.
  Fixed wording for lines spoken together.
- "(as in the picture)" for style, composition and setting in image modes, so the prompt adds no scene that is not
  in the picture. On-screen text field (words that appear in the video, such as a sign).
- A newly added shot keeps the previous shot's place and conditions (all modes, image modes included).
- References tab: clearer layout in image modes, showing which people are in each picture.
- Config tab inside ComfyUI: edits there changed the preview but not the queued prompt; fix the mismatch.
- A note that ComfyUI trims reference videos to the clip length.

## Phase 2: Clip, connected to the H3 nodes
- New editor-node sockets: `seconds` (duration directly, no math node), `width`, `height`; an output for the
  reference picture size, to wire to the H3 node. Adding them must not move any existing link in saved workflows.
- Square preset is 768x768 (1024x1024 is above H3's pixel limit). Draft sizes at 0.3 / 0.4 MP plus native sizes.
- Look presets (cards): one click sets style, lighting, atmosphere, music, ambience, camera mount, shot coverage
  and cut rhythm. Chips the user changed are kept when switching looks; "Reset to look" restores them. Shot 1's
  style choice lives in the Look card. Batch dice can be kept inside the look ("Shuffle stays within the look"),
  and the vary count only counts fields that really draw from the look. A hand-edited options file must not let
  random runs pick values the editor never shows.
- Camera and cut: mount (tripod, dolly, handheld, steadicam, crane, drone; each writes H3's own camera-motion
  words), coverage (wide to close, stay wide, stay close, over the shoulder, low and high; same result whatever
  the click order, and a framing the user picked is kept), tempo (single take, calm, dynamic, chaotic, custom;
  sets shot count and cut positions), a cut strip (timeline; dragging a cut switches tempo to Custom), length chips
  with H3's trained range marked. Cuts are stored as proportions of the clip so a wired length cannot push a cut
  past the end. Shots tab: one tab per shot, add and remove; a removed shot's lines must not reach the prompt.
- Graph reading (ComfyUI only): which nodes feed length and size, what is plugged into the H3 node, bypassed
  loaders, the reference picture size setting ("match" shrinks references to 576x576). The preview uses the
  length the graph is really wired to. Node face shows where length and size come from.
- Wiring card: sockets between the builder and the H3 node, problems flagged, one-click fixes (pick 2). Safety:
  never wire a seconds value into a frames input; apply a multi-link fix in full or not at all; never replace a
  link the user already made; node names from the graph shown as plain text; odd graphs cannot stop the editor
  opening; the stand-alone page works without a graph.
- Source strip at the top of Clip: length, frame size and reference setting, and the node each comes from.

## Phase 3: Subjects becomes "Cast & stage"
- Cast strip of coloured person cards (add / remove); each colour follows the person into the prompt preview;
  each card shows the speaker number the prompt uses. One compact editor for the selected person, chips instead
  of dropdowns, rarer options under "More details". "Clear" resets every field of that person. Dice hidden where
  varying a field would do nothing.
- Many more ways to describe a person: age, build, hair, expression, mood, wardrobe and colours, what they hold,
  voice and accent, distinguishing marks.
- A small stage for placing people; in image modes the input picture is the backdrop. Relations ("old friends")
  and formations; a relation or formation that cannot be written (for example a two-person relation with three
  people) is hidden or marked, never silently dropped.
- Cast wording: full first-mention description, short name afterwards, with a detail added only when two people
  would read the same. People who first appear together get one group sentence, e.g. "The three people shown in
  <Picture 1>, old friends, keep their appearance and clothing: ...". Background extras. Full reference keeps
  `<Subject N>`. Python and editor must word the same cast identically.
- Batch dice for the new cast fields: editor and node draw from the same options and report the same combination
  count; random and step-through runs of old saved setups draw exactly as before.
- Saved-character library (pick 3).

## Phase 4: Full reference format
One subject definition per line; retention lines one per line with shot notes; task types; a real summary; other
gaps against MiniMax's official Full reference guide.

## Constraints (every task)
- Editor preview == queued prompt, in every mode (the 60-setup parity test, widened to cover each new feature).
- Old saved states and workflows load and produce today's text (baseline file recorded from `main`).
- Classic node: widgets append-only, wording unchanged.
- Tests first; each new test must fail before the change. Python suite: `sh tests/run_py.sh`; browser suites:
  `python3 tests/browser/test_embed.py`, `test_extension.py`, `test_parity_ui.py`.
- `web_src/builder.html` is the editor source; `tools/build_pages.py` builds `js/builder.html` and `docs/index.html`.
