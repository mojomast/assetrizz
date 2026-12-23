"""Adaptive chroma-key and gutter-valley slicing tests."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "pipeline"
if str(PIPELINE) not in sys.path:
    sys.path.insert(0, str(PIPELINE))

from process import chroma_key, sample_border_median, slice_grid

HOT_PINK = (245, 5, 145)
BROWN = (120, 72, 36, 255)
TOMATO = (210, 46, 42, 255)


def _rgba(size, color):
    return Image.new("RGBA", size, color)


def test_border_median_detects_drifted_hot_pink():
    im = _rgba((64, 64), HOT_PINK + (255,))
    arr = np.asarray(im)[:, :, :3]
    sampled = sample_border_median(arr, border=8)
    assert sampled == HOT_PINK


def test_chroma_key_clears_drifted_hot_pink_background():
    im = _rgba((80, 80), HOT_PINK + (255,))
    draw = ImageDraw.Draw(im)
    draw.rectangle((24, 24, 56, 56), fill=BROWN)
    keyed = chroma_key(im, key=(255, 0, 255), fuzz=52.0, erode_px=0)
    arr = np.asarray(keyed)
    assert arr[2, 2, 3] == 0
    assert arr[40, 40, 3] >= 200
    assert tuple(arr[40, 40, :3]) != HOT_PINK


def test_chroma_key_protects_pink_subject_and_clears_trapped_pocket():
    im = _rgba((96, 96), HOT_PINK + (255,))
    draw = ImageDraw.Draw(im)
    # Mug body with a handle hole: the hole is a trapped hot-pink pocket.
    draw.ellipse((18, 22, 62, 74), fill=BROWN)
    draw.ellipse((30, 36, 50, 60), fill=HOT_PINK + (255,))
    draw.rectangle((60, 40, 78, 58), outline=BROWN, width=5)
    # Interior tomato must survive; it is not chroma-key pink.
    draw.ellipse((34, 8, 50, 22), fill=TOMATO)
    keyed = chroma_key(im, fuzz=52.0, erode_px=0)
    arr = np.asarray(keyed)
    assert arr[2, 2, 3] == 0
    assert arr[48, 40, 3] == 0  # trapped pocket inside the mug
    assert arr[48, 28, 3] >= 200  # mug body
    tomato = arr[15, 42]
    assert tomato[3] >= 200
    assert tomato[0] > 150 and tomato[1] < 90


def test_slice_grid_follows_drifted_gutters():
    # 2x2 sheet, 200x200. True gutters are shifted ~20px off the nominal 100px cuts.
    im = _rgba((200, 200), HOT_PINK + (255,))
    draw = ImageDraw.Draw(im)
    boxes = [
        (18, 16, 70, 68),
        (128, 18, 182, 70),
        (16, 126, 72, 180),
        (126, 124, 184, 182),
    ]
    colors = [(180, 40, 40, 255), (40, 140, 60, 255), (40, 70, 170, 255), (180, 150, 40, 255)]
    for box, color in zip(boxes, colors):
        draw.rectangle(box, fill=color)
    cells = slice_grid(im, 2, 2, gutter_guess=True, key=(255, 0, 255))
    assert len(cells) == 4
    for cell, color in zip(cells, colors):
        keyed = chroma_key(cell, fuzz=52.0, erode_px=0)
        arr = np.asarray(keyed)
        opaque = arr[:, :, 3] >= 128
        assert opaque.any()
        # The cell should contain its own object color, not a chopped neighbour.
        rgb = arr[opaque][:, :3].astype(np.int16)
        target = np.array(color[:3], dtype=np.int16)
        dist = np.sqrt(((rgb - target) ** 2).sum(axis=1))
        assert float((dist < 40).mean()) > 0.55
        # Object should not be sliced through: opaque bbox stays inside the cell.
        ys, xs = np.where(opaque)
        assert xs.min() > 0 and ys.min() > 0
        assert xs.max() < keyed.width - 1 and ys.max() < keyed.height - 1
