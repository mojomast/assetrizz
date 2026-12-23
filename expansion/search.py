"""Local expansion search over backlog + existing catalog fields.

No model inference. Ranked candidates include a short reason string.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 1}


def load_backlog(root: Path = ROOT) -> dict:
    return json.loads((root / "expansion" / "backlog.json").read_text())


def search(query: str, limit: int = 8, root: Path = ROOT) -> list[dict]:
    backlog = load_backlog(root)
    q_tokens = _tokens(query)
    scored = []
    for item in backlog["subjects"]:
        hay = " ".join(
            [
                item["name"],
                item["subject_id"].replace("_", " "),
                item["group"].replace("_", " "),
                item.get("notes") or "",
                " ".join(item.get("matching_slugs") or []),
                " ".join(item.get("matching_accessory_ids") or []),
            ]
        )
        tokens = _tokens(hay)
        overlap = q_tokens & tokens
        if not overlap:
            continue
        score = len(overlap) * 10
        if item["status"] in {"needs_metadata", "existing_ready"}:
            score += 3
        if item["status"] == "missing":
            score -= 1
        reasons = [f"matched terms: {', '.join(sorted(overlap))}"]
        if item.get("matching_slugs"):
            reasons.append(f"existing slug {item['matching_slugs'][0]}")
        elif item.get("matching_accessory_ids"):
            reasons.append(f"existing accessory {item['matching_accessory_ids'][0]}")
        else:
            reasons.append(f"status {item['status']}")
        scored.append(
            {
                "subject_id": item["subject_id"],
                "name": item["name"],
                "status": item["status"],
                "priority_pack": item["priority_pack"],
                "score": score,
                "reasons": reasons,
                "matching_slugs": item.get("matching_slugs") or [],
            }
        )
    scored.sort(key=lambda r: (-r["score"], r["name"]))
    return scored[:limit]
