#!/usr/bin/env python3
"""Append 200 diverse riggable characters (400 paired rig_body + rig_expr batches) plus
16 swappable accessory sheets (64 accessories) and 28 standalone clothing packs to db/assets.db.

Idempotent (safe to re-run; skips any existing batch_id / spec_id) and never modifies or deletes
existing rows. Deterministic fixed seed so the 200-character roster is 100% reproducible.

Usage:
    python3 pipeline/append_rig_characters.py --dry-run
    python3 pipeline/append_rig_characters.py
"""
from __future__ import annotations

import argparse
import json
import random
import sqlite3
from pathlib import Path
from typing import Any

PIPELINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PIPELINE_DIR.parent
DEFAULT_DB = REPO_ROOT / "db" / "assets.db"
PACKS_PATH = PIPELINE_DIR / "style_packs.json"
STYLE_PACK = "riggable_puppet"

BODY_TYPES = [
    ("slim", "slim slender build with narrow shoulders"),
    ("petite", "petite compact build with smaller frame"),
    ("average", "average balanced medium build"),
    ("athletic", "athletic toned build with defined shoulders"),
    ("tall", "tall lanky build with long limbs"),
    ("stocky", "stocky sturdy build with solid frame"),
    ("broad", "broad-shouldered muscular heavy-set build"),
    ("plus-size", "plus-size fuller-figured build with soft proportions"),
]

AGES = [
    ("late teens", "19-year-old"),
    ("early 20s", "23-year-old"),
    ("late 20s", "28-year-old"),
    ("30s", "34-year-old"),
    ("40s", "44-year-old"),
    ("50s", "54-year-old"),
    ("60s", "63-year-old"),
    ("70s", "72-year-old"),
]

GENDERS = [
    ("woman", "woman"),
    ("man", "man"),
    ("nonbinary", "androgynous person"),
]

HERITAGE_SKIN = [
    ("West African", "deep rich espresso-brown skin"),
    ("East African", "warm dark mahogany skin"),
    ("African American", "medium-dark caramel-brown skin"),
    ("South Asian", "warm golden-brown skin"),
    ("Southeast Asian", "warm tan olive-brown skin"),
    ("East Asian", "light warm ivory skin"),
    ("Middle Eastern", "warm olive skin"),
    ("Mediterranean", "sun-kissed olive skin"),
    ("Latina/Latino", "warm bronze-tan skin"),
    ("Indigenous", "warm copper-tan skin"),
    ("Northern European", "fair freckled porcelain skin"),
    ("Central European", "light rosy-peach skin"),
    ("Mixed heritage", "warm honey-tan skin"),
]

HAIRSTYLES = [
    "short cropped natural curls",
    "long braided locs falling past the shoulders",
    "messy wavy bob with side bangs",
    "neat grey-streaked buzz cut",
    "thick curly auburn shoulder-length hair",
    "slicked-back dark pompadour",
    "twin space buns with loose framing strands",
    "long straight jet-black hair parted down the middle",
    "bleached platinum textured crop",
    "voluminous natural afro",
    "silver-white shoulder-length waves",
    "shaved sides with a curly top fade",
    "high messy top-knot bun",
    "shaggy 70s wolf-cut mullet",
    "neat side-parted chestnut hair",
    "bald head with warm expressive brows",
    "long copper braids",
    "short pixie cut with choppy fringe",
    "shoulder-length dark dreads tied half-up",
    "fluffy salt-and-pepper wavy hair",
]

FACIAL_FEATURES_NEUTRAL = [
    "warm friendly expression and natural brows",
    "subtle freckles across the nose and calm smile",
    "thick expressive eyebrows and confident smirk",
    "bright alert eyes and gentle smile",
    "weathered smile lines and steady expression",
    "sharp cheekbones and composed neutral look",
]
FACIAL_FEATURES_MASC = FACIAL_FEATURES_NEUTRAL + [
    "clean-shaven warm friendly expression",
    "trimmed full beard and mustache",
    "light stubble and thoughtful half-smile",
    "bushy walrus mustache and laugh lines",
    "neat goatee and relaxed neutral gaze",
]

