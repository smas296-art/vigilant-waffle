# Reference-Node Compatibility Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the builder drop into noodle workflows built on ComfyUI's MiniMax H3 nodes: every reference type labelled the way `MiniMaxH3ReferenceToVideo` presents it, ComfyUI's length rounding, an optional `length` socket, and ready-made workflow files.

**Architecture:** Python (`h3_core.py`) owns the reference model and labels; the builder template mirrors it; `h3_ui.py` passes the new ids through unchanged. A small workflow validator checks the example and the user's private workflow.

**Tech Stack:** Python 3.12 stdlib, vanilla JS builder template, Playwright browser tests (as before).

**Spec:** `docs/superpowers/specs/2026-12-06-reference-node-compat-design.md`

## Global Constraints

- Target ComfyUI v0.47.0 / frontend 1.59.15; Python imports stdlib only.
- Limits: pictures 10 (`pic1_role`…`pic10_role`), videos 4 (`video{k}_role`, `video{k}_soundtrack`), standalone audio 4 (`audio1_role`…`audio4_role`).
- `video{k}_soundtrack` options: `["(none)", "fully_copy", "partially_copy", "reference", "weak_reference"]`.
- Labels: `<Picture n>` = slot n; `<Video k>` = slot k; `<Audio j>` numbered over in-use soundtracks in video order, then in-use standalone slots.
- Classic node: new widgets appended at the END of `optional`, in this exact order: `pic5_role`…`pic10_role`, `video2_role`…`video4_role`, `video1_soundtrack`…`video4_soundtrack`, `audio3_role`, `audio4_role`. Existing widget order unchanged.
- Length: custom box rounds up to 17k+5 within 22…481; a connected `length` input rounds up (minimum 5, no cap); over 362 frames → note `Longer than H3's trained range (~124–362 frames); untested.`
- For states and workflows that use no new fields, the output prompt text is unchanged (warnings may gain the >362 note).
- The user's workflow copy is never committed (it names their private models).

## Review Focus

- Old builder states (pictures 1–4, `video1_role`, `audio1/2_role`, no soundtrack fields) must open with the same cards and produce the same prompt. → Task 3 test `old_state_opens_unchanged`.
- A soundtrack added to Video 1 renumbers standalone audio (old `<Audio 1>` becomes `<Audio 2>`); the editor must show the new label on the card so the user isn't surprised. → Task 3 test `labels_follow_node_numbering`.
- Lowering a count with a subject still sourced from a hidden picture: the subject must not silently point at an unused slot. → Task 1 test `source_to_unused_slot_warns` and Task 3 test `lowering_count_unuses_slots`.
- An old classic workflow file (positional widgets) loads with every existing value in the same place. → Task 1 test `classic_widget_order_is_append_only`.
- A wired `length` that isn't on the 17k+5 grid (e.g. 120 from a different expression) must give the same frame count ComfyUI will use (124). → Task 2 test `length_socket_rounds_up`.

---

### Task 1: Reference model in the node

**Files:** Modify `h3_core.py`; Test `tests/test_refs.py`

