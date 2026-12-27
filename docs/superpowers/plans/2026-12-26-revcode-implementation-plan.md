# Revcode Full-Stack Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transform the project into **Revcode**, a clean white minimalist, animated React + FastAPI code risk intelligence platform powered out-of-the-box by a model pre-trained on ~14.6K real NASA PROMISE modules, with multi-file `.py`/`.zip` and unlabeled `.csv` scanning plus an optional custom model training studio.

**Architecture:** Pure Python ML/SHAP/Radon domain modules under `src/` power a stateless-friendly `FastAPI` server (`api/main.py`) managing the active prediction engine (bundled real-NASA `.joblib` model by default, hot-swappable with custom user-trained models) and active analyzed workspace. A Vite + React + TypeScript + Tailwind CSS + Framer Motion + Recharts SPA (`frontend/`) renders the four product views (`Analiz`, `Modüller`, `Model & Kalibrasyon`, `Stüdyo`) and builds into `frontend/dist` for single-port serving as well as Vite dev mode.

**Tech Stack:** Python 3.13, FastAPI, Uvicorn, scikit-learn, imbalanced-learn, XGBoost, SHAP, Radon, Joblib, Pillow, Pytest, React 19, TypeScript, Vite, Tailwind CSS v4, Framer Motion, Recharts, Lucide React.

**Spec:** `docs/superpowers/specs/2026-12-26-pretrained-defect-prediction-design.md`

## Global Constraints
- UI language strictly Turkish; code, identifiers, types, and comments strictly English.
- Brand name is **Revcode**; zero academic/homework titles (*"Yazılım Hata Tahmin ve Kod Risk Analitiği Sistemi"* etc. forbidden).
- Clean white & slate minimalist theme (`#F8FAFC` canvas, `#FFFFFF` cards, WCAG AA `>= 4.5:1` contrast), fluid Framer Motion animations (`prefers-reduced-motion` respected), subtle Revcode logo placement, zero emojis as UI icons.

## Review Focus
1. **Unlabeled partial CSV upload** (e.g., user uploads CSV with 8 PROMISE columns and no `defects` column): fills missing PROMISE columns with training medians, reports matched feature ratio, and never errors on missing target.
2. **Corrupt or non-Python `.zip` upload** (e.g., zip containing only `.txt` or `__pycache__` or a file with `SyntaxError`): skips invalid files cleanly with warnings or returns HTTP 400 with a clear Turkish validation message when zero valid `.py` modules exist.
3. **Custom non-PROMISE model active during `.py` scan**: falls back cleanly to bundled NASA Core model with `engine_fallback_notice` instead of crashing on missing custom columns.
4. **Real NASA OpenML deduplication**: raw `JM1` contains duplicate rows and `?` missing values; training script must clean and deduplicate before `StratifiedKFold` so validation metrics have zero train-test leakage.
5. **Logo rendering on white surfaces**: black square background of uploaded `.webp` must be cleanly converted to transparent alpha around the cyan-blue-violet `R` mark so no harsh black rectangle clutters the white navbar.

---

### Task 1: Real NASA PROMISE Pre-Trained Bundle & Offline Trainer
- Create `src/pretrained.py` (`PretrainedModelBundle`, `load_pretrained_bundle`, `build_bundle_from_dataset`) and `scripts/train_pretrained_model.py` fetching OpenML `1053` (`jm1`), `1067` (`kc1`), `1068` (`pc1`), `1063` (`kc2`), deduplicating, benchmarking `LR / RF / XGBoost`, and saving `models/pretrained_defect_bundle.joblib` + `models/model_card.json`.

### Task 2: Multi-File `.py` / `.zip` Project Scanner & Unlabeled CSV Alignment
- Extend `src/data_loader.py` with `prepare_inference_csv` (supports unlabeled & partial-column CSVs).
- Create `src/project_scanner.py` (`scan_python_sources`, `scan_zip_archive`, `SAMPLE_REVCODE_PROJECT` 6-module realistic Python codebase).

### Task 3: FastAPI Backend (`api/main.py`) & Comprehensive Pytest Suite
- Build REST endpoints for engine status/model card, threshold & effort-aware evaluation, sample/file/zip/csv workspace analysis, module SHAP + What-If simulation, QA CSV export, and `Stüdyo` custom CSV training + engine switching.
- Verify all ML, scanner, and FastAPI endpoints in `tests/test_pipeline.py` (`pytest -v`).

### Task 4: Revcode Logo Extraction & React + Tailwind + Framer Motion Frontend
- Run `scripts/process_logo.py` (Pillow alpha extraction) to create `frontend/public/revcode-mark.png` and `frontend/public/revcode-badge.png`, visually verifying output.
- Scaffold `frontend/` (React + TypeScript + Vite + Tailwind + Framer Motion + Recharts + Lucide) and implement `Analiz`, `Modüller` (with interactive SHAP + What-If drawer/split inspector), `Model & Kalibrasyon`, and `Stüdyo`.

### Task 5: Production Build Integration & Live Browser Visual Verification
- Run `npm run build`, mount static SPA in FastAPI (`http://localhost:8000`), run `pytest -v`, and inspect all 4 views + animations + logo + charts in the live browser.