# 20 distinct clothing archetypes -> (slug_tag, archetype_name, outfits_list)
CLOTHING_ARCHETYPES: list[tuple[str, str, list[str]]] = [
    ("tailored", "Tailored Suit", [
        "charcoal double-breasted wool blazer over cream turtleneck, pleated grey trousers, oxblood leather oxfords",
        "forest-green corduroy two-piece suit over crisp white button-down, brown leather brogues",
        "navy pinstripe vest and rolled-sleeve dress shirt, tailored slate slacks, polished black loafers",
        "camel tailored blazer over striped Breton shirt, dark espresso chinos, tan suede derby shoes",
    ]),
    ("streetwear", "Streetwear", [
        "oversized sage utility bomber jacket over graphic vintage tee, wide-leg raw denim jeans, chunky retro sneakers",
        "color-blocked rust-and-cream varsity jacket over ribbed tank, relaxed cargo pants, white canvas high-tops",
        "cropped charcoal boxy coach jacket, pleated baggy khaki trousers, suede skate sneakers",
        "washed indigo oversized denim overshirt over ochre tee, tapered black joggers, leather court sneakers",
    ]),
    ("workwear", "Workwear & Overalls", [
        "heavy duck-canvas brown carpenter overalls over faded flannel shirt, scuffed steel-toe work boots",
        "indigo chore coat with brass buttons over henley shirt, double-knee olive work pants, laced logger boots",
        "faded olive mechanic jumpsuit with rolled sleeves and waist belt, sturdy black leather service boots",
        "waxed canvas shop apron over chambray work shirt, selvedge denim jeans, tan moc-toe boots",
    ]),
    ("vintage70s", "Vintage 70s/80s/90s", [
        "burnt-orange 70s suede fringe vest over patterned collared shirt, flared indigo jeans, stacked brown boots",
        "teal-and-plum 80s windbreaker shell jacket over white tee, stonewashed straight jeans, classic leather runners",
        "90s grunge plaid flannel layered over band tee, distressed charcoal jeans, scuffed combat boots",
        "retro mustard polo cardigan, high-waisted houndstooth trousers, two-tone saddle shoes",
    ]),
    ("punk_alt", "Punk & Alt", [
        "cropped distressed black leather moto jacket with silver zippers over striped knit, tartan pleated pants, chunky lace-up boots",
        "long dark plum velvet frock coat over lace-trimmed black blouse, fitted black trousers, buckled ankle boots",
        "patched charcoal denim vest over mesh-sleeved black top, cuffed black work pants, platform creeper shoes",
        "asymmetric draped charcoal knit tunic, dark burgundy fitted trousers, heavy-sole leather boots",
    ]),
    ("techwear", "Techwear", [
        "matte-black articulated shell anorak with taped seams, tapered technical cargo trousers, sleek trail runners",
        "olive-drab modular multi-pocket field vest over charcoal mock-neck base layer, articulated nylon pants, black tactical boots",
        "slate-grey waterproof cropped parka with storm flap, zippered technical joggers, waterproof hiking sneakers",
        "graphite minimalist utility overshirt with magnetic pockets, matte-black tapered pants, monochrome knit sneakers",
    ]),
    ("athletic", "Athletic & Trackwear", [
        "retro maroon-and-cream striped track jacket over athletic tee, matching track pants, cushioned running shoes",
        "cobalt breathable half-zip wind shirt, charcoal athletic shorts over compression leggings, bright trainers",
        "forest-green heavyweight rugby jersey with white collar, relaxed cotton twill pants, classic gum-sole trainers",
        "terracotta color-block cycling jersey jacket, dark tapered warm-up pants, sleek mesh sneakers",
    ]),
    ("knitwear", "Cozy Knitwear", [
        "chunky oatmeal cable-knit fisherman sweater, corduroy rust-brown trousers, suede desert boots",
        "hand-knit Fair Isle patterned wool pullover, soft olive tapered pants, warm leather clogs",
        "oversized moss-green waffle cardigan over cream linen tee, wide charcoal wool pants, soft leather loafers",
        "deep burgundy ribbed turtleneck sweater, pleated camel midi skirt with tights, brown ankle boots",
    ]),
    ("uniform_lab", "Lab & Specialist Uniform", [
        "crisp white knee-length scientist lab coat over slate sweater, dark navy trousers, clean leather lace-ups",
        "double-breasted white chef jacket with rolled cuffs, houndstooth kitchen trousers, black non-slip clogs",
        "teal medical scrubs tunic with chest pockets, matching scrub trousers, supportive white-and-grey sneakers",
        "navy aviation technician coveralls with embroidered patches, reinforced black utility boots",
    ]),
    ("outdoor", "Outdoor & Hiking", [
        "ochre-and-slate insulated fleece pullover, ripstop olive hiking trousers with webbing belt, brown trail boots",
        "rust waterproof mountain shell jacket over merino knit, khaki convertible trekking pants, rugged hiking boots",
        "quilted pine-green down vest over plaid flannel shirt, brushed canvas field pants, laced duck boots",
        "sand-colored safari utility shirt with rolled sleeves, olive cargo trousers, worn suede desert boots",
    ]),
    ("bohemian", "Bohemian & Artisan", [
        "embroidered indigo linen tunic with rolled cuffs, flowing terracotta wide-leg trousers, woven leather sandals",
        "patchwork woven kimono jacket over cream cotton shirt, relaxed taupe linen pants, soft suede moccasins",
        "rust block-printed tiered maxi skirt with tucked cream peasant blouse, braided brown leather flats",
        "ochre raw-silk loose overshirt over earthy knit vest, wide olive culottes, tan leather ankle boots",
    ]),
    ("dresses", "Dresses & Skirts", [
        "tailored navy wool A-line pinafore dress over crisp ivory Peter Pan collar blouse, dark tights, Mary Jane shoes",
        "emerald wrap midi dress with belted waist and three-quarter sleeves, low-heeled cognac leather boots",
        "terracotta pleated midi skirt with tucked charcoal ribbed knit top and leather belt, classic black loafers",
        "denim button-front shirtdress with rolled sleeves and canvas belt, white canvas low-top sneakers",
    ]),
    ("coats", "Trenchcoats & Parkas", [
        "classic khaki double-breasted belted trenchcoat over charcoal sweater, slim black trousers, chelsea boots",
        "long camel wool overcoat over navy turtleneck, tailored grey trousers, polished brown dress boots",
        "olive fishtail parka with drawstring waist over striped shirt, dark indigo jeans, lug-sole leather boots",
        "deep burgundy wool peacoat with brass buttons, cream corduroy pants, dark brown lace-up boots",
    ]),
    ("academic", "Academic & Tweed", [
        "herringbone brown tweed blazer with elbow patches over argyle sweater vest, olive chinos, leather brogues",
        "burgundy knitted vest over oxford button-down shirt, pleated dark wool trousers, classic penny loafers",
        "slate wool cardigan over collared patterned blouse, tailored plaid trousers, lace-up oxford flats",
        "moss-green corduroy jacket over cream turtleneck, cuffed dark wool slacks, tan leather chelsea boots",
    ]),
    ("music_studio", "Studio Musician & Artist", [
        "paint-splattered natural linen artist smock over striped tee, relaxed denim trousers, worn canvas sneakers",
        "vintage black suede Western-yoke jacket over faded tee, slim charcoal jeans, pointed leather boots",
        "striped mohair knit sweater over collared shirt, cropped wide-leg black trousers, classic derby shoes",
        "oversized sage corduroy overshirt over vintage synth-print tee, relaxed olive pants, suede low-tops",
    ]),
    ("formal", "Evening & Formal", [
        "midnight-blue shawl-collar dinner jacket over crisp pleated shirt, black tailored trousers, patent oxfords",
        "deep emerald satin-lapel tailored pantsuit with silk camisole, pointed dark leather dress flats",
        "burgundy velvet blazer over black mock-neck top, tailored charcoal trousers, polished black chelsea boots",
        "champagne structured midi sheath dress with cropped black bolero jacket, low block-heel shoes",
    ]),
    ("maritime", "Coastal & Maritime", [
        "yellow waxed oilskin rain jacket over navy-and-white Breton sweater, cuffed canvas trousers, rubber deck boots",
        "heavy navy wool fisherman gansey sweater, weathered khaki work pants, brown leather boat shoes",
        "faded chambray sailor overshirt over white tee, rolled cream linen trousers, canvas espadrille sneakers",
        "slate windproof sailing smock, reinforced navy utility pants, gripped coastal boots",
    ]),
    ("western", "Western & Ranch", [
        "denim pearl-snap ranch shirt with suede vest, straight-leg indigo jeans with brass belt buckle, stitched leather cowboy boots",
        "tan shearling-lined canvas ranch coat over plaid shirt, rugged khaki work jeans, worn brown roper boots",
        "rust embroidered western shirt tucked into dark denim skirt, tooled leather belt, tan ankle western boots",
        "charcoal wool overshirt over cream henley, distressed brown canvas pants, stacked-heel leather boots",
    ]),
    ("retro_tech", "Retro Computing & Hardware", [
        "faded sage pocket-protector short-sleeve button-down over white tee, pleated khaki slacks, sensible brown leather shoes",
        "navy zip-up fleece vest over plaid flannel shirt, straight-leg stonewashed jeans, classic grey running shoes",
        "charcoal ESD-safe technician jacket with chest pockets over tee, dark cargo trousers, rubber-sole sneakers",
        "retro cream-and-orange knit zip polo, dark corduroy trousers, vintage leather court trainers",
    ]),
    ("culinary_cafe", "Cafe & Maker", [
        "forest-green canvas barista apron over rolled-sleeve striped shirt, dark olive chinos, comfortable brown boots",
        "rust linen baker tunic over white tee, relaxed charcoal check trousers, leather kitchen clogs",
        "indigo denim florist apron over ochre ribbed knit top, cuffed wide jeans, tan canvas high-tops",
        "charcoal leather-trimmed woodworker apron over grey henley, heavy twill work pants, laced work boots",
    ]),
]

