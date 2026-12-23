#!/usr/bin/env python3
"""Validate expansion backlog, sidecars, schemas, and example compositions."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from expansion.image_qa import inspect_image, sha256_file
from expansion.schema_check import load_schema, validate

PROP_SCHEMA = load_schema(ROOT / "schema" / "prop-metadata.v1.schema.json")
ENV_SCHEMA = load_schema(ROOT / "schema" / "environment-metadata.v1.schema.json")
LAYER_SCHEMA = load_schema(ROOT / "schema" / "layered-environment.v1.schema.json")
COMP_SCHEMA = load_schema(ROOT / "schema" / "composition.v1.schema.json")


def _err(errors: list[str], message: str) -> None:
    errors.append(message)


def validate_anchors(obj: dict, errors: list[str], prefix: str) -> None:
    anchors = obj.get("anchors") or {}
    if isinstance(anchors, dict):
        for name, point in anchors.items():
            if not (isinstance(point, list) and len(point) == 2):
                _err(errors, f"{prefix} anchor {name} is not a point")
                continue
            x, y = point
            if not (0 <= x <= 1 and 0 <= y <= 1):
                _err(errors, f"{prefix} anchor {name} out of bounds: {point}")


def validate_states(obj: dict, errors: list[str], prefix: str) -> None:
    states = obj.get("states")
    if not states:
        return
    available = set(states.get("available") or [])
    default = states.get("default")
    if default and available and default not in available:
        _err(errors, f"{prefix} default state {default} not in available")
    for transition in states.get("transitions") or []:
        if transition.get("from") not in available or transition.get("to") not in available:
            _err(errors, f"{prefix} transition references unknown state {transition}")


def validate_image_record(path: Path, expected_hash: str | None, expect_alpha: bool | None, errors: list[str], prefix: str) -> dict | None:
    if not path.is_file():
        _err(errors, f"{prefix} missing file {path}")
        return None
    try:
        info = inspect_image(path)
    except Exception as exc:  # noqa: BLE001
        _err(errors, f"{prefix} failed to decode {path}: {exc}")
        return None
    if expected_hash and sha256_file(path) != expected_hash:
        _err(errors, f"{prefix} fingerprint mismatch for {path}")
    if info["empty"]:
        _err(errors, f"{prefix} image is empty: {path}")
    if expect_alpha is True and not info["has_alpha"]:
        _err(errors, f"{prefix} expected alpha channel: {path}")
    if info["magenta_contamination"] > 0.002:
        _err(errors, f"{prefix} magenta matte contamination {info['magenta_contamination']:.3f} in {path}")
    return info


def validate_sidecar(path: Path, errors: list[str]) -> None:
    data = json.loads(path.read_text())
    prefix = str(path.relative_to(ROOT))
    if "layers" in data:
        schema_errors = validate(data, LAYER_SCHEMA)
        orders = [layer["draw_order"] for layer in data.get("layers", [])]
        if orders != sorted(orders):
            _err(errors, f"{prefix} layer draw_order is not sorted")
        if len(orders) != len(set(orders)):
            _err(errors, f"{prefix} duplicate layer draw_order")
        preview = ROOT / data["flattened_preview"]
        validate_image_record(preview, None, None, errors, prefix)
        for layer in data.get("layers", []):
            validate_image_record(ROOT / layer["image_path"], None, None, errors, prefix)
    elif data.get("category") == "backgrounds" or "walkable_polygon" in json.dumps(data.get("geometry", {})):
        schema_errors = validate(data, ENV_SCHEMA)
        info = validate_image_record(ROOT / data["source_path"], data.get("content_fingerprint"), None, errors, prefix)
        if info and (info["width"] != data["width"] or info["height"] != data["height"]):
            _err(errors, f"{prefix} dimension mismatch")
        validate_anchors(data, errors, prefix)
        geom = data.get("geometry") or {}
        for poly_name in ("walkable_polygon",):
            for point in geom.get(poly_name) or []:
                if not (0 <= point[0] <= 1 and 0 <= point[1] <= 1):
                    _err(errors, f"{prefix} {poly_name} point out of bounds")
    else:
        schema_errors = validate(data, PROP_SCHEMA)
        info = validate_image_record(
            ROOT / data["source_path"],
            data.get("content_fingerprint"),
            True,
            errors,
            prefix,
        )
        if info and data.get("image"):
            if info["width"] != data["image"]["width"] or info["height"] != data["image"]["height"]:
                _err(errors, f"{prefix} dimension mismatch")
        validate_anchors(data, errors, prefix)
        validate_states(data, errors, prefix)
        geom = data.get("geometry") or {}
        pivot = geom.get("pivot")
        if pivot and not (0 <= pivot[0] <= 1 and 0 <= pivot[1] <= 1):
            _err(errors, f"{prefix} pivot out of bounds")
    for item in schema_errors:
        _err(errors, f"{prefix} {item}")


def validate_backlog(errors: list[str]) -> dict:
    path = ROOT / "expansion" / "backlog.json"
    data = json.loads(path.read_text())
    subjects = data.get("subjects") or []
    if len(subjects) != 850:
        _err(errors, f"backlog subject_count {len(subjects)} != 850")
    ids = [s["subject_id"] for s in subjects]
    if len(ids) != len(set(ids)):
        _err(errors, "backlog subject_ids are not unique")
    allowed = {
        "existing_ready",
        "needs_metadata",
        "needs_alternate_art",
        "needs_states",
        "missing",
        "duplicate",
        "unsuitable",
    }
    for subject in subjects:
        if subject.get("status") not in allowed:
            _err(errors, f"invalid status for {subject.get('subject_id')}")
        if not subject.get("priority_pack"):
            _err(errors, f"missing priority pack for {subject.get('subject_id')}")
    env = sum(1 for s in subjects if s["kind"] == "environment")
    if env != 150:
        _err(errors, f"environment count {env} != 150")
    return data


def validate_compositions(errors: list[str]) -> None:
    path = ROOT / "expansion" / "examples" / "compositions.json"
    data = json.loads(path.read_text())
    for item in validate(data, COMP_SCHEMA):
        _err(errors, f"compositions {item}")
    demos = {c["demonstration"] for c in data.get("compositions", [])}
    if demos != set(range(1, 9)):
        _err(errors, f"compositions missing demonstrations: {sorted(set(range(1,9)) - demos)}")
    manifest_slugs = set()
    for line in (ROOT / "assets" / "manifest.jsonl").read_text().splitlines():
        if line.strip():
            manifest_slugs.add(json.loads(line)["slug"])
    catalog = json.loads((ROOT / "gallery" / "data" / "catalog.json").read_text())
    character_ids = {c["id"] for c in catalog["characters"]}
    accessory_ids = {a["id"] for a in catalog["accessories"]}
    for comp in data["compositions"]:
        orders = [layer["draw_order"] for layer in comp["layers"]]
        if len(orders) != len(set(orders)):
            _err(errors, f"{comp['id']} duplicate draw_order")
        for layer in comp["layers"]:
            if layer.get("missing"):
                continue
            if layer.get("slug") and layer["slug"] not in manifest_slugs:
                _err(errors, f"{comp['id']} unknown slug {layer['slug']}")
            if layer.get("path") and not (ROOT / layer["path"]).is_file():
                _err(errors, f"{comp['id']} missing path {layer['path']}")
            if layer.get("character_id") and layer["character_id"] not in character_ids:
                _err(errors, f"{comp['id']} unknown character {layer['character_id']}")
            if layer.get("accessory_id") and layer["accessory_id"] not in accessory_ids:
                _err(errors, f"{comp['id']} unknown accessory {layer['accessory_id']}")
            anchor = layer.get("anchor")
            if anchor and not (0 <= anchor[0] <= 1 and 0 <= anchor[1] <= 1):
                _err(errors, f"{comp['id']} layer anchor out of bounds")


def validate_existing_samples(errors: list[str]) -> None:
    samples = [
        ROOT / "assets" / "cozy_cartoon" / "furniture" / "medium" / "dining_table_plain.png",
        ROOT / "assets" / "cozy_cartoon" / "props" / "object" / "wooden_chair_plain.png",
        ROOT / "assets" / "cozy_cartoon" / "backgrounds" / "scene" / "tavern_interior_wide.png",
        ROOT / "assets" / "dark_scifi" / "backgrounds" / "scene" / "sci_fi_corridor_wide.png",
    ]
    for path in samples:
        info = validate_image_record(path, None, None, errors, "sample")
        if info and path.name.endswith("plain.png") and not info["has_alpha"]:
            _err(errors, f"sample prop missing alpha: {path}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-images", action="store_true")
    args = parser.parse_args()
    errors: list[str] = []
    validate_backlog(errors)
    ledger = json.loads((ROOT / "expansion" / "ledger.json").read_text())
    if ledger.get("unique_subject_coverage", {}).get("newly_generated") != 0:
        _err(errors, "ledger claims newly generated artwork")
    sidecar_dir = ROOT / "expansion" / "sidecars"
    sidecars = sorted(sidecar_dir.glob("*.json"))
    if not sidecars:
        _err(errors, "no sidecars found")
    ids = []
    for path in sidecars:
        data = json.loads(path.read_text())
        ids.append(data.get("id"))
        if not args.skip_images:
            validate_sidecar(path, errors)
        else:
            # still schema-check
            if "layers" in data:
                schema = LAYER_SCHEMA
            elif data.get("category") == "backgrounds":
                schema = ENV_SCHEMA
            else:
                schema = PROP_SCHEMA
            for item in validate(data, schema):
                _err(errors, f"{path.name} {item}")
    if len(ids) != len(set(ids)):
        _err(errors, "duplicate sidecar ids")
    validate_compositions(errors)
    if not args.skip_images:
        validate_existing_samples(errors)
    if errors:
        print(f"{len(errors)} validation error(s):")
        for item in errors:
            print(" -", item)
        return 1
    print("expansion validation ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
