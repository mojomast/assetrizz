"""Image QA helpers for expansion sidecars. Pillow + numpy + stdlib."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

MAGENTA = np.array([255, 0, 255], dtype=np.int32)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inspect_image(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(path)
    with Image.open(path) as im:
        im.load()
        fmt = im.format or path.suffix.lstrip(".").upper()
        rgba = im.convert("RGBA")
        arr = np.array(rgba)
    rgb = arr[:, :, :3].astype(np.int32)
    alpha = arr[:, :, 3]
    height, width = alpha.shape
    opaque = alpha > 16
    has_alpha = bool((alpha < 250).any())
    if opaque.any():
        ys, xs = np.where(opaque)
        bbox = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
    else:
        bbox = [0, 0, 0, 0]
    pad = {
        "left": bbox[0],
        "top": bbox[1],
        "right": width - bbox[2],
        "bottom": height - bbox[3],
    }
    mag_dist = np.sqrt(((rgb - MAGENTA) ** 2).sum(axis=2))
    magenta_frac = float(((mag_dist < 28) & (alpha > 16)).mean())
    edge_touch = bool(
        opaque[0, :].any() or opaque[-1, :].any() or opaque[:, 0].any() or opaque[:, -1].any()
    )
    return {
        "width": width,
        "height": height,
        "format": fmt,
        "mode": "RGBA",
        "color_space": "sRGB",
        "has_alpha": has_alpha,
        "alpha_bbox": bbox,
        "transparent_padding": pad,
        "cropped_size": [max(0, bbox[2] - bbox[0]), max(0, bbox[3] - bbox[1])],
        "magenta_contamination": magenta_frac,
        "edge_touch": edge_touch,
        "opaque_fraction": float(opaque.mean()),
        "empty": not bool(opaque.any()),
    }
