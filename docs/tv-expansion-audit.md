# AssetRizz TV and animation expansion audit

This audit records the live library as inspected on 2026-12-23. Counts were measured from `assets/manifest.jsonl`, `gallery/data/catalog.json`, and files on disk. The expansion backlog is `expansion/backlog.json`. No existing slug, path, manifest line, or catalog identifier was changed.

## Verified baseline

| Collection | Verified count | Source |
|---|---:|---|
| Static accepted assets | **14,641** | `assets/manifest.jsonl` (14,641 unique slugs and paths; every path exists) |
| Style packs | **23** | distinct `style_pack` values in the manifest |
| Static categories | **18** | distinct `category` values in the manifest |
| Scene backgrounds | **230** | `category=backgrounds`, `subcategory=scene` |
| Parallax layers | **295** | `category=backgrounds`, `subcategory=parallax` |
| Backgrounds total | **525** | 230 scene + 295 parallax |
| Dedicated props | **550** | `category=props` |
| Furniture | **669** | `category=furniture` |
| Riggable characters | **1,932** | `gallery/data/catalog.json` |
| Accessories | **580** | catalog; **76** left-hand props, **88** right-hand props |
| Clothing packs | **359** | catalog |

Accessory slots: `head_top` 140, `eyes` 96, `back` 96, `right_hand_prop` 88, `neck_acc` 84, `left_hand_prop` 76.

Character groups in the catalog: human 1,567 (includes the kitbash example), robot 96, fantasy 93, alien 92, monster 84. The README's 1,566 humans plus one kitbash example matches this split.

These figures match the previously inspected baseline. `assets/stats.json` agrees with the manifest category and style totals.

## How the current library is built

The generator lives in `pipeline/`. Style packs in `pipeline/style_packs.json` lock a style prefix, palette, light direction, typical sizes, and a `#FF00FF` chroma key.

Generation already uses multi-asset sheets:

- 4×4 sheets for small icons, props, UI, and similar items
- 2×2 sheets for larger items, turnarounds, accessories, and some VFX
- singles for tiles, backgrounds, buildings, and other large subjects

Workers claim sharded batches, write prompts, and ingest finished images. `pipeline/process.py` chroma-keys magenta, despills, trims, fits the canvas, palette-snaps pixel packs, writes thumbnails, extracts a palette, dedupes by perceptual hash, and flags empty images, checkerboards, or leftover magenta.

Accepted files ship as `assets/<style>/<category>/<subcategory>/<subject>_<variant>.png`. The portable catalog is `assets/manifest.jsonl`. The searchable SQLite snapshot is `db/assets.db.xz`. Riggable characters are catalogued separately in `gallery/data/catalog.json` and are not in the static manifest.

Manifest fields today: `slug`, `path`, `category`, `subcategory`, `subject`, `style_pack`, `tags`, `description`, `width`, `height`, `tileable`, `pivot`, `frame_info`, `license`, `sha256`, `palette`.

Naming convention: `{style_pack}/{category}/{subcategory}/{subject}_{variant}`. Scene plates use the `_wide` variant. Isolated props and furniture typically use `_plain`.

License on every static row: `original, generated for Kyle Durepos`. The repository license is MIT.

## Style packs for television animation

Do not invent new style identifiers for the first production packs. Use the existing taxonomy:

| TV target | Existing pack id | Why it fits | Caution |
|---|---|---|---|
| Cozy illustrated cartoon | `cozy_cartoon` | Warm rounded cartoon, 1280×720 scene plates, isolated furniture | Cottagecore fantasy dressing; not contemporary apartments |
| Cel-shaded animation | `cel_shaded_anime` | Hard color holds, readable TV shapes | Generic anime-inspired look, not a studio imitation |
| Detailed cinematic illustration | `hand_painted_fantasy` | Painterly lighting and materials | High-fantasy subject bias |
| Science-fiction / contemporary TV | `dark_scifi`, with `cyberpunk_neon` as a secondary neon pack | Dark_scifi corridor and hardware read as TV sci-fi | `cyberpunk_neon` is sparse (372 assets) |

