"""Crop browser screenshots cleanly for Revcode presentation slides (HTML + Google Slides)."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageOps

ASSETS_DIR = Path(__file__).resolve().parent.parent / "presentation" / "assets"


def main() -> None:
    """Create crisp borderless crops of Revcode UI screenshots without browser scrollbars."""
    whatif_src = ASSETS_DIR / "revcode_whatif.png"
    calib_src = ASSETS_DIR / "revcode_calibration.png"

    if whatif_src.exists():
        im = Image.open(whatif_src).convert("RGBA")
        w, h = im.size
        # Remove right browser scrollbar (~20px) for clean product frame
        cropped = im.crop((0, 0, w - 22, h))
        framed = ImageOps.expand(cropped, border=2, fill=(226, 232, 240, 255))
        framed.save(ASSETS_DIR / "revcode_whatif_clean.png")

    if calib_src.exists():
        im = Image.open(calib_src).convert("RGBA")
        w, h = im.size
        # Clean 2x2 analytics grid crop (removes half-scrolled top KPI row & scrollbar)
        grid_crop = im.crop((95, 118, w - 95, h - 18))
        grid_framed = ImageOps.expand(grid_crop, border=2, fill=(226, 232, 240, 255))
        grid_framed.save(ASSETS_DIR / "revcode_calibration_clean.png")

        # Dedicated crisp crop of the Effort-Aware Cumulative Gain card (bottom-left)
        effort_crop = im.crop((108, 495, int(w * 0.492), h - 22))
        effort_framed = ImageOps.expand(effort_crop, border=2, fill=(226, 232, 240, 255))
        effort_framed.save(ASSETS_DIR / "revcode_effort_card.png")

    print("Prepared clean presentation screenshot assets in", ASSETS_DIR)


if __name__ == "__main__":
    main()
