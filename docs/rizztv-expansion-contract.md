# RizzTV consumer contract for the AssetRizz TV expansion

This document is the upstream handoff for [mojomast/assetrizz-shorts-studio](https://github.com/mojomast/assetrizz-shorts-studio). It does not change RizzTV code. Current RizzTV already loads:

- `gallery/data/catalog.json` for riggable characters, accessories, and clothing
- static files under `assets/` by slug or path
- optional pin `ASSETRIZZ_SHA` for static exports
- `ASSETRIZZ_ROOT` for a local gallery snapshot

Those contracts remain valid. The expansion adds **optional** sidecars. Consumers that ignore sidecars continue to work.

## Catalogue discovery

1. Read `assets/manifest.jsonl` or restore `db/assets.db` for the 14,641 static assets.
2. Read `gallery/data/catalog.json` for 1,932 characters, 580 accessories, and 359 clothing packs.
3. Read `expansion/backlog.json` to see which TV subjects are missing, matched, or blocked.
4. Read `expansion/ledger.json` for unique-subject coverage. Do not treat sidecar counts as new artwork.

Search today can use manifest tags/descriptions, SQLite FTS5, or `expansion/search.py` for backlog subjects. Ordinary search does not require model inference.

## Metadata schemas

| File | Role |
|---|---|
| `schema/prop-metadata.v1.schema.json` | Isolated props, furniture, accessories, effects |
| `schema/environment-metadata.v1.schema.json` | Complete scene plates and staging |
| `schema/layered-environment.v1.schema.json` | Layer stacks and flattened preview |
| `schema/composition.v1.schema.json` | Example consumer compositions |

Sidecars live in `expansion/sidecars/`. They reference existing `source_slug` and `source_path` values. They do not replace manifest rows.

Coordinate convention: normalized `0..1`, origin top-left, `x` right, `y` down. This matches the existing manifest pivot convention.

Measured geometry is marked `"measured": true`. Estimated staging on current plates is marked `"measured": false`.

## File resolution and verification

Resolve a static asset by existing slug or repo-relative path. Verify with the manifest `sha256`. Sidecar `content_fingerprint` must equal that hash.

Resolve a character by catalog `id` under `gallery/assets/characters/<id>/`. Resolve an accessory by catalog `id` and `path`.

If a requested expansion `subject_id` is `missing`, return a diagnostic rather than silently substituting an unrelated fantasy asset. Documented fallbacks are allowed only when a composition marks `"fallback": true`.

Pinned resolution: keep using a commit SHA or release tag. Sidecars should be read from the same pin as the artwork.

## Layer composition

Draw order is ascending. A flattened preview remains available for every current scene plate.

Current limitations RizzTV must handle:

- Existing scene plates bake furniture into the background.
- Existing parallax files are fully opaque. They are not true transparent layers.
- Window masks for vehicle and spaceship exteriors do not exist yet.

Until true layers ship, RizzTV should keep using flattened plates and treat sidecar layer stacks as advisory.

## Character interaction

Props may declare affordances such as `holdable`, `sittable`, `openable`, and `placeable_on`, plus normalized anchors (`seat`, `left_hand_grip`, `right_hand_grip`, `surface_center`).

RizzTV already attaches gallery accessories to `left_hand_prop` and `right_hand_prop` sockets. Expansion sidecars add grip points for static props that are not yet accessories.

Only use anchors that were authored against the actual image. Missing anchors mean “unknown”, not “center of canvas”.

## Object states

Stateful props declare `states.default`, `states.available`, and `states.transitions`. If a requested state is absent, keep the default artwork and emit `MISSING_STATE`.

This pass did not create open/closed refrigerator art or other new state variants.

## Example compositions

`expansion/examples/compositions.json` covers the eight required demonstrations:

1. Character seated at a restaurant table — fallback tavern plate, existing table/chair/rig
2. Waiter holding a serving tray — fallback tea tray
3. Refrigerator opening — blocked, missing assets
4. Espresso machine dispensing into a cup — blocked, cup fallback only
5. Television presenter behind a desk — blocked, missing studio and desk
6. Six-person debate — blocked, missing stage
7. Character entering a railway station — blocked, missing platform
8. Spaceship with animated exterior scenery — corridor plus star field, no window mask

`scripts/validate-expansion.py` checks these compositions against the schemas and the live library. That is a compatibility harness, not a RizzTV render.

## Missing-asset diagnostics

Suggested codes:

| Code | Meaning |
|---|---|
| `MISSING_ASSET` | Subject has no usable file |
| `MISSING_STATE` | Base art exists, requested state does not |
| `FALLBACK_ENVIRONMENT` | A related plate was used |
| `STYLE_MISMATCH` | Fallback is from another style pack |
| `NO_WINDOW_MASK` | Exterior motion cannot be masked through glass |
| `OPAQUE_PARALLAX` | Layer file has no usable alpha |

## Changes requested of the RizzTV team

These are consumer-side changes. They are not implemented in this repository.

1. Optionally load `expansion/sidecars/*.json` beside existing catalog fetches.
2. Prefer `subject_id` lookup through `expansion/backlog.json` when a production asks for a TV set or prop.
3. Surface the diagnostic codes above instead of drawing an unrelated substitute.
4. Honor normalized anchors when placing seated characters and handheld props.
5. Keep current slug/path/`ASSETRIZZ_SHA` resolution for consumers that have not adopted sidecars.
6. Do not assume parallax PNGs have transparency until alternate layered art ships.
7. Treat Pack 1–6 backlog rows as the generation queue; do not expect those environments to exist yet.

## Backward compatibility

- No existing identifier, path, manifest line, or catalog entry was renamed.
- Existing Hermes plugin, gallery, and RizzTV rig loading continue to use the current files.
- Sidecars are additive.
- This contract does not claim that RizzTV has already rendered the eight demonstrations.
