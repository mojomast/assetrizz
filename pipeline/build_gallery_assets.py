#!/usr/bin/env python3
"""Export optimized WebP gallery assets + searchable catalog.json for GitHub Pages.

Reads all QA-passing characters (VALIDATION.json ok=true) from assets/riggable_puppet/characters/,
all accessories from assets/riggable_puppet/accessories/, all clothing from assets/riggable_puppet/clothing/,
and shared runtime assets from assets/_rig_shared/, writing into gallery/.
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path
from typing import Any

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
PUPPET_ROOT = REPO_ROOT / "assets" / "riggable_puppet"
SHARED_ROOT = REPO_ROOT / "assets" / "_rig_shared"
GALLERY_ROOT = REPO_ROOT / "gallery"
ASSETS_OUT = GALLERY_ROOT / "assets"
DATA_OUT = GALLERY_ROOT / "data"

# Import Rig for clean composite thumbnails
sys.path.insert(0, str(SHARED_ROOT))
from rig import Rig  # noqa: E402

PART_WEBP_QUALITY = 76
ACC_WEBP_QUALITY = 78
CLOTHING_WEBP_QUALITY = 76
THUMB_WEBP_QUALITY = 75
THUMB_SIZE = (120, 240)

ACC_SOCKET_SUFFIXES = (
    "left_hand_prop",
    "right_hand_prop",
    "head_top",
    "neck_acc",
    "eyes",
    "back",
)


def classify_character(char_id: str, rig_data: dict[str, Any]) -> tuple[str, str, list[str]]:
    """Return (group, theme, tags) for a character."""
    parts = char_id.split("_")
    body_type = rig_data.get("body_type", "average")
    clothing_tags = [str(t) for t in rig_data.get("clothing_tags", []) if t]
    display_name = rig_data.get("display_name", char_id)

    num = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else -1
    cat_tok = parts[3] if len(parts) > 3 else ""

    if num >= 2001:
        if cat_tok == "robot":
            group = "robot"
        elif cat_tok == "monster":
            group = "monster"
        elif cat_tok == "alien":
            group = "alien"
        elif cat_tok in ("fantasy", "beastfolk"):
            group = "fantasy"
        else:
            group = "fantasy"
        theme = "_".join(parts[4:]) if len(parts) > 4 else cat_tok
    elif char_id.startswith("rigchar_"):
        group = "human"
        theme = "_".join(parts[3:]) if len(parts) > 3 else (clothing_tags[0] if clothing_tags else "casual")
    else:
        group = "human"
        theme = "kitbash"

    tags_set: list[str] = []
    seen = set()

    def add_tag(t: str) -> None:
        t = t.strip().lower()
        if t and len(t) > 1 and t not in seen:
            seen.add(t)
            tags_set.append(t)

    add_tag(group)
    if cat_tok == "beastfolk":
        add_tag("beastfolk")
    add_tag(body_type)
    for ct in clothing_tags:
        add_tag(ct.replace("_", " "))
        for tok in ct.split("_"):
            add_tag(tok)
    for tok in theme.split("_"):
        add_tag(tok)
    # Extract notable words from display_name
    for word in re.findall(r"[a-zA-Z0-9-]+", display_name.lower()):
        if word not in {"the", "and", "with", "for", "build", "old", "year", "long", "short", "medium", "full", "body", "toned", "defined", "compact", "balanced", "lanky", "limbs", "figured", "fuller", "smaller", "stature", "shouldered", "muscular", "heavy"}:
            add_tag(word)

    return group, theme.replace("_", " "), tags_set[:24]


def _save_webp(src: Path, dst: Path, quality: int = PART_WEBP_QUALITY, crop_alpha: bool = False) -> tuple[int, int, list[int] | None]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(src).convert("RGBA")
    bbox = None
    if crop_alpha:
        bb = im.getchannel("A").getbbox()
        if bb:
            bbox = list(bb)
            im = im.crop(bb)
    im.save(dst, format="WEBP", quality=quality, method=4)
    return im.width, im.height, bbox


def process_character(char_dir_str: str) -> dict[str, Any] | None:
    char_dir = Path(char_dir_str)
    vf = char_dir / "VALIDATION.json"
    if not vf.exists():
        return None
    try:
        v = json.loads(vf.read_text())
    except Exception:
        return None
    if not v.get("ok"):
        return None

    rf = char_dir / "rig.json"
    if not rf.exists():
        return None
    rig_data = json.loads(rf.read_text())
    char_id = char_dir.name
    out_dir = ASSETS_OUT / "characters" / char_id
    out_dir.mkdir(parents=True, exist_ok=True)

    # Convert all PNGs inside the character pack to WebP keeping clean relative paths
    # assets/parts/body.png -> body.webp
    # assets/parts/heads/neutral.png -> heads/neutral.webp
    # assets/sleeve-left.png -> sleeve-left.webp
    def map_rel(rel: str) -> str:
        rel_clean = rel
        if rel_clean.startswith("assets/parts/"):
            rel_clean = rel_clean[len("assets/parts/"):]
        elif rel_clean.startswith("assets/"):
            rel_clean = rel_clean[len("assets/"):]
        return str(Path(rel_clean).with_suffix(".webp"))

    for png in char_dir.rglob("*.png"):
        rel = str(png.relative_to(char_dir))
        out_rel = map_rel(rel)
        _save_webp(png, out_dir / out_rel, quality=PART_WEBP_QUALITY)

    # Render clean assembled thumbnail
    try:
        rig = Rig(char_dir)
        thumb_img, _ = rig.render("idle", 0.0, size=THUMB_SIZE)
        thumb_img.save(out_dir / "thumb.webp", format="WEBP", quality=THUMB_WEBP_QUALITY, method=4)
    except Exception:
        # Fallback to body + head
        body_png = char_dir / rig_data["parts"]["body"]["path"]
        if body_png.exists():
            im = Image.open(body_png).convert("RGBA")
            im.thumbnail(THUMB_SIZE, Image.Resampling.LANCZOS)
            im.save(out_dir / "thumb.webp", format="WEBP", quality=THUMB_WEBP_QUALITY, method=4)

    # Write compact rig.json with mapped .webp paths
    compact_parts: dict[str, Any] = {}
    for pname, pspec in rig_data.get("parts", {}).items():
        entry = {
            "path": map_rel(pspec["path"]),
            "bounds": pspec["bounds"],
            "pivot": pspec["pivot"],
        }
        if "variants" in pspec:
            entry["variants"] = pspec["variants"]
        compact_parts[pname] = entry

    compact_deltas: dict[str, Any] = {}
    for vname, dinfo in rig_data.get("head_deltas", {}).items():
        compact_deltas[vname] = {
            "path": map_rel(dinfo["path"]),
            "box": dinfo["box"],
        }

    arm_cfg = dict(rig_data.get("arm_deformation", {}))
    for k in ("left_texture", "right_texture"):
        if k in arm_cfg:
            arm_cfg[k] = map_rel(arm_cfg[k])

    compact_rig = {
        "character_id": char_id,
        "display_name": rig_data.get("display_name", char_id),
        "body_type": rig_data.get("body_type", "average"),
        "skin_tone_hex": rig_data.get("skin_tone_hex", "#D9A882"),
        "canvas": rig_data.get("canvas", [887, 1774]),
        "parts": compact_parts,
        "joints": rig_data.get("joints", {}),
        "sockets": rig_data.get("sockets", {}),
        "head_deltas": compact_deltas,
        "arm_deformation": arm_cfg,
    }
    (out_dir / "rig.json").write_text(json.dumps(compact_rig, separators=(",", ":")))

    group, theme, tags = classify_character(char_id, rig_data)
    display_name = rig_data.get("display_name", char_id)
    # Clean concise label for UI cards
    short_name = display_name.split(",")[0].strip() if "," in display_name else display_name

    return {
        "id": char_id,
        "name": short_name,
        "full_name": display_name,
        "group": group,
        "body_type": rig_data.get("body_type", "average"),
        "skin": rig_data.get("skin_tone_hex", "#D9A882"),
        "theme": theme,
        "tags": tags,
    }


def process_accessory(png_str: str) -> dict[str, Any]:
    png = Path(png_str)
    stem = png.stem
    slot = "head_top"
    base_name = stem
    for s in ACC_SOCKET_SUFFIXES:
        if stem.endswith("_" + s):
            slot = s
            base_name = stem[: -(len(s) + 1)]
            break
    out_path = ASSETS_OUT / "accessories" / f"{stem}.webp"
    w, h, _ = _save_webp(png, out_path, quality=ACC_WEBP_QUALITY, crop_alpha=True)
    nice_name = base_name.replace("_", " ").title()
    tags = [t for t in base_name.lower().split("_") if t] + [slot.replace("_", " ")]
    return {
        "id": stem,
        "name": nice_name,
        "slot": slot,
        "tags": tags,
        "w": w,
        "h": h,
        "path": f"assets/accessories/{stem}.webp",
    }


def process_clothing(png_str: str) -> dict[str, Any]:
    png = Path(png_str)
    stem = png.stem
    parts = stem.split("_")
    slot = parts[0] if parts[0] in ("top", "bottom", "shoes", "outfit") else "outfit"
    # Detect body type suffix if present
    body_types = ("plus-size", "plussize", "athletic", "average", "petite", "broad", "stocky", "tall", "slim")
    body_type = "universal"
    rest = parts[1:]
    if rest and rest[-1] in body_types:
        body_type = "plus-size" if rest[-1] == "plussize" else rest[-1]
        rest = rest[:-1]
    if rest and rest[0].startswith("exp"):
        rest = rest[1:]
    nice_name = " ".join(rest).title() if rest else stem.replace("_", " ").title()
    out_path = ASSETS_OUT / "clothing" / f"{stem}.webp"
    w, h, bbox = _save_webp(png, out_path, quality=CLOTHING_WEBP_QUALITY, crop_alpha=True)
    tags = [slot, body_type] + [t.lower() for t in rest if t]
    return {
        "id": stem,
        "name": nice_name,
        "slot": slot,
        "body_type": body_type,
        "tags": tags,
        "w": w,
        "h": h,
        "bbox": bbox or [0, 0, 887, 1774],
        "path": f"assets/clothing/{stem}.webp",
    }


def export_shared() -> list[str]:
    shared_out = ASSETS_OUT / "shared"
    (shared_out / "animations").mkdir(parents=True, exist_ok=True)
    (shared_out / "props").mkdir(parents=True, exist_ok=True)
    (shared_out / "parts").mkdir(parents=True, exist_ok=True)

    anim_names = []
    for jf in sorted((SHARED_ROOT / "animations").glob("*.json")):
        shutil.copy2(jf, shared_out / "animations" / jf.name)
        anim_names.append(jf.stem)

    kb_src = SHARED_ROOT / "props" / "keyboard.png"
    if kb_src.exists():
        _save_webp(kb_src, shared_out / "props" / "keyboard.webp", quality=82, crop_alpha=True)

    th_src = SHARED_ROOT / "parts" / "typing-hand-master.png"
    if th_src.exists():
        _save_webp(th_src, shared_out / "parts" / "typing-hand-master.webp", quality=82, crop_alpha=True)

    return anim_names


def main() -> None:
    t0 = time.time()
    workers = max(2, min(os.cpu_count() or 4, 16))
    print(f"Exporting gallery assets using {workers} workers...", flush=True)

    if ASSETS_OUT.exists():
        shutil.rmtree(ASSETS_OUT)
    ASSETS_OUT.mkdir(parents=True, exist_ok=True)
    DATA_OUT.mkdir(parents=True, exist_ok=True)

    # 1. Shared
    animations = export_shared()
    print(f"Exported {len(animations)} animations + shared props.", flush=True)

    # 2. Characters
    char_dirs = sorted(str(p) for p in (PUPPET_ROOT / "characters").iterdir() if p.is_dir())
    characters: list[dict[str, Any]] = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(process_character, char_dirs, chunksize=8):
            if res is not None:
                characters.append(res)
    characters.sort(key=lambda c: c["id"])
    print(f"Exported {len(characters)} QA-passing characters in {time.time() - t0:.1f}s.", flush=True)

    # 3. Accessories
    t1 = time.time()
    acc_pngs = sorted(str(p) for p in (PUPPET_ROOT / "accessories").glob("*.png"))
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as ex:
        accessories = list(ex.map(process_accessory, acc_pngs, chunksize=8))
    accessories.sort(key=lambda a: (a["slot"], a["name"]))
    print(f"Exported {len(accessories)} accessories in {time.time() - t1:.1f}s.", flush=True)

    # 4. Clothing
    t2 = time.time()
    cl_pngs = sorted(str(p) for p in (PUPPET_ROOT / "clothing").glob("*.png"))
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as ex:
        clothing = list(ex.map(process_clothing, cl_pngs, chunksize=8))
    clothing.sort(key=lambda c: (c["slot"], c["name"]))
    print(f"Exported {len(clothing)} clothing items in {time.time() - t2:.1f}s.", flush=True)

    # 5. Catalog JSON
    catalog = {
        "version": 1,
        "stats": {
            "characters": len(characters),
            "accessories": len(accessories),
            "clothing": len(clothing),
            "animations": len(animations),
        },
        "animations": animations,
        "characters": characters,
        "accessories": accessories,
        "clothing": clothing,
    }
    cat_path = DATA_OUT / "catalog.json"
    cat_path.write_text(json.dumps(catalog, separators=(",", ":")))
    print(f"Wrote {cat_path} ({cat_path.stat().st_size / 1024:.1f} KB) in {time.time() - t0:.1f}s total.", flush=True)


if __name__ == "__main__":
    main()
