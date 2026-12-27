"""FastAPI application serving Revcode inference, SHAP explainability, What-If, and Studio APIs."""

from __future__ import annotations

import io
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.code_analyzer import PythonStaticAnalysisResult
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
    SAMPLE_REVCODE_PROJECT,
    align_scanned_metrics_to_engine,
    scan_python_sources,
    scan_zip_archive,
)

FRONTEND_DIST_DIR = Path(__file__).resolve().parent.parent / "frontend" / "dist"


@dataclass
class ActiveWorkspace:
    """In-memory state of the currently analyzed code repository or metrics CSV."""

    source_label: str
    source_kind: Literal["python_code", "metrics_csv"]
    scoring_engine: EngineBundle
    engine_fallback_notice: str | None
    module_ids: pd.Series
    X_aligned: pd.DataFrame
    y_actual: pd.Series | None
    probabilities: np.ndarray
    matched_features: list[str]
    imputed_features: list[str]
    skipped_files: list[str]
    code_details: dict[str, PythonStaticAnalysisResult]
    source_code_map: dict[str, str]


@dataclass
class StagedStudioDataset:
    """Temporary labeled CSV staged inside Studio before custom training."""

    filename: str
    raw_df: pd.DataFrame


class SettingsPatchRequest(BaseModel):
    """Payload for updating decision threshold, QA budget, or active prediction engine."""

    decision_threshold: float | None = Field(default=None, ge=0.05, le=0.95)
    qa_budget_pct: int | None = Field(default=None, ge=5, le=50)
    active_engine_mode: Literal["nasa_core", "custom"] | None = None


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


store = RevcodeStateStore()

