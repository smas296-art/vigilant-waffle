# Changelog

Every release of the H3 Prompt Builder, newest first. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the version numbers follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html), with the rules in
[docs/RELEASING.md](docs/RELEASING.md): what counts as a breaking change here is mostly about saved workflows and the text they queue.

## [Unreleased]

### Added
- The **general** option pack: 835 everyday options across every list (places, times, weather, light, framings, camera,
  styles, people, clothes, actions, sounds, music, voices, the cast's details), on for every new builder node.
- `"default": false` in a pack's `pack.json` keeps it off for new nodes.
- Seven indie film packs (418 options), off for a new node: shot grammar, lighting setups, low-budget locations, film
  looks, weather and atmosphere, wardrobe and props, and genre kits.

### Changed
- The **library** pack is now "niche extras" and is off for a new node. A node saved with it on keeps it on.
- The library's ages "in their forties" and "in their fifties" read "forty-something" and "fifty-something", so they
  fit before a noun ("A forty-something woman" instead of "A in their forties woman"). A saved node with the old words is
  read with the new ones, and its random picks are the same options as before.

## [0.9.0] - 2026-12-16

The first numbered version. It is everything on `main` up to this date; earlier work was not versioned. It stays below 1.0.0
until the checks that need a real ComfyUI ([docs/COMPATIBILITY.md](docs/COMPATIBILITY.md)) and a real H3 model
([docs/H3_VALIDATION.md](docs/H3_VALIDATION.md)) have been run.

### Added
- The editor node (MiniMax H3 Prompt Builder) next to the classic dropdown node, with a live preview that is the queued prompt.
- The redesign's 18 tasks (see ROADMAP.md): conversations, "(as in the picture)", references and Config, `seconds` /
  `width` / `height` sockets and a `ref_image_size` output, cuts as proportions, camera and cut chips, seven looks, graph
  reading, the Wiring card, Cast & stage with relations and formations, batch dice for the cast, the saved-character
  library, MiniMax's full reference layout, task types, the summary and audio roles.
- The Megapixels row (Native, 0.3, 0.4 or a typed number), with ComfyUI v0.47.0's Resolution Selector maths.
- Option packs (format 2): stable ids, aliases, tags, a JSON Schema and `tools/check_packs.py`; lists fetched when needed,
  a search picker, and the **library** pack of 925 more options, on per node.
- Reliability (audit phase 2): a seeded random parity test (`tests/browser/test_parity_fuzz.py`, 200 cases on every push
  and 2,000 with a new seed every night); a JSON Schema for `prompt_options.json` with `tools/check_config.py`, also run
  when ComfyUI loads the nodes so a broken hand edit is reported in the console; CI on Python 3.10, 3.11, 3.12 and 3.13; the
  example workflow checked against the script that writes it.
- Release readiness (audit phase 3): this changelog, version numbers (`__version__`, `pyproject.toml` for the Comfy
  Registry), `tools/comfy_smoke.py` for a real ComfyUI, `tools/h3_eval_set.py` for checking prompts against the H3 model.

### Fixed
- The nodes did not load on Python 3.10 or 3.11 (a quote inside an f-string that only Python 3.12 and newer accept, in the
  full-reference summary). Found by the new CI matrix.
- The five defects of the outside audit (ROADMAP.md, "Audit fixes"), each with a test that failed first.

### Compatibility
- Nodes saved before the redesign keep their exact prompts (410 recorded cases), except that nobody is drawn into an
  empty subject slot any more (11 of those cases).
- Nodes saved before option packs keep drawing from the built-in options.

[Unreleased]: https://github.com/smas296-art/vigilant-waffle/compare/v0.9.0...HEAD
[0.9.0]: https://github.com/smas296-art/vigilant-waffle/releases/tag/v0.9.0
