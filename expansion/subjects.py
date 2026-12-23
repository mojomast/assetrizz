"""Canonical 850-subject TV expansion target list.

Counts: 150 environments + 700 props/effects = 850 unique subjects.
"""
from __future__ import annotations

from typing import Iterable


def _slug(name: str) -> str:
    out = []
    for ch in name.lower():
        if ch.isalnum():
            out.append(ch)
        elif ch in {"'", "’"}:
            continue
        else:
            out.append("_")
    slug = "".join(out)
    while "__" in slug:
        slug = slug.replace("__", "_")
    return slug.strip("_")


def _subjects(kind: str, group: str, names: Iterable[str], pack: str) -> list[dict]:
    rows = []
    for index, name in enumerate(names, start=1):
        rows.append(
            {
                "index": index,
                "kind": kind,
                "group": group,
                "name": name,
                "subject_id": _slug(name),
                "priority_pack": pack,
            }
        )
    return rows


RESIDENTIAL = [
    "Modern apartment living room",
    "Small studio apartment",
    "Suburban family living room",
    "Luxury penthouse living room",
    "Rundown apartment",
    "Rural cottage interior",
    "1990s family living room",
    "Modern residential kitchen",
    "Small apartment kitchen",
    "Rustic farmhouse kitchen",
    "Family dining room",
    "Master bedroom",
    "Child's bedroom",
    "Teenager's bedroom",
    "Guest bedroom",
    "Residential bathroom",
    "Apartment hallway",
    "Apartment building lobby",
    "Residential staircase",
    "Basement recreation room",
    "Residential laundry room",
    "Home office",
    "Gaming bedroom",
    "Garage workshop",
    "Residential attic",
    "Front porch",
    "Backyard patio",
    "Residential swimming pool",
    "Trailer home interior",
    "Cabin interior during winter",
]

WORKPLACE = [
    "Open-plan corporate office",
    "Executive office",
    "Small private office",
    "Conference room",
    "Office cubicle area",
    "Reception desk and waiting area",
    "Employee break room",
    "Server room",
    "Technical support office",
    "Warehouse interior",
    "Factory floor",
    "Mechanical workshop",
    "Scientific laboratory",
    "School classroom",
    "University lecture hall",
    "School hallway",
    "Public library interior",
    "Hospital examination room",
    "Hospital waiting room",
    "Hospital ward",
    "Police station",
    "Police interrogation room",
    "Courtroom",
    "City council chamber",
    "Municipal government office",
]

TV_PRODUCTION = [
    "Modern news studio",
    "1990s local news studio",
    "Small public-access television studio",
    "Breaking-news desk",
    "Weather presentation studio",
    "Sports commentary desk",
    "Late-night talk-show stage",
    "Daytime talk-show set",
    "Intimate two-person interview set",
    "Multi-guest panel discussion set",
    "Political debate stage",
    "Quiz-show stage",
    "Game-show stage",
    "Cooking-show kitchen",
    "Product demonstration studio",
    "Home-shopping television set",
    "Podcast recording studio",
    "Stand-up comedy stage",
    "Documentary presenter studio",
    "Television control room",
]

COMMERCIAL = [
    "Casual restaurant dining room",
    "Fine-dining restaurant",
    "Fast-food restaurant",
    "Commercial restaurant kitchen",
    "Commercial dishwashing station",
    "Restaurant storage room",
    "Coffee shop interior",
    "Coffee shop counter",
    "Bakery",
    "Pizza restaurant",
    "Roadside diner",
    "Tavern interior",
    "Grocery store aisle",
    "Grocery checkout",
    "Convenience store",
    "Hardware store",
    "Clothing store",
    "Electronics shop",
    "Pharmacy",
    "Shopping mall corridor",
    "Hotel lobby",
    "Hotel room",
    "Hotel conference room",
    "Bank lobby",
    "Hair salon",
    "Laundromat",
    "Car dealership",
    "Gas station convenience store",
    "Movie theater auditorium",
    "Wedding reception hall",
]