ARCHETYPE_ROLES = [
    "systems programmer", "indie game developer", "audio engineer", "hardware tinkerer",
    "industrial designer", "botanist", "coffee roaster", "architect", "record store clerk",
    "investigative journalist", "synth builder", "bike mechanic", "ceramicist", "film editor",
    "marine biologist", "bookbinder", "street photographer", "pastry chef", "robotics researcher",
    "radio host", "printmaker", "archivist", "luthiery apprentice", "urban planner",
]

# 16 Accessory 2x2 sheets = 64 swappable accessories
ACCESSORY_SHEETS: list[tuple[str, str, str, list[tuple[str, str]]]] = [
    # (sheet_slug, target_socket, category_label, [(item_slug, item_desc), x4])
    ("eyewear_classic", "eyes", "eyewear", [
        ("round_wire_glasses", "round thin brass wire-frame eyeglasses, front-facing"),
        ("horn_rimmed_glasses", "thick tortoiseshell horn-rimmed glasses, front-facing"),
        ("cat_eye_glasses", "retro dark-burgundy cat-eye eyeglasses, front-facing"),
        ("half_rim_readers", "sleek charcoal half-rim reading glasses, front-facing"),
    ]),
    ("eyewear_shades", "eyes", "eyewear", [
        ("aviator_sunglasses", "classic gold-frame dark-green aviator sunglasses, front-facing"),
        ("wayfarer_shades", "matte-black chunky retro sunglasses, front-facing"),
        ("amber_tinted_rounds", "70s round amber-tinted sunglasses with thin metal frame, front-facing"),
        ("sport_wrap_shades", "sleek dark slate wraparound sport sunglasses, front-facing"),
    ]),
    ("eyewear_specialty", "eyes", "eyewear", [
        ("brass_goggles", "vintage leather-and-brass workshop goggles, front-facing"),
        ("safety_goggles", "clear industrial lab safety goggles with teal strap, front-facing"),
        ("cyber_visor", "slim matte-black retro-futuristic visor shades with cyan strip, front-facing"),
        ("monocle_chain", "brass jeweler loupe monocle with delicate chain, front-facing"),
    ]),
    ("headwear_caps", "head_top", "headwear", [
        ("navy_baseball_cap", "worn navy canvas baseball cap worn forward, front-facing"),
        ("backwards_cap", "retro burgundy baseball cap worn backwards, front-facing"),
        ("tweed_flat_cap", "herringbone brown wool flat cap, front-facing"),
        ("olive_bucket_hat", "washed olive cotton bucket hat with stitched brim, front-facing"),
    ]),
    ("headwear_knit", "head_top", "headwear", [
        ("mustard_beanie", "chunky ribbed mustard-yellow wool beanie hat, front-facing"),
        ("charcoal_watch_cap", "cuffed charcoal fisherman watch cap beanie, front-facing"),
        ("crimson_beret", "classic soft crimson wool French beret, front-facing"),
        ("knit_headband", "wide cream cable-knit winter ear-warmer headband, front-facing"),
    ]),
    ("headwear_brim", "head_top", "headwear", [
        ("felt_fedora", "warm brown felt fedora hat with dark grosgrain ribbon, front-facing"),
        ("straw_sun_hat", "woven natural straw wide-brim sun hat with navy band, front-facing"),
        ("ranch_cowboy_hat", "weathered tan felt western ranch hat, front-facing"),
        ("rain_souwester", "classic yellow waxed-canvas maritime rain hat, front-facing"),
    ]),
    ("headwear_work_audio", "head_top", "headwear", [
        ("studio_headphones", "chunky retro matte-black over-ear studio headphones, front-facing"),
        ("yellow_hard_hat", "scuffed yellow construction safety hard hat, front-facing"),
        ("chef_toque", "crisp pleated white linen chef toque hat, front-facing"),
        ("welding_helmet_up", "flippable dark charcoal workshop welding mask worn raised, front-facing"),
    ]),
    ("neckwear_scarves", "neck_acc", "neckwear", [
        ("plaid_wool_scarf", "cozy draped forest-green and ochre plaid wool scarf, front-facing"),
        ("knit_infinity_scarf", "chunky burgundy cable-knit neck warmer scarf, front-facing"),
        ("red_bandana", "classic knotted paisley crimson cotton bandana neckerchief, front-facing"),
        ("silk_ascot", "patterned navy-and-gold silk ascot cravat, front-facing"),
    ]),
    ("neckwear_ties_badges", "neck_acc", "neckwear", [
        ("striped_necktie", "knotted navy-and-burgundy diagonal-striped silk necktie, front-facing"),
        ("tweed_bowtie", "neat olive wool bow tie, front-facing"),
        ("conference_lanyard", "woven lanyard with laminated press/tech ID badge, front-facing"),
        ("silver_pendant", "minimalist brushed silver geometric pendant on dark cord, front-facing"),
    ]),
    ("neckwear_gear", "neck_acc", "neckwear", [
        ("neck_headphones", "retro silver-and-black headphones resting around the neck, front-facing"),
        ("stethoscope", "classic matte-black and brushed steel medical stethoscope, front-facing"),
        ("vintage_camera_strap", "35mm silver-and-black film camera hanging on woven neck strap, front-facing"),
        ("brass_whistle_lanyard", "coach brass whistle on braided navy cord, front-facing"),
    ]),
    ("back_packs", "back", "back_gear", [
        ("canvas_backpack", "heritage olive waxed-canvas rucksack with brown leather straps, front-view silhouette"),
        ("tech_commuter_pack", "sleek matte-black waterproof roll-top commuter backpack, front-view"),
        ("leather_satchel", "worn cognac leather crossbody messenger satchel bag, front-view"),
        ("hiking_frame_pack", "rust-and-slate alpine trekking backpack with bedroll, front-view"),
    ]),
    ("back_creative", "back", "back_gear", [
        ("guitar_gig_bag", "padded charcoal acoustic guitar gig bag worn on back, front-view"),
        ("art_portfolio_tube", "black cylindrical drafting/art portfolio tube with shoulder strap, front-view"),
        ("canvas_tote_bag", "heavy natural canvas shoulder tote bag with books peeking out, front-view"),
        ("tool_roll_pack", "brown waxed-canvas mechanic tool sling pack, front-view"),
    ]),
    ("back_specialty", "back", "back_gear", [
        ("cape_mantle", "short tailored charcoal wool shoulder capelet, front-view"),
        ("utility_harness", "olive webbing field gear chest-and-back utility harness, front-view"),
        ("skateboard_pack", "streetwear backpack with wooden skateboard strapped vertically, front-view"),
        ("messenger_courier_bag", "oversized reflective-stripe slate bike courier bag, front-view"),
    ]),
    ("props_tech_cafe", "right_hand_prop", "hand_prop", [
        ("takeaway_coffee", "paper takeaway coffee cup with cardboard sleeve and lid"),
        ("open_laptop", "sleek brushed-aluminum open laptop computer"),
        ("ceramic_mug", "handmade speckled stoneware coffee mug"),
        ("vintage_synthesizer", "compact portable retro mini synthesizer keyboard"),
    ]),
    ("props_tools_work", "right_hand_prop", "hand_prop", [
        ("steel_wrench", "heavy forged steel adjustable mechanic wrench"),
        ("soldering_iron", "electronics bench soldering iron with teal grip"),
        ("wooden_clipboard", "brown hardboard clipboard with clipped blueprint notes"),
        ("vintage_flashlight", "ribbed brass-and-black industrial flashlight"),
    ]),
    ("props_creative_fun", "left_hand_prop", "hand_prop", [
        ("electric_guitar", "classic sunburst solid-body electric guitar"),
        ("retro_film_camera", "classic 35mm rangefinder camera held by hand"),
        ("sketchbook_pencil", "spiral-bound hardcover artist sketchbook with graphite pencil"),
        ("wooden_skateboard", "worn maple cruiser skateboard with teal wheels"),
    ]),
]

