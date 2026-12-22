<p align="center">
  <img src="docs/banner.jpg" alt="assetrizz — an original 2D game asset library" width="100%">
</p>

# assetrizz

A searchable library of **14,641 original 2D game assets** in **23 consistent style packs** and **18 categories**, plus the pipeline that built it.

[![Live Character Gallery](https://img.shields.io/badge/Live%20Gallery-1%2C932%20Riggable%20Characters-f5b301)](https://mojomast.github.io/assetrizz/)
[![assets](https://img.shields.io/badge/assets-14%2C641-brightgreen)](#style-gallery)
[![styles](https://img.shields.io/badge/styles-23-blue)](#style-gallery)
[![categories](https://img.shields.io/badge/categories-18-blueviolet)](#whats-inside)
[![license](https://img.shields.io/badge/license-MIT-informational)](LICENSE)

Every image is original, generated for Kyle Durepos, and tagged for search. No real people, no logos, and no trademarked or copyrighted characters.

- [Riggable Character System & Interactive Gallery](#riggable-character-system--interactive-gallery-)
- [Download Full-Resolution PNG Packs](#download-full-resolution-png-packs)
- [Why it's awesome](#why-its-awesome)
- [What's inside](#whats-inside)
- [Style gallery](#style-gallery)
- [Quick start: use the assets](#quick-start-use-the-assets)
- [Hermes plugin: search and compose](#hermes-plugin-search-and-compose)
- [Generate your own: the pipeline](#generate-your-own-the-pipeline)
- [Adding styles and categories](#adding-styles-and-categories)
- [Asset metadata](#asset-metadata)
- [Roadmap](#roadmap)
- [License and originality](#license-and-originality)

## Riggable Character System & Interactive Gallery 🦆

**[👉 Launch the Live Interactive Character Studio on GitHub Pages](https://mojomast.github.io/assetrizz/)**

Browse, search, animate, and dynamically kitbash **1,932 QA-passing riggable 2D characters** right in your browser — with **18 granular body-part slots** you can individually lock, swap, or randomize, **580 socket-aligned accessories**, **359 clothing packs**, **13 lip-sync delta visemes**, and **5 deterministic animations** (`idle`, `walk`, `wave`, `speaking`, `typing`).

<p align="center">
  <img src="docs/cast_and_wardrobe_examples.jpg" alt="AssetRizz riggable cast, body types, accessories, and wardrobe examples" width="100%">
</p>
<p align="center">
  <img src="docs/nonhuman_examples.jpg" alt="AssetRizz robots, monsters, aliens, fantasy, and beastfolk riggable characters" width="100%">
</p>

### Cast & Wardrobe Breakdown

| Asset Set | Count | Highlights |
|---|---:|---|
| **QA-Passing Characters** | **1,932** | 1,566 humans + 96 robots + 84 monsters + 92 aliens + 93 fantasy & beastfolk across **8 body types** (`average`, `athletic`, `broad`, `petite`, `plus-size`, `slim`, `stocky`, `tall`) |
| **Granular Rig Slots** | **18** | `head` (+ 13 viseme deltas), `body`, left/right `shoulder_cap`, `sleeve`, `upper_arm`, `forearm`, `hand`, `thigh`, `shin`, `foot` |
| **Accessories** | **580** | Socket-aligned across `head_top` (140), `eyes` (96), `back` (96), `right_hand_prop` (88), `neck_acc` (84), `left_hand_prop` (76) |
| **Clothing Packs** | **359** | `top` (166), `outfit` (68), `bottom` (65), `shoes` (60) aligned to the `887×1774` puppet canvas |
| **Animations** | **5** | `idle`, `walk`, `wave`, `speaking` (auto lip-sync visemes), `typing` (desk + keyboard + tinted hands) |

### Interactive Web Studio Features (`gallery/`)

- **Instant Keyword Search & Filters:** Search across IDs, themes, professions, species, and tags (`robot`, `lich`, `tall`, `alien`, `mothman`, `raccoonfolk`, `workwear`, etc.), filter by category pill or body type.
- **Granular Part Locking & Randomization:** Lock or roll any of the 18 body parts individually, toggle **L/R Symmetry**, or use quick group locks (`Arms`, `Legs`, `Head+Torso`) while randomizing unlocked parts.
- **Live 60fps HTML5 Canvas Puppet Renderer:** Exact JavaScript port of `assets/_rig_shared/rig.py` (two-bone IK, Bezier sleeve deformation, delta viseme compositing, socket snapping) with speed control, expression override, background switcher, transparent PNG export, shareable URL hash, and one-click `kitbash.py` CLI copy.

### Using the Riggable Characters Locally (Python Runtime)

The self-contained rig runtime lives in `assets/_rig_shared/` (dependencies: `Pillow` and `numpy`).

#### 1. Render a single frame or full animation pack (`render_pack.py`)

```bash
# Render all 5 animations (idle, walk, wave, speaking, typing) for a character pack
python3 assets/_rig_shared/render_pack.py \
  --rig gallery/assets/characters/rigchar_2001_tall_robot_service_butler \
  --out ./renders/butler
```

#### 2. Mix & match body parts by socket (`kitbash.py`)

`kitbash.py` snap-aligns heads, arms, legs, and shoes at their explicit `rig.json` socket coordinates (`neck_socket`, `left/right_shoulder_socket`, `left/right_hip_socket`, `left/right_ankle_socket`), automatically tints hands to match skin tone, and validates the composed rig:

```bash
python3 assets/_rig_shared/kitbash.py \
  --torso assets/riggable_puppet/characters/rigchar_001_average_workwear \
  --head  assets/riggable_puppet/characters/rigchar_2101_plussize_monster_mothman \
  --arms  assets/riggable_puppet/characters/rigchar_2001_tall_robot_service_butler \
  --legs  assets/riggable_puppet/characters/rigchar_002_athletic_tailored \
  --shoes assets/riggable_puppet/characters/rigchar_2305_tall_beastfolk_raccoonfolk \
  --out   ./custom_rig
```

#### 3. Render programmatically with `rig.py` (including accessories)

```python
import sys
sys.path.insert(0, "assets/_rig_shared")
from rig import Rig

rig = Rig("gallery/assets/characters/rigchar_2001_tall_robot_service_butler")
frame, meta = rig.render(
    "wave",
    t=0.45,
    size=(720, 1080),
    extra_accessories=[
        {"path": "gallery/assets/accessories/aviator_sunglasses_eyes.webp", "socket": "eyes", "scale": 0.72, "offset": [0, 0]},
        {"path": "gallery/assets/accessories/backwards_cap_head_top.webp", "socket": "head_top", "scale": 0.95, "offset": [0, -10]},
    ],
)
frame.save("butler_wave.png")
```

#### 4. `rig.json` & `VALIDATION.json` Schema

Every character pack contains a `rig.json` on an `887×1774` pixel canvas with:
- `parts`: relative image paths, bounding boxes `[x0, y0, x1, y1]`, and `[px, py]` rotation pivots for all 16 part plates
- `joints`: rest-pose skeleton coordinates (`left/right_shoulder`, `elbow`, `wrist`, `hip`, `knee`, `ankle`, `mouth`)
- `sockets`: snap points for kitbashing & accessories (`neck_socket`, `head_top`, `eyes`, `neck_acc`, `back`, `left/right_hand_prop`, etc.)
- `head_deltas`: 12 compact delta patches (`blink`, `talk_a`, `talk_e`, `talk_ee`, `talk_l`, `talk_o`, `talk_u`, `talk_f`, `talk_s`, `talk_ch`, `talk_m`, `talk_blink`) composited over the neutral head silhouette
- `VALIDATION.json`: automated QA gate verifying zero arm-length IK error, zero edge clipping, zero detached alpha islands, and zero typing-hand out-of-bounds frames (all **1,932** characters in `gallery/` pass with `"ok": true`).


### Download Full-Resolution PNG Packs

The repository already ships **native-resolution `887x1774` WebP parts** for the gallery under `gallery/assets/` (~673 MB), which is all the web studio and most rendering needs.

The **full-resolution PNG packs (~5.1 GB)**, including the original sheets, part plates, `rig.json`, and `VALIDATION.json` for every character, accessory, and clothing pack, are hosted on the [**v1.0.0-png-packs** GitHub Release](https://github.com/mojomast/assetrizz/releases/tag/v1.0.0-png-packs). They are too large for normal git history (GitHub caps a single push at 2 GB), so they live on the release as five `.tar.gz` archives, each well under GitHub's 2 GiB per-file limit, plus a `SHA256SUMS.txt`.

| Archive | Size | Contents |
|---|---:|---|
| `riggable-puppet-accessories-and-clothing.tar.gz` | 484 MB | `assets/riggable_puppet/accessories/` and `clothing/` (939 files) |
| `riggable-puppet-nonhumans.tar.gz` | 844 MB | 365 non-human character packs: robots, monsters, aliens, fantasy & beastfolk (12,410 files) |
| `riggable-puppet-humans-part1.tar.gz` | 1.29 GB | 581 human packs, `_smoke_kitbash_12` through `rigchar_0583_...` (19,705 files) |
| `riggable-puppet-humans-part2.tar.gz` | 1.29 GB | 578 human packs, `rigchar_0584_...` through `rigchar_1324_...` (19,359 files) |
| `riggable-puppet-humans-part3.tar.gz` | 1.29 GB | 569 human packs, `rigchar_1325_...` through `rigchar_2382_...` (19,199 files) |

Together they restore all **71,612 files** (2,093 character directories) under `assets/riggable_puppet/`.

**One-line install** (Python 3.8+ standard library only; works on Windows, macOS, and Linux). Run from the repo root; the script downloads each archive, verifies its SHA-256 checksum, and extracts it into `assets/riggable_puppet/`:

```bash
python3 scripts/download_packs.py
# or, on macOS/Linux/Git Bash:
./scripts/download_packs.sh
```

Useful options:

```bash
python3 scripts/download_packs.py --list              # show the archives, sizes, and checksums
python3 scripts/download_packs.py --only nonhumans    # just the non-human characters
python3 scripts/download_packs.py --only accessories  # just accessories + clothing
python3 scripts/download_packs.py --only humans       # all three human parts
python3 scripts/download_packs.py --only humans-part2 # one human part
python3 scripts/download_packs.py --keep-archives     # keep the .tar.gz files in .assetrizz_pack_downloads/
python3 scripts/download_packs.py --dest /path/to/assetrizz
```

`--only PATTERN` matches archive filenames (case-insensitive) and can be repeated. Allow about 5.2 GB of free disk space for the full set (a little more with `--keep-archives`). `assets/riggable_puppet/` is git-ignored, so downloaded packs never show up as changes.

Manual download, if you prefer: grab the archives from the [release page](https://github.com/mojomast/assetrizz/releases/tag/v1.0.0-png-packs), check them with `sha256sum -c SHA256SUMS.txt` (Linux) or `shasum -a 256 -c SHA256SUMS.txt` (macOS), then extract each one from the repository root, e.g. `tar -xzf riggable-puppet-nonhumans.tar.gz`.

## Why it's awesome

- **Original and tagged.** All 14,641 accepted assets are generated works, each with a slug, description, tags, palette, and SHA-256. Nothing here is scraped from an existing game.
- **A locked style-pack system.** Twenty-three packs share the same categories and naming, so a health potion or a floor tile exists in many looks without mixing visual languages. Each pack pins a style prefix, palette, light direction, and chroma key.
- **Production-ready sprites.** Assets are transparent PNGs. Tiles carry a `tileable` flag; sprites carry a pivot. Pixel packs are snapped to their palette and grid.
- **A real catalog, not just a folder dump.** The SQLite database includes an FTS5 index over slugs, descriptions, tags, subjects and categories. `assets/manifest.jsonl` is a portable, one-object-per-line copy of the same accepted-asset metadata.
- **A queue that scales.** The generator is a sharded, lease-based queue. Workers claim batches with `BEGIN IMMEDIATE` so many can run in parallel without overlapping work.

## What's inside

```
assetrizz/
├── README.md
├── docs/banner.jpg
├── docs/example-scene.png      # composed sample (see the Hermes plugin)
├── assets/
│   ├── manifest.jsonl          # one JSON object per accepted asset
│   ├── stats.json              # counts by style and category
│   ├── contact_sheets/         # milestone-1000, 2000, 3000, 14000
│   └── <style>/<category>/<subcategory>/<name>.png
├── db/
│   ├── assets.db.xz            # compressed catalog (4.7 MB)
│   └── restore.sh              # writes db/assets.db (gitignored)
├── plugin/                     # in-tree copy of the Hermes plugin (superseded — use mojomast/assetrizz-hermes)
└── pipeline/                   # style packs, queue, ingest, search, gallery
    ├── style_packs.json
    ├── PIPELINE.md
    ├── db.py
    ├── worker.py
    ├── ingest.py
    ├── process.py
    ├── query.py
    ├── serve.py
    ├── gallery.py
    ├── append_styles.py
    ├── append_styles_wave3.py
    ├── append_categories.py
    └── ...
```

**14,641 accepted PNGs** across the 18 categories below. Paths in the database and manifest are repo-relative (`assets/...`). Thumbnail paths (`thumbs/...`) refer to the original pipeline tree and are not shipped in this repository.

| Category | What's in it | Count |
|---|---|---:|
| `icons` | Weapons, armor, potions, food, tools, valuables, misc | 3,548 |
| `tiles` | Floor and wall tiles, often tileable | 1,004 |
| `props` | World objects | 550 |
| `characters` | Characters, including 2×2 turnarounds | 1,097 |
| `enemies` | Hostile creatures | 931 |
| `ui` | Interface widgets and frames | 673 |
| `vfx` | Effects, including 4-frame sheets | 1,022 |
| `backgrounds` | 16:9 plates and parallax layers | 525 |
| `vehicles` | Mounts and craft | 241 |
| `buildings` | Exteriors | 131 |
| `furniture` | Interior furnishings | 669 |
| `foliage` | Plants and trees | 672 |
| `creatures` | Non-hostile animals | 636 |
| `portraits` | Original busts; no real people | 444 |
| `weapons` | Full-size sprites, not icons | 247 |
| `decals` | Blood-free stains and prints | 979 |
| `markers` | Map and world-map pins | 1,142 |
| `terrain` | Rocks, cliffs, bridges | 130 |
| **Total** |  | **14,641** |

Milestone contact sheets live in [`assets/contact_sheets/`](assets/contact_sheets/).

## Style gallery

Counts are from [`assets/stats.json`](assets/stats.json). The sample images are real files in `assets/`.

| id | Name | Look | Count | Samples |
|---|---|---|---:|---|
| `pixel_16bit` | 16-bit pixel | SNES-era 16-color pixel art, hard 1px outlines | 882 | <img src="assets/pixel_16bit/icons/potion/health_potion_plain.png" alt="health potion plain" width="72">&nbsp;<img src="assets/pixel_16bit/tiles/floor/stone_floor_base.png" alt="stone floor base" width="72">&nbsp;<img src="assets/pixel_16bit/props/object/gravestone_plain.png" alt="gravestone plain" width="72"> |
| `pixel_32` | 32px pixel | Richer 32-color pixel art | 872 | <img src="assets/pixel_32/icons/weapon/iron_sword_plain.png" alt="iron sword plain" width="72">&nbsp;<img src="assets/pixel_32/tiles/floor/stone_floor_base.png" alt="stone floor base" width="72">&nbsp;<img src="assets/pixel_32/props/object/boulder_plain.png" alt="boulder plain" width="72"> |
| `hand_painted_fantasy` | Hand-painted fantasy | Painterly high fantasy | 849 | <img src="assets/hand_painted_fantasy/icons/weapon/iron_sword_plain.png" alt="iron sword plain" width="72">&nbsp;<img src="assets/hand_painted_fantasy/tiles/floor/stone_floor_base.png" alt="stone floor base" width="72">&nbsp;<img src="assets/hand_painted_fantasy/props/object/crystal_formation_plain.png" alt="crystal formation plain" width="72"> |
| `flat_vector_ui` | Flat vector UI | Clean geometric UI | 937 | <img src="assets/flat_vector_ui/icons/weapon/iron_sword_plain.png" alt="iron sword plain" width="72">&nbsp;<img src="assets/flat_vector_ui/tiles/floor/stone_floor_base.png" alt="stone floor base" width="72">&nbsp;<img src="assets/flat_vector_ui/props/object/crystal_formation_plain.png" alt="crystal formation plain" width="72"> |
| `lowpoly_render` | Low-poly render look | Faceted studio-style low-poly render | 868 | <img src="assets/lowpoly_render/icons/weapon/iron_sword_plain.png" alt="iron sword plain" width="72">&nbsp;<img src="assets/lowpoly_render/tiles/floor/stone_floor_base.png" alt="stone floor base" width="72">&nbsp;<img src="assets/lowpoly_render/props/object/crystal_formation_plain.png" alt="crystal formation plain" width="72"> |
| `dark_scifi` | Dark sci-fi | Gunmetal with restrained neon | 883 | <img src="assets/dark_scifi/icons/weapon/iron_sword_plain.png" alt="iron sword plain" width="72">&nbsp;<img src="assets/dark_scifi/tiles/floor/stone_floor_base.png" alt="stone floor base" width="72">&nbsp;<img src="assets/dark_scifi/props/object/clay_vase_plain.png" alt="clay vase plain" width="72"> |
| `cozy_cartoon` | Cozy cartoon | Warm, rounded cottagecore cartoon | 854 | <img src="assets/cozy_cartoon/icons/weapon/iron_sword_plain.png" alt="iron sword plain" width="72">&nbsp;<img src="assets/cozy_cartoon/tiles/floor/stone_floor_base.png" alt="stone floor base" width="72">&nbsp;<img src="assets/cozy_cartoon/props/object/cauldron_plain.png" alt="cauldron plain" width="72"> |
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
|  |  |  | **14,641** |  |

## Quick start: use the assets

Browse the folders, or search the catalog.

**Browse.** Assets are at `assets/<style_pack>/<category>/<subcategory>/<name>.png`. For example, `assets/pixel_32/icons/weapon/iron_sword_plain.png`.

**Restore the database** (once, from the repo root):

```bash
bash db/restore.sh
```

That decompresses `db/assets.db.xz` to `db/assets.db` and leaves the `.xz` in place. The uncompressed file is gitignored. If `db/assets.db` already exists, the script stops without overwriting it.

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

**Or use the manifest** with `jq` — no database restore required:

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


## Hermes plugin: search and compose

The Hermes plugin now lives in its own repository: **[mojomast/assetrizz-hermes](https://github.com/mojomast/assetrizz-hermes)** (tag [v0.1.0](https://github.com/mojomast/assetrizz-hermes/releases/tag/v0.1.0)). The agent searches this library’s catalog and composes scenes; you can watch the current scene in a dark Desktop pane. A 4.7 MB compressed catalog is bundled with the plugin, so search works after install. Asset fetches stay pinned to **this** repo’s tag `v0.1.0` (commit `05339c228f55ac95ad21b5c947db0c6e36207cd4`).

```bash
hermes plugins install mojomast/assetrizz-hermes
```

**Asset modes:** `on_demand` (default) fetches a single pinned, SHA-256-verified PNG from GitHub raw when you place, render, or preview it; `local` uses a library you download once (full tree or chosen style packs) into a directory you pick; `offline` never touches the network and needs the file on disk. Bulk downloads are user-initiated only — click **Download library** in the pane or run `python -m assetrizz_plugin.cli`. That is not a model tool.

The in-tree [`plugin/`](plugin/) directory is kept as a snapshot of the same plugin and is **superseded** by `assetrizz-hermes`. Prefer the standalone repo for installs, issues, and catalog pins. Full notes are in the [plugin README](https://github.com/mojomast/assetrizz-hermes#readme). Scene JSON for the example below is at [`docs/example-scene.json`](docs/example-scene.json).

An example scene composed from real `pixel_32` tiles, trees, a roadside inn, a ranger, and a hare:

<p align="center">
  <img src="docs/example-scene.png" alt="Example assetrizz scene: a pixel_32 meadow path with an inn, trees, a ranger and a hare" width="640">
</p>

## Generate your own: the pipeline

The generator lives in `pipeline/`. A longer walkthrough is in [`pipeline/PIPELINE.md`](pipeline/PIPELINE.md). In the live working tree the database sat beside the scripts and accepted files were written under `library/`; this repository ships the accepted library under `assets/` and the catalog under `db/`.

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

A worker first ingests any finished images in its staging dir (`work/shard-N/raw/{batch_id}.png` by default), then claims pending batches where `COALESCE(queue_pos, batch_index) % shards == shard`. Claims run in a `BEGIN IMMEDIATE` transaction, so overlapping shard splits stay safe. Stale leases are returned to `pending` on the next worker start. Do not change `--shards` mid-run.

Generation is done on a flat magenta `#FF00FF` background, with no ground plane. After a sheet or single lands in `raw/`, rerun the same worker command to ingest it. `ingest.py` can also be run on its own: `--shard`, `--shards`, `--staging`, `--worker-id`.

**Post-process** (`process.py`) is Pillow/numpy only. It chroma-keys magenta (or a uniform corner), trims, fits the canvas, nearest-neighbour scales and palette-snaps pixel packs, writes thumbs, extracts a palette, dHash-dedupes, and flags QA problems such as empty images, checkerboards, or leftover magenta.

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

`gallery.py` in this snapshot is still pointed at the live working tree (`/workspace/game-assets`). Use it there, or browse `assets/` and the restored database directly.

## Adding styles and categories

New looks and new subject matter are appended to a live queue; existing rows are not rewritten.

1. Define the pack in `pipeline/style_packs.json` — title, description, style prefix, palette, sizes for each category, light, outline, and chroma key.
2. Add its id to the append script you intend to run. `append_styles.py` reads `NEW_STYLE_IDS` (the second wave of eight packs). `append_styles_wave3.py` appends the third wave. `append_categories.py` reads `NEW_CATEGORIES` (vehicles, buildings, furniture, foliage, creatures, portraits, weapons, decals, markers, terrain).
3. Dry-run, then write:

```bash
python3 pipeline/append_styles.py --dry-build
python3 pipeline/append_categories.py --dry-build
```

Both scripts (and the wave-3 style script) also accept `--skip-backup` if a SQLite backup has already been taken. Without that flag they back up the database before inserting. `build_specs.py` is a no-op if batches already exist, so it will not wipe a live queue.

## Asset metadata

Each accepted asset has a row in `assets` (status `ok`) and a matching line in `assets/manifest.jsonl`. Prompts are kept in the database but omitted from the manifest. Fields in the manifest:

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

The database also stores prompt, negative, style prefix, thumbnail path, phash, QA notes, batch and spec ids, and queue tables (`specs`, `batches`, `claims`). FTS5 is indexed over `slug`, `description`, `tags`, `subject`, `category`, `subcategory`, and `style_pack`.

## Roadmap

- [x] **Hermes plugin** — lives in [mojomast/assetrizz-hermes](https://github.com/mojomast/assetrizz-hermes) (`v0.1.0`); the in-tree `plugin/` copy is superseded but kept
- [ ] Live verification on a Hermes Desktop host, then an authorized catalog pin
- [ ] Release-hosted asset packs *(planned)*

## License and originality

assetrizz, including its assets, database and code, is released under the [MIT License](LICENSE). Copyright (c) 2026 Kyle Durepos.

Every asset in this library is an original generated work made for Kyle Durepos. The license field on each database row and manifest line is:

```
original, generated for Kyle Durepos
```

Do not prompt for, imitate, or include real people, trademarks, logos, real flags, or copyrighted characters from existing games, films, or comics. Portraits in this library are invented faces. Style packs that evoke a period or medium (ukiyo-e, art deco, 8-bit, and so on) are original looks, not copies of a specific print, artist, or console library.

See `pipeline/LICENSE.txt` for the full note. Raw model output may have limited copyright protection in some jurisdictions; selection, prompting, post-processing, cataloguing, and arrangement are part of the project workflow.
