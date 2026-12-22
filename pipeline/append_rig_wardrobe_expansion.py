#!/usr/bin/env python3
"""Append a massive wardrobe/accessory expansion for the riggable_puppet style pack to db/assets.db.

Adds new rig_accessory 2x2 sheets (4 swappable accessories each, socket-tagged) and new standalone
rig_clothing packs (pose-locked canonical A-pose on #FF00FF), using exactly the same row format as
pipeline/append_rig_characters.py so pipeline/rig_ingest.py consumes them unchanged.

Safety:
  * Idempotent: keyed on batch_id / spec_id; re-running inserts nothing new.
  * INSERT-only: never updates or deletes existing rows.
  * SQLite-WAL safe: timeout=30s, busy_timeout, BEGIN IMMEDIATE single transaction,
    retry loop with backoff on "database is locked".
  * All ids are validated against existing accessory subjects / clothing slugs to avoid
    output-file collisions in rig_ingest (files are named {subject}_{variant}.png).

Usage:
    python3 pipeline/append_rig_wardrobe_expansion.py --dry-run
    python3 pipeline/append_rig_wardrobe_expansion.py
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

PIPELINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PIPELINE_DIR.parent
DEFAULT_DB = REPO_ROOT / "db" / "assets.db"
PACKS_PATH = PIPELINE_DIR / "style_packs.json"
STYLE_PACK = "riggable_puppet"
EXPANSION_TAG = "wardrobe_expansion_v1"

BODY_CYCLE = ["average", "slim", "stocky", "plus-size", "athletic", "petite", "broad", "tall"]

# ---------------------------------------------------------------------------------------------
# ACCESSORY SHEETS: (sheet_slug, socket, category_label, [(item_slug, item_desc) x4])
# ---------------------------------------------------------------------------------------------
EYE_SHEETS = [
    ("exp_eyewear_wireframe", "eyes", "eyewear", [
        ("gold_round_wireframes", "delicate thin gold round wire-frame eyeglasses, front-facing"),
        ("silver_octagon_wireframes", "thin silver octagonal wire-frame eyeglasses, front-facing"),
        ("gunmetal_rectangular_wireframes", "slim gunmetal rectangular wire-frame eyeglasses, front-facing"),
        ("copper_oval_wireframes", "antique copper thin oval wire-frame eyeglasses, front-facing"),
    ]),
    ("exp_eyewear_cat_eye", "eyes", "eyewear", [
        ("black_cat_eye_glasses", "glossy black vintage cat-eye eyeglasses with upswept corners, front-facing"),
        ("tortoiseshell_cat_eye", "honey tortoiseshell cat-eye eyeglasses, front-facing"),
        ("cream_cat_eye_sunglasses", "cream 1950s cat-eye sunglasses with dark lenses, front-facing"),
        ("red_winged_cat_eye", "cherry-red winged cat-eye reading glasses, front-facing"),
    ]),
    ("exp_eyewear_aviator", "eyes", "eyewear", [
        ("silver_aviator_grey_lens", "silver-frame aviator sunglasses with smoky grey lenses, front-facing"),
        ("brown_gradient_aviator", "gunmetal aviator sunglasses with brown gradient lenses, front-facing"),
        ("leather_side_shield_aviator", "steampunk aviator goggles-glasses with brown leather side shields, front-facing"),
        ("mirrored_blue_aviator", "thin gold aviator sunglasses with mirrored blue lenses, front-facing"),
    ]),
    ("exp_eyewear_cyber", "eyes", "eyewear", [
        ("amber_hud_visor", "wide translucent amber retro-futurist HUD visor band, front-facing"),
        ("chrome_wrap_visor", "mirrored chrome wrap-around cyber visor, front-facing"),
        ("magenta_led_shades", "angular black cyber shades with a thin magenta LED line, front-facing"),
        ("tech_monocle_display", "sleek matte-grey single-eye tech monocle display with ear hook, front-facing"),
    ]),
    ("exp_eyewear_steampunk", "eyes", "eyewear", [
        ("triple_lens_steampunk_goggles", "brass steampunk goggles with extra flip-up magnifier lenses and leather strap, front-facing"),
        ("copper_rivet_goggles", "riveted copper round goggles with dark leather strap, front-facing"),
        ("brass_monocle_chain", "ornate brass monocle on a fine chain, front-facing"),
        ("clockwork_loupe_glasses", "antique brass spectacles with a hinged clockwork jeweler loupe, front-facing"),
    ]),
    ("exp_eyewear_vr_sport", "eyes", "eyewear", [
        ("white_vr_headset", "clean white modern VR headset with padded strap, front-facing"),
        ("black_ski_goggles", "black-framed ski goggles with orange mirrored lens and wide strap, front-facing"),
        ("swim_goggles", "teal swim goggles with clear lenses and elastic strap, front-facing"),
        ("paintball_mask", "olive-and-black paintball protective mask with clear lens, front-facing"),
    ]),
    ("exp_eyewear_readers", "eyes", "eyewear", [
        ("half_moon_reading_glasses", "gold half-moon reading glasses worn low, front-facing"),
        ("pince_nez_spectacles", "antique silver pince-nez spectacles with nose clip, front-facing"),
        ("oversized_reading_glasses", "oversized clear-framed reading glasses, front-facing"),
        ("glasses_on_beaded_chain", "tortoiseshell reading glasses hanging on a beaded neck chain, front-facing"),
    ]),
    ("exp_eyewear_retro_tinted", "eyes", "eyewear", [
        ("rose_tinted_rounds", "round rose-tinted sunglasses with thin silver frame, front-facing"),
        ("blue_tinted_octagon_shades", "octagonal blue-tinted sunglasses with gold frame, front-facing"),
        ("green_lens_clubmaster", "retro browline clubmaster sunglasses with green lenses, front-facing"),
        ("yellow_lens_rectangle_shades", "90s slim rectangular sunglasses with yellow lenses, front-facing"),
    ]),
    ("exp_eyewear_masks", "eyes", "eyewear", [
        ("domino_masquerade_mask", "black velvet domino masquerade mask with gold trim, front-facing"),
        ("black_eye_patch", "classic black leather eye patch with thin strap, front-facing"),
        ("sleep_mask_forehead", "soft lavender satin sleep mask pushed up on a strap, front-facing"),
        ("superhero_eye_mask", "teal fabric superhero eye mask, front-facing"),
    ]),
]

HEAD_SHEETS = [
    ("exp_headwear_beanies_caps", "head_top", "headwear", [
        ("forest_pom_beanie", "forest-green knit beanie with a fluffy pom-pom, front-facing"),
        ("trucker_mesh_cap", "cream-front trucker cap with navy mesh back, front-facing"),
        ("corduroy_bucket_hat", "rust corduroy bucket hat, front-facing"),
        ("checkered_newsboy_cap", "grey-and-charcoal checkered wool newsboy cap, front-facing"),
    ]),
    ("exp_headwear_western_classic", "head_top", "headwear", [
        ("black_cowboy_hat", "black felt cowboy hat with braided leather band, front-facing"),
        ("brown_bowler_hat", "dark brown felt bowler hat, front-facing"),
        ("grey_trilby", "slate-grey felt trilby hat with narrow brim, front-facing"),
        ("panama_hat", "cream woven panama hat with black ribbon band, front-facing"),
    ]),
    ("exp_headwear_berets_tams", "head_top", "headwear", [
        ("black_artist_beret", "classic black wool artist beret, front-facing"),
        ("plaid_tam_o_shanter", "tartan plaid tam o' shanter hat with pom-pom, front-facing"),
        ("navy_sailor_dixie_cap", "white navy sailor dixie cup cap, front-facing"),
        ("olive_military_beret", "olive military beret with small badge, front-facing"),
    ]),
    ("exp_headwear_work_safety", "head_top", "headwear", [
        ("white_hard_hat", "clean white construction hard hat, front-facing"),
        ("miners_helmet_lamp", "red miner's helmet with front lamp, front-facing"),
        ("bump_cap_safety", "navy fabric safety bump cap, front-facing"),
        ("face_shield_headband", "clear flip-up workshop face shield on a headband, raised, front-facing"),
    ]),
    ("exp_headwear_chef_service", "head_top", "headwear", [
        ("black_chef_skull_cap", "black chef skull cap, front-facing"),
        ("paper_soda_jerk_hat", "white folded paper soda jerk hat, front-facing"),
        ("baker_flat_cap", "striped baker's flat cap, front-facing"),
        ("pillbox_service_hat", "burgundy hotel bellhop pillbox hat with gold trim, front-facing"),
    ]),
    ("exp_headwear_helmets", "head_top", "headwear", [
        ("bicycle_helmet", "matte teal vented bicycle helmet, front-facing"),
        ("motorcycle_open_face_helmet", "cream retro open-face motorcycle helmet with goggles on top, front-facing"),
        ("climbing_helmet", "orange climbing helmet, front-facing"),
        ("astronaut_helmet_open", "retro white astronaut helmet with visor raised open, front-facing"),
    ]),
    ("exp_headwear_bands_bandanas", "head_top", "headwear", [
        ("terry_sweatband", "white terry-cloth athletic sweatband headband, front-facing"),
        ("paisley_head_bandana", "navy paisley bandana tied around the head, front-facing"),
        ("floral_head_scarf", "mustard floral head scarf tied at the front, front-facing"),
        ("leather_headband_braid", "braided brown leather headband, front-facing"),
    ]),
    ("exp_headwear_crowns", "head_top", "headwear", [
        ("gold_royal_crown", "jeweled gold royal crown with red velvet cap, front-facing"),
        ("silver_tiara", "delicate silver tiara with small crystals, front-facing"),
        ("flower_crown", "wildflower and daisy flower crown, front-facing"),
        ("laurel_wreath", "golden laurel leaf wreath crown, front-facing"),
    ]),
    ("exp_headwear_audio_winter", "head_top", "headwear", [
        ("white_over_ear_headphones", "clean white over-ear wireless headphones, front-facing"),
        ("retro_dj_headphones", "red-and-black retro DJ headphones, front-facing"),
        ("fur_ear_muffs", "fluffy brown faux-fur winter ear muffs on a band, front-facing"),
        ("knit_ear_muffs", "cream cable-knit ear muffs on a thin band, front-facing"),
    ]),
    ("exp_headwear_sun_wide", "head_top", "headwear", [
        ("floppy_felt_sun_hat", "camel floppy felt wide-brim sun hat, front-facing"),
        ("bamboo_conical_hat", "woven bamboo conical sun hat, front-facing"),
        ("wide_visor_cap", "white sport sun visor cap, front-facing"),
        ("lifeguard_straw_hat", "natural straw lifeguard hat with red band, front-facing"),
    ]),
    ("exp_headwear_novelty", "head_top", "headwear", [
        ("cat_ear_beanie", "charcoal knit beanie with cat ears, front-facing"),
        ("propeller_beanie", "red-and-blue propeller beanie cap, front-facing"),
        ("party_cone_hat", "striped paper party cone hat with pom-pom, front-facing"),
        ("wizard_pointed_hat", "deep plum pointed wizard hat with stars, front-facing"),
    ]),
    ("exp_headwear_cultural_formal", "head_top", "headwear", [
        ("black_top_hat", "classic black silk top hat, front-facing"),
        ("fez_hat", "crimson felt fez with black tassel, front-facing"),
        ("kufi_cap", "embroidered cream kufi cap, front-facing"),
        ("ushanka_fur_hat", "brown fur ushanka winter hat with ear flaps down, front-facing"),
    ]),
    ("exp_headwear_hair_accents", "head_top", "headwear", [
        ("velvet_bow_hair_clip", "large black velvet bow hair clip, front-facing"),
        ("tortoiseshell_claw_clip", "tortoiseshell hair claw clip, front-facing"),
        ("silk_knotted_headband", "knotted sage silk headband, front-facing"),
        ("pearl_hair_comb", "decorative pearl hair comb, front-facing"),
    ]),
]

NECK_SHEETS = [
    ("exp_neckwear_scarves", "neck_acc", "neckwear", [
        ("chunky_grey_knit_scarf", "chunky charcoal grey knit scarf wrapped twice with hanging ends, front-facing"),
        ("silk_paisley_scarf", "cream-and-rust silk paisley scarf loosely knotted, front-facing"),
        ("striped_college_scarf", "navy-and-gold striped college scarf, front-facing"),
        ("houndstooth_wool_scarf", "black-and-cream houndstooth wool scarf, front-facing"),
    ]),
    ("exp_neckwear_cowls_snoods", "neck_acc", "neckwear", [
        ("oatmeal_knit_cowl", "oatmeal chunky knit cowl neck warmer, front-facing"),
        ("ribbed_teal_snood", "ribbed teal knit snood, front-facing"),
        ("fleece_neck_gaiter", "olive fleece neck gaiter pulled up to the chin, front-facing"),
        ("faux_fur_collar_wrap", "cream faux-fur collar wrap, front-facing"),
    ]),
    ("exp_neckwear_ties", "neck_acc", "neckwear", [
        ("solid_burgundy_necktie", "solid burgundy silk necktie with neat knot, front-facing"),
        ("polka_dot_necktie", "navy necktie with small white polka dots, front-facing"),
        ("skinny_black_tie", "slim black skinny necktie, front-facing"),
        ("knitted_square_tie", "olive knitted square-end tie, front-facing"),
    ]),
    ("exp_neckwear_bow_bolo", "neck_acc", "neckwear", [
        ("black_satin_bow_tie", "classic black satin bow tie, front-facing"),
        ("polka_dot_bow_tie", "red bow tie with white polka dots, front-facing"),
        ("leather_bolo_tie", "braided black leather bolo tie with turquoise silver slide, front-facing"),
        ("wooden_bow_tie", "light wooden bow tie with fabric band, front-facing"),
    ]),
    ("exp_neckwear_lanyards", "neck_acc", "neckwear", [
        ("red_press_lanyard", "red woven lanyard with press badge holder, front-facing"),
        ("retractable_badge_reel", "black retractable badge reel with employee ID card, front-facing"),
        ("keys_on_lanyard", "ring of keys hanging on a teal lanyard, front-facing"),
        ("festival_wristband_lanyard", "fabric festival lanyard with colorful pass, front-facing"),
    ]),
    ("exp_neckwear_chains", "neck_acc", "neckwear", [
        ("gold_cuban_chain", "thick gold cuban link chain, front-facing"),
        ("silver_curb_chain", "silver curb chain necklace, front-facing"),
        ("layered_gold_chains", "layered delicate gold chain necklaces, front-facing"),
        ("beaded_wooden_necklace", "chunky wooden bead necklace, front-facing"),
    ]),
    ("exp_neckwear_chokers_pendants", "neck_acc", "neckwear", [
        ("black_velvet_choker", "black velvet choker with small silver pendant, front-facing"),
        ("pearl_strand_necklace", "classic single-strand pearl necklace, front-facing"),
        ("leather_cord_tooth_pendant", "leather cord necklace with carved bone pendant, front-facing"),
        ("locket_necklace", "antique brass oval locket on a chain, front-facing"),
    ]),
    ("exp_neckwear_gear_straps", "neck_acc", "neckwear", [
        ("binoculars_neck_strap", "olive binoculars hanging on a neck strap, front-facing"),
        ("dslr_camera_neck_strap", "black DSLR camera hanging on a wide neck strap, front-facing"),
        ("coach_whistle_red_cord", "silver coach whistle on a red cord, front-facing"),
        ("dj_headphones_neck", "white DJ headphones resting around the neck, front-facing"),
    ]),
    ("exp_neckwear_bandanas_utility", "neck_acc", "neckwear", [
        ("blue_paisley_bandana", "blue paisley bandana tied at the neck, front-facing"),
        ("cooling_towel_neck", "light grey cooling towel draped around the neck, front-facing"),
        ("neck_pillow_travel", "plush navy travel neck pillow, front-facing"),
        ("harmonica_neck_holder", "harmonica in a metal neck holder, front-facing"),
    ]),
]

BACK_SHEETS = [
    ("exp_back_backpacks", "back", "back_gear", [
        ("red_canvas_school_backpack", "classic red canvas school backpack with tan straps, front-view"),
        ("navy_laptop_backpack", "navy padded laptop backpack, front-view"),
        ("patchwork_boho_backpack", "colorful patchwork boho fabric backpack, front-view"),
        ("clear_vinyl_backpack", "transparent clear vinyl backpack, front-view"),
    ]),
    ("exp_back_messenger_bags", "back", "back_gear", [
        ("olive_canvas_messenger", "olive canvas messenger bag with leather buckles, front-view"),
        ("black_leather_briefcase", "slim black leather briefcase with shoulder strap, front-view"),
        ("brown_leather_satchel_buckle", "vintage brown leather satchel with twin buckles, front-view"),
        ("plaid_messenger_bag", "grey plaid wool messenger bag, front-view"),
    ]),
    ("exp_back_hiking", "back", "back_gear", [
        ("teal_daypack_hiking", "teal hiking daypack with chest strap, front-view"),
        ("orange_expedition_pack", "large orange expedition backpack with sleeping pad strapped on, front-view"),
        ("hydration_pack", "slim grey hydration pack with drinking tube, front-view"),
        ("climbing_rope_coil", "coiled climbing rope slung over the shoulder, front-view"),
    ]),
    ("exp_back_music_cases", "back", "back_gear", [
        ("hard_guitar_case", "brown hardshell acoustic guitar case worn on back, front-view"),
        ("violin_case_back", "black violin case worn on back, front-view"),
        ("keyboard_gig_bag", "long padded keyboard gig bag worn on back, front-view"),
        ("drumstick_bag_strap", "leather drumstick bag on a shoulder strap, front-view"),
    ]),
    ("exp_back_sport_boards", "back", "back_gear", [
        ("longboard_back_strap", "wooden longboard strapped diagonally across the back, front-view"),
        ("snowboard_back", "graphic snowboard strapped to the back, front-view"),
        ("tennis_racket_bag", "tennis racket bag slung on the back, front-view"),
        ("surfboard_side_carry", "surfboard carried upright behind the shoulder, front-view"),
    ]),
    ("exp_back_tools", "back", "back_gear", [
        ("red_metal_toolbox", "red metal toolbox carried by its handle behind the hip, front-view"),
        ("tool_belt_back", "leather tool belt with hammer loop seen from front, front-view"),
        ("fishing_tackle_backpack", "khaki fishing tackle backpack with rod tube, front-view"),
        ("painter_supply_bag", "canvas painter's supply bag with brushes, front-view"),
    ]),
    ("exp_back_capes_cloaks", "back", "back_gear", [
        ("crimson_hero_cape", "flowing crimson superhero cape with gold clasp, front-view"),
        ("black_hooded_cloak", "long black hooded cloak draped over shoulders, front-view"),
        ("forest_ranger_cloak", "forest-green ranger cloak with leaf clasp, front-view"),
        ("tartan_shoulder_plaid", "tartan wool plaid draped over one shoulder, front-view"),
    ]),
    ("exp_back_tech_fantasy", "back", "back_gear", [
        ("retro_jetpack", "silver-and-red retro rocket jetpack with twin nozzles, front-view"),
        ("steampunk_boiler_pack", "brass steampunk boiler backpack with pipes and gauges, front-view"),
        ("feathered_angel_wings", "large white feathered angel wings, front-view"),
        ("clockwork_mechanical_wings", "brass clockwork mechanical wings, front-view"),
    ]),
    ("exp_back_totes_duffels", "back", "back_gear", [
        ("striped_canvas_tote", "navy-and-cream striped canvas tote bag on shoulder, front-view"),
        ("leather_duffel_bag", "tan leather duffel bag with shoulder strap, front-view"),
        ("gym_drawstring_bag", "black drawstring gym bag, front-view"),
        ("wicker_picnic_basket", "woven wicker picnic basket with cloth, front-view"),
    ]),
]

PROP_SHEETS = [
    ("exp_props_coffee_drinks", "right_hand_prop", "hand_prop", [
        ("iced_latte_cup", "clear plastic cup of iced latte with straw"),
        ("porcelain_teacup_saucer", "floral porcelain teacup on a saucer"),
        ("travel_tumbler", "insulated matte-green travel tumbler"),
        ("glass_soda_bottle", "retro glass soda bottle with straw"),
    ]),
    ("exp_props_computers", "right_hand_prop", "hand_prop", [
        ("tablet_stylus", "slim tablet computer with stylus"),
        ("retro_beige_keyboard", "chunky retro beige mechanical keyboard"),
        ("smartphone", "modern smartphone with dark screen"),
        ("handheld_game_console", "retro handheld game console"),
    ]),
    ("exp_props_tools", "left_hand_prop", "hand_prop", [
        ("claw_hammer", "wooden-handled steel claw hammer"),
        ("power_drill", "yellow-and-black cordless power drill"),
        ("paint_roller", "paint roller with teal paint"),
        ("garden_trowel", "small wooden-handled garden trowel"),
    ]),
    ("exp_props_electronics_tools", "right_hand_prop", "hand_prop", [
        ("multimeter", "yellow digital multimeter with probes"),
        ("wire_cutters", "red-handled wire cutters"),
        ("circuit_board", "green printed circuit board"),
        ("3d_printer_filament", "spool of orange 3D printer filament"),
    ]),
    ("exp_props_guitars", "left_hand_prop", "hand_prop", [
        ("acoustic_guitar", "natural wood acoustic guitar"),
        ("bass_guitar", "cream electric bass guitar"),
        ("ukulele", "small honey-wood ukulele"),
        ("banjo", "classic five-string banjo"),
    ]),
    ("exp_props_music_other", "right_hand_prop", "hand_prop", [
        ("vintage_microphone", "vintage chrome dynamic microphone"),
        ("handheld_mic_black", "black handheld stage microphone"),
        ("violin_bow", "wooden violin with bow"),
        ("tambourine", "wooden tambourine with brass jingles"),
    ]),
    ("exp_props_cameras", "left_hand_prop", "hand_prop", [
        ("instant_camera", "retro instant photo camera"),
        ("dslr_lens", "black DSLR camera with lens"),
        ("video_camcorder", "silver handheld video camcorder"),
        ("vintage_bellows_camera", "antique bellows box camera"),
    ]),
    ("exp_props_art", "right_hand_prop", "hand_prop", [
        ("paintbrush_palette", "wooden artist palette with paintbrush"),
        ("calligraphy_pen", "calligraphy dip pen with ink bottle"),
        ("watercolor_tin", "open watercolor paint tin"),
        ("drawing_tablet_pen", "digital drawing tablet with stylus pen"),
    ]),
    ("exp_props_books_paper", "left_hand_prop", "hand_prop", [
        ("stack_of_books", "small stack of hardcover books"),
        ("open_hardcover_book", "open hardcover book"),
        ("rolled_blueprint", "rolled architectural blueprint"),
        ("newspaper", "folded newspaper"),
    ]),
    ("exp_props_outdoor", "right_hand_prop", "hand_prop", [
        ("black_umbrella", "open black umbrella"),
        ("clear_umbrella", "clear dome umbrella"),
        ("camping_lantern", "green camping lantern"),
        ("walking_stick", "wooden hiking walking stick"),
    ]),
    ("exp_props_comms", "left_hand_prop", "hand_prop", [
        ("walkie_talkie", "black walkie-talkie with antenna"),
        ("retro_brick_phone", "retro 80s brick mobile phone"),
        ("megaphone", "red-and-white megaphone"),
        ("rotary_phone_handset", "vintage rotary telephone handset"),
    ]),
    ("exp_props_food", "right_hand_prop", "hand_prop", [
        ("pizza_slice", "slice of pepperoni pizza"),
        ("ramen_bowl_chopsticks", "bowl of ramen with chopsticks"),
        ("cheeseburger", "classic cheeseburger"),
        ("croissant_paper_bag", "croissant in a paper bag"),
    ]),
    ("exp_props_gaming_media", "left_hand_prop", "hand_prop", [
        ("game_controller", "modern game controller"),
        ("retro_game_controller", "retro grey game controller"),
        ("vinyl_record", "black vinyl record"),
        ("cassette_tape", "retro audio cassette tape"),
    ]),
    ("exp_props_science", "right_hand_prop", "hand_prop", [
        ("erlenmeyer_flask", "glass Erlenmeyer flask with teal liquid"),
        ("magnifying_glass", "brass-handled magnifying glass"),
        ("microscope_small", "small laboratory microscope"),
        ("test_tube_rack", "rack of colorful test tubes"),
    ]),
    ("exp_props_sports", "left_hand_prop", "hand_prop", [
        ("basketball", "orange basketball"),
        ("tennis_racket", "tennis racket"),
        ("baseball_glove_ball", "leather baseball glove holding a ball"),
        ("soccer_ball", "classic black-and-white soccer ball"),
    ]),
    ("exp_props_plants_pets", "right_hand_prop", "hand_prop", [
        ("potted_succulent", "small potted succulent plant"),
        ("bouquet_flowers", "wrapped bouquet of wildflowers"),
        ("watering_can", "sage metal watering can"),
        ("small_cactus_pot", "small cactus in a terracotta pot"),
    ]),
    ("exp_props_kitchen", "left_hand_prop", "hand_prop", [
        ("chef_knife", "chef's knife with wooden handle"),
        ("wooden_spoon", "wooden cooking spoon"),
        ("whisk", "stainless steel whisk"),
        ("cast_iron_skillet", "cast iron skillet"),
    ]),
    ("exp_props_misc", "right_hand_prop", "hand_prop", [
        ("brass_pocket_watch", "brass pocket watch on a chain"),
        ("wrapped_gift_box", "wrapped gift box with ribbon"),
        ("small_treasure_map", "rolled old treasure map"),
        ("paper_fan", "folding paper fan"),
    ]),
    ("exp_props_performance", "left_hand_prop", "hand_prop", [
        ("magic_wand_top_hat", "black magician top hat with wand"),
        ("juggling_balls", "three colorful juggling balls"),
        ("theater_masks", "comedy and tragedy theater masks"),
        ("film_clapperboard", "film clapperboard"),
    ]),
]

ACCESSORY_SHEETS = EYE_SHEETS + HEAD_SHEETS + NECK_SHEETS + BACK_SHEETS + PROP_SHEETS

# ---------------------------------------------------------------------------------------------
# CLOTHING PACKS: (slug, slot, description)  -- body type assigned by rotation
# ---------------------------------------------------------------------------------------------
TOPS = [
    ("top_exp_graphic_tee_mountain", "torso", "heather-grey cotton graphic t-shirt with a small mountain print, short sleeves, empty garment in front-facing A-pose"),
    ("top_exp_hawaiian_shirt", "torso", "teal Hawaiian aloha shirt with cream palm-leaf print, open collar, short sleeves, empty garment in front-facing A-pose"),
    ("top_exp_red_flannel_shirt", "torso", "red-and-black buffalo check flannel shirt, buttoned, empty garment in front-facing A-pose"),
    ("top_exp_blue_oxford_button_down", "torso", "light blue oxford cloth button-down shirt with chest pocket, empty garment in front-facing A-pose"),
    ("top_exp_black_turtleneck", "torso", "fitted black ribbed turtleneck, long sleeves, empty garment in front-facing A-pose"),
    ("top_exp_cream_turtleneck", "torso", "cream chunky ribbed turtleneck sweater, empty garment in front-facing A-pose"),
    ("top_exp_striped_crop_top", "torso", "navy-and-white striped cropped knit top, short sleeves, empty garment in front-facing A-pose"),
    ("top_exp_basketball_jersey", "torso", "purple-and-gold sleeveless basketball jersey with trim, empty garment in front-facing A-pose"),
    ("top_exp_football_jersey", "torso", "forest-green American football jersey with cream stripes on sleeves, empty garment in front-facing A-pose"),
    ("top_exp_navy_polo", "torso", "navy pique polo shirt with tipped collar, empty garment in front-facing A-pose"),
    ("top_exp_linen_tunic", "torso", "sand-colored loose linen tunic with V-neck and side slits, empty garment in front-facing A-pose"),
    ("top_exp_velvet_corset_top", "torso", "burgundy velvet lace-up corset top over a cream blouse, empty garment in front-facing A-pose"),
    ("top_exp_peasant_blouse", "torso", "white embroidered peasant blouse with gathered neckline and puff sleeves, empty garment in front-facing A-pose"),
    ("top_exp_rugby_shirt", "torso", "navy-and-burgundy hooped rugby shirt with white collar, empty garment in front-facing A-pose"),
    ("top_exp_breton_stripe_top", "torso", "Breton navy-and-cream striped boat-neck long-sleeve top, empty garment in front-facing A-pose"),
    ("top_exp_band_tee_black", "torso", "faded black vintage band t-shirt with abstract print, empty garment in front-facing A-pose"),
    ("top_exp_tie_dye_tee", "torso", "pastel tie-dye swirl t-shirt, empty garment in front-facing A-pose"),
    ("top_exp_henley_olive", "torso", "olive long-sleeve henley shirt with button placket, empty garment in front-facing A-pose"),
    ("top_exp_silk_blouse_bow", "torso", "dusty rose silk blouse with pussy-bow neck, empty garment in front-facing A-pose"),
    ("top_exp_chambray_shirt", "torso", "light chambray denim shirt with rolled sleeves, empty garment in front-facing A-pose"),
    ("top_exp_thermal_waffle_top", "torso", "cream waffle-knit thermal long-sleeve top, empty garment in front-facing A-pose"),
    ("top_exp_sleeveless_tank", "torso", "charcoal ribbed sleeveless tank top, empty garment in front-facing A-pose"),
    ("top_exp_dashiki_shirt", "torso", "colorful embroidered dashiki shirt in gold, green and red, empty garment in front-facing A-pose"),
    ("top_exp_bowling_shirt", "torso", "retro two-tone bowling shirt with contrast panel and piping, empty garment in front-facing A-pose"),
]

OUTERWEAR = [
    ("top_exp_black_bomber", "torso", "black nylon bomber jacket with orange lining at collar, empty garment in front-facing A-pose"),
    ("top_exp_varsity_navy", "torso", "navy-and-cream wool varsity jacket with leather sleeves, empty garment in front-facing A-pose"),
    ("top_exp_olive_trench", "torso", "olive double-breasted trench coat with belt, empty garment in front-facing A-pose"),
    ("top_exp_parka_fur_hood", "torso", "rust-orange winter parka with faux-fur trimmed hood, empty garment in front-facing A-pose"),
    ("top_exp_puffer_jacket_yellow", "torso", "mustard-yellow quilted puffer jacket, empty garment in front-facing A-pose"),
    ("top_exp_puffer_long_black", "torso", "long black hooded puffer coat, empty garment in front-facing A-pose"),
    ("top_exp_denim_jacket_washed", "torso", "light washed blue denim trucker jacket, empty garment in front-facing A-pose"),
    ("top_exp_denim_sherpa_jacket", "torso", "medium blue denim jacket with cream sherpa collar, empty garment in front-facing A-pose"),
    ("top_exp_leather_biker_brown", "torso", "brown leather biker jacket with zippers and buckles, empty garment in front-facing A-pose"),
    ("top_exp_corduroy_blazer", "torso", "tan corduroy blazer with patch pockets, empty garment in front-facing A-pose"),
    ("top_exp_tweed_sport_coat", "torso", "grey herringbone tweed sport coat with leather buttons, empty garment in front-facing A-pose"),
    ("top_exp_indigo_haori", "torso", "indigo Japanese haori kimono jacket with subtle wave pattern over white underlayer, empty garment in front-facing A-pose"),
    ("top_exp_andean_poncho", "torso", "woven Andean striped poncho in earth tones, empty garment in front-facing A-pose"),
    ("top_exp_yellow_raincoat", "torso", "bright yellow hooded rubber raincoat, empty garment in front-facing A-pose"),
    ("top_exp_clear_raincoat", "torso", "translucent clear plastic raincoat, empty garment in front-facing A-pose"),
    ("top_exp_lab_coat_grey", "torso", "light grey laboratory coat with pens in pocket, empty garment in front-facing A-pose"),
    ("top_exp_shearling_coat", "torso", "brown shearling aviator coat with cream fleece collar, empty garment in front-facing A-pose"),
    ("top_exp_windbreaker_colorblock", "torso", "90s color-block windbreaker in teal, pink and white, empty garment in front-facing A-pose"),
    ("top_exp_pea_coat_navy", "torso", "navy wool double-breasted pea coat, empty garment in front-facing A-pose"),
    ("top_exp_duffle_coat", "torso", "camel wool duffle coat with toggle fastenings, empty garment in front-facing A-pose"),
    ("top_exp_waxed_field_jacket", "torso", "olive waxed-cotton field jacket with corduroy collar, empty garment in front-facing A-pose"),
    ("top_exp_kimono_robe_floral", "torso", "black-and-crimson floral kimono robe jacket with wide sleeves, empty garment in front-facing A-pose"),
    ("top_exp_blazer_pastel", "torso", "pastel lilac oversized tailored blazer, empty garment in front-facing A-pose"),
    ("top_exp_harrington_jacket", "torso", "beige Harrington jacket with tartan lining at collar, empty garment in front-facing A-pose"),
]

KNITS = [
    ("top_exp_cable_knit_cream", "torso", "cream Aran cable-knit sweater, empty garment in front-facing A-pose"),
    ("top_exp_cable_knit_navy", "torso", "navy cable-knit crewneck sweater, empty garment in front-facing A-pose"),
    ("top_exp_long_cardigan_grey", "torso", "long charcoal open-front knit cardigan, empty garment in front-facing A-pose"),
    ("top_exp_cropped_cardigan_pink", "torso", "cropped blush-pink button cardigan, empty garment in front-facing A-pose"),
    ("top_exp_argyle_vest", "torso", "argyle sweater vest in olive, cream and burgundy over white shirt, empty garment in front-facing A-pose"),
    ("top_exp_fishing_vest", "torso", "khaki utility fishing vest with many pockets, empty garment in front-facing A-pose"),
    ("top_exp_quilted_gilet", "torso", "navy quilted gilet vest over checked shirt, empty garment in front-facing A-pose"),
    ("top_exp_oversized_hoodie_grey", "torso", "oversized heather-grey pullover hoodie with kangaroo pocket, empty garment in front-facing A-pose"),
    ("top_exp_zip_hoodie_black", "torso", "black zip-up hoodie, empty garment in front-facing A-pose"),
    ("top_exp_colorblock_hoodie", "torso", "color-block hoodie in sage and cream, empty garment in front-facing A-pose"),
    ("top_exp_quarter_zip_fleece", "torso", "forest-green quarter-zip fleece pullover, empty garment in front-facing A-pose"),
    ("top_exp_quarter_zip_sweater", "torso", "camel quarter-zip knit sweater, empty garment in front-facing A-pose"),
    ("top_exp_sweater_vest_cream", "torso", "cream cable-knit sweater vest over striped shirt, empty garment in front-facing A-pose"),
    ("top_exp_fair_isle_sweater", "torso", "Fair Isle patterned wool sweater in red, navy and cream, empty garment in front-facing A-pose"),
    ("top_exp_sherpa_pullover", "torso", "cream sherpa fleece pullover with snap placket, empty garment in front-facing A-pose"),
    ("top_exp_mohair_sweater", "torso", "fuzzy lavender mohair sweater, empty garment in front-facing A-pose"),
    ("top_exp_striped_sweater", "torso", "horizontal striped knit sweater in mustard and grey, empty garment in front-facing A-pose"),
    ("top_exp_leather_vest_biker", "torso", "black leather biker vest with patches over grey tee, empty garment in front-facing A-pose"),
]

BOTTOMS = [
    ("bottom_exp_khaki_cargo", "legs", "khaki cotton cargo pants with side flap pockets, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_exp_black_cargo", "legs", "black tactical cargo pants, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_exp_wide_leg_trousers", "legs", "cream wide-leg high-waisted trousers, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_exp_wide_leg_jeans", "legs", "light-wash wide-leg jeans, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_exp_pleated_slacks_grey", "legs", "grey double-pleated tailored slacks, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_exp_distressed_jeans", "legs", "distressed light-blue ripped jeans, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_exp_black_skinny_jeans", "legs", "black skinny jeans, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_exp_corduroy_olive", "legs", "olive wide-wale corduroy pants, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_exp_grey_joggers", "legs", "grey fleece jogger sweatpants, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_exp_navy_track_pants", "legs", "navy track pants with white side stripes, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_exp_leather_pants", "legs", "black leather pants, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_exp_chino_shorts", "legs", "tan chino shorts, empty shorts in front-facing parted-leg A-pose"),
    ("bottom_exp_denim_shorts", "legs", "frayed light denim cutoff shorts, empty shorts in front-facing parted-leg A-pose"),
    ("bottom_exp_cargo_shorts", "legs", "olive cargo shorts, empty shorts in front-facing parted-leg A-pose"),
    ("bottom_exp_plaid_midi_skirt", "legs", "red-and-green plaid midi skirt, empty garment in front-facing A-pose"),
    ("bottom_exp_pleated_mini_skirt", "legs", "black pleated mini skirt with tights, empty garment in front-facing A-pose"),
    ("bottom_exp_denim_mini_skirt", "legs", "blue denim mini skirt, empty garment in front-facing A-pose"),
    ("bottom_exp_maxi_skirt_floral", "legs", "flowing floral print maxi skirt, empty garment in front-facing A-pose"),
    ("bottom_exp_maxi_skirt_linen", "legs", "natural linen tiered maxi skirt, empty garment in front-facing A-pose"),
    ("bottom_exp_tartan_kilt", "legs", "traditional tartan kilt with leather sporran, empty garment in front-facing A-pose"),
    ("bottom_exp_overall_shorts", "legs", "denim short overalls bottoms with bib, empty garment in front-facing A-pose"),
    ("bottom_exp_linen_trousers", "legs", "relaxed white linen drawstring trousers, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_exp_harem_pants", "legs", "loose terracotta harem pants, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_exp_leggings_patterned", "legs", "patterned athletic leggings, empty trousers in front-facing parted-leg A-pose"),
]

OUTFITS = [
    ("outfit_exp_grey_mechanic_coveralls", "full", "grey mechanic coveralls with name patch and rolled sleeves, empty garment in front-facing A-pose"),
    ("outfit_exp_chef_whites_apron", "full", "white chef jacket with striped apron and houndstooth trousers, empty outfit in front-facing A-pose"),
    ("outfit_exp_navy_scrubs", "full", "navy medical scrubs top and trousers, empty outfit in front-facing A-pose"),
    ("outfit_exp_burgundy_scrubs", "full", "burgundy medical scrubs with jogger pants, empty outfit in front-facing A-pose"),
    ("outfit_exp_orange_flight_suit", "full", "orange pilot flight suit with patches and zippers, empty garment in front-facing A-pose"),
    ("outfit_exp_olive_flight_suit", "full", "olive-drab military flight suit, empty garment in front-facing A-pose"),
    ("outfit_exp_vintage_suit_brown", "full", "vintage brown three-piece wool suit with waistcoat and tie, empty outfit in front-facing A-pose"),
    ("outfit_exp_navy_suit", "full", "tailored navy two-piece suit with white shirt, empty outfit in front-facing A-pose"),
    ("outfit_exp_pinstripe_suit", "full", "charcoal pinstripe double-breasted suit, empty outfit in front-facing A-pose"),
    ("outfit_exp_floral_sundress", "full", "yellow floral print summer sundress with thin straps, empty garment in front-facing A-pose"),
    ("outfit_exp_linen_sundress", "full", "sage linen button-front sundress, empty garment in front-facing A-pose"),
    ("outfit_exp_wrap_dress_red", "full", "deep red wrap dress with tie waist, empty garment in front-facing A-pose"),
    ("outfit_exp_wrap_dress_print", "full", "geometric print wrap dress, empty garment in front-facing A-pose"),
    ("outfit_exp_gothic_lace_dress", "full", "black gothic lace dress with high collar and long sleeves, empty garment in front-facing A-pose"),
    ("outfit_exp_victorian_gown", "full", "deep plum Victorian high-collar gown, empty garment in front-facing A-pose"),
    ("outfit_exp_kimono_robe", "full", "cream-and-indigo patterned full-length kimono robe with obi sash, empty garment in front-facing A-pose"),
    ("outfit_exp_yukata", "full", "blue-and-white summer yukata robe, empty garment in front-facing A-pose"),
    ("outfit_exp_wetsuit", "full", "black-and-teal neoprene wetsuit, empty garment in front-facing A-pose"),
    ("outfit_exp_apron_work_outfit", "full", "brown canvas work apron over chambray shirt and jeans, empty outfit in front-facing A-pose"),
    ("outfit_exp_barista_apron", "full", "black barista apron over white tee and dark jeans, empty outfit in front-facing A-pose"),
    ("outfit_exp_tracksuit_retro", "full", "retro teal velour tracksuit with white stripes, empty outfit in front-facing A-pose"),
    ("outfit_exp_tracksuit_black", "full", "black tracksuit with gold stripes, empty outfit in front-facing A-pose"),
    ("outfit_exp_denim_overalls", "full", "light-wash denim bib overalls over striped tee, empty garment in front-facing A-pose"),
    ("outfit_exp_jumpsuit_utility", "full", "tan short-sleeve utility jumpsuit, empty garment in front-facing A-pose"),
    ("outfit_exp_tuxedo", "full", "black tuxedo with satin lapels and bow tie, empty outfit in front-facing A-pose"),
    ("outfit_exp_sailor_uniform", "full", "white-and-navy sailor uniform with neckerchief, empty outfit in front-facing A-pose"),
]

FOOTWEAR = [
    ("shoes_exp_brown_combat_boots", "shoes", "pair of brown leather lace-up combat boots, front-facing parted stance"),
    ("shoes_exp_chelsea_boots_black", "shoes", "pair of black leather Chelsea boots, front-facing parted stance"),
    ("shoes_exp_chelsea_boots_tan", "shoes", "pair of tan suede Chelsea boots, front-facing parted stance"),
    ("shoes_exp_cowboy_boots_brown", "shoes", "pair of tooled brown leather cowboy boots, front-facing parted stance"),
    ("shoes_exp_cowboy_boots_red", "shoes", "pair of red embroidered cowboy boots, front-facing parted stance"),
    ("shoes_exp_black_hightop_sneakers", "shoes", "pair of black canvas high-top sneakers with white laces, front-facing parted stance"),
    ("shoes_exp_chunky_runners", "shoes", "pair of chunky white-and-grey dad runner sneakers, front-facing parted stance"),
    ("shoes_exp_retro_runners_colorblock", "shoes", "pair of retro color-block nylon runners in teal and orange, front-facing parted stance"),
    ("shoes_exp_penny_loafers", "shoes", "pair of brown leather penny loafers, front-facing parted stance"),
    ("shoes_exp_tassel_loafers", "shoes", "pair of black leather tassel loafers, front-facing parted stance"),
    ("shoes_exp_oxford_black", "shoes", "pair of polished black leather oxford shoes, front-facing parted stance"),
    ("shoes_exp_brogues_tan", "shoes", "pair of tan leather brogue shoes, front-facing parted stance"),
    ("shoes_exp_mary_janes", "shoes", "pair of black patent leather Mary Jane shoes, front-facing parted stance"),
    ("shoes_exp_platform_boots", "shoes", "pair of black platform lace-up boots, front-facing parted stance"),
    ("shoes_exp_hiking_boots_grey", "shoes", "pair of grey-and-orange trail hiking boots, front-facing parted stance"),
    ("shoes_exp_leather_sandals", "shoes", "pair of brown leather strappy sandals, front-facing parted stance"),
    ("shoes_exp_slides", "shoes", "pair of black sport slides, front-facing parted stance"),
    ("shoes_exp_slip_on_canvas", "shoes", "pair of navy slip-on canvas shoes, front-facing parted stance"),
    ("shoes_exp_yellow_rain_boots", "shoes", "pair of yellow rubber rain boots, front-facing parted stance"),
    ("shoes_exp_green_rain_boots", "shoes", "pair of forest-green rubber rain boots, front-facing parted stance"),
    ("shoes_exp_block_heels", "shoes", "pair of burgundy block-heel dress shoes, front-facing parted stance"),
    ("shoes_exp_ankle_boots_heeled", "shoes", "pair of black heeled ankle boots, front-facing parted stance"),
    ("shoes_exp_moccasins", "shoes", "pair of tan suede moccasins, front-facing parted stance"),
    ("shoes_exp_espadrilles", "shoes", "pair of navy canvas espadrilles, front-facing parted stance"),
    ("shoes_exp_clogs_wooden", "shoes", "pair of brown leather wooden-sole clogs, front-facing parted stance"),
    ("shoes_exp_ballet_flats", "shoes", "pair of blush ballet flats, front-facing parted stance"),
]

CLOTHING_PACKS = TOPS + OUTERWEAR + KNITS + BOTTOMS + OUTFITS + FOOTWEAR


def build(packs: dict[str, Any]) -> tuple[list[dict], list[dict]]:
    pack = packs[STYLE_PACK]
    prefix = pack["style_prefix"]
    negative = pack["negative"]
    batches: list[dict[str, Any]] = []
    specs: list[dict[str, Any]] = []

    for sheet_slug, socket_name, cat_label, items in ACCESSORY_SHEETS:
        assert len(items) == 4, sheet_slug
        bid = f"{STYLE_PACK}__rig_accessory__{sheet_slug}"
        cell_descs = [
            f"Top-left: {items[0][1]}.",
            f"Top-right: {items[1][1]}.",
            f"Bottom-left: {items[2][1]}.",
            f"Bottom-right: {items[3][1]}.",
        ]
        prompt = (
            f"Semi-realistic editorial digital painting game asset sheet, fine dark ink outlines, subtle pen cross-hatching, "
            f"muted natural colors, clean 2x2 grid of 4 isolated standalone character accessories centered in each quadrant with generous padding, "
            f"solid flat bright magenta background #FF00FF, no character wearing them, no grid lines, no labels, no shadows. "
            f"{' '.join(cell_descs)} Avoid: {negative}."
        )
        batches.append({
            "batch_id": bid, "kind": "rig_accessory", "grid_w": 2, "grid_h": 2, "n_cells": 4,
            "style_pack": STYLE_PACK, "category": "accessories", "prompt": prompt, "negative": negative,
            "aspect_ratio": "1:1", "filename_hint": f"{bid}.png", "genre": cat_label,
        })
        for ci, (item_slug, item_desc) in enumerate(items):
            tags = ["riggable", "accessory", "mix_and_match", f"socket:{socket_name}",
                    f"accessory_type:{cat_label}", EXPANSION_TAG]
            specs.append({
                "spec_id": f"{bid}__c{ci}", "batch_id": bid, "cell_index": ci,
                "category": "accessories", "subcategory": cat_label, "subject": item_slug,
                "variant": socket_name, "style_pack": STYLE_PACK, "tags": json.dumps(tags),
                "description": item_desc, "prompt": prompt, "negative": negative, "style_prefix": prefix,
                "target_w": 512, "target_h": 512, "tileable": 0, "perspective": "front_straight",
                "pivot_x": 0.5, "pivot_y": 0.5, "has_alpha_intended": 1,
            })

    for i, (cl_slug, slot, cl_desc) in enumerate(CLOTHING_PACKS):
        bt_slug = BODY_CYCLE[i % len(BODY_CYCLE)]
        bid = f"{STYLE_PACK}__rig_clothing__{cl_slug}"
        prompt = (
            f"Semi-realistic editorial digital painting character wardrobe asset, fine dark ink outlines, subtle pen cross-hatching, "
            f"muted natural colors, clean cutout puppet style, {cl_desc}, pose-locked to match the canonical straight-on front-facing A-pose "
            f"silhouette proportions with no mannequin and no person inside, solid flat bright magenta background #FF00FF, no floor, no shadow, no text. "
            f"Avoid: {negative}."
        )
        batches.append({
            "batch_id": bid, "kind": "rig_clothing", "grid_w": 1, "grid_h": 1, "n_cells": 1,
            "style_pack": STYLE_PACK, "category": "clothing", "prompt": prompt, "negative": negative,
            "aspect_ratio": "9:16", "filename_hint": f"{bid}.png", "genre": slot,
        })
        tags = ["riggable", "clothing", "mix_and_match", f"slot:{slot}", f"body_type:{bt_slug}", EXPANSION_TAG]
        specs.append({
            "spec_id": f"{bid}__c0", "batch_id": bid, "cell_index": 0,
            "category": "clothing", "subcategory": slot, "subject": cl_slug, "variant": bt_slug,
            "style_pack": STYLE_PACK, "tags": json.dumps(tags), "description": cl_desc,
            "prompt": prompt, "negative": negative, "style_prefix": prefix,
            "target_w": 887, "target_h": 1774, "tileable": 0, "perspective": "front_apose",
            "pivot_x": 0.5, "pivot_y": 1.0, "has_alpha_intended": 1,
        })
    return batches, specs


def validate_unique(batches: list[dict], specs: list[dict]) -> None:
    bids = [b["batch_id"] for b in batches]
    sids = [s["spec_id"] for s in specs]
    acc = [s["subject"] for s in specs if s["category"] == "accessories"]
    clo = [(s["subject"], s["variant"]) for s in specs if s["category"] == "clothing"]
    for name, lst in (("batch_id", bids), ("spec_id", sids), ("accessory subject", acc), ("clothing subject+variant", clo)):
        if len(lst) != len(set(lst)):
            raise SystemExit(f"duplicate {name} within expansion list")


def _is_locked(e: BaseException) -> bool:
    m = str(e).lower()
    return "locked" in m or "busy" in m


def insert_idempotent(db_path: Path, batches: list[dict], specs: list[dict], dry_run: bool = False,
                      retries: int = 12) -> dict[str, Any]:
    delay = 0.5
    for attempt in range(retries):
        conn = None
        try:
            conn = sqlite3.connect(str(db_path), timeout=30.0, isolation_level=None)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA busy_timeout=30000")
            existing_batches = {r[0] for r in conn.execute("SELECT batch_id FROM batches")}
            existing_specs = {r[0] for r in conn.execute("SELECT spec_id FROM specs")}
            existing_acc_subjects = {r[0] for r in conn.execute(
                "SELECT subject FROM specs WHERE category='accessories' AND batch_id NOT IN (%s)"
                % ",".join("?" * len(batches)), [b["batch_id"] for b in batches])}
            new_batches = [b for b in batches if b["batch_id"] not in existing_batches]
            new_specs = [s for s in specs if s["spec_id"] not in existing_specs]
            collide = sorted({s["subject"] for s in new_specs
                              if s["category"] == "accessories" and s["subject"] in existing_acc_subjects})
            if collide:
                raise SystemExit(f"accessory subject collision with existing rows: {collide}")

            res = {
                "built_accessory_sheets": sum(b["kind"] == "rig_accessory" for b in batches),
                "built_accessory_items": sum(s["category"] == "accessories" for s in specs),
                "built_clothing_packs": sum(b["kind"] == "rig_clothing" for b in batches),
                "new_accessory_sheets": sum(b["kind"] == "rig_accessory" for b in new_batches),
                "new_accessory_items": sum(s["category"] == "accessories" for s in new_specs),
                "new_clothing_packs": sum(b["kind"] == "rig_clothing" for b in new_batches),
                "inserted_batches": len(new_batches),
                "inserted_specs": len(new_specs),
                "skipped_batches": len(batches) - len(new_batches),
                "attempts": attempt + 1,
            }
            if dry_run:
                res["dry_run"] = True
                return res

            conn.execute("BEGIN IMMEDIATE")
            try:
                # recompute inside the write lock so concurrent writers can't race the indexes
                existing_batches = {r[0] for r in conn.execute("SELECT batch_id FROM batches")}
                existing_specs = {r[0] for r in conn.execute("SELECT spec_id FROM specs")}
                new_batches = [b for b in batches if b["batch_id"] not in existing_batches]
                new_specs = [s for s in specs if s["spec_id"] not in existing_specs]
                max_bi = conn.execute("SELECT COALESCE(MAX(batch_index), -1) FROM batches").fetchone()[0]
                max_qp = conn.execute("SELECT COALESCE(MAX(queue_pos), -1) FROM batches").fetchone()[0]
                max_si = conn.execute("SELECT COALESCE(MAX(spec_index), -1) FROM specs").fetchone()[0]
                for i, b in enumerate(new_batches):
                    conn.execute(
                        """INSERT INTO batches (batch_index, batch_id, kind, grid_w, grid_h, n_cells, style_pack,
                           category, prompt, negative, aspect_ratio, filename_hint, status, queue_pos, genre)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (max_bi + 1 + i, b["batch_id"], b["kind"], b["grid_w"], b["grid_h"], b["n_cells"],
                         b["style_pack"], b["category"], b["prompt"], b["negative"], b["aspect_ratio"],
                         b["filename_hint"], "pending", max_qp + 1 + i, b["genre"]),
                    )
                for j, s in enumerate(new_specs):
                    conn.execute(
                        """INSERT INTO specs (spec_index, spec_id, batch_id, cell_index, category, subcategory,
                           subject, variant, style_pack, tags, description, prompt, negative, style_prefix,
                           target_w, target_h, tileable, perspective, pivot_x, pivot_y, has_alpha_intended)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (max_si + 1 + j, s["spec_id"], s["batch_id"], s["cell_index"], s["category"],
                         s["subcategory"], s["subject"], s["variant"], s["style_pack"], s["tags"],
                         s["description"], s["prompt"], s["negative"], s["style_prefix"], s["target_w"],
                         s["target_h"], s["tileable"], s["perspective"], s["pivot_x"], s["pivot_y"],
                         s["has_alpha_intended"]),
                    )
                conn.execute("COMMIT")
            except Exception:
                try:
                    conn.execute("ROLLBACK")
                except Exception:
                    pass
                raise
            res.update({
                "new_accessory_sheets": sum(b["kind"] == "rig_accessory" for b in new_batches),
                "new_accessory_items": sum(s["category"] == "accessories" for s in new_specs),
                "new_clothing_packs": sum(b["kind"] == "rig_clothing" for b in new_batches),
                "inserted_batches": len(new_batches),
                "inserted_specs": len(new_specs),
                "skipped_batches": len(batches) - len(new_batches),
            })
            return res
        except sqlite3.OperationalError as e:
            if _is_locked(e) and attempt < retries - 1:
                time.sleep(delay)
                delay = min(delay * 2, 8.0)
                continue
            raise
        finally:
            if conn is not None:
                conn.close()
    raise RuntimeError("unreachable")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    packs = json.loads(PACKS_PATH.read_text())
    batches, specs = build(packs)
    validate_unique(batches, specs)
    print(json.dumps(insert_idempotent(args.db, batches, specs, dry_run=args.dry_run), indent=2))


if __name__ == "__main__":
    main()