# 28 standalone swappable clothing packs (pose-locked to canonical A-pose on #FF00FF)
CLOTHING_PACKS: list[tuple[str, str, str, str]] = [
    # (slug, slot, body_type, prompt_desc)
    ("top_denim_chore_coat", "torso", "average", "indigo selvedge denim chore coat with brass buttons and patch pockets, empty garment floating in front-facing A-pose"),
    ("top_leather_moto", "torso", "slim", "distressed black leather motorcycle jacket with asymmetric silver zipper, empty garment in front-facing A-pose"),
    ("top_tweed_blazer", "torso", "average", "herringbone brown tweed blazer with suede elbow patches over cream shirt, empty garment in front-facing A-pose"),
    ("top_sage_bomber", "torso", "athletic", "oversized sage-green nylon flight bomber jacket with ribbed cuffs, empty garment in front-facing A-pose"),
    ("top_mustard_cardigan", "torso", "average", "chunky knit mustard wool cardigan buttoned halfway, empty garment in front-facing A-pose"),
    ("top_white_lab_coat", "torso", "tall", "crisp white cotton laboratory coat with chest pockets and lapel, empty garment in front-facing A-pose"),
    ("top_tech_anorak", "torso", "athletic", "matte-black technical waterproof pullover anorak with storm flap, empty garment in front-facing A-pose"),
    ("top_plaid_flannel", "torso", "stocky", "rust-and-navy heavy brushed plaid flannel overshirt with rolled sleeves, empty garment in front-facing A-pose"),
    ("top_fisherman_knit", "torso", "broad", "thick oatmeal cable-knit wool fisherman pullover sweater, empty garment in front-facing A-pose"),
    ("top_trenchcoat", "torso", "tall", "classic khaki belted double-breasted trenchcoat, empty garment in front-facing A-pose"),
    ("top_chef_jacket", "torso", "plus-size", "double-breasted crisp white chef jacket with cloth buttons, empty garment in front-facing A-pose"),
    ("top_embroidered_tunic", "torso", "petite", "indigo hand-embroidered bohemian linen tunic with three-quarter sleeves, empty garment in front-facing A-pose"),
    ("top_varsity_jacket", "torso", "athletic", "burgundy-and-cream wool-and-leather varsity letterman jacket, empty garment in front-facing A-pose"),
    ("top_fleece_vest_shirt", "torso", "stocky", "forest-green fleece zip vest layered over pale blue oxford shirt, empty garment in front-facing A-pose"),
    ("bottom_raw_denim", "legs", "average", "straight-leg raw indigo selvedge denim jeans with cuffed hems, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_olive_cargos", "legs", "athletic", "tapered olive-drab ripstop cargo trousers with bellows pockets, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_pleated_wool", "legs", "tall", "charcoal pleated tailored wool dress trousers, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_carpenter_duck", "legs", "broad", "heavy tan duck-canvas double-knee carpenter work pants, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_pleated_midi_skirt", "legs", "petite", "terracotta box-pleated wool midi skirt with dark tights, empty garment in front-facing A-pose"),
    ("bottom_tartan_trousers", "legs", "slim", "dark forest-and-crimson tartan plaid fitted trousers, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_track_pants", "legs", "average", "retro maroon track pants with cream side stripes, empty trousers in front-facing parted-leg A-pose"),
    ("bottom_corduroy_rust", "legs", "plus-size", "wide-wale rust-brown relaxed corduroy trousers, empty trousers in front-facing parted-leg A-pose"),
    ("outfit_canvas_overalls", "full", "average", "heavy brown duck-canvas bib overalls with brass clasps over cream tee, empty garment in front-facing A-pose"),
    ("outfit_mechanic_jumpsuit", "full", "broad", "faded olive utility mechanic coveralls jumpsuit with belted waist, empty garment in front-facing A-pose"),
    ("shoes_combat_boots", "shoes", "average", "pair of scuffed black lace-up leather combat boots, front-facing parted stance"),
    ("shoes_retro_hightops", "shoes", "average", "pair of cream-and-teal retro canvas high-top sneakers, front-facing parted stance"),
    ("shoes_leather_brogues", "shoes", "average", "pair of polished oxblood leather wingtip brogue shoes, front-facing parted stance"),
    ("shoes_hiking_boots", "shoes", "average", "pair of rugged tan suede alpine hiking boots with red laces, front-facing parted stance"),
]


