"""Generate publication-grade 2x-supersampled UML diagrams for the Revcode project report."""

from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "report_assets"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SCALE = 2  # 2x supersampling for crisp typography and anti-aliased lines

# Palette (clean academic light theme matching Revcode indigo/cyan/slate)
BG = (255, 255, 255)
SURFACE = (248, 250, 252)
SURFACE_ALT = (241, 245, 249)
BORDER = (203, 213, 225)
BORDER_DARK = (100, 116, 139)
INK = (15, 23, 42)
MUTED = (71, 85, 105)
INDIGO = (79, 70, 229)
INDIGO_SOFT = (238, 242, 255)
INDIGO_BORDER = (165, 180, 252)
CYAN = (14, 165, 233)
CYAN_SOFT = (224, 242, 254)
CYAN_BORDER = (125, 211, 252)
TEAL = (13, 148, 136)
TEAL_SOFT = (240, 253, 250)
TEAL_BORDER = (94, 234, 212)
AMBER = (217, 119, 6)
AMBER_SOFT = (255, 251, 235)
AMBER_BORDER = (252, 211, 77)


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Load Windows Segoe UI or Arial font with Turkish character support."""
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/calibrib.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/calibri.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size * SCALE)
    return ImageFont.load_default()


def s(v: float) -> int:
    return int(round(v * SCALE))


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int],
    line_spacing: int = 4,
) -> None:
    lines = text.split("\n")
    heights = []
    widths = []
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        widths.append(bbox[2] - bbox[0])
        heights.append(bbox[3] - bbox[1])
    total_h = sum(heights) + s(line_spacing) * (len(lines) - 1)
    y = s(cy) - total_h / 2
    for line, w, h in zip(lines, widths, heights):
        draw.text((s(cx) - w / 2, y), line, font=font, fill=fill)
        y += h + s(line_spacing)


def draw_arrow(
    draw: ImageDraw.ImageDraw,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: tuple[int, int, int] = BORDER_DARK,
    width: int = 2,
    dashed: bool = False,
    head_len: float = 10,
) -> None:
    px1, py1, px2, py2 = s(x1), s(y1), s(x2), s(y2)
    dx, dy = px2 - px1, py2 - py1
    dist = math.hypot(dx, dy)
    if dist < 1:
        return
    ux, uy = dx / dist, dy / dist

    if dashed:
        dash_len = s(7)
        gap_len = s(5)
        pos = 0.0
        while pos < dist - s(head_len):
            end = min(pos + dash_len, dist - s(head_len))
            draw.line(
                [(px1 + ux * pos, py1 + uy * pos), (px1 + ux * end, py1 + uy * end)],
                fill=color,
                width=s(width),
            )
            pos += dash_len + gap_len
    else:
        draw.line([(px1, py1), (px2 - ux * s(head_len * 0.6), py2 - uy * s(head_len * 0.6))], fill=color, width=s(width))

    hl = s(head_len)
    hw = s(head_len * 0.45)
    bx, by = px2 - ux * hl, py2 - uy * hl
    left = (bx - uy * hw, by + ux * hw)
    right = (bx + uy * hw, by - ux * hw)
    draw.polygon([(px2, py2), left, right], fill=color)


def draw_actor(draw: ImageDraw.ImageDraw, cx: float, cy: float, label: str, accent: tuple[int, int, int]) -> None:
    """Draw a clean UML stick-figure actor."""
    r = 14
    draw.ellipse([s(cx - r), s(cy - 34 - r), s(cx + r), s(cy - 34 + r)], fill=BG, outline=accent, width=s(2.5))
    # torso
    draw.line([(s(cx), s(cy - 20)), (s(cx), s(cy + 14))], fill=accent, width=s(2.5))
    # arms
    draw.line([(s(cx - 22), s(cy - 8)), (s(cx + 22), s(cy - 8))], fill=accent, width=s(2.5))
    # legs
    draw.line([(s(cx), s(cy + 14)), (s(cx - 17), s(cy + 38))], fill=accent, width=s(2.5))
    draw.line([(s(cx), s(cy + 14)), (s(cx + 17), s(cy + 38))], fill=accent, width=s(2.5))
    font = load_font(13, bold=True)
    draw_centered_text(draw, cx, cy + 58, label, font, INK, line_spacing=2)


# ---------------------------------------------------------------------------
# 1. UML USE CASE DIAGRAM
# ---------------------------------------------------------------------------
def build_use_case_diagram() -> Path:
    W, H = 1120, 680
    img = Image.new("RGB", (s(W), s(H)), BG)
    draw = ImageDraw.Draw(img)

    title_f = load_font(19, bold=True)
    sub_f = load_font(12, bold=False)
    uc_f = load_font(12, bold=True)
    tag_f = load_font(11, bold=False)

    # Header
    draw.text((s(32), s(20)), "UML Kullanım Durumu (Use Case) Diyagramı", font=title_f, fill=INK)
    draw.text((s(32), s(48)), "Revcode Yazılım Hata Tahmin ve Kod Risk Analitiği Sistemi", font=sub_f, fill=MUTED)

    # System boundary box
    bx1, by1, bx2, by2 = 225, 88, 915, 645
    draw.rounded_rectangle([s(bx1), s(by1), s(bx2), s(by2)], radius=s(14), fill=SURFACE, outline=INDIGO_BORDER, width=s(2))
    draw.rounded_rectangle([s(bx1 + 18), s(by1 - 14), s(bx1 + 250), s(by1 + 14)], radius=s(6), fill=INDIGO, outline=INDIGO)
    draw_centered_text(draw, bx1 + 134, by1, "Revcode Web Platformu", load_font(12, bold=True), BG)

    # Use cases (widely spaced two columns so <<include>>/<<extend>> labels sit in clean white space)
    use_cases = {
        "UC1": (375, 165, 132, 35, "Çok Dilli Kod, ZIP ve\nGit Depo Taraması", INDIGO_SOFT, INDIGO_BORDER),
        "UC2": (375, 265, 132, 35, "Metrik CSV Yükleme\nve Toplu Puanlama", INDIGO_SOFT, INDIGO_BORDER),
        "UC3": (375, 365, 132, 35, "Modül Risk Paneli ve\nEşik Üstü CSV İndirme", CYAN_SOFT, CYAN_BORDER),
        "UC4": (375, 465, 132, 35, "Karar Eşiği, Dil Dengesi\nve Efor Kalibrasyonu", CYAN_SOFT, CYAN_BORDER),
        "UC5": (375, 565, 132, 35, "Stüdyo Üzerinden\nÖzel Model Eğitimi", AMBER_SOFT, AMBER_BORDER),
        "UC6": (765, 225, 128, 35, "SHAP ve Git Hotspot\nAçıklaması İnceleme", TEAL_SOFT, TEAL_BORDER),
        "UC7": (765, 365, 128, 35, "What-If Refactoring\nRisk Simülasyonu", TEAL_SOFT, TEAL_BORDER),
        "UC8": (765, 505, 128, 35, "5 Dilli + Git Örneği\nile Hızlı Demo", SURFACE_ALT, BORDER),
    }

    # Actors
    actors = {
        "dev": (105, 225, "Yazılım\nGeliştirici", INDIGO),
        "qa": (105, 445, "QA / Test\nMühendisi", CYAN),
        "lead": (1015, 385, "Kalite / ML\nYöneticisi", AMBER),
    }

    # Actor -> Use Case association lines
    links = [
        ("dev", "UC1"),
        ("dev", "UC3"),
        ("qa", "UC2"),
        ("qa", "UC3"),
        ("qa", "UC4"),
        ("lead", "UC4"),
        ("lead", "UC5"),
        ("lead", "UC6"),
        ("lead", "UC8"),
    ]
    for a_key, uc_key in links:
        ax, ay, _, _ = actors[a_key]
        ux, uy, rx, _, _, _, _ = use_cases[uc_key]
        if ax < ux:
            start = (ax + 32, ay)
            end = (ux - rx, uy)
        else:
            start = (ax - 32, ay)
            end = (ux + rx, uy)
        draw.line([s(start[0]), s(start[1]), s(end[0]), s(end[1])], fill=BORDER_DARK, width=s(1.6))

    # <<extend>> / <<include>> dashed arrows in the wide central corridor (x=503..640)
    # UC3 -> UC6 (<<include>>)
    draw_arrow(draw, 503, 348, 640, 238, color=TEAL, width=1.6, dashed=True, head_len=9)
    draw.rectangle([s(534), s(273), s(610), s(293)], fill=SURFACE)
    draw_centered_text(draw, 572, 283, "<<include>>", tag_f, TEAL)
    # UC7 -> UC3 (<<extend>>)
    draw_arrow(draw, 640, 365, 503, 365, color=TEAL, width=1.6, dashed=True, head_len=9)
    draw.rectangle([s(536), s(343), s(608), s(360)], fill=SURFACE)
    draw_centered_text(draw, 572, 351, "<<extend>>", tag_f, TEAL)
    # UC8 -> UC2 (<<extend>>)
    draw_arrow(draw, 648, 488, 496, 284, color=MUTED, width=1.4, dashed=True, head_len=9)
    draw.rectangle([s(558), s(404), s(630), s(422)], fill=SURFACE)
    draw_centered_text(draw, 594, 413, "<<extend>>", tag_f, MUTED)

    # Draw use case ovals on top
    for _, (cx, cy, rx, ry, label, fill, outline) in use_cases.items():
        draw.ellipse([s(cx - rx), s(cy - ry), s(cx + rx), s(cy + ry)], fill=fill, outline=outline, width=s(2))
        draw_centered_text(draw, cx, cy, label, uc_f, INK, line_spacing=3)

    # Draw actors
    for _, (ax, ay, label, color) in actors.items():
        draw_actor(draw, ax, ay, label, color)

    out = OUT_DIR / "uml_use_case.png"
    img.resize((W, H), Image.Resampling.LANCZOS).save(out, format="PNG")
    return out


# ---------------------------------------------------------------------------
# 2. UML COMPONENT DIAGRAM
# ---------------------------------------------------------------------------
def draw_component_box(
    draw: ImageDraw.ImageDraw,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    subtitle: str,
    fill: tuple[int, int, int],
    border: tuple[int, int, int],
    accent: tuple[int, int, int],
) -> None:
    draw.rounded_rectangle([s(x), s(y), s(x + w), s(y + h)], radius=s(10), fill=fill, outline=border, width=s(2))
    # UML component stereotype tab icon in top-right
    ix, iy = x + w - 24, y + 10
    draw.rectangle([s(ix), s(iy), s(ix + 14), s(iy + 16)], fill=BG, outline=accent, width=s(1.4))
    draw.rectangle([s(ix - 4), s(iy + 3), s(ix + 3), s(iy + 6)], fill=BG, outline=accent, width=s(1.4))
    draw.rectangle([s(ix - 4), s(iy + 10), s(ix + 3), s(iy + 13)], fill=BG, outline=accent, width=s(1.4))

    draw.text((s(x + 14), s(y + 10)), title, font=load_font(12, bold=True), fill=INK)
    sub_offset = 46 if "\n" in title else 31
    draw.text((s(x + 14), s(y + sub_offset)), subtitle, font=load_font(10.5, bold=False), fill=MUTED)


def build_component_diagram() -> Path:
    W, H = 1140, 720
    img = Image.new("RGB", (s(W), s(H)), BG)
    draw = ImageDraw.Draw(img)

    title_f = load_font(19, bold=True)
    sub_f = load_font(12, bold=False)
    layer_f = load_font(12, bold=True)

    draw.text((s(32), s(20)), "UML Bileşen (Component) Diyagramı", font=title_f, fill=INK)
    draw.text((s(32), s(48)), "Revcode Katmanlı Sistem Mimarisi: React SPA, FastAPI REST API ve ML Çekirdek Modülleri", font=sub_f, fill=MUTED)

    # Layer 1: Presentation Layer (React SPA)
    draw.rounded_rectangle([s(32), s(88), s(1108), s(225)], radius=s(12), fill=INDIGO_SOFT, outline=INDIGO_BORDER, width=s(1.8))
    draw.text((s(48), s(98)), "<<layer>> Sunum Katmanı (React 19 + TypeScript + Tailwind CSS v4 + Recharts)", font=layer_f, fill=INDIGO)

    fe_boxes = [
        (52, 130, 238, 76, "AnalyzeView.tsx", "Çok Dilli Kod, Git, CSV\nve Dil Normalizasyonu"),
        (312, 130, 238, 76, "ModulesView.tsx", "Dil Filtresi, Hotspot,\nSHAP ve Eşik Üstü CSV"),
        (572, 130, 238, 76, "EngineView.tsx", "Eşik Ayarı, Hata Matrisi\nve Efor Odaklı Grafik"),
        (832, 130, 254, 76, "StudioView.tsx", "Özel CSV Şema Seçimi\nve Model Eğitimi"),
    ]
    for x, y, w, h, t, st in fe_boxes:
        draw_component_box(draw, x, y, w, h, t, st, BG, INDIGO_BORDER, INDIGO)

    # Layer 2: API & State Orchestration
    draw.rounded_rectangle([s(32), s(265), s(1108), s(385)], radius=s(12), fill=CYAN_SOFT, outline=CYAN_BORDER, width=s(1.8))
    draw.text((s(48), s(275)), "<<layer>> Uygulama ve API Katmanı (FastAPI + Uvicorn + Pydantic)", font=layer_f, fill=CYAN)

    draw_component_box(draw, 52, 305, 500, 64, "api/main.py  (16 REST Endpoint)", "Polyglot, Git, SHAP, What-If, Eşik Üstü CSV ve Stüdyo", BG, CYAN_BORDER, CYAN)
    draw_component_box(draw, 588, 305, 498, 64, "RevcodeStateStore  (Oturum Belleği)", "Aktif Motor, Karar Eşiği, Dil Kalibrasyonu ve Git Ağırlığı", BG, CYAN_BORDER, CYAN)

    # Layer 3: Domain & ML Core (src/)
    draw.rounded_rectangle([s(32), s(425), s(1108), s(575)], radius=s(12), fill=TEAL_SOFT, outline=TEAL_BORDER, width=s(1.8))
    draw.text((s(48), s(435)), "<<layer>> İş Mantığı ve Makine Öğrenmesi Çekirdeği (src/)", font=layer_f, fill=TEAL)

    ml_boxes = [
        (52, 468, 240, 88, "data_loader.py", "CSV Temizleme, Şema\nEşleme ve Medyan Atama"),
        (312, 468, 240, 88, "code_analyzer.py &\ngit_analyzer.py", "Radon, Lizard, Pygments\nve git log Hotspot Analizi"),
        (572, 468, 240, 88, "project_scanner.py &\nmodeling.py", "Çok Dilli Tarama, SMOTE\nPipeline ve Efor Analizi"),
        (832, 468, 254, 88, "explainability.py &\npretrained.py", "TreeSHAP, What-If ve\nEşik Üstü Öncelik Tablosu"),
    ]
    for x, y, w, h, t, st in ml_boxes:
        draw_component_box(draw, x, y, w, h, t, st, BG, TEAL_BORDER, TEAL)

    # Layer 4: Persistence & External Data
    draw.rounded_rectangle([s(32), s(606), s(1108), s(702)], radius=s(12), fill=AMBER_SOFT, outline=AMBER_BORDER, width=s(1.8))
    draw.text((s(48), s(614)), "<<layer>> Kalıcılık ve Veri Kaynakları", font=layer_f, fill=AMBER)

    draw_component_box(draw, 52, 638, 325, 52, "pretrained_defect_bundle.joblib", "Ön Eğitimli NASA Çekirdek Paketi (6.06 MB)", BG, AMBER_BORDER, AMBER)
    draw_component_box(draw, 405, 638, 325, 52, "model_card.json", "CV Kıyaslama ve Global SHAP Özeti", BG, AMBER_BORDER, AMBER)
    draw_component_box(draw, 758, 638, 328, 52, "OpenML NASA PROMISE Corpus", "JM1, KC1, PC1, KC2 (Çevrimdışı Eğitim)", BG, AMBER_BORDER, AMBER)

    # Arrows between layers
    # FE -> API
    for cx in [171, 431, 691, 959]:
        target_x = 302 if cx < 560 else 837
        draw_arrow(draw, cx, 206, cx if abs(cx - target_x) < 180 else target_x, 304, color=INDIGO, width=1.8)
    draw_centered_text(draw, 568, 246, "HTTP / JSON (REST API)", load_font(10.5, bold=True), INDIGO)

    # API <-> StateStore
    draw_arrow(draw, 552, 337, 587, 337, color=CYAN, width=1.8)

    # API -> ML Core
    for cx in [172, 432, 692, 959]:
        src_x = 302 if cx < 560 else 837
        draw_arrow(draw, src_x, 369, cx, 467, color=TEAL, width=1.8)

    # ML Core -> Persistence
    draw_arrow(draw, 959, 556, 215, 642, color=AMBER, width=1.6, dashed=True)
    draw_arrow(draw, 959, 556, 567, 642, color=AMBER, width=1.6, dashed=True)
    draw_arrow(draw, 692, 556, 922, 642, color=AMBER, width=1.6, dashed=True)

    out = OUT_DIR / "uml_component.png"
    img.resize((W, H), Image.Resampling.LANCZOS).save(out, format="PNG")
    return out


# ---------------------------------------------------------------------------
# 3. UML SEQUENCE DIAGRAM
# ---------------------------------------------------------------------------
def build_sequence_diagram() -> Path:
    W, H = 1140, 700
    img = Image.new("RGB", (s(W), s(H)), BG)
    draw = ImageDraw.Draw(img)

    title_f = load_font(19, bold=True)
    sub_f = load_font(12, bold=False)
    head_f = load_font(11.5, bold=True)
    msg_f = load_font(11, bold=False)
    note_f = load_font(10.5, bold=True)

    draw.text((s(32), s(20)), "UML Sıralama (Sequence) Diyagramı", font=title_f, fill=INK)
    draw.text((s(32), s(48)), "Çok Dilli Kod / Git Tarama, Dil Kalibrasyonu, SHAP Açıklaması ve What-If Simülasyonu Akışı", font=sub_f, fill=MUTED)

    participants = [
        ("Kullanıcı\n(Geliştirici)", 105, INDIGO_SOFT, INDIGO_BORDER, INDIGO),
        ("React SPA\n(Frontend)", 295, INDIGO_SOFT, INDIGO_BORDER, INDIGO),
        ("FastAPI\n(api/main.py)", 495, CYAN_SOFT, CYAN_BORDER, CYAN),
        ("Polyglot & Git\n(Radon/Lizard)", 700, TEAL_SOFT, TEAL_BORDER, TEAL),
        ("NASA Core\n(Random Forest)", 885, AMBER_SOFT, AMBER_BORDER, AMBER),
        ("Explainability\n(SHAP / What-If)", 1045, TEAL_SOFT, TEAL_BORDER, TEAL),
    ]

    top_y = 95
    box_w, box_h = 136, 48
    bottom_y = 665

    # Draw lifelines & participant headers
    for label, cx, fill, border, accent in participants:
        # Dashed lifeline
        y = top_y + box_h
        while y < bottom_y:
            draw.line([(s(cx), s(y)), (s(cx), s(min(y + 7, bottom_y)))], fill=BORDER_DARK, width=s(1.4))
            y += 13
        draw.rounded_rectangle(
            [s(cx - box_w / 2), s(top_y), s(cx + box_w / 2), s(top_y + box_h)],
            radius=s(8),
            fill=fill,
            outline=border,
            width=s(2),
        )
        draw_centered_text(draw, cx, top_y + box_h / 2, label, head_f, INK, line_spacing=2)

    # Activation bars
    activations = [
        (295, 175, 420, INDIGO_SOFT, INDIGO_BORDER),
        (495, 195, 405, CYAN_SOFT, CYAN_BORDER),
        (700, 225, 290, TEAL_SOFT, TEAL_BORDER),
        (885, 315, 370, AMBER_SOFT, AMBER_BORDER),
        (295, 455, 635, INDIGO_SOFT, INDIGO_BORDER),
        (495, 475, 620, CYAN_SOFT, CYAN_BORDER),
        (1045, 500, 600, TEAL_SOFT, TEAL_BORDER),
    ]
    for cx, y1, y2, fill, border in activations:
        draw.rectangle([s(cx - 7), s(y1), s(cx + 7), s(y2)], fill=fill, outline=border, width=s(1.6))

    # Group frame 1: Upload & Risk Scoring
    draw.rounded_rectangle([s(42), s(160), s(960), s(430)], radius=s(8), outline=BORDER, width=s(1.4))
    draw.rounded_rectangle([s(42), s(160), s(248), s(182)], radius=s(6), fill=INDIGO_SOFT, outline=INDIGO_BORDER)
    draw.text((s(52), s(164)), "Faz 1: Kod Tarama ve Puanlama", font=note_f, fill=INDIGO)

    # Group frame 2: Local SHAP & What-If
    draw.rounded_rectangle([s(42), s(442), s(1115), s(648)], radius=s(8), outline=BORDER, width=s(1.4))
    draw.rounded_rectangle([s(42), s(442), s(292), s(464)], radius=s(6), fill=TEAL_SOFT, outline=TEAL_BORDER)
    draw.text((s(52), s(446)), "Faz 2: Açıklanabilirlik ve What-If Simülasyonu", font=note_f, fill=TEAL)

    xs = [p[1] for p in participants]
    messages = [
        (0, 1, 200, "1. Çok dilli kod / Git deposu verir", False, INDIGO),
        (1, 2, 224, "2. POST /api/analyze/code veya /git", False, CYAN),
        (2, 3, 250, "3. scan_code_sources + git log --numstat", False, TEAL),
        (3, 2, 286, "4. Kalibre 21 metrik + Git süreç riski", True, TEAL),
        (2, 4, 326, "5. predict_proba() + Git füzyonu", False, AMBER),
        (4, 2, 362, "6. Birleşik hata risk olasılıkları", True, AMBER),
        (2, 1, 396, "7. Sıralı Tablo + Eşik Üstü Etiketleri", True, CYAN),
        (0, 1, 482, "8. Riskli modülü seçer", False, INDIGO),
        (1, 2, 504, "9. GET /api/workspace/modules/{row_index}", False, CYAN),
        (2, 5, 526, "10. explain_single_module() [TreeSHAP]", False, TEAL),
        (5, 2, 554, "11. SHAP katkıları + Git Hotspot + kaydırıcılar", True, TEAL),
        (0, 1, 580, "12. v(g) ve loc değerlerini düşürür", False, INDIGO),
        (1, 2, 600, "13. POST /api/workspace/what-if", False, CYAN),
        (2, 5, 616, "14. simulate_what_if_risk() -> yeni birleşik risk", False, TEAL),
        (5, 1, 634, "15. Anlık risk düşüşü (Eski vs. Yeni %)", True, INDIGO),
    ]

    for src, dst, y, text, dashed, color in messages:
        x1, x2 = xs[src], xs[dst]
        pad = 8 if x2 > x1 else -8
        draw_arrow(draw, x1 + pad, y, x2 - pad, y, color=color, width=1.6, dashed=dashed, head_len=8)
        mid_x = (x1 + x2) / 2
        bbox = draw.textbbox((0, 0), text, font=msg_f)
        tw = (bbox[2] - bbox[0]) / SCALE
        # Subtle white pill behind label so dashed lifelines never obscure text
        draw.rectangle([s(mid_x - tw / 2 - 4), s(y - 16), s(mid_x + tw / 2 + 4), s(y - 3)], fill=BG)
        draw_centered_text(draw, mid_x, y - 10, text, msg_f, INK)

    out = OUT_DIR / "uml_sequence.png"
    img.resize((W, H), Image.Resampling.LANCZOS).save(out, format="PNG")
    return out


if __name__ == "__main__":
    p1 = build_use_case_diagram()
    p2 = build_component_diagram()
    p3 = build_sequence_diagram()
    print(f"Generated:\n  {p1}\n  {p2}\n  {p3}")