Secondary illustrated packs that can support specific shows: `storybook_gouache`, `claymation`. Pixel, 1-bit, isometric voxel, blueprint, stained glass, and woodcut packs are poor defaults for character-staged television.

Riggable puppets use the separate `riggable_puppet` pack and gallery WebP parts. They are the character system RizzTV already consumes.

## Visual inspection notes

Representative files inspected:

- `assets/cozy_cartoon/backgrounds/scene/tavern_interior_wide.png` — usable 1280×720 tavern plate, empty of characters, furniture baked in, rounded white corners.
- `assets/hand_painted_fantasy/backgrounds/scene/tavern_interior_wide.png` — stronger cinematic tavern, still a flattened plate.
- `assets/cozy_cartoon/backgrounds/scene/cozy_cottage_wide.png` — cottage **exterior**, not an interior.
- `assets/cozy_cartoon/backgrounds/scene/village_street_wide.png` — fantasy village lane, not a Canadian main street.
- `assets/cozy_cartoon/backgrounds/scene/sci_fi_corridor_wide.png` — reads as a cozy lounge with a landscape window, not a corridor.
- `assets/dark_scifi/backgrounds/scene/sci_fi_corridor_wide.png` — usable spaceship corridor plate.
- `assets/cozy_cartoon/furniture/medium/dining_table_plain.png` and `wooden_chair_plain.png` — isolated props with real alpha.
- `assets/cozy_cartoon/furniture/medium/longcase_clock_plain.png` — usable grandfather-clock substitute.
- `assets/cozy_cartoon/backgrounds/parallax/night_town_*` — fully opaque 1280×720 plates, not transparent parallax layers.
- `gallery/assets/accessories/ceramic_mug_right_hand_prop.webp` — usable hand mug, cropped as a socket accessory.
- `gallery/assets/characters/rigchar_0312_average_musician/thumb.webp` — contemporary rig suitable for TV staging tests.

## Coverage against the 850-subject backlog

`expansion/backlog.json` classifies every requested subject against the live manifest and accessory catalog.

| Status | Count | Meaning in this pass |
|---|---:|---|
| `missing` | 666 | No conservative existing match |
| `needs_metadata` | 150 | Artwork exists and can be used after sidecar enrichment |
| `needs_alternate_art` | 24 | A related asset exists but is the wrong subject, style, or format |
| `needs_states` | 8 | A usable object exists, but required interactive states do not |
| `duplicate` | 2 | Restaurant table and bookcase collapse onto existing dining-table / bookshelf art |
| `existing_ready` | 0 | No current asset has animation-aware staging metadata |
| `unsuitable` | 0 | Reserved; opaque parallax and RGB accessories were classified as alternate-art or metadata gaps |

Matched subjects: 184 of 850. Most contemporary environments — apartments, offices, news studios, restaurants, kitchens, vehicles, railway platforms — are missing. The current library is a fantasy/game catalog with a smaller contemporary accessory set.

Priority-pack assignment is recorded on every backlog row (`pack_1_restaurant_cafe` through `pack_6_retro_scifi`, or `pack_backlog`).

## What this pass did not do

- No new artwork was generated.
- No paid image generation was started.
- `assets/manifest.jsonl` and `gallery/data/catalog.json` were not rewritten.
- RizzTV Studio was not modified.
- Consumer verification against a running RizzTV instance was not claimed.

## Recommended next production work

1. Generate Pack 1 restaurant/cafe and Pack 2 TV studio in `cozy_cartoon` and `cel_shaded_anime`, with isolated props and clean screen areas.
2. Keep generating related props as sheets, then slice and QA; do not treat opaque parallax plates as true layers.
3. Add sidecar metadata as assets land; keep the current manifest contract unchanged.
4. Ask RizzTV to consume optional sidecars, window masks, and state transitions described in `docs/rizztv-expansion-contract.md`.
