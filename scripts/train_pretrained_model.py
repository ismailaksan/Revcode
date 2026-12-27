"""Offline training script building the Revcode Core Engine from real NASA PROMISE datasets."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.datasets import fetch_openml

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.data_loader import PROMISE_FEATURE_COLUMNS, prepare_dataset
from src.modeling import train_and_compare_models
from src.pretrained import (
    DEFAULT_BUNDLE_PATH,
    DEFAULT_MODEL_CARD_PATH,
    CorpusRepoStat,
    build_engine_bundle_from_suite,
    save_engine_bundle,
)

OPENML_NASA_REPOS: tuple[tuple[int, str, str], ...] = (
    (1053, "JM1", "NASA Gerçek Zamanlı Yer Kontrol ve Tahmin Sistemi (C)"),
    (1067, "KC1", "NASA Depolama ve Veri Yönetim Yazılımı (C++)"),
    (1068, "PC1", "NASA Dünya Yörüngesi Uydu Uçuş Yazılımı (C)"),
    (1063, "KC2", "NASA Bilimsel Veri İşleme Alt Sistemi (C++)"),
)

COLUMN_NORMALIZATION_MAP: dict[str, str] = {
    col.lower(): col for col in PROMISE_FEATURE_COLUMNS
}
COLUMN_NORMALIZATION_MAP["loccodeandcomment"] = "lOCodeAndComment"


def fetch_and_normalize_nasa_repo(
    openml_id: int,
    repo_name: str,
    description_tr: str,
) -> tuple[pd.DataFrame, CorpusRepoStat]:
    """Fetch a single NASA PROMISE dataset from OpenML, normalize 21 metrics, and deduplicate."""
    ds = fetch_openml(data_id=openml_id, as_frame=True)
    raw_frame = ds.frame.copy()
    raw_count = len(raw_frame)

    renamed: dict[str, str] = {}
    target_col_found: str | None = None
    for col in raw_frame.columns:
        low = str(col).strip().lower()
        if low in COLUMN_NORMALIZATION_MAP:
            renamed[col] = COLUMN_NORMALIZATION_MAP[low]
        elif low in ("defects", "problems", "bug", "c"):
            renamed[col] = "defects"
            target_col_found = "defects"

    if target_col_found is None:
        raise RuntimeError(f"Target column not found in OpenML dataset {repo_name} ({openml_id}).")

    df = raw_frame.rename(columns=renamed)
    for canonical_col in PROMISE_FEATURE_COLUMNS:
        if canonical_col not in df.columns:
            df[canonical_col] = 0.0

    ordered_cols = PROMISE_FEATURE_COLUMNS + ["defects"]
    df = df[ordered_cols].copy()

    prepared = prepare_dataset(
        df,
        target_column="defects",
        feature_columns=PROMISE_FEATURE_COLUMNS,
    )

    combined = prepared.X.copy()
    combined["defects"] = prepared.y.to_numpy(dtype=int)

    # Remove exact duplicate feature vectors (critical hygiene step for NASA JM1/KC1)
    deduped = combined.drop_duplicates(subset=PROMISE_FEATURE_COLUMNS).reset_index(drop=True)
    deduped.insert(
        0,
        "module_id",
        [f"{repo_name}-{idx:04d}" for idx in range(1, len(deduped) + 1)],
    )

    defect_cnt = int((deduped["defects"] == 1).sum())
    stat = CorpusRepoStat(
        name=repo_name,
        description_tr=description_tr,
        raw_rows=raw_count,
        clean_rows=len(deduped),
        defect_count=defect_cnt,
        defect_rate=round(defect_cnt / max(len(deduped), 1), 4),
    )
    return deduped, stat


def main() -> None:
    """Download real NASA PROMISE repositories, benchmark classifiers, and save the bundle."""
    print("Fetching real NASA PROMISE repositories from OpenML...")
    frames: list[pd.DataFrame] = []
    repo_stats: list[CorpusRepoStat] = []

    for openml_id, name, desc in OPENML_NASA_REPOS:
        repo_df, stat = fetch_and_normalize_nasa_repo(openml_id, name, desc)
        frames.append(repo_df)
        repo_stats.append(stat)
        print(
            f"  [{name}] raw={stat.raw_rows:,} -> clean_deduped={stat.clean_rows:,} "
            f"(defects={stat.defect_count:,}, rate={stat.defect_rate * 100:.1f}%)"
        )

    corpus_df = pd.concat(frames, ignore_index=True)
    # Cross-repository deduplication on exact 21 metrics
    corpus_df = corpus_df.drop_duplicates(subset=PROMISE_FEATURE_COLUMNS).reset_index(drop=True)

    X = corpus_df[PROMISE_FEATURE_COLUMNS].astype(float)
    y = corpus_df["defects"].astype(int)
    print(
        f"\nUnified Clean NASA Corpus: {len(X):,} modules | "
        f"Defective: {int((y == 1).sum()):,} ({float(y.mean()) * 100:.1f}%)"
    )

    print("Running 5-fold leak-free StratifiedKFold benchmark (class_weight='balanced' vs SMOTE)...")
    suite_balanced = train_and_compare_models(
        X=X,
        y=y,
        imbalance_strategy="class_weight",
        n_splits=5,
        random_state=42,
    )
    suite_smote = train_and_compare_models(
        X=X,
        y=y,
        imbalance_strategy="smote",
        n_splits=5,
        random_state=42,
    )

    best_bal_pr = float(suite_balanced.comparison_df.iloc[0]["PR-AUC"])
    best_smote_pr = float(suite_smote.comparison_df.iloc[0]["PR-AUC"])
    winning_suite = suite_balanced if best_bal_pr >= best_smote_pr else suite_smote

    print(
        f"\nSelected Strategy: {winning_suite.imbalance_strategy} | "
        f"Champion Model: {winning_suite.best_model_name}"
    )
    print(winning_suite.comparison_df.to_string(index=False))

    bundle = build_engine_bundle_from_suite(
        suite=winning_suite,
        X=X,
        y=y,
        engine_id="revcode_nasa_core",
        engine_title="Revcode Core (NASA PROMISE)",
        is_pretrained=True,
        corpus_repos=repo_stats,
        max_reference_rows=650,
        random_state=42,
    )

    saved_path = save_engine_bundle(
        bundle,
        bundle_path=DEFAULT_BUNDLE_PATH,
        model_card_path=DEFAULT_MODEL_CARD_PATH,
    )
    size_mb = saved_path.stat().st_size / (1024 * 1024)
    print(f"\nSaved pre-trained bundle to {saved_path} ({size_mb:.2f} MB)")
    print(f"Saved model card to {DEFAULT_MODEL_CARD_PATH}")


if __name__ == "__main__":
    main()
