# References lead the words (wording 4), and Edit by hand

Approved in the project thread, 2026-12-16 ("yes"; manual override: "Free prompt edit only").

## Why
bk wants reference pictures and videos to shape a person more strongly than the text. In Full reference the words for
someone taken from a picture were still written in full, in the definition and again in their first shot, so they
competed with the picture even when it was fully_preserved. The H3 reference node has no strength or weight input; its
only lever is `ref_image_size` (`max`: 2048 px short edge, best likeness, slower), which the builder already outputs.

## Design
1. `ref_leads(kw, j, w)`: wording 4, source is a Picture or a Video, retention fully_preserved or partially_preserved.
2. Definition: `the <identity> in <Picture 1>` (or `<pos> of`, `across the panels of`); partially_preserved adds
   `, now <wardrobe>` when one is set. Nothing else from the look fields.
3. First shot: `<Subject 1>` plus only what is of the moment (expression, mood, held prop).
4. Retention line closes with "Where the words and <src> differ, follow <src>."
5. Note (non-blocking): which set fields are held back, how to let the words lead (attribute_transfer / weak_reference),
   and Reference size Max when it is not set.
6. attribute_transfer, weak_reference, people described in words and the image modes are unchanged.
7. Edit by hand: `state.edit = {text, base}`. The editor shows a text box; the node (h3_ui) sends `text` as the prompt
   with a note. A stale-settings note shows when the generated prompt no longer equals `base`.

## Approaches considered
- Per-subject "write my words too" switch: offered, bk chose the whole-prompt edit instead.
- A strength weight in the prompt: H3 runs with `disable_weights=True`, so weights stay literal text. Rejected.

## Compatibility
`WORDING_MAX` and the editor's `WORDING` are 4. Nodes saved with wording 2 or 3 keep their text until Save; the editor
shows a note for a ref2va node whose subject a reference leads. The classic node (wording 1) is unchanged.
