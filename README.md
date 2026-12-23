<p align="center">
  <img src="docs/banner.jpg" alt="assetrizz — an original 2D game asset library" width="100%">
</p>

# assetrizz

**assetrizz** is an original 2D asset library built for both humans and agents. It holds **17,337 static game assets** (sprites, tiles, icons, props, UI, VFX and more) in **23 consistent style packs** and **18 categories**, plus a **riggable character system** of **1,932 QA-passing animated characters**, **580 accessories** and **359 clothing packs**. The repo also ships the generation pipeline that built all of it, a searchable SQLite catalog, and a Hermes plugin for searching and composing scenes.

<p align="center">
  <a href="https://mojomast.github.io/assetrizz/"><b>▶ Open the live Character Studio on GitHub Pages</b></a>
</p>

[![Live Character Studio](https://img.shields.io/badge/Live%20Character%20Studio-1%2C932%20riggable%20characters-f5b301)](https://mojomast.github.io/assetrizz/)
[![2D assets](https://img.shields.io/badge/2D%20assets-17%2C337-brightgreen)](#2d-asset-library)
[![styles](https://img.shields.io/badge/style%20packs-23-blue)](#style-packs)
[![categories](https://img.shields.io/badge/categories-18-blueviolet)](#categories)
[![accessories](https://img.shields.io/badge/accessories-580-orange)](#cast-and-wardrobe)
[![clothing](https://img.shields.io/badge/clothing%20packs-359-orange)](#cast-and-wardrobe)
[![PNG packs](https://img.shields.io/badge/PNG%20packs-v1.0.0-lightgrey)](https://github.com/mojomast/assetrizz/releases/tag/v1.0.0-png-packs)
[![license](https://img.shields.io/badge/license-MIT-informational)](LICENSE)

Every image is original, generated for Kyle Durepos, and tagged for search. No real people, no logos, and no trademarked or copyrighted characters.

## Contents

- [Overview](#overview)
- [Riggable characters](#riggable-characters)
  - [Cast and wardrobe](#cast-and-wardrobe)
  - [Character Studio (GitHub Pages)](#character-studio-github-pages)
  - [Use the characters in Python](#use-the-characters-in-python)
  - [Rig format](#rig-format)
  - [Full-resolution PNG packs](#full-resolution-png-packs)
- [2D asset library](#2d-asset-library)
  - [TV expansion packs](#tv-expansion-packs)
  - [Categories](#categories)
  - [Style packs](#style-packs)
  - [Search the catalog](#search-the-catalog)
- [Hermes plugin](#hermes-plugin)
- [Generation pipeline](#generation-pipeline)
  - [Adding styles and categories](#adding-styles-and-categories)
- [Asset metadata](#asset-metadata)
- [Roadmap](#roadmap)
- [License and originality](#license-and-originality)

## Overview

| Collection | What's in it | Count | Where it lives |
|---|---|---:|---|
| **2D asset library** | Static transparent PNG sprites, tiles, icons, props, UI, VFX, backgrounds and more, in 23 style packs and 18 categories, including the 2,696 ingested TV expansion assets | **17,337** | `assets/<style_pack>/...`, catalogued in `db/assets.db.xz` and `assets/manifest.jsonl` |
| **Riggable characters** | Animated, mix-and-match puppet characters that passed the automated QA gate (1,566 humans, 96 robots, 84 monsters, 92 aliens, 93 fantasy and beastfolk, plus 1 kitbash example) | **1,932** | `gallery/assets/characters/` (WebP), PNG sources on the [release](https://github.com/mojomast/assetrizz/releases/tag/v1.0.0-png-packs) |
| **Accessories** | Socket-aligned hats, eyewear, neckwear, back items and hand props | **580** | `gallery/assets/accessories/` |
| **Clothing packs** | Pose-locked tops, bottoms, full outfits and shoes for 8 body types | **359** | `gallery/assets/clothing/` |

Together that is **20,208 catalogued items**: 17,337 static 2D assets plus 2,871 riggable items (1,932 characters + 580 accessories + 359 clothing packs).

**Highlights**

- **Original and tagged.** Every static asset has a slug, description, tags, palette and SHA-256, and every character is described and tagged for search. Nothing here is scraped from an existing game.
- **A locked style-pack system.** The 23 packs share the same categories and naming, so a health potion or a floor tile exists in many looks without mixing visual languages. Each pack pins a style prefix, palette, light direction and chroma key.
- **Production-ready sprites.** Assets are transparent PNGs. Tiles carry a `tileable` flag and sprites carry a pivot. Pixel packs are snapped to their palette and grid.
- **Characters you can rebuild.** Each riggable character is sliced into parts with joints and sockets, so heads, arms, legs and shoes can be swapped between characters and dressed with accessories and clothing.
- **A browser studio and a Python runtime.** The same deterministic puppet renderer runs in the [live Character Studio](https://mojomast.github.io/assetrizz/) and in `assets/_rig_shared/rig.py`.
- **A real catalog, not just a folder dump.** SQLite with an FTS5 index over slugs, descriptions, tags, subjects and categories, plus `assets/manifest.jsonl` as a portable copy and `gallery/data/catalog.json` for the riggable cast.
- **A queue that scales.** The generator is a sharded, lease-based queue. Workers claim batches with `BEGIN IMMEDIATE` so many can run in parallel without overlapping work.

**Repository layout**

```
assetrizz/
├── README.md
├── LICENSE
├── docs/                       # banner, showcase images, example scene, plugin submission draft
├── assets/
│   ├── manifest.jsonl          # one JSON object per accepted static asset (17,337)
│   ├── stats.json              # counts by style and category
│   ├── contact_sheets/         # milestone-1000, 2000, 3000, 14000
│   ├── <style>/<category>/<subcategory>/<name>.png
│   ├── _rig_shared/            # rig.py, kitbash.py, render_pack.py, animations, props
│   └── riggable_puppet/        # full PNG packs (git-ignored; restored from the GitHub Release)
├── gallery/                    # Character Studio web app + WebP rig parts + catalog.json
│   ├── index.html, app.js, styles.css
│   ├── data/catalog.json
│   └── assets/{characters,accessories,clothing,shared}/
├── scripts/
│   ├── download_packs.py       # download, verify and extract the PNG release
│   └── download_packs.sh
├── db/
│   ├── assets.db.xz            # compressed catalog of the static library (4.7 MB)
│   └── restore.sh              # writes db/assets.db (git-ignored)
├── pipeline/                   # style packs, queue, ingest, auto-rigging, search, gallery export
├── plugin/                     # in-tree copy of the Hermes plugin (superseded; use mojomast/assetrizz-hermes)
└── .github/workflows/pages.yml # publishes gallery/ to GitHub Pages on pushes to main
```

## Riggable characters

Browse, search, animate and kitbash **1,932 QA-passing riggable 2D characters** in the browser or from Python, with **18 body-part slots** you can lock, swap or randomize one at a time, **580 socket-aligned accessories**, **359 clothing packs**, a neutral head plus **12 delta expression and viseme patches**, and **5 deterministic animations** (`idle`, `walk`, `wave`, `speaking`, `typing`).

<p align="center">
  <img src="docs/cast_and_wardrobe_examples.jpg" alt="assetrizz riggable cast, body types, accessories and wardrobe examples" width="100%">
</p>
<p align="center">
  <img src="docs/nonhuman_examples.jpg" alt="assetrizz robots, monsters, aliens, fantasy and beastfolk riggable characters" width="100%">
</p>

### Cast and wardrobe

| Set | Count | Breakdown |
|---|---:|---|
| **QA-passing characters** | **1,932** | Humans 1,566 · robots 96 · monsters 84 · aliens 92 · fantasy and beastfolk 93 · kitbash example 1. Across 8 body types: `average`, `athletic`, `broad`, `petite`, `plus-size`, `slim`, `stocky`, `tall` |
| **Body-part slots** | **18** | `head`, `body`, and left/right `shoulder_cap`, `sleeve`, `upper_arm`, `forearm`, `hand`, `thigh`, `shin`, `foot` |
| **Accessories** | **580** | `head_top` 140 · `eyes` 96 · `back` 96 · `right_hand_prop` 88 · `neck_acc` 84 · `left_hand_prop` 76 |
| **Clothing packs** | **359** | `top` 166 · `outfit` 68 · `bottom` 65 · `shoes` 60, aligned to the `887×1774` puppet canvas |
| **Animations** | **5** | `idle`, `walk`, `wave`, `speaking` (automatic lip-sync visemes), `typing` (desk, keyboard and tinted typing hands) |

The counts come from [`gallery/data/catalog.json`](gallery/data/catalog.json). The full PNG source holds 2,093 character directories; the 161 that did not pass QA are kept in the release but left out of the gallery.

### Character Studio (GitHub Pages)

**[mojomast.github.io/assetrizz](https://mojomast.github.io/assetrizz/)** is a static web app in [`gallery/`](gallery/). It is published automatically by [`.github/workflows/pages.yml`](.github/workflows/pages.yml) on every push to `main`, and uses the native-resolution `887×1774` WebP parts in `gallery/assets/`, so no download is needed to try it.

- **Browse and search.** Instant keyword search over character IDs, themes, professions, species and tags (`robot`, `lich`, `tall`, `alien`, `mothman`, `raccoonfolk`, `workwear`, and so on), with category pills (All, Humans, Robots, Monsters, Aliens, Fantasy & Beastfolk) and a body-type filter.
- **Granular part locking.** Lock, unlock or re-roll any of the 18 body-part slots on its own, pick a specific character for a slot from a searchable picker, toggle **left/right symmetry**, or use the group locks (**Arms**, **Legs**, **Head + Torso**) and **Lock All** / **Unlock All**. **Randomize Parts** re-rolls each unlocked part independently; **Random Character** fills the unlocked slots from one random character.
- **Accessories and clothing.** Separate tabs with slot filters, search, per-slot locks, **Random** and **Clear**, plus X/Y/scale sliders for each equipped item. **Random Acc** randomizes the unlocked accessory slots.
- **Live animation.** A 60 fps HTML5 canvas puppet renderer, a JavaScript port of `assets/_rig_shared/rig.py` with two-bone IK arms, Bézier sleeve deformation, delta viseme compositing and socket snapping. Choose Idle, Walk, Wave, Speaking, Typing or A-Pose, play/pause, set speed from `0.25x` to `2.5x`, override the expression (Auto, Neutral, Blink, AH, OO, EE), and switch the stage background (Dark Grid, Light Studio, Transparent, Chroma Green).
- **Export and share.** Download a transparent PNG of the current frame, copy the matching `kitbash.py` command, or copy a shareable URL for the current character.

### Use the characters in Python

The self-contained rig runtime lives in [`assets/_rig_shared/`](assets/_rig_shared/) and needs only `Pillow` and `numpy`. The examples below use the WebP packs in `gallery/assets/`, which are already in the repo, so they run right after cloning. They also work on the full PNG packs once you [download them](#full-resolution-png-packs); just swap in `assets/riggable_puppet/characters/...` and `.png` accessory paths.

#### Render a pose contact sheet and re-run QA (`render_pack.py`)

`render_pack.py` takes a rig directory, renders a contact sheet of seven poses (idle, blink, speak A, speak O, walk, wave, typing), and rewrites `VALIDATION.json` in that rig directory. Copy the pack first so the repo's gallery files stay untouched:

```bash
mkdir -p ./renders
cp -r gallery/assets/characters/rigchar_2001_tall_robot_service_butler ./renders/butler_rig

python3 assets/_rig_shared/render_pack.py ./renders/butler_rig --out ./renders/butler_sheet.jpg
```

#### Mix and match body parts by socket (`kitbash.py`)

`kitbash.py` snaps heads, arms, legs and shoes to the socket coordinates in each `rig.json` (`neck_socket`, `left/right_shoulder_socket`, `left/right_hip_socket`, `left/right_ankle_socket`), tints hands to match the torso's skin tone unless you pass `--no-skin-match`, and validates the result:

```bash
python3 assets/_rig_shared/kitbash.py \
  --torso gallery/assets/characters/rigchar_001_average_workwear \
  --head  gallery/assets/characters/rigchar_2101_plussize_monster_mothman \
  --arms  gallery/assets/characters/rigchar_2001_tall_robot_service_butler \
  --legs  gallery/assets/characters/rigchar_002_athletic_tailored \
  --shoes gallery/assets/characters/rigchar_2305_tall_beastfolk_raccoonfolk \
  --out   ./custom_rig
```

#### Render one frame with accessories (`rig.py`)

`Rig.render(name, t, ...)` renders animation `name` at normalized time `t`. Accessory paths are resolved relative to the rig directory, so pass absolute paths when the accessories live elsewhere:

```python
import os, sys
sys.path.insert(0, "assets/_rig_shared")
from rig import Rig

acc = os.path.abspath("gallery/assets/accessories")
rig = Rig("gallery/assets/characters/rigchar_2001_tall_robot_service_butler")
frame, meta = rig.render(
    "wave",
    0.45,
    size=(720, 1080),
    extra_accessories=[
        {"path": f"{acc}/aviator_sunglasses_eyes.webp", "socket": "eyes", "scale": 0.72, "offset": [0, 0]},
        {"path": f"{acc}/backwards_cap_head_top.webp", "socket": "head_top", "scale": 0.95, "offset": [0, -10]},
    ],
)
frame.save("butler_wave.png")
```

Animation names are `idle`, `walk`, `wave`, `speaking` and `typing`; their keyframes are in [`assets/_rig_shared/animations/`](assets/_rig_shared/animations/).

### Rig format

Every character pack has a `rig.json` (`terry-hd-rig-v2`) on an `887×1774` canvas:

| Key | Contents |
|---|---|
| `parts` | The 16 part plates (`head`, `body`, and left/right `shoulder_cap`, `upper_arm`, `forearm`, `hand`, `thigh`, `shin`, `foot`), each with its image path, bounding box `[x0, y0, x1, y1]` and rotation pivot. The left and right sleeve strips are stored beside them and make up the other two builder slots |
| `joints` | Rest-pose skeleton points: `left/right_shoulder`, `elbow`, `wrist`, `hip`, `knee`, `ankle`, and `mouth` |
| `sockets` | Snap points for kitbashing and accessories: `neck_socket`, `waist_socket`, `left/right_shoulder_socket`, `left/right_hip_socket`, `left/right_ankle_socket`, `head_top`, `eyes`, `neck_acc`, `back`, `left/right_hand_prop` |
| `head_deltas` | 12 compact delta patches (`blink`, `talk_a`, `talk_e`, `talk_ee`, `talk_l`, `talk_o`, `talk_u`, `talk_f`, `talk_s`, `talk_ch`, `talk_m`, `talk_blink`) composited over the neutral head |
| `VALIDATION.json` | The automated QA result next to `rig.json`: arm-length IK error, edge clipping, detached alpha islands, typing fingertips outside the keyboard, present sockets, head variants, and the outside-mouth SSIM face-lock check. All 1,932 gallery characters have `"ok": true` |

A PNG pack directory contains `rig.json`, `VALIDATION.json`, `head_ref.png`, `thumb.png` and an `assets/` folder with the part plates, sleeve strips and head deltas. The matching WebP pack in `gallery/assets/characters/<id>/` has the same parts as WebP plus `thumb.webp`.

### Full-resolution PNG packs

The repo already includes the native-resolution `887×1774` WebP parts under `gallery/assets/` (about 673 MB on disk), which is all the web studio and most rendering needs.

The **full-resolution PNG packs** (5.2 GB, 71,612 files), including the original sheets, part plates, `rig.json` and `VALIDATION.json` for every character, accessory and clothing pack, are hosted on the [**v1.0.0-png-packs** GitHub Release](https://github.com/mojomast/assetrizz/releases/tag/v1.0.0-png-packs). They are too large for normal git history (GitHub caps a single push at 2 GB), so they are split into five `.tar.gz` archives, each under GitHub's 2 GiB per-file limit, plus a `SHA256SUMS.txt`.

| Archive | Size | Files | Contents |
|---|---:|---:|---|
| [`riggable-puppet-accessories-and-clothing.tar.gz`](https://github.com/mojomast/assetrizz/releases/download/v1.0.0-png-packs/riggable-puppet-accessories-and-clothing.tar.gz) | 484 MB | 939 | `accessories/` (580) and `clothing/` (359) |
| [`riggable-puppet-nonhumans.tar.gz`](https://github.com/mojomast/assetrizz/releases/download/v1.0.0-png-packs/riggable-puppet-nonhumans.tar.gz) | 844 MB | 12,410 | 365 non-human character packs: robots, monsters, aliens, fantasy and beastfolk |
| [`riggable-puppet-humans-part1.tar.gz`](https://github.com/mojomast/assetrizz/releases/download/v1.0.0-png-packs/riggable-puppet-humans-part1.tar.gz) | 1.29 GB | 19,705 | 581 human packs, `_smoke_kitbash_12` through `rigchar_0583_...` |
| [`riggable-puppet-humans-part2.tar.gz`](https://github.com/mojomast/assetrizz/releases/download/v1.0.0-png-packs/riggable-puppet-humans-part2.tar.gz) | 1.29 GB | 19,359 | 578 human packs, `rigchar_0584_...` through `rigchar_1324_...` |
| [`riggable-puppet-humans-part3.tar.gz`](https://github.com/mojomast/assetrizz/releases/download/v1.0.0-png-packs/riggable-puppet-humans-part3.tar.gz) | 1.29 GB | 19,199 | 569 human packs, `rigchar_1325_...` through `rigchar_2382_...` |
| **Total** | **5.21 GB** | **71,612** | All of `assets/riggable_puppet/` (2,093 character directories) |

**One-command download.** The script needs only Python 3.8+ and works on Windows, macOS and Linux. Run it from the repo root; it downloads each archive, checks its SHA-256, and extracts it into `assets/riggable_puppet/`:

```bash
python3 scripts/download_packs.py
# or, on macOS/Linux/Git Bash:
./scripts/download_packs.sh
```

Options:

```bash
python3 scripts/download_packs.py --list              # show the archives, sizes and checksums
python3 scripts/download_packs.py --only nonhumans    # just the non-human characters
python3 scripts/download_packs.py --only accessories  # just accessories and clothing
python3 scripts/download_packs.py --only humans       # all three human parts
python3 scripts/download_packs.py --only humans-part2 # one human part
python3 scripts/download_packs.py --keep-archives     # keep the .tar.gz files in .assetrizz_pack_downloads/
python3 scripts/download_packs.py --dest /path/to/assetrizz
python3 scripts/download_packs.py --force             # download again even if a kept archive already verifies
```

`--only PATTERN` matches archive filenames (case-insensitive) and can be repeated. Allow about 5.2 GB of free disk space for the full set, a little more with `--keep-archives`. `assets/riggable_puppet/` is git-ignored, so downloaded packs never show up as changes.

**Manual download.** Grab the archives from the [release page](https://github.com/mojomast/assetrizz/releases/tag/v1.0.0-png-packs), check them with `sha256sum -c SHA256SUMS.txt` (Linux) or `shasum -a 256 -c SHA256SUMS.txt` (macOS), then extract each one from the repository root, for example `tar -xzf riggable-puppet-nonhumans.tar.gz`.

## 2D asset library

**17,337 accepted PNGs** across 23 style packs and the 18 categories below, laid out as `assets/<style_pack>/<category>/<subcategory>/<name>.png`, for example `assets/pixel_32/icons/weapon/iron_sword_plain.png`. Paths in the database and manifest are repo-relative (`assets/...`). Thumbnail paths (`thumbs/...`) refer to the original pipeline tree and are not shipped in this repository. Milestone contact sheets are in [`assets/contact_sheets/`](assets/contact_sheets/).

<p align="center">
  <img src="assets/contact_sheets/milestone-14000.jpg" alt="Contact sheet of the assetrizz library at the 14,000-asset milestone" width="720">
</p>

### TV expansion packs

Two `cozy_cartoon` generation runs made for television and animation production (RizzTV) were ingested into the static library: the **TV Expansion Pack** (698 generated assets) and the **Mega Expansion Pack** (2,000 generated assets). **2,696 of the 2,698** generated PNGs were ingested. Two props were left out because chroma-key removal failed and left solid magenta key colour in the image: `smartphone` (screen painted magenta) and `scissors_school` (magenta inside both finger loops). No existing asset was removed or renamed.

| Pack | Generated | Ingested | What it adds |
|---|---:|---:|---|
| TV Expansion Pack | 698 | 697 | 147 empty 16:9 scene plates (homes, diners, cafés, restaurants, TV studios, workplaces, streets, vehicle interiors) and 550 props, furniture and effects (kitchen, food and drink, handheld items, electronics, TV production gear, set dressing) |
| Mega Expansion Pack | 2,000 | 1,999 | 236 scene plates, 64 parallax layers, 16 sky plates, 780 props, 129 modular architecture and foreground pieces, 206 animals, 114 foliage and terrain pieces, 112 vehicles, 91 furniture pieces, 127 broadcast/comic graphics, 79 signs and decals, 45 full-frame lighting, weather and grade overlays |
| **Total** | **2,698** | **2,696** | All in `cozy_cartoon`, tagged `tv-expansion` plus the pack id (`tv-expansion-698` or `tv-expansion-2000`) |

Where the ingested assets landed:

| Category | TV expansion assets |
|---|---:|
| `props` | 1,288 |
| `backgrounds` (399 scene plates, 64 parallax layers) | 463 |
| `creatures` | 206 |
| `furniture` | 149 |
| `buildings` | 129 |
| `ui` | 127 |
| `vehicles` | 112 |
| `foliage` | 95 |
| `vfx` | 79 |
| `decals` | 29 |
| `terrain` | 19 |
| **Total** | **2,696** |

Scene plates are `backgrounds/scene`, so background resolvers that look for that subcategory find the new diners, garages, hallways, studios and streets, for example `cozy_cartoon/backgrounds/scene/roadside_diner`, `cozy_cartoon/backgrounds/scene/garage_workshop` and `cozy_cartoon/backgrounds/scene/apartment_hallway`. Props such as `drip_coffee_maker`, `espresso_machine`, `coffee_mug`, `dinner_plate` and `apple_pie` are under `cozy_cartoon/props/object/`.

- [`expansion/tv-expansion-ingest.json`](expansion/tv-expansion-ingest.json) records provenance for every ingested asset (source file, worker, sheet, pack), measured placement hints (alpha bounding box, ground contact, pivot, transparency), generation review notes, and the two exclusions.
- [`pipeline/ingest_tv_expansion.py`](pipeline/ingest_tv_expansion.py) is the idempotent ingest script. It skips slugs that are already present.
- The expansion infrastructure merged from PR #2 (backlog, ledger, sidecar schemas, RizzTV contract) is documented in [`docs/tv-expansion-audit.md`](docs/tv-expansion-audit.md) and [`docs/rizztv-expansion-contract.md`](docs/rizztv-expansion-contract.md). The backlog and ledger there describe the library *before* this ingest (14,641 static assets).
- Some ingested assets carry minor known defects recorded in their QA notes, such as small magenta residue in mesh gaps or under furniture, and a few semantic misses (for example `talk_show_desk` rendered as a sofa). They are kept and flagged rather than silently dropped.

### Categories

| Category | What's in it | Count |
|---|---|---:|
| `icons` | Weapons, armor, potions, food, tools, valuables, misc | 3,548 |
| `tiles` | Floor and wall tiles, often tileable | 1,004 |
| `props` | World objects | 1,838 |
| `characters` | Characters, including 2×2 turnarounds | 1,097 |
| `enemies` | Hostile creatures | 931 |
| `ui` | Interface widgets and frames | 800 |
| `vfx` | Effects, including 4-frame sheets | 1,101 |
| `backgrounds` | 16:9 plates and parallax layers | 988 |
| `vehicles` | Mounts and craft | 353 |
| `buildings` | Exteriors | 260 |
| `furniture` | Interior furnishings | 818 |
| `foliage` | Plants and trees | 767 |
| `creatures` | Non-hostile animals | 842 |
| `portraits` | Original busts; no real people | 444 |
| `weapons` | Full-size sprites, not icons | 247 |
| `decals` | Blood-free stains and prints | 1,008 |
| `markers` | Map and world-map pins | 1,142 |
| `terrain` | Rocks, cliffs, bridges | 149 |
| **Total** |  | **17,337** |

### Style packs

Counts are from [`assets/stats.json`](assets/stats.json). The sample images are real files in `assets/`.

| id | Name | Look | Count | Samples |
|---|---|---|---:|---|
| `pixel_16bit` | 16-bit pixel | SNES-era 16-color pixel art, hard 1px outlines | 882 | <img src="assets/pixel_16bit/icons/potion/health_potion_plain.png" alt="health potion plain" width="72">&nbsp;<img src="assets/pixel_16bit/tiles/floor/stone_floor_base.png" alt="stone floor base" width="72">&nbsp;<img src="assets/pixel_16bit/props/object/gravestone_plain.png" alt="gravestone plain" width="72"> |
| `pixel_32` | 32px pixel | Richer 32-color pixel art | 872 | <img src="assets/pixel_32/icons/weapon/iron_sword_plain.png" alt="iron sword plain" width="72">&nbsp;<img src="assets/pixel_32/tiles/floor/stone_floor_base.png" alt="stone floor base" width="72">&nbsp;<img src="assets/pixel_32/props/object/boulder_plain.png" alt="boulder plain" width="72"> |
| `hand_painted_fantasy` | Hand-painted fantasy | Painterly high fantasy | 849 | <img src="assets/hand_painted_fantasy/icons/weapon/iron_sword_plain.png" alt="iron sword plain" width="72">&nbsp;<img src="assets/hand_painted_fantasy/tiles/floor/stone_floor_base.png" alt="stone floor base" width="72">&nbsp;<img src="assets/hand_painted_fantasy/props/object/crystal_formation_plain.png" alt="crystal formation plain" width="72"> |
| `flat_vector_ui` | Flat vector UI | Clean geometric UI | 937 | <img src="assets/flat_vector_ui/icons/weapon/iron_sword_plain.png" alt="iron sword plain" width="72">&nbsp;<img src="assets/flat_vector_ui/tiles/floor/stone_floor_base.png" alt="stone floor base" width="72">&nbsp;<img src="assets/flat_vector_ui/props/object/crystal_formation_plain.png" alt="crystal formation plain" width="72"> |
| `lowpoly_render` | Low-poly render look | Faceted studio-style low-poly render | 868 | <img src="assets/lowpoly_render/icons/weapon/iron_sword_plain.png" alt="iron sword plain" width="72">&nbsp;<img src="assets/lowpoly_render/tiles/floor/stone_floor_base.png" alt="stone floor base" width="72">&nbsp;<img src="assets/lowpoly_render/props/object/crystal_formation_plain.png" alt="crystal formation plain" width="72"> |
| `dark_scifi` | Dark sci-fi | Gunmetal with restrained neon | 883 | <img src="assets/dark_scifi/icons/weapon/iron_sword_plain.png" alt="iron sword plain" width="72">&nbsp;<img src="assets/dark_scifi/tiles/floor/stone_floor_base.png" alt="stone floor base" width="72">&nbsp;<img src="assets/dark_scifi/props/object/clay_vase_plain.png" alt="clay vase plain" width="72"> |
| `cozy_cartoon` | Cozy cartoon | Warm, rounded cottagecore cartoon, including the TV expansion sets, props and overlays | 3,550 | <img src="assets/cozy_cartoon/icons/weapon/iron_sword_plain.png" alt="iron sword plain" width="72">&nbsp;<img src="assets/cozy_cartoon/tiles/floor/stone_floor_base.png" alt="stone floor base" width="72">&nbsp;<img src="assets/cozy_cartoon/props/object/cauldron_plain.png" alt="cauldron plain" width="72"> |
| `ink_watercolor` | Ink watercolor | Sumi-e ink wash with mineral watercolor blooms | 613 | <img src="assets/ink_watercolor/icons/weapon/glass_rapier_plain.png" alt="glass rapier plain" width="72">&nbsp;<img src="assets/ink_watercolor/props/object/wind_chime_stand_plain.png" alt="wind chime stand plain" width="72">&nbsp;<img src="assets/ink_watercolor/furniture/small/coat_rack_plain.png" alt="coat rack plain" width="72"> |
| `paper_cutout` | Paper cutout | Layered construction-paper craft | 500 | <img src="assets/paper_cutout/icons/weapon/glass_rapier_plain.png" alt="glass rapier plain" width="72">&nbsp;<img src="assets/paper_cutout/props/object/wind_chime_stand_plain.png" alt="wind chime stand plain" width="72">&nbsp;<img src="assets/paper_cutout/characters/humanoid/ink_scribe_side.png" alt="ink scribe side" width="72"> |
| `claymation` | Claymation | Soft matte plasticine, stop-motion clay | 647 | <img src="assets/claymation/icons/weapon/thorn_whip_plain.png" alt="thorn whip plain" width="72">&nbsp;<img src="assets/claymation/props/object/wind_chime_stand_plain.png" alt="wind chime stand plain" width="72">&nbsp;<img src="assets/claymation/furniture/small/oil_lamp_stand_plain.png" alt="oil lamp stand plain" width="72"> |
| `cel_shaded_anime` | Cel-shaded anime | Generic cel shading, hard color holds, no existing IP | 677 | <img src="assets/cel_shaded_anime/icons/tool/tuning_fork_plain.png" alt="tuning fork plain" width="72">&nbsp;<img src="assets/cel_shaded_anime/props/object/wind_chime_stand_plain.png" alt="wind chime stand plain" width="72">&nbsp;<img src="assets/cel_shaded_anime/characters/humanoid/ferry_pilot_side.png" alt="ferry pilot side" width="72"> |
| `retro_8bit` | Retro 8-bit | Generic 4-color 8-bit pixel (not a console library) | 518 | <img src="assets/retro_8bit/icons/armor/quilted_gambeson_plain.png" alt="quilted gambeson plain" width="72">&nbsp;<img src="assets/retro_8bit/characters/humanoid/stargazer_three_quarter.png" alt="stargazer three quarter" width="72">&nbsp;<img src="assets/retro_8bit/creatures/animal/tortoise_idle_front.png" alt="tortoise idle front" width="72"> |
| `vaporwave_synth` | Vaporwave synth | Chrome, sunset peach and electric cyan — subject pink is never #FF00FF | 636 | <img src="assets/vaporwave_synth/icons/weapon/glass_rapier_plain.png" alt="glass rapier plain" width="72">&nbsp;<img src="assets/vaporwave_synth/props/object/birdcage_plain.png" alt="birdcage plain" width="72">&nbsp;<img src="assets/vaporwave_synth/characters/humanoid/glassblower_side.png" alt="glassblower side" width="72"> |
| `gothic_woodcut` | Gothic woodcut | Medieval engraving, dense hatch on cream | 608 | <img src="assets/gothic_woodcut/icons/weapon/glass_rapier_plain.png" alt="glass rapier plain" width="72">&nbsp;<img src="assets/gothic_woodcut/props/object/wind_chime_stand_plain.png" alt="wind chime stand plain" width="72">&nbsp;<img src="assets/gothic_woodcut/furniture/small/coat_rack_plain.png" alt="coat rack plain" width="72"> |
| `isometric_voxel` | Isometric voxel | Chunky cubic voxels, 30° isometric | 568 | <img src="assets/isometric_voxel/icons/weapon/glass_rapier_plain.png" alt="glass rapier plain" width="72">&nbsp;<img src="assets/isometric_voxel/props/object/wind_chime_stand_plain.png" alt="wind chime stand plain" width="72">&nbsp;<img src="assets/isometric_voxel/characters/humanoid/ferry_pilot_side.png" alt="ferry pilot side" width="72"> |
| `stained_glass` | Stained glass | Jewel-tone glass with heavy black lead came | 591 | <img src="assets/stained_glass/icons/weapon/glass_rapier_plain.png" alt="glass rapier plain" width="72">&nbsp;<img src="assets/stained_glass/props/object/wind_chime_stand_plain.png" alt="wind chime stand plain" width="72">&nbsp;<img src="assets/stained_glass/furniture/small/coat_rack_plain.png" alt="coat rack plain" width="72"> |
| `chalk_crayon` | Chalk crayon | Dusty chalk and wax crayon, handmade edges | 548 | <img src="assets/chalk_crayon/icons/weapon/glass_rapier_plain.png" alt="glass rapier plain" width="72">&nbsp;<img src="assets/chalk_crayon/props/object/music_stand_plain.png" alt="music stand plain" width="72">&nbsp;<img src="assets/chalk_crayon/furniture/small/coat_rack_plain.png" alt="coat rack plain" width="72"> |
| `art_deco_poster` | Art deco poster | 1920s geometric gold, black, cream and teal, no type | 411 | <img src="assets/art_deco_poster/icons/tool/tuning_fork_plain.png" alt="tuning fork plain" width="72">&nbsp;<img src="assets/art_deco_poster/props/object/wind_chime_stand_plain.png" alt="wind chime stand plain" width="72">&nbsp;<img src="assets/art_deco_poster/furniture/small/coat_pegs_plain.png" alt="coat pegs plain" width="72"> |
| `ukiyo_e_inspired` | Ukiyo-e inspired | Original woodblock look, not a copy of any real print | 420 | <img src="assets/ukiyo_e_inspired/icons/weapon/glass_rapier_plain.png" alt="glass rapier plain" width="72">&nbsp;<img src="assets/ukiyo_e_inspired/props/object/wind_chime_stand_plain.png" alt="wind chime stand plain" width="72">&nbsp;<img src="assets/ukiyo_e_inspired/furniture/small/coat_rack_plain.png" alt="coat rack plain" width="72"> |
| `blueprint_line` | Blueprint line | White and cyan technical line art, no typography | 411 | <img src="assets/blueprint_line/icons/armor/kite_shield_plain.png" alt="kite shield plain" width="72">&nbsp;<img src="assets/blueprint_line/props/object/millstone_plain.png" alt="millstone plain" width="72">&nbsp;<img src="assets/blueprint_line/portraits/civilian/ferry_captain_bust.png" alt="ferry captain bust" width="72"> |
| `cyberpunk_neon` | Cyberpunk neon | Dark metal with cyan, lime and amber neon, no brands | 372 | <img src="assets/cyberpunk_neon/icons/weapon/glass_rapier_plain.png" alt="glass rapier plain" width="72">&nbsp;<img src="assets/cyberpunk_neon/props/object/birdcage_plain.png" alt="birdcage plain" width="72">&nbsp;<img src="assets/cyberpunk_neon/furniture/small/coat_rack_plain.png" alt="coat rack plain" width="72"> |
| `storybook_gouache` | Storybook gouache | Opaque gouache picture-book painting | 489 | <img src="assets/storybook_gouache/icons/tool/tuning_fork_plain.png" alt="tuning fork plain" width="72">&nbsp;<img src="assets/storybook_gouache/props/object/wind_chime_stand_plain.png" alt="wind chime stand plain" width="72">&nbsp;<img src="assets/storybook_gouache/furniture/small/coat_rack_plain.png" alt="coat rack plain" width="72"> |
| `monochrome_1bit` | Monochrome 1-bit | Strict two-color 1-bit pixel art | 487 | <img src="assets/monochrome_1bit/icons/weapon/hooked_kris_plain.png" alt="hooked kris plain" width="72">&nbsp;<img src="assets/monochrome_1bit/buildings/work/timber_granary_exterior.png" alt="timber granary exterior" width="72">&nbsp;<img src="assets/monochrome_1bit/props/object/water_trough_plain.png" alt="water trough plain" width="72"> |
|  |  |  | **17,337** |  |

### Search the catalog

Browse the folders, or search the catalog with SQL or `jq`.

**Restore the database** (once, from the repo root):

```bash
bash db/restore.sh
```

That decompresses `db/assets.db.xz` (the 17,337 static assets in 23 style packs) to `db/assets.db` and leaves the `.xz` in place. The uncompressed file is git-ignored. If `db/assets.db` already exists, the script stops without overwriting it.

**Search with SQL and FTS5:**

```python
import sqlite3

con = sqlite3.connect("db/assets.db")
con.row_factory = sqlite3.Row

rows = con.execute(
    """
    SELECT a.slug, a.path, a.style_pack, a.category, a.description
      FROM assets a
      JOIN assets_fts f ON f.rowid = a.id
     WHERE assets_fts MATCH 'health potion'
       AND a.status = 'ok'
     LIMIT 10
    """
).fetchall()

for row in rows:
    print(f"{row['style_pack']:24} {row['path']}")
```

Tileable floors and walls:

```python
tiles = con.execute(
    """
    SELECT path, style_pack, width, height
      FROM assets
     WHERE status = 'ok' AND tileable = 1 AND category = 'tiles'
     ORDER BY style_pack, path
    """
).fetchall()
```

**Or use the manifest** with `jq`, without restoring the database:

```bash
# how many pixel_32 icons?
jq -s 'map(select(.style_pack=="pixel_32" and .category=="icons")) | length' \
  assets/manifest.jsonl

# list every tileable asset path
jq -r 'select(.tileable==1) | .path' assets/manifest.jsonl

# one style pack's subjects
jq -r 'select(.style_pack=="stained_glass") | [.category,.subject,.path] | @tsv' \
  assets/manifest.jsonl
```

The `pipeline/query.py` and `pipeline/serve.py` CLIs talk to a database file next to the scripts (`pipeline/assets.db`) and were written for the live working tree. For this repo, prefer the restored `db/assets.db` or the manifest, as in the examples above. `query.py --category` currently accepts the original eight categories: `icons`, `tiles`, `props`, `characters`, `enemies`, `ui`, `vfx`, `backgrounds`. The other ten categories are fully present in the catalog and can be filtered with SQL (`category = 'portraits'`) or `jq`.

Riggable characters are not in the manifest. Search them in the [Character Studio](https://mojomast.github.io/assetrizz/) or in [`gallery/data/catalog.json`](gallery/data/catalog.json).

## Hermes plugin

The Hermes plugin lets an agent search this library's catalog and compose scenes, with a dark Desktop pane that shows the current scene. It lives in its own repository: **[mojomast/assetrizz-hermes](https://github.com/mojomast/assetrizz-hermes)** (tag [v0.1.0](https://github.com/mojomast/assetrizz-hermes/releases/tag/v0.1.0)).

```bash
hermes plugins install mojomast/assetrizz-hermes
```

A 4.7 MB compressed catalog is bundled with the plugin, so search works right after install. Asset fetches stay pinned to **this** repo's tag `v0.1.0` (commit `05339c228f55ac95ad21b5c947db0c6e36207cd4`).

**Asset modes:**

| Mode | What happens |
|---|---|
| `on_demand` (default) | Fetches a single pinned, SHA-256-verified PNG from GitHub raw when you place, render or preview it |
| `local` | Uses a library you download once (the full tree or chosen style packs) into a directory you pick |
| `offline` | Never touches the network; needs the file on disk |

Bulk downloads are user-initiated only: click **Download library** in the pane or run `python -m assetrizz_plugin.cli`. That is not a model tool.

**Sound effects and music:** since plugin `0.3.0` (on `assetrizz-hermes` `main`), the plugin also ships an `assetrizz_audio` tool. It synthesizes original sound effects and exports them for Godot, Unity, Unreal, Roblox, the web or generic WAV, and it writes instrumental music as validated MIDI, with optional audio rendering when you configure your own FluidSynth setup. Usage, settings and licensing are in the [plugin README's Audio section](https://github.com/mojomast/assetrizz-hermes#audio). This library itself holds no audio files, and the superseded in-tree `plugin/` copy does not include the audio tool.

The in-tree [`plugin/`](plugin/) directory is a snapshot of the same plugin and is **superseded** by `assetrizz-hermes`. Prefer the standalone repo for installs, issues and catalog pins; full notes are in the [plugin README](https://github.com/mojomast/assetrizz-hermes#readme). The scene JSON for the example below is at [`docs/example-scene.json`](docs/example-scene.json).

An example scene composed from real `pixel_32` tiles, trees, a roadside inn, a ranger and a hare:

<p align="center">
  <img src="docs/example-scene.png" alt="Example assetrizz scene: a pixel_32 meadow path with an inn, trees, a ranger and a hare" width="640">
</p>

## Generation pipeline

The generator lives in [`pipeline/`](pipeline/), and a longer walkthrough is in [`pipeline/PIPELINE.md`](pipeline/PIPELINE.md). In the live working tree the database sat beside the scripts and accepted files were written under `library/`; this repository ships the accepted library under `assets/` and the catalog under `db/`.

**Style packs** in `pipeline/style_packs.json` lock a `style_prefix`, palette, light direction, typical sizes, and a chroma key of `#FF00FF`. Sheets (4×4 for small items, 2×2 for larger ones, plus turnarounds and VFX) are generated as one image and sliced on ingest. Tiles, backgrounds, buildings, trees and other large subjects stay singles.

**Workers** claim and ingest work for one shard:

```bash
nice -n 15 python3 pipeline/worker.py --shard N --shards 4
```

Real flags, from `worker.py`:

| Flag | Default | Role |
|---|---|---|
| `--shard` | required | 0-based shard index |
| `--shards` | `4` | Total shard count; every worker must use the same value |
| `--claim` | `4` | How many pending batches to claim |
| `--worker-id` | `shard-{N}` | Worker label stored on the claim; defaults to `shard-` plus `--shard` |
| `--lease-min` | `30` | Claim lease in minutes |
| `--no-ingest` | off | Claim only; do not ingest |
| `--no-claim` | off | Ingest only; do not claim |

A worker first ingests any finished images in its staging directory (`work/shard-N/raw/{batch_id}.png` by default), then claims pending batches where `COALESCE(queue_pos, batch_index) % shards == shard`. Claims run in a `BEGIN IMMEDIATE` transaction, so overlapping shard splits stay safe. Stale leases are returned to `pending` on the next worker start. Do not change `--shards` mid-run.

Generation is done on a flat magenta `#FF00FF` background, with no ground plane. After a sheet or single lands in `raw/`, rerun the same worker command to ingest it. `ingest.py` can also be run on its own (`--shard`, `--shards`, `--staging`, `--worker-id`).

**Post-process** (`process.py`) uses only Pillow and numpy. It chroma-keys magenta (or a uniform corner colour), trims, fits the canvas, nearest-neighbour scales and palette-snaps pixel packs, writes thumbnails, extracts a palette, dedupes by dHash, and flags QA problems such as empty images, checkerboards or leftover magenta.

**Riggable characters** use the same queue with four extra batch kinds, handled by `rig_ingest.py` (Pillow, numpy and SQLite only):

| Batch kind | Input | What ingest does |
|---|---|---|
| `rig_body` | 9:16 front-facing A-pose character | Chroma-key and despill, normalize to `887×1774`, detect joints and sockets from the silhouette, slice modular parts and sleeve strips, write `rig.json` and a head crop reference |
| `rig_expr` | 1:1 2×2 expression sheet (blink, AH, OO, EE), conditioned on the head crop | Sub-pixel registration, outside-mouth SSIM face-lock check, extract the delta patches, then a dry-run QA gate that writes `VALIDATION.json` |
| `rig_accessory` | 2×2 accessory sheet on `#FF00FF` | Chroma-key and trim into socket-tagged PNGs |
| `rig_clothing` | 9:16 pose-locked A-pose garment on `#FF00FF` | Chroma-key and fit to an `887×1774` overlay |

The character specs were queued by `append_rig_characters.py`, `append_rig_characters_2000.py`, `append_rig_nonhumans.py` and `append_rig_wardrobe_expansion.py`. `build_gallery_assets.py` then exports every QA-passing character, all accessories and all clothing to WebP under `gallery/` and writes `gallery/data/catalog.json`.

**Search and preview tools** (flags from the scripts):

```bash
# CLI search (JSON out). --category accepts the original eight categories listed above.
python3 pipeline/query.py "health potion" --category icons --style pixel_32 --alpha
python3 pipeline/query.py --tileable --category tiles --style pixel_16bit
python3 pipeline/query.py --stats

# Read-only HTTP search, default 127.0.0.1:8790
python3 pipeline/serve.py --host 127.0.0.1 --port 8790
# GET /search?q=sword&category=icons&style=pixel_32&alpha=true

# Read-only live gallery, default 127.0.0.1:8792
python3 pipeline/gallery.py --host 127.0.0.1 --port 8792
```

`gallery.py` in this snapshot still points at the live working tree (`/workspace/game-assets`). Use it there, or browse `assets/` and the restored database directly. For riggable characters, serve the repo and open `gallery/` instead.

### Adding styles and categories

New looks and new subject matter are appended to a live queue; existing rows are not rewritten.

1. Define the pack in `pipeline/style_packs.json`: title, description, style prefix, palette, sizes for each category, light, outline and chroma key.
2. Add its id to the append script you intend to run. `append_styles.py` reads `NEW_STYLE_IDS` (the second wave of eight packs). `append_styles_wave3.py` appends the third wave. `append_categories.py` reads `NEW_CATEGORIES` (vehicles, buildings, furniture, foliage, creatures, portraits, weapons, decals, markers, terrain).
3. Dry-run, then write:

```bash
python3 pipeline/append_styles.py --dry-build
python3 pipeline/append_categories.py --dry-build
```

Both scripts (and the wave-3 style script) also accept `--skip-backup` if a SQLite backup has already been taken. Without that flag they back up the database before inserting. `build_specs.py` is a no-op if batches already exist, so it will not wipe a live queue.

## Asset metadata

Each accepted static asset has a row in the `assets` table (`status = 'ok'`) and a matching line in `assets/manifest.jsonl`. Prompts are kept in the database but left out of the manifest. Manifest fields:

| Field | Contents |
|---|---|
| `slug` | Stable id, e.g. `pixel_32/icons/weapon/iron_sword_plain` |
| `path` | Repo-relative PNG path, e.g. `assets/pixel_32/icons/weapon/iron_sword_plain.png` |
| `category` / `subcategory` / `subject` | Taxonomy |
| `style_pack` | One of the 23 pack ids |
| `tags` | JSON array of searchable tags |
| `description` | Short English description |
| `width` / `height` | Pixel size |
| `tileable` | `1` if the image is meant to tile, else `0` |
| `pivot` | JSON object like `{ "x": 0.5, "y": 0.5 }`, in 0–1 coordinates |
| `frame_info` | Sheet or single metadata (batch, grid, cell, source size) |
| `license` | `original, generated for Kyle Durepos` |
| `sha256` | Content hash of the PNG |
| `palette` | Extracted hex colours |

The database also stores the prompt, negative prompt, style prefix, thumbnail path, perceptual hash, QA notes, batch and spec ids, and the queue tables (`specs`, `batches`, `claims`). FTS5 is indexed over `slug`, `description`, `tags`, `subject`, `category`, `subcategory` and `style_pack`.

Each riggable character in `gallery/data/catalog.json` has an `id`, `name`, `group`, `body_type`, `skin` tone, `theme` and `tags`; accessories and clothing entries carry their `slot`, size and WebP path.

## Roadmap

- [x] **Hermes plugin**: lives in [mojomast/assetrizz-hermes](https://github.com/mojomast/assetrizz-hermes) (`v0.1.0`); the in-tree `plugin/` copy is superseded but kept
- [x] **Riggable Character Studio** on GitHub Pages
- [x] **Release-hosted PNG packs**: the full-resolution riggable PNG packs are on the [`v1.0.0-png-packs` release](https://github.com/mojomast/assetrizz/releases/tag/v1.0.0-png-packs)
- [ ] Live verification of the Hermes plugin on a Hermes Desktop host, then an authorized catalog pin

## License and originality

assetrizz, including its assets, database and code, is released under the [MIT License](LICENSE). Copyright (c) 2026 Kyle Durepos.

Every asset in this library, static or riggable, is an original generated work made for Kyle Durepos. The license field on each database row and manifest line is:

```
original, generated for Kyle Durepos
```

Do not prompt for, imitate, or include real people, trademarks, logos, real flags, or copyrighted characters from existing games, films, or comics. Portraits and characters in this library are invented. Style packs that evoke a period or medium (ukiyo-e, art deco, 8-bit, and so on) are original looks, not copies of a specific print, artist, or console library.

See [`pipeline/LICENSE.txt`](pipeline/LICENSE.txt) for the full note. Raw model output may have limited copyright protection in some jurisdictions; selection, prompting, post-processing, cataloguing, and arrangement are part of the project workflow.