OUTDOOR = [
    "Contemporary downtown street",
    "Canadian small-town main street",
    "Snow-covered Canadian main street",
    "Residential street",
    "Industrial district",
    "Alleyway",
    "Rooftop overlooking city",
    "City intersection",
    "Public park",
    "Playground",
    "Outdoor cafe",
    "Bus stop",
    "Railway station platform",
    "Airport exterior",
    "Highway",
    "Rural road",
    "Farm exterior",
    "Forest road",
    "Lakeside cabin exterior",
    "Fishing harbor",
    "Beachfront boardwalk",
    "Abandoned mining town",
    "Active mining facility",
    "Hockey arena exterior",
    "Municipal building exterior",
]

TRANSPORT = [
    "Compact car front seats",
    "Compact car rear seats",
    "Pickup truck interior",
    "Delivery van interior",
    "Taxi interior",
    "Public transit bus",
    "School bus",
    "Passenger train",
    "Subway carriage",
    "Railway locomotive",
    "Commercial airplane cabin",
    "Airplane cockpit",
    "Passenger ferry",
    "Fishing boat cabin",
    "Ship bridge",
    "Spaceship cockpit",
    "Spaceship corridor",
    "Spaceship living quarters",
    "Space station observation deck",
    "Space station engineering room",
]

KITCHEN = [
    "Refrigerator", "Double-door refrigerator", "Freezer", "Commercial refrigerator",
    "Dishwasher", "Commercial dishwasher", "Electric oven", "Gas oven", "Microwave",
    "Toaster", "Toaster oven", "Espresso machine", "Drip coffee maker", "Coffee grinder",
    "Electric kettle", "Blender", "Food processor", "Stand mixer", "Deep fryer",
    "Commercial grill", "Frying pan", "Saucepan", "Stock pot", "Cooking pot", "Wok",
    "Baking sheet", "Casserole dish", "Mixing bowl", "Measuring jug", "Colander",
    "Cutting board", "Rolling pin", "Kitchen scale", "Strainer", "Steamer basket",
    "Tea kettle", "Coffee pot", "Teapot", "Oven mitt", "Pot lid", "Chef's knife",
    "Bread knife", "Butter knife", "Fork", "Spoon", "Teaspoon", "Soup ladle", "Spatula",
    "Whisk", "Tongs", "Can opener", "Bottle opener", "Vegetable peeler", "Cheese grater",
    "Measuring spoons", "Measuring cup", "Wooden spoon", "Serving spoon", "Pizza cutter",
    "Kitchen scissors", "Dinner plate", "Side plate", "Soup bowl", "Salad bowl",
    "Coffee mug", "Tea cup", "Saucer", "Drinking glass", "Water pitcher", "Serving tray",
    "Sugar bowl", "Cream jug", "Salt shaker", "Pepper shaker", "Napkin dispenser",
    "Condiment holder", "Tablecloth", "Placemat", "Cake stand", "Cake server",
    "Kitchen sink", "Dish rack", "Stack of dirty dishes", "Stack of clean dishes",
    "Restaurant order ticket", "Order ticket holder", "Restaurant menu", "Menu board",
    "Food preparation counter", "Commercial storage shelf", "Kitchen timer", "Apron",
    "Chef hat", "Cleaning sponge", "Dish soap bottle", "Mop bucket",
    "Restaurant service bell", "Food delivery box", "Takeout container",
    "Restaurant bill folder",
]

HANDHELD = [
    "Smartphone", "Flip phone", "Wallet", "Purse", "Backpack", "Briefcase", "Handbag",
    "Suitcase", "Key ring", "Individual key", "Wristwatch", "Pocket watch", "Sunglasses",
    "Reading glasses", "Comb", "Hairbrush", "Hand mirror", "Umbrella", "Water bottle",
    "Reusable shopping bag", "Television remote", "Flashlight", "Candle", "Matchbox",
    "Table lamp", "Alarm clock", "Picture frame", "Flower vase", "Potted plant",
    "Tissue box", "Pillow", "Blanket", "Laundry basket", "Clothes hanger", "Spray bottle",
    "Broom", "Mop", "Bucket", "Dustpan", "Vacuum cleaner", "Paperback book",
    "Hardcover book", "Open book", "Newspaper", "Magazine", "Envelope", "Letter",
    "Postcard", "Notebook", "Diary", "Pencil", "Pen", "Marker", "Clipboard",
    "Document folder", "Map", "Photograph", "Greeting card", "Library card", "Ticket",
    "Hammer", "Screwdriver", "Wrench", "Adjustable wrench", "Pliers", "Tape measure",
    "Power drill", "Toolbox", "Paintbrush", "Paint can", "Roller brush",
    "Utility flashlight", "Extension cord", "Electrical plug", "Magnifying glass",
    "Glue bottle", "Duct tape", "Carpenter level", "Safety goggles", "Work gloves",
    "Hockey stick", "Hockey puck", "Baseball", "Baseball glove", "Basketball",
    "Soccer ball", "Tennis racket", "Playing cards", "Board game", "Dice", "Trophy",
    "Medal", "Guitar", "Violin", "Drumsticks", "Fishing rod", "Binoculars", "Camera",
    "Toy robot", "Teddy bear",
]

