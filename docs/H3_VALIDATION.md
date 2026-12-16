# Checking the prompts against the H3 model

The tests prove the builder writes what its rules say. They can't prove that MiniMax H3 then does what the prompt asks:
that the right person speaks each line, that a cut falls near its time, that on-screen text is spelled right. That needs
real generations, looked at by a person.

## Run

1. `python tools/h3_eval_set.py` writes `h3_eval/`:
   - `prompts.md`: 12 cases, each with its mode, length, the input it needs, the exact prompt, and what to check;
   - `scoring.csv`: one row per thing to check (37 now);
   - `states/`: each case as a saved builder state.
2. For each case, open the H3 template for its mode in ComfyUI (text only, first frame, first + last, full reference), put
   the case's state into the builder (or paste the prompt into the H3 node's text), set the length shown, give it the input
   pictures the case asks for, and generate. Write down the seed.
3. Watch each video with sound and fill in `scoring.csv`: `pass`, `partly` or `fail`, and a short note for anything not a pass.
4. Keep the filled sheet with the builder version and the date (the first line of `prompts.md` has the version). A run of
   all 12 cases is about 12 generations.

## Reading the results

- **One case fails once**: generate it again with two more seeds before calling it a wording problem; H3 varies.
- **A check fails on most seeds**: that is a finding. Open an issue with the case id, the prompt, the seeds and what H3
  did instead. A fix is a wording change: it goes in a new wording version so saved nodes keep their text (ROADMAP.md, rules).
- **Everything passes**: note it in CHANGELOG.md under the release, with the date and the H3 model version.

## What the cases cover

| Case | What it checks |
|---|---|
| 01 one line | a single English line, lip-synced |
| 02 two speakers | speaker numbers (S1, S2) map to the right people, in order |
| 03 together | two people saying one line together |
| 04 voiceover | an off-screen line with closed lips |
| 05 language | a line in Japanese, not translated |
| 06 three shots | cut times and a framing per shot |
| 07 on-screen text | text spelled exactly, on the named surface, not read aloud |
| 08 look | a look preset's style, light and music |
| 09 camera | one camera move, at its speed and amount |
| 10 first frame | "(as in the picture)": nothing added that the picture lacks |
| 11 first + last | the start and end pictures at their times |
| 12 full reference | a person defined by a reference picture, placed somewhere new |

## Known wording issue to look at

Case 05 shows that a spoken line ending in a full-width stop (`。`, also `！` and `？`) gets an ASCII full stop added after
it (`また明日。.`). Both the node and the editor do it the same way, so the preview is right about it. Whether it changes how
H3 speaks the line is one of the things this run can tell; a fix would be a wording change (see above).
