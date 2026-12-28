"""SHAP global/local explainability and interactive What-If refactoring risk simulator."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

import numpy as np
import pandas as pd
import shap
import xgboost as xgb
from imblearn.pipeline import Pipeline as ImbPipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression

from src.data_loader import METRIC_DESCRIPTIONS_TR
from src.modeling import assign_risk_tier

PREFERRED_ACTIONABLE_METRICS: tuple[str, ...] = (
    "v(g)",
    "loc",
    "branchCount",
    "e",
    "ev(g)",
    "iv(g)",
    "d",
    "v",
    "lOCode",
    "lOComment",
)


@dataclass
class GlobalShapSummary:
    """Global feature importance derived from SHAP values across evaluated modules."""

    shap_values: np.ndarray
    sampled_features: pd.DataFrame
    sampled_indices: np.ndarray
    base_value: float
    importance_df: pd.DataFrame


@dataclass
class LocalShapExplanation:
    """Single-module local SHAP breakdown explaining why a module received its risk score."""

    module_id: str
    predicted_probability: float
    base_value: float
    contributions_df: pd.DataFrame


@dataclass
class FeatureSliderSpec:
    """Bounds and benchmark statistics for a single What-If simulator metric slider."""

    feature: str
    description_tr: str
    current_value: float
    min_value: float
    max_value: float
    clean_median: float
    step: float
    is_integer: bool


@dataclass
class WhatIfSimulationResult:
    """Comparison of baseline vs. post-refactoring defect risk for a simulated module."""

    original_probability: float
    simulated_probability: float
    absolute_delta: float
    relative_delta_pct: float
    original_risk_tier: str
    simulated_risk_tier: str
    comparison_df: pd.DataFrame


def build_module_priority_table(
    module_ids: pd.Series,
    X: pd.DataFrame,
    y_true: pd.Series | None,
    probabilities: np.ndarray,
    decision_threshold: float = 0.50,
) -> pd.DataFrame:
    """Construct a ranked module risk prioritization table for QA planning."""
    probs = np.asarray(probabilities, dtype=float)
    tiers = assign_risk_tier(probs)
    predicted_flag = (probs >= decision_threshold).astype(int)

    table = pd.DataFrame(
        {
            "row_index": np.arange(len(X), dtype=int),
            "Modül ID": module_ids.astype(str).to_numpy(),
            "Risk Olasılığı (%)": np.round(probs * 100.0, 2),
            "Risk Seviyesi": tiers,
            "Tahmin (Eşik)": np.where(predicted_flag == 1, "Eşik Üstü", "Temiz"),
        }
    )

    if y_true is not None:
        y_arr = np.asarray(y_true, dtype=int)
        table["Gerçek Durum"] = np.where(y_arr == 1, "Hatalı", "Temiz")

    # Append all feature metrics for inspection and CSV export
    for col in X.columns:
        table[col] = X[col].to_numpy()

    table = table.sort_values(by="Risk Olasılığı (%)", ascending=False).reset_index(drop=True)
    table.insert(0, "Öncelik Sırası", np.arange(1, len(table) + 1))
    return table


def _normalize_shap_output(raw_values: object) -> np.ndarray:
    """Normalize SHAP output across binary list, 3D array, and 2D array conventions."""
    if isinstance(raw_values, list):
        arr = np.asarray(raw_values[1] if len(raw_values) > 1 else raw_values[0], dtype=float)
    else:
        arr = np.asarray(raw_values, dtype=float)
        if arr.ndim == 3:
            arr = arr[:, :, 1] if arr.shape[2] > 1 else arr[:, :, 0]
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    return arr


def _normalize_expected_value(expected_val: object) -> float:
    """Extract scalar base value for the positive defect class."""
    if isinstance(expected_val, (list, tuple, np.ndarray)):
        arr = np.asarray(expected_val, dtype=float).ravel()
        if len(arr) > 1:
            return float(arr[1])
        return float(arr[0])
    return float(expected_val)


def _compute_raw_shap_matrix(
    pipeline: ImbPipeline,
    X_eval: pd.DataFrame,
    X_background: pd.DataFrame,
) -> tuple[np.ndarray, float]:
    """
    Compute SHAP values for the positive defect class using the fastest exact explainer.

    Includes native XGBoost TreeSHAP fallback (`pred_contribs=True`) to avoid version-specific
    base_score string parsing issues in XGBoost >= 3.0.
    """
    scaler = pipeline.named_steps["scaler"]
    classifier = pipeline.named_steps["classifier"]

    X_eval_scaled = pd.DataFrame(
        scaler.transform(X_eval),
        columns=X_eval.columns,
        index=X_eval.index,
    )
    X_bg_scaled = pd.DataFrame(
        scaler.transform(X_background),
        columns=X_background.columns,
        index=X_background.index,
    )

    if isinstance(classifier, LogisticRegression):
        explainer = shap.LinearExplainer(classifier, X_bg_scaled)
        shap_vals = _normalize_shap_output(explainer.shap_values(X_eval_scaled))
        base_val = _normalize_expected_value(explainer.expected_value)
        return shap_vals, base_val

    if isinstance(classifier, RandomForestClassifier):
        explainer = shap.TreeExplainer(classifier)
        shap_vals = _normalize_shap_output(explainer.shap_values(X_eval_scaled, check_additivity=False))
        base_val = _normalize_expected_value(explainer.expected_value)
        return shap_vals, base_val

    if isinstance(classifier, xgb.XGBClassifier):
        try:
            explainer = shap.TreeExplainer(classifier)
            shap_vals = _normalize_shap_output(explainer.shap_values(X_eval_scaled, check_additivity=False))
            base_val = _normalize_expected_value(explainer.expected_value)
            return shap_vals, base_val
        except Exception:
            booster = classifier.get_booster()
            dmat = xgb.DMatrix(X_eval_scaled, feature_names=list(X_eval.columns))
            contribs = booster.predict(dmat, pred_contribs=True)
            shap_vals = np.asarray(contribs[:, :-1], dtype=float)
            base_val = float(np.mean(contribs[:, -1]))
            return shap_vals, base_val

    # Generic fallback for arbitrary scikit-learn probabilistic estimators
    bg_summary = shap.sample(X_bg_scaled, min(80, len(X_bg_scaled)), random_state=42)
    explainer = shap.Explainer(lambda data: classifier.predict_proba(data)[:, 1], bg_summary)
    explanation = explainer(X_eval_scaled)
    shap_vals = _normalize_shap_output(explanation.values)
    base_val = _normalize_expected_value(explanation.base_values)
    return shap_vals, base_val


def compute_global_shap(
    pipeline: ImbPipeline,
    X: pd.DataFrame,
    max_samples: int = 600,
    random_state: int = 42,
) -> GlobalShapSummary:
    """Compute global SHAP feature importances across the dataset (or representative sample)."""
    if len(X) > max_samples:
        rng = np.random.default_rng(random_state)
        sampled_idx = np.sort(rng.choice(len(X), size=max_samples, replace=False))
        X_eval = X.iloc[sampled_idx].copy()
    else:
        sampled_idx = np.arange(len(X), dtype=int)
        X_eval = X.copy()

    bg_size = min(200, len(X))
    X_bg = X.iloc[:bg_size].copy()

    shap_matrix, base_value = _compute_raw_shap_matrix(
        pipeline=pipeline,
        X_eval=X_eval,
        X_background=X_bg,
    )

    mean_abs = np.mean(np.abs(shap_matrix), axis=0)
    mean_signed = np.mean(shap_matrix, axis=0)

    directions: list[str] = []
    for idx, col in enumerate(X.columns):
        feat_vals = X_eval[col].to_numpy(dtype=float)
        s_vals = shap_matrix[:, idx]
        if np.std(feat_vals) > 1e-9 and np.std(s_vals) > 1e-9:
            corr = float(np.corrcoef(feat_vals, s_vals)[0, 1])
        else:
            corr = 0.0
        directions.append("Riski Artırır (+)" if corr >= 0 else "Riski Azaltır (-)")

    importance_df = pd.DataFrame(
        {
            "feature": list(X.columns),
            "description_tr": [METRIC_DESCRIPTIONS_TR.get(c, c) for c in X.columns],
            "mean_abs_shap": mean_abs,
            "mean_signed_shap": mean_signed,
            "direction": directions,
        }
    ).sort_values(by="mean_abs_shap", ascending=False).reset_index(drop=True)

    return GlobalShapSummary(
        shap_values=shap_matrix,
        sampled_features=X_eval,
        sampled_indices=sampled_idx,
        base_value=base_value,
        importance_df=importance_df,
    )


def explain_single_module(
    pipeline: ImbPipeline,
    X_reference: pd.DataFrame,
    module_row_index: int,
    module_id: str,
) -> LocalShapExplanation:
    """Compute exact local SHAP contributions for a single selected software module."""
    single_df = X_reference.iloc[[module_row_index]].copy()
    bg_df = X_reference.iloc[: min(200, len(X_reference))].copy()

    shap_vec_2d, base_val = _compute_raw_shap_matrix(
        pipeline=pipeline,
        X_eval=single_df,
        X_background=bg_df,
    )
    shap_vec = shap_vec_2d[0]
    pred_prob = float(pipeline.predict_proba(single_df)[0, 1])
    raw_vals = single_df.iloc[0].to_numpy(dtype=float)

    contributions_df = pd.DataFrame(
        {
            "feature": list(X_reference.columns),
            "description_tr": [METRIC_DESCRIPTIONS_TR.get(c, c) for c in X_reference.columns],
            "raw_value": raw_vals,
            "shap_value": shap_vec,
            "abs_shap": np.abs(shap_vec),
            "impact_label": np.where(shap_vec >= 0, "Risk Artırıcı", "Risk Düşürücü"),
        }
    ).sort_values(by="abs_shap", ascending=False).reset_index(drop=True)

    return LocalShapExplanation(
        module_id=module_id,
        predicted_probability=pred_prob,
        base_value=base_val,
        contributions_df=contributions_df,
    )


def build_what_if_slider_specs(
    X: pd.DataFrame,
    y: pd.Series | None,
    global_importance_df: pd.DataFrame,
    module_row_index: int,
    top_k: int = 5,
) -> list[FeatureSliderSpec]:
    """
    Select the top-k most impactful metrics for interactive What-If refactoring simulation.

    Prioritizes top SHAP features while ensuring classic actionable software metrics
    (e.g., loc, v(g), branchCount, e) are surfaced when present among influential features.
    """
    ranked_features = list(global_importance_df["feature"])
    top_pool = ranked_features[: max(top_k + 4, min(10, len(ranked_features)))]

    selected: list[str] = []
    for preferred in PREFERRED_ACTIONABLE_METRICS:
        for candidate in top_pool:
            if candidate.lower() == preferred.lower() and candidate not in selected:
                selected.append(candidate)
                if len(selected) >= top_k:
                    break
        if len(selected) >= top_k:
            break

    for candidate in ranked_features:
        if len(selected) >= top_k:
            break
        if candidate not in selected:
            selected.append(candidate)

    if y is not None and (y == 0).any():
        clean_X = X.loc[y == 0]
    else:
        clean_X = X

    module_series = X.iloc[module_row_index]
    specs: list[FeatureSliderSpec] = []

    for feat in selected:
        col_series = X[feat].astype(float)
        curr_val = float(module_series[feat])
        col_min = float(np.nanmin(col_series))
        col_p99 = float(np.nanpercentile(col_series, 99))
        col_max = max(col_p99, curr_val * 1.25, col_min + 1.0)
        min_bound = min(col_min, curr_val)
        if min_bound >= 0:
            min_bound = max(0.0, min_bound * 0.5)

        clean_med = float(np.nanmedian(clean_X[feat].astype(float)))
        is_int = bool(np.all(np.isclose(col_series % 1.0, 0.0)))

        if is_int:
            min_bound = float(np.floor(min_bound))
            col_max = float(np.ceil(max(col_max, min_bound + 2.0)))
            curr_val = float(np.round(curr_val))
            step = 1.0
        else:
            span = max(col_max - min_bound, 1e-3)
            step = round(max(span / 200.0, 0.0001), 4)

        specs.append(
            FeatureSliderSpec(
                feature=feat,
                description_tr=METRIC_DESCRIPTIONS_TR.get(feat, feat),
                current_value=curr_val,
                min_value=min_bound,
                max_value=col_max,
                clean_median=clean_med,
                step=step,
                is_integer=is_int,
            )
        )

    return specs


def simulate_what_if_risk(
    pipeline: ImbPipeline,
    baseline_row: pd.Series,
    modified_values: Mapping[str, float],
) -> WhatIfSimulationResult:
    """
    Evaluate real-time defect probability change when refactoring selected module metrics.
    """
    original_df = baseline_row.to_frame().T.astype(float)
    simulated_series = baseline_row.copy().astype(float)

    change_rows: list[dict[str, object]] = []
    for feat, new_val in modified_values.items():
        if feat in simulated_series.index:
            old_val = float(simulated_series[feat])
            updated_val = float(new_val)
            simulated_series[feat] = updated_val
            pct_diff = ((updated_val - old_val) / abs(old_val) * 100.0) if abs(old_val) > 1e-9 else 0.0
            change_rows.append(
                {
                    "Metrik": feat,
                    "Açıklama": METRIC_DESCRIPTIONS_TR.get(feat, feat),
                    "Mevcut Değer": round(old_val, 3),
                    "Simüle Edilen Değer": round(updated_val, 3),
                    "Değişim (%)": round(pct_diff, 1),
                }
            )

    simulated_df = simulated_series.to_frame().T.astype(float)

    orig_prob = float(pipeline.predict_proba(original_df)[0, 1])
    sim_prob = float(pipeline.predict_proba(simulated_df)[0, 1])
    abs_delta = sim_prob - orig_prob
    rel_delta_pct = (abs_delta / max(orig_prob, 1e-6)) * 100.0

    orig_tier = assign_risk_tier([orig_prob])[0]
    sim_tier = assign_risk_tier([sim_prob])[0]

    return WhatIfSimulationResult(
        original_probability=orig_prob,
        simulated_probability=sim_prob,
        absolute_delta=abs_delta,
        relative_delta_pct=rel_delta_pct,
        original_risk_tier=orig_tier,
        simulated_risk_tier=sim_tier,
        comparison_df=pd.DataFrame(change_rows),
    )