OFFICE = [
    "Desktop computer", "CRT monitor", "Modern monitor", "Laptop", "Tablet", "Keyboard",
    "Computer mouse", "Mouse pad", "Printer", "Photocopier", "Scanner", "Computer tower",
    "Server rack", "Network switch", "Router", "External hard drive", "USB drive",
    "Floppy disk", "Compact disc", "Headphones", "Rotary telephone",
    "Push-button telephone", "Cordless telephone", "Office telephone", "Payphone",
    "Telephone handset", "Answering machine", "Fax machine", "Walkie-talkie",
    "Radio receiver", "Pager", "Intercom", "Portable radio", "Satellite phone",
    "Communication headset", "Stapler", "Hole punch", "Tape dispenser", "Desk organizer",
    "Business cards", "Nameplate", "Calculator", "Desk calendar", "Wall calendar",
    "File tray", "Filing cabinet", "Whiteboard", "Chalkboard", "Corkboard", "Flip chart",
    "Presentation pointer", "Document stack", "Paper shredder", "Desk fan", "Water cooler",
    "CRT television", "Flat-screen television", "Portable television", "VHS player",
    "VHS cassette", "DVD player", "Remote control", "Portable cassette player",
    "Cassette tape", "Record player", "Vinyl record", "Stereo speakers", "Game console",
    "Game controller", "Projector", "Projection screen", "Digital clock",
    "Electronic keypad", "Vending machine", "ATM",
]

FOOD = [
    "Hamburger", "Cheeseburger", "Hot dog", "Pizza", "Pizza slice", "Sandwich",
    "Grilled cheese sandwich", "French fries", "Poutine", "Fried chicken",
    "Roasted chicken", "Steak dinner", "Fish and chips", "Pasta", "Noodles", "Salad",
    "Soup", "Clam chowder", "Breakfast plate", "Pancakes", "Wedding cake", "Birthday cake",
    "Cake slice", "Cupcake", "Doughnut", "Chocolate bar", "Ice cream cone",
    "Ice cream sundae", "Cookie", "Pie", "Pie slice", "Croissant", "Bread loaf",
    "Bread slice", "Muffin", "Bagel", "Waffle", "Pastry", "Pudding", "Candy bag",
    "Apple", "Banana", "Banana peel", "Orange", "Lemon", "Lime", "Grapes", "Strawberry",
    "Watermelon", "Pineapple", "Tomato", "Potato", "Carrot", "Onion", "Lettuce",
    "Broccoli", "Corn", "Cucumber", "Mushroom", "Bell pepper", "Egg", "Egg carton",
    "Milk carton", "Cheese", "Butter", "Flour bag", "Sugar bag", "Rice bag", "Raw fish",
    "Sausage", "Bacon", "Cooking oil bottle", "Ketchup bottle", "Mustard bottle",
    "Jam jar", "Honey jar", "Peanut butter jar", "Soup can", "Cereal box",
    "Coffee bean bag", "Coffee in mug", "Espresso", "Cappuccino", "Tea", "Takeaway coffee",
    "Glass of water", "Bottled water", "Orange juice", "Juice carton", "Milkshake",
    "Soda can", "Soda bottle", "Soda cup", "Lemonade", "Hot chocolate", "Smoothie",
    "Sports drink", "Energy drink", "Glass of milk", "Drinking straw",
]

