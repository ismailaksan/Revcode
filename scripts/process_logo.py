"""Extract transparent Revcode brand mark and rounded favicon assets from uploaded logo."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SOURCE_LOGO = Path(
    r"C:\Users\iaksa\.gemini\antigravity\brain\9d3f19e3-afad-48d5-bf2f-aced825075b9\.user_uploaded\media_1798238741143_6dc36d76.webp"
)
OUT_DIR = Path(__file__).resolve().parent.parent / "frontend" / "public"


def extract_logo_assets() -> None:
    """Create a razor-sharp transparent R-arrow PNG and a rounded dark-badge favicon PNG."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    img = Image.open(SOURCE_LOGO).convert("RGBA")
    arr = np.asarray(img, dtype=np.float32)

    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    max_channel = np.maximum(np.maximum(r, g), b)

    # Smooth anti-aliased alpha curve removing the pure black background cleanly
    alpha = np.clip((max_channel - 14.0) / (92.0 - 14.0), 0.0, 1.0)
    # Recover pure vibrant RGB colors along anti-aliased edge pixels
    safe_alpha = np.where(alpha > 0.02, alpha, 1.0)
    clean_r = np.clip(r / safe_alpha, 0, 255)
    clean_g = np.clip(g / safe_alpha, 0, 255)
    clean_b = np.clip(b / safe_alpha, 0, 255)

    rgba = np.stack([clean_r, clean_g, clean_b, alpha * 255.0], axis=-1).astype(np.uint8)
    transparent_full = Image.fromarray(rgba)

    # Tight bounding box around the R-arrow glyph with balanced 6% padding
    bbox = transparent_full.getbbox()
    if bbox is None:
        raise RuntimeError("Could not detect foreground glyph in logo.")
    cropped = transparent_full.crop(bbox)
    w, h = cropped.size
    side = int(max(w, h) * 1.12)
    mark_canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    mark_canvas.paste(cropped, ((side - w) // 2, (side - h) // 2), cropped)

    mark_256 = mark_canvas.resize((256, 256), Image.Resampling.LANCZOS)
    mark_path = OUT_DIR / "revcode-mark.png"
    mark_256.save(mark_path, format="PNG")

    # Also build a refined rounded-squircle obsidian badge variant (great for browser favicon)
    badge_size = 256
    badge = Image.new("RGBA", (badge_size, badge_size), (0, 0, 0, 0))
    mask = Image.new("L", (badge_size, badge_size), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, badge_size - 1, badge_size - 1), radius=58, fill=255)
    bg = Image.new("RGBA", (badge_size, badge_size), (11, 15, 25, 255))
    badge.paste(bg, (0, 0), mask)

    inner = mark_canvas.resize((184, 184), Image.Resampling.LANCZOS)
    offset = (badge_size - 184) // 2
    badge.paste(inner, (offset, offset), inner)
    badge_path = OUT_DIR / "revcode-badge.png"
    badge.save(badge_path, format="PNG")
    print(f"Saved {mark_path} and {badge_path}")


if __name__ == "__main__":
    extract_logo_assets()
