#!/usr/bin/env python3
"""Ingest the TV expansion packs (698 + 2,000 generated cozy_cartoon assets) into AssetRizz.

Copies clean PNGs into assets/cozy_cartoon/<category>/<subcategory>/, appends rows to
assets/manifest.jsonl, inserts rows into db/assets.db (FTS maintained by triggers),
updates assets/stats.json, and writes expansion/tv-expansion-ingest.json (provenance,
placement hints, QA notes). Idempotent: skips slugs already present.
"""
from __future__ import annotations
import argparse, glob, hashlib, json, os, shutil, sqlite3, sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from pipeline.tv_expansion_mapping import classify
except ImportError:  # run as a script from pipeline/
    from tv_expansion_mapping import classify

REPO = Path(__file__).resolve().parents[1]
SRC = Path(os.environ.get("TV_EXPANSION_SRC", REPO.parent / "assetrizz-tv-expansion"))
PLAN_DIR = Path(os.environ.get("TV_EXPANSION_PLAN", "/workspace/tv-ingest"))
sys.path.insert(0, str(REPO))
from pipeline.process import extract_palette, dhash  # noqa: E402

STYLE = "cozy_cartoon"
LICENSE = "original, generated for Kyle Durepos"
EXCLUDE = {
    "smartphone": "chroma-key failure: screen is solid opaque magenta key colour (~57% of opaque pixels)",
    "scissors_school": "chroma-key failure: solid magenta key colour left inside both finger loops (~26% of opaque pixels)",
}
MINOR_QA = {
    "reading_glasses": "minor magenta residue inside lenses",
    "comb": "minor magenta residue between teeth",
    "desk_fan": "minor magenta visible through grille",
    "shopping_basket": "magenta residue showing through weave",
    "hockey_goal_net": "net mesh tinted pink by key residue",
    "basketball_hoop": "pink residue in net gaps",
    "soccer_goal_net": "minor pink/grey in net gaps",
    "fishing_net": "enclosed magenta in mesh",
    "lobster_trap": "enclosed magenta in gaps",
    "hanging_flower_basket": "enclosed magenta between hanging ropes",
    "popsicle": "visible pink halo around outline",
    "cocktail_glass": "small pink specks",
    "barn_front_facade": "magenta/pink fringe along bottom ground strip",
    "birch_tree": "small magenta specks in canopy gaps",
    "bird_cage_standing": "small pink traces between bars",
    "baby_stroller": "faint pink around wheel spokes",
}
for _f in "futon daybed chaise_modern armchair_wingback crib_nursery hospital_bed_adjustable bed_king poker_table roulette_table pallet_rack bakery_rack deli_slicer clothing_rack_round".split():
    MINOR_QA.setdefault(_f, "magenta floor-shadow remnant under object")

PACK_LABEL = {"out": "tv-expansion-698", "out-2000": "tv-expansion-2000"}


def load_sources():
    items = json.loads((PLAN_DIR / "plan_items.json").read_text())
    res = json.loads((PLAN_DIR / "imgstats.json").read_text())
    out = []
    for subject, st in sorted(res.items()):
        out.append((subject, items[subject], st))
    return out


def review_notes():
    notes = {}
    for f in glob.glob(str(SRC / "out/*/result.json")) + glob.glob(str(SRC / "out-2000/*/result.json")):
        d = json.loads(Path(f).read_text())
        rn = d.get("review_notes")
        if isinstance(rn, dict):
            for k, v in rn.items():
                if isinstance(v, str):
                    notes[k] = v
        for q in d.get("quality_flags") or []:
            if isinstance(q, dict) and q.get("subject_id"):
                notes[q["subject_id"]] = q.get("issue", "")
        qa = d.get("qa")
        if isinstance(qa, dict):
            for q in qa.get("semantic_issues") or []:
                notes[q["subject_id"]] = q.get("issue", "")
        worker_notes = []
        for key in ("qa_notes", "notes"):
            v = d.get(key)
            if isinstance(v, list):
                worker_notes += [x for x in v if isinstance(x, str)]
            elif isinstance(v, dict):
                worker_notes += [x for x in (v.get("visual_review_flags") or []) if isinstance(x, str)]
        ids = set()
        for x in d.get("files") or []:
            if isinstance(x, str):
                ids.add(Path(x).stem)
            elif isinstance(x, dict) and x.get("subject_id"):
                ids.add(x["subject_id"])
        for n in worker_notes:
            head = n.split(":", 1)[0].strip()
            if head in ids and ("miss" in n.lower() or "rather than" in n.lower() or "instead" in n.lower() or "drift" in n.lower()):
                notes.setdefault(head, n)
    return notes


