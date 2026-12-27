"""Render a crisp 2x-supersampled Revcode Effort-Aware Cumulative Gain chart PNG from real NASA data."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.modeling import compute_effort_aware_curve
from src.pretrained import load_or_create_nasa_core_bundle

OUT_PATH = ROOT_DIR / "presentation" / "assets" / "revcode_effort_chart.png"


def _load_font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ["C:/Windows/Fonts/consolab.ttf" if bold else "C:/Windows/Fonts/consola.ttf"]
        if mono
        else ["C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def main() -> None:
    bundle = load_or_create_nasa_core_bundle()
    effort = compute_effort_aware_curve(bundle.validation_y, bundle.validation_oof_probs)
    cdf = effort.curve_df

    # 2x supersampled canvas for razor-sharp anti-aliased lines and fonts
    S = 2
    W, H = 760 * S, 500 * S
    img = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    draw = ImageDraw.Draw(img, "RGBA")

    # Outer subtle rounded card border
    draw.rounded_rectangle(
        (2 * S, 2 * S, W - 3 * S, H - 3 * S),
        radius=18 * S,
        fill=(255, 255, 255, 255),
        outline=(226, 232, 240, 255),
        width=2 * S,
    )

    f_title = _load_font(20 * S, bold=True)
    f_sub = _load_font(13 * S, bold=False)
    f_axis = _load_font(12 * S, bold=False, mono=True)
    f_label = _load_font(13 * S, bold=True)
    f_badge = _load_font(13 * S, bold=True, mono=True)

    draw.text((28 * S, 20 * S), "Kümülatif Hata Yakalama Eğrisi", fill=(15, 23, 42, 255), font=f_title)
    draw.text((28 * S, 50 * S), "11.255 gerçek NASA PROMISE modülü • 5-Fold OOF", fill=(100, 116, 139, 255), font=f_sub)

    # Plot box
    px0, py0 = 78 * S, 96 * S
    px1, py1 = W - 36 * S, H - 82 * S
    pw, ph = px1 - px0, py1 - py0

    def to_xy(x_pct: float, y_pct: float) -> tuple[float, float]:
        return px0 + (x_pct / 100.0) * pw, py1 - (y_pct / 100.0) * ph

    # Grid lines & ticks
    for tick in (0, 25, 50, 75, 100):
        _, gy = to_xy(0, tick)
        draw.line((px0, gy, px1, gy), fill=(226, 232, 240, 255), width=1 * S)
        draw.text((px0 - 46 * S, gy - 8 * S), f"{tick}%", fill=(100, 116, 139, 255), font=f_axis)

    for tick in (0, 20, 40, 60, 80, 100):
        gx, _ = to_xy(tick, 0)
        draw.line((gx, py0, gx, py1), fill=(241, 245, 249, 255), width=1 * S)
        draw.text((gx - 14 * S, py1 + 10 * S), f"{tick}%", fill=(100, 116, 139, 255), font=f_axis)

    # Shaded area under Revcode curve
    sample_x = np.linspace(0, 100, 120)
    sample_y = np.interp(sample_x, cdf["inspected_module_pct"], cdf["captured_defect_pct"])
    curve_pts = [to_xy(float(x), float(y)) for x, y in zip(sample_x, sample_y)]
    poly = [(px0, py1)] + curve_pts + [(px1, py1)]
    draw.polygon(poly, fill=(79, 70, 229, 32))

    # Dashed random baseline (y = x)
    for seg in range(0, 100, 5):
        a = to_xy(seg, seg)
        b = to_xy(min(seg + 2.8, 100), min(seg + 2.8, 100))
        draw.line((a, b), fill=(148, 163, 184, 255), width=2 * S)

    # Vertical dashed guide at Top 20%
    x20, y20 = to_xy(20.0, effort.capture_at_20_pct)
    for y_step in range(int(py0), int(py1), 12 * S):
        draw.line((x20, y_step, x20, min(y_step + 6 * S, py1)), fill=(16, 185, 129, 200), width=2 * S)

    # Main Indigo curve
    draw.line(curve_pts, fill=(79, 70, 229, 255), width=4 * S, joint="curve")

    # Highlighted marker at (20%, 40.5%)
    r = 8 * S
    draw.ellipse((x20 - r - 3 * S, y20 - r - 3 * S, x20 + r + 3 * S, y20 + r + 3 * S), fill=(6, 182, 212, 70))
    draw.ellipse((x20 - r, y20 - r, x20 + r, y20 + r), fill=(6, 182, 212, 255), outline=(255, 255, 255, 255), width=2 * S)

    # Callout pill next to (20%, 40.5%)
    bx, by = x20 + 18 * S, y20 - 36 * S
    draw.rounded_rectangle(
        (bx, by, bx + 225 * S, by + 44 * S),
        radius=10 * S,
        fill=(15, 23, 42, 255),
    )
    draw.text(
        (bx + 14 * S, by + 13 * S),
        f"Top %20 -> %{effort.capture_at_20_pct:.1f} ({effort.lift_at_20_pct:.2f}x Lift)",
        fill=(56, 189, 248, 255),
        font=f_badge,
    )

    # Axis title & legend
    draw.text((px0 + pw * 0.34, H - 38 * S), "İncelenen Modül Oranı (%)", fill=(51, 65, 85, 255), font=f_label)

    # Legend top-right (aligned cleanly beside shorter title with generous gap)
    lx, ly = px1 - 260 * S, 24 * S
    draw.line((lx, ly + 8 * S, lx + 20 * S, ly + 8 * S), fill=(79, 70, 229, 255), width=4 * S)
    draw.text((lx + 26 * S, ly), "Revcode Modeli", fill=(15, 23, 42, 255), font=f_sub)
    draw.line((lx + 146 * S, ly + 8 * S, lx + 166 * S, ly + 8 * S), fill=(148, 163, 184, 255), width=2 * S)
    draw.text((lx + 172 * S, ly), "Rastgele Baz", fill=(100, 116, 139, 255), font=f_sub)

    out_1x = img.resize((1140, 750), Image.Resampling.LANCZOS)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    out_1x.save(OUT_PATH, format="PNG")
    print("Saved crisp Effort-Aware chart to", OUT_PATH, out_1x.size)


if __name__ == "__main__":
    main()
