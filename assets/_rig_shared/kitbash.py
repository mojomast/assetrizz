#!/usr/bin/env python3
"""Socket-aware mix-and-match composer for terry-hd-rig-v2 character packs.

Assembles a brand-new, fully renderable & validatable character rig by mixing:
- head (+ 13 viseme delta plates) from head_from
- torso/body from torso_from
- arms/sleeves/hands/shoulder caps from arms_from
- thighs/shins from legs_from
- shoes/feet from shoes_from
- optional accessories attached to sockets (head_top, eyes, neck_acc, back, left_hand_prop, right_hand_prop)
- optional clothing overlays (torso_overlay)

All parts snap-align cleanly at their explicit socket coordinates so there are no floating joints
or neck/hip/ankle gaps even across different body types.
"""
from __future__ import annotations

import argparse
import copy
import json
import shutil
from pathlib import Path
from typing import Any

from PIL import Image

from rig import Rig, hex_to_rgb, tint_image_to_skin


def _shift_bounds(bounds: list[int], dx: float, dy: float) -> list[int]:
    return [round(bounds[0] + dx), round(bounds[1] + dy), round(bounds[2] + dx), round(bounds[3] + dy)]


def _shift_pt(pt: list[float], dx: float, dy: float) -> list[float]:
    return [round(pt[0] + dx, 1), round(pt[1] + dy, 1)]


def _copy_asset(src_root: Path, rel_path: str, dst_root: Path, tint_rgb: tuple[int, int, int] | None = None) -> None:
    src = src_root / rel_path
    if not src.exists():
        return
    dst = dst_root / rel_path
    dst.parent.mkdir(parents=True, exist_ok=True)
    if tint_rgb is not None:
        im = Image.open(src).convert("RGBA")
        im = tint_image_to_skin(im, tint_rgb)
        im.save(dst)
    else:
        shutil.copy2(src, dst)


