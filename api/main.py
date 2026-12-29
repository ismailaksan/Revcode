"""FastAPI application serving Revcode polyglot code analysis, Git process fusion, SHAP, What-If, and Studio APIs."""

from __future__ import annotations

import io
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.code_analyzer import (
    LANGUAGE_VERBOSITY_FACTORS,
    SUPPORTED_CODE_EXTENSIONS,
    PythonStaticAnalysisResult,
    detect_language_from_filename,
)
from src.data_loader import (
    METRIC_DESCRIPTIONS_TR,
    PROMISE_FEATURE_COLUMNS,
    detect_schema_columns,
    generate_synthetic_promise_dataset,
    load_raw_csv,
    prepare_dataset,
    prepare_inference_csv,
)
from src.explainability import (
    build_module_priority_table,
    build_what_if_slider_specs,
    explain_single_module,
    simulate_what_if_risk,
)
from src.git_analyzer import GitFileProcessMetrics, fuse_static_and_git_risk
from src.modeling import (
    ImbalanceStrategy,
    assign_risk_tier,
    compute_effort_aware_curve,
    compute_threshold_tradeoff_table,
    evaluate_at_threshold,
    train_and_compare_models,
)
from src.pretrained import (
    CorpusRepoStat,
    EngineBundle,
    build_engine_bundle_from_suite,
    load_or_create_nasa_core_bundle,
)
from src.project_scanner import (
    SAMPLE_POLYGLOT_PROJECT,
    SAMPLE_REVCODE_PROJECT,
    ScannedCodeProject,
    align_scanned_metrics_to_engine,
    build_sample_polyglot_git_metrics,
    scan_code_sources,
    scan_git_target,
    scan_zip_archive,
)

REPO_ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST_DIR = REPO_ROOT_DIR / "frontend" / "dist"


@dataclass
class ActiveWorkspace:
    """In-memory state of the currently analyzed polyglot code repository, Git target, or metrics CSV."""

    source_label: str
    source_kind: Literal["python_code", "polyglot_code", "metrics_csv"]
    scoring_engine: EngineBundle
    engine_fallback_notice: str | None
    module_ids: pd.Series
    X_aligned: pd.DataFrame
    y_actual: pd.Series | None
    probabilities: np.ndarray
    static_probabilities: np.ndarray
    matched_features: list[str]
    imputed_features: list[str]
    skipped_files: list[str]
    code_details: dict[str, PythonStaticAnalysisResult]
    source_code_map: dict[str, str]
    X_raw_promise: pd.DataFrame | None = None
    X_calibrated_promise: pd.DataFrame | None = None
    languages_map: dict[str, str] = field(default_factory=dict)
    language_percentiles: dict[str, float] = field(default_factory=dict)
    git_metrics_map: dict[str, GitFileProcessMetrics] = field(default_factory=dict)


@dataclass
class StagedStudioDataset:
    """Temporary labeled CSV staged inside Studio before custom training."""

    filename: str
    raw_df: pd.DataFrame


class SettingsPatchRequest(BaseModel):
    """Payload for updating decision threshold, QA budget, active engine, model family, or polyglot/Git normalization."""

    decision_threshold: float | None = Field(default=None, ge=0.05, le=0.95)
    qa_budget_pct: int | None = Field(default=None, ge=5, le=50)
    active_engine_mode: Literal["nasa_core", "custom"] | None = None
    selected_model: str | None = Field(default=None, min_length=2, max_length=64)
    language_normalization: bool | None = None
    git_weight: float | None = Field(default=None, ge=0.0, le=0.60)


class GitAnalyzeRequest(BaseModel):
    """Payload for scanning a remote HTTPS Git repository URL or local directory path."""

    target: str = Field(min_length=1, max_length=512)


class WhatIfRequest(BaseModel):
    """Payload for simulating post-refactoring risk on a single workspace module."""

    row_index: int = Field(ge=0)
    modified_values: dict[str, float]


class StudioTrainRequest(BaseModel):
    """Payload for training a custom defect prediction engine in Revcode Studio."""

    engine_title: str = Field(default="Özel Kurumsal Model", min_length=2, max_length=64)
    target_column: str
    feature_columns: list[str]
    imbalance_strategy: ImbalanceStrategy = "smote"
    n_splits: int = Field(default=5, ge=3, le=10)
    activate_immediately: bool = True


class RevcodeStateStore:
    """Application state manager holding pre-trained NASA core, custom engine, and workspace."""

    def __init__(self) -> None:
        self._nasa_core: EngineBundle | None = None
        self.custom_bundle: EngineBundle | None = None
        self.active_engine_mode: Literal["nasa_core", "custom"] = "nasa_core"
        self.decision_threshold: float = 0.50
        self.qa_budget_pct: int = 20
        self.language_normalization: bool = True
        self.git_weight: float = 0.28
        self.workspace: ActiveWorkspace | None = None
        self.studio_staged: StagedStudioDataset | None = None

    @property
    def nasa_core(self) -> EngineBundle:
        if self._nasa_core is None:
            self._nasa_core = load_or_create_nasa_core_bundle()
        return self._nasa_core

    @property
    def active_bundle(self) -> EngineBundle:
        if self.active_engine_mode == "custom" and self.custom_bundle is not None:
            return self.custom_bundle
        return self.nasa_core

    def set_selected_model(self, model_name: str) -> bool:
        """Switch the active classifier family (`Random Forest`, `XGBoost`, `Logistic Regression`) on the active bundle."""
        if self.active_engine_mode == "custom" and self.custom_bundle is not None:
            if self.custom_bundle.model_name == model_name:
                return False
            self.custom_bundle = self.custom_bundle.with_active_model(model_name)
            return True
        core = self.nasa_core
        if core.model_name == model_name:
            return False
        self._nasa_core = core.with_active_model(model_name)
        return True