TV_EQUIPMENT = [
    "Handheld microphone", "Desk microphone", "Broadcast microphone", "Lapel microphone",
    "Boom microphone", "Microphone stand", "Boom pole", "Podcast microphone arm",
    "Pop filter", "Audio recorder", "Television camera", "Vintage television camera",
    "Handheld video camera", "Tripod", "Camera pedestal", "Teleprompter",
    "Studio spotlight", "Softbox", "Ring light", "Lighting stand", "Stage curtain",
    "Stage monitor", "Preview monitor", "Multi-monitor wall", "Vision mixer",
    "Audio mixing console", "Broadcast headset", "Studio speaker", "Clapperboard",
    "Film reel", "Broadcast tape", "On-air sign", "Studio clock", "Countdown display",
    "Cue cards", "Presenter notes", "News anchor desk", "Talk-show desk",
    "Interview chair", "Guest sofa", "Game-show podium", "Contestant buzzer", "Scoreboard",
    "Prize wheel", "Presentation lectern", "Debate podium", "Weather map frame",
    "Greenscreen backdrop", "Camera dolly", "Cable reel",
]

ARCHITECTURE = [
    "Residential door", "Office door", "Restaurant swinging door", "Double door",
    "Glass entrance door", "Sliding door", "Elevator door", "Garage door",
    "Refrigerator door", "Spaceship door", "Bedroom window", "Storefront window",
    "Office window", "Picture window", "Porthole", "Spaceship observation window",
    "Window blinds", "Curtains", "Door frame", "Window frame", "Interior wall section",
    "Brick wall section", "Wooden wall section", "Tiled wall section",
    "Concrete wall section", "Floorboard section", "Tile floor section", "Carpet section",
    "Ceiling section", "Baseboard", "Staircase", "Stair railing", "Balcony railing",
    "Support column", "Exposed pipe", "Ventilation duct", "Ceiling beam", "Fence section",
    "Gate", "Archway", "Counter front", "Desk front", "Dining table front edge",
    "Booth front", "Sofa back", "Chair back", "Stage front", "Balcony front",
    "Window foreground", "Door foreground", "Foreground foliage", "Foreground silhouette",
    "Foreground crowd", "Car dashboard", "Vehicle window frame", "Bar counter front",
    "Reception counter", "Kitchen counter front", "News desk front",
    "Restaurant service window", "Light switch", "Electrical outlet", "Thermostat",
    "Wall vent", "Ceiling light", "Hanging light", "Exit sign", "Directional sign",
    "Blank storefront sign", "Blank billboard", "Poster frame", "Wall trim",
    "Door handle", "Window handle", "Security camera",
]

FURNITURE = [
    "Dining chair", "Office chair", "Executive chair", "Folding chair", "Armchair",
    "Recliner", "Bar stool", "Kitchen stool", "Restaurant booth", "Park bench",
    "Waiting room chair", "Two-seat sofa", "Three-seat sofa", "Corner sofa", "Beanbag",
    "Dining table", "Round cafe table", "Restaurant table", "Coffee table", "Side table",
    "Office desk", "Executive desk", "Computer desk", "Writing desk", "Workbench",
    "Conference table", "Picnic table", "Kitchen island", "Restaurant bar",
    "Reception desk", "Bookshelf", "Bookcase", "Kitchen cabinet", "Kitchen cupboard",
    "Wardrobe", "Dresser", "Nightstand", "Storage chest", "Storage rack", "Metal locker",
    "Display cabinet", "Shop shelf", "Commercial refrigerator shelf", "Filing cabinet",
    "Coat rack", "Single bed", "Double bed", "Bunk bed", "Hospital bed", "Mattress",
    "Bedside lamp", "Floor lamp", "Ceiling fan", "Wall clock", "Grandfather clock",
    "Area rug", "Standing mirror", "Framed painting", "Potted floor plant",
    "Decorative vase", "Cash register", "Checkout counter", "Shopping cart",
    "Shopping basket", "Display case", "Restaurant host stand", "Hotel luggage cart",
    "Waiting room magazine rack", "Trash bin", "Recycling bin", "Janitorial cart",
    "Restaurant serving cart", "Industrial work table", "Presentation easel",
    "Portable folding screen",
]

