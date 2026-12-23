"""Write expansion/backlog.json and expansion/ledger.json from the live library."""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from expansion.classify import classify_all, load_catalog, load_manifest
from expansion.subjects import all_subjects

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(ROOT))


def baseline_counts(root: Path = ROOT) -> dict:
    manifest = load_manifest(root)
    catalog = load_catalog(root)
    accessories = catalog["accessories"]
    slots = Counter(a["slot"] for a in accessories)
    return {
        "manifest_assets": len(manifest),
        "unique_slugs": len({r["slug"] for r in manifest}),
        "style_packs": len({r["style_pack"] for r in manifest}),
        "categories": len({r["category"] for r in manifest}),
        "scene_backgrounds": sum(1 for r in manifest if r["category"] == "backgrounds" and r["subcategory"] == "scene"),
        "parallax_layers": sum(1 for r in manifest if r["category"] == "backgrounds" and r["subcategory"] == "parallax"),
        "props": sum(1 for r in manifest if r["category"] == "props"),
        "furniture": sum(1 for r in manifest if r["category"] == "furniture"),
        "characters": len(catalog["characters"]),
        "accessories": len(accessories),
        "accessories_left_hand": slots.get("left_hand_prop", 0),
        "accessories_right_hand": slots.get("right_hand_prop", 0),
        "clothing_packs": len(catalog["clothing"]),
        "catalog_stats": catalog["stats"],
    }


def build(root: Path = ROOT) -> tuple[dict, dict]:
    subjects = classify_all(all_subjects(), root)
    status_counts = Counter(s["status"] for s in subjects)
    pack_counts = Counter(s["priority_pack"] for s in subjects)
    kind_counts = Counter(s["kind"] for s in subjects)
    group_counts = Counter(s["group"] for s in subjects)
    matched = sum(1 for s in subjects if s["match_count"] > 0)
    backlog = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "subject_count": len(subjects),
        "environment_count": sum(1 for s in subjects if s["kind"] == "environment"),
        "prop_effect_count": sum(1 for s in subjects if s["kind"] != "environment"),
        "baseline": baseline_counts(root),
        "status_counts": dict(status_counts),
        "priority_pack_counts": dict(pack_counts),
        "kind_counts": dict(kind_counts),
        "group_counts": dict(group_counts),
        "subjects_with_any_match": matched,
        "classification_notes": [
            "existing_ready is unused: no current asset has animation-aware sidecar metadata.",
            "Matching is conservative and explicit; unmatched contemporary TV subjects stay missing.",
            "No new artwork was generated in this infrastructure pass.",
        ],
        "subjects": subjects,
    }
    sidecar_dir = root / "expansion" / "sidecars"
    sidecar_count = len(list(sidecar_dir.glob("*.json"))) if sidecar_dir.is_dir() else 0
    ledger = {
        "schema_version": 1,
        "generated_at": backlog["generated_at"],
        "unique_subject_coverage": {
            "target_subjects": 850,
            "existing_suitable": status_counts.get("existing_ready", 0) + status_counts.get("needs_metadata", 0),
            "metadata_enriched": sidecar_count,
            "newly_generated": 0,
            "interactive_variants": 0,
            "style_variants": 0,
            "reviewed_artwork": 12,
            "rejected_artwork": 0,
            "published_resources": 0,
            "consumer_verified": 0,
        },
        "status_counts": dict(status_counts),
        "notes": [
            "newly_generated is 0 because this pass did not create artwork.",
            "consumer_verified is 0 until RizzTV Studio consumes the sidecars.",
            "reviewed_artwork counts representative plates inspected during the audit.",
            "metadata_enriched counts sidecar files, not unique subjects.",
        ],
    }
    return backlog, ledger


def write(root: Path = ROOT) -> None:
    backlog, ledger = build(root)
    out = root / "expansion"
    out.mkdir(exist_ok=True)
    (out / "backlog.json").write_text(json.dumps(backlog, indent=2) + "\n")
    (out / "ledger.json").write_text(json.dumps(ledger, indent=2) + "\n")


if __name__ == "__main__":
    write()
    print("wrote expansion/backlog.json and expansion/ledger.json")