def build_character_roster(n: int = 200, seed: int = 20261222) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    roster: list[dict[str, Any]] = []

    # Balanced body-type rotation (25 of each for n=200) and balanced archetype rotation (10 of each)
    body_pool = [BODY_TYPES[i % len(BODY_TYPES)] for i in range(n)]
    arch_pool = [CLOTHING_ARCHETYPES[i % len(CLOTHING_ARCHETYPES)] for i in range(n)]
    rng.shuffle(body_pool)
    rng.shuffle(arch_pool)

    for idx in range(n):
        num = idx + 1
        bt_slug, bt_desc = body_pool[idx]
        arch_slug, arch_name, outfits = arch_pool[idx]
        outfit = outfits[idx % len(outfits)]
        age_label, age_desc = AGES[(idx * 3 + rng.randint(0, 1)) % len(AGES)]
        gender_slug, gender_desc = GENDERS[idx % len(GENDERS)]
        heritage, skin_desc = HERITAGE_SKIN[(idx * 5 + rng.randint(0, 2)) % len(HERITAGE_SKIN)]
        hair = HAIRSTYLES[(idx * 7 + rng.randint(0, 3)) % len(HAIRSTYLES)]
        ff_pool = FACIAL_FEATURES_NEUTRAL if gender_slug == 'woman' else FACIAL_FEATURES_MASC
        face = ff_pool[(idx * 11 + rng.randint(0, 2)) % len(ff_pool)]
        role = ARCHETYPE_ROLES[(idx * 13 + rng.randint(0, 3)) % len(ARCHETYPE_ROLES)]

        char_id = f"rigchar_{num:03d}_{bt_slug.replace('-', '')}_{arch_slug}"
        display = f"#{num:03d} {arch_name} ({bt_slug}, {gender_slug})"
        desc = (
            f"{age_desc} {heritage} {gender_desc} ({role}), {bt_desc}, {skin_desc}, "
            f"{hair}, {face}, wearing {outfit}"
        )
        roster.append({
            "num": num,
            "char_id": char_id,
            "display": display,
            "body_type": bt_slug,
            "arch_slug": arch_slug,
            "gender": gender_slug,
            "age": age_label,
            "heritage": heritage,
            "role": role,
            "description": desc,
            "outfit": outfit,
        })
    return roster