store = RevcodeStateStore()

app = FastAPI(
    title="Revcode API",
    description="Polyglot code risk prediction, language calibration, Git process fusion, SHAP, and What-If engine.",
    version="2.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _serialize_engine_payload(bundle: EngineBundle) -> dict[str, Any]:
    """Build complete JSON representation of an EngineBundle at the current threshold & budget."""
    th = store.decision_threshold
    budget = store.qa_budget_pct

    metrics = evaluate_at_threshold(
        y_true=bundle.validation_y,
        y_prob=bundle.validation_oof_probs,
        threshold=th,
    )
    tradeoff_df = compute_threshold_tradeoff_table(
        y_true=bundle.validation_y,
        y_prob=bundle.validation_oof_probs,
        num_points=19,
    )
    effort = compute_effort_aware_curve(
        y_true=bundle.validation_y,
        y_prob=bundle.validation_oof_probs,
    )
    cdf = effort.curve_df
    step_idx = np.unique(np.linspace(0, len(cdf) - 1, min(101, len(cdf)), dtype=int))
    sampled_effort = cdf.iloc[step_idx]

    capture_at_budget = float(
        np.interp(float(budget), cdf["inspected_module_pct"], cdf["captured_defect_pct"])
    )
    lift_at_budget = capture_at_budget / max(float(budget), 1.0)

    roc_series = [
        {
            "model": m_name,
            "points": [{"fpr": x, "tpr": y} for x, y in zip(coords[0], coords[1])],
        }
        for m_name, coords in bundle.roc_curves.items()
    ]
    pr_series = [
        {
            "model": m_name,
            "points": [{"recall": x, "precision": y} for x, y in zip(coords[0], coords[1])],
        }
        for m_name, coords in bundle.pr_curves.items()
    ]

    return {
        "engine_id": bundle.engine_id,
        "engine_title": bundle.engine_title,
        "is_pretrained": bundle.is_pretrained,
        "active_engine_mode": (
            "custom" if (store.active_engine_mode == "custom" and store.custom_bundle is not None) else "nasa_core"
        ),
        "has_custom_engine": store.custom_bundle is not None,
        "custom_engine_title": store.custom_bundle.engine_title if store.custom_bundle else None,
        "trained_at_utc": bundle.trained_at_utc,
        "champion_model": bundle.model_name,
        "cv_winner_model": bundle.champion_model_name or bundle.model_name,
        "available_models": bundle.available_models,
        "imbalance_strategy": bundle.imbalance_strategy,
        "n_splits": bundle.n_splits,
        "feature_columns": bundle.feature_columns,
        "total_training_modules": bundle.total_training_modules,
        "total_defective_modules": bundle.total_defective_modules,
        "base_defect_rate": round(
            bundle.total_defective_modules / max(bundle.total_training_modules, 1), 4
        ),
        "decision_threshold": th,
        "qa_budget_pct": budget,
        "language_normalization": store.language_normalization,
        "git_weight": store.git_weight,
        "supported_extensions": sorted(SUPPORTED_CODE_EXTENSIONS.keys()),
        "corpus_repos": [asdict(r) for r in bundle.corpus_repos],
        "comparison": bundle.comparison_df.round(4).to_dict(orient="records"),
        "threshold_metrics": {
            "threshold": metrics.threshold,
            "accuracy": round(metrics.accuracy, 4),
            "precision": round(metrics.precision, 4),
            "recall": round(metrics.recall, 4),
            "f1": round(metrics.f1, 4),
            "roc_auc": round(metrics.roc_auc, 4),
            "pr_auc": round(metrics.pr_auc, 4),
            "tn": metrics.tn,
            "fp": metrics.fp,
            "fn": metrics.fn,
            "tp": metrics.tp,
        },
        "threshold_tradeoff": tradeoff_df.round(4).to_dict(orient="records"),
        "effort_aware": {
            "capture_at_10_pct": round(effort.capture_at_10_pct, 2),
            "capture_at_20_pct": round(effort.capture_at_20_pct, 2),
            "capture_at_30_pct": round(effort.capture_at_30_pct, 2),
            "capture_at_budget": round(capture_at_budget, 2),
            "lift_at_20_pct": round(effort.lift_at_20_pct, 2),
            "lift_at_budget": round(lift_at_budget, 2),
            "curve": [
                {
                    "inspected_pct": round(float(r["inspected_module_pct"]), 2),
                    "captured_pct": round(float(r["captured_defect_pct"]), 2),
                    "random_pct": round(float(r["random_baseline_pct"]), 2),
                    "ideal_pct": round(float(r["ideal_capture_pct"]), 2),
                    "lift": round(float(r["lift"]), 3),
                }
                for _, r in sampled_effort.iterrows()
            ],
        },
        "roc_curves": roc_series,
        "pr_curves": pr_series,
        "global_shap": bundle.global_shap.importance_df.head(14).round(5).to_dict(orient="records"),
    }


def _serialize_git_meta(gm: GitFileProcessMetrics | None) -> dict[str, Any] | None:
    if gm is None:
        return None
    return {
        "commit_count": gm.commit_count,
        "unique_authors": gm.unique_authors,
        "added_lines": gm.added_lines,
        "deleted_lines": gm.deleted_lines,
        "churn_lines": gm.churn_lines,
        "recent_commits_30d": gm.recent_commits_30d,
        "days_since_last_commit": gm.days_since_last_commit,
        "is_hotspot": gm.is_hotspot,
        "process_risk_pct": round(gm.process_risk_probability * 100.0, 2),
    }


def _serialize_workspace(ws: ActiveWorkspace | None) -> dict[str, Any]:
    """Serialize the analyzed workspace modules, languages, Git hotspots, risk tiers, and summary KPIs."""
    if ws is None:
        return {"has_workspace": False}

    th = store.decision_threshold
    probs = ws.probabilities
    static_probs = ws.static_probabilities
    tiers = assign_risk_tier(probs)
    n_total = len(probs)

    high_cnt = sum(1 for t in tiers if t == "Yüksek")
    med_cnt = sum(1 for t in tiers if t == "Orta")
    low_cnt = sum(1 for t in tiers if t == "Düşük")
    above_th_cnt = int((probs >= th).sum())
    avg_risk_pct = float(np.mean(probs) * 100.0) if n_total > 0 else 0.0

    order = np.argsort(-probs, kind="mergesort")
    modules_payload: list[dict[str, Any]] = []
    lang_buckets: dict[str, list[float]] = {}
    hotspot_cnt = 0

    # Display raw measured LOC/v(g)/effort when available so developers always see true file measurements
    display_df = ws.X_raw_promise if ws.X_raw_promise is not None else ws.X_aligned

    for rank_idx, row_idx_np in enumerate(order, start=1):
        r_idx = int(row_idx_np)
        mod_id = str(ws.module_ids.iloc[r_idx])
        prob = float(probs[r_idx])
        s_prob = float(static_probs[r_idx])
        raw_row = display_df.iloc[r_idx]
        row_metrics = {col: round(float(ws.X_aligned.iloc[r_idx][col]), 3) for col in ws.X_aligned.columns}

        lang = ws.languages_map.get(mod_id) or detect_language_from_filename(mod_id) or "Tablosal"
        lang_buckets.setdefault(lang, []).append(prob * 100.0)
        gm = ws.git_metrics_map.get(mod_id)
        if gm is not None and gm.is_hotspot:
            hotspot_cnt += 1

        item: dict[str, Any] = {
            "rank": rank_idx,
            "row_index": r_idx,
            "module_id": mod_id,
            "language": lang,
            "language_verbosity": float(LANGUAGE_VERBOSITY_FACTORS.get(lang, 1.0)),
            "language_percentile": ws.language_percentiles.get(mod_id),
            "risk_pct": round(prob * 100.0, 2),
            "static_risk_pct": round(s_prob * 100.0, 2),
            "git_risk_pct": round(gm.process_risk_probability * 100.0, 2) if gm is not None else None,
            "is_hotspot": bool(gm.is_hotspot) if gm is not None else False,
            "risk_probability": round(prob, 4),
            "risk_tier": tiers[r_idx],
            "flagged_at_threshold": bool(prob >= th),
            "actual_defect": (
                bool(int(ws.y_actual.iloc[r_idx]) == 1) if ws.y_actual is not None else None
            ),
            "loc": round(float(raw_row.get("loc", 0.0)), 1) if "loc" in raw_row else None,
            "vg": round(float(raw_row.get("v(g)", 0.0)), 1) if "v(g)" in raw_row else None,
            "effort": round(float(raw_row.get("e", 0.0)), 1) if "e" in raw_row else None,
            "metrics": row_metrics,
            "git_meta": _serialize_git_meta(gm),
        }

        if mod_id in ws.code_details:
            cd = ws.code_details[mod_id]
            item["code_meta"] = {
                "maintainability_index": round(cd.maintainability_index, 1),
                "maintainability_rank": cd.maintainability_rank,
                "max_function_cc": int(cd.max_function_cc),
                "function_count": cd.function_count,
                "static_rule_risk_pct": round(cd.rule_risk_probability * 100.0, 1),
            }
        modules_payload.append(item)

    language_breakdown = [
        {
            "language": lang_name,
            "count": len(scores),
            "avg_risk_pct": round(float(np.mean(scores)), 1),
            "verbosity_factor": float(LANGUAGE_VERBOSITY_FACTORS.get(lang_name, 1.0)),
        }
        for lang_name, scores in sorted(lang_buckets.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    ]

    return {
        "has_workspace": True,
        "source_label": ws.source_label,
        "source_kind": ws.source_kind,
        "engine_used_title": ws.scoring_engine.engine_title,
        "engine_used_model": ws.scoring_engine.model_name,
        "engine_fallback_notice": ws.engine_fallback_notice,
        "decision_threshold": th,
        "language_normalization": store.language_normalization,
        "git_weight": store.git_weight,
        "has_git_metrics": len(ws.git_metrics_map) > 0,
        "hotspot_count": hotspot_cnt,
        "language_breakdown": language_breakdown,
        "total_modules": n_total,
        "high_risk_count": high_cnt,
        "medium_risk_count": med_cnt,
        "low_risk_count": low_cnt,
        "flagged_above_threshold_count": above_th_cnt,
        "average_risk_pct": round(avg_risk_pct, 2),
        "matched_feature_count": len(ws.matched_features),
        "total_feature_count": len(ws.scoring_engine.feature_columns),
        "imputed_features": ws.imputed_features,
        "skipped_files": ws.skipped_files,
        "has_ground_truth": ws.y_actual is not None,
        "modules": modules_payload,
    }


def _activate_scanned_code_workspace(
    source_label: str,
    scanned: ScannedCodeProject,
) -> ActiveWorkspace:
    """
    Score polyglot AST metrics using the active engine, applying optional language calibration
    and optional Git process risk fusion.
    """
    X_raw = scanned.X_metrics
    X_cal = scanned.X_calibrated if scanned.X_calibrated is not None else X_raw
    X_selected = X_cal if store.language_normalization else X_raw

    candidate_engine = store.active_bundle
    X_aligned, overlap = align_scanned_metrics_to_engine(
        X_promise=X_selected,
        engine_features=candidate_engine.feature_columns,
        engine_medians=candidate_engine.feature_medians,
    )

    fallback_notice: str | None = None
    if overlap < 0.50 and not candidate_engine.is_pretrained:
        scoring_engine = store.nasa_core
        X_aligned, _ = align_scanned_metrics_to_engine(
            X_promise=X_selected,
            engine_features=scoring_engine.feature_columns,
            engine_medians=scoring_engine.feature_medians,
        )
        fallback_notice = (
            f"Aktif özel modeliniz ({candidate_engine.engine_title}) kaynak koddan çıkarılamayan "
            "sütunlar içerdiği için kod taramasında Revcode NASA Core motoru kullanıldı."
        )
        matched = list(scoring_engine.feature_columns)
        imputed: list[str] = []
    else:
        scoring_engine = candidate_engine
        promise_low = {c.lower() for c in PROMISE_FEATURE_COLUMNS}
        matched = [f for f in scoring_engine.feature_columns if f.lower() in promise_low]
        imputed = [f for f in scoring_engine.feature_columns if f.lower() not in promise_low]

    static_probs = scoring_engine.pipeline.predict_proba(X_aligned)[:, 1]
    mod_list = [str(m) for m in scanned.module_ids]
    fused_probs = fuse_static_and_git_risk(
        static_probabilities=static_probs,
        module_ids=mod_list,
        git_metrics_map=scanned.git_metrics_map,
        git_weight=store.git_weight,
    )

    distinct_langs = set(scanned.languages_map.values())
    kind: Literal["python_code", "polyglot_code"] = (
        "polyglot_code" if (len(distinct_langs) > 1 or (distinct_langs and distinct_langs != {"Python"})) else "python_code"
    )

    ws = ActiveWorkspace(
        source_label=source_label,
        source_kind=kind,
        scoring_engine=scoring_engine,
        engine_fallback_notice=fallback_notice,
        module_ids=scanned.module_ids,
        X_aligned=X_aligned,
        y_actual=None,
        probabilities=fused_probs,
        static_probabilities=static_probs,
        matched_features=matched,
        imputed_features=imputed,
        skipped_files=scanned.skipped_files,
        code_details=scanned.code_details,
        source_code_map=scanned.source_code_map,
        X_raw_promise=X_raw,
        X_calibrated_promise=X_cal,
        languages_map=dict(scanned.languages_map),
        language_percentiles=dict(scanned.language_percentiles),
        git_metrics_map=dict(scanned.git_metrics_map),
    )
    store.workspace = ws
    return ws


def _rescore_workspace_if_compatible() -> None:
    """Re-run predictions on the loaded workspace when engine, language normalization, or Git weight changes."""
    ws = store.workspace
    if ws is None:
        return

    if ws.source_kind in ("python_code", "polyglot_code") and ws.X_raw_promise is not None:
        reconstructed = ScannedCodeProject(
            X_metrics=ws.X_raw_promise,
            X_calibrated=ws.X_calibrated_promise if ws.X_calibrated_promise is not None else ws.X_raw_promise,
            module_ids=ws.module_ids,
            code_details=ws.code_details,
            source_code_map=ws.source_code_map,
            skipped_files=ws.skipped_files,
            languages_map=ws.languages_map,
            language_percentiles=ws.language_percentiles,
            git_metrics_map=ws.git_metrics_map,
        )
        _activate_scanned_code_workspace(source_label=ws.source_label, scanned=reconstructed)
    else:
        target_engine = store.active_bundle
        try:
            inf = prepare_inference_csv(
                raw_df=ws.X_aligned,
                expected_features=target_engine.feature_columns,
                feature_medians=target_engine.feature_medians,
            )
            ws.scoring_engine = target_engine
            ws.X_aligned = inf.X_aligned
            ws.matched_features = inf.matched_features
            ws.imputed_features = inf.imputed_features
            probs = target_engine.pipeline.predict_proba(inf.X_aligned)[:, 1]
            ws.static_probabilities = probs
            ws.probabilities = probs
            ws.engine_fallback_notice = None
        except ValueError:
            ws.engine_fallback_notice = (
                "Mevcut CSV tablosu yeni seçilen modelin sütun şemasıyla eşleşmediği için önceki skorlar korundu."
            )


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """Liveness check endpoint."""
    return {"status": "ok", "brand": "Revcode"}


@app.get("/api/engine")
def get_active_engine() -> dict[str, Any]:
    """Return active prediction engine card, validation curves, and threshold/effort metrics."""
    return _serialize_engine_payload(store.active_bundle)


@app.patch("/api/settings")
def update_settings(payload: SettingsPatchRequest) -> dict[str, Any]:
    """Update decision threshold, QA budget, active engine, language normalization, or Git fusion weight."""
    rescore_needed = False
    if payload.decision_threshold is not None:
        store.decision_threshold = round(float(payload.decision_threshold), 2)
    if payload.qa_budget_pct is not None:
        store.qa_budget_pct = int(payload.qa_budget_pct)
    if payload.language_normalization is not None and payload.language_normalization != store.language_normalization:
        store.language_normalization = bool(payload.language_normalization)
        rescore_needed = True
    if payload.git_weight is not None and abs(payload.git_weight - store.git_weight) > 1e-4:
        store.git_weight = round(float(payload.git_weight), 2)
        rescore_needed = True
    if payload.active_engine_mode is not None:
        if payload.active_engine_mode == "custom" and store.custom_bundle is None:
            raise HTTPException(status_code=400, detail="Henüz eğitilmiş özel bir model bulunmuyor.")
        if store.active_engine_mode != payload.active_engine_mode:
            store.active_engine_mode = payload.active_engine_mode
            rescore_needed = True

    if payload.selected_model is not None:
        try:
            if store.set_selected_model(payload.selected_model.strip()):
                rescore_needed = True
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if rescore_needed:
        _rescore_workspace_if_compatible()

    return {
        "engine": _serialize_engine_payload(store.active_bundle),
        "workspace": _serialize_workspace(store.workspace),
    }


@app.get("/api/workspace")
def get_workspace() -> dict[str, Any]:
    """Return currently analyzed project or CSV modules."""
    return _serialize_workspace(store.workspace)


@app.delete("/api/workspace")
def clear_workspace() -> dict[str, Any]:
    """Clear active workspace back to empty dropzone state."""
    store.workspace = None
    return {"has_workspace": False}


@app.post("/api/analyze/sample-project")
def analyze_sample_python_project() -> dict[str, Any]:
    """Scan the built-in 6-module Python e-commerce project."""
    scanned = scan_code_sources(list(SAMPLE_REVCODE_PROJECT.items()))
    ws = _activate_scanned_code_workspace(
        source_label="revcode-commerce-core (6 Python Modülü)",
        scanned=scanned,
    )
    return _serialize_workspace(ws)


@app.post("/api/analyze/sample-polyglot")
def analyze_sample_polyglot_project() -> dict[str, Any]:
    """Scan the built-in 8-module polyglot (Python, C++, TypeScript, Java, Go) + Git history showcase."""
    git_map = build_sample_polyglot_git_metrics()
    scanned = scan_code_sources(
        list(SAMPLE_POLYGLOT_PROJECT.items()),
        git_metrics_map=git_map,
    )
    ws = _activate_scanned_code_workspace(
        source_label="revcode-polyglot-fintech (8 Modül • 5 Dil • Git Geçmişi Dahil)",
        scanned=scanned,
    )
    return _serialize_workspace(ws)


@app.post("/api/analyze/git")
def analyze_git_repository(payload: GitAnalyzeRequest) -> dict[str, Any]:
    """Scan a remote HTTPS Git repository URL or a local project folder (with automatic `.` repo shortcut)."""
    raw_target = payload.target.strip()
    effective_target = str(REPO_ROOT_DIR) if raw_target in (".", "./", "self", "revcode") else raw_target
    try:
        scanned, label = scan_git_target(effective_target)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    ws = _activate_scanned_code_workspace(source_label=label, scanned=scanned)
    return _serialize_workspace(ws)


@app.post("/api/analyze/sample-csv")
def analyze_sample_metrics_csv() -> dict[str, Any]:
    """Score an unlabeled 60-module release metrics CSV against the active engine."""
    target_engine = store.nasa_core
    sample_df = generate_synthetic_promise_dataset(n_samples=60, random_state=77).drop(columns=["defects"])
    sample_df["module_id"] = [f"core/service_mod_{i:02d}.c" for i in range(1, len(sample_df) + 1)]

    active_eng = store.active_bundle
    try:
        inf = prepare_inference_csv(
            raw_df=sample_df,
            expected_features=active_eng.feature_columns,
            feature_medians=active_eng.feature_medians,
        )
        scoring_eng = active_eng
        notice = None
    except ValueError:
        inf = prepare_inference_csv(
            raw_df=sample_df,
            expected_features=target_engine.feature_columns,
            feature_medians=target_engine.feature_medians,
        )
        scoring_eng = target_engine
        notice = "Örnek PROMISE CSV tablosu Revcode NASA Core motoru ile analiz edildi."

    probs = scoring_eng.pipeline.predict_proba(inf.X_aligned)[:, 1]
    ws = ActiveWorkspace(
        source_label="release_v2.4_metrics.csv (60 Modül)",
        source_kind="metrics_csv",
        scoring_engine=scoring_eng,
        engine_fallback_notice=notice,
        module_ids=inf.module_ids,
        X_aligned=inf.X_aligned,
        y_actual=None,
        probabilities=probs,
        static_probabilities=probs,
        matched_features=inf.matched_features,
        imputed_features=inf.imputed_features,
        skipped_files=[],
        code_details={},
        source_code_map={},
    )
    store.workspace = ws
    return _serialize_workspace(ws)


@app.post("/api/analyze/code")
async def analyze_uploaded_code(files: list[UploadFile] = File(...)) -> dict[str, Any]:
    """Analyze single/multiple polyglot source files (.py, .cpp, .ts, .java, .go, .cs, ...) or a .zip archive."""
    if not files:
        raise HTTPException(status_code=400, detail="Lütfen en az bir kaynak kod veya .zip dosyası yükleyin.")

    try:
        if len(files) == 1 and (files[0].filename or "").lower().endswith(".zip"):
            raw_zip = await files[0].read()
            scanned = scan_zip_archive(raw_zip)
            langs = sorted(set(scanned.languages_map.values()))
            lang_desc = langs[0] if len(langs) == 1 else f"{len(langs)} Dil"
            git_suffix = " • Git Geçmişi Dahil" if scanned.git_metrics_map else ""
            label = f"{files[0].filename} ({len(scanned.module_ids)} modül • {lang_desc}{git_suffix})"
        else:
            code_pairs: list[tuple[str, str]] = []
            merged_git: dict[str, GitFileProcessMetrics] = {}
            for uf in files:
                fname = uf.filename or "module.py"
                if fname.lower().endswith(".zip"):
                    raw_zip = await uf.read()
                    zip_scanned = scan_zip_archive(raw_zip)
                    merged_git.update(zip_scanned.git_metrics_map)
                    for m_id, src in zip_scanned.source_code_map.items():
                        code_pairs.append((m_id, src))
                elif detect_language_from_filename(fname) is not None:
                    content = (await uf.read()).decode("utf-8", errors="replace")
                    code_pairs.append((fname, content))
            if not code_pairs:
                raise ValueError(
                    "Desteklenen bir kaynak kod dosyası (.py, .c, .cpp, .h, .java, .ts, .tsx, .js, .go, .cs, .rs, .kt, .php, .rb) veya .zip bulunamadı."
                )
            scanned = scan_code_sources(code_pairs, git_metrics_map=merged_git)
            langs = sorted(set(scanned.languages_map.values()))
            label = (
                files[0].filename or "module"
                if len(code_pairs) == 1
                else f"{len(code_pairs)} Modül ({', '.join(langs[:3])})"
            )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    ws = _activate_scanned_code_workspace(source_label=label, scanned=scanned)
    return _serialize_workspace(ws)


@app.post("/api/analyze/csv")
async def analyze_uploaded_metrics_csv(file: UploadFile = File(...)) -> dict[str, Any]:
    """Analyze an uploaded software metrics CSV (unlabeled or labeled) with the active engine."""
    raw_bytes = await file.read()
    try:
        raw_df = load_raw_csv(io.BytesIO(raw_bytes))
        engine = store.active_bundle
        inf = prepare_inference_csv(
            raw_df=raw_df,
            expected_features=engine.feature_columns,
            feature_medians=engine.feature_medians,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    probs = engine.pipeline.predict_proba(inf.X_aligned)[:, 1]
    ws = ActiveWorkspace(
        source_label=file.filename or "metrics.csv",
        source_kind="metrics_csv",
        scoring_engine=engine,
        engine_fallback_notice=None,
        module_ids=inf.module_ids,
        X_aligned=inf.X_aligned,
        y_actual=inf.y_actual,
        probabilities=probs,
        static_probabilities=probs,
        matched_features=inf.matched_features,
        imputed_features=inf.imputed_features,
        skipped_files=[],
        code_details={},
        source_code_map={},
    )
    store.workspace = ws
    return _serialize_workspace(ws)


@app.get("/api/workspace/export-csv")
def export_workspace_priority_csv(only_above_threshold: bool = False) -> StreamingResponse:
    """Download UTF-8 BOM QA prioritization list (all modules or only modules above active decision threshold)."""
    ws = store.workspace
    if ws is None:
        raise HTTPException(status_code=404, detail="Dışa aktarılacak aktif analiz bulunamadı.")

    display_X = ws.X_raw_promise if ws.X_raw_promise is not None else ws.X_aligned
    table = build_module_priority_table(
        module_ids=ws.module_ids,
        X=display_X,
        y_true=ws.y_actual,
        probabilities=ws.probabilities,
        decision_threshold=store.decision_threshold,
    )

    if ws.languages_map:
        langs_col = [ws.languages_map.get(str(ws.module_ids.iloc[int(r)]), "Tablosal") for r in table["row_index"]]
        table.insert(2, "Dil", langs_col)

    if ws.git_metrics_map:
        static_col = [round(float(ws.static_probabilities[int(r)]) * 100.0, 2) for r in table["row_index"]]
        git_risk_col = []
        commits_col = []
        churn_col = []
        authors_col = []
        for r in table["row_index"]:
            m_id = str(ws.module_ids.iloc[int(r)])
            gm = ws.git_metrics_map.get(m_id)
            git_risk_col.append(round(gm.process_risk_probability * 100.0, 2) if gm else 0.0)
            commits_col.append(gm.commit_count if gm else 0)
            churn_col.append(gm.churn_lines if gm else 0)
            authors_col.append(gm.unique_authors if gm else 0)

        insert_pos = 4 if ws.languages_map else 3
        table.insert(insert_pos, "Statik ML Riski (%)", static_col)
        table.insert(insert_pos + 1, "Git Süreç Riski (%)", git_risk_col)
        table.insert(insert_pos + 2, "Git Commit", commits_col)
        table.insert(insert_pos + 3, "Git Churn (Satır)", churn_col)
        table.insert(insert_pos + 4, "Git Geliştirici", authors_col)

    if only_above_threshold:
        table = table[table["Tahmin (Eşik)"] == "Eşik Üstü"].copy().reset_index(drop=True)
        table["Öncelik Sırası"] = np.arange(1, len(table) + 1)
        filename = "revcode_esik_ustu_qa_listesi.csv"
    else:
        filename = "revcode_qa_oncelik_listesi.csv"

    table = table.drop(columns=["row_index"])
    csv_bytes = table.to_csv(index=False).encode("utf-8-sig")
    return StreamingResponse(
        io.BytesIO(csv_bytes),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/workspace/modules/{row_index}")
def get_module_explainability_detail(row_index: int) -> dict[str, Any]:
    """Return Local SHAP breakdown, What-If slider specifications, language calibration, and Git process details."""
    ws = store.workspace
    if ws is None:
        raise HTTPException(status_code=404, detail="Aktif çalışma alanı bulunamadı.")
    if row_index < 0 or row_index >= len(ws.X_aligned):
        raise HTTPException(status_code=404, detail="Geçersiz modül indeksi.")

    engine = ws.scoring_engine
    mod_id = str(ws.module_ids.iloc[row_index])
    lang = ws.languages_map.get(mod_id) or detect_language_from_filename(mod_id) or "Tablosal"
    gm = ws.git_metrics_map.get(mod_id)

    combined_ref = pd.concat([ws.X_aligned.iloc[[row_index]], engine.reference_X], ignore_index=True)

    local_shap = explain_single_module(
        pipeline=engine.pipeline,
        X_reference=combined_ref,
        module_row_index=0,
        module_id=mod_id,
    )

    ref_with_target = pd.concat([ws.X_aligned.iloc[[row_index]], engine.reference_X], ignore_index=True)
    y_with_target = pd.concat([pd.Series([0]), engine.reference_y], ignore_index=True)
    slider_specs = build_what_if_slider_specs(
        X=ref_with_target,
        y=y_with_target,
        global_importance_df=engine.global_shap.importance_df,
        module_row_index=0,
        top_k=5,
    )

    code_detail_payload: dict[str, Any] | None = None
    if mod_id in ws.code_details:
        cd = ws.code_details[mod_id]
        code_detail_payload = {
            "language": cd.language,
            "language_verbosity": cd.language_verbosity,
            "maintainability_index": round(cd.maintainability_index, 1),
            "maintainability_rank": cd.maintainability_rank,
            "max_function_cc": int(cd.max_function_cc),
            "avg_function_cc": round(cd.avg_function_cc, 2),
            "function_count": cd.function_count,
            "static_rule_risk_pct": round(cd.rule_risk_probability * 100.0, 1),
            "functions": cd.functions_df.to_dict(orient="records"),
            "recommendations": cd.recommendations_tr,
            "source_code": ws.source_code_map.get(mod_id, ""),
        }

    prob = float(ws.probabilities[row_index])
    s_prob = float(ws.static_probabilities[row_index])
    raw_df = ws.X_raw_promise if ws.X_raw_promise is not None else ws.X_aligned

    return {
        "row_index": row_index,
        "module_id": mod_id,
        "language": lang,
        "language_verbosity": float(LANGUAGE_VERBOSITY_FACTORS.get(lang, 1.0)),
        "language_percentile": ws.language_percentiles.get(mod_id),
        "language_normalization_active": store.language_normalization,
        "risk_pct": round(prob * 100.0, 2),
        "static_risk_pct": round(s_prob * 100.0, 2),
        "git_risk_pct": round(gm.process_risk_probability * 100.0, 2) if gm is not None else None,
        "git_meta": _serialize_git_meta(gm),
        "risk_tier": assign_risk_tier([prob])[0],
        "base_value": round(local_shap.base_value, 4),
        "local_shap": local_shap.contributions_df.head(10).round(5).to_dict(orient="records"),
        "what_if_sliders": [asdict(s) for s in slider_specs],
        "all_metrics": [
            {
                "feature": col,
                "description_tr": METRIC_DESCRIPTIONS_TR.get(col, col),
                "value": round(float(ws.X_aligned.iloc[row_index][col]), 4),
                "raw_value": round(float(raw_df.iloc[row_index][col]), 4) if col in raw_df.columns else round(float(ws.X_aligned.iloc[row_index][col]), 4),
                "clean_median": round(float(engine.clean_medians.get(col, 0.0)), 4),
            }
            for col in ws.X_aligned.columns
        ],
        "code_detail": code_detail_payload,
    }


@app.post("/api/workspace/what-if")
def run_what_if_simulation(payload: WhatIfRequest) -> dict[str, Any]:
    """Simulate real-time defect probability change under refactored metric values (preserving Git process fusion)."""
    ws = store.workspace
    if ws is None:
        raise HTTPException(status_code=404, detail="Aktif çalışma alanı bulunamadı.")
    if payload.row_index < 0 or payload.row_index >= len(ws.X_aligned):
        raise HTTPException(status_code=404, detail="Geçersiz modül indeksi.")

    res = simulate_what_if_risk(
        pipeline=ws.scoring_engine.pipeline,
        baseline_row=ws.X_aligned.iloc[payload.row_index],
        modified_values=payload.modified_values,
    )

    mod_id = str(ws.module_ids.iloc[payload.row_index])
    gm = ws.git_metrics_map.get(mod_id)
    if gm is not None and gm.commit_count > 0:
        w = float(np.clip(store.git_weight, 0.0, 0.60))
        orig_prob = float(np.clip((1.0 - w) * res.original_probability + w * gm.process_risk_probability, 0.01, 0.99))
        sim_prob = float(np.clip((1.0 - w) * res.simulated_probability + w * gm.process_risk_probability, 0.01, 0.99))
        abs_delta = sim_prob - orig_prob
        rel_delta_pct = (abs_delta / orig_prob * 100.0) if orig_prob > 1e-9 else 0.0
        orig_tier = assign_risk_tier([orig_prob])[0]
        sim_tier = assign_risk_tier([sim_prob])[0]
    else:
        orig_prob = res.original_probability
        sim_prob = res.simulated_probability
        abs_delta = res.absolute_delta
        rel_delta_pct = res.relative_delta_pct
        orig_tier = res.original_risk_tier
        sim_tier = res.simulated_risk_tier

    return {
        "original_pct": round(orig_prob * 100.0, 2),
        "simulated_pct": round(sim_prob * 100.0, 2),
        "delta_pct_pts": round(abs_delta * 100.0, 2),
        "relative_delta_pct": round(rel_delta_pct, 1),
        "original_tier": orig_tier,
        "simulated_tier": sim_tier,
        "comparison": res.comparison_df.to_dict(orient="records"),
    }


@app.post("/api/studio/inspect-csv")
async def studio_inspect_training_csv(file: UploadFile = File(...)) -> dict[str, Any]:
    """Stage a labeled historical CSV in Revcode Studio and return auto-detected schema."""
    raw_bytes = await file.read()
    try:
        raw_df = load_raw_csv(io.BytesIO(raw_bytes))
        suggested_target, suggested_features, detected_id = detect_schema_columns(raw_df)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"CSV okunamadı: {exc}") from exc

    fname = file.filename or "custom_training.csv"
    store.studio_staged = StagedStudioDataset(filename=fname, raw_df=raw_df)

    return {
        "filename": fname,
        "row_count": len(raw_df),
        "columns": list(raw_df.columns),
        "suggested_target": suggested_target,
        "suggested_features": suggested_features,
        "detected_id_column": detected_id,
        "preview": raw_df.head(6).fillna("").astype(str).to_dict(orient="records"),
    }


@app.post("/api/studio/train")
def studio_train_custom_engine(payload: StudioTrainRequest) -> dict[str, Any]:
    """Train and cross-validate LR, RF, and XGBoost on the staged Studio CSV."""
    staged = store.studio_staged
    if staged is None:
        raise HTTPException(
            status_code=400,
            detail="Önce Stüdyo'ya etiketli bir eğitim CSV dosyası yükleyin.",
        )

    try:
        _, _, auto_id = detect_schema_columns(staged.raw_df)
        prepared = prepare_dataset(
            raw_df=staged.raw_df,
            target_column=payload.target_column,
            feature_columns=payload.feature_columns,
            id_column=auto_id,
        )
        suite = train_and_compare_models(
            X=prepared.X,
            y=prepared.y,
            imbalance_strategy=payload.imbalance_strategy,
            n_splits=payload.n_splits,
            random_state=42,
        )
        repo_stat = CorpusRepoStat(
            name=staged.filename,
            description_tr="Stüdyo üzerinden yüklenen özel kurumsal veri seti",
            raw_rows=prepared.cleaning_report.initial_rows,
            clean_rows=prepared.cleaning_report.final_rows,
            defect_count=prepared.defect_count,
            defect_rate=round(prepared.defect_rate, 4),
        )
        custom_bundle = build_engine_bundle_from_suite(
            suite=suite,
            X=prepared.X,
            y=prepared.y,
            engine_id="custom_studio_engine",
            engine_title=payload.engine_title.strip(),
            is_pretrained=False,
            corpus_repos=[repo_stat],
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    store.custom_bundle = custom_bundle
    if payload.activate_immediately:
        store.active_engine_mode = "custom"
        _rescore_workspace_if_compatible()

    return {
        "trained_engine": _serialize_engine_payload(custom_bundle),
        "active_engine": _serialize_engine_payload(store.active_bundle),
        "workspace": _serialize_workspace(store.workspace),
    }


# Serve compiled React SPA when frontend/dist exists
if FRONTEND_DIST_DIR.exists() and (FRONTEND_DIST_DIR / "index.html").exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    def serve_react_spa(full_path: str) -> FileResponse:
        candidate = (FRONTEND_DIST_DIR / full_path).resolve()
        if full_path and candidate.is_file() and FRONTEND_DIST_DIR.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST_DIR / "index.html")
