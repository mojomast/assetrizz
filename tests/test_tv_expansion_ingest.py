"""TV expansion ingest: manifest, files, catalog snapshot and provenance agree."""
from __future__ import annotations

import hashlib
import json
import lzma
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROVENANCE = ROOT / "expansion" / "tv-expansion-ingest.json"


def _manifest():
    return [json.loads(l) for l in (ROOT / "assets" / "manifest.jsonl").read_text().splitlines() if l.strip()]


def test_tv_expansion_rows_exist_and_match_hashes():
    prov = json.loads(PROVENANCE.read_text())
    rows = {r["slug"]: r for r in _manifest()}
    assert prov["ingested"] == len(prov["assets"]) == 2696
    assert {e["subject_id"] for e in prov["excluded"]} == {"smartphone", "scissors_school"}
    for item in prov["assets"]:
        row = rows[item["slug"]]
        path = ROOT / row["path"]
        assert path.is_file(), row["path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"] == item["sha256"]
        assert row["style_pack"] == "cozy_cartoon"
        assert "tv-expansion" in row["tags"]


def test_tv_expansion_sets_and_props_are_searchable():
    rows = _manifest()
    subjects = {r["subject"] for r in rows}
    for subject in ("roadside_diner", "garage_workshop", "apartment_hallway", "school_hallway",
                    "drip_coffee_maker", "espresso_machine", "coffee_mug", "dinner_plate", "apple_pie"):
        assert subject in subjects, subject
    scenes = {r["subject"] for r in rows if r["category"] == "backgrounds" and r["subcategory"] == "scene"}
    assert {"roadside_diner", "garage_workshop", "apartment_hallway"} <= scenes


def test_excluded_chroma_failures_are_not_ingested():
    subjects = {r["subject"] for r in _manifest() if "tv-expansion" in r.get("tags", [])}
    assert "smartphone" not in subjects
    assert "scissors_school" not in subjects


def test_shipped_catalog_snapshot_matches_manifest():
    raw = lzma.decompress((ROOT / "db" / "assets.db.xz").read_bytes())
    tmp = ROOT / "db" / ".test-snapshot.db"
    tmp.write_bytes(raw)
    try:
        conn = sqlite3.connect(tmp)
        ok = {s for (s,) in conn.execute("select slug from assets where status = 'ok'")}
        hits = conn.execute("select count(*) from assets_fts where assets_fts match 'diner'").fetchone()[0]
        conn.close()
    finally:
        tmp.unlink(missing_ok=True)
    manifest = {r["slug"] for r in _manifest()}
    assert ok == manifest
    assert hits >= 2
    digest = hashlib.sha256((ROOT / "db" / "assets.db.xz").read_bytes()).hexdigest()
    assert (ROOT / "plugin" / "db" / "assets.db.xz").read_bytes() == (ROOT / "db" / "assets.db.xz").read_bytes()
    assert (ROOT / "plugin" / "db" / "assets.db.xz.sha256").read_text().split()[0] == digest
