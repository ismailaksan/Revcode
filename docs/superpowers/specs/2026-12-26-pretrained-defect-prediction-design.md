# Design Specification: Revcode — Full-Stack Code Risk & Defect Intelligence Platform

**Date:** 2026-12-26  
**Status:** Approved & Active  
**Brand Name:** Revcode  
**Architecture:** FastAPI (Python ML/SHAP/AST Backend) + React 19 / TypeScript / Vite / Tailwind CSS / Framer Motion / Recharts (Clean White Minimalist SaaS Frontend)

---

## 1. Product Vision & Positioning

**Revcode** is a portfolio-grade developer & QA intelligence product (not a classroom homework prototype). It predicts module-level defect risk directly from source code (`.py` files and `.zip` repositories) or software metric tables (`.csv`), explains every prediction with game-theoretic **SHAP** attributions, simulates real-time refactoring impact (**What-If**), and helps engineering teams prioritize code review and QA effort (**Effort-Aware Top-k%**).

### Brand & Aesthetic Rules
- **Name & Logo:** **Revcode**, paired tastefully with the user-provided cyan→blue→violet geometric `R` arrow mark (extracted cleanly onto transparent PNG assets for navbar lockup and browser favicon, never oversized).
- **Copywriting Discipline:** Never display academic or homework-sounding titles such as *"Yazılım Hata Tahmin ve Kod Risk Analitiği Sistemi"*, *"Ödev"*, *"MVP"*, or *"ADIM 01"*. All Turkish UI copy reads like a modern developer SaaS product (`Analiz`, `Modüller`, `Model & Kalibrasyon`, `Stüdyo`).
- **Visual System (Swiss Minimalist Light Mode + Fluid Motion):**
  - Pure white (`#FFFFFF`) elevated cards over an alabaster slate canvas (`#F8FAFC`), `1px` crisp borders (`#E2E8F0`), high-contrast slate-900 typography (`#0F172A`) and WCAG AAA slate-600 muted text (`#475569`), accented subtly by the Revcode cyan-indigo-violet brand gradient and semantic emerald/amber/rose risk pills.
  - Smooth **Framer Motion** transitions: spring `layoutId` navigation indicator, staggered card reveals, animated risk bars, and fluid module-inspector transitions (`prefers-reduced-motion` aware).
  - Zero emojis in UI controls—use crisp **Lucide** vector icons throughout.

---

## 2. Architecture (Approach 3 — Pre-Trained NASA Core + Optional Studio Retraining)

```text
software_error_prediction_system/
├── models/
│   ├── pretrained_defect_bundle.joblib   # Pre-trained real NASA PROMISE bundle (JM1+KC1+PC1+KC2)
│   └── model_card.json                   # Human-readable dataset provenance & CV benchmark metrics
├── scripts/
│   ├── train_pretrained_model.py         # Offline trainer on real OpenML NASA PROMISE corpus
│   └── process_logo.py                   # Extracts transparent & favicon PNGs from Revcode logo
├── src/
│   ├── data_loader.py                    # Labeled & unlabeled CSV cleaning, schema detection, alignment
│   ├── modeling.py                       # Leak-free imblearn pipelines, StratifiedKFold, threshold & lift
│   ├── explainability.py                 # Exact Global/Local SHAP + What-If refactoring engine
│   ├── code_analyzer.py                  # Radon + AST 21-metric Python analyzer
│   ├── project_scanner.py                # Multi-file (.py / .zip) workspace scanner + sample repository
│   └── pretrained.py                     # Bundle loader, active engine state manager, fallback builder
├── api/
│   ├── __init__.py
│   └── main.py                           # FastAPI REST service (+ serves built frontend dist/ if present)
├── frontend/
│   ├── public/
│   │   ├── revcode-mark.png              # Transparent cropped Revcode R-arrow mark
│   │   └── revcode-badge.png             # Rounded dark-squircle badge variant for favicon/accents
│   └── src/                              # React + TypeScript + Tailwind CSS + Framer Motion + Recharts
└── tests/
    └── test_pipeline.py                  # Pytest suite covering ML core, scanner, pretrained bundle & FastAPI endpoints
```

### Core Technical Rules
1. **Unified ML Scoring:** Across `Analiz`, `Modüller`, Local SHAP, Decision Thresholds, and What-If Simulation, module risk probability is strictly `pipeline.predict_proba(X_aligned)[:, 1]` so every number matches across views. Radon `MI`, function `v(g)` grades (`A-F`), and refactoring tips appear as static-quality telemetry on Python modules.
2. **Custom Model Fallback for Python Scans:** If a user trains and activates a custom model in `Stüdyo` whose features have `< 50%` overlap with the 21 AST-extractable PROMISE metrics, CSV uploads use the custom model while `.py`/`.zip` source scans automatically route to the Revcode NASA Core model with a clear informational notice.
3. **Single-Command Launch:** FastAPI mounts `frontend/dist` when built (while Vite dev server proxies `/api` to `http://127.0.0.1:8000` during development), plus a convenient `start_revcode.bat` / PowerShell launcher.
