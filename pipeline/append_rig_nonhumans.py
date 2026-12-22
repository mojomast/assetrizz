#!/usr/bin/env python3
"""Queue 400 riggable nonhuman humanoid characters (robots, monsters, aliens, fantasy/beastfolk),
rigchar_2001..rigchar_2400 -> 800 paired rig_body + rig_expr batches, plus 20 nonhuman_ rig_accessory
2x2 sheets (80 accessories) and 40 nonhuman_ standalone rig_clothing packs, into db/assets.db in exactly
the row format used by pipeline/append_rig_characters_2000.py (consumed by rig_ingest.py).

Safety:
  * Idempotent: keyed on batch_id / spec_id; re-running inserts nothing.
  * INSERT-only: never updates or deletes existing rows.
  * SQLite safe: timeout=60s, busy_timeout=60000, BEGIN IMMEDIATE; existing ids and
    MAX(batch_index)/MAX(queue_pos)/MAX(spec_index) are (re)computed INSIDE the write lock;
    retry loop with backoff on "database is locked"/"busy".
  * Collision checks against existing rows: character subjects, accessory item subjects and
    clothing (subject, variant) output filenames ({subject}_{variant}.png in rig_ingest), plus
    filename_hint collisions and pre-existing orphan specs for the new batches.
  * Post-insert verification inside the transaction: no duplicate batch_index / queue_pos /
    spec_index, no orphan specs for the new batches.

Usage:
    python3 pipeline/append_rig_nonhumans.py --dry-run [--db PATH]
    python3 pipeline/append_rig_nonhumans.py [--db PATH]
"""
from __future__ import annotations

import argparse
import json
import random
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

PIPELINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PIPELINE_DIR.parent
DEFAULT_DB = REPO_ROOT / "db" / "assets.db"
PACKS_PATH = PIPELINE_DIR / "style_packs.json"
STYLE_PACK = "riggable_puppet"
EXPANSION_TAG = "nonhuman_characters_v1"
SEED = 2026122203
FIRST_NUM = 2001
N_CHARS = 400
GROUPS = ["robot", "monster", "alien", "fantasy"]

sys.path.insert(0, str(PIPELINE_DIR))
import rignh_data_chars as DC  # noqa: E402
import rignh_data_wardrobe as DW  # noqa: E402

BODY_CYCLE = ["average", "slim", "stocky", "plus-size", "athletic", "petite", "broad", "tall"]

RIG_CLAUSE = (
    "Strictly bipedal humanoid silhouette with the canonical ~6.5-head A-pose proportions: exactly two arms "
    "angled slightly away from the torso, open hands with separated fingers held clearly apart from the hips, "
    "exactly two legs slightly apart, front-facing, full body head-to-toe, no extra arms, no spread wings, "
    "no tail crossing the legs, clear gaps between arms and torso and between the legs"
)
FACE_CLAUSE = (
    "clear expressive face with a clearly visible mouth (or expressive digital, screen or mechanical mouth/visor "
    "display) suitable for lip-sync expressions"
)


