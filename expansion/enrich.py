"""Generate optional animation-aware sidecars for existing assets.

Does not modify assets/manifest.jsonl or gallery files.
"""
from __future__ import annotations

import json
from pathlib import Path

from expansion.image_qa import inspect_image, sha256_file
from expansion import LICENSE, PIPELINE_VERSION

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(ROOT))
SIDECAR_DIR = ROOT / "expansion" / "sidecars"


PROP_TARGETS = [
    {
        "slug": "cozy_cartoon/furniture/medium/dining_table_plain",
        "subject_id": "dining_table",
        "name": "Cozy cartoon dining table",
        "aliases": ["wooden dining table", "kitchen table", "restaurant table"],
        "affordances": ["placeable_on", "movable"],
        "anchors": {"surface_center": [0.50, 0.42], "front_edge": [0.50, 0.78]},
        "locations": ["dining_room", "restaurant", "kitchen"],
    },
    {
        "slug": "cozy_cartoon/props/object/wooden_chair_plain",
        "subject_id": "dining_chair",
        "name": "Cozy cartoon wooden chair",
        "aliases": ["dining chair", "side chair", "wooden seat"],
        "affordances": ["sittable", "movable"],
        "anchors": {"seat": [0.50, 0.52], "ground": [0.50, 0.96]},
        "locations": ["dining_room", "restaurant", "kitchen"],
        "states": {
            "default": "empty",
            "available": ["empty", "occupied_compatible"],
            "transitions": [{"from": "empty", "to": "occupied_compatible"}],
        },
    },
    {
        "slug": "cozy_cartoon/furniture/medium/longcase_clock_plain",
        "subject_id": "grandfather_clock",
        "name": "Cozy cartoon longcase clock",
        "aliases": [
            "grandfather clock",
            "longcase clock",
            "antique clock",
            "standing clock",
            "pendulum clock",
            "hallway clock",
            "mystery clock",
            "vintage timepiece",
        ],
        "affordances": ["usable"],
        "anchors": {"face": [0.50, 0.18], "ground": [0.50, 0.97]},
        "locations": ["hallway", "living_room", "station"],
    },
    {
        "slug": "cel_shaded_anime/furniture/small/tea_tray_plain",
        "subject_id": "serving_tray",
        "name": "Cel-shaded tea tray",
        "aliases": ["serving tray", "tea tray", "waiter tray"],
        "affordances": ["holdable", "placeable_on"],
        "anchors": {"left_hand_grip": [0.18, 0.55], "right_hand_grip": [0.82, 0.55], "surface_center": [0.50, 0.48]},
        "locations": ["restaurant", "cafe", "kitchen"],
    },
    {
        "slug": "cozy_cartoon/props/object/candle_lit",
        "subject_id": "candle",
        "name": "Cozy cartoon lit candle",
        "aliases": ["candle", "taper candle", "lit candle"],
        "affordances": ["holdable", "usable"],
        "anchors": {"wick": [0.50, 0.18], "base": [0.50, 0.92]},
        "locations": ["tavern", "dining_room", "mystery"],
        "states": {
            "default": "on",
            "available": ["on"],
            "transitions": [],
        },
    },
]

ENV_TARGETS = [
    {
        "slug": "cozy_cartoon/backgrounds/scene/tavern_interior_wide",
        "subject_id": "tavern_interior",
        "name": "Cozy cartoon tavern interior",
        "location_type": "tavern",
        "anchors": {
            "entrance": [0.08, 0.78],
            "bar": [0.48, 0.62],
            "hearth": [0.78, 0.64],
            "table_01": [0.22, 0.78],
        },
        "capacity": {"recommended_actors": 4, "background_extras": 2},
    },
    {
        "slug": "dark_scifi/backgrounds/scene/sci_fi_corridor_wide",
        "subject_id": "spaceship_corridor",
        "name": "Dark sci-fi corridor",
        "location_type": "spaceship_corridor",
        "anchors": {
            "entrance": [0.50, 0.92],
            "vanishing_point": [0.50, 0.48],
            "left_door": [0.12, 0.62],
            "right_door": [0.88, 0.62],
        },
        "capacity": {"recommended_actors": 3, "background_extras": 0},
    },
]


