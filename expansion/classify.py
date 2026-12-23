"""Cross-reference expansion subjects against the existing library."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

TV_STYLES = {
    "cozy_cartoon",
    "cel_shaded_anime",
    "storybook_gouache",
    "hand_painted_fantasy",
    "dark_scifi",
    "cyberpunk_neon",
}

PIXEL_STYLES = {"pixel_16bit", "pixel_32", "retro_8bit", "monochrome_1bit"}

# Conservative explicit matches. Keys are expansion subject_ids.
# Values list existing manifest subjects, accessory id fragments, or catalog ids.
MATCHES: dict[str, dict[str, Any]] = {
    "tavern_interior": {
        "manifest_subjects": ["tavern_interior"],
        "prefer_categories": ["backgrounds"],
        "notes": "Flattened tavern plates exist; furniture is baked in and staging metadata is absent.",
    },
    "rural_cottage_interior": {
        "manifest_subjects": ["cozy_cottage"],
        "force_status": "needs_alternate_art",
        "notes": "Existing cozy_cottage plates are cottage exteriors, not interiors.",
    },
    "residential_street": {
        "manifest_subjects": ["village_street"],
        "force_status": "needs_alternate_art",
        "notes": "village_street is a fantasy cottage lane, not a contemporary residential street.",
    },
    "canadian_small_town_main_street": {
        "manifest_subjects": ["village_street"],
        "force_status": "needs_alternate_art",
        "notes": "Closest existing street is a fantasy village, not a Canadian small-town main street.",
    },
    "lakeside_cabin_exterior": {
        "manifest_subjects": ["cozy_cottage"],
        "force_status": "needs_alternate_art",
        "notes": "cozy_cottage is a garden cottage exterior, not a lakeside cabin.",
    },
    "forest_road": {
        "manifest_subjects": ["forest_clearing"],
        "force_status": "needs_alternate_art",
        "notes": "forest_clearing is a clearing plate, not a road.",
    },
    "fishing_harbor": {
        "manifest_subjects": ["balloon_harbor", "ocean_coast", "lantern_harbor_mid"],
        "force_status": "needs_alternate_art",
        "notes": "Existing harbor/coast plates are fantasy biomes without a working fishing harbor layout.",
    },
    "beachfront_boardwalk": {
        "manifest_subjects": ["ocean_coast", "tide_pool"],
        "force_status": "needs_alternate_art",
        "notes": "Coast plates exist but no boardwalk staging.",
    },
    "abandoned_mining_town": {
        "manifest_subjects": ["salt_mine"],
        "force_status": "needs_alternate_art",
        "notes": "salt_mine is an interior/mine plate, not an abandoned town exterior.",
    },
    "active_mining_facility": {
        "manifest_subjects": ["salt_mine", "clockwork_foundry"],
        "force_status": "needs_alternate_art",
        "notes": "Mine and foundry plates are fantasy/clockwork, not a contemporary mining facility.",
    },
    "factory_floor": {
        "manifest_subjects": ["clockwork_foundry"],
        "force_status": "needs_alternate_art",
        "notes": "clockwork_foundry is a fantasy factory, not a contemporary factory floor.",
    },
    "rooftop_overlooking_city": {
        "manifest_subjects": ["rooftop_garden", "rooftop_city_mid", "rooftop_city_far"],
        "notes": "Rooftop garden and city parallax plates exist; they are not a dressed TV rooftop set.",
    },
    "spaceship_corridor": {
        "manifest_subjects": ["sci_fi_corridor"],
        "notes": "dark_scifi corridor is usable; cozy_cartoon sci_fi_corridor is a lounge and should not be substituted.",
        "prefer_styles": ["dark_scifi"],
    },
    "space_station_observation_deck": {
        "manifest_subjects": ["sci_fi_corridor", "star_field"],
        "force_status": "needs_alternate_art",
        "notes": "No dedicated observation deck; corridor/star field are incomplete substitutes.",
    },
    "spaceship_living_quarters": {
        "manifest_subjects": ["sci_fi_corridor"],
        "force_status": "needs_alternate_art",
        "notes": "cozy sci_fi_corridor reads as a lounge, but it is not a complete living-quarters set.",
    },
    "railway_locomotive": {
        "manifest_subjects": ["clockwork_locomotive"],
        "force_status": "needs_alternate_art",
        "notes": "Existing locomotive sprites are exterior vehicle art, not a cab interior.",
    },
    "passenger_train": {
        "manifest_subjects": ["clockwork_locomotive"],
        "force_status": "needs_alternate_art",
        "notes": "No passenger-car interior exists.",
    },
    "passenger_ferry": {
        "manifest_subjects": ["river_ferry"],
        "force_status": "needs_alternate_art",
        "notes": "river_ferry is an exterior vehicle sprite.",
    },
    "public_library_interior": {
        "manifest_subjects": ["tall_bookshelf", "bookshelf"],
        "force_status": "needs_alternate_art",
        "notes": "Bookshelves exist as isolated furniture; no library interior plate.",
    },
    "dining_chair": {
        "manifest_subjects": ["wooden_chair"],
        "accessory_ids": [],
        "notes": "Isolated wooden chair sprites exist.",
    },
    "armchair": {"manifest_subjects": ["armchair", "rocking_chair"]},
    "dining_table": {"manifest_subjects": ["dining_table", "wooden_table"]},
    "restaurant_table": {
        "manifest_subjects": ["dining_table", "wooden_table"],
        "force_status": "duplicate",
        "notes": "Covered by the same dining_table / wooden_table artwork as Dining table.",
    },
    "bookshelf": {"manifest_subjects": ["bookshelf", "tall_bookshelf"]},
    "bookcase": {
        "manifest_subjects": ["tall_bookshelf", "bookshelf"],
        "force_status": "duplicate",
        "notes": "Same existing bookshelf artwork as Bookshelf.",
    },
    "wardrobe": {"manifest_subjects": ["tall_wardrobe"]},
    "nightstand": {"manifest_subjects": ["nightstand"]},
    "coat_rack": {"manifest_subjects": ["coat_rack", "coat_pegs", "hat_stand"]},
    "single_bed": {"manifest_subjects": ["simple_bed"]},
    "double_bed": {"manifest_subjects": ["four_poster_bed", "simple_bed"]},
    "wall_clock": {"manifest_subjects": ["wall_clock", "sundial"]},
    "grandfather_clock": {"manifest_subjects": ["longcase_clock"]},
    "standing_mirror": {
        "manifest_subjects": ["wall_mirror"],
        "force_status": "needs_alternate_art",
        "notes": "Only a wall mirror exists.",
    },
    "decorative_vase": {"manifest_subjects": ["clay_vase"]},
    "flower_vase": {"manifest_subjects": ["clay_vase"]},
    "laundry_basket": {"manifest_subjects": ["laundry_basket"]},
    "broom": {"manifest_subjects": ["broom_set"]},
    "portable_folding_screen": {"manifest_subjects": ["folding_screen"]},
    "writing_desk": {"manifest_subjects": ["writing_slope"]},
    "storage_chest": {"manifest_subjects": ["chest", "jewelry_casket"]},
    "area_rug": {"manifest_subjects": ["rug_roll"]},
    "potted_floor_plant": {"manifest_subjects": ["hanging_planter", "window_box"]},
    "potted_plant": {"manifest_subjects": ["hanging_planter", "window_box"]},
    "candle": {"manifest_subjects": ["candle", "candle_sconce", "oil_lamp_stand"]},
    "table_lamp": {"manifest_subjects": ["oil_lamp_stand", "hanging_lantern"]},
    "cooking_pot": {"manifest_subjects": ["cooking_pot", "cauldron"]},
    "stock_pot": {"manifest_subjects": ["cooking_pot"]},
    "cauldron": {"manifest_subjects": ["cauldron"]},
    "electric_oven": {
        "manifest_subjects": ["clay_oven"],
        "force_status": "needs_alternate_art",
        "notes": "Only a clay oven exists.",
    },
    "gas_oven": {
        "manifest_subjects": ["clay_oven"],
        "force_status": "needs_alternate_art",
        "notes": "Only a clay oven exists.",
    },
    "frying_pan": {"accessory_ids": ["cast_iron_skillet_left_hand_prop"]},
    "chefs_knife": {"accessory_ids": ["chef_knife_left_hand_prop"]},
    "whisk": {"accessory_ids": ["whisk_left_hand_prop"]},
    "wooden_spoon": {"accessory_ids": ["wooden_spoon_left_hand_prop"]},
    "coffee_pot": {"accessory_ids": ["exp2_coffee_pot_glass_right_hand_prop"], "manifest_subjects": ["tea_set"]},
    "teapot": {"manifest_subjects": ["tea_set"]},
    "tea_cup": {"accessory_ids": ["porcelain_teacup_saucer_right_hand_prop"], "manifest_subjects": ["tea_set"]},
    "coffee_mug": {"accessory_ids": ["ceramic_mug_right_hand_prop"]},
    "serving_tray": {"manifest_subjects": ["tea_tray"]},
    "soup_bowl": {"manifest_subjects": ["stew_bowl"]},
    "smartphone": {
        "accessory_ids": ["smartphone_right_hand_prop"],
        "force_status": "needs_alternate_art",
        "notes": "Accessory exists but is nearly fully opaque and not a clean isolated sprite.",
    },
    "flip_phone": {"accessory_ids": ["retro_brick_phone_left_hand_prop"]},
    "backpack": {"manifest_subjects": ["backpack"]},
    "individual_key": {"manifest_subjects": ["brass_key", "iron_key"]},
    "pocket_watch": {"accessory_ids": ["brass_pocket_watch_right_hand_prop"], "manifest_subjects": ["hourglass"]},
    "umbrella": {"accessory_ids": ["black_umbrella_right_hand_prop", "clear_umbrella_right_hand_prop"]},
    "flashlight": {"accessory_ids": ["vintage_flashlight_right_hand_prop"], "manifest_subjects": ["oil_lantern", "wood_torch"]},
    "utility_flashlight": {"accessory_ids": ["vintage_flashlight_right_hand_prop"]},
    "hardcover_book": {"manifest_subjects": ["bound_book"], "accessory_ids": ["open_hardcover_book_left_hand_prop", "stack_of_books_left_hand_prop"]},
    "open_book": {"accessory_ids": ["open_hardcover_book_left_hand_prop"]},
    "newspaper": {"accessory_ids": ["newspaper_left_hand_prop"]},
    "letter": {"manifest_subjects": ["wax_letter"]},
    "envelope": {"manifest_subjects": ["wax_letter"]},
    "map": {"manifest_subjects": ["folded_map"], "accessory_ids": ["exp2_trail_map_folded_left_hand_prop"]},
    "pencil": {"accessory_ids": ["sketchbook_pencil_left_hand_prop"]},
    "pen": {"accessory_ids": ["calligraphy_pen_right_hand_prop"]},
    "clipboard": {"accessory_ids": ["wooden_clipboard_right_hand_prop"]},
    "hammer": {"manifest_subjects": ["smith_hammer"], "accessory_ids": ["claw_hammer_left_hand_prop"]},
    "wrench": {"accessory_ids": ["steel_wrench_right_hand_prop"]},
    "adjustable_wrench": {"accessory_ids": ["exp2_adjustable_wrench_right_hand_prop"]},
    "tape_measure": {"accessory_ids": ["exp2_tape_measure_right_hand_prop"]},
    "power_drill": {"accessory_ids": ["power_drill_left_hand_prop"]},
    "paintbrush": {"accessory_ids": ["paintbrush_palette_right_hand_prop"]},
    "roller_brush": {"accessory_ids": ["paint_roller_left_hand_prop"]},
    "magnifying_glass": {"accessory_ids": ["magnifying_glass_right_hand_prop"], "manifest_subjects": ["jeweler_loupe"]},
    "magnifying_lens": {"accessory_ids": ["magnifying_glass_right_hand_prop"], "manifest_subjects": ["jeweler_loupe"]},
    "carpenter_level": {"accessory_ids": ["exp2_level_tool_right_hand_prop"]},
    "baseball_glove": {"accessory_ids": ["baseball_glove_ball_left_hand_prop"]},
    "basketball": {"accessory_ids": ["basketball_left_hand_prop"]},
    "soccer_ball": {"accessory_ids": ["soccer_ball_left_hand_prop"]},
    "tennis_racket": {"accessory_ids": ["tennis_racket_left_hand_prop"]},
    "guitar": {"accessory_ids": ["acoustic_guitar_left_hand_prop", "electric_guitar_left_hand_prop"]},
    "drumsticks": {"accessory_ids": ["exp2_drumsticks_pair_left_hand_prop"]},
    "fishing_rod": {"manifest_subjects": ["fishing_rod"], "accessory_ids": ["exp2_fishing_rod_handheld_left_hand_prop"]},
    "binoculars": {
        "manifest_subjects": ["spyglass"],
        "accessory_ids": ["exp2_brass_spyglass_right_hand_prop"],
        "force_status": "needs_alternate_art",
        "notes": "Only a spyglass exists; binoculars need dedicated artwork.",
    },
    "camera": {"accessory_ids": ["instant_camera_left_hand_prop", "retro_film_camera_left_hand_prop", "vintage_bellows_camera_left_hand_prop"]},
    "toy_robot": {"accessory_ids": ["exp2_plush_robot_toy_right_hand_prop"]},
    "teddy_bear": {
        "accessory_ids": ["exp2_plush_bunny_left_hand_prop"],
        "force_status": "needs_alternate_art",
        "notes": "Only a plush bunny accessory exists; it is not a teddy bear.",
    },
    "laptop": {"accessory_ids": ["open_laptop_right_hand_prop"]},
    "tablet": {"accessory_ids": ["tablet_stylus_right_hand_prop", "drawing_tablet_pen_right_hand_prop"]},
    "keyboard": {"accessory_ids": ["retro_beige_keyboard_right_hand_prop"]},
    "floppy_disk": {"accessory_ids": ["exp2_floppy_disk_35_left_hand_prop"]},
    "rotary_telephone": {"accessory_ids": ["rotary_phone_handset_left_hand_prop"]},
    "telephone_handset": {"accessory_ids": ["rotary_phone_handset_left_hand_prop"]},
    "walkie_talkie": {"accessory_ids": ["walkie_talkie_left_hand_prop"]},
    "pager": {"accessory_ids": ["exp2_retro_pager_left_hand_prop"]},
    "stapler": {"accessory_ids": ["exp2_stapler_red_right_hand_prop"]},
    "calculator": {"accessory_ids": ["exp2_vintage_calculator_right_hand_prop"]},
    "portable_television": {"accessory_ids": ["exp2_crt_handheld_tv_left_hand_prop"]},
    "crt_television": {"accessory_ids": ["exp2_crt_handheld_tv_left_hand_prop"]},
    "portable_cassette_player": {"accessory_ids": ["exp2_portable_cassette_player_left_hand_prop"]},
    "cassette_tape": {"accessory_ids": ["cassette_tape_left_hand_prop"]},
    "vinyl_record": {"accessory_ids": ["vinyl_record_left_hand_prop", "exp2_dj_vinyl_held_right_hand_prop"]},
    "game_controller": {"accessory_ids": ["game_controller_left_hand_prop", "retro_game_controller_left_hand_prop"]},
    "game_console": {"accessory_ids": ["handheld_game_console_right_hand_prop"]},
    "cheeseburger": {"accessory_ids": ["cheeseburger_right_hand_prop"]},
    "hamburger": {"accessory_ids": ["cheeseburger_right_hand_prop"]},
    "pizza_slice": {"accessory_ids": ["pizza_slice_right_hand_prop"]},
    "doughnut": {"accessory_ids": ["exp2_donut_pink_left_hand_prop"]},
    "ice_cream_cone": {"accessory_ids": ["exp2_ice_cream_cone_left_hand_prop"]},
    "croissant": {"accessory_ids": ["croissant_paper_bag_right_hand_prop"], "manifest_subjects": ["plum_tart"]},
    "bread_loaf": {"manifest_subjects": ["loaf_of_bread", "pepper_loaf"], "accessory_ids": ["exp2_baguette_right_hand_prop"]},
    "apple": {"manifest_subjects": ["red_apple"]},
    "carrot": {"manifest_subjects": ["carrot"]},
    "mushroom": {"manifest_subjects": ["forest_mushroom"]},
    "cheese": {"manifest_subjects": ["cheese_wheel"]},
    "honey_jar": {"manifest_subjects": ["honey_jar"]},
    "raw_fish": {"manifest_subjects": ["fresh_fish"]},
    "soup": {"manifest_subjects": ["stew_bowl"]},
    "takeaway_coffee": {"accessory_ids": ["takeaway_coffee_right_hand_prop", "iced_latte_cup_right_hand_prop"]},
    "hot_chocolate": {"accessory_ids": ["exp2_hot_cocoa_mug_right_hand_prop"]},
    "coffee_in_mug": {"accessory_ids": ["ceramic_mug_right_hand_prop", "exp2_hot_cocoa_mug_right_hand_prop"]},
    "soda_bottle": {"accessory_ids": ["glass_soda_bottle_right_hand_prop"], "manifest_subjects": ["empty_bottle"]},
    "handheld_microphone": {
        "accessory_ids": ["handheld_mic_black_right_hand_prop", "vintage_microphone_right_hand_prop"],
        "force_status": "needs_alternate_art",
        "notes": "handheld_mic_black is RGB with no alpha; vintage mic needs a clean isolated plate.",
    },
    "broadcast_microphone": {"accessory_ids": ["exp2_microphone_studio_condenser_right_hand_prop"]},
    "desk_microphone": {"accessory_ids": ["exp2_microphone_studio_condenser_right_hand_prop", "vintage_microphone_right_hand_prop"]},
    "handheld_video_camera": {"accessory_ids": ["video_camcorder_left_hand_prop"]},
    "vintage_television_camera": {"accessory_ids": ["vintage_bellows_camera_left_hand_prop", "retro_film_camera_left_hand_prop"]},
    "clapperboard": {"accessory_ids": ["film_clapperboard_left_hand_prop"]},
    "guest_sofa": {"manifest_subjects": ["chaise_lounge"]},
    "interview_chair": {"manifest_subjects": ["armchair", "wooden_chair"]},
    "fence_section": {"manifest_subjects": []},
    "gate": {"manifest_subjects": ["pagoda_gate", "gatehouse"]},
    "archway": {"manifest_subjects": ["pagoda_gate", "reef_arch"]},
    "hanging_light": {"manifest_subjects": ["hanging_lantern", "oil_lamp_stand"]},
    "holographic_projector": {"accessory_ids": ["exp2_hologram_projector_orb_left_hand_prop"]},
    "futuristic_handheld_scanner": {"accessory_ids": ["exp2_tricorder_scanner_left_hand_prop", "nonhuman_alien_scanning_wand_left_hand_prop"]},
    "wizard_staff": {"manifest_subjects": ["oak_staff"], "accessory_ids": ["exp2_magic_staff_crystal_right_hand_prop", "nonhuman_crystal_topped_wizard_staff_right_hand_prop"]},
    "magic_wand": {
        "manifest_subjects": ["crystal_wand"],
        "accessory_ids": ["magic_wand_top_hat_left_hand_prop"],
        "notes": "Wand accessory is combined with a top hat.",
    },
    "spellbook": {"manifest_subjects": ["bound_book"]},
    "treasure_chest": {"manifest_subjects": ["chest"]},
    "ancient_scroll": {"manifest_subjects": ["stacked_scrolls", "sealed_scroll"]},
    "magical_key": {"manifest_subjects": ["brass_key", "iron_key"]},
    "enchanted_candle": {"manifest_subjects": ["candle"]},
    "fantasy_throne": {"manifest_subjects": ["wooden_throne"]},
    "crown": {"manifest_subjects": ["simple_crown"]},
    "ornamental_shield": {"manifest_subjects": ["wooden_shield", "kite_shield", "iron_shield"]},
    "dungeon_gate": {"manifest_subjects": ["pagoda_gate"]},
    "glowing_rune_stone": {"accessory_ids": ["nonhuman_floating_rune_stones_right_hand_prop"], "manifest_subjects": ["raw_crystal"]},
    "floating_crystal": {"manifest_subjects": ["crystal_formation", "raw_crystal"], "accessory_ids": ["exp2_energy_crystal_left_hand_prop"]},
    "potion_bottle": {"manifest_subjects": ["health_potion", "mana_potion", "empty_bottle"]},
    "pocket_compass": {"manifest_subjects": ["compass"]},
    "treasure_map": {"manifest_subjects": ["folded_map"], "accessory_ids": ["small_treasure_map_right_hand_prop"]},
    "old_lantern": {"manifest_subjects": ["oil_lantern", "hanging_lantern"], "accessory_ids": ["camping_lantern_right_hand_prop"]},
    "rope_coil": {"manifest_subjects": ["coil_of_rope"]},
    "telescope": {
        "manifest_subjects": ["spyglass"],
        "force_status": "needs_alternate_art",
        "notes": "Only a handheld spyglass exists.",
    },
    "expedition_backpack": {"manifest_subjects": ["backpack"]},
    "secret_diary": {"manifest_subjects": ["bound_book"]},
    "detective_notebook": {"manifest_subjects": ["bound_book"], "accessory_ids": ["sketchbook_pencil_left_hand_prop"]},
    "steam": {"manifest_subjects": ["tea_steam"]},
    "smoke": {"manifest_subjects": ["smoke_puff"]},
    "drifting_pollen": {"manifest_subjects": ["pollen_drift"]},
    "underwater_bubbles": {"manifest_subjects": ["bubble_pop"]},
    "distant_lightning": {"manifest_subjects": ["lightning_arc"]},
    "dust_particles": {"manifest_subjects": ["dust_kick"]},
    "water_splash": {"manifest_subjects": ["water_splash", "ink_splash"]},
    "comic_impact": {"manifest_subjects": ["impact_star"]},
    "small_puff": {"manifest_subjects": ["smoke_puff", "dust_kick"]},
    "spinning_stars": {"manifest_subjects": ["stun_stars"]},
    "surprise_burst": {"manifest_subjects": ["spark_burst", "heal_burst"]},
    "cartoon_dust_cloud": {"manifest_subjects": ["dust_kick"]},
    "confetti": {"manifest_subjects": ["confetti"]},
    "sparkles": {"manifest_subjects": ["mana_sparkle", "spark_burst"]},
    "candle_glow": {"manifest_subjects": ["lantern_flare", "candle"]},
    "fireplace_glow": {"manifest_subjects": ["flame_loop", "campfire"]},
}

STATEFUL_SUBJECTS = {
    "refrigerator",
    "double_door_refrigerator",
    "dishwasher",
    "commercial_dishwasher",
    "vending_machine",
    "rotary_telephone",
    "push_button_telephone",
    "hardcover_book",
    "open_book",
    "coffee_mug",
    "wedding_cake",
    "candle",
    "dining_chair",
    "treasure_chest",
    "storage_chest",
}


def load_manifest(root: Path = ROOT) -> list[dict]:
    rows = []
    for line in (root / "assets" / "manifest.jsonl").read_text().splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def load_catalog(root: Path = ROOT) -> dict:
    return json.loads((root / "gallery" / "data" / "catalog.json").read_text())


def _index_manifest(rows: list[dict]) -> dict[str, list[dict]]:
    by_subject: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_subject[row["subject"]].append(row)
    return by_subject


def _pick_matches(subject: dict, manifest_index: dict[str, list[dict]], accessories: list[dict]) -> dict:
    spec = MATCHES.get(subject["subject_id"], {})
    manifest_hits = []
    for name in spec.get("manifest_subjects", []):
        manifest_hits.extend(manifest_index.get(name, []))
    prefer_styles = set(spec.get("prefer_styles") or TV_STYLES)
    prefer_categories = set(spec.get("prefer_categories") or [])
    ranked = sorted(
        manifest_hits,
        key=lambda r: (
            0 if r["style_pack"] in prefer_styles else 1,
            0 if not prefer_categories or r["category"] in prefer_categories else 1,
            r["slug"],
        ),
    )
    accessory_hits = []
    wanted = set(spec.get("accessory_ids") or [])
    if wanted:
        accessory_hits = [a for a in accessories if a["id"] in wanted]
    return {
        "spec": spec,
        "manifest": ranked,
        "accessories": accessory_hits,
    }


def classify_subject(subject: dict, manifest_index: dict[str, list[dict]], accessories: list[dict]) -> dict:
    hits = _pick_matches(subject, manifest_index, accessories)
    spec = hits["spec"]
    manifest_hits = hits["manifest"]
    accessory_hits = hits["accessories"]
    slugs = [r["slug"] for r in manifest_hits]
    accessory_ids = [a["id"] for a in accessory_hits]
    styles = sorted({r["style_pack"] for r in manifest_hits})
    tv_hits = [r for r in manifest_hits if r["style_pack"] in TV_STYLES]
    pixel_only = bool(manifest_hits) and all(r["style_pack"] in PIXEL_STYLES for r in manifest_hits)

    status = "missing"
    notes = spec.get("notes", "")
    if spec.get("force_status"):
        status = spec["force_status"]
    elif not manifest_hits and not accessory_hits:
        status = "missing"
        notes = notes or "No conservative match in the static manifest or accessory catalog."
    elif pixel_only and not accessory_hits:
        status = "needs_alternate_art"
        notes = notes or "Matches exist only in pixel or 1-bit packs, which are a poor fit for TV staging."
    elif subject["kind"] == "environment" and tv_hits:
        status = "needs_metadata"
        notes = notes or "A usable plate exists but lacks staging, camera, and occlusion metadata."
    elif accessory_hits and not tv_hits:
        status = "needs_metadata"
        notes = notes or "A rig accessory exists; grip anchors and sidecar metadata are missing."
    elif tv_hits or accessory_hits:
        status = "needs_metadata"
        notes = notes or "Artwork exists and is usable after animation-aware metadata enrichment."
    elif manifest_hits:
        status = "needs_alternate_art"
        notes = notes or "Matches exist only outside the primary TV style packs."

    if (
        status in {"needs_metadata", "existing_ready"}
        and subject["subject_id"] in STATEFUL_SUBJECTS
        and subject["kind"] != "environment"
    ):
        status = "needs_states"
        notes = (notes + " Interactive state variants are not present.").strip()

    # Existing assets are never animation-ready under the new contract.
    if status == "existing_ready":
        status = "needs_metadata"

    return {
        **subject,
        "status": status,
        "matching_slugs": slugs[:12],
        "matching_accessory_ids": accessory_ids,
        "matching_styles": styles,
        "match_count": len(slugs) + len(accessory_ids),
        "notes": notes,
        "generation_needed": status in {"missing", "needs_alternate_art", "needs_states", "unsuitable"},
    }


def classify_all(subjects: list[dict], root: Path = ROOT) -> list[dict]:
    manifest = load_manifest(root)
    catalog = load_catalog(root)
    index = _index_manifest(manifest)
    accessories = catalog["accessories"]
    return [classify_subject(subject, index, accessories) for subject in subjects]
