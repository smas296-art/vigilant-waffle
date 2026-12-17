# Releasing

## Version numbers

`MAJOR.MINOR.PATCH`, as [Semantic Versioning](https://semver.org) describes. For this project the public surface is what a
saved workflow depends on, so:

| Change | Bump | Examples |
|---|---|---|
| A saved node would queue different text, a socket or output moves or goes, a key of `prompt_options.json` changes meaning, a saved builder state is read differently | **MAJOR** | rewording a rule for wording 2 without a new wording version; removing an output |
| Something new that leaves every saved workflow as it was | **MINOR** | a new option pack, a new look, a new socket appended at the end, a new wording version that only new saves use |
| A fix that changes no saved node's text, or brings the editor back to what the node already queues | **PATCH** | a crash, a wrong warning, an editor display bug |

New options in a pack change what a *random* run can draw, never a fixed setting: that is MINOR. The built-in lists
that `tests/test_baseline.py` freezes take none: a new option for one of those goes in an extra pack. A change to
`tests/data/baseline_redesign.json` is never allowed (ROADMAP.md, "Rules every change must keep").

Before 1.0.0 the same rules hold; 1.0.0 is for when the checks in [COMPATIBILITY.md](COMPATIBILITY.md) and
[H3_VALIDATION.md](H3_VALIDATION.md) have been run on a real install.

## Steps

1. Move the entries under `## [Unreleased]` in `CHANGELOG.md` to a new `## [X.Y.Z] - YYYY-MM-DD` section, and add its link at the bottom.
2. Set the same `X.Y.Z` in `pyproject.toml` (`version`) and `__init__.py` (`__version__`). `tests/test_version.py` fails if the three differ.
3. Run `python tools/comfy_smoke.py` against a real ComfyUI and add its row to `docs/COMPATIBILITY.md`.
4. Merge to `main` with CI green, then tag: `git tag vX.Y.Z && git push origin vX.Y.Z`. The `release` workflow checks the
   tag against the version and makes a GitHub release with that changelog section as its notes.
5. To publish on the Comfy Registry: set your publisher id in `pyproject.toml` (`[tool.comfy] PublisherId`) and run
   `comfy node publish` (see <https://docs.comfy.org/registry/publishing>).