def _manifest_row(slug: str) -> dict:
    for line in (ROOT / "assets" / "manifest.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row["slug"] == slug:
            return row
    raise KeyError(slug)


def build_prop_sidecar(target: dict) -> dict:
    row = _manifest_row(target["slug"])
    path = ROOT / row["path"]
    info = inspect_image(path)
    sidecar = {
        "schema_version": 1,
        "id": f"{row['style_pack']}.props.{target['subject_id']}.01",
        "subject_id": target["subject_id"],
        "version": "1.0.0",
        "name": target["name"],
        "description": row["description"],
        "category": row["category"],
        "subcategory": row["subcategory"],
        "style_pack": row["style_pack"],
        "tags": row["tags"],
        "aliases": target["aliases"],
        "source_path": row["path"],
        "source_slug": row["slug"],
        "content_fingerprint": sha256_file(path),
        "creation_method": "existing_library_enrichment",
        "generation_pipeline_version": PIPELINE_VERSION,
        "license": row.get("license") or LICENSE,
        "attribution": "Kyle Durepos",
        "originality_status": "original",
        "review_status": "pending",
        "image": {
            "width": info["width"],
            "height": info["height"],
            "format": "PNG",
            "color_space": "sRGB",
            "has_alpha": info["has_alpha"],
            "alpha_bbox": info["alpha_bbox"],
            "original_canvas": [info["width"], info["height"]],
            "cropped_size": info["cropped_size"],
            "transparent_padding": info["transparent_padding"],
        },
        "geometry": {
            "measured": True,
            "pivot": [row["pivot"]["x"], row["pivot"]["y"]],
            "ground_contact": [0.5, 1.0],
            "visual_center": [0.5, 0.5],
            "preferred_display_px": max(info["width"], info["height"]),
            "min_useful_display_px": 64,
            "max_recommended_scale": 2.0,
            "orientation": "three_quarter",
            "facing": "front",
            "perspective": "three_quarter",
            "camera_angle": "eye_level",
            "tileable": bool(row.get("tileable")),
            "mirror_safe": False,
            "rotation_safe": False,
        },
        "placement": {
            "surface": "floor" if "chair" in target["subject_id"] or "clock" in target["subject_id"] else "table",
            "pivot": [row["pivot"]["x"], row["pivot"]["y"]],
        },
        "semantic": {
            "object_identity": target["subject_id"],
            "locations": target["locations"],
            "suggested_substitutes": [],
            "incompatible_uses": ["do_not_substitute_unrelated_fantasy_weapons"],
        },
        "locations": target["locations"],
        "affordances": target["affordances"],
        "anchors": target["anchors"],
        "mirror_safe": False,
    }
    if "states" in target:
        sidecar["states"] = target["states"]
    if sidecar["content_fingerprint"] != row["sha256"]:
        raise ValueError(f"fingerprint mismatch for {row['slug']}")
    return sidecar


def build_environment_sidecar(target: dict) -> dict:
    row = _manifest_row(target["slug"])
    path = ROOT / row["path"]
    info = inspect_image(path)
    # Fix accidental space in one authored key if present.
    anchors = {k.strip(): v for k, v in target["anchors"].items()}
    return {
        "schema_version": 1,
        "id": f"{row['style_pack']}.{target['subject_id']}.01",
        "subject_id": target["subject_id"],
        "version": "1.0.0",
        "name": target["name"],
        "category": "backgrounds",
        "subcategory": row["subcategory"],
        "style_pack": row["style_pack"],
        "source_path": row["path"],
        "source_slug": row["slug"],
        "content_fingerprint": sha256_file(path),
        "license": row.get("license") or LICENSE,
        "review_status": "pending",
        "width": info["width"],
        "height": info["height"],
        "location_type": target["location_type"],
        "era": "timeless_illustrated",
        "genre": ["television", "animation"],
        "time_of_day": "interior_practical",
        "weather": "none",
        "capacity": target["capacity"],
        "geometry": {
            "measured": False,
            "horizon_y": 0.48,
            "floor_plane_y": 0.70,
            "camera_height": "eye_level",
            "perspective": "one_point",
            "walkable_polygon": [[0.08, 0.68], [0.92, 0.68], [0.96, 0.96], [0.04, 0.96]],
            "restricted_polygons": [],
        },
        "anchors": anchors,
        "staging": {
            "standing": {"center": [0.50, 0.82]},
            "seated": {"table_01": [0.24, 0.80]},
            "entrances": {"main": anchors.get("entrance", [0.10, 0.80])},
            "exits": {"main": anchors.get("entrance", [0.10, 0.80])},
            "interactions": {},
        },
        "camera_presets": ["establishing_wide", "medium", "reaction"],
        "recommended_framing": "leave lower third clear for titles",
        "actor_scale_by_depth": [{"y": 0.70, "scale": 0.72}, {"y": 0.90, "scale": 1.0}],
        "safe_title_region": [0.08, 0.04, 0.92, 0.18],
        "safe_subtitle_region": [0.10, 0.86, 0.90, 0.96],
        "lighting": {
            "time": "interior",
            "temperature": "warm" if "tavern" in target["subject_id"] else "cool",
            "direction": "upper_left",
            "dominant_palette": row.get("palette", [])[:6],
        },
        "ambience": ["room_tone"],
        "variants": ["default"],
        "notes": "Geometry is estimated from the plate, not surveyed from a production layout. Furniture is baked into the existing scene.",
    }


def build_layered_sidecar() -> dict:
    preview = "assets/dark_scifi/backgrounds/scene/sci_fi_corridor_wide.png"
    layers = []
    roles = [
        ("sky", "assets/dark_scifi/backgrounds/parallax/night_town_sky_sky.png", 0, 0.1, 0.2),
        ("distant_background", "assets/dark_scifi/backgrounds/parallax/night_town_far_far.png", 1, 0.3, 0.4),
        ("far_architecture", "assets/dark_scifi/backgrounds/parallax/night_town_mid_mid.png", 2, 0.6, 0.7),
        ("occlusion", "assets/dark_scifi/backgrounds/parallax/night_town_near_near.png", 3, 0.9, 1.1),
    ]
    # Use corridor-compatible star/sky if night town is thematically wrong; keep paths real.
    # Prefer sci-fi star field as flattened preview companion, but existing parallax files are night town.
    for role, path, order, depth, parallax in roles:
        layers.append(
            {
                "id": f"dark_scifi.night_town.{role}",
                "role": role,
                "image_path": path,
                "normalized_offset": [0.0, 0.0],
                "draw_order": order,
                "depth": depth,
                "parallax_multiplier": parallax,
                "opacity": 1.0,
                "blend_mode": "normal",
                "visibility": True,
                "tileable": False,
                "has_true_alpha": False,
            }
        )
    return {
        "schema_version": 1,
        "id": "dark_scifi.night_town.layers.01",
        "environment_id": "dark_scifi.spaceship_corridor.01",
        "style_pack": "dark_scifi",
        "flattened_preview": preview,
        "flattened_preview_slug": "dark_scifi/backgrounds/scene/sci_fi_corridor_wide",
        "review_status": "pending",
        "notes": "Existing parallax files are fully opaque plates, not true transparent layers. This sidecar records the current stack and flags that limitation.",
        "layers": layers,
    }


def write_sidecars() -> list[Path]:
    SIDECAR_DIR.mkdir(parents=True, exist_ok=True)
    written = []
    for target in PROP_TARGETS:
        sidecar = build_prop_sidecar(target)
        path = SIDECAR_DIR / f"{sidecar['id']}.json"
        path.write_text(json.dumps(sidecar, indent=2) + "\n")
        written.append(path)
    for target in ENV_TARGETS:
        sidecar = build_environment_sidecar(target)
        path = SIDECAR_DIR / f"{sidecar['id']}.json"
        path.write_text(json.dumps(sidecar, indent=2) + "\n")
        written.append(path)
    layered = build_layered_sidecar()
    path = SIDECAR_DIR / f"{layered['id']}.json"
    path.write_text(json.dumps(layered, indent=2) + "\n")
    written.append(path)
    return written


if __name__ == "__main__":
    for path in write_sidecars():
        print(path.relative_to(ROOT))