SCIFI = [
    "Spaceship control console", "Navigation console", "Spaceship steering controls",
    "Holographic projector", "Holographic globe", "Alien communication device",
    "Futuristic handheld scanner", "Space helmet", "Oxygen tank", "Astronaut backpack",
    "Airlock controls", "Emergency alarm", "Cryogenic chamber", "Medical scanner",
    "Teleporter platform", "Robot assistant", "Service robot", "Robot charging station",
    "Energy cell", "Reactor core", "Futuristic vending machine",
    "Space station vending terminal", "Escape pod", "Satellite", "Alien artifact",
    "Wizard staff", "Magic wand", "Spellbook", "Crystal ball", "Potion bottle",
    "Cauldron", "Treasure chest", "Ancient scroll", "Magical key", "Magic mirror",
    "Enchanted candle", "Fantasy throne", "Crown", "Ornamental shield", "Castle banner",
    "Dungeon gate", "Portal frame", "Glowing rune stone", "Ancient statue", "Dragon egg",
    "Treasure pile", "Alchemy table", "Wizard hat", "Magical amulet", "Floating crystal",
    "Detective notebook", "Evidence folder", "Evidence bag", "Magnifying lens",
    "Investigation board", "Fingerprint card", "Pocket compass", "Treasure map",
    "Antique photograph", "Antique clock", "Locked case", "Secret diary", "Old lantern",
    "Broken watch", "Vintage suitcase", "Railway ticket", "Station clock",
    "Mysterious envelope", "Hidden safe", "Museum display case", "Archaeological relic",
    "Ancient tablet", "Expedition backpack", "Rope coil", "Telescope",
]

EFFECTS = [
    "Light rain", "Heavy rain", "Snow", "Blizzard", "Fog", "Mist", "Wind streaks",
    "Falling leaves", "Moving clouds", "Distant lightning", "Dust particles",
    "Floating embers", "Steam", "Smoke", "Ground haze", "Window condensation",
    "Heat shimmer", "Underwater bubbles", "Drifting pollen", "Atmospheric light rays",
    "Soft spotlight", "Hard spotlight", "Flickering neon", "Emergency red light",
    "Television screen glow", "Computer screen glow", "Candle glow", "Fireplace glow",
    "Window sunlight", "Passing vehicle headlights", "Water splash", "Coffee spill",
    "Soup spill", "Falling crumbs", "Comic impact", "Small puff", "Spinning stars",
    "Surprise burst", "Speed lines", "Cartoon dust cloud", "Confetti", "Balloons",
    "Sparkles", "Glitter", "Stage smoke", "Applause emphasis", "Dramatic vignette",
    "Memory flashback overlay", "Dream shimmer", "Spotlight reveal",
]