def build_roster() -> list[dict[str, Any]]:
    rng = random.Random(SEED)
    n = N_CHARS
    per_group = n // len(GROUPS)
    bodies = DC.BODY_TYPES
    body_pool = [bodies[i % len(bodies)] for i in range(n)]  # 50 each of 8
    rng.shuffle(body_pool)

    # 25 archetypes per group, 4 characters each -> 100 per group, ordered group by group
    slots: list[tuple] = []
    for g in GROUPS:
        archs = [a for a in DC.ARCHETYPES if a[0] == g]
        assert len(archs) == 25, (g, len(archs))
        gs = [a for a in archs for _ in range(per_group // len(archs))]
        rng.shuffle(gs)
        slots.extend(gs)
    assert len(slots) == n

    roster = []
    variant_counter: Counter = Counter()
    for idx in range(n):
        num = FIRST_NUM + idx
        bt_slug, bt_desc = body_pool[idx]
        group, slug, kind, surfaces, heads, faces, torsos, legs, feet = slots[idx]
        v = variant_counter[slug]
        variant_counter[slug] += 1
        # deterministic, well-mixed combination; rotate per variant so the 4 of one archetype differ
        surf = surfaces[(v + idx) % len(surfaces)]
        head = heads[(v * 3 + idx // 2) % len(heads)]
        face = faces[(v * 2 + idx) % len(faces)]
        torso = torsos[(v + idx // 3) % len(torsos)]
        leg = legs[(v * 2 + idx // 5) % len(legs)]
        foot = feet[(v + idx // 7) % len(feet)]
        outfit = f"{torso}, {leg}, {foot}"
        cid = f"rigchar_{num:04d}_{bt_slug.replace('-', '')}_{slug}"
        desc = f"{kind}, {bt_desc}, {surf}, {head}, {face}, wearing {outfit}"
        roster.append({
            "num": num, "char_id": cid, "group": group, "body_type": bt_slug, "arch_slug": slug,
            "surface": surf, "head": head, "face": face, "description": desc, "outfit": outfit,
            "_parts": [torso, leg, foot],
        })

    # make outfits unique across the roster by rotating footwear / legs / torso within the archetype
    by_slug = {a[1]: a for a in DC.ARCHETYPES}
    seen: set[str] = set()
    for ch in roster:
        a = by_slug[ch["arch_slug"]]
        pools = [a[6], a[7], a[8]]
        parts = list(ch["_parts"])
        tries = 0
        while ", ".join(parts) in seen and tries < 200:
            slot = 2 - (tries % 3)
            pool = pools[slot]
            cur = pool.index(parts[slot]) if parts[slot] in pool else 0
            parts[slot] = pool[(cur + 1) % len(pool)]
            if tries % 3 == 2 and tries > 0:
                parts[0] = pools[0][(pools[0].index(parts[0]) + 1) % len(pools[0])]
            tries += 1
        ch["outfit"] = ", ".join(parts)
        ch["description"] = ch["description"].rsplit(", wearing ", 1)[0] + ", wearing " + ch["outfit"]
        seen.add(ch["outfit"])
        del ch["_parts"]

    # descriptions must be unique too
    seen_d: set[str] = set()
    for ch in roster:
        if ch["description"] in seen_d:
            raise SystemExit(f"duplicate description: {ch['char_id']}")
        seen_d.add(ch["description"])
    return roster


def build(packs: dict[str, Any]) -> tuple[list[dict], list[dict], list[dict]]:
    pack = packs[STYLE_PACK]
    prefix = pack["style_prefix"]
    negative = pack["negative"]
    batches: list[dict] = []
    specs: list[dict] = []

    roster = build_roster()
    for ch in roster:
        cid = ch["char_id"]
        tags_json = json.dumps([
            "riggable", "puppet", "mix_and_match", "nonhuman",
            f"body_type:{ch['body_type']}", f"clothing:{ch['arch_slug']}",
            f"group:{ch['group']}", ch["arch_slug"], EXPANSION_TAG,
        ])
        body_bid = f"{STYLE_PACK}__rig_body__{cid}"
        body_prompt = (
            f"{prefix}. Subject: {ch['description']}. "
            f"Full head-to-toe front-facing A-pose matching the canonical A-pose reference proportions, "
            f"both arms angled clearly 22-28 degrees away from torso with clean armpit gap, "
            f"legs slightly parted with clean thigh gap, neutral closed-mouth expression, eyes looking straight ahead. "
            f"{RIG_CLAUSE}. Character has a {FACE_CLAUSE}. "
            f"Avoid: {negative}."
        )
        batches.append({
            "batch_id": body_bid, "kind": "rig_body", "grid_w": 1, "grid_h": 1, "n_cells": 1,
            "style_pack": STYLE_PACK, "category": "characters", "prompt": body_prompt,
            "negative": negative, "aspect_ratio": "9:16", "filename_hint": f"{body_bid}.png",
            "genre": ch["arch_slug"],
        })
        specs.append({
            "spec_id": f"{body_bid}__c0", "batch_id": body_bid, "cell_index": 0,
            "category": "characters", "subcategory": ch["arch_slug"], "subject": cid,
            "variant": "body", "style_pack": STYLE_PACK, "tags": tags_json,
            "description": ch["description"], "prompt": body_prompt, "negative": negative,
            "style_prefix": prefix, "target_w": 887, "target_h": 1774, "tileable": 0,
            "perspective": "front_apose", "pivot_x": 0.5, "pivot_y": 1.0, "has_alpha_intended": 1,
        })

        expr_bid = f"{STYLE_PACK}__rig_expr__{cid}"
        expr_prompt = (
            f"2x2 grid of 4 identical straight-on front-facing head portraits of the exact same character from the reference head image, "
            f"same hair, same face shape, same ink outlines and muted digital painting style, locked head scale and exact centered alignment in each quadrant, "
            f"solid flat bright magenta background #FF00FF, no borders or grid lines or text. "
            f"Top-left: eyes gently closed blinking, neutral closed mouth. "
            f"Top-right: eyes open, wide open mouth saying 'AH'. "
            f"Bottom-left: eyes open, rounded pursed mouth saying 'OO'. "
            f"Bottom-right: eyes open, wide smiling open teeth mouth saying 'EE'. "
            f"The mouth may be a natural mouth, muzzle, beak, or an expressive digital screen / mechanical mouth display, "
            f"but each quadrant must show the described mouth shape clearly. "
            f"Avoid: {negative}."
        )
        batches.append({
            "batch_id": expr_bid, "kind": "rig_expr", "grid_w": 2, "grid_h": 2, "n_cells": 1,
            "style_pack": STYLE_PACK, "category": "characters", "prompt": expr_prompt,
            "negative": negative, "aspect_ratio": "1:1", "filename_hint": f"{expr_bid}.png",
            "genre": ch["arch_slug"],
        })
        specs.append({
            "spec_id": f"{expr_bid}__c0", "batch_id": expr_bid, "cell_index": 0,
            "category": "characters", "subcategory": ch["arch_slug"], "subject": cid,
            "variant": "rig", "style_pack": STYLE_PACK, "tags": tags_json,
            "description": ch["description"], "prompt": expr_prompt, "negative": negative,
            "style_prefix": prefix, "target_w": 887, "target_h": 1774, "tileable": 0,
            "perspective": "front_apose", "pivot_x": 0.5, "pivot_y": 1.0, "has_alpha_intended": 1,
        })

    for sheet_slug, socket_name, cat_label, items in DW.ACCESSORY_SHEETS:
        assert len(items) == 4 and sheet_slug.startswith("nonhuman_"), sheet_slug
        bid = f"{STYLE_PACK}__rig_accessory__{sheet_slug}"
        cell_descs = [f"Top-left: {items[0][1]}.", f"Top-right: {items[1][1]}.",
                      f"Bottom-left: {items[2][1]}.", f"Bottom-right: {items[3][1]}."]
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
            assert item_slug.startswith("nonhuman_"), item_slug
            tags = ["riggable", "accessory", "mix_and_match", "nonhuman", f"socket:{socket_name}",
                    f"accessory_type:{cat_label}", EXPANSION_TAG]
            specs.append({
                "spec_id": f"{bid}__c{ci}", "batch_id": bid, "cell_index": ci,
                "category": "accessories", "subcategory": cat_label, "subject": item_slug,
                "variant": socket_name, "style_pack": STYLE_PACK, "tags": json.dumps(tags),
                "description": item_desc, "prompt": prompt, "negative": negative, "style_prefix": prefix,
                "target_w": 512, "target_h": 512, "tileable": 0, "perspective": "front_straight",
                "pivot_x": 0.5, "pivot_y": 0.5, "has_alpha_intended": 1,
            })

    for i, (cl_slug, slot, cl_desc) in enumerate(DW.CLOTHING_PACKS):
        assert cl_slug.split("_")[1] == "nonhuman", cl_slug
        bt_slug = BODY_CYCLE[i % len(BODY_CYCLE)]
        bid = f"{STYLE_PACK}__rig_clothing__{cl_slug}"
        desc_full = f"{cl_desc}, {DW.SLOT_SUFFIX[slot]}"
        prompt = (
            f"Semi-realistic editorial digital painting character wardrobe asset, fine dark ink outlines, subtle pen cross-hatching, "
            f"muted natural colors, clean cutout puppet style, {desc_full}, pose-locked to match the canonical straight-on front-facing A-pose "
            f"silhouette proportions with no mannequin and no person inside, solid flat bright magenta background #FF00FF, no floor, no shadow, no text. "
            f"Avoid: {negative}."
        )
        batches.append({
            "batch_id": bid, "kind": "rig_clothing", "grid_w": 1, "grid_h": 1, "n_cells": 1,
            "style_pack": STYLE_PACK, "category": "clothing", "prompt": prompt, "negative": negative,
            "aspect_ratio": "9:16", "filename_hint": f"{bid}.png", "genre": slot,
        })
        tags = ["riggable", "clothing", "mix_and_match", "nonhuman", f"slot:{slot}", f"body_type:{bt_slug}", EXPANSION_TAG]
        specs.append({
            "spec_id": f"{bid}__c0", "batch_id": bid, "cell_index": 0,
            "category": "clothing", "subcategory": slot, "subject": cl_slug, "variant": bt_slug,
            "style_pack": STYLE_PACK, "tags": json.dumps(tags), "description": desc_full,
            "prompt": prompt, "negative": negative, "style_prefix": prefix,
            "target_w": 887, "target_h": 1774, "tileable": 0, "perspective": "front_apose",
            "pivot_x": 0.5, "pivot_y": 1.0, "has_alpha_intended": 1,
        })
    return batches, specs, roster


def validate_built(batches: list[dict], specs: list[dict], roster: list[dict]) -> dict:
    bids = [b["batch_id"] for b in batches]
    sids = [s["spec_id"] for s in specs]
    if len(bids) != len(set(bids)) or len(sids) != len(set(sids)):
        raise SystemExit("duplicate batch_id/spec_id within built list")
    nums = [c["num"] for c in roster]
    if nums != list(range(FIRST_NUM, FIRST_NUM + N_CHARS)):
        raise SystemExit("character numbering wrong")
    bt = Counter(c["body_type"] for c in roster)
    if set(bt.values()) != {N_CHARS // 8} or len(bt) != 8:
        raise SystemExit(f"body types not evenly split: {bt}")
    grp = Counter(c["group"] for c in roster)
    if set(grp.values()) != {N_CHARS // 4} or len(grp) != 4:
        raise SystemExit(f"groups not evenly split: {grp}")
    kinds = Counter(b["kind"] for b in batches)
    expect = {"rig_body": 400, "rig_expr": 400, "rig_accessory": 20, "rig_clothing": 40}
    if dict(kinds) != expect:
        raise SystemExit(f"unexpected kind counts {dict(kinds)}")
    hints = [b["filename_hint"] for b in batches]
    if len(hints) != len(set(hints)):
        raise SystemExit("duplicate filename_hint within built list")
    files = [f"{s['subject']}_{s['variant']}.png" for s in specs if s["category"] != "characters"]
    if len(files) != len(set(files)):
        raise SystemExit("duplicate accessory/clothing output filename within built list")
    for c in roster:
        if not c["char_id"].startswith(f"rigchar_{c['num']:04d}_"):
            raise SystemExit("bad char id")
    return {
        "body_types": dict(sorted(bt.items())),
        "groups": dict(sorted(grp.items())),
        "archetypes": len({c["arch_slug"] for c in roster}),
        "unique_outfits": len({c["outfit"] for c in roster}),
        "unique_descriptions": len({c["description"] for c in roster}),
    }


def _is_locked(e: BaseException) -> bool:
    m = str(e).lower()
    return "locked" in m or "busy" in m


def _counts(conn: sqlite3.Connection) -> dict:
    return {f"{k}/{s}": n for k, s, n in conn.execute(
        "SELECT kind, status, COUNT(*) FROM batches WHERE style_pack=? GROUP BY 1,2 ORDER BY 1,2",
        (STYLE_PACK,))}


def _dup_checks(conn: sqlite3.Connection) -> dict:
    q = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
    return {
        "dup_batch_index": q("SELECT COUNT(*) - COUNT(DISTINCT batch_index) FROM batches"),
        "dup_queue_pos": q("SELECT COUNT(*) - COUNT(DISTINCT queue_pos) FROM batches WHERE queue_pos IS NOT NULL"),
        "dup_spec_index": q("SELECT COUNT(*) - COUNT(DISTINCT spec_index) FROM specs"),
        "orphan_specs": q("SELECT COUNT(*) FROM specs s LEFT JOIN batches b ON b.batch_id=s.batch_id WHERE b.batch_id IS NULL"),
    }


def insert(db_path: Path, batches: list[dict], specs: list[dict], dry_run: bool, retries: int = 20) -> dict:
    delay = 0.5
    for attempt in range(retries):
        conn = None
        try:
            conn = sqlite3.connect(str(db_path), timeout=60.0, isolation_level=None)
            conn.execute("PRAGMA busy_timeout=60000")
            before = _counts(conn)
            if dry_run:
                ex_b = {r[0] for r in conn.execute("SELECT batch_id FROM batches")}
                new_b = [b for b in batches if b["batch_id"] not in ex_b]
                return {"dry_run": True, "new_batches": len(new_b),
                        "new_by_kind": dict(Counter(b["kind"] for b in new_b)), "before": before}

            conn.execute("BEGIN IMMEDIATE")
            try:
                ex_b = {r[0] for r in conn.execute("SELECT batch_id FROM batches")}
                ex_s = {r[0] for r in conn.execute("SELECT spec_id FROM specs")}
                new_batches = [b for b in batches if b["batch_id"] not in ex_b]
                new_specs = [s for s in specs if s["spec_id"] not in ex_s]
                new_bids = {b["batch_id"] for b in new_batches}

                ours = {b["batch_id"] for b in batches}
                ph = ",".join("?" * len(ours))
                args = list(ours)
                ex_char = {r[0] for r in conn.execute(
                    f"SELECT subject FROM specs WHERE category='characters' AND batch_id NOT IN ({ph})", args)}
                ex_acc = {r[0] for r in conn.execute(
                    f"SELECT subject FROM specs WHERE category='accessories' AND batch_id NOT IN ({ph})", args)}
                ex_clo = {(r[0], r[1]) for r in conn.execute(
                    f"SELECT subject, variant FROM specs WHERE category='clothing' AND batch_id NOT IN ({ph})", args)}
                ex_hints = {r[0] for r in conn.execute(
                    f"SELECT filename_hint FROM batches WHERE batch_id NOT IN ({ph})", args)}
                coll = []
                for s in new_specs:
                    if s["category"] == "characters" and s["subject"] in ex_char:
                        coll.append(s["subject"])
                    elif s["category"] == "accessories" and s["subject"] in ex_acc:
                        coll.append(s["subject"])
                    elif s["category"] == "clothing" and (s["subject"], s["variant"]) in ex_clo:
                        coll.append(s["subject"])
                for b in new_batches:
                    if b["filename_hint"] in ex_hints:
                        coll.append(b["filename_hint"])
                # a batch we consider "new" must not have orphan specs, and vice versa
                for s in new_specs:
                    if s["batch_id"] not in new_bids:
                        coll.append(s["spec_id"])
                for b in new_batches:
                    if any(s["batch_id"] == b["batch_id"] and s["spec_id"] in ex_s for s in specs):
                        coll.append(b["batch_id"])
                if coll:
                    raise SystemExit(f"collision with existing rows: {sorted(set(coll))[:20]}")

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
                         b["filename_hint"], "pending", max_qp + 1 + i, b["genre"]))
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
                         s["has_alpha_intended"]))
                dups = _dup_checks(conn)
                if any(dups.values()):
                    raise SystemExit(f"post-insert duplicate/orphan check failed: {dups}")
                after = _counts(conn)
                conn.execute("COMMIT")
            except BaseException:
                try:
                    conn.execute("ROLLBACK")
                except Exception:
                    pass
                raise
            return {
                "inserted_batches": len(new_batches),
                "inserted_specs": len(new_specs),
                "inserted_by_kind": dict(Counter(b["kind"] for b in new_batches)),
                "skipped_batches": len(batches) - len(new_batches),
                "attempts": attempt + 1,
                "dup_checks": dups,
                "before": before,
                "after": after,
            }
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
    batches, specs, roster = build(packs)
    stats = validate_built(batches, specs, roster)
    res = insert(args.db, batches, specs, dry_run=args.dry_run)
    res["built_batches"] = len(batches)
    res["built_specs"] = len(specs)
    res["roster"] = stats
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
