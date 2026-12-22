"""Reusable HD cutout rig, deterministic poses, delta visemes, accessories, and validation.

Modeled on terry-hd-rig-v2 with socket-aware mix-and-match support.
Runtime dependencies: Pillow + NumPy.
Angles are degrees clockwise in a screen-coordinate plane.
Source pixels and joints use the 887x1774 canvas.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageChops, ImageDraw

SHARED_ROOT = Path(__file__).resolve().parent


def clamp(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return max(a, min(b, x))


def smooth(x: float) -> float:
    x = clamp(x)
    return x * x * (3.0 - 2.0 * x)


def window(t: float, a: float, b: float, c: float, d: float) -> float:
    return smooth((t - a) / (b - a)) * (1.0 - smooth((t - c) / (d - c)))


def mix(a: float, b: float, u: float) -> float:
    return a + (b - a) * u


def vrot(p: tuple[float, float], deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return (p[0] * ca - p[1] * sa, p[0] * sa + p[1] * ca)


def angle(p: tuple[float, float], q: tuple[float, float]) -> float:
    return math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))


def dist(p: tuple[float, float], q: tuple[float, float]) -> float:
    return math.hypot(q[0] - p[0], q[1] - p[1])


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = (h or "#D9A882").lstrip("#")
    if len(h) != 6:
        return (217, 168, 130)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def tint_image_to_skin(im: Image.Image, target_rgb: tuple[int, int, int]) -> Image.Image:
    """Recolor an illustrated hand to match target_rgb while preserving dark ink lines and shading."""
    arr = np.asarray(im.convert("RGBA")).astype(np.float32)
    rgb = arr[..., :3]
    alpha = arr[..., 3]
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    # Preserve dark ink outlines (lum < 70), recolor mid/high skin tones
    skin_mask = np.clip((lum - 55.0) / 45.0, 0.0, 1.0) * (alpha > 8)
    # Reference skin luminance ~ 185
    scale = np.clip(lum / 185.0, 0.25, 1.35)[..., None]
    target = np.array(target_rgb, dtype=np.float32)[None, None, :] * scale
    out_rgb = rgb * (1.0 - skin_mask[..., None]) + np.clip(target, 0, 255) * skin_mask[..., None]
    out = np.dstack([out_rgb, alpha]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def affine_triangle(canvas: Image.Image, texture: Image.Image, dst: tuple, src: tuple) -> None:
    """Texture one triangle with an inverse affine map and a small overlap."""
    x0, y0 = dst[0]
    x1, y1 = dst[1]
    x2, y2 = dst[2]
    den = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    if abs(den) < 1e-5:
        return

    def coeff(u0: float, u1: float, u2: float) -> tuple[float, float, float]:
        a = ((u1 - u0) * (y2 - y0) - (u2 - u0) * (y1 - y0)) / den
        b = ((x1 - x0) * (u2 - u0) - (x2 - x0) * (u1 - u0)) / den
        return a, b, u0 - a * x0 - b * y0

    a, b, c = coeff(src[0][0], src[1][0], src[2][0])
    d, e, f = coeff(src[0][1], src[1][1], src[2][1])
    left = math.floor(min(x0, x1, x2)) - 1
    top = math.floor(min(y0, y1, y2)) - 1
    right = math.ceil(max(x0, x1, x2)) + 2
    bottom = math.ceil(max(y0, y1, y2)) + 2
    if right <= left or bottom <= top:
        return
    patch = texture.transform(
        (right - left, bottom - top),
        Image.Transform.AFFINE,
        (a, b, c + a * left + b * top, d, e, f + d * left + e * top),
        resample=Image.Resampling.BICUBIC,
    )
    mask = Image.new("L", patch.size)
    pen = ImageDraw.Draw(mask)
    points = [(round(x - left), round(y - top)) for x, y in dst]
    pen.polygon(points, fill=255)
    pen.line(points + [points[0]], fill=255, width=2)
    patch.putalpha(ImageChops.multiply(patch.getchannel("A"), mask))
    canvas.alpha_composite(patch, (left, top))


def solve(
    a: tuple[float, float],
    rest_elbow: tuple[float, float],
    rest_end: tuple[float, float],
    target: tuple[float, float],
    branch: float,
    projection: float = 1.0,
) -> tuple[tuple[float, float], tuple[float, float]]:
    """Two-bone IK with a fixed bend direction and optional foreshortening."""
    l1 = dist(a, rest_elbow) * projection
    l2 = dist(rest_elbow, rest_end) * projection
    dx = target[0] - a[0]
    dy = target[1] - a[1]
    raw = math.hypot(dx, dy)
    d = clamp(raw, abs(l1 - l2) + 0.01, l1 + l2 - 0.05)
    ux = dx / (raw or 1.0)
    uy = dy / (raw or 1.0)
    end = (a[0] + ux * d, a[1] + uy * d)
    along = (l1 * l1 - l2 * l2 + d * d) / (2.0 * d)
    h = math.sqrt(max(0.0, l1 * l1 - along * along))
    joint = (a[0] + ux * along - branch * uy * h, a[1] + uy * along + branch * ux * h)
    return joint, end


class Rig:
    """Self-contained terry-hd-rig-v2 runtime with delta visemes & socket accessories."""

    def __init__(self, rig_dir: str | Path):
        self.root = Path(rig_dir).resolve()
        self.data: dict[str, Any] = json.loads((self.root / "rig.json").read_text())
        self.specs: dict[str, Any] = self.data["parts"]
        self.joints: dict[str, list[float]] = self.data["joints"]
        self.sockets: dict[str, list[float]] = self.data.get("sockets", {})
        self.w, self.h = self.data["canvas"]
        self.arm_cfg: dict[str, Any] = self.data.get("arm_deformation", {})
        self.head_deltas: dict[str, Any] = self.data.get("head_deltas", {})
        self.accessories: list[dict[str, Any]] = self.data.get("accessories", [])
        self.clothing_overlays: dict[str, Any] = self.data.get("clothing_overlays", {})
        self.skin_tone_hex: str = self.data.get("skin_tone_hex", "#D9A882")
        self._images: dict[str, Image.Image] = {}

    def _resolve_path(self, rel_path: str) -> Path:
        if rel_path.startswith("shared:"):
            return SHARED_ROOT / rel_path[len("shared:") :]
        p = Path(rel_path)
        if p.is_absolute() and p.exists():
            return p
        local = self.root / rel_path
        if local.exists():
            return local
        # Fallback to shared runtime for common props/hands
        stripped = rel_path.removeprefix("assets/")
        shared_candidate = SHARED_ROOT / stripped
        if shared_candidate.exists():
            return shared_candidate
        return local

    def load(self, rel_path: str) -> Image.Image:
        if rel_path not in self._images:
            self._images[rel_path] = Image.open(self._resolve_path(rel_path)).convert("RGBA")
        return self._images[rel_path]

    def load_head(self, variant: str = "neutral") -> Image.Image:
        key = f"__head__{variant}"
        if key in self._images:
            return self._images[key]
        base_path = self.specs["head"]["path"]
        if not variant or variant == "neutral":
            im = self.load(base_path)
            self._images[key] = im
            return im
        # Check delta patch first (compact ~1.2-1.8 MB pack format)
        if variant in self.head_deltas:
            delta_info = self.head_deltas[variant]
            base = self.load(base_path).copy()
            patch = self.load(delta_info["path"])
            bx0, by0 = int(delta_info["box"][0]), int(delta_info["box"][1])
            # Composite patch RGB masked by patch alpha, preserving base head alpha silhouette
            base_arr = np.asarray(base).astype(np.float32)
            p_arr = np.asarray(patch).astype(np.float32)
            ph, pw = p_arr.shape[:2]
            y1 = min(base_arr.shape[0], by0 + ph)
            x1 = min(base_arr.shape[1], bx0 + pw)
            p_sub = p_arr[: y1 - by0, : x1 - bx0]
            m = (p_sub[..., 3:4] / 255.0)
            base_arr[by0:y1, bx0:x1, :3] = (
                base_arr[by0:y1, bx0:x1, :3] * (1.0 - m) + p_sub[..., :3] * m
            )
            im = Image.fromarray(np.clip(base_arr, 0, 255).astype(np.uint8), "RGBA")
            self._images[key] = im
            return im
        # Fallback to full head plate
        full_rel = f"assets/parts/heads/{variant}.png"
        if self._resolve_path(full_rel).exists():
            im = self.load(full_rel)
            self._images[key] = im
            return im
        return self.load(base_path)

    def mesh_texture(self, side: str = "left") -> Image.Image:
        key = f"__mesh_sleeve_{side}__"
        if key not in self._images:
            tex_path = self.arm_cfg.get(f"{side}_texture", "assets/sleeve-master.png")
            im = self.load(tex_path).copy()
            a = im.getchannel("A").point(lambda v: v if v >= 8 else 0)
            im.putalpha(a)
            bb = a.getbbox()
            if bb:
                im = im.crop(bb)
            self._images[key] = im.resize((110, 520), Image.Resampling.LANCZOS)
        return self._images[key]

    def deform_arm(
        self,
        canvas: Image.Image,
        side: str,
        shoulder: tuple[float, float],
        elbow: tuple[float, float],
        wrist: tuple[float, float],
        scale: float,
    ) -> None:
        texture = self.mesh_texture(side)
        hw_top = self.arm_cfg.get("half_width_top", 50)
        hw_bot = self.arm_cfg.get("half_width_bottom", 36)
        control = (
            2.0 * elbow[0] - (shoulder[0] + wrist[0]) / 2.0,
            2.0 * elbow[1] - (shoulder[1] + wrist[1]) / 2.0,
        )

        def point(t: float):
            u = 1.0 - t
            x = u * u * shoulder[0] + 2.0 * u * t * control[0] + t * t * wrist[0]
            y = u * u * shoulder[1] + 2.0 * u * t * control[1] + t * t * wrist[1]
            dx = 2.0 * (u * (control[0] - shoulder[0]) + t * (wrist[0] - control[0]))
            dy = 2.0 * (u * (control[1] - shoulder[1]) + t * (wrist[1] - control[1]))
            length = math.hypot(dx, dy) or 1.0
            half = (hw_top + (hw_bot - hw_top) * t) * scale
            return (
                (x * scale - dy / length * half, y * scale + dx / length * half),
                (x * scale + dy / length * half, y * scale - dx / length * half),
            )

        steps = 12
        for i in range(steps):
            t = i / steps
            u = (i + 1) / steps
            a, b = point(t)
            c, d = point(u)
            y0 = t * (texture.height - 1)
            y1 = u * (texture.height - 1)
            x1 = texture.width - 1
            affine_triangle(canvas, texture, (a, b, c), ((0, y0), (x1, y0), (0, y1)))
            affine_triangle(canvas, texture, (b, d, c), ((x1, y0), (x1, y1), (0, y1)))

    def draw_part(
        self,
        canvas: Image.Image,
        name: str,
        target: tuple[float, float],
        rotation: float = 0.0,
        scale: float = 1.0,
        variant: str | None = None,
    ) -> None:
        spec = self.specs[name]
        if name == "head":
            source = self.load_head(variant or "neutral")
        else:
            source = self.load(spec["path"])
        x0, y0, _, _ = spec["bounds"]
        px = (spec["pivot"][0] - x0) * scale
        py = (spec["pivot"][1] - y0) * scale
        w = max(1, round(source.width * scale))
        h = max(1, round(source.height * scale))
        image = source.resize((w, h), Image.Resampling.LANCZOS)
        if abs(rotation) > 0.01:
            rotated = image.rotate(-rotation, resample=Image.Resampling.BICUBIC, expand=True)
            vx, vy = vrot((px - w / 2.0, py - h / 2.0), rotation)
            px = rotated.width / 2.0 + vx
            py = rotated.height / 2.0 + vy
            image = rotated
        canvas.alpha_composite(image, (round(target[0] * scale - px), round(target[1] * scale - py)))

    def draw_overlay(self, canvas: Image.Image, overlay_key: str, target: tuple[float, float], scale: float) -> None:
        ov = self.clothing_overlays.get(overlay_key)
        if not ov:
            return
        source = self.load(ov["path"])
        x0, y0, _, _ = ov["bounds"]
        px = (ov["pivot"][0] - x0) * scale
        py = (ov["pivot"][1] - y0) * scale
        w = max(1, round(source.width * scale))
        h = max(1, round(source.height * scale))
        image = source.resize((w, h), Image.Resampling.LANCZOS)
        canvas.alpha_composite(image, (round(target[0] * scale - px), round(target[1] * scale - py)))

    def draw_accessory(
        self,
        canvas: Image.Image,
        acc: dict[str, Any],
        anchor: tuple[float, float],
        rotation: float,
        scale: float,
    ) -> None:
        im = self.load(acc["path"])
        acc_scale = float(acc.get("scale", 1.0)) * scale
        w = max(1, round(im.width * acc_scale))
        h = max(1, round(im.height * acc_scale))
        image = im.resize((w, h), Image.Resampling.LANCZOS)
        off_x, off_y = acc.get("offset", [0.0, 0.0])
        tx = anchor[0] + off_x
        ty = anchor[1] + off_y
        if abs(rotation) > 0.01:
            image = image.rotate(-rotation, resample=Image.Resampling.BICUBIC, expand=True)
        canvas.alpha_composite(
            image,
            (round(tx * scale - image.width / 2.0), round(ty * scale - image.height / 2.0)),
        )

    def typing_hand(self, canvas: Image.Image, wrist: tuple[float, float], scale: float, flip: bool = False) -> None:
        key = "__typing_hand__"
        if key not in self._images:
            im = self.load("assets/parts/typing-hand-master.png").copy()
            a = im.getchannel("A").point(lambda v: v if v >= 8 else 0)
            im.putalpha(a)
            bb = a.getbbox()
            if bb:
                im = im.crop(bb)
            if self.skin_tone_hex:
                im = tint_image_to_skin(im, hex_to_rgb(self.skin_tone_hex))
            self._images[key] = im
        im = self._images[key]
        im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if flip else im
        im = im.resize((round(90 * scale), round(125 * scale)), Image.Resampling.LANCZOS)
        canvas.alpha_composite(im, (round((wrist[0] - 45) * scale), round((wrist[1] - 5) * scale)))

    def limb(
        self,
        canvas: Image.Image,
        prefix: str,
        anchor: tuple[float, float],
        mid: tuple[float, float],
        end: tuple[float, float],
        target: tuple[float, float],
        branch: float,
        scale: float,
        typing: bool = False,
        projection: float = 1.0,
        middle_override: tuple[float, float] | None = None,
    ):
        if middle_override is not None:
            middle, tip = middle_override, target
        else:
            middle, tip = solve(anchor, mid, end, target, branch, projection)
        side = prefix.replace("_leg", "")
        da = angle(anchor, middle) - angle(anchor, mid)
        db = angle(middle, tip) - angle(mid, end)
        if "leg" in prefix:
            self.draw_part(canvas, side + "_thigh", anchor, da, scale)
            self.draw_part(canvas, side + "_shin", middle, db, scale)
            self.draw_part(canvas, side + "_foot", tip, 0.0, scale)
        else:
            self.deform_arm(canvas, side, anchor, middle, tip, scale)
            if typing:
                self.typing_hand(canvas, tip, scale, flip=(side == "left"))
            else:
                self.draw_part(canvas, side + "_hand", tip, db * 0.6, scale)
        return None, middle, tip

    def state(self, name: str, t: float) -> dict[str, Any]:
        J = self.joints
        s = math.sin(t * math.tau)
        lw0, rw0 = J["left_wrist"], J["right_wrist"]
        la0, ra0 = J["left_ankle"], J["right_ankle"]
        v: dict[str, Any] = {
            "left_wrist": tuple(lw0),
            "right_wrist": tuple(rw0),
            "left_ankle": tuple(la0),
            "right_ankle": tuple(ra0),
            "head_angle": 1.2 * s,
            "head_variant": "neutral",
            "left_projection": 1.0,
            "right_projection": 1.0,
        }
        if name == "walk":
            v["left_ankle"] = (la0[0] + 24 * s, la0[1] - 14 * max(0.0, s))
            v["right_ankle"] = (ra0[0] - 24 * s, ra0[1] - 14 * max(0.0, -s))
            v["left_wrist"] = (lw0[0] + 18 * s, lw0[1] - 6 * abs(s))
            v["right_wrist"] = (rw0[0] + 18 * s, rw0[1] - 6 * abs(s))
            v["head_angle"] = 1.2 * s
        elif name == "speaking":
            seq = [
                "neutral", "talk_a", "talk_e", "talk_m", "talk_o", "talk_ee",
                "talk_f", "neutral", "talk_u", "talk_l", "talk_s", "talk_a",
            ]
            v["head_variant"] = seq[int(t * len(seq) * 3) % len(seq)]
            v["head_angle"] = 2.0 * math.sin(t * math.tau * 2)
            v["right_wrist"] = (
                rw0[0] + 22 * math.sin(t * math.tau * 2),
                rw0[1] - 28 * max(0.0, math.sin(t * math.tau * 2)),
            )
        elif name == "wave":
            q = window(t, 0.03, 0.28, 0.72, 0.97)
            sh = J["right_shoulder"]
            rest_el = J["right_elbow"]
            rest_wr = J["right_wrist"]
            a = math.radians(mix(angle(sh, rest_el), 38.0, q))
            b = math.radians(mix(angle(rest_el, rest_wr), 252.0, q) + 9.0 * math.sin(t * math.tau * 4) * q)
            l1 = dist(sh, rest_el)
            l2 = dist(rest_el, rest_wr)
            mid = (sh[0] + l1 * math.cos(a), sh[1] + l1 * math.sin(a))
            v["right_elbow_override"] = mid
            v["right_wrist"] = (mid[0] + l2 * math.cos(b), mid[1] + l2 * math.sin(b))
            v["head_angle"] = 1.5 * s
        elif name == "typing":
            left = math.sin(t * math.tau * 4)
            right = math.sin(t * math.tau * 4 + math.pi * 0.7)
            v["left_wrist"] = (355.0 + 9.0 * left, 845.0 + 4.0 * left)
            v["right_wrist"] = (530.0 + 9.0 * right, 845.0 + 4.0 * right)
            v["head_angle"] = 0.6 * s
            v["left_projection"] = v["right_projection"] = 0.88
        elif name == "idle":
            v["head_angle"] = 1.2 * s
            if 0.48 < t < 0.52:
                v["head_variant"] = "blink"
        return v

    def render(
        self,
        name: str,
        t: float,
        size: tuple[int, int] = (720, 1080),
        background: tuple[int, int, int, int] | None = None,
        extra_accessories: list[dict[str, Any]] | None = None,
    ) -> tuple[Image.Image, dict[str, Any]]:
        J = self.joints
        scale = size[1] / self.h
        cw = round(self.w * scale)
        ch = size[1]
        v = self.state(name, t)
        scene = Image.new("RGBA", (max(cw, size[0]), ch))
        all_acc = list(self.accessories) + list(extra_accessories or [])

        # Back accessories (backpacks, capes) behind body
        for acc in all_acc:
            if acc.get("socket") == "back":
                anchor = tuple(self.sockets.get("back", self.specs["body"]["pivot"]))
                self.draw_accessory(scene, acc, anchor, 0.0, scale)

        if name == "typing":
            d = ImageDraw.Draw(scene)
            rect = lambda p: tuple(round(x * scale) for x in p)
            for x in (78, 778):
                d.rounded_rectangle(
                    rect((x, 1040, x + 26, 1735)),
                    radius=max(1, round(5 * scale)),
                    fill=(83, 49, 35, 255),
                    outline=(145, 95, 61, 255),
                    width=max(1, round(3 * scale)),
                )

        # Legs
        _, lk, la = self.limb(scene, "left_leg", J["left_hip"], J["left_knee"], J["left_ankle"], v["left_ankle"], 1, scale)
        _, rk, ra = self.limb(scene, "right_leg", J["right_hip"], J["right_knee"], J["right_ankle"], v["right_ankle"], -1, scale)

        # Body + optional torso clothing overlay
        self.draw_part(scene, "body", self.specs["body"]["pivot"], 0.0, scale)
        self.draw_overlay(scene, "torso_overlay", self.specs["body"]["pivot"], scale)

        # Neck accessories (scarves, ties, necklaces)
        for acc in all_acc:
            if acc.get("socket") == "neck_acc":
                anchor = tuple(self.sockets.get("neck_acc", self.specs["head"]["pivot"]))
                self.draw_accessory(scene, acc, anchor, 0.0, scale)

        # Head
        hpiv = tuple(self.specs["head"]["pivot"])
        self.draw_part(scene, "head", hpiv, v["head_angle"], scale, v["head_variant"])

        # Head accessories (eyes, head_top) follow head rotation around head pivot
        for acc in all_acc:
            sock = acc.get("socket")
            if sock in ("eyes", "head_top"):
                base_pt = tuple(self.sockets.get(sock, hpiv))
                rel = (base_pt[0] - hpiv[0], base_pt[1] - hpiv[1])
                rrel = vrot(rel, v["head_angle"])
                anchor = (hpiv[0] + rrel[0], hpiv[1] + rrel[1])
                self.draw_accessory(scene, acc, anchor, v["head_angle"], scale)

        if name == "typing":
            d = ImageDraw.Draw(scene)
            rect = lambda p: tuple(round(x * scale) for x in p)
            d.rounded_rectangle(
                rect((55, 960, 830, 1052)),
                radius=round(12 * scale),
                fill=(93, 53, 35, 255),
                outline=(230, 180, 123, 255),
                width=max(1, round(4 * scale)),
            )
            d.rectangle(rect((55, 952, 830, 978)), fill=(163, 106, 64, 255))
            key = "__keyboard__"
            if key not in self._images:
                im = self.load("assets/props/keyboard.png").copy()
                a = im.getchannel("A").point(lambda vv: vv if vv >= 8 else 0)
                im.putalpha(a)
                bb = a.getbbox()
                self._images[key] = im.crop(bb) if bb else im
            kb = self._images[key].resize((round(430 * scale), round(145 * scale)), Image.Resampling.LANCZOS)
            scene.alpha_composite(kb, (round(230 * scale), round(865 * scale)))

        # Arms
        _, le, lw = self.limb(
            scene, "left", J["left_shoulder"], J["left_elbow"], J["left_wrist"],
            v["left_wrist"], 1, scale, typing=(name == "typing"), projection=v["left_projection"],
        )
        _, re, rw = self.limb(
            scene, "right", J["right_shoulder"], J["right_elbow"], J["right_wrist"],
            v["right_wrist"], -1 if name == "typing" else 1, scale, typing=(name == "typing"),
            projection=v["right_projection"], middle_override=v.get("right_elbow_override"),
        )
        self.draw_part(scene, "left_shoulder_cap", J["left_shoulder"], 0.0, scale)
        self.draw_part(scene, "right_shoulder_cap", J["right_shoulder"], 0.0, scale)

        # Hand props
        for acc in all_acc:
            if acc.get("socket") == "left_hand_prop":
                self.draw_accessory(scene, acc, lw, 0.0, scale)
            elif acc.get("socket") == "right_hand_prop":
                self.draw_accessory(scene, acc, rw, 0.0, scale)

        out = Image.new("RGBA", size, background or (0, 0, 0, 0))
        out.alpha_composite(scene, ((size[0] - cw) // 2, 0))
        return out, {
            "left_elbow": le,
            "left_wrist": lw,
            "right_elbow": re,
            "right_wrist": rw,
            "left_knee": lk,
            "right_knee": rk,
            "left_ankle": la,
            "right_ankle": ra,
            "mouth": J.get("mouth", [self.w / 2, 260]),
            "typing_fingertips": {"left": (lw[0], lw[1] + 110), "right": (rw[0], rw[1] + 110)} if name == "typing" else None,
            "keyboard_bounds": [230, 865, 660, 1010] if name == "typing" else None,
        }

    def validate(self, samples_per_pose: int = 4) -> dict[str, Any]:
        """Run 4-pose dry-run QA gate and produce VALIDATION.json payload."""
        J = self.joints
        l1_l = dist(J["left_shoulder"], J["left_elbow"])
        l2_l = dist(J["left_elbow"], J["left_wrist"])
        l1_r = dist(J["right_shoulder"], J["right_elbow"])
        l2_r = dist(J["right_elbow"], J["right_wrist"])

        max_arm_err = 0.0
        edge_clip_frames = 0
        fingertips_outside = 0
        poses = ["idle", "walk", "wave", "typing"]
        frames_checked = 0

        for pose in poses:
            for i in range(samples_per_pose):
                t = (i + 0.25) / samples_per_pose
                frame, info = self.render(pose, t, size=(720, 1080))
                frames_checked += 1
                proj = 0.88 if pose == "typing" else 1.0
                # Check left & right arm segment lengths against projected rest lengths
                err_l1 = abs(dist(J["left_shoulder"], info["left_elbow"]) - l1_l * proj)
                err_l2 = abs(dist(info["left_elbow"], info["left_wrist"]) - l2_l * proj)
                err_r1 = abs(dist(J["right_shoulder"], info["right_elbow"]) - l1_r * proj)
                err_r2 = abs(dist(info["right_elbow"], info["right_wrist"]) - l2_r * proj)
                max_arm_err = max(max_arm_err, err_l1, err_l2, err_r1, err_r2)

                # Edge clipping check on outer 1px border (excluding typing desk legs at bottom if any)
                a = np.asarray(frame.getchannel("A"))
                if pose != "typing":
                    border = np.concatenate([a[0, :], a[-1, :], a[:, 0], a[:, -1]])
                    if int((border > 16).sum()) > 0:
                        edge_clip_frames += 1

                if pose == "typing" and info["typing_fingertips"]:
                    kx0, ky0, kx1, ky1 = info["keyboard_bounds"]
                    # Allow generous keyboard deck tolerance [kx0-20..kx1+20, ky0-30..ky1+40]
                    for side in ("left", "right"):
                        fx, fy = info["typing_fingertips"][side]
                        if not (kx0 - 20 <= fx <= kx1 + 20 and ky0 - 30 <= fy <= ky1 + 40):
                            fingertips_outside += 1

        # Detached alpha island check on neutral idle pose (downsampled 2x for speed)
        idle_frame, _ = self.render("idle", 0.0, size=(360, 540))
        mask = np.asarray(idle_frame.getchannel("A")) > 24
        detached_islands = _count_detached_islands(mask, min_area=24)

        max_arm_err_rounded = round(max_arm_err, 4)
        if max_arm_err_rounded < 1e-3:
            max_arm_err_rounded = 0.0

        ok = (
            max_arm_err_rounded == 0.0
            and edge_clip_frames == 0
            and fingertips_outside == 0
            and detached_islands == 0
        )
        return {
            "ok": ok,
            "schema": self.data.get("schema", "terry-hd-rig-v2"),
            "character_id": self.data.get("character_id", self.root.name),
            "frames_checked": frames_checked,
            "metrics": {
                "max_projected_arm_length_error_px": max_arm_err_rounded,
                "edge_clipping_frames": edge_clip_frames,
                "typing_fingertips_outside_keyboard": fingertips_outside,
                "detached_alpha_islands": detached_islands,
            },
            "sockets_present": sorted(self.sockets.keys()),
            "head_variants": self.specs["head"].get("variants", []),
        }


def _count_detached_islands(mask: np.ndarray, min_area: int = 24) -> int:
    """Count connected foreground components excluding the main body component."""
    h, w = mask.shape
    visited = np.zeros_like(mask, dtype=bool)
    areas: list[int] = []
    ys, xs = np.where(mask)
    for y0, x0 in zip(ys.tolist(), xs.tolist()):
        if visited[y0, x0]:
            continue
        stack = [(y0, x0)]
        visited[y0, x0] = True
        area = 0
        while stack:
            cy, cx = stack.pop()
            area += 1
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    stack.append((ny, nx))
        if area >= min_area:
            areas.append(area)
    return max(0, len(areas) - 1)


def validate_rig(rig_dir: str | Path, write_json: bool = True) -> dict[str, Any]:
    rig = Rig(rig_dir)
    res = rig.validate()
    if write_json:
        (Path(rig_dir) / "VALIDATION.json").write_text(json.dumps(res, indent=2) + "\n")
    return res
