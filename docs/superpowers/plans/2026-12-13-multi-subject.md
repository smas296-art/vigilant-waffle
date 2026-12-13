# Multi-subject scenes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prompts with several people tie each one to the picture, tell them apart, name interaction targets, and write dialogue in MiniMax's format, with checker warnings for what stays ambiguous.

**Architecture:** h3_core.build gains position/voice/target inputs and the naming, target and dialogue rules; web_src/builder.html mirrors them (preview == queued prompt); option lists live in prompt_options.json.

**Tech Stack:** Python 3.12 (ComfyUI node), single-file HTML/JS builder, Playwright tests.

**Spec:** docs/superpowers/specs/2026-12-13-multi-subject-design.md

## Global Constraints
- Classic widgets are append-only: new optional inputs go after `length`, in this order: `subj1_position`, `subj1_voice`, `subj2_position`, `subj2_voice`, `subj3_position`, `subj3_voice`, then `s{i}_subj{j}_target` for i 1..3, j 1..3.
- POSITIONS = ["(none)", "on the left", "on the right", "in the center", "in the foreground", "in the background"]; TARGETS = ["(auto)", "Subject 1", "Subject 2", "Subject 3"]; voices list in prompt_options.json `voices`, first entry "(none)".
- Exact copy: base dialogue `{Name}[ with a {voice} voice] (S{j}) says: <d>...</d>`; ref `<Subject N> (S{j}) says[ in a {voice} voice], <d>...</d>`; joint `... (S1,S2) say together: ` / `, `.
- Builder state keys equal the classic names (`subj{j}_position`, `subj{j}_voice`, `s{i}_subj{j}_target`).
- `python tools/build_pages.py` after any web_src change; docs/index.html and js/builder.html stay identical.

## Review Focus
- Two people of the same type in one input picture (i2va): both must be tied to <Picture 1>, and if positions are the same the checker warns. → Task 1 `test_same_type_needs_positions`.
- "the other subject" with three people present: never silently ambiguous. → Task 1 `test_auto_target_ambiguous_warns`.
- A target introduced before its own sentence in the shot: first mention must happen once, then short names. → Task 1 `test_target_introduces_once`.
- Old saved states (no position/voice/target keys) still open and produce the fixed prompt identically in editor and node. → Task 2 parity + `test_old_state_gets_new_defaults`.
- Joint speakers "S1,S2" and a speaker slot with no identity. → Task 1 `test_joint_and_undefined_speakers`.

---

### Task 1: Core rules (h3_core.py, prompt_options.json)

**Files:** Modify `h3_core.py`, `prompt_options.json`; Test: create `tests/test_multi.py`; update expectations in `tests/test_node.py`, `tests/test_refs.py` (APPENDED list; baseline dialogue lines gain the ref comma).

**Produces:** `POSITIONS`, `TARGETS`, `VOICES` constants; new optional inputs; build() output per the spec.

- [ ] Write `tests/test_multi.py` (helper `run()` as in test_node): `test_picture_ties_every_subject` (i2va, subj2 source Picture 1 → "the man shown in <Picture 1>"; later shot "the man"), `test_position_phrases` (i2va "the woman on the left of <Picture 1>", later "the woman on the left"; t2va ", on the left of the frame"; ref fully_preserved definition "the woman on the left of <Picture 1>"), `test_same_type_needs_positions`, `test_explicit_target`, `test_auto_target_two_people`, `test_auto_target_ambiguous_warns`, `test_target_problems_warn` (self / empty / not in shot), `test_target_introduces_once`, `test_dialogue_base_format` (first line with voice, second line without), `test_dialogue_ref_format`, `test_joint_and_undefined_speakers`, `test_speaker_not_in_shot_is_a_note`, `test_image_mode_source_out_of_range`, `test_new_widgets_appended`.
- [ ] Run: `python3 tests/test_multi.py` → FAIL (names not defined / old text).
- [ ] Implement in h3_core.build; update old tests whose expected text the spec changes (ledger each).
- [ ] Run: `bash tests/run_py.sh` → all pass.
- [ ] Commit "feat: multi-subject naming, targets and MiniMax dialogue format in the node".

### Task 2: Builder mirror (web_src/builder.html)

**Files:** Modify `web_src/builder.html` (+ generated pages); Test: `tests/browser/test_embed.py`, `tests/browser/test_parity_ui.py`.

**Consumes:** Task 1 copy and option lists (from config payload: `cfg.positions`, `cfg.voices`).

- [ ] Tests first: `test_subject_card_has_position_and_voice`, `test_shot_has_target_per_subject`, `test_multi_subject_warnings_show` (same-type warning on the Subjects tab, ambiguous target on Shots), `test_old_state_gets_new_defaults`; parity setups: every case sets random positions/voices; every second case two or three subjects present with random targets; image modes tie subjects via source Picture 1/2; speakers include "S1,S2" and empty slots.
- [ ] Run → FAIL. Implement fields, compose and warnings mirroring Task 1. `python tools/build_pages.py`.
- [ ] Run test_embed, test_extension, test_parity_ui (60/60). Commit "feat: builder mirrors multi-subject rules".

### Task 3: Docs, final review, ship

- [ ] README: positions, voices, "toward" targets, dialogue format, new warnings, the multi-person tip (crop people into separate pictures in Full reference).
- [ ] Regenerate example (`python tools/make_example_workflow.py`) if its saved state's preview changed; tests green.
- [ ] Final fresh review (most capable model), fix pass, merge to main, push, republish the test page artifact.