PACK_BY_SUBJECT = {
    # Pack 1 restaurant / cafe
    "casual_restaurant_dining_room": "pack_1_restaurant_cafe",
    "commercial_restaurant_kitchen": "pack_1_restaurant_cafe",
    "commercial_dishwashing_station": "pack_1_restaurant_cafe",
    "coffee_shop_counter": "pack_1_restaurant_cafe",
    "coffee_shop_interior": "pack_1_restaurant_cafe",
    "espresso_machine": "pack_1_restaurant_cafe",
    "dishwasher": "pack_1_restaurant_cafe",
    "dining_table": "pack_1_restaurant_cafe",
    "restaurant_table": "pack_1_restaurant_cafe",
    "dining_chair": "pack_1_restaurant_cafe",
    "dinner_plate": "pack_1_restaurant_cafe",
    "coffee_mug": "pack_1_restaurant_cafe",
    "wedding_cake": "pack_1_restaurant_cafe",
    "serving_tray": "pack_1_restaurant_cafe",
    "refrigerator": "pack_1_restaurant_cafe",
    "restaurant_menu": "pack_1_restaurant_cafe",
    "menu_board": "pack_1_restaurant_cafe",
    "hamburger": "pack_1_restaurant_cafe",
    "coffee_in_mug": "pack_1_restaurant_cafe",
    # Pack 2 TV studio
    "modern_news_studio": "pack_2_tv_studio",
    "intimate_two_person_interview_set": "pack_2_tv_studio",
    "political_debate_stage": "pack_2_tv_studio",
    "late_night_talk_show_stage": "pack_2_tv_studio",
    "news_anchor_desk": "pack_2_tv_studio",
    "talk_show_desk": "pack_2_tv_studio",
    "handheld_microphone": "pack_2_tv_studio",
    "television_camera": "pack_2_tv_studio",
    "studio_spotlight": "pack_2_tv_studio",
    "debate_podium": "pack_2_tv_studio",
    "interview_chair": "pack_2_tv_studio",
    "guest_sofa": "pack_2_tv_studio",
    # Pack 3 everyday life
    "modern_apartment_living_room": "pack_3_everyday_life",
    "small_private_office": "pack_3_everyday_life",
    "modern_residential_kitchen": "pack_3_everyday_life",
    "master_bedroom": "pack_3_everyday_life",
    "suburban_family_living_room": "pack_3_everyday_life",
    "smartphone": "pack_3_everyday_life",
    "laptop": "pack_3_everyday_life",
    "armchair": "pack_3_everyday_life",
    # Pack 4 Canadian small town
    "canadian_small_town_main_street": "pack_4_canadian_small_town",
    "snow_covered_canadian_main_street": "pack_4_canadian_small_town",
    "municipal_building_exterior": "pack_4_canadian_small_town",
    "roadside_diner": "pack_4_canadian_small_town",
    "active_mining_facility": "pack_4_canadian_small_town",
    "small_public_access_television_studio": "pack_4_canadian_small_town",
    "hardware_store": "pack_4_canadian_small_town",
    "hockey_arena_exterior": "pack_4_canadian_small_town",
    "residential_street": "pack_4_canadian_small_town",
    "hockey_stick": "pack_4_canadian_small_town",
    "hockey_puck": "pack_4_canadian_small_town",
    "poutine": "pack_4_canadian_small_town",
    # Pack 5 mystery / railway
    "railway_station_platform": "pack_5_mystery_railway",
    "passenger_train": "pack_5_mystery_railway",
    "wall_clock": "pack_5_mystery_railway",
    "grandfather_clock": "pack_5_mystery_railway",
    "suitcase": "pack_5_mystery_railway",
    "ticket": "pack_5_mystery_railway",
    "railway_ticket": "pack_5_mystery_railway",
    "detective_notebook": "pack_5_mystery_railway",
    "station_clock": "pack_5_mystery_railway",
    "railway_locomotive": "pack_5_mystery_railway",
    # Pack 6 retro sci-fi
    "spaceship_cockpit": "pack_6_retro_scifi",
    "spaceship_corridor": "pack_6_retro_scifi",
    "space_station_observation_deck": "pack_6_retro_scifi",
    "space_station_engineering_room": "pack_6_retro_scifi",
    "spaceship_control_console": "pack_6_retro_scifi",
    "futuristic_vending_machine": "pack_6_retro_scifi",
    "robot_assistant": "pack_6_retro_scifi",
    "spaceship_living_quarters": "pack_6_retro_scifi",
}


