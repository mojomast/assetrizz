#!/usr/bin/env python3
"""Render contact sheet, previews, and VALIDATION.json for any terry-hd-rig-v2 pack."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from PIL import Image, ImageDraw

from rig import Rig


def render_contact_sheet(rig: Rig, out_path: Path, bg=(242, 239, 232, 255)) -> Path:
    poses = [
        ("idle", 0.0, "Idle"),
        ("idle", 0.5, "Blink"),
        ("speaking", 0.12, "Speak A"),
        ("speaking", 0.36, "Speak O"),
        ("walk", 0.25, "Walk"),
        ("wave", 0.5, "Wave"),
        ("typing", 0.25, "Typing"),
    ]
    cw, ch = 260, 390
    sheet = Image.new("RGBA", (cw * len(poses), ch + 34), bg)
    draw = ImageDraw.Draw(sheet)
    for i, (pose, t, label) in enumerate(poses):
        fr, _ = rig.render(pose, t, size=(cw, ch), background=bg)
        sheet.alpha_composite(fr, (i * cw, 0))
        draw.text((i * cw + 12, ch + 8), label, fill=(40, 40, 45, 255))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(out_path, quality=92)
    return out_path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("rig_dir", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    rig = Rig(args.rig_dir)
    val = rig.validate()
    (args.rig_dir / "VALIDATION.json").write_text(json.dumps(val, indent=2) + "\n")
    out = args.out or (args.rig_dir / "previews" / "contact-sheet.jpg")
    render_contact_sheet(rig, out)
    print(json.dumps({"ok": val["ok"], "contact_sheet": str(out), "metrics": val["metrics"]}))


if __name__ == "__main__":
    main()
