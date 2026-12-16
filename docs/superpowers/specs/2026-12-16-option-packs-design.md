# Option packs: a library that can grow to tens of thousands of options (design record)

Asked for on 2026-12-16. bk agreed to the coordinator's ranked list ("i agree. lets go") and to starting with its first
four items, then asked for "a new library ... hundreds of settings" on top. Scene and object cards are the next phase,
not this one.

## Goal
Many more options, plus room for scene and object customization later, without the editor getting slower, and without
changing what any saved workflow produces.

## What is wrong today
- Every list lives in one `prompt_options.json`. Saved workflows store the option's words, so rewording an option
  breaks every workflow that used it; the classic node then rejects the value outright.
- The editor builds about 100 native dropdowns that each hold the whole list, and `render()` scans those lists on
  every change. `tools/build_pages.py` inlines the whole file into the page. A few thousand options would make the
  editor slow to open and slow to use.

## The four parts

### 1. Pack format v2
- Options now live in **packs**: a folder `options/<pack>/` with a `pack.json` manifest and one JSON file per
  **category** (one category per list the editor picks from: `fields.setting`, `subjects.identity`, `cast.hair`, ...).
- An option is a word string (shorthand) or an object `{"id", "text", "w", "aliases", "tags"}`. `id` is stable and
  unique in its category; `text` is the words the prompt uses; `w` the weight (1 when left out); `aliases` are earlier
  wordings; `tags` are search words (and, later, rules).
- **Saved workflows keep storing words**, as today, so the classic node and older copies of the editor still read
  them. When a saved word is no longer an option but is an alias of one, the editor and the builder node use that
  option's current words. Rewording an option is therefore: change `text`, add the old words to `aliases`.
  The classic node cannot do this for a value ComfyUI has already rejected before the run; its dropdowns stay as they
  are (the README's promise).
- Packs are **layered** in order: `core` (shipped), then every other pack. A later pack can add options to a category,
  change an option of an earlier pack by its `id`, or hide one (`"hide": true`).
- `core` is a word-for-word copy of today's `prompt_options.json`. `prompt_options.json` stays in the repo, now
  generated from `core`. If you edited it by hand, your edits still win (anything in it that differs from the
  generated file overrides `core`), so updating never throws your changes away.
- `options/schema.json` (JSON Schema) describes the files. `tools/check_packs.py` checks every pack against it and
  checks what a schema can't: unique ids, an alias that is also a live option, a category with no options that can be
  drawn, `prompt_options.json` out of step with `core`. A GitHub Actions workflow runs it with the Python tests.

### 2. Categories loaded when needed
- A pack is either **base** (always on: `core`, and your own packs unless they say otherwise) or **extra** (on per
  node). The new **library** pack is extra.
- A node saved before packs existed has no `packs` list and draws from the base packs only, so every saved seed
  still draws exactly what it drew before. A new node turns on every extra pack; the Config tab has a switch per pack
  for each node. The state saves `packs: [...]`, and the builder node draws from those packs.
- The editor gets a small **index** first (each pack's categories, with counts). A category's options are fetched when
  something needs them: a picker opening, a field marked to vary, Vary all, Shuffle, or a saved value that is not in
  the base lists. Nothing waits for the library before the editor opens.
- Inside ComfyUI the parent page fetches `/h3pb/packs` and `/h3pb/pack/<pack>/<category>` for the editor; the
  stand-alone page fetches `options/...` next to it.

### 3. Search-as-you-type picker
- A field with a long list no longer holds the list in the page. Its `<select>` keeps only the picked option; the
  list lives in memory. Clicking it opens one shared picker: a search box, group headers, and a list that only draws
  the rows on screen. Arrow keys, Enter and Esc work; typing filters.
- Short lists (30 options or fewer, such as everything in `core` today) stay as they are, so today's editor looks
  and works the same until the library is on.
- Chip rows (the cast) show their first options as chips and a **More...** chip that opens the picker.

### 4. Prebuilt search index, searched in the background
- `tools/build_packs.py` writes, with each category, a search key per option: its words, aliases and tags, lower
  case, accents removed. The picker sends queries to a Web Worker that holds those keys, so typing never freezes the
  editor however big a category is. Ranking: a word starting with the query, then the query anywhere. If a worker
  cannot start, the same search runs in the page.

## The library pack
Several hundred new options, written to fit the sentences they go into (a place starts "in" or "on", a light "with",
"under" or "lit by", and so on), across places, times, weather, atmosphere, lighting, framings, styles, identities and
their looks, actions, sounds, music, the cast's details, voices and on-screen surfaces. Tagged for search.

## The general pack (added the same day)
bk found the library "sparse and random and niche" and asked for a general, flexible base. The **general** pack is 835
everyday options across every list: ordinary homes, workplaces, shops, streets, transport and nature; the usual times and
weather; practical and natural light; the standard framings and camera moves; plain styles; everyday people, clothes,
props, actions, sounds, music and voices. Same sentence rules as the library; nothing the core already has is repeated.

- A pack's `pack.json` may say `"default": false`. A new node turns on the extra packs that do not say so: general on,
  library off. A node saved with `"packs"` keeps exactly that list; a node saved before packs keeps none.
- Two packs offering the same words merge into one option, and the second pack's aliases are kept on it.
- The stand-alone page takes `?packs=general,library` to pick packs.

## What must not change
- Every saved workflow, classic or builder, gives the same prompt and the same random picks as before. Proved by the
  recorded baselines (`tests/data/`), by `core` compiling back to today's `prompt_options.json` exactly, and by the
  existing test suites passing unchanged.
- With only `core` installed, the editor looks and works as it does today.
- The editor's preview and the queued prompt stay identical with the library on (a parity test with library values
  and dice).

## Not in this phase
Scene and object cards, tag rules, wildcard grammar, sentence templates in data, a slim classic node, moving the
editor's prompt logic to the server, and saving the exact picks with each run.

## As built
- `h3_packs.py` reads, layers and compiles the packs; `h3_core.cfg()` returns what it compiles, `cfg_for(packs)` adds a
  node's extra packs. `tools/build_packs.py` writes `prompt_options.json` and `docs/options/` (index and lists with
  search keys); `tools/check_packs.py` checks them. `tools/build_pages.py` inlines the index into the stand-alone page.
- An extra pack adds words a list does not have, after the list, in pack order. It cannot change or hide anything (the
  checker refuses that), since the editor and the node only ever see words; both merge the same way, so a step-through
  index or a random pick means the same thing on both sides (tested word for word in `tests/browser/test_packs_ui.py`).
- The editor keeps every select's options in memory (`setModel`, `optsOf`); up to 30 are also in the page, as before.
  A longer list keeps only the options that have been picked, and its value setter puts an option in the page when one
  is picked. Every place that read `select.options` reads `optsOf()`.
- Shuffle and Preview a run draw from the lists that are there and fetch the rest for the next time, so a click stays
  one step; a field marked to vary always has its whole list (marking it fetches it first). Batch waits for every list.
- The index also carries the aliases, so the editor shows a reworded option under its new words, as the node runs it.
- The stand-alone page takes `?packs=` (none) or `?packs=library`; the older editor tests open it with `?packs=`.
