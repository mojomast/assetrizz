"""Category mapping for TV expansion subjects."""
TREE_WORDS = ("tree", "sapling", "redwood", "willow", "palm_tree", "pine")
TERRAIN_WORDS = ("rock", "sand", "earth", "dune", "pebble", "fossil", "geode", "crystal", "puddle", "tide_pool", "driftwood", "log", "stump", "snow_drift", "snow_pile", "leaf_pile", "autumn_leaf_pile", "cracked")
WATER_WORDS = ("boat", "ship", "canoe", "kayak", "ferry", "yacht", "sailboat", "submarine", "raft", "barge", "jet_ski", "rowboat", "tugboat", "fishing_boat", "speedboat", "gondola")
AIR_WORDS = ("blimp", "airship", "rocket", "plane", "airplane", "jet", "helicopter", "blimp", "airship", "hot_air", "glider", "drone", "rocket", "spaceship", "ufo", "seaplane", "biplane")
HEAVY_WORDS = ("bulldozer", "excavator", "crane", "tractor", "forklift", "dump_truck", "cement", "steamroller", "loader", "backhoe", "harvester", "combine", "tank")
LARGE_FURN = ("bed", "sofa", "sectional", "wardrobe", "armoire", "bookcase", "bookshelf", "cabinet", "dresser", "piano", "refrigerator", "fridge", "dining_table", "conference_table", "pool_table", "kitchen_island", "bunk", "futon", "daybed", "chesterfield", "loveseat", "shelf", "shelving", "counter", "desk_executive", "hutch", "sideboard", "cupboard", "rack")

def classify(subject, it):
    kind = it["kind"]
    grp = it.get("group")
    s = subject
    if kind == "environment":
        return "backgrounds", "scene"
    if kind == "sky_plate":
        return "backgrounds", "scene"
    if kind == "parallax_layer":
        return "backgrounds", "parallax"
    if kind in ("effect", "overlay"):
        return "vfx", "effect"
    if kind == "graphic":
        return "ui", "widget"
    if kind == "signage":
        return ("decals", "ground") if s.startswith("decal_") else ("props", "object")
    if kind == "creature":
        return "creatures", "animal"
    if kind == "furniture":
        return "furniture", ("large" if any(w in s for w in LARGE_FURN) else "medium")
    if kind == "vehicle":
        if s in ("blimp_airship", "rocket_ship"): return "vehicles", "air"
        if s == "chairlift_gondola": return "vehicles", "land"
        if any(w in s for w in AIR_WORDS): return "vehicles", "air"
        if any(w in s for w in WATER_WORDS): return "vehicles", "water"
        if any(w in s for w in HEAVY_WORDS): return "vehicles", "heavy"
        return "vehicles", "land"
    if kind == "architecture":
        return "buildings", "landmark"
    if kind == "foliage_terrain":
        if any(w in s for w in TERRAIN_WORDS) and not any(w in s for w in ("tree",)):
            return "terrain", "rock" if "rock" in s or "crystal" in s or "geode" in s or "fossil" in s else "landform"
        if "bush" in s or "hedge" in s or "topiary" in s:
            return "foliage", "bush"
        if any(s.endswith(w) or ("_" + w) in s for w in TREE_WORDS) and "tree_stump" not in s and "tree_house" not in s:
            return "foliage", "tree"
        return "foliage", "plant"
    if kind == "prop":
        if grp == "furniture_interior_dressing":
            return "furniture", ("large" if any(w in s for w in LARGE_FURN) else "medium")
        return "props", "object"
    raise ValueError(kind)
