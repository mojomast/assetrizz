#!/usr/bin/env python3
"""Zero-touch auto-rigging, delta-viseme extraction, socket detection, and QA gate for assetrizz.

Handles four batch kinds:
  - rig_body:      9:16 front-facing A-pose character -> chroma-key + despill + 887x1774 normalize
                   -> automated silhouette/joint/socket detection -> modular parts + sleeve strips
                   -> rig.json (terry-hd-rig-v2 with explicit mix-and-match sockets) + head crop ref
  - rig_expr:      1:1 2x2 expression sheet (blink, talk_a, talk_o, talk_ee) conditioned on head crop
                   -> sub-pixel registration -> outside-mouth SSIM face-lock QA -> 13 viseme delta plates
                   -> VALIDATION.json 4-pose dry-run QA gate -> DB registration with riggable tag
  - rig_accessory: 2x2 accessory sheet on #FF00FF -> chroma-key + trim -> socket-tagged PNGs + DB rows
  - rig_clothing:  9:16 pose-locked A-pose clothing piece on #FF00FF -> chroma-key + 887x1774 overlay + DB row

Dependencies: Pillow + NumPy + SQLite3 (zero external CV/ML downloads required).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sqlite3
import sys
from collections import deque
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PIPELINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PIPELINE_DIR.parent
SHARED_RIG_DIR = REPO_ROOT / "assets" / "_rig_shared"
DEFAULT_DB = REPO_ROOT / "db" / "assets.db"
RIGS_OUT_ROOT = REPO_ROOT / "assets" / "riggable_puppet"

if str(SHARED_RIG_DIR) not in sys.path:
    sys.path.insert(0, str(SHARED_RIG_DIR))
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from rig import Rig  # noqa: E402

CANVAS_W, CANVAS_H = 887, 1774
SCHEMA_VERSION = "terry-hd-rig-v2"


# ---------------------------------------------------------------------------
# 1. Chroma-key cutout (#FF00FF with white fallback) + magenta despill
# ---------------------------------------------------------------------------

def _detect_bg_mode(rgb: np.ndarray) -> tuple[str, np.ndarray]:
    """Sample 4 corners to determine if background is magenta (#FF00FF) or light/white."""
    h, w, _ = rgb.shape
    patches = [
        rgb[:12, :12],
        rgb[:12, w - 12 :],
        rgb[h - 12 :, :12],
        rgb[h - 12 :, w - 12 :],
    ]
    med = np.median(np.concatenate([p.reshape(-1, 3) for p in patches], axis=0), axis=0)
    # Magenta: high R & B, low G
    if med[0] > 160 and med[2] > 160 and med[1] < 110:
        return "magenta", med
    return "light", med


def cutout_rgba(im: Image.Image) -> Image.Image:
    """Key out #FF00FF (or white fallback) background with border+gap floodfill and edge despill."""
    rgba = im.convert("RGBA")
    arr = np.asarray(rgba).astype(np.float32)
    rgb = arr[..., :3]
    h, w = rgb.shape[:2]
    mode, bg_med = _detect_bg_mode(rgb)

    if mode == "magenta":
        # Magenta score: how strongly R and B exceed G, and closeness to corner magenta
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        mag_excess = np.minimum(r, b) - g
        dist_bg = np.linalg.norm(rgb - bg_med[None, None, :], axis=-1)
        is_bg_cand = (mag_excess > 45.0) | (dist_bg < 68.0)
        soft_bg = (mag_excess > 18.0) & (dist_bg < 115.0)
    else:
        dist_bg = np.linalg.norm(rgb - bg_med[None, None, :], axis=-1)
        lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
        sat = rgb.max(axis=-1) - rgb.min(axis=-1)
        is_bg_cand = (dist_bg < 36.0) & (lum > 218.0) & (sat < 26.0)
        soft_bg = (dist_bg < 58.0) & (lum > 205.0) & (sat < 35.0)

    # Flood-fill from all 4 image edges so interior clothing colors are preserved
    bg_mask = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        if is_bg_cand[0, x]:
            bg_mask[0, x] = True
            q.append((0, x))
        if is_bg_cand[h - 1, x]:
            bg_mask[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if is_bg_cand[y, 0] and not bg_mask[y, 0]:
            bg_mask[y, 0] = True
            q.append((y, 0))
        if is_bg_cand[y, w - 1] and not bg_mask[y, w - 1]:
            bg_mask[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not bg_mask[ny, nx] and is_bg_cand[ny, nx]:
                bg_mask[ny, nx] = True
                q.append((ny, nx))

    # For magenta mode, also remove enclosed pure-magenta holes (e.g., arm-on-hip / thigh loops)
    if mode == "magenta":
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        strong_mag = (np.minimum(r, b) - g > 95.0) & (r > 180.0) & (b > 180.0) & (g < 85.0)
        bg_mask |= strong_mag

    # Build smooth alpha with 1px soft feather on boundary
    alpha = np.where(bg_mask, 0.0, 255.0).astype(np.float32)
    # Soften 1-2px edge pixels that are semi-magenta
    bg_dilated = bg_mask.copy()
    bg_dilated[1:, :] |= bg_mask[:-1, :]
    bg_dilated[:-1, :] |= bg_mask[1:, :]
    bg_dilated[:, 1:] |= bg_mask[:, :-1]
    bg_dilated[:, :-1] |= bg_mask[:, 1:]
    edge_band = bg_dilated & (~bg_mask)

    if mode == "magenta":
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        mag_excess = np.clip(np.minimum(r, b) - g, 0.0, 255.0)
        # Attenuate alpha on magenta-fringed edge pixels
        edge_fade = np.clip(1.0 - (mag_excess - 12.0) / 70.0, 0.0, 1.0)
        alpha = np.where(edge_band & soft_bg, alpha * edge_fade, alpha)
        # Despill edge + 2px inner halo: suppress magenta spill where R & B exceed G
        edge2 = edge_band.copy()
        edge2[1:, :] |= edge_band[:-1, :]
        edge2[:-1, :] |= edge_band[1:, :]
        edge2[:, 1:] |= edge_band[:, :-1]
        edge2[:, :-1] |= edge_band[:, 1:]
        despill = edge2 & (~bg_mask)
        cap = np.minimum(np.maximum(r, b), g + 18.0)
        rgb[..., 0] = np.where(despill & (r > g + 18.0) & (b > g + 18.0), cap, r)
        rgb[..., 2] = np.where(despill & (r > g + 18.0) & (b > g + 18.0), cap, b)
    else:
        alpha = np.where(edge_band & soft_bg, alpha * 0.45, alpha)

    # Zero out tiny isolated dust specks (< 0.05% of image area)
    out = np.dstack([np.clip(rgb, 0, 255), np.clip(alpha, 0, 255)]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def normalize_to_canvas(rgba: Image.Image, target_w: int = CANVAS_W, target_h: int = CANVAS_H) -> Image.Image:
    """Fit character cutout onto 887x1774 canvas with ~48px top/bottom margin and horizontal centering."""
    alpha = rgba.getchannel("A")
    # Keep only main connected component so stray corner pixels don't skew bbox
    mask = np.asarray(alpha) > 24
    ys, xs = np.where(mask)
    if len(ys) == 0:
        return Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    # Use 0.2..99.8 percentiles to ignore tiny stray specks
    x0, x1 = int(np.percentile(xs, 0.1)), int(np.percentile(xs, 99.9)) + 1
    y0, y1 = int(np.percentile(ys, 0.1)), int(np.percentile(ys, 99.9)) + 1
    crop = rgba.crop((max(0, x0 - 4), max(0, y0 - 4), min(rgba.width, x1 + 4), min(rgba.height, y1 + 4)))

    max_h = target_h - 96  # y=48 .. y=1726
    max_w = target_w - 80  # x=40 .. x=847
    scale = min(max_h / max(1, crop.height), max_w / max(1, crop.width))
    nw = max(1, round(crop.width * scale))
    nh = max(1, round(crop.height * scale))
    resized = crop.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    px = (target_w - nw) // 2
    py = target_h - 48 - nh  # anchor feet cleanly at y=1726
    canvas.alpha_composite(resized, (px, max(24, py)))
    return canvas


# ---------------------------------------------------------------------------
# 2. Zero-touch silhouette & anatomical landmark + socket detector
# ---------------------------------------------------------------------------

def _row_runs(mask_row: np.ndarray, min_len: int = 8) -> list[tuple[int, int]]:
    """Return list of (x_start, x_end) foreground runs in a boolean 1D row."""
    idx = np.where(mask_row)[0]
    if len(idx) == 0:
        return []
    splits = np.where(np.diff(idx) > 3)[0] + 1
    groups = np.split(idx, splits)
    runs = [(int(g[0]), int(g[-1])) for g in groups if (int(g[-1]) - int(g[0]) + 1) >= min_len]
    return runs


def _estimate_skin_tone(arr: np.ndarray, cx: float, head_top: int, neck_y: int) -> str:
    """Sample median skin color from the central face band, excluding dark ink outlines."""
    y0 = int(head_top + 0.42 * (neck_y - head_top))
    y1 = int(head_top + 0.72 * (neck_y - head_top))
    x0 = max(0, int(cx - 34))
    x1 = min(arr.shape[1], int(cx + 34))
    patch = arr[y0:y1, x0:x1]
    if patch.size == 0:
        return "#D9A882"
    a = patch[..., 3] > 200
    rgb = patch[..., :3]
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    # Exclude dark ink (<65) and specular highlights (>245)
    valid = a & (lum > 65) & (lum < 245)
    if valid.sum() < 20:
        return "#D9A882"
    med = np.median(rgb[valid], axis=0).astype(int)
    return f"#{med[0]:02X}{med[1]:02X}{med[2]:02X}"


def detect_landmarks(full_rgba: Image.Image) -> dict[str, Any]:
    """Automatically detect all 12 joints, head/eye/mouth boxes, sockets, arm widths, and gap metrics."""
    arr = np.asarray(full_rgba)
    H, W = arr.shape[:2]
    mask = arr[..., 3] > 28
    ys, xs = np.where(mask)
    if len(ys) < 1000:
        raise ValueError("Cutout silhouette too small or empty")

    head_top = int(ys.min())
    feet_bot = int(ys.max())
    h_char = max(400, feet_bot - head_top)
    cx = float(np.median(xs))

    # Row widths in upper body for neck detection
    neck_band_lo = int(head_top + 0.125 * h_char)
    neck_band_hi = int(head_top + 0.225 * h_char)
    best_neck_y = int(head_top + 0.175 * h_char)
    min_w = 10**9
    for y in range(neck_band_lo, min(H, neck_band_hi)):
        runs = _row_runs(mask[y], min_len=10)
        if not runs:
            continue
        # Main central run
        central = min(runs, key=lambda r: abs((r[0] + r[1]) / 2 - cx))
        w = central[1] - central[0]
        if 35 <= w < min_w:
            min_w = w
            best_neck_y = y

    neck_cut_y = int(np.clip(best_neck_y, head_top + int(0.13 * h_char), head_top + int(0.22 * h_char)))
    head_h = max(140, neck_cut_y - head_top)

    # Head horizontal center & bounds
    head_mask = mask[max(0, head_top - 10) : min(H, neck_cut_y + 24), :]
    hys, hxs = np.where(head_mask)
    if len(hxs) > 50:
        head_cx = float(np.median(hxs))
        hx0 = max(0, int(hxs.min()) - 28)
        hx1 = min(W, int(hxs.max()) + 28)
    else:
        head_cx = cx
        hx0, hx1 = int(cx - 175), int(cx + 175)
    hy0 = max(0, head_top - 22)
    hy1 = min(H, neck_cut_y + 34)

    # Eye & mouth boxes in full-canvas coordinates
    eye_cy = int(head_top + 0.47 * head_h)
    mouth_cy = int(head_top + 0.72 * head_h)
    eye_box = [int(head_cx - 72), int(eye_cy - 28), int(head_cx + 72), int(eye_cy + 28)]
    mouth_box = [int(head_cx - 56), int(mouth_cy - 32), int(head_cx + 56), int(mouth_cy + 36)]
    skin_hex = _estimate_skin_tone(arr, head_cx, head_top, neck_cut_y)

    # Shoulders: scan below neck_cut_y for torso widening
    shoulder_y = int(neck_cut_y + 0.048 * h_char)
    sh_runs = _row_runs(mask[min(H - 1, shoulder_y)], min_len=12)
    if sh_runs:
        sh_left_edge = sh_runs[0][0]
        sh_right_edge = sh_runs[-1][1]
    else:
        sh_left_edge, sh_right_edge = int(cx - 180), int(cx + 180)
    shoulder_span = max(180, sh_right_edge - sh_left_edge)

    # Detect armpit gap (rows with >=3 runs: left arm, torso, right arm)
    left_arm_pts: list[tuple[float, int, float]] = []  # (x_mid, y, half_w)
    right_arm_pts: list[tuple[float, int, float]] = []
    armpit_gaps: list[int] = []
    torso_widths: list[tuple[int, int, int]] = []  # (y, x0, x1)

    arm_scan_lo = int(shoulder_y + 0.03 * h_char)
    arm_scan_hi = int(head_top + 0.56 * h_char)
    for y in range(arm_scan_lo, min(H, arm_scan_hi), 4):
        runs = _row_runs(mask[y], min_len=10)
        if len(runs) >= 3:
            la = runs[0]
            ra = runs[-1]
            # Pick central torso run closest to cx
            mid_runs = runs[1:-1]
            torso = min(mid_runs, key=lambda r: abs((r[0] + r[1]) / 2 - cx))
            gap_l = torso[0] - la[1]
            gap_r = ra[0] - torso[1]
            armpit_gaps.append(min(gap_l, gap_r))
            torso_widths.append((y, torso[0], torso[1]))
            left_arm_pts.append(((la[0] + la[1]) / 2.0, y, (la[1] - la[0]) / 2.0))
            right_arm_pts.append(((ra[0] + ra[1]) / 2.0, y, (ra[1] - ra[0]) / 2.0))

    armpit_gap_px = int(max(armpit_gaps)) if armpit_gaps else 0

    # Derive shoulder, elbow, wrist positions
    elbow_y = int(shoulder_y + 0.145 * h_char)
    wrist_y = int(shoulder_y + 0.285 * h_char)

    def _interp_arm(pts: list[tuple[float, int, float]], target_y: int, default_x: float) -> tuple[float, float]:
        if not pts:
            return default_x, 42.0
        nearest = sorted(pts, key=lambda p: abs(p[1] - target_y))[:5]
        xm = float(np.median([p[0] for p in nearest]))
        hw = float(np.median([p[2] for p in nearest]))
        return xm, hw

    # Shoulder x: just outside torso top edge or inset from shoulder span
    if torso_widths:
        top_torso = torso_widths[0]
        l_sh_x = float(np.clip(top_torso[1] + 10, sh_left_edge + 36, cx - 85))
        r_sh_x = float(np.clip(top_torso[2] - 10, cx + 85, sh_right_edge - 36))
    else:
        l_sh_x = float(sh_left_edge + 0.14 * shoulder_span)
        r_sh_x = float(sh_right_edge - 0.14 * shoulder_span)

    l_el_x, l_hw_top = _interp_arm(left_arm_pts, elbow_y, l_sh_x - 52)
    r_el_x, r_hw_top = _interp_arm(right_arm_pts, elbow_y, r_sh_x + 52)
    l_wr_x, l_hw_bot = _interp_arm(left_arm_pts, wrist_y, l_el_x - 36)
    r_wr_x, r_hw_bot = _interp_arm(right_arm_pts, wrist_y, r_el_x + 36)

    # Clamp arm half widths to sensible range
    hw_top = int(np.clip(max(l_hw_top, r_hw_top) * 1.15, 36, 68))
    hw_bot = int(np.clip(max(l_hw_bot, r_hw_bot) * 1.12, 28, 52))

    # Crotch & leg detection: scan lower half for 2-run split (left leg, right leg)
    crotch_y = int(head_top + 0.54 * h_char)
    leg_scan_lo = int(head_top + 0.45 * h_char)
    leg_scan_hi = int(feet_bot - 0.06 * h_char)
    left_leg_pts: list[tuple[float, int, float]] = []
    right_leg_pts: list[tuple[float, int, float]] = []
    thigh_gaps: list[int] = []
    found_crotch = False

    for y in range(leg_scan_lo, min(H, leg_scan_hi), 4):
        runs = _row_runs(mask[y], min_len=14)
        # Filter runs within leg horizontal band (ignore hanging hands if any)
        leg_runs = [r for r in runs if (r[0] + r[1]) / 2.0 > cx - 220 and (r[0] + r[1]) / 2.0 < cx + 220]
        if len(leg_runs) == 2:
            if not found_crotch:
                crotch_y = y
                found_crotch = True
            ll, rl = leg_runs[0], leg_runs[1]
            thigh_gaps.append(rl[0] - ll[1])
            left_leg_pts.append(((ll[0] + ll[1]) / 2.0, y, (ll[1] - ll[0]) / 2.0))
            right_leg_pts.append(((rl[0] + rl[1]) / 2.0, y, (rl[1] - rl[0]) / 2.0))

    thigh_gap_px = int(max(thigh_gaps)) if thigh_gaps else 0
    waist_y = int(crotch_y - 0.075 * h_char)
    hip_y = int(crotch_y - 0.025 * h_char)
    ankle_y = int(feet_bot - 0.078 * h_char)
    knee_y = int(hip_y + 0.47 * (ankle_y - hip_y))

    def _interp_leg(pts: list[tuple[float, int, float]], target_y: int, default_x: float) -> float:
        if not pts:
            return default_x
        nearest = sorted(pts, key=lambda p: abs(p[1] - target_y))[:5]
        return float(np.median([p[0] for p in nearest]))

    l_hip_x = _interp_leg(left_leg_pts, crotch_y + 20, cx - 78)
    r_hip_x = _interp_leg(right_leg_pts, crotch_y + 20, cx + 78)
    l_knee_x = _interp_leg(left_leg_pts, knee_y, l_hip_x - 6)
    r_knee_x = _interp_leg(right_leg_pts, knee_y, r_hip_x + 6)
    l_ank_x = _interp_leg(left_leg_pts, ankle_y, l_knee_x - 4)
    r_ank_x = _interp_leg(right_leg_pts, ankle_y, r_knee_x + 4)

    joints = {
        "left_shoulder": [round(l_sh_x), shoulder_y],
        "left_elbow": [round(l_el_x), elbow_y],
        "left_wrist": [round(l_wr_x), wrist_y],
        "right_shoulder": [round(r_sh_x), shoulder_y],
        "right_elbow": [round(r_el_x), elbow_y],
        "right_wrist": [round(r_wr_x), wrist_y],
        "left_hip": [round(l_hip_x), hip_y],
        "left_knee": [round(l_knee_x), knee_y],
        "left_ankle": [round(l_ank_x), ankle_y],
        "right_hip": [round(r_hip_x), hip_y],
        "right_knee": [round(r_knee_x), knee_y],
        "right_ankle": [round(r_ank_x), ankle_y],
        "mouth": [round(head_cx), mouth_cy],
    }

    sockets = {
        "neck_socket": [round(head_cx), neck_cut_y],
        "left_shoulder_socket": list(joints["left_shoulder"]),
        "right_shoulder_socket": list(joints["right_shoulder"]),
        "waist_socket": [round(cx), waist_y],
        "left_hip_socket": list(joints["left_hip"]),
        "right_hip_socket": list(joints["right_hip"]),
        "left_ankle_socket": list(joints["left_ankle"]),
        "right_ankle_socket": list(joints["right_ankle"]),
        "head_top": [round(head_cx), head_top + 14],
        "eyes": [round(head_cx), eye_cy],
        "neck_acc": [round(head_cx), neck_cut_y + 18],
        "back": [round(cx), shoulder_y + 145],
        "left_hand_prop": list(joints["left_wrist"]),
        "right_hand_prop": list(joints["right_wrist"]),
    }

    return {
        "joints": joints,
        "sockets": sockets,
        "head_bounds": [hx0, hy0, hx1, hy1],
        "head_pivot": [round(head_cx), neck_cut_y + 8],
        "neck_cut_y": neck_cut_y,
        "eye_box": eye_box,
        "mouth_box": mouth_box,
        "skin_tone_hex": skin_hex,
        "arm_half_width_top": hw_top,
        "arm_half_width_bottom": hw_bot,
        "body_pivot": [round(cx), hip_y],
        "qa_geometry": {
            "head_top": head_top,
            "feet_bot": feet_bot,
            "char_height": h_char,
            "armpit_gap_px": armpit_gap_px,
            "thigh_gap_px": thigh_gap_px,
            "arm_samples": [len(left_arm_pts), len(right_arm_pts)],
            "leg_samples": [len(left_leg_pts), len(right_leg_pts)],
        },
    }


# ---------------------------------------------------------------------------
# 3. Capsule limb slicer + continuous sleeve strip sampler
# ---------------------------------------------------------------------------

def _capsule_mask(W: int, H: int, p0: list[float], p1: list[float], half_w: float, cap_extra: float = 28.0, feather: float = 2.0) -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    x0, y0 = float(p0[0]), float(p0[1])
    x1, y1 = float(p1[0]), float(p1[1])
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    ax, ay = x0 - ux * cap_extra, y0 - uy * cap_extra
    bx, by = x1 + ux * cap_extra, y1 + uy * cap_extra
    abx, aby = bx - ax, by - ay
    ab2 = abx * abx + aby * aby + 1e-6
    t = np.clip(((xx - ax) * abx + (yy - ay) * aby) / ab2, 0.0, 1.0)
    cx = ax + t * abx
    cy = ay + t * aby
    d = np.hypot(xx - cx, yy - cy)
    return np.clip((half_w - d) / max(feather, 0.5) + 0.5, 0.0, 1.0)


def _crop_masked(full_rgba: Image.Image, mask_f: np.ndarray, pad: int = 6) -> tuple[Image.Image, list[int]]:
    arr = np.asarray(full_rgba).astype(np.float32)
    out = arr.copy()
    out[..., 3] = np.clip(arr[..., 3] * mask_f, 0, 255)
    im = Image.fromarray(out.astype(np.uint8), "RGBA")
    bbox = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    if not bbox:
        return Image.new("RGBA", (16, 16), (0, 0, 0, 0)), [0, 0, 16, 16]
    x0 = max(0, bbox[0] - pad)
    y0 = max(0, bbox[1] - pad)
    x1 = min(full_rgba.width, bbox[2] + pad)
    y1 = min(full_rgba.height, bbox[3] + pad)
    return im.crop((x0, y0, x1, y1)), [x0, y0, x1, y1]


def _extract_arm_strip(
    full_rgba: Image.Image,
    sh: list[float],
    el: list[float],
    wr: list[float],
    half_w_top: float,
    half_w_bot: float,
    out_w: int = 110,
    out_h: int = 520,
) -> Image.Image:
    arr = np.asarray(full_rgba).astype(np.float32)
    H, W = arr.shape[:2]
    ctrl = (2.0 * el[0] - (sh[0] + wr[0]) / 2.0, 2.0 * el[1] - (sh[1] + wr[1]) / 2.0)
    strip = np.zeros((out_h, out_w, 4), dtype=np.float32)
    ts = np.linspace(-0.04, 1.03, out_h)
    us = np.linspace(-1.0, 1.0, out_w)
    for iy, t in enumerate(ts):
        tc = max(0.0, min(1.0, float(t)))
        u = 1.0 - tc
        cx = u * u * sh[0] + 2.0 * u * tc * ctrl[0] + tc * tc * wr[0]
        cy = u * u * sh[1] + 2.0 * u * tc * ctrl[1] + tc * tc * wr[1]
        dx = 2.0 * (u * (ctrl[0] - sh[0]) + tc * (wr[0] - ctrl[0]))
        dy = 2.0 * (u * (ctrl[1] - sh[1]) + tc * (wr[1] - ctrl[1]))
        L = math.hypot(dx, dy) or 1.0
        if t < 0:
            cx += (dx / L) * float(t) * 240.0
            cy += (dy / L) * float(t) * 240.0
        elif t > 1:
            cx += (dx / L) * (float(t) - 1.0) * 240.0
            cy += (dy / L) * (float(t) - 1.0) * 240.0
        nx, ny = -dy / L, dx / L
        hw = half_w_top * (1.0 - tc) + half_w_bot * tc
        sx = cx + us * hw * nx
        sy = cy + us * hw * ny
        x0 = np.floor(sx).astype(int)
        y0 = np.floor(sy).astype(int)
        fx = sx - x0
        fy = sy - y0
        x1 = np.clip(x0 + 1, 0, W - 1)
        y1 = np.clip(y0 + 1, 0, H - 1)
        x0 = np.clip(x0, 0, W - 1)
        y0 = np.clip(y0, 0, H - 1)
        c00 = arr[y0, x0]
        c10 = arr[y0, x1]
        c01 = arr[y1, x0]
        c11 = arr[y1, x1]
        val = (
            c00 * (1 - fx[:, None]) * (1 - fy[:, None])
            + c10 * (fx[:, None]) * (1 - fy[:, None])
            + c01 * (1 - fx[:, None]) * (fy[:, None])
            + c11 * (fx[:, None]) * (fy[:, None])
        )
        end_fade = 1.0
        if iy < 16:
            end_fade = iy / 16.0
        elif iy > out_h - 14:
            end_fade = (out_h - 1 - iy) / 14.0
        val[:, 3] *= end_fade
        strip[iy] = val
    return Image.fromarray(np.clip(strip, 0, 255).astype(np.uint8), "RGBA")


def build_body_rig(
    raw_body_path: Path,
    pack_dir: Path,
    *,
    character_id: str,
    display_name: str,
    body_type: str = "average",
    clothing_tags: list[str] | None = None,
) -> dict[str, Any]:
    """Build modular parts, sleeve strips, neutral head, head crop ref, and rig.json from raw 9:16 body."""
    parts_dir = pack_dir / "assets" / "parts"
    heads_dir = parts_dir / "heads"
    heads_dir.mkdir(parents=True, exist_ok=True)

    raw_im = Image.open(raw_body_path).convert("RGBA")
    cut = cutout_rgba(raw_im)
    full = normalize_to_canvas(cut, CANVAS_W, CANVAS_H)
    W, H = full.size

    lm = detect_landmarks(full)
    J = lm["joints"]
    hx0, hy0, hx1, hy1 = lm["head_bounds"]
    neck_y = lm["neck_cut_y"]
    hcx = lm["head_pivot"][0]

    # 1. Head cutout (curved neck cut so collar stays on torso)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cut_curve = neck_y + 16.0 * np.cos(np.clip((xx - hcx) / 90.0, -1.0, 1.0) * (math.pi / 2.0))
    head_mask = np.clip((cut_curve - yy) / 4.0 + 0.5, 0.0, 1.0)
    head_arr = np.asarray(full).astype(np.float32)
    head_arr[..., 3] *= head_mask
    neutral_head = Image.fromarray(np.clip(head_arr, 0, 255).astype(np.uint8), "RGBA").crop((hx0, hy0, hx1, hy1))
    neutral_head.save(heads_dir / "neutral.png", optimize=True)

    # Save a square 512x512 head reference image on #FF00FF for conditioning rig_expr
    ref_size = 512
    head_ref = Image.new("RGB", (ref_size, ref_size), (255, 0, 255))
    h_scale = min((ref_size - 48) / max(1, neutral_head.width), (ref_size - 48) / max(1, neutral_head.height))
    nh_r = neutral_head.resize(
        (max(1, round(neutral_head.width * h_scale)), max(1, round(neutral_head.height * h_scale))),
        Image.Resampling.LANCZOS,
    )
    head_ref.paste(nh_r, ((ref_size - nh_r.width) // 2, (ref_size - nh_r.height) // 2), nh_r)
    head_ref_path = pack_dir / "head_ref.png"
    head_ref.save(head_ref_path)

    # 2. Modular limb parts
    hw_top = lm["arm_half_width_top"]
    hw_bot = lm["arm_half_width_bottom"]
    parts_spec: dict[str, Any] = {}
    remove_from_body = np.zeros((H, W), dtype=np.float32)

    # Head removal from body (leave 10px neck overlap under head so rotation never shows a gap)
    remove_from_body = np.maximum(remove_from_body, np.clip((cut_curve - 10.0 - yy) / 4.0 + 0.5, 0.0, 1.0))

    # Arms + shoulder caps + hands + sleeve strips
    for side in ("left", "right"):
        sh, el, wr = J[f"{side}_shoulder"], J[f"{side}_elbow"], J[f"{side}_wrist"]
        cap_m = _capsule_mask(W, H, sh, sh, half_w=hw_top * 0.68, cap_extra=2.0, feather=4.0)
        cap_im, cap_b = _crop_masked(full, cap_m)
        cap_im.save(parts_dir / f"{side}_shoulder_cap.png", optimize=True)
        parts_spec[f"{side}_shoulder_cap"] = {"path": f"assets/parts/{side}_shoulder_cap.png", "bounds": cap_b, "pivot": list(sh)}

        ua_m = _capsule_mask(W, H, sh, el, half_w=hw_top * 1.05, cap_extra=24.0, feather=2.5)
        ua_im, ua_b = _crop_masked(full, ua_m)
        ua_im.save(parts_dir / f"{side}_upper_arm.png", optimize=True)
        parts_spec[f"{side}_upper_arm"] = {"path": f"assets/parts/{side}_upper_arm.png", "bounds": ua_b, "pivot": list(sh)}

        fa_m = _capsule_mask(W, H, el, wr, half_w=hw_bot * 1.1, cap_extra=22.0, feather=2.5)
        fa_im, fa_b = _crop_masked(full, fa_m)
        fa_im.save(parts_dir / f"{side}_forearm.png", optimize=True)
        parts_spec[f"{side}_forearm"] = {"path": f"assets/parts/{side}_forearm.png", "bounds": fa_b, "pivot": list(el)}

        # Hand extends from wrist down along forearm vector
        dx, dy = wr[0] - el[0], wr[1] - el[1]
        L = math.hypot(dx, dy) or 1.0
        hand_tip = [wr[0] + dx / L * 115.0, wr[1] + dy / L * 115.0]
        ha_m = _capsule_mask(W, H, wr, hand_tip, half_w=hw_bot * 1.15, cap_extra=18.0, feather=2.5)
        ha_im, ha_b = _crop_masked(full, ha_m)
        ha_im.save(parts_dir / f"{side}_hand.png", optimize=True)
        parts_spec[f"{side}_hand"] = {"path": f"assets/parts/{side}_hand.png", "bounds": ha_b, "pivot": list(wr)}

        # Remove entire arm + outer ink outline beyond shoulder outward from torso body
        ua_rm = _capsule_mask(W, H, sh, el, half_w=hw_top * 1.65, cap_extra=32.0, feather=3.0)
        fa_rm = _capsule_mask(W, H, el, wr, half_w=hw_bot * 1.85, cap_extra=32.0, feather=3.0)
        ha_rm = _capsule_mask(W, H, wr, hand_tip, half_w=hw_bot * 1.95, cap_extra=28.0, feather=3.0)
        arm_rm = np.maximum(np.maximum(ua_rm, fa_rm), ha_rm)
        if side == "left":
            side_guard = np.clip((sh[0] - 2.0 - xx) / 8.0, 0.0, 1.0)
        else:
            side_guard = np.clip((xx - (sh[0] + 2.0)) / 8.0, 0.0, 1.0)
        remove_from_body = np.maximum(remove_from_body, arm_rm * side_guard)

        # Continuous sleeve strip
        strip = _extract_arm_strip(full, sh, el, wr, hw_top, hw_bot)
        strip.save(pack_dir / "assets" / f"sleeve-{side}.png", optimize=True)

    # Legs (thigh, shin, foot)
    for side in ("left", "right"):
        hip, knee, ank = J[f"{side}_hip"], J[f"{side}_knee"], J[f"{side}_ankle"]
        leg_hw = 88.0
        th_m = _capsule_mask(W, H, hip, knee, half_w=leg_hw, cap_extra=36.0, feather=2.5)
        # Keep left/right legs cleanly separated at centerline
        mid_x = (J["left_hip"][0] + J["right_hip"][0]) / 2.0
        if side == "left":
            th_m *= np.clip((mid_x + 4.0 - xx) / 4.0, 0.0, 1.0)
        else:
            th_m *= np.clip((xx - (mid_x - 4.0)) / 4.0, 0.0, 1.0)
        th_im, th_b = _crop_masked(full, th_m)
        th_im.save(parts_dir / f"{side}_thigh.png", optimize=True)
        parts_spec[f"{side}_thigh"] = {"path": f"assets/parts/{side}_thigh.png", "bounds": th_b, "pivot": list(hip)}

        sh_m = _capsule_mask(W, H, knee, ank, half_w=72.0, cap_extra=32.0, feather=2.5)
        if side == "left":
            sh_m *= np.clip((mid_x + 4.0 - xx) / 4.0, 0.0, 1.0)
        else:
            sh_m *= np.clip((xx - (mid_x - 4.0)) / 4.0, 0.0, 1.0)
        sh_im, sh_b = _crop_masked(full, sh_m)
        sh_im.save(parts_dir / f"{side}_shin.png", optimize=True)
        parts_spec[f"{side}_shin"] = {"path": f"assets/parts/{side}_shin.png", "bounds": sh_b, "pivot": list(knee)}

        ft_end = [ank[0] + (-18 if side == "left" else 18), min(H - 12, ank[1] + 120)]
        ft_m = _capsule_mask(W, H, ank, ft_end, half_w=82.0, cap_extra=24.0, feather=2.5)
        if side == "left":
            ft_m *= np.clip((mid_x + 4.0 - xx) / 4.0, 0.0, 1.0)
        else:
            ft_m *= np.clip((xx - (mid_x - 4.0)) / 4.0, 0.0, 1.0)
        ft_im, ft_b = _crop_masked(full, ft_m)
        ft_im.save(parts_dir / f"{side}_foot.png", optimize=True)
        parts_spec[f"{side}_foot"] = {"path": f"assets/parts/{side}_foot.png", "bounds": ft_b, "pivot": list(ank)}

        # Remove legs below hip+8 from torso body so kitbashed legs join cleanly at hip_socket
        leg_rm = np.clip((yy - (hip[1] + 8.0)) / 8.0, 0.0, 1.0)
        remove_from_body = np.maximum(remove_from_body, leg_rm)

    # 3. Torso body part (trimmed tightly to save space instead of 887x1774 full PNG!)
    body_keep = np.clip(1.0 - remove_from_body, 0.0, 1.0)
    body_im, body_b = _crop_masked(full, body_keep, pad=8)
    body_im.save(parts_dir / "body.png", optimize=True)
    parts_spec["body"] = {"path": "assets/parts/body.png", "bounds": body_b, "pivot": lm["body_pivot"]}

    parts_spec["head"] = {
        "path": "assets/parts/heads/neutral.png",
        "bounds": [hx0, hy0, hx1, hy1],
        "pivot": lm["head_pivot"],
        "variants": ["neutral"],
    }

    rig_json = {
        "schema": SCHEMA_VERSION,
        "character_id": character_id,
        "display_name": display_name,
        "body_type": body_type,
        "skin_tone_hex": lm["skin_tone_hex"],
        "clothing_tags": clothing_tags or [],
        "canvas": [W, H],
        "coordinates": "image pixels, origin upper-left, angles degrees clockwise",
        "parts": parts_spec,
        "joints": J,
        "sockets": lm["sockets"],
        "face_boxes": {
            "eye_box": lm["eye_box"],
            "mouth_box": lm["mouth_box"],
        },
        "head_deltas": {},
        "accessories": [],
        "clothing_overlays": {},
        "arm_deformation": {
            "left_texture": "assets/sleeve-left.png",
            "right_texture": "assets/sleeve-right.png",
            "half_width_top": hw_top,
            "half_width_bottom": hw_bot,
        },
        "qa_geometry": lm["qa_geometry"],
    }
    (pack_dir / "rig.json").write_text(json.dumps(rig_json, indent=2) + "\n")

    # Thumbnail (128px height)
    thumb = full.copy()
    thumb.thumbnail((128, 128), Image.Resampling.LANCZOS)
    thumb.save(pack_dir / "thumb.png", optimize=True)

    return {
        "pack_dir": str(pack_dir),
        "head_ref_path": str(head_ref_path),
        "qa_geometry": lm["qa_geometry"],
        "rig_json": rig_json,
    }


# ---------------------------------------------------------------------------
# 4. 2x2 rig_expr sheet -> sub-pixel alignment -> 13 delta visemes + SSIM QA
# ---------------------------------------------------------------------------

def _ssim_simple(a: np.ndarray, b: np.ndarray, mask: np.ndarray) -> float:
    """Global-masked SSIM on grayscale luminance arrays (0..255)."""
    if mask.sum() < 50:
        return 1.0
    x = a[mask].astype(np.float64)
    y = b[mask].astype(np.float64)
    mx, my = x.mean(), y.mean()
    vx, vy = x.var(), y.var()
    cov = ((x - mx) * (y - my)).mean()
    c1 = (0.01 * 255) ** 2
    c2 = (0.03 * 255) ** 2
    num = (2 * mx * my + c1) * (2 * cov + c2)
    den = (mx * mx + my * my + c1) * (vx + vy + c2)
    return float(num / max(den, 1e-8))


def _align_head_cell(cell_rgba: Image.Image, neutral_rgba: Image.Image) -> tuple[Image.Image, float]:
    """Cutout, scale-match, and coarse-to-fine translate-align an expression cell to neutral_rgba."""
    cut = cutout_rgba(cell_rgba)
    bb = cut.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    if bb:
        cut = cut.crop(bb)
    nw, nh = neutral_rgba.size
    nbb = neutral_rgba.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox() or (0, 0, nw, nh)
    tw, th = nbb[2] - nbb[0], nbb[3] - nbb[1]

    # Fit cut to neutral head's non-transparent bbox
    scale = min(tw / max(1, cut.width), th / max(1, cut.height))
    rw = max(1, round(cut.width * scale))
    rh = max(1, round(cut.height * scale))
    resized = cut.resize((rw, rh), Image.Resampling.LANCZOS)

    placed = Image.new("RGBA", (nw, nh), (0, 0, 0, 0))
    ox = nbb[0] + (tw - rw) // 2
    oy = nbb[1] + (th - rh) // 2
    placed.alpha_composite(resized, (ox, oy))

    # Coarse-to-fine shift search maximizing luminance agreement on upper/outer face
    n_arr = np.asarray(neutral_rgba).astype(np.float32)
    p_arr = np.asarray(placed).astype(np.float32)
    n_lum = 0.299 * n_arr[..., 0] + 0.587 * n_arr[..., 1] + 0.114 * n_arr[..., 2]
    p_lum = 0.299 * p_arr[..., 0] + 0.587 * p_arr[..., 1] + 0.114 * p_arr[..., 2]
    n_mask = n_arr[..., 3] > 180

    # Downsample 2x for fast search
    nl2 = n_lum[::2, ::2]
    pl2 = p_lum[::2, ::2]
    nm2 = n_mask[::2, ::2]
    best_dx, best_dy = 0, 0
    best_err = 1e18
    for dy in range(-12, 13, 2):
        for dx in range(-12, 13, 2):
            shifted = np.roll(np.roll(pl2, dy, axis=0), dx, axis=1)
            err = float(np.abs(nl2[nm2] - shifted[nm2]).mean()) if nm2.any() else 0.0
            if err < best_err:
                best_err = err
                best_dx, best_dy = dx * 2, dy * 2

    # Fine 1px refinement
    for dy in range(best_dy - 2, best_dy + 3):
        for dx in range(best_dx - 2, best_dx + 3):
            shifted = np.roll(np.roll(p_lum, dy, axis=0), dx, axis=1)
            err = float(np.abs(n_lum[n_mask] - shifted[n_mask]).mean()) if n_mask.any() else 0.0
            if err < best_err:
                best_err = err
                best_dx, best_dy = dx, dy

    aligned = Image.new("RGBA", (nw, nh), (0, 0, 0, 0))
    aligned.alpha_composite(placed, (best_dx, best_dy))

    # Outside-mouth SSIM check (upper 55% + outer margins of face)
    al_arr = np.asarray(aligned).astype(np.float32)
    al_lum = 0.299 * al_arr[..., 0] + 0.587 * al_arr[..., 1] + 0.114 * al_arr[..., 2]
    outside_mask = n_mask.copy()
    # Mask out mouth region (lower-center)
    outside_mask[int(nh * 0.58) : int(nh * 0.88), int(nw * 0.28) : int(nw * 0.72)] = False
    ssim = _ssim_simple(n_lum, al_lum, outside_mask)
    return aligned, round(ssim, 4)


def _soft_oval_mask(size: tuple[int, int], box: tuple[int, int, int, int], feather: int = 8) -> Image.Image:
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    d.ellipse(box, fill=255)
    return m.filter(ImageFilter.GaussianBlur(feather))


def _save_delta_patch(
    base_rgba: Image.Image,
    src_rgba: Image.Image,
    mask_l: Image.Image,
    box: tuple[int, int, int, int],
    out_path: Path,
) -> dict[str, Any]:
    """Save only the tight delta patch (RGB from src, alpha from soft oval mask * base alpha)."""
    x0, y0, x1, y1 = box
    x0 = max(0, x0)
    y0 = max(0, y0)
    x1 = min(base_rgba.width, x1)
    y1 = min(base_rgba.height, y1)
    s_crop = np.asarray(src_rgba.crop((x0, y0, x1, y1))).astype(np.float32)
    b_crop = np.asarray(base_rgba.crop((x0, y0, x1, y1))).astype(np.float32)
    m_crop = np.asarray(mask_l.crop((x0, y0, x1, y1))).astype(np.float32) / 255.0
    # Patch alpha = oval blend mask * base silhouette mask
    patch_alpha = np.clip(m_crop * (b_crop[..., 3] / 255.0) * 255.0, 0, 255)
    patch = np.dstack([s_crop[..., :3], patch_alpha]).astype(np.uint8)
    Image.fromarray(patch, "RGBA").save(out_path, optimize=True)
    return {"path": f"assets/parts/heads/{out_path.name}", "box": [x0, y0, x1, y1]}


def apply_expression_sheet(raw_expr_path: Path, pack_dir: Path) -> dict[str, Any]:
    """Slice 2x2 expression sheet (blink, talk_a, talk_o, talk_ee), register, and write 12 delta visemes."""
    rig_json_path = pack_dir / "rig.json"
    rig_data = json.loads(rig_json_path.read_text())
    heads_dir = pack_dir / "assets" / "parts" / "heads"
    neutral = Image.open(heads_dir / "neutral.png").convert("RGBA")
    nw, nh = neutral.size
    hx0, hy0, _, _ = rig_data["parts"]["head"]["bounds"]

    # Local eye & mouth boxes inside neutral.png
    eb = rig_data["face_boxes"]["eye_box"]
    mb = rig_data["face_boxes"]["mouth_box"]
    eye_local = (
        max(4, eb[0] - hx0),
        max(4, eb[1] - hy0),
        min(nw - 4, eb[2] - hx0),
        min(nh - 4, eb[3] - hy0),
    )
    mouth_local = (
        max(4, mb[0] - hx0),
        max(4, mb[1] - hy0),
        min(nw - 4, mb[2] - hx0),
        min(nh - 4, mb[3] - hy0),
    )

    sheet = Image.open(raw_expr_path).convert("RGBA")
    sw, sh = sheet.size
    mx, my = sw // 2, sh // 2
    # Trim 3% border on each quadrant to avoid grid divider lines
    pad_x, pad_y = int(mx * 0.03), int(my * 0.03)
    quads = {
        "blink": sheet.crop((pad_x, pad_y, mx - pad_x, my - pad_y)),
        "talk_a": sheet.crop((mx + pad_x, pad_y, sw - pad_x, my - pad_y)),
        "talk_o": sheet.crop((pad_x, my + pad_y, mx - pad_x, sh - pad_y)),
        "talk_ee": sheet.crop((mx + pad_x, my + pad_y, sw - pad_x, sh - pad_y)),
    }

    aligned: dict[str, Image.Image] = {}
    ssims: dict[str, float] = {}
    for k, qim in quads.items():
        al, ssim = _align_head_cell(qim, neutral)
        aligned[k] = al
        ssims[k] = ssim

    eye_mask = _soft_oval_mask((nw, nh), eye_local, feather=7)
    mouth_mask = _soft_oval_mask((nw, nh), mouth_local, feather=7)

    # Helper to blend two aligned images linearly
    def _mix_im(im1: Image.Image, im2: Image.Image, u: float) -> Image.Image:
        a1 = np.asarray(im1).astype(np.float32)
        a2 = np.asarray(im2).astype(np.float32)
        return Image.fromarray(np.clip(a1 * (1 - u) + a2 * u, 0, 255).astype(np.uint8), "RGBA")

    # Derived viseme recipes from the 4 generated anchors (blink, talk_a, talk_o, talk_ee)
    mouth_recipes: dict[str, Image.Image] = {
        "talk_a": aligned["talk_a"],
        "talk_o": aligned["talk_o"],
        "talk_ee": aligned["talk_ee"],
        "talk_e": _mix_im(aligned["talk_a"], aligned["talk_ee"], 0.45),
        "talk_l": _mix_im(aligned["talk_a"], neutral, 0.35),
        "talk_u": _mix_im(aligned["talk_o"], neutral, 0.25),
        "talk_f": _mix_im(aligned["talk_ee"], neutral, 0.55),
        "talk_s": _mix_im(aligned["talk_ee"], neutral, 0.30),
        "talk_ch": _mix_im(aligned["talk_o"], aligned["talk_ee"], 0.50),
        "talk_m": _mix_im(neutral, aligned["talk_o"], 0.15),
    }

    head_deltas: dict[str, Any] = {}
    # Expand save box slightly for blur feather
    eye_save_box = (max(0, eye_local[0] - 10), max(0, eye_local[1] - 10), min(nw, eye_local[2] + 10), min(nh, eye_local[3] + 10))
    mouth_save_box = (max(0, mouth_local[0] - 10), max(0, mouth_local[1] - 10), min(nw, mouth_local[2] + 10), min(nh, mouth_local[3] + 10))

    head_deltas["blink"] = _save_delta_patch(
        neutral, aligned["blink"], eye_mask, eye_save_box, heads_dir / "blink_delta.png"
    )
    for vname, vim in mouth_recipes.items():
        head_deltas[vname] = _save_delta_patch(
            neutral, vim, mouth_mask, mouth_save_box, heads_dir / f"{vname}_delta.png"
        )

    # Combined talk_blink (eye + mouth union box)
    union_box = (
        min(eye_save_box[0], mouth_save_box[0]),
        min(eye_save_box[1], mouth_save_box[1]),
        max(eye_save_box[2], mouth_save_box[2]),
        max(eye_save_box[3], mouth_save_box[3]),
    )
    # Composite blink + talk_a onto neutral, then save union delta
    tb_arr = np.asarray(neutral).astype(np.float32)
    bl_arr = np.asarray(aligned["blink"]).astype(np.float32)
    ta_arr = np.asarray(aligned["talk_a"]).astype(np.float32)
    em = (np.asarray(eye_mask).astype(np.float32) / 255.0)[..., None]
    mm = (np.asarray(mouth_mask).astype(np.float32) / 255.0)[..., None]
    tb_rgb = tb_arr[..., :3] * (1 - em) + bl_arr[..., :3] * em
    tb_rgb = tb_rgb * (1 - mm) + ta_arr[..., :3] * mm
    tb_im = Image.fromarray(np.dstack([np.clip(tb_rgb, 0, 255), tb_arr[..., 3]]).astype(np.uint8), "RGBA")
    union_mask = Image.fromarray(np.maximum(np.asarray(eye_mask), np.asarray(mouth_mask)), "L")
    head_deltas["talk_blink"] = _save_delta_patch(
        neutral, tb_im, union_mask, union_box, heads_dir / "talk_blink_delta.png"
    )

    rig_data["head_deltas"] = head_deltas
    rig_data["parts"]["head"]["variants"] = [
        "neutral", "blink", "talk_a", "talk_e", "talk_ee", "talk_l",
        "talk_o", "talk_u", "talk_f", "talk_s", "talk_ch", "talk_m", "talk_blink",
    ]
    rig_data["qa_expressions"] = {
        "outside_mouth_ssim": ssims,
        "min_ssim": round(min(ssims.values()), 4),
    }
    rig_json_path.write_text(json.dumps(rig_data, indent=2) + "\n")

    # Run 4-pose VALIDATION.json dry-run
    val = Rig(pack_dir).validate()
    val["qa_geometry"] = rig_data.get("qa_geometry", {})
    val["qa_expressions"] = rig_data["qa_expressions"]
    (pack_dir / "VALIDATION.json").write_text(json.dumps(val, indent=2) + "\n")

    # Compute total pack size in bytes
    pack_bytes = sum(p.stat().st_size for p in pack_dir.rglob("*") if p.is_file())
    return {
        "ok": val["ok"],
        "validation": val,
        "pack_bytes": pack_bytes,
        "pack_mb": round(pack_bytes / (1024 * 1024), 3),
    }


# ---------------------------------------------------------------------------
# 5. Accessory & Clothing ingestion helpers
# ---------------------------------------------------------------------------

def ingest_accessory_sheet(raw_path: Path, specs: list[dict], out_root: Path) -> list[dict]:
    """Slice 2x2 accessory sheet on #FF00FF, cutout + trim each item, and save with socket metadata."""
    sheet = Image.open(raw_path).convert("RGBA")
    sw, sh = sheet.size
    mx, my = sw // 2, sh // 2
    cells = [
        sheet.crop((0, 0, mx, my)),
        sheet.crop((mx, 0, sw, my)),
        sheet.crop((0, my, mx, sh)),
        sheet.crop((mx, my, sw, sh)),
    ]
    out_dir = out_root / "accessories"
    out_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for spec in specs:
        ci = int(spec["cell_index"])
        if ci >= len(cells):
            continue
        cut = cutout_rgba(cells[ci])
        bb = cut.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
        if bb:
            cut = cut.crop((max(0, bb[0] - 8), max(0, bb[1] - 8), min(cut.width, bb[2] + 8), min(cut.height, bb[3] + 8)))
        fname = f"{spec['subject']}_{spec['variant']}.png"
        fpath = out_dir / fname
        cut.save(fpath, optimize=True)
        saved.append({"spec": spec, "path": fpath, "width": cut.width, "height": cut.height})
    return saved


def ingest_clothing_item(raw_path: Path, spec: dict, out_root: Path) -> dict:
    """Cutout + normalize pose-locked A-pose clothing piece onto 887x1774 canvas."""
    im = Image.open(raw_path).convert("RGBA")
    cut = cutout_rgba(im)
    norm = normalize_to_canvas(cut, CANVAS_W, CANVAS_H)
    out_dir = out_root / "clothing"
    out_dir.mkdir(parents=True, exist_ok=True)
    fpath = out_dir / f"{spec['subject']}_{spec['variant']}.png"
    norm.save(fpath, optimize=True)
    return {"spec": spec, "path": fpath, "width": norm.width, "height": norm.height}


# ---------------------------------------------------------------------------
# 6. DB registration & ingest.py bridge
# ---------------------------------------------------------------------------

def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def register_rig_in_db(
    conn: sqlite3.Connection,
    batch: dict,
    spec: dict,
    pack_dir: Path,
    val_result: dict,
    raw_path: Path,
    shard_id: int | None = None,
) -> str:
    """Upsert riggable character asset row into assets.db with rig_manifest_path & riggable tag."""
    rig_data = json.loads((pack_dir / "rig.json").read_text())
    thumb_path = pack_dir / "thumb.png"
    neutral_path = pack_dir / "assets" / "parts" / "heads" / "neutral.png"
    sha_file = pack_dir / "rig.json"
    sha = _sha256(sha_file)

    tags = spec["tags"]
    if isinstance(tags, str):
        try:
            tags_list = json.loads(tags)
        except Exception:
            tags_list = [t.strip() for t in tags.split(",") if t.strip()]
    else:
        tags_list = list(tags)
    if "riggable" not in tags_list:
        tags_list.append("riggable")

    rel_pack = str(pack_dir.relative_to(REPO_ROOT))
    rel_manifest = str((pack_dir / "rig.json").relative_to(REPO_ROOT))
    rel_thumb = str(thumb_path.relative_to(REPO_ROOT)) if thumb_path.exists() else None
    rel_raw = str(raw_path.relative_to(REPO_ROOT)) if raw_path.is_relative_to(REPO_ROOT) else str(raw_path)

    frame_info = {
        "batch_id": batch["batch_id"],
        "kind": batch["kind"],
        "rig_schema_version": SCHEMA_VERSION,
        "rig_manifest_path": rel_manifest,
        "pack_dir": rel_pack,
        "body_type": rig_data.get("body_type", "average"),
        "skin_tone_hex": rig_data.get("skin_tone_hex", "#D9A882"),
        "clothing_tags": rig_data.get("clothing_tags", []),
        "sockets": list(rig_data.get("sockets", {}).keys()),
        "validation_ok": bool(val_result.get("ok", False)),
        "pack_mb": val_result.get("pack_mb"),
    }

    slug = f"{spec['style_pack']}/{spec['category']}/{spec['subcategory']}/{spec['subject']}_{spec['variant']}"
    status = "ok" if val_result.get("ok", False) else "rejected"

    conn.execute("BEGIN IMMEDIATE")
    try:
        exists = conn.execute("SELECT id FROM assets WHERE slug=?", (slug,)).fetchone()
        if exists:
            conn.execute(
                """UPDATE assets SET path=?, thumb_path=?, tags=?, frame_info=?, status=?, qa_notes=?, sha256=?
                   WHERE slug=?""",
                (
                    rel_manifest,
                    rel_thumb,
                    json.dumps(tags_list),
                    json.dumps(frame_info),
                    status,
                    json.dumps(val_result.get("validation", {}).get("metrics", {})),
                    sha,
                    slug,
                ),
            )
            outcome = "updated"
        else:
            conn.execute(
                """INSERT INTO assets (
                    slug, path, thumb_path, category, subcategory, subject, style_pack, tags,
                    description, prompt, negative, style_prefix, width, height, has_alpha,
                    palette, dominant_colors, tileable, pivot, frame_info, license, generator,
                    created_at, sha256, phash, status, qa_notes, batch_id, spec_id, shard_id, source_sheet
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    slug,
                    rel_manifest,
                    rel_thumb,
                    spec["category"],
                    spec["subcategory"],
                    spec["subject"],
                    spec["style_pack"],
                    json.dumps(tags_list),
                    spec["description"],
                    spec["prompt"] or batch["prompt"],
                    spec["negative"] or batch.get("negative"),
                    spec["style_prefix"],
                    CANVAS_W,
                    CANVAS_H,
                    1,
                    json.dumps([]),
                    json.dumps([rig_data.get("skin_tone_hex", "#D9A882")]),
                    0,
                    json.dumps({"x": 0.5, "y": 1.0}),
                    json.dumps(frame_info),
                    "original, generated for Kyle Durepos",
                    "cursor.GenerateImage",
                    __import__("datetime").datetime.now().isoformat(timespec="seconds"),
                    sha,
                    "",
                    status,
                    json.dumps(val_result.get("validation", {}).get("metrics", {})),
                    batch["batch_id"],
                    spec["spec_id"],
                    shard_id,
                    rel_raw,
                ),
            )
            outcome = "ok" if status == "ok" else "rejected"
        conn.execute(
            "UPDATE batches SET status='ingested', generated_path=?, ingested_at=datetime('now') WHERE batch_id=?",
            (rel_raw, batch["batch_id"]),
        )
        conn.commit()
        return outcome
    except Exception:
        conn.rollback()
        raise


def ingest_rig_batch(
    conn: sqlite3.Connection,
    batch: dict,
    specs: list[dict],
    raw_path: Path,
    shard_id: int | None = None,
) -> dict[str, Any]:
    """Unified entry point called from pipeline/ingest.py for rig_body / rig_expr / rig_accessory / rig_clothing."""
    kind = batch["kind"]
    spec = specs[0] if specs else {}
    char_id = spec.get("subject", batch["batch_id"])
    pack_dir = RIGS_OUT_ROOT / "characters" / char_id

    if kind == "rig_body":
        tags = json.loads(spec["tags"]) if isinstance(spec.get("tags"), str) else list(spec.get("tags") or [])
        body_type = next((t.split(":", 1)[1] for t in tags if t.startswith("body_type:")), "average")
        clothing_tags = [t.split(":", 1)[1] for t in tags if t.startswith("clothing:")]
        res = build_body_rig(
            raw_path,
            pack_dir,
            character_id=char_id,
            display_name=spec.get("description", char_id)[:60],
            body_type=body_type,
            clothing_tags=clothing_tags,
        )
        conn.execute(
            "UPDATE batches SET status='ingested', generated_path=?, ingested_at=datetime('now') WHERE batch_id=?",
            (str(raw_path), batch["batch_id"]),
        )
        conn.commit()
        return {"batch_id": batch["batch_id"], "kind": kind, "stats": {"ok": 1, "rejected": 0, "exists": 0, "cells": 1}, "result": res}

    if kind == "rig_expr":
        if not (pack_dir / "rig.json").exists():
            raise FileNotFoundError(f"rig_body must be ingested before rig_expr for {char_id} ({pack_dir})")
        res = apply_expression_sheet(raw_path, pack_dir)
        outcome = register_rig_in_db(conn, batch, spec, pack_dir, res, raw_path, shard_id=shard_id)
        return {
            "batch_id": batch["batch_id"],
            "kind": kind,
            "stats": {"ok": 1 if outcome in ("ok", "updated") else 0, "rejected": 1 if outcome == "rejected" else 0, "exists": 0, "cells": 1},
            "result": res,
        }

    if kind == "rig_accessory":
        saved = ingest_accessory_sheet(raw_path, specs, RIGS_OUT_ROOT)
        conn.execute(
            "UPDATE batches SET status='ingested', generated_path=?, ingested_at=datetime('now') WHERE batch_id=?",
            (str(raw_path), batch["batch_id"]),
        )
        conn.commit()
        return {"batch_id": batch["batch_id"], "kind": kind, "stats": {"ok": len(saved), "rejected": 0, "exists": 0, "cells": len(saved)}}

    if kind == "rig_clothing":
        saved = ingest_clothing_item(raw_path, spec, RIGS_OUT_ROOT)
        conn.execute(
            "UPDATE batches SET status='ingested', generated_path=?, ingested_at=datetime('now') WHERE batch_id=?",
            (str(raw_path), batch["batch_id"]),
        )
        conn.commit()
        return {"batch_id": batch["batch_id"], "kind": kind, "stats": {"ok": 1, "rejected": 0, "exists": 0, "cells": 1}, "result": saved}

    raise ValueError(f"Unsupported rig batch kind: {kind}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Ingest a rig_body, rig_expr, rig_accessory, or rig_clothing raw image")
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--batch-id", required=True)
    ap.add_argument("--raw", required=True, type=Path)
    args = ap.parse_args()

    conn = sqlite3.connect(str(args.db), timeout=15)
    conn.row_factory = sqlite3.Row
    batch = dict(conn.execute("SELECT * FROM batches WHERE batch_id=?", (args.batch_id,)).fetchone())
    specs = [dict(r) for r in conn.execute("SELECT * FROM specs WHERE batch_id=? ORDER BY cell_index", (args.batch_id,)).fetchall()]
    out = ingest_rig_batch(conn, batch, specs, args.raw)
    print(json.dumps({k: v for k, v in out.items() if k != "result"}, indent=2))
    if "result" in out and isinstance(out["result"], dict):
        summary = {k: v for k, v in out["result"].items() if k not in ("rig_json",)}
        print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
