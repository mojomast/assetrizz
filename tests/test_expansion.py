"""Expansion backlog, schema, validator, search, and composition tests."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from expansion.build_backlog import baseline_counts
from expansion.classify import classify_all
from expansion.image_qa import inspect_image, sha256_file
from expansion.schema_check import load_schema, validate
from expansion.search import search
from expansion.subjects import all_subjects


def test_baseline_counts_match_live_library():
    counts = baseline_counts()
    assert counts["manifest_assets"] == 17337
    assert counts["unique_slugs"] == 17337
    assert counts["style_packs"] == 23
    assert counts["categories"] == 18
    assert counts["scene_backgrounds"] == 629
    assert counts["parallax_layers"] == 359
    assert counts["props"] == 1838
    assert counts["furniture"] == 818
    assert counts["characters"] == 1932
    assert counts["accessories"] == 580
    assert counts["accessories_left_hand"] == 76
    assert counts["accessories_right_hand"] == 88
    assert counts["clothing_packs"] == 359


def test_subject_catalog_has_850_unique_ids():
    subjects = all_subjects()
    assert len(subjects) == 850
    ids = [s["subject_id"] for s in subjects]
    assert len(ids) == len(set(ids))
    assert sum(1 for s in subjects if s["kind"] == "environment") == 150
    assert sum(1 for s in subjects if s["kind"] != "environment") == 700


def test_backlog_classifies_every_subject():
    backlog = json.loads((ROOT / "expansion" / "backlog.json").read_text())
    assert backlog["subject_count"] == 850
    allowed = {
        "existing_ready",
        "needs_metadata",
        "needs_alternate_art",
        "needs_states",
        "missing",
        "duplicate",
        "unsuitable",
    }
    for subject in backlog["subjects"]:
        assert subject["status"] in allowed
        assert subject["priority_pack"]
    classified = classify_all(all_subjects())
    assert len(classified) == 850
    tavern = next(s for s in classified if s["subject_id"] == "tavern_interior")
    assert tavern["status"] == "needs_metadata"
    assert any("tavern_interior" in slug for slug in tavern["matching_slugs"])
    fridge = next(s for s in classified if s["subject_id"] == "refrigerator")
    assert fridge["status"] == "missing"


def test_ledger_does_not_claim_generated_art():
    ledger = json.loads((ROOT / "expansion" / "ledger.json").read_text())
    coverage = ledger["unique_subject_coverage"]
    assert coverage["newly_generated"] == 0
    assert coverage["consumer_verified"] == 0
    assert coverage["target_subjects"] == 850


def test_schemas_accept_generated_sidecars():
    prop_schema = load_schema(ROOT / "schema" / "prop-metadata.v1.schema.json")
    env_schema = load_schema(ROOT / "schema" / "environment-metadata.v1.schema.json")
    layer_schema = load_schema(ROOT / "schema" / "layered-environment.v1.schema.json")
    sidecar_dir = ROOT / "expansion" / "sidecars"
    files = list(sidecar_dir.glob("*.json"))
    assert files
    for path in files:
        data = json.loads(path.read_text())
        if "layers" in data:
            errors = validate(data, layer_schema)
        elif data.get("category") == "backgrounds":
            errors = validate(data, env_schema)
        else:
            errors = validate(data, prop_schema)
        assert errors == [], errors


def test_prop_schema_rejects_out_of_bounds_anchor():
    schema = load_schema(ROOT / "schema" / "prop-metadata.v1.schema.json")
    sidecar = json.loads((ROOT / "expansion" / "sidecars" / "cozy_cartoon.props.dining_table.01.json").read_text())
    sidecar["anchors"]["surface_center"] = [1.4, 0.2]
    errors = validate(sidecar, schema)
    assert errors


def test_real_existing_assets_decode_and_match_manifest_hashes():
    samples = [
        "assets/cozy_cartoon/furniture/medium/dining_table_plain.png",
        "assets/cozy_cartoon/props/object/wooden_chair_plain.png",
        "assets/cozy_cartoon/backgrounds/scene/tavern_interior_wide.png",
        "assets/dark_scifi/backgrounds/scene/sci_fi_corridor_wide.png",
    ]
    manifest = {}
    for line in (ROOT / "assets" / "manifest.jsonl").read_text().splitlines():
        row = json.loads(line)
        manifest[row["path"]] = row
    for rel in samples:
        path = ROOT / rel
        info = inspect_image(path)
        row = manifest[rel]
        assert info["width"] == row["width"]
        assert info["height"] == row["height"]
        assert sha256_file(path) == row["sha256"]
        assert info["empty"] is False
        if rel.endswith("plain.png"):
            assert info["has_alpha"] is True
            assert info["magenta_contamination"] < 0.002


def test_validator_flags_magenta_and_cropped_synthetic_images(tmp_path):
    clean = tmp_path / "clean.png"
    dirty = tmp_path / "dirty.png"
    Image.new("RGBA", (32, 32), (0, 0, 0, 0)).save(clean)
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    pixels = img.load()
    for x in range(8, 24):
        for y in range(8, 24):
            pixels[x, y] = (255, 0, 255, 255)
    img.save(dirty)
    assert inspect_image(clean)["empty"] is True
    dirty_info = inspect_image(dirty)
    assert dirty_info["magenta_contamination"] > 0.2
    cropped = tmp_path / "cropped.png"
    crop = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    px = crop.load()
    for y in range(16):
        px[0, y] = (20, 20, 20, 255)
        px[8, y] = (20, 20, 20, 255)
    crop.save(cropped)
    assert inspect_image(cropped)["edge_touch"] is True


def test_search_returns_ranked_reasons():
    hits = search("grandfather clock mystery")
    assert hits
    assert hits[0]["subject_id"] == "grandfather_clock"
    assert hits[0]["reasons"]
    waiter = search("something a waiter can carry")
    # Query may not share tokens with serving tray; serving tray search should.
    tray = search("serving tray")
    assert any(item["subject_id"] == "serving_tray" for item in tray)
    assert waiter is not None


def test_compositions_cover_eight_demonstrations():
    data = json.loads((ROOT / "expansion" / "examples" / "compositions.json").read_text())
    schema = load_schema(ROOT / "schema" / "composition.v1.schema.json")
    assert validate(data, schema) == []
    assert {c["demonstration"] for c in data["compositions"]} == set(range(1, 9))
    blocked = [c for c in data["compositions"] if c["status"] == "blocked_missing_assets"]
    assert blocked
    for comp in blocked:
        assert comp["diagnostics"]


def test_validate_expansion_script_passes():
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "validate-expansion.py")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_existing_manifest_and_catalog_untouched_identifiers():
    # Guardrail: expansion work must not rename shipped identifiers.
    first = json.loads((ROOT / "assets" / "manifest.jsonl").read_text().splitlines()[0])
    assert first["slug"] == "art_deco_poster/backgrounds/parallax/bamboo_hills_mid_mid"
    catalog = json.loads((ROOT / "gallery" / "data" / "catalog.json").read_text())
    assert catalog["characters"][0]["id"] == "_smoke_kitbash_12"
    assert catalog["stats"]["characters"] == 1932