app = FastAPI(
    title="Revcode API",
    description="Code risk prediction, SHAP explainability, and What-If refactoring engine.",
    version="2.0.0",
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


def _serialize_workspace(ws: ActiveWorkspace | None) -> dict[str, Any]:
    """Serialize the analyzed workspace modules, risk tiers, and summary KPIs."""
    if ws is None:
        return {"has_workspace": False}

    th = store.decision_threshold
    probs = ws.probabilities
    tiers = assign_risk_tier(probs)
    n_total = len(probs)

    high_cnt = sum(1 for t in tiers if t == "Yüksek")
    med_cnt = sum(1 for t in tiers if t == "Orta")
    low_cnt = sum(1 for t in tiers if t == "Düşük")
    above_th_cnt = int((probs >= th).sum())
    avg_risk_pct = float(np.mean(probs) * 100.0) if n_total > 0 else 0.0

    order = np.argsort(-probs, kind="mergesort")
    modules_payload: list[dict[str, Any]] = []

    for rank_idx, row_idx_np in enumerate(order, start=1):
        r_idx = int(row_idx_np)
        mod_id = str(ws.module_ids.iloc[r_idx])
        prob = float(probs[r_idx])
        row_metrics = {col: round(float(ws.X_aligned.iloc[r_idx][col]), 3) for col in ws.X_aligned.columns}

        item: dict[str, Any] = {
            "rank": rank_idx,
            "row_index": r_idx,
            "module_id": mod_id,
            "risk_pct": round(prob * 100.0, 2),
            "risk_probability": round(prob, 4),
            "risk_tier": tiers[r_idx],
            "flagged_at_threshold": bool(prob >= th),
            "actual_defect": (
                bool(int(ws.y_actual.iloc[r_idx]) == 1) if ws.y_actual is not None else None
            ),
            "loc": round(float(row_metrics.get("loc", 0.0)), 1) if "loc" in row_metrics else None,
            "vg": round(float(row_metrics.get("v(g)", 0.0)), 1) if "v(g)" in row_metrics else None,
            "effort": round(float(row_metrics.get("e", 0.0)), 1) if "e" in row_metrics else None,
            "metrics": row_metrics,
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

    return {
        "has_workspace": True,
        "source_label": ws.source_label,
        "source_kind": ws.source_kind,
        "engine_used_title": ws.scoring_engine.engine_title,
        "engine_used_model": ws.scoring_engine.model_name,
        "engine_fallback_notice": ws.engine_fallback_notice,
        "decision_threshold": th,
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


def _activate_code_scan_workspace(
    source_label: str,
    X_promise: pd.DataFrame,
    module_ids: pd.Series,
    code_details: dict[str, PythonStaticAnalysisResult],
    source_code_map: dict[str, str],
    skipped_files: list[str],
) -> ActiveWorkspace:
    """Score extracted Python AST metrics using the active engine (with <50% custom fallback)."""
    candidate_engine = store.active_bundle
    X_aligned, overlap = align_scanned_metrics_to_engine(
        X_promise=X_promise,
        engine_features=candidate_engine.feature_columns,
        engine_medians=candidate_engine.feature_medians,
    )

    fallback_notice: str | None = None
    if overlap < 0.50 and not candidate_engine.is_pretrained:
        scoring_engine = store.nasa_core
        X_aligned, _ = align_scanned_metrics_to_engine(
            X_promise=X_promise,
            engine_features=scoring_engine.feature_columns,
            engine_medians=scoring_engine.feature_medians,
        )
        fallback_notice = (
            f"Aktif özel modeliniz ({candidate_engine.engine_title}) kaynak koddan çıkarılamayan "
            "sütunlar içerdiği için Python kod taramasında Revcode NASA Core motoru kullanıldı."
        )
        matched = list(scoring_engine.feature_columns)
        imputed: list[str] = []
    else:
        scoring_engine = candidate_engine
        promise_low = {c.lower() for c in PROMISE_FEATURE_COLUMNS}
        matched = [f for f in scoring_engine.feature_columns if f.lower() in promise_low]
        imputed = [f for f in scoring_engine.feature_columns if f.lower() not in promise_low]

    probs = scoring_engine.pipeline.predict_proba(X_aligned)[:, 1]

    ws = ActiveWorkspace(
        source_label=source_label,
        source_kind="python_code",
        scoring_engine=scoring_engine,
        engine_fallback_notice=fallback_notice,
        module_ids=module_ids,
        X_aligned=X_aligned,
        y_actual=None,
        probabilities=probs,
        matched_features=matched,
        imputed_features=imputed,
        skipped_files=skipped_files,
        code_details=code_details,
        source_code_map=source_code_map,
    )
    store.workspace = ws
    return ws


def _rescore_workspace_if_compatible() -> None:
    """Re-run predictions on the loaded workspace when the active prediction engine switches."""
    ws = store.workspace
    if ws is None:
        return

    if ws.source_kind == "python_code":
        raw_rows = [
            {col: float(ws.code_details[str(m_id)].promise_metrics[col]) for col in PROMISE_FEATURE_COLUMNS}
            for m_id in ws.module_ids
        ]
        X_promise = pd.DataFrame(raw_rows, columns=PROMISE_FEATURE_COLUMNS)
        _activate_code_scan_workspace(
            source_label=ws.source_label,
            X_promise=X_promise,
            module_ids=ws.module_ids,
            code_details=ws.code_details,
            source_code_map=ws.source_code_map,
            skipped_files=ws.skipped_files,
        )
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
            ws.probabilities = target_engine.pipeline.predict_proba(inf.X_aligned)[:, 1]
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
    """Update decision threshold, QA inspection budget, or switch between NASA Core and Studio model."""
    engine_switched = False
    if payload.decision_threshold is not None:
        store.decision_threshold = round(float(payload.decision_threshold), 2)
    if payload.qa_budget_pct is not None:
        store.qa_budget_pct = int(payload.qa_budget_pct)
    if payload.active_engine_mode is not None:
        if payload.active_engine_mode == "custom" and store.custom_bundle is None:
            raise HTTPException(status_code=400, detail="Henüz eğitilmiş özel bir model bulunmuyor.")
        if store.active_engine_mode != payload.active_engine_mode:
            store.active_engine_mode = payload.active_engine_mode
            engine_switched = True

    if engine_switched:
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
    """Scan the built-in 6-module Python e-commerce project for instant portfolio demonstration."""
    scanned = scan_python_sources(list(SAMPLE_REVCODE_PROJECT.items()))
    ws = _activate_code_scan_workspace(
        source_label="revcode-commerce-core (6 Python Modülü)",
        X_promise=scanned.X_metrics,
        module_ids=scanned.module_ids,
        code_details=scanned.code_details,
        source_code_map=scanned.source_code_map,
        skipped_files=scanned.skipped_files,
    )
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
    """Analyze single/multiple .py files or a .zip project archive."""
    if not files:
        raise HTTPException(status_code=400, detail="Lütfen en az bir .py veya .zip dosyası yükleyin.")

    try:
        if len(files) == 1 and (files[0].filename or "").lower().endswith(".zip"):
            raw_zip = await files[0].read()
            scanned = scan_zip_archive(raw_zip)
            label = f"{files[0].filename} ({len(scanned.module_ids)} Python modülü)"
        else:
            py_pairs: list[tuple[str, str]] = []
            for uf in files:
                fname = uf.filename or "module.py"
                if fname.lower().endswith(".zip"):
                    raw_zip = await uf.read()
                    zip_scanned = scan_zip_archive(raw_zip)
                    for m_id, src in zip_scanned.source_code_map.items():
                        py_pairs.append((m_id, src))
                elif fname.lower().endswith(".py"):
                    content = (await uf.read()).decode("utf-8", errors="replace")
                    py_pairs.append((fname, content))
            if not py_pairs:
                raise ValueError("Yüklenen dosyalar arasında .py veya .zip uzantılı kaynak bulunamadı.")
            scanned = scan_python_sources(py_pairs)
            label = (
                files[0].filename or "module.py"
                if len(py_pairs) == 1
                else f"{len(py_pairs)} Python Modülü"
            )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    ws = _activate_code_scan_workspace(
        source_label=label,
        X_promise=scanned.X_metrics,
        module_ids=scanned.module_ids,
        code_details=scanned.code_details,
        source_code_map=scanned.source_code_map,
        skipped_files=scanned.skipped_files,
    )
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
        matched_features=inf.matched_features,
        imputed_features=inf.imputed_features,
        skipped_files=[],
        code_details={},
        source_code_map={},
    )
    store.workspace = ws
    return _serialize_workspace(ws)


@app.get("/api/workspace/export-csv")
def export_workspace_priority_csv() -> StreamingResponse:
    """Download UTF-8 BOM QA prioritization list for Excel and issue trackers."""
    ws = store.workspace
    if ws is None:
        raise HTTPException(status_code=404, detail="Dışa aktarılacak aktif analiz bulunamadı.")

    table = build_module_priority_table(
        module_ids=ws.module_ids,
        X=ws.X_aligned,
        y_true=ws.y_actual,
        probabilities=ws.probabilities,
        decision_threshold=store.decision_threshold,
    ).drop(columns=["row_index"])

    csv_bytes = table.to_csv(index=False).encode("utf-8-sig")
    return StreamingResponse(
        io.BytesIO(csv_bytes),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="revcode_qa_oncelik_listesi.csv"'},
    )


@app.get("/api/workspace/modules/{row_index}")
def get_module_explainability_detail(row_index: int) -> dict[str, Any]:
    """Return Local SHAP breakdown, What-If slider specifications, and static code details."""
    ws = store.workspace
    if ws is None:
        raise HTTPException(status_code=404, detail="Aktif çalışma alanı bulunamadı.")
    if row_index < 0 or row_index >= len(ws.X_aligned):
        raise HTTPException(status_code=404, detail="Geçersiz modül indeksi.")

    engine = ws.scoring_engine
    mod_id = str(ws.module_ids.iloc[row_index])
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
    return {
        "row_index": row_index,
        "module_id": mod_id,
        "risk_pct": round(prob * 100.0, 2),
        "risk_tier": assign_risk_tier([prob])[0],
        "base_value": round(local_shap.base_value, 4),
        "local_shap": local_shap.contributions_df.head(10).round(5).to_dict(orient="records"),
        "what_if_sliders": [asdict(s) for s in slider_specs],
        "all_metrics": [
            {
                "feature": col,
                "description_tr": METRIC_DESCRIPTIONS_TR.get(col, col),
                "value": round(float(ws.X_aligned.iloc[row_index][col]), 4),
                "clean_median": round(float(engine.clean_medians.get(col, 0.0)), 4),
            }
            for col in ws.X_aligned.columns
        ],
        "code_detail": code_detail_payload,
    }


@app.post("/api/workspace/what-if")
def run_what_if_simulation(payload: WhatIfRequest) -> dict[str, Any]:
    """Simulate real-time defect probability change under refactored metric values."""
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
    return {
        "original_pct": round(res.original_probability * 100.0, 2),
        "simulated_pct": round(res.simulated_probability * 100.0, 2),
        "delta_pct_pts": round(res.absolute_delta * 100.0, 2),
        "relative_delta_pct": round(res.relative_delta_pct, 1),
        "original_tier": res.original_risk_tier,
        "simulated_tier": res.simulated_risk_tier,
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