def compose_rig(
    out_dir: str | Path,
    *,
    torso_from: str | Path,
    head_from: str | Path | None = None,
    arms_from: str | Path | None = None,
    legs_from: str | Path | None = None,
    shoes_from: str | Path | None = None,
    accessories: list[dict[str, Any]] | None = None,
    clothing_overlays: dict[str, dict[str, Any]] | None = None,
    character_id: str | None = None,
    display_name: str | None = None,
    match_skin: bool = True,
) -> dict[str, Any]:
    out_path = Path(out_dir).resolve()
    out_path.mkdir(parents=True, exist_ok=True)

    torso_dir = Path(torso_from).resolve()
    head_dir = Path(head_from or torso_from).resolve()
    arms_dir = Path(arms_from or torso_from).resolve()
    legs_dir = Path(legs_from or torso_from).resolve()
    shoes_dir = Path(shoes_from or legs_from or torso_from).resolve()

    t_rig = json.loads((torso_dir / "rig.json").read_text())
    h_rig = json.loads((head_dir / "rig.json").read_text())
    a_rig = json.loads((arms_dir / "rig.json").read_text())
    l_rig = json.loads((legs_dir / "rig.json").read_text())
    s_rig = json.loads((shoes_dir / "rig.json").read_text())

    out_rig = copy.deepcopy(t_rig)
    out_rig["character_id"] = character_id or out_path.name
    out_rig["display_name"] = display_name or out_rig["character_id"].replace("_", " ").title()
    out_rig["skin_tone_hex"] = h_rig.get("skin_tone_hex", t_rig.get("skin_tone_hex", "#D9A882"))
    out_rig["body_type"] = t_rig.get("body_type", "average")
    out_rig["kitbash_sources"] = {
        "torso": t_rig.get("character_id", torso_dir.name),
        "head": h_rig.get("character_id", head_dir.name),
        "arms": a_rig.get("character_id", arms_dir.name),
        "legs": l_rig.get("character_id", legs_dir.name),
        "shoes": s_rig.get("character_id", shoes_dir.name),
    }

    t_sock = t_rig.get("sockets", {})
    h_sock = h_rig.get("sockets", {})
    a_sock = a_rig.get("sockets", {})
    l_sock = l_rig.get("sockets", {})
    s_sock = s_rig.get("sockets", {})

    # 1. Copy torso body part
    _copy_asset(torso_dir, t_rig["parts"]["body"]["path"], out_path)

    # 2. Head + 13 visemes snapped to torso's neck_socket
    t_neck = t_sock.get("neck_socket", t_rig["parts"]["head"]["pivot"])
    h_neck = h_sock.get("neck_socket", h_rig["parts"]["head"]["pivot"])
    hdx, hdy = t_neck[0] - h_neck[0], t_neck[1] - h_neck[1]

    out_rig["parts"]["head"] = copy.deepcopy(h_rig["parts"]["head"])
    out_rig["parts"]["head"]["bounds"] = _shift_bounds(h_rig["parts"]["head"]["bounds"], hdx, hdy)
    out_rig["parts"]["head"]["pivot"] = _shift_pt(h_rig["parts"]["head"]["pivot"], hdx, hdy)
    out_rig["head_deltas"] = copy.deepcopy(h_rig.get("head_deltas", {}))
    _copy_asset(head_dir, h_rig["parts"]["head"]["path"], out_path)
    for v_info in out_rig["head_deltas"].values():
        _copy_asset(head_dir, v_info["path"], out_path)
    # Also copy full head variants if present (backward compat)
    for v in out_rig["parts"]["head"].get("variants", []):
        rel = f"assets/parts/heads/{v}.png"
        if (head_dir / rel).exists():
            _copy_asset(head_dir, rel, out_path)
    # Update mouth & head sockets
    if "mouth" in h_rig["joints"]:
        out_rig["joints"]["mouth"] = _shift_pt(h_rig["joints"]["mouth"], hdx, hdy)
    for sk in ("head_top", "eyes"):
        if sk in h_sock:
            out_rig["sockets"][sk] = _shift_pt(h_sock[sk], hdx, hdy)

    # 3. Arms + sleeves + shoulder caps + hands snapped to torso's left/right shoulder sockets
    hand_tint = hex_to_rgb(out_rig["skin_tone_hex"]) if (match_skin and arms_dir != head_dir) else None
    out_rig["arm_deformation"] = copy.deepcopy(a_rig.get("arm_deformation", {}))
    for side in ("left", "right"):
        t_sh = t_sock.get(f"{side}_shoulder_socket", t_rig["joints"][f"{side}_shoulder"])
        a_sh = a_sock.get(f"{side}_shoulder_socket", a_rig["joints"][f"{side}_shoulder"])
        adx, ady = t_sh[0] - a_sh[0], t_sh[1] - a_sh[1]
        for jname in (f"{side}_shoulder", f"{side}_elbow", f"{side}_wrist"):
            out_rig["joints"][jname] = _shift_pt(a_rig["joints"][jname], adx, ady)
        out_rig["sockets"][f"{side}_shoulder_socket"] = list(t_sh)
        out_rig["sockets"][f"{side}_hand_prop"] = list(out_rig["joints"][f"{side}_wrist"])
        for pname in (f"{side}_shoulder_cap", f"{side}_upper_arm", f"{side}_forearm", f"{side}_hand"):
            p = copy.deepcopy(a_rig["parts"][pname])
            p["bounds"] = _shift_bounds(p["bounds"], adx, ady)
            p["pivot"] = _shift_pt(p["pivot"], adx, ady)
            out_rig["parts"][pname] = p
            _copy_asset(arms_dir, p["path"], out_path, tint_rgb=(hand_tint if pname.endswith("_hand") else None))
        tex = out_rig["arm_deformation"].get(f"{side}_texture")
        if tex:
            _copy_asset(arms_dir, tex, out_path)

    # 4. Legs (thighs + shins) snapped to torso's left/right hip sockets
    for side in ("left", "right"):
        t_hip = t_sock.get(f"{side}_hip_socket", t_rig["joints"][f"{side}_hip"])
        l_hip = l_sock.get(f"{side}_hip_socket", l_rig["joints"][f"{side}_hip"])
        ldx, ldy = t_hip[0] - l_hip[0], t_hip[1] - l_hip[1]
        for jname in (f"{side}_hip", f"{side}_knee", f"{side}_ankle"):
            out_rig["joints"][jname] = _shift_pt(l_rig["joints"][jname], ldx, ldy)
        out_rig["sockets"][f"{side}_hip_socket"] = list(t_hip)
        out_rig["sockets"][f"{side}_ankle_socket"] = list(out_rig["joints"][f"{side}_ankle"])
        for pname in (f"{side}_thigh", f"{side}_shin"):
            p = copy.deepcopy(l_rig["parts"][pname])
            p["bounds"] = _shift_bounds(p["bounds"], ldx, ldy)
            p["pivot"] = _shift_pt(p["pivot"], ldx, ldy)
            out_rig["parts"][pname] = p
            _copy_asset(legs_dir, p["path"], out_path)

        # 5. Shoes/feet snapped to legs' updated ankle socket
        cur_ankle = out_rig["joints"][f"{side}_ankle"]
        s_ankle = s_sock.get(f"{side}_ankle_socket", s_rig["joints"][f"{side}_ankle"])
        sdx, sdy = cur_ankle[0] - s_ankle[0], cur_ankle[1] - s_ankle[1]
        fp = copy.deepcopy(s_rig["parts"][f"{side}_foot"])
        fp["bounds"] = _shift_bounds(fp["bounds"], sdx, sdy)
        fp["pivot"] = _shift_pt(fp["pivot"], sdx, sdy)
        out_rig["parts"][f"{side}_foot"] = fp
        _copy_asset(shoes_dir, fp["path"], out_path)

    # 6. Optional accessories & clothing overlays
    out_rig["accessories"] = list(accessories or [])
    out_rig["clothing_overlays"] = dict(clothing_overlays or {})

    (out_path / "rig.json").write_text(json.dumps(out_rig, indent=2) + "\n")
    val = Rig(out_path).validate()
    (out_path / "VALIDATION.json").write_text(json.dumps(val, indent=2) + "\n")
    return val


def main() -> None:
    ap = argparse.ArgumentParser(description="Mix and match terry-hd-rig-v2 packs by sockets")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--torso", required=True, type=Path)
    ap.add_argument("--head", type=Path, default=None)
    ap.add_argument("--arms", type=Path, default=None)
    ap.add_argument("--legs", type=Path, default=None)
    ap.add_argument("--shoes", type=Path, default=None)
    ap.add_argument("--id", dest="character_id", default=None)
    ap.add_argument("--name", dest="display_name", default=None)
    ap.add_argument("--no-skin-match", action="store_true")
    args = ap.parse_args()
    val = compose_rig(
        args.out,
        torso_from=args.torso,
        head_from=args.head,
        arms_from=args.arms,
        legs_from=args.legs,
        shoes_from=args.shoes,
        character_id=args.character_id,
        display_name=args.display_name,
        match_skin=not args.no_skin_match,
    )
    print(json.dumps(val, indent=2))


if __name__ == "__main__":
    main()