def build_batches_and_specs(packs: dict[str, Any], n_chars: int = 200) -> tuple[list[dict], list[dict]]:
    pack = packs[STYLE_PACK]
    prefix = pack["style_prefix"]
    negative = pack["negative"]

    batches: list[dict[str, Any]] = []
    specs: list[dict[str, Any]] = []

    # 1. 200 Characters -> 400 paired batches (rig_body + rig_expr)
    roster = build_character_roster(n=n_chars)
    for ch in roster:
        cid = ch["char_id"]
        tags = [
            "riggable",
            "puppet",
            "mix_and_match",
            f"body_type:{ch['body_type']}",
            f"clothing:{ch['arch_slug']}",
            f"gender:{ch['gender']}",
            f"age:{ch['age'].replace(' ', '_')}",
            ch["role"].replace(" ", "_"),
        ]
        tags_json = json.dumps(tags)

        # Call 1: rig_body (9:16, 887x1774)
        body_bid = f"{STYLE_PACK}__rig_body__{cid}"
        body_prompt = (
            f"{prefix}. Subject: {ch['description']}. "
            f"Full head-to-toe front-facing A-pose matching the canonical A-pose reference proportions, "
            f"both arms angled clearly 22-28 degrees away from torso with clean armpit gap, "
            f"legs slightly parted with clean thigh gap, neutral closed-mouth expression, eyes looking straight ahead. "
            f"Avoid: {negative}."
        )
        batches.append({
            "batch_id": body_bid,
            "kind": "rig_body",
            "grid_w": 1,
            "grid_h": 1,
            "n_cells": 1,
            "style_pack": STYLE_PACK,
            "category": "characters",
            "prompt": body_prompt,
            "negative": negative,
            "aspect_ratio": "9:16",
            "filename_hint": f"{body_bid}.png",
            "genre": ch["arch_slug"],
        })
        specs.append({
            "spec_id": f"{body_bid}__c0",
            "batch_id": body_bid,
            "cell_index": 0,
            "category": "characters",
            "subcategory": ch["arch_slug"],
            "subject": cid,
            "variant": "body",
            "style_pack": STYLE_PACK,
            "tags": tags_json,
            "description": ch["description"],
            "prompt": body_prompt,
            "negative": negative,
            "style_prefix": prefix,
            "target_w": 887,
            "target_h": 1774,
            "tileable": 0,
            "perspective": "front_apose",
            "pivot_x": 0.5,
            "pivot_y": 1.0,
            "has_alpha_intended": 1,
        })

        # Call 2: rig_expr (1:1 2x2 expression grid conditioned on head_ref.png)
        expr_bid = f"{STYLE_PACK}__rig_expr__{cid}"
        expr_prompt = (
            f"2x2 grid of 4 identical straight-on front-facing head portraits of the exact same character from the reference head image, "
            f"same hair, same face shape, same ink outlines and muted digital painting style, locked head scale and exact centered alignment in each quadrant, "
            f"solid flat bright magenta background #FF00FF, no borders or grid lines or text. "
            f"Top-left: eyes gently closed blinking, neutral closed mouth. "
            f"Top-right: eyes open, wide open mouth saying 'AH'. "
            f"Bottom-left: eyes open, rounded pursed mouth saying 'OO'. "
            f"Bottom-right: eyes open, wide smiling open teeth mouth saying 'EE'. "
            f"Avoid: {negative}."
        )
        batches.append({
            "batch_id": expr_bid,
            "kind": "rig_expr",
            "grid_w": 2,
            "grid_h": 2,
            "n_cells": 1,
            "style_pack": STYLE_PACK,
            "category": "characters",
            "prompt": expr_prompt,
            "negative": negative,
            "aspect_ratio": "1:1",
            "filename_hint": f"{expr_bid}.png",
            "genre": ch["arch_slug"],
        })
        specs.append({
            "spec_id": f"{expr_bid}__c0",
            "batch_id": expr_bid,
            "cell_index": 0,
            "category": "characters",
            "subcategory": ch["arch_slug"],
            "subject": cid,
            "variant": "rig",
            "style_pack": STYLE_PACK,
            "tags": tags_json,
            "description": ch["description"],
            "prompt": expr_prompt,
            "negative": negative,
            "style_prefix": prefix,
            "target_w": 887,
            "target_h": 1774,
            "tileable": 0,
            "perspective": "front_apose",
            "pivot_x": 0.5,
            "pivot_y": 1.0,
            "has_alpha_intended": 1,
        })

    # 2. 16 Accessory 2x2 sheets (= 64 distinct swappable accessories)
    for sheet_slug, socket_name, cat_label, items in ACCESSORY_SHEETS:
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
            "batch_id": bid,
            "kind": "rig_accessory",
            "grid_w": 2,
            "grid_h": 2,
            "n_cells": 4,
            "style_pack": STYLE_PACK,
            "category": "accessories",
            "prompt": prompt,
            "negative": negative,
            "aspect_ratio": "1:1",
            "filename_hint": f"{bid}.png",
            "genre": cat_label,
        })
        for ci, (item_slug, item_desc) in enumerate(items):
            tags = ["riggable", "accessory", "mix_and_match", f"socket:{socket_name}", f"accessory_type:{cat_label}"]
            specs.append({
                "spec_id": f"{bid}__c{ci}",
                "batch_id": bid,
                "cell_index": ci,
                "category": "accessories",
                "subcategory": cat_label,
                "subject": item_slug,
                "variant": socket_name,
                "style_pack": STYLE_PACK,
                "tags": json.dumps(tags),
                "description": item_desc,
                "prompt": prompt,
                "negative": negative,
                "style_prefix": prefix,
                "target_w": 512,
                "target_h": 512,
                "tileable": 0,
                "perspective": "front_straight",
                "pivot_x": 0.5,
                "pivot_y": 0.5,
                "has_alpha_intended": 1,
            })

    # 3. 28 Standalone swappable clothing packs (pose-locked to canonical A-pose on #FF00FF)
    for cl_slug, slot, bt_slug, cl_desc in CLOTHING_PACKS:
        bid = f"{STYLE_PACK}__rig_clothing__{cl_slug}"
        prompt = (
            f"Semi-realistic editorial digital painting character wardrobe asset, fine dark ink outlines, subtle pen cross-hatching, "
            f"muted natural colors, clean cutout puppet style, {cl_desc}, pose-locked to match the canonical straight-on front-facing A-pose "
            f"silhouette proportions with no mannequin and no person inside, solid flat bright magenta background #FF00FF, no floor, no shadow, no text. "
            f"Avoid: {negative}."
        )
        batches.append({
            "batch_id": bid,
            "kind": "rig_clothing",
            "grid_w": 1,
            "grid_h": 1,
            "n_cells": 1,
            "style_pack": STYLE_PACK,
            "category": "clothing",
            "prompt": prompt,
            "negative": negative,
            "aspect_ratio": "9:16",
            "filename_hint": f"{bid}.png",
            "genre": slot,
        })
        tags = ["riggable", "clothing", "mix_and_match", f"slot:{slot}", f"body_type:{bt_slug}"]
        specs.append({
            "spec_id": f"{bid}__c0",
            "batch_id": bid,
            "cell_index": 0,
            "category": "clothing",
            "subcategory": slot,
            "subject": cl_slug,
            "variant": bt_slug,
            "style_pack": STYLE_PACK,
            "tags": json.dumps(tags),
            "description": cl_desc,
            "prompt": prompt,
            "negative": negative,
            "style_prefix": prefix,
            "target_w": 887,
            "target_h": 1774,
            "tileable": 0,
            "perspective": "front_apose",
            "pivot_x": 0.5,
            "pivot_y": 1.0,
            "has_alpha_intended": 1,
        })

    return batches, specs