def all_subjects() -> list[dict]:
    rows: list[dict] = []
    rows += _subjects("environment", "residential", RESIDENTIAL, "pack_3_everyday_life")
    rows += _subjects("environment", "workplace_institutional", WORKPLACE, "pack_backlog")
    rows += _subjects("environment", "television_production", TV_PRODUCTION, "pack_2_tv_studio")
    rows += _subjects("environment", "commercial", COMMERCIAL, "pack_1_restaurant_cafe")
    rows += _subjects("environment", "outdoor_urban", OUTDOOR, "pack_4_canadian_small_town")
    rows += _subjects("environment", "transportation_interior", TRANSPORT, "pack_backlog")
    rows += _subjects("prop", "kitchen", KITCHEN, "pack_1_restaurant_cafe")
    rows += _subjects("prop", "everyday_handheld", HANDHELD, "pack_3_everyday_life")
    rows += _subjects("prop", "office_electronics", OFFICE, "pack_3_everyday_life")
    rows += _subjects("prop", "food_beverages", FOOD, "pack_1_restaurant_cafe")
    rows += _subjects("prop", "television_production_equipment", TV_EQUIPMENT, "pack_2_tv_studio")
    rows += _subjects("prop", "modular_foreground_architecture", ARCHITECTURE, "pack_backlog")
    rows += _subjects("prop", "furniture_interior_dressing", FURNITURE, "pack_3_everyday_life")
    rows += _subjects("prop", "scifi_fantasy_mystery", SCIFI, "pack_6_retro_scifi")
    rows += _subjects("effect", "environmental_effects", EFFECTS, "pack_backlog")

    # Override group defaults with explicit priority-pack membership.
    for row in rows:
        explicit = PACK_BY_SUBJECT.get(row["subject_id"])
        if explicit:
            row["priority_pack"] = explicit
        elif row["group"] in {"commercial"} and row["subject_id"] not in {
            "casual_restaurant_dining_room",
            "commercial_restaurant_kitchen",
            "commercial_dishwashing_station",
            "coffee_shop_counter",
            "coffee_shop_interior",
            "tavern_interior",
            "roadside_diner",
            "hardware_store",
        }:
            if row["priority_pack"] == "pack_1_restaurant_cafe" and row["kind"] == "environment":
                row["priority_pack"] = "pack_backlog"
        elif row["group"] == "residential" and row["subject_id"] not in {
            "modern_apartment_living_room",
            "modern_residential_kitchen",
            "master_bedroom",
            "suburban_family_living_room",
        }:
            row["priority_pack"] = "pack_backlog"
        elif row["group"] == "outdoor_urban" and row["subject_id"] not in {
            "canadian_small_town_main_street",
            "snow_covered_canadian_main_street",
            "municipal_building_exterior",
            "active_mining_facility",
            "hockey_arena_exterior",
            "residential_street",
            "railway_station_platform",
        }:
            if row["subject_id"] == "railway_station_platform":
                row["priority_pack"] = "pack_5_mystery_railway"
            else:
                row["priority_pack"] = "pack_backlog"
        elif row["group"] == "transportation_interior":
            if row["subject_id"] in {
                "passenger_train",
                "railway_locomotive",
            }:
                row["priority_pack"] = "pack_5_mystery_railway"
            elif row["subject_id"] in {
                "spaceship_cockpit",
                "spaceship_corridor",
                "spaceship_living_quarters",
                "space_station_observation_deck",
                "space_station_engineering_room",
            }:
                row["priority_pack"] = "pack_6_retro_scifi"
            else:
                row["priority_pack"] = "pack_backlog"
        elif row["group"] == "scifi_fantasy_mystery":
            mystery = {
                "detective_notebook",
                "evidence_folder",
                "evidence_bag",
                "magnifying_lens",
                "investigation_board",
                "fingerprint_card",
                "pocket_compass",
                "treasure_map",
                "antique_photograph",
                "antique_clock",
                "locked_case",
                "secret_diary",
                "old_lantern",
                "broken_watch",
                "vintage_suitcase",
                "railway_ticket",
                "station_clock",
                "mysterious_envelope",
                "hidden_safe",
            }
            if row["subject_id"] in mystery:
                row["priority_pack"] = "pack_5_mystery_railway"
        elif row["kind"] == "prop" and row["group"] in {
            "everyday_handheld",
            "office_electronics",
            "furniture_interior_dressing",
        }:
            if row["subject_id"] not in PACK_BY_SUBJECT:
                row["priority_pack"] = "pack_3_everyday_life" if row["group"] != "furniture_interior_dressing" else (
                    "pack_1_restaurant_cafe" if row["subject_id"] in {"dining_table", "dining_chair", "restaurant_table"} else "pack_3_everyday_life"
                )
        elif row["kind"] == "effect":
            row["priority_pack"] = "pack_backlog"

    # Kitchen/food default pack 1 is correct; leave it.
    seen = set()
    for row in rows:
        if row["subject_id"] in seen:
            row["subject_id"] = f"{row['group']}_{row['subject_id']}"
        if row["subject_id"] in seen:
            raise ValueError(f"duplicate subject_id {row['subject_id']}")
        seen.add(row["subject_id"])
    if len(rows) != 850:
        raise ValueError(f"expected 850 subjects, got {len(rows)}")
    return rows
