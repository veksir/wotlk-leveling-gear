# Contributing

**English** | [Español](CONTRIBUTING.es.md)

Thanks for taking the time to improve WotLK Leveling Gear. This project is a static page with a Python data pipeline, so most changes fall into one of three areas: item data, ranking logic, or the interface.

## Ways to contribute

- Report item mistakes (wrong item, wrong level, wrong source, wrong faction).
- Improve stat weights or weapon/armor filtering.
- Add or fix translations.
- Improve layout, accessibility, or mobile behavior.
- Fix bugs or improve the build scripts.

## Before you start

For small fixes, open a pull request directly. For larger changes (new features, data source changes, scoring redesign), open an issue first so the approach can be discussed.

## Main branch protection

The `main` branch is protected:

- Every change must go through a pull request.
- The `tests` check must be green before merging.
- The branch must be up to date with `main` before merging.
- Force pushes and branch deletion are blocked.
- Protection applies to administrators too.

Do not push directly to `main`; the remote will reject it.

## Continuous integration

The `tests` workflow builds `tolltip.html` with icons and publishes it as the `tolltip-html` artifact. It then runs `validate_data.py` on `gear_data.json`, the full `tests/run_all.py` suite, and `tests/check_reference.py --min=495`; the PR fails if the 495-hit baseline drops.

## Setup

Requirements:

- Python 3.10+
- Node.js 22.12+ (or 20.19+) and npm
- Playwright with Chromium for the smoke test

```bash
git clone https://github.com/veksir/wotlk-leveling-gear.git
cd wotlk-leveling-gear
npm ci
python -m pip install -r requirements.txt
python -m playwright install chromium
```

Build the data and page with the orchestrator:

```bash
python scripts/build_all.py
```

`build_all.py` is the single source of truth for the pipeline: it downloads raw inputs, verifies `data/sources.lock.json` with `verify_sources.py --check`, runs `build_loot.py`, `build_item_db.py`, `build_recommendations.py`, the five `apply_*` scripts in order, `validate_data.py`, and `build_page.py --out tolltip.html --icons assets/icons`. Use `--offline` when the `data/raw_*` files already exist (no downloads) and `--check --offline` to compare normalized artifacts with the committed ones without leaving changes. Before overwriting, it saves a backup in `.build-backups/` and restores artifacts if a step fails. `data/heirloom_stats.json` is a committed input; regenerate it only with `python scripts/fetch_heirloom_stats.py` when heirloom stats change.

Validate the data schemas (errors report the exact path and field):

```bash
python scripts/validate_data.py
python scripts/validate_data.py --require-all
```

Run the smoke and regression tests:

```bash
python tests/smoke.py
python tests/sockets.py
python tests/gems.py
python tests/optimizer.py
python tests/check_reference.py
python tests/check_reference.py --ref=reference_bis_ids.json
python tests/check_reference.py --min=495
python tests/fresh80.py
python tests/heirlooms.py
python tests/spec_weights.py
python tests/features.py
python tests/reference_sets.py
python tests/reference_ids.py
python tests/pipeline.py
python tests/schemas.py
python tests/loot.py
python tests/weapons.py
python tests/import_validation.py
python tests/editor_validation.py
python tests/bis.py
python tests/extras.py
python tests/ux.py
python tests/import_bis.py
python tests/icons.py
python tests/run_all.py
```

## Where to make changes