def alpha_bbox(im):
    a = np.asarray(im.convert("RGBA"))[:, :, 3]
    op = a > 16
    if not op.any():
        return None
    ys, xs = np.where(op)
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1], float(op.mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    manifest_path = REPO / "assets/manifest.jsonl"
    rows = [json.loads(l) for l in manifest_path.read_text().splitlines() if l.strip()]
    existing_slugs = {r["slug"] for r in rows}
    notes = review_notes()
    new_rows, provenance, db_rows = [], [], []
    skipped = []
    for subject, it, st in load_sources():
        if subject in EXCLUDE:
            skipped.append({"subject_id": subject, "source": st["path"], "reason": EXCLUDE[subject]})
            continue
        cat, sub = classify(subject, it)
        rel = f"assets/{STYLE}/{cat}/{sub}/{subject}.png"
        slug = f"{STYLE}/{cat}/{sub}/{subject}"
        if slug in existing_slugs:
            continue
        src = SRC / st["path"]
        im = Image.open(src); im.load()
        w, h = im.size
        pack = PACK_LABEL[st["path"].split("/")[0]]
        sha = hashlib.sha256(src.read_bytes()).hexdigest()
        palette, dominant = extract_palette(im)
        rgba = im.convert("RGBA")
        has_alpha = bool((np.asarray(rgba)[:, :, 3] < 250).any())
        bb = alpha_bbox(im)
        bbox, opaque_fraction = bb if bb else (None, 1.0)
        name = it.get("name") or subject.replace("_", " ")
        group = it.get("group") or it.get("pack_id") or ""
        words = [t for t in subject.split("_") if t]
        kind = it["kind"]
        tags = [cat, sub, subject, STYLE, f"{w}x{h}", ".png", "cartoon", "cozy", "tv-expansion", pack, kind]
        if group:
            tags.append(group)
        tags += [t for t in words if t not in tags]
        if cat == "backgrounds":
            tags += ["background", "scene" if sub == "scene" else "layer"]
        if kind == "overlay":
            tags.append("overlay")
        pivot = {"x": 0.5, "y": 1.0} if cat in ("props", "furniture", "vehicles", "creatures", "buildings", "foliage", "terrain") else {"x": 0.5, "y": 0.5}
        role = {
            "environment": "scene plate (empty set)", "sky_plate": "sky plate", "parallax_layer": "parallax layer",
            "overlay": "full-frame overlay", "effect": "effect", "graphic": "broadcast/comic graphic",
        }.get(kind, kind.replace("_", " "))
        desc = f"{name}, Cozy cartoon {cat} / {sub}. TV expansion {role}"
        if group:
            desc += f" ({group.replace('_', ' ')})"
        desc += "."
        grid = it.get("grid")
        if isinstance(grid, str) and "x" in grid:
            g = [int(x) for x in grid.split("x")]
        elif isinstance(grid, int):
            g = [grid, grid]
        else:
            g = [1, 1]
        frame_info = {
            "batch_id": f"{pack}__{Path(st['path']).parent.name}{('__' + it['sheet_id']) if it.get('sheet_id') else ''}",
            "kind": "background" if cat == "backgrounds" else ("sheet" if g != [1, 1] else "single"),
            "grid": g,
            "source_size": [w, h],
            "expansion_pack": pack,
            "expansion_kind": kind,
        }
        row = {
            "slug": slug, "path": rel, "category": cat, "subcategory": sub, "subject": subject,
            "style_pack": STYLE, "tags": tags, "description": desc, "width": w, "height": h,
            "tileable": 0, "pivot": pivot, "frame_info": frame_info, "license": LICENSE,
            "sha256": sha, "palette": palette,
        }
        placement = {"pivot": [pivot["x"], pivot["y"]], "alpha_bbox_px": bbox,
                     "opaque_fraction": round(opaque_fraction, 4), "has_alpha": has_alpha}
        if bbox:
            placement["alpha_bbox_norm"] = [round(bbox[0] / w, 4), round(bbox[1] / h, 4), round(bbox[2] / w, 4), round(bbox[3] / h, 4)]
            placement["ground_contact_norm"] = [round((bbox[0] + bbox[2]) / 2 / w, 4), round(bbox[3] / h, 4)]
        qa = []
        if subject in MINOR_QA:
            qa.append(MINOR_QA[subject])
        if subject in notes:
            qa.append("generation review: " + notes[subject])
        provenance.append({
            "slug": slug, "subject_id": subject, "name": name, "kind": kind, "group": group or None,
            "pack": pack, "source_file": st["path"], "worker": Path(st["path"]).parent.name,
            "sheet_id": it.get("sheet_id"), "sheet_background": it.get("background"),
            "placement": placement, "qa_notes": qa, "sha256": sha,
        })
        new_rows.append(row)
        db_rows.append((row, dominant, has_alpha, dhash(im), qa, src, rel))
    print(f"new rows: {len(new_rows)}  excluded: {len(skipped)}  already present: {len(res_total := load_sources()) - len(new_rows) - len(skipped)}")
    print(Counter((r["category"], r["subcategory"]) for r in new_rows))
    if args.dry_run:
        return
    for row, dominant, has_alpha, ph, qa, src, rel in db_rows:
        dst = REPO / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            shutil.copy2(src, dst)
    with manifest_path.open("a") as fh:
        if not manifest_path.read_bytes().endswith(b"\n"):
            fh.write("\n")
        for r in new_rows:
            fh.write(json.dumps(r) + "\n")
    conn = sqlite3.connect(REPO / "db/assets.db")
    with conn:
        for row, dominant, has_alpha, ph, qa, src, rel in db_rows:
            conn.execute(
                """INSERT OR IGNORE INTO assets (slug, path, thumb_path, category, subcategory, subject, style_pack, tags,
                   description, width, height, has_alpha, palette, dominant_colors, tileable, pivot, frame_info, license,
                   generator, created_at, sha256, phash, status, qa_notes, batch_id, spec_id, source_sheet)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (row["slug"], row["path"], None, row["category"], row["subcategory"], row["subject"], STYLE,
                 json.dumps(row["tags"]), row["description"], row["width"], row["height"], int(has_alpha),
                 json.dumps(row["palette"]), json.dumps(dominant), 0, json.dumps(row["pivot"]),
                 json.dumps(row["frame_info"]), LICENSE, "cursor.GenerateImage", "2026-12-23T10:40:00-05:00",
                 row["sha256"], ph, "ok", json.dumps(qa), row["frame_info"]["batch_id"], row["slug"],
                 "assetrizz-tv-expansion/" + str(src.relative_to(SRC))))
    conn.close()
    all_rows = [json.loads(l) for l in manifest_path.read_text().splitlines() if l.strip()]
    stats_path = REPO / "assets/stats.json"
    stats = json.loads(stats_path.read_text())
    stats["accepted_assets"] = len(all_rows)
    stats["by_style"] = dict(sorted(Counter(r["style_pack"] for r in all_rows).items()))
    stats["by_category"] = dict(sorted(Counter(r["category"] for r in all_rows).items()))
    stats_path.write_text(json.dumps(stats, indent=2) + "\n")
    prov = {
        "schema_version": 1,
        "description": "Provenance, placement hints and QA notes for TV expansion assets ingested into assets/manifest.jsonl.",
        "style_pack": STYLE,
        "packs": {
            "tv-expansion-698": {"source": "assetrizz-tv-expansion/out", "generated": 698},
            "tv-expansion-2000": {"source": "assetrizz-tv-expansion/out-2000", "generated": 2000},
        },
        "ingested": len(provenance),
        "excluded": skipped,
        "assets": provenance,
    }
    (REPO / "expansion/tv-expansion-ingest.json").write_text(json.dumps(prov, indent=1) + "\n")
    print("done")


if __name__ == "__main__":
    main()