def insert_idempotent(db_path: Path, batches: list[dict], specs: list[dict], dry_run: bool = False) -> dict[str, int]:
    conn = sqlite3.connect(str(db_path), timeout=20)
    conn.row_factory = sqlite3.Row
    existing_batches = {r[0] for r in conn.execute("SELECT batch_id FROM batches")}
    existing_specs = {r[0] for r in conn.execute("SELECT spec_id FROM specs")}

    new_batches = [b for b in batches if b["batch_id"] not in existing_batches]
    new_specs = [s for s in specs if s["spec_id"] not in existing_specs]

    max_bi = conn.execute("SELECT COALESCE(MAX(batch_index), -1) FROM batches").fetchone()[0]
    max_qp = conn.execute("SELECT COALESCE(MAX(queue_pos), -1) FROM batches").fetchone()[0]
    max_si = conn.execute("SELECT COALESCE(MAX(spec_index), -1) FROM specs").fetchone()[0]

    if dry_run:
        conn.close()
        return {
            "total_built_batches": len(batches),
            "total_built_specs": len(specs),
            "new_batches": len(new_batches),
            "new_specs": len(new_specs),
            "skipped_batches": len(batches) - len(new_batches),
        }

    conn.execute("BEGIN IMMEDIATE")
    try:
        for i, b in enumerate(new_batches):
            conn.execute(
                """INSERT INTO batches (
                    batch_index, batch_id, kind, grid_w, grid_h, n_cells, style_pack, category,
                    prompt, negative, aspect_ratio, filename_hint, status, queue_pos, genre
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    max_bi + 1 + i,
                    b["batch_id"],
                    b["kind"],
                    b["grid_w"],
                    b["grid_h"],
                    b["n_cells"],
                    b["style_pack"],
                    b["category"],
                    b["prompt"],
                    b["negative"],
                    b["aspect_ratio"],
                    b["filename_hint"],
                    "pending",
                    max_qp + 1 + i,
                    b["genre"],
                ),
            )
        for j, s in enumerate(new_specs):
            conn.execute(
                """INSERT INTO specs (
                    spec_index, spec_id, batch_id, cell_index, category, subcategory, subject, variant,
                    style_pack, tags, description, prompt, negative, style_prefix,
                    target_w, target_h, tileable, perspective, pivot_x, pivot_y, has_alpha_intended
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    max_si + 1 + j,
                    s["spec_id"],
                    s["batch_id"],
                    s["cell_index"],
                    s["category"],
                    s["subcategory"],
                    s["subject"],
                    s["variant"],
                    s["style_pack"],
                    s["tags"],
                    s["description"],
                    s["prompt"],
                    s["negative"],
                    s["style_prefix"],
                    s["target_w"],
                    s["target_h"],
                    s["tileable"],
                    s["perspective"],
                    s["pivot_x"],
                    s["pivot_y"],
                    s["has_alpha_intended"],
                ),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return {
        "total_built_batches": len(batches),
        "total_built_specs": len(specs),
        "inserted_batches": len(new_batches),
        "inserted_specs": len(new_specs),
        "skipped_batches": len(batches) - len(new_batches),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--chars", type=int, default=200)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    packs = json.loads(PACKS_PATH.read_text())
    batches, specs = build_batches_and_specs(packs, n_chars=args.chars)
    res = insert_idempotent(args.db, batches, specs, dry_run=args.dry_run)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