- `src/index.html`: page shell and DOM. It loads `styles/app.css` and `js/main.js`.
- `src/styles/app.css`: all page styles.
- `src/styles/fonts.css`: local `@font-face` declarations for the bundled fonts.
- `assets/fonts/`: Cinzel and Source Sans 3 WOFF2 files and their OFL licenses.
- `assets/icons/`: all item and heirloom JPEG icons (2,564 files) embedded automatically by `scripts/build_all.py`.
- `src/js/`: client-side ES modules (`core`, `data`, `engine`, `heroic`, `equipment`, `format`, `loot`, `bis`, `render`, `main`). `data.js` imports `data/gear_data.json`; `main.js` wires events and exposes the test globals.
- `schemas/`: JSON schemas (`gear_data`, `items`, `loot`, and `loot_wrath`) documenting artifact shapes.
- `scripts/build_all.py`: single orchestrator; orders downloads, data steps, `apply_*`, schema validation, and the page, with `--offline`, `--check`, and backup/restore.
- `scripts/validate_data.py`: validates artifacts against `schemas/`; each generator runs `validate_document()` before writing.
- `scripts/fetch_raw.py`: downloads every ignored raw input used by the pipeline (items, zones, AtlasLoot tables, and the Wowhead gear planner database) from the pinned, checksummed URLs in `data/sources.lock.json`.
- `scripts/sources.py` and `scripts/verify_sources.py`: load the sources lock and verify local hashes (`--check`) or remote URLs (`--remote`).
- `scripts/build_loot.py`: turns AtlasLoot tables into per-boss and per-difficulty loot.
- `scripts/build_item_db.py`: item parsing, stats, required levels, armor/weapon metadata, sources, and phase normalization (`ph` 0–5; `pvp` marks PvP gear independently from `src.t`).
- `scripts/build_recommendations.py`: class/spec rules, faction filtering, armor/weapon eligibility, scoring, and ranking. Level-80 priorities live in `data/spec_weights.json`; it also parses the reference gems, meta gems, BiS lists, and enchant alternatives.
- `scripts/apply_emblem_vendors.py`, `apply_crafted.py`, `apply_wintergrasp.py`, `apply_sources_gp.py`, `apply_race_masks.py`, and `apply_vendor_costs.py`: complete sources, professions, PvP, vendors, faction, and real vendor currencies/prices from `data/vendor_costs.json`; `build_all.py` runs them in that order and they validate `gear_data.json` before writing.
- `scripts/import_bis_list.py`: imports a per-phase BiS list (`Head: Item A; Item B`) into `data/reference_bis_phases.json`; duplicate names list candidates and require an explicit ID (`Name (ID)`, `[ID]`, `#ID` or bare `ID`), while name/ID mismatches are reported as collisions.
- `scripts/fetch_icons.py`: downloads missing item icons into `assets/icons/` from EVOWOW; `fetch_icons_github.py` uses pinned Blizzard textures with an EVOWOW fallback.
- `scripts/fetch_heirloom_stats.py`: level-by-level heirloom stats from the WoWWiki archive and Wowhead; skipped proc-only trinkets (`42991`, `42992`) and empty stat blocks are not written. Run only when updating `data/heirloom_stats.json`.
- `scripts/build_page.py`: runs the Vite single-file build, gzip-compresses the module script into a small bootstrap, and writes `tolltip.html`; `--plain` skips compression and `--icons assets/icons` embeds the downloaded icons.
- `tests/smoke.py`: browser smoke test.
- `tests/sockets.py`: socket colors, meta sockets, and exceptions such as item 23232.
- `tests/gems.py`: meta-gem activation, gem choice by color, and socket bonuses.
- `tests/optimizer.py`: level-80 beam search, performance (<750 ms), and that level 79 does not use it.
- `tests/weapons.py`: central `canUseInSlot` validation for `mainhand`, `offhand`, one-hand weapons, and Titan's Grip (Axe, Mace, or Sword offhand only from level 60); covers Rogue, Shaman, Warrior, and Fury below/above 60, and sweeps all 31 specializations across levels 1–80.
- `tests/import_validation.py`: `validateGearEntry` rejects or corrects entries with an invalid slot, class, specialization, level, or faction during text/hash/WowSims import and persistence load/save, with a warning and without saving invalid state.
- `tests/editor_validation.py`: editor suggestions hide above-level and invalid candidates, and `setEquipped` validates slot, pool/class/spec, and level via `validateGearEntry` without saving rejected entries; covers Shaman Elemental, Paladin Protection, and Warrior Arms.
- `tests/check_reference.py`: Icy Veins BiS accuracy audit for all 31 level-80 specializations; `--ref=reference_bis_ids.json` uses the ID-based reference, `--min=495` is the CI baseline, and `--strict` is the final 518/518 target.
- `tests/reference_bis_ids.json`: ID-based reference with alternatives; validated by `reference_ids.py`.
- `tests/heirlooms.py`: heirloom scaling, off-spec filtering, two-handed off-hand rules, relic search, and proc-only trinkets searchable but not recommended.
- `tests/features.py`: gems/sockets, T10 set bonuses, curated trinkets/class relics, and unique families (Ashen Band) in Your route, ring lists, and BiS alternatives, and profession locks in the item finder.
- `tests/reference_sets.py`: validates the T10 set pieces used by the set bonus.
- `tests/reference_ids.py`: validates that every ID reference exists, has the right name, and belongs to a compatible slot.
- `tests/spec_weights.py`: all 31 level-80 specializations and the UI effective weights by level, with overrides and reset.
- `tests/fresh80.py`: Fresh 80 coverage for all 31 specializations and both factions, plus the checkbox, route, persistence, and disabling in PvP/With raids.
- `tests/bis.py`, `tests/extras.py`, and `tests/ux.py`: feature, ranking, and usability regressions; `ux.py` also checks `localStorage` sanitization against malformed shapes, wrong types, and malicious values without XSS, plus offline local tooltips in ES/EN.
- `tests/import_bis.py` and `tests/icons.py`: per-phase guide importer covers all 72 reference ID mismatches, duplicate-name reports, explicit-ID disambiguation, collisions and the browser guide flow; `icons.py` checks full icon coverage, JPEG magic bytes, embedded `ICON_DATA`, offline UI icons, fetcher and embedded build.
- `tests/schemas.py`: validates the schemas and checks that errors report the path and field, including the `ph` maximum of 5.
- `tests/integrity.py`: audits phase ranges, placeholder-free heirloom stats/proc-only `x` markers, and the documented PvP/source split.
- `tests/loot.py`: audits normalized loot (Zone Drop, separate difficulties/faction, 73 zones, ToC horde/alliance) and checks the Lua parser mappings for `T10_1`/`T10_2` and ToC faction lists.
- `tests/vendor_costs.py`: checks all 1,310 iLvl 200+ vendors have currency/amount or token details, covers emblem, reputation, gold, and PvP prices, and verifies actionable audit failures.
- `tests/run_all.py` runs the full suite.

