"""Pre-trained and custom prediction engine bundles, multi-model switching, serialization, and model card export."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from imblearn.pipeline import Pipeline as ImbPipeline

from src.data_loader import generate_synthetic_promise_dataset, prepare_dataset
from src.explainability import GlobalShapSummary, compute_global_shap
from src.modeling import ModelingSuiteResult, train_and_compare_models

DEFAULT_BUNDLE_PATH = Path("models/pretrained_defect_bundle.joblib")
DEFAULT_MODEL_CARD_PATH = Path("models/model_card.json")


@dataclass
class CorpusRepoStat:
    """Provenance and class-balance metadata for a single training repository."""

    name: str
    description_tr: str
    raw_rows: int
    clean_rows: int
    defect_count: int
    defect_rate: float


@dataclass
class EngineBundle:
    """Self-contained prediction engine artifact holding champion + sibling trained classifiers for instant switching."""

    engine_id: str
    engine_title: str
    is_pretrained: bool
    trained_at_utc: str
    model_name: str
    imbalance_strategy: str
    n_splits: int
    pipeline: ImbPipeline
    feature_columns: list[str]
    feature_medians: dict[str, float]
    clean_medians: dict[str, float]
    reference_X: pd.DataFrame
    reference_y: pd.Series
    global_shap: GlobalShapSummary
    validation_y: np.ndarray
    validation_oof_probs: np.ndarray
    comparison_df: pd.DataFrame
    roc_curves: dict[str, tuple[list[float], list[float]]]
    pr_curves: dict[str, tuple[list[float], list[float]]]
    total_training_modules: int
    total_defective_modules: int
    corpus_repos: list[CorpusRepoStat]
    champion_model_name: str = ""
    all_pipelines: dict[str, ImbPipeline] = field(default_factory=dict)
    all_oof_probs: dict[str, np.ndarray] = field(default_factory=dict)
    all_global_shap: dict[str, GlobalShapSummary] = field(default_factory=dict)

    @property
    def available_models(self) -> list[str]:
        if self.all_pipelines:
            ordered = [str(m) for m in self.comparison_df["Model"] if str(m) in self.all_pipelines]
            return ordered if ordered else list(self.all_pipelines.keys())
        return [self.model_name]

    def with_active_model(self, target_model: str) -> "EngineBundle":
        """Return a shallow view of this EngineBundle switched to `target_model` (`Random Forest`, `XGBoost`, `Logistic Regression`)."""
        if target_model == self.model_name and (not self.all_pipelines or target_model in self.all_pipelines):
            return self
        if not self.all_pipelines or target_model not in self.all_pipelines:
            raise ValueError(
                f"'{target_model}' bu motor paketinde mevcut değil. Seçilebilir modeller: {', '.join(self.available_models)}"
            )

        next_pipe = self.all_pipelines[target_model]
        next_oof = self.all_oof_probs.get(target_model, self.validation_oof_probs)
        next_shap = self.all_global_shap.get(target_model)
        if next_shap is None:
            next_shap = compute_global_shap(
                pipeline=next_pipe,
                X=self.reference_X,
                max_samples=min(400, len(self.reference_X)),
                random_state=42,
            )
            self.all_global_shap[target_model] = next_shap

        return replace(
            self,
            model_name=target_model,
            pipeline=next_pipe,
            validation_oof_probs=next_oof,
            global_shap=next_shap,
        )


def _downsample_curve(
    x_vals: np.ndarray,
    y_vals: np.ndarray,
    max_points: int = 180,
) -> tuple[list[float], list[float]]:
    """Downsample dense ROC/PR arrays into compact JSON-friendly coordinate lists."""
    n = len(x_vals)
    if n <= max_points:
        idx = np.arange(n)
    else:
        idx = np.unique(np.linspace(0, n - 1, max_points, dtype=int))
    return (
        [round(float(v), 4) for v in x_vals[idx]],
        [round(float(v), 4) for v in y_vals[idx]],
    )


def build_engine_bundle_from_suite(
    suite: ModelingSuiteResult,
    X: pd.DataFrame,
    y: pd.Series,
    engine_id: str,
    engine_title: str,
    is_pretrained: bool,
    corpus_repos: list[CorpusRepoStat],
    chosen_model_name: str | None = None,
    max_reference_rows: int = 600,
    random_state: int = 42,
) -> EngineBundle:
    """Package all trained classifiers in ModelingSuiteResult into a switchable EngineBundle."""
    winner_name = chosen_model_name if chosen_model_name in suite.models else suite.best_model_name
    winner_eval = suite.models[winner_name]

    feature_cols = list(X.columns)
    all_med = X.median(numeric_only=True).fillna(0.0)
    feature_medians = {c: float(all_med.get(c, 0.0)) for c in feature_cols}

    clean_mask = y.to_numpy(dtype=int) == 0
    if clean_mask.any():
        clean_med_series = X.loc[clean_mask].median(numeric_only=True).fillna(0.0)
    else:
        clean_med_series = all_med
    clean_medians = {c: float(clean_med_series.get(c, 0.0)) for c in feature_cols}

    # Stratified subsample for fast runtime Local SHAP background & What-If bounds
    if len(X) > max_reference_rows:
        rng = np.random.default_rng(random_state)
        pos_idx = np.flatnonzero(y.to_numpy(dtype=int) == 1)
        neg_idx = np.flatnonzero(y.to_numpy(dtype=int) == 0)
        n_pos = min(len(pos_idx), max(30, int(round(max_reference_rows * (len(pos_idx) / len(X))))))
        n_neg = min(len(neg_idx), max_reference_rows - n_pos)
        chosen_idx = np.sort(
            np.concatenate(
                [
                    rng.choice(pos_idx, size=n_pos, replace=False),
                    rng.choice(neg_idx, size=n_neg, replace=False),
                ]
            )
        )
        ref_X = X.iloc[chosen_idx].reset_index(drop=True)
        ref_y = y.iloc[chosen_idx].reset_index(drop=True)
    else:
        ref_X = X.reset_index(drop=True).copy()
        ref_y = y.reset_index(drop=True).copy()

    all_pipelines: dict[str, ImbPipeline] = {}
    all_oof_probs: dict[str, np.ndarray] = {}
    all_global_shap: dict[str, GlobalShapSummary] = {}
    roc_curves: dict[str, tuple[list[float], list[float]]] = {}
    pr_curves: dict[str, tuple[list[float], list[float]]] = {}

    shap_sample_cap = min(500, len(ref_X))
    for m_name, m_res in suite.models.items():
        all_pipelines[m_name] = m_res.pipeline
        all_oof_probs[m_name] = np.round(m_res.oof_probabilities, 5)
        all_global_shap[m_name] = compute_global_shap(
            pipeline=m_res.pipeline,
            X=ref_X,
            max_samples=shap_sample_cap,
            random_state=random_state,
        )
        fpr, tpr = m_res.roc_curve_data
        rec_c, prec_c = m_res.pr_curve_data
        roc_curves[m_name] = _downsample_curve(fpr, tpr)
        pr_curves[m_name] = _downsample_curve(rec_c, prec_c)

    y_arr = y.to_numpy(dtype=int)
    trained_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    return EngineBundle(
        engine_id=engine_id,
        engine_title=engine_title,
        is_pretrained=is_pretrained,
        trained_at_utc=trained_at,
        model_name=winner_name,
        champion_model_name=suite.best_model_name,
        imbalance_strategy=suite.imbalance_strategy,
        n_splits=suite.n_splits,
        pipeline=winner_eval.pipeline,
        feature_columns=feature_cols,
        feature_medians=feature_medians,
        clean_medians=clean_medians,
        reference_X=ref_X,
        reference_y=ref_y,
        global_shap=all_global_shap[winner_name],
        validation_y=y_arr,
        validation_oof_probs=all_oof_probs[winner_name],
        comparison_df=suite.comparison_df.copy(),
        roc_curves=roc_curves,
        pr_curves=pr_curves,
        total_training_modules=int(len(y_arr)),
        total_defective_modules=int((y_arr == 1).sum()),
        corpus_repos=corpus_repos,
        all_pipelines=all_pipelines,
        all_oof_probs=all_oof_probs,
        all_global_shap=all_global_shap,
    )


def save_engine_bundle(
    bundle: EngineBundle,
    bundle_path: str | Path = DEFAULT_BUNDLE_PATH,
    model_card_path: str | Path = DEFAULT_MODEL_CARD_PATH,
) -> Path:
    """Persist EngineBundle via joblib and export a human-readable model_card.json."""
    b_path = Path(bundle_path)
    c_path = Path(model_card_path)
    b_path.parent.mkdir(parents=True, exist_ok=True)
    c_path.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump(bundle, b_path, compress=3)

    card_payload = {
        "engine_id": bundle.engine_id,
        "engine_title": bundle.engine_title,
        "is_pretrained": bundle.is_pretrained,
        "trained_at_utc": bundle.trained_at_utc,
        "champion_model": bundle.champion_model_name or bundle.model_name,
        "available_models": bundle.available_models,
        "imbalance_strategy": bundle.imbalance_strategy,
        "cv_folds": bundle.n_splits,
        "total_training_modules": bundle.total_training_modules,
        "total_defective_modules": bundle.total_defective_modules,
        "overall_defect_rate": round(
            bundle.total_defective_modules / max(bundle.total_training_modules, 1), 4
        ),
        "feature_columns": bundle.feature_columns,
        "corpus_repositories": [asdict(repo) for repo in bundle.corpus_repos],
        "cv_benchmark": bundle.comparison_df.round(4).to_dict(orient="records"),
        "top_global_shap_features": bundle.global_shap.importance_df.head(10)
        .round(5)
        .to_dict(orient="records"),
    }
    c_path.write_text(json.dumps(card_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return b_path


def load_or_create_nasa_core_bundle(
    bundle_path: str | Path = DEFAULT_BUNDLE_PATH,
) -> EngineBundle:
    """
    Load the persisted NASA PROMISE EngineBundle from disk.

    Automatically backfills legacy single-model bundles into a 1-entry `all_pipelines` map.
    """
    path = Path(bundle_path)
    if path.exists():
        loaded = joblib.load(path)
        if isinstance(loaded, EngineBundle):
            if not getattr(loaded, "champion_model_name", ""):
                loaded.champion_model_name = loaded.model_name
            if not getattr(loaded, "all_pipelines", None):
                loaded.all_pipelines = {loaded.model_name: loaded.pipeline}
            if not getattr(loaded, "all_oof_probs", None):
                loaded.all_oof_probs = {loaded.model_name: loaded.validation_oof_probs}
            if not getattr(loaded, "all_global_shap", None):
                loaded.all_global_shap = {loaded.model_name: loaded.global_shap}
            return loaded

    fallback_raw = generate_synthetic_promise_dataset(n_samples=900, random_state=42)
    prepared = prepare_dataset(fallback_raw)
    suite = train_and_compare_models(
        X=prepared.X,
        y=prepared.y,
        imbalance_strategy="smote",
        n_splits=5,
        random_state=42,
    )
    fallback_repo = CorpusRepoStat(
        name="PROMISE-Fallback",
        description_tr="Yerleşik PROMISE referans veri seti",
        raw_rows=len(fallback_raw),
        clean_rows=len(prepared.X),
        defect_count=prepared.defect_count,
        defect_rate=prepared.defect_rate,
    )
    bundle = build_engine_bundle_from_suite(
        suite=suite,
        X=prepared.X,
        y=prepared.y,
        engine_id="revcode_nasa_core",
        engine_title="Revcode Core (PROMISE)",
        is_pretrained=True,
        corpus_repos=[fallback_repo],
    )
    save_engine_bundle(bundle, bundle_path=path)
    return bundle