**Interfaces:**
- Produces in `h3_core`: `MAX_PICS = 10`, `MAX_VIDEOS = 4`, `MAX_AUDIOS = 4`, `SOUNDTRACK = ["(none)", "fully_copy", "partially_copy", "reference", "weak_reference"]`, widened `PICS` (`(none)`, `Picture 1..10`) and `SOURCES` (`(none)`, `Picture 1..10`, `Video 1..4`), and `ref_labels(kw) -> dict` returning `{"soundtrack": {k: j}, "audio": {slot: j}}` for in-use slots (the node's numbering).

- [ ] **Step 1: Write failing tests** in `tests/test_refs.py`:
  - `classic_widget_order_is_append_only`: the classic node's widget names (required + optional, in order) start with exactly the list from commit 8573c1c (record it in the test) and continue with the Global Constraints order.
  - `labels_soundtrack_first`: video1 with soundtrack + audio1, audio2 → soundtrack `<Audio 1>`, standalone `<Audio 2>`, `<Audio 3>`; without soundtrack standalone keep `<Audio 1>`, `<Audio 2>`.
  - `ten_pictures_and_four_videos`: ref2va with `pic10_role="subject definition"` used as `subj1_source="Picture 10"`, `video4_role="structure reference"` + `video4_soundtrack="reference"` → prompt contains `<Picture 10>`, `<Video 4>`, and a line `<Audio 1>: reference - <Audio 1> (the soundtrack of <Video 4>) guides the style and rhythm of the target audio.`
  - `gaps_warn`: `pic3_role` used while `pic2_role` unused → warning containing `leave no gaps`; same for videos and audio.
  - `source_to_unused_slot_warns`: `subj1_source="Video 2"` with `video2_role="(unused)"` → warning naming `<Video 2>`.
  - `old_outputs_unchanged`: for 5 fixed ref2va setups that only use pictures 1–4, `video1_role`, `audio1/2_role`, the prompt equals the text recorded from commit 8573c1c (record expected strings in the test by running the old code once in Step 2).
- [ ] **Step 2:** Record the `old_outputs_unchanged` expectations with the current code (`git stash`-free: run against a `git worktree` of 8573c1c), then run `python tests/test_refs.py` — Expected: FAIL on the new behaviour.
- [ ] **Step 3:** Implement in `h3_core.py` (INPUT_TYPES appends, `ref_labels`, retention lines per the spec's order and wording, gap and unused-source warnings as blocking notes).
- [ ] **Step 4:** Run `tests/run_py.sh` — Expected: all pass.
- [ ] **Step 5:** Commit `feat: references mirror MiniMaxH3ReferenceToVideo (10 pictures, 4 videos with soundtracks, 4 audio)`.

### Task 2: Length rounding and the `length` socket

**Files:** Modify `h3_core.py`, `h3_ui.py`; Test `tests/test_length.py`

**Interfaces:**
- Produces: `snap_len(n)` rounds up (17k+5, 22…481); `align_frames(n)` = ComfyUI's `align_frame_count(max(5, n))`; classic and UI nodes accept optional `length` (`("INT", {"forceInput": True})`); `H3PromptBuilderUI.run(self, builder_state, seed, pick_mode, check_level, length=None)`.

- [ ] **Step 1: Write failing tests:** `custom_length_rounds_up` (200 → 209, 124 → 124, 22 → 22, 480 → 481); `length_socket_rounds_up` (UI node with `length=120` → `length_frames == 124`, warnings contain `Length comes from the length input: 124 frames`); `length_socket_overrides_editor` (state len 243 + `length=124` → summary `A 5.2-second video` in ref2va, alignment `end_time` 5.17 in l2va); `long_lengths_note` (481 → note text from Global Constraints, not blocking under strict); `length_socket_is_socket_only` (`forceInput` true in both nodes' INPUT_TYPES).
- [ ] **Step 2:** Run — Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `tests/run_py.sh` — Expected: all pass (update `test_custom_size_and_length_snap` in `tests/test_node.py` from 192 to 209 and ledger it as a ruling: rounding-up is the spec).
- [ ] **Step 5:** Commit `feat: length rounds up like ComfyUI; optional length socket`.

### Task 3: Builder References tab and labels

**Files:** Modify `web_src/builder.html`; run `tools/build_pages.py`; Tests `tests/browser/test_embed.py`, `tests/browser/test_parity_ui.py`

**Interfaces:**
- Consumes: Task 1 model and wording, Task 2 rounding (`snapLen` rounds up, `>362` note).

- [ ] **Step 1: Write failing browser tests:** `references_counts_and_sockets` (set Pictures 3 / Videos 1 with soundtrack / Audio 1 → cards show `<Picture 3>` + `ref_image_2`, `<Video 1>` + `ref_video_0`/`ref_video_audio_0` → `<Audio 1>`, standalone card `<Audio 2>` + `ref_audio_0`); `labels_follow_node_numbering` (toggling the soundtrack relabels the standalone card live); `lowering_count_unuses_slots` (Pictures 3 → 1 sets `pic2_role`, `pic3_role` to `(unused)` and the subject sourced from Picture 3 shows the unused-source warning); `old_state_opens_unchanged` (state with only `pic1/2_role`, `video1_role`, `audio1_role` → counts 2/1/1, same `last.plain` as the UI node); `sources_list_all_slots` (`subj1_source` has 15 options, `s1_anchor` 11). Extend `test_parity_ui.py` setups: every third case adds 1–4 videos with random soundtracks and 1–4 audio, every fourth uses pictures 5–10, one in five uses a connected-length value passed to `run(..., length=…)` compared against an editor whose `ui.len` is set to the same rounded value.
- [ ] **Step 2:** Run — Expected: FAIL.
- [ ] **Step 3:** Implement (count selectors, socket hints, label computation mirroring `ref_labels`, compose ref branch, gap/unused warnings, `snapLen` up, `>362` note, sources/anchors widened, migration on load = counts from highest in-use slot).
- [ ] **Step 4:** Run `python tools/build_pages.py`, `tests/browser/test_embed.py`, `tests/browser/test_extension.py`, `tests/browser/test_parity_ui.py` — Expected: all pass, parity 60/60.
- [ ] **Step 5:** Commit `feat: builder references mirror the node, length rounds up`.

### Task 4: Workflow files

**Files:** Create `tools/check_workflow.py`, `examples/ref2va_builder.json`, `tests/test_workflows.py`; private output `/home/claude/out/H3_ref2va_with_builder.json` (not in the repo)

**Interfaces:**
- Produces: `check_workflow(wf: dict, known: dict[str, list[str]]) -> list[str]` returning problems (link ids unique; each link's origin output lists it and its target input points to it; `last_node_id`/`last_link_id` ≥ max ids; for node types in `known`, the count of `widgets_values` equals the number of widget-backed inputs, counting `control_after_generate` as one extra after `seed`).

Example graph (official filenames from the user's file's `properties.models`): UNETLoader `minimax_h3_ref2va_pruned_int8_convrot.safetensors` → BasicGuider/BasicScheduler; CLIPLoader `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` type `minimax`; VAELoaders `minimax_h3_video_vae_fp16.safetensors`, `minimax_h3_audio_vae_fp32.safetensors`; **MiniMax H3 Prompt Builder** (ref2va, Picture 1 = subject definition) → `prompt`, `length_frames` → `length`, `width`/`height`; Load Image → `ref_image_0`; bypassed (mode 4) Load Video → Get Video Components → `ref_video_0` / `ref_video_audio_0`; bypassed Load Audio → `ref_audio_0`; sampler chain and Create/Save Video as in the user's file. The user's copy: their file with node 138 replaced by the builder (same position/size), their duration expression's INT wired into the builder's `length` socket and the builder's `length_frames` into the H3 node's `length`, plus the same bypassed video/audio loaders; `builder_state` produced by saving from the embedded builder (ref2va, Picture 1 subject definition) so the face reads correctly.

- [ ] **Step 1: Write failing tests:** `example_is_consistent` (checker returns `[]` for `examples/ref2va_builder.json`); `checker_catches_broken_links` (remove one end of a link → reported); `builder_node_widgets_match` (builder node in the example has 5 `widgets_values`: state, seed, control, pick_mode, check_level).
- [ ] **Step 2:** Run — Expected: FAIL (files missing).
- [ ] **Step 3:** Write the checker, build both workflows with a script (`tools/make_example_workflow.py` for the example; a one-off script outside the repo for the private copy), run the checker on both.
- [ ] **Step 4:** Run `tests/run_py.sh` — Expected: all pass; checker reports `[]` for the private copy.
- [ ] **Step 5:** Commit `feat: example ref2va workflow and a workflow checker` (private copy not committed).

### Task 5: Docs, review, push, deliver

- [ ] **Step 1:** README: "Using it with ComfyUI's H3 nodes" (which node per mode, socket table, numbering rule with the bypass caveat, Load Video / Get Video Components / Load Audio, 24 fps 2–15 s videos, the `length` socket), updated length text.
- [ ] **Step 2:** Run every suite; final whole-branch review by a fresh reviewer; fix pass.
- [ ] **Step 3:** Merge to `main`, push, verify on GitHub, republish the test page.
- [ ] **Step 4:** Send the user their workflow copy and a short checklist.
