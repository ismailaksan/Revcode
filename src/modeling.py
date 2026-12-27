"""Defect risk modeling pipelines, stratified cross-validation, and effort-aware analytics."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline as ImbPipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

ImbalanceStrategy = Literal["smote", "class_weight", "none"]

MODEL_NAMES: tuple[str, ...] = (
    "Logistic Regression",
    "Random Forest",
    "XGBoost",
)


@dataclass
class ThresholdMetrics:
    """Classification metrics evaluated at a specific probability threshold."""

    threshold: float
    accuracy: float
    precision: float
    recall: float
    f1: float
    roc_auc: float
    pr_auc: float
    tn: int
    fp: int
    fn: int
    tp: int
    confusion_mat: np.ndarray


@dataclass
class EffortAwareResult:
    """Cumulative gain, lift, and top-k% defect capture metrics for QA effort allocation."""

    curve_df: pd.DataFrame
    capture_at_10_pct: float
    capture_at_20_pct: float
    capture_at_30_pct: float
    lift_at_20_pct: float
    loc_share_at_20_pct: float | None


@dataclass
class ModelEvaluationResult:
    """Complete training and out-of-fold validation artifacts for a single classifier."""

    model_name: str
    pipeline: ImbPipeline
    oof_probabilities: np.ndarray
    fitted_probabilities: np.ndarray
    fold_metrics_df: pd.DataFrame
    default_metrics: ThresholdMetrics
    roc_curve_data: tuple[np.ndarray, np.ndarray]
    pr_curve_data: tuple[np.ndarray, np.ndarray]


@dataclass
class ModelingSuiteResult:
    """Aggregated benchmark comparison across all trained defect prediction models."""

    models: dict[str, ModelEvaluationResult]
    comparison_df: pd.DataFrame
    best_model_name: str
    feature_columns: list[str]
    imbalance_strategy: ImbalanceStrategy
    n_splits: int


def _build_estimator(
    model_name: str,
    imbalance_strategy: ImbalanceStrategy,
    pos_weight: float,
    random_state: int = 42,
) -> object:
    """Instantiate a classifier with appropriate imbalance configuration."""
    use_class_weight = imbalance_strategy == "class_weight"

    if model_name == "Logistic Regression":
        return LogisticRegression(
            max_iter=1500,
            class_weight="balanced" if use_class_weight else None,
            C=1.0,
            random_state=random_state,
        )

    if model_name == "Random Forest":
        return RandomForestClassifier(
            n_estimators=220,
            max_depth=12,
            min_samples_leaf=2,
            class_weight="balanced" if use_class_weight else None,
            random_state=random_state,
            n_jobs=-1,
        )

    if model_name == "XGBoost":
        return XGBClassifier(
            n_estimators=180,
            max_depth=5,
            learning_rate=0.06,
            subsample=0.85,
            colsample_bytree=0.85,
            reg_lambda=1.5,
            scale_pos_weight=pos_weight if use_class_weight else 1.0,
            eval_metric="logloss",
            random_state=random_state,
            n_jobs=-1,
        )

    raise ValueError(f"Unsupported model name: {model_name}")


def build_model_pipeline(
    model_name: str,
    imbalance_strategy: ImbalanceStrategy = "smote",
    minority_count: int = 20,
    pos_weight: float = 1.0,
    random_state: int = 42,
) -> ImbPipeline:
    """
    Create a leakage-free imblearn Pipeline with StandardScaler, optional SMOTE, and classifier.
    """
    steps: list[tuple[str, object]] = [("scaler", StandardScaler())]

    if imbalance_strategy == "smote" and minority_count >= 2:
        k_neighbors = min(5, minority_count - 1)
        steps.append(
            (
                "smote",
                SMOTE(
                    k_neighbors=k_neighbors,
                    random_state=random_state,
                ),
            )
        )

    estimator = _build_estimator(
        model_name=model_name,
        imbalance_strategy=imbalance_strategy,
        pos_weight=pos_weight,
        random_state=random_state,
    )
    steps.append(("classifier", estimator))
    return ImbPipeline(steps=steps)


def evaluate_at_threshold(
    y_true: np.ndarray | pd.Series,
    y_prob: np.ndarray | pd.Series,
    threshold: float = 0.50,
) -> ThresholdMetrics:
    """Compute binary defect classification metrics at an arbitrary probability threshold."""
    y_true_arr = np.asarray(y_true, dtype=int)
    y_prob_arr = np.asarray(y_prob, dtype=float)
    clipped_threshold = float(np.clip(threshold, 0.01, 0.99))

    y_pred = (y_prob_arr >= clipped_threshold).astype(int)

    cm = confusion_matrix(y_true_arr, y_pred, labels=[0, 1])
    tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))

    acc = float(accuracy_score(y_true_arr, y_pred))
    prec = float(precision_score(y_true_arr, y_pred, zero_division=0))
    rec = float(recall_score(y_true_arr, y_pred, zero_division=0))
    f1 = float(f1_score(y_true_arr, y_pred, zero_division=0))

    if len(np.unique(y_true_arr)) >= 2:
        roc_auc = float(roc_auc_score(y_true_arr, y_prob_arr))
        pr_auc = float(average_precision_score(y_true_arr, y_prob_arr))
    else:
        roc_auc = 0.0
        pr_auc = 0.0

    return ThresholdMetrics(
        threshold=clipped_threshold,
        accuracy=acc,
        precision=prec,
        recall=rec,
        f1=f1,
        roc_auc=roc_auc,
        pr_auc=pr_auc,
        tn=tn,
        fp=fp,
        fn=fn,
        tp=tp,
        confusion_mat=cm,
    )


def compute_threshold_tradeoff_table(
    y_true: np.ndarray | pd.Series,
    y_prob: np.ndarray | pd.Series,
    num_points: int = 37,
) -> pd.DataFrame:
    """Generate metric trajectories across thresholds from 0.05 to 0.95."""
    thresholds = np.linspace(0.05, 0.95, num_points)
    records: list[dict[str, float | int]] = []
    for th in thresholds:
        m = evaluate_at_threshold(y_true, y_prob, threshold=float(th))
        records.append(
            {
                "threshold": round(float(th), 3),
                "recall": m.recall,
                "precision": m.precision,
                "f1": m.f1,
                "fp": m.fp,
                "fn": m.fn,
                "tp": m.tp,
            }
        )
    return pd.DataFrame(records)


def compute_effort_aware_curve(
    y_true: np.ndarray | pd.Series,
    y_prob: np.ndarray | pd.Series,
    loc_values: np.ndarray | pd.Series | None = None,
) -> EffortAwareResult:
    """
    Calculate Effort-Aware Top-k% Cumulative Gain and Lift analytics.

    Modules are ranked descending by predicted defect risk probability to quantify
    the percentage of total defects captured when inspecting the top k% modules.
    """
    y_true_arr = np.asarray(y_true, dtype=int)
    y_prob_arr = np.asarray(y_prob, dtype=float)
    n_modules = len(y_true_arr)
    total_defects = max(int(y_true_arr.sum()), 1)

    order = np.argsort(-y_prob_arr, kind="mergesort")
    sorted_defects = y_true_arr[order]

    ideal_order = np.argsort(-y_true_arr, kind="mergesort")
    ideal_defects = y_true_arr[ideal_order]

    inspected_pct = (np.arange(1, n_modules + 1) / n_modules) * 100.0
    captured_pct = (np.cumsum(sorted_defects) / total_defects) * 100.0
    ideal_pct = (np.cumsum(ideal_defects) / total_defects) * 100.0
    lift = captured_pct / np.maximum(inspected_pct, 1e-6)

    loc_cum_pct: np.ndarray | None = None
    if loc_values is not None:
        loc_arr = np.maximum(np.asarray(loc_values, dtype=float), 0.0)
        total_loc = float(loc_arr.sum())
        if total_loc > 0:
            sorted_loc = loc_arr[order]
            loc_cum_pct = (np.cumsum(sorted_loc) / total_loc) * 100.0

    # Prepend origin (0%, 0%) for clean chart rendering
    curve_data: dict[str, np.ndarray] = {
        "inspected_module_pct": np.concatenate(([0.0], inspected_pct)),
        "captured_defect_pct": np.concatenate(([0.0], captured_pct)),
        "random_baseline_pct": np.concatenate(([0.0], inspected_pct)),
        "ideal_capture_pct": np.concatenate(([0.0], ideal_pct)),
        "lift": np.concatenate(([1.0], lift)),
    }
    if loc_cum_pct is not None:
        curve_data["cumulative_loc_pct"] = np.concatenate(([0.0], loc_cum_pct))

    curve_df = pd.DataFrame(curve_data)

    def _interp_at(target_pct: float, values: np.ndarray) -> float:
        return float(np.interp(target_pct, curve_df["inspected_module_pct"], values))

    cap_10 = _interp_at(10.0, curve_df["captured_defect_pct"].to_numpy())
    cap_20 = _interp_at(20.0, curve_df["captured_defect_pct"].to_numpy())
    cap_30 = _interp_at(30.0, curve_df["captured_defect_pct"].to_numpy())
    lift_20 = cap_20 / 20.0

    loc_20: float | None = None
    if "cumulative_loc_pct" in curve_df.columns:
        loc_20 = _interp_at(20.0, curve_df["cumulative_loc_pct"].to_numpy())

    return EffortAwareResult(
        curve_df=curve_df,
        capture_at_10_pct=cap_10,
        capture_at_20_pct=cap_20,
        capture_at_30_pct=cap_30,
        lift_at_20_pct=lift_20,
        loc_share_at_20_pct=loc_20,
    )


def assign_risk_tier(
    probabilities: np.ndarray | pd.Series,
    high_threshold: float = 0.65,
    medium_threshold: float = 0.35,
) -> list[str]:
    """Categorize continuous defect probabilities into Turkish risk tiers."""
    probs = np.asarray(probabilities, dtype=float)
    tiers: list[str] = []
    for p in probs:
        if p >= high_threshold:
            tiers.append("Yüksek")
        elif p >= medium_threshold:
            tiers.append("Orta")
        else:
            tiers.append("Düşük")
    return tiers


def train_and_compare_models(
    X: pd.DataFrame,
    y: pd.Series,
    imbalance_strategy: ImbalanceStrategy = "smote",
    n_splits: int = 5,
    selected_models: list[str] | None = None,
    random_state: int = 42,
) -> ModelingSuiteResult:
    """
    Train and cross-validate Logistic Regression, Random Forest, and XGBoost pipelines.

    Uses StratifiedKFold to generate leak-free out-of-fold probability estimates and
    subsequently fits each pipeline on the full dataset for SHAP and live simulation.
    """
    models_to_run = selected_models if selected_models else list(MODEL_NAMES)
    y_arr = y.to_numpy(dtype=int)

    pos_count = int((y_arr == 1).sum())
    neg_count = int((y_arr == 0).sum())
    min_class_count = min(pos_count, neg_count)
    if min_class_count < 2:
        raise ValueError("At least 2 samples in each class are required for StratifiedKFold.")

    effective_splits = min(max(2, n_splits), min_class_count)
    pos_weight = float(neg_count / max(pos_count, 1))

    skf = StratifiedKFold(n_splits=effective_splits, shuffle=True, random_state=random_state)

    results: dict[str, ModelEvaluationResult] = {}
    summary_rows: list[dict[str, object]] = []

    for model_name in models_to_run:
        oof_probs = np.zeros(len(X), dtype=float)
        fold_rows: list[dict[str, float | int]] = []

        for fold_idx, (train_idx, val_idx) in enumerate(skf.split(X, y_arr), start=1):
            X_train, X_val = X.iloc[train_idx], X.iloc[val_idx]
            y_train, y_val = y_arr[train_idx], y_arr[val_idx]

            fold_minority = int(min((y_train == 1).sum(), (y_train == 0).sum()))
            fold_pos = int((y_train == 1).sum())
            fold_neg = int((y_train == 0).sum())
            fold_pos_weight = float(fold_neg / max(fold_pos, 1))

            fold_pipeline = build_model_pipeline(
                model_name=model_name,
                imbalance_strategy=imbalance_strategy,
                minority_count=fold_minority,
                pos_weight=fold_pos_weight,
                random_state=random_state + fold_idx,
            )
            fold_pipeline.fit(X_train, y_train)
            val_probs = fold_pipeline.predict_proba(X_val)[:, 1]
            oof_probs[val_idx] = val_probs

            fold_eval = evaluate_at_threshold(y_val, val_probs, threshold=0.50)
            fold_rows.append(
                {
                    "fold": fold_idx,
                    "accuracy": fold_eval.accuracy,
                    "precision": fold_eval.precision,
                    "recall": fold_eval.recall,
                    "f1": fold_eval.f1,
                    "roc_auc": fold_eval.roc_auc,
                    "pr_auc": fold_eval.pr_auc,
                }
            )

        # Fit final model on full data for downstream explainability & live simulation
        final_pipeline = build_model_pipeline(
            model_name=model_name,
            imbalance_strategy=imbalance_strategy,
            minority_count=min_class_count,
            pos_weight=pos_weight,
            random_state=random_state,
        )
        final_pipeline.fit(X, y_arr)
        fitted_probs = final_pipeline.predict_proba(X)[:, 1]

        oof_metrics = evaluate_at_threshold(y_arr, oof_probs, threshold=0.50)
        fpr, tpr, _ = roc_curve(y_arr, oof_probs)
        prec_curve, rec_curve, _ = precision_recall_curve(y_arr, oof_probs)

        fold_df = pd.DataFrame(fold_rows)
        results[model_name] = ModelEvaluationResult(
            model_name=model_name,
            pipeline=final_pipeline,
            oof_probabilities=oof_probs,
            fitted_probabilities=fitted_probs,
            fold_metrics_df=fold_df,
            default_metrics=oof_metrics,
            roc_curve_data=(fpr, tpr),
            pr_curve_data=(rec_curve, prec_curve),
        )

        summary_rows.append(
            {
                "Model": model_name,
                "Recall": oof_metrics.recall,
                "Precision": oof_metrics.precision,
                "F1-Score": oof_metrics.f1,
                "ROC-AUC": oof_metrics.roc_auc,
                "PR-AUC": oof_metrics.pr_auc,
                "Accuracy": oof_metrics.accuracy,
            }
        )

    comparison_df = pd.DataFrame(summary_rows).sort_values(
        by=["PR-AUC", "ROC-AUC", "F1-Score"],
        ascending=False,
    ).reset_index(drop=True)

    best_model_name = str(comparison_df.iloc[0]["Model"])

    return ModelingSuiteResult(
        models=results,
        comparison_df=comparison_df,
        best_model_name=best_model_name,
        feature_columns=list(X.columns),
        imbalance_strategy=imbalance_strategy,
        n_splits=effective_splits,
    )