Do **not** edit `tolltip.html` by hand. It is generated. After changing the source modules, styles, or data, run the build again.

## Data rules

- Never commit raw or intermediate data: `data/raw_items.json`, `data/raw_zones.json`, `data/raw_atlasloot_wrath.lua`, `data/raw_atlasloot_pvp_wrath.lua`, `data/raw_atlasloot_collections_wrath.lua`, `data/raw_wowhead_gearplannerdb.txt`, `data/items.json`, `data/loot_wrath.json`, and `data/loot.json`. They are ignored on purpose, as is `.build-backups/`.
- Field ownership: `fac` is set by `scripts/apply_race_masks.py`; `wg` is set by `scripts/apply_wintergrasp.py`; `src` starts in `scripts/build_item_db.py` and is refined by the `apply_*` scripts; `loot` is built in `build_item_db.py` and embedded by `build_recommendations.py`.
- Raw sources are pinned by URL, commit, and SHA-256 in `data/sources.lock.json`; do not use moving branches in new scripts. After updating the lock, run `python scripts/verify_sources.py --check` and `python scripts/verify_sources.py --remote`.
- If you change the shape of `gear_data.json`, `items.json`, `loot.json`, or `loot_wrath.json`, update its schema in `schemas/`. Run `python scripts/validate_data.py --require-all`; generators refuse to write an invalid document.
- Commit the generated `data/gear_data.json` when recommendations change.
- Commit `data/heirloom_stats.json` when heirloom stats change and `data/spec_weights.json` when priorities change. Every spec entry keeps its source (Icy Veins and, when applicable, WowSims) and priority; `data/reference_spec_stats.json` holds the raw calibration values.
- Keep item sources and faction availability accurate. If a source is unknown, label it as “Other source” rather than guessing.
- For emblem, token, reputation, gold, and PvP vendors, keep `data/vendor_costs.json` as the versioned source of truth for `source.cur`, `source.cost`, and optional `source.tok` (`[[itemId, qty], ...]`). Run `python scripts/apply_vendor_costs.py` (or `build_all.py`); it fails listing missing or invalid item IDs, and `tests/fresh80.py` rejects Frost, raid tokens, raid gear, and PvP gear. `tests/vendor_costs.py` guards complete coverage.
- When updating `tests/reference_bis_ids.json`, make sure every referenced item exists in the dataset and belongs to the slot where the guide lists it. Run `python tests/reference_ids.py`.
- Guide-recommended gems, T10 set bonuses, trinkets, and class relics live in `data/reference_gems.json`, `data/reference_sets.json`, and `data/reference_trinkets.json`. Meta gems and their activation cost live in `data/reference_meta_gems.json`. Keep their `source`/`contrast_source` fields and update the generated `data/gear_data.json`.
- Do not add raid loot to the main leveling ranking unless the project scope changes.

## Interface rules

- Add new UI text to the `I18N` object in `src/js/core.js` for **both** Spanish and English.
- Keep slot, stat, source, and bracket labels consistent between languages.
- Check the page at desktop and mobile widths.
- Preserve the item tooltip behavior (`rel="lvl=N noopener"` for heirlooms, `rel="noopener"` for regular items, and `data-item` for local tooltips).

## Commit style

Use short, atomic commits. Conventional Commits are preferred:

```text
feat(ui): add faction selector
feat(engine): filter quests by faction
fix(data): correct required level for item 52572
test: cover English language toggle
docs: update build instructions
```

Avoid mixing unrelated changes in one commit.

## Pull request checklist

- [ ] The page builds with `python scripts/build_all.py`.
- [ ] `tests/run_all.py` and `tests/check_reference.py` pass (or the affected individual tests, including `tests/pipeline.py`).
- [ ] `data/gear_data.json` and `tolltip.html` are regenerated if needed.
- [ ] Both Spanish and English UI strings are updated.
- [ ] No raw data, caches, or `__pycache__` files are included.
- [ ] Screenshots are attached for visible UI changes.

## Reporting an item issue

Please include:

```text
Class/Spec:
Level:
Faction:
Slot:
Expected item:
Current item:
Why it is wrong:
Screenshot (optional):
```

Item issues are much easier to fix with the exact class, spec, level, and faction.

## License

By contributing, you agree that your changes are released under the [MIT License](LICENSE).
