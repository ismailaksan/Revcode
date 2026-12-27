"""Data loading, schema validation, cleaning, and synthetic NASA PROMISE dataset generation."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO, Sequence, TextIO

import numpy as np
import pandas as pd

PROMISE_FEATURE_COLUMNS: list[str] = [
    "loc",
    "v(g)",
    "ev(g)",
    "iv(g)",
    "n",
    "v",
    "l",
    "d",
    "i",
    "e",
    "b",
    "t",
    "lOCode",
    "lOComment",
    "lOBlank",
    "lOCodeAndComment",
    "uniq_Op",
    "uniq_Opnd",
    "total_Op",
    "total_Opnd",
    "branchCount",
]

KNOWN_TARGET_NAMES: tuple[str, ...] = (
    "defects",
    "problems",
    "defect",
    "bug",
    "bugs",
    "is_defective",
    "buggy",
    "fault",
    "faults",
    "error",
    "errors",
    "label",
    "target",
    "class",
    "c",
)

KNOWN_ID_COLUMNS: tuple[str, ...] = (
    "module_id",
    "module",
    "module_name",
    "name",
    "file",
    "filename",
    "filepath",
    "id",
)

MISSING_TOKENS: tuple[str, ...] = (
    "?",
    "??",
    "",
    " ",
    "NA",
    "N/A",
    "na",
    "n/a",
    "NULL",
    "null",
    "None",
    "none",
    "NaN",
    "nan",
    "-",
)

METRIC_DESCRIPTIONS_TR: dict[str, str] = {
    "loc": "Toplam Kod Satırı (McCabe LOC)",
    "v(g)": "Döngüsel Karmaşıklık (Cyclomatic Complexity)",
    "ev(g)": "Temel Karmaşıklık (Essential Complexity)",
    "iv(g)": "Tasarım Karmaşıklığı (Design Complexity)",
    "n": "Halstead Toplam Uzunluk (Operatör + Operand)",
    "v": "Halstead Hacim (Volume)",
    "l": "Halstead Program Seviyesi (Level)",
    "d": "Halstead Zorluk (Difficulty)",
    "i": "Halstead Zeka İçeriği (Intelligence)",
    "e": "Halstead Geliştirme Eforu (Effort)",
    "b": "Halstead Hata Tahmini (Bug Estimate)",
    "t": "Halstead Süre Tahmini (Time - Saniye)",
    "lOCode": "Çalıştırılabilir Kod Satırı",
    "lOComment": "Yorum Satırı Sayısı",
    "lOBlank": "Boş Satır Sayısı",
    "lOCodeAndComment": "Kod ve Yorum İçeren Satır Sayısı",
    "uniq_Op": "Tekil Operatör Sayısı",
    "uniq_Opnd": "Tekil Operand Sayısı",
    "total_Op": "Toplam Operatör Sayısı",
    "total_Opnd": "Toplam Operand Sayısı",
    "branchCount": "Akış Grafiği Dal Sayısı (Branch Count)",
}


@dataclass
class CleaningReport:
    """Summary of automatic data hygiene operations performed during ingestion."""

    initial_rows: int
    final_rows: int
    dropped_target_missing_rows: int
    dropped_all_empty_rows: int
    missing_values_imputed: int
    infinite_values_replaced: int
    non_numeric_coerced: int
    is_promise_schema: bool
    matched_promise_features: list[str] = field(default_factory=list)


@dataclass
class PreparedDataset:
    """Validated and cleaned dataset ready for defect risk modeling."""

    dataframe: pd.DataFrame
    X: pd.DataFrame
    y: pd.Series
    module_ids: pd.Series
    feature_columns: list[str]
    target_column: str
    defect_count: int
    clean_count: int
    defect_rate: float
    cleaning_report: CleaningReport


def generate_synthetic_promise_dataset(
    n_samples: int = 650,
    random_state: int = 42,
) -> pd.DataFrame:
    """
    Generate a realistic NASA PROMISE-like software metrics dataset.

    Metrics follow empirical McCabe and Halstead mathematical relationships
    observed in CM1, KC1, PC1, and JM1 repositories, with ~20% defect prevalence.
    """
    if n_samples < 30:
        raise ValueError("n_samples must be at least 30 for stratified validation.")

    rng = np.random.default_rng(random_state)

    # 1. Line count metrics (heavy-tailed log-normal distribution typical of software modules)
    loc = np.clip(np.round(rng.lognormal(mean=3.85, sigma=0.92, size=n_samples)), 6, 1200)
    comment_ratio = rng.beta(a=1.6, b=7.5, size=n_samples)
    blank_ratio = rng.beta(a=1.8, b=9.0, size=n_samples)
    both_ratio = rng.beta(a=1.1, b=22.0, size=n_samples)

    total_aux_ratio = np.clip(comment_ratio + blank_ratio + both_ratio, 0.05, 0.55)
    scale_factor = total_aux_ratio / (comment_ratio + blank_ratio + both_ratio + 1e-9)

    lo_comment = np.floor(loc * comment_ratio * scale_factor)
    lo_blank = np.floor(loc * blank_ratio * scale_factor)
    lo_code_and_comment = np.floor(loc * both_ratio * scale_factor)
    lo_code = np.maximum(loc - lo_comment - lo_blank - lo_code_and_comment, 2)

    # 2. McCabe complexity metrics
    base_vg = 1.0 + (lo_code / rng.uniform(6.5, 13.5, size=n_samples)) * rng.lognormal(0.0, 0.35, size=n_samples)
    vg = np.clip(np.round(base_vg), 1, 110)

    evg_ratio = rng.beta(a=1.7, b=3.2, size=n_samples)
    evg = np.clip(np.round(1 + (vg - 1) * evg_ratio), 1, vg)

    ivg_ratio = rng.beta(a=2.5, b=2.0, size=n_samples)
    ivg = np.clip(np.round(1 + (vg - 1) * ivg_ratio), 1, vg)

    branch_noise = rng.integers(-1, 2, size=n_samples)
    branch_count = np.where(vg <= 1, 1, np.maximum(2 * (vg - 1) + 1 + branch_noise, 1))

    # 3. Halstead token counts and derived metrics
    uniq_op = np.clip(np.round(3 + 2.4 * np.sqrt(lo_code) * rng.lognormal(0.0, 0.22, size=n_samples)), 2, 75)
    uniq_opnd = np.clip(np.round(4 + 3.6 * np.sqrt(lo_code) * rng.lognormal(0.0, 0.28, size=n_samples)), 2, 220)

    total_op = np.clip(np.round(lo_code * rng.uniform(1.8, 3.3, size=n_samples)), uniq_op, 6500)
    total_opnd = np.clip(np.round(lo_code * rng.uniform(1.2, 2.5, size=n_samples)), uniq_opnd, 5000)

    n_length = total_op + total_opnd
    vocabulary = np.maximum(uniq_op + uniq_opnd, 4)
    volume = np.round(n_length * np.log2(vocabulary), 2)
    difficulty = np.round((uniq_op / 2.0) * (total_opnd / np.maximum(uniq_opnd, 1.0)), 2)
    level = np.round(1.0 / np.maximum(difficulty, 0.05), 4)
    effort = np.round(difficulty * volume, 2)
    intelligence = np.round(volume / np.maximum(difficulty, 0.05), 2)
    bugs_est = np.round(volume / 3000.0, 4)
    time_est = np.round(effort / 18.0, 2)

    # 4. Realistic defect probability generation (calibrated around ~20% defect rate)
    z_vg = (np.log1p(vg) - np.mean(np.log1p(vg))) / (np.std(np.log1p(vg)) + 1e-6)
    z_loc = (np.log1p(loc) - np.mean(np.log1p(loc))) / (np.std(np.log1p(loc)) + 1e-6)
    z_effort = (np.log1p(effort) - np.mean(np.log1p(effort))) / (np.std(np.log1p(effort)) + 1e-6)
    z_evg = (np.log1p(evg) - np.mean(np.log1p(evg))) / (np.std(np.log1p(evg)) + 1e-6)
    z_branch = (np.log1p(branch_count) - np.mean(np.log1p(branch_count))) / (np.std(np.log1p(branch_count)) + 1e-6)
    doc_density = lo_comment / np.maximum(loc, 1.0)
    z_doc = (doc_density - np.mean(doc_density)) / (np.std(doc_density) + 1e-6)

    linear_risk = (
        -1.78
        + 0.62 * z_vg
        + 0.45 * z_effort
        + 0.38 * z_loc
        + 0.34 * z_branch
        + 0.28 * z_evg
        - 0.22 * z_doc
        + rng.normal(0.0, 0.55, size=n_samples)
    )
    defect_prob = 1.0 / (1.0 + np.exp(-linear_risk))
    defects = rng.binomial(1, defect_prob).astype(bool)

    module_ids = [f"MOD-{idx:04d}" for idx in range(1, n_samples + 1)]

    df = pd.DataFrame(
        {
            "module_id": module_ids,
            "loc": loc.astype(float),
            "v(g)": vg.astype(float),
            "ev(g)": evg.astype(float),
            "iv(g)": ivg.astype(float),
            "n": n_length.astype(float),
            "v": volume,
            "l": level,
            "d": difficulty,
            "i": intelligence,
            "e": effort,
            "b": bugs_est,
            "t": time_est,
            "lOCode": lo_code.astype(float),
            "lOComment": lo_comment.astype(float),
            "lOBlank": lo_blank.astype(float),
            "lOCodeAndComment": lo_code_and_comment.astype(float),
            "uniq_Op": uniq_op.astype(float),
            "uniq_Opnd": uniq_opnd.astype(float),
            "total_Op": total_op.astype(float),
            "total_Opnd": total_opnd.astype(float),
            "branchCount": branch_count.astype(float),
            "defects": defects,
        }
    )
    return df


def ensure_sample_dataset(
    filepath: str | Path = "data/sample_promise.csv",
    n_samples: int = 650,
    random_state: int = 42,
) -> Path:
    """Ensure sample NASA PROMISE CSV exists on disk; generate it if missing."""
    path = Path(filepath)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        df = generate_synthetic_promise_dataset(n_samples=n_samples, random_state=random_state)
        df.to_csv(path, index=False)
    return path


def load_raw_csv(source: str | Path | BinaryIO | TextIO) -> pd.DataFrame:
    """Read a CSV file or stream while normalizing standard missing tokens."""
    df = pd.read_csv(
        source,
        na_values=list(MISSING_TOKENS),
        keep_default_na=True,
    )
    if df.empty:
        raise ValueError("Uploaded CSV file contains no rows.")
    df.columns = [str(col).strip() for col in df.columns]
    return df


def detect_schema_columns(df: pd.DataFrame) -> tuple[str, list[str], str | None]:
    """
    Auto-detect target column, candidate numeric feature columns, and module ID column.

    Returns:
        (suggested_target, suggested_features, detected_id_column)
    """
    cols_lower = {col.lower(): col for col in df.columns}

    # 1. Detect module identifier column if present
    id_col: str | None = None
    for candidate in KNOWN_ID_COLUMNS:
        if candidate.lower() in cols_lower:
            id_col = cols_lower[candidate.lower()]
            break

    # 2. Detect target column
    target_col: str | None = None
    for candidate in KNOWN_TARGET_NAMES:
        if candidate.lower() in cols_lower:
            target_col = cols_lower[candidate.lower()]
            break
    if target_col is None:
        target_col = df.columns[-1]

    # 3. Detect feature columns (prefer PROMISE schema if matched, otherwise numeric candidates)
    promise_lower = {p.lower(): p for p in PROMISE_FEATURE_COLUMNS}
    matched_promise = [
        col for col in df.columns
        if col != target_col and col != id_col and col.lower() in promise_lower
    ]

    if len(matched_promise) >= 5:
        feature_cols = matched_promise
    else:
        feature_cols = []
        for col in df.columns:
            if col in (target_col, id_col):
                continue
            coerced = pd.to_numeric(df[col], errors="coerce")
            valid_ratio = float(coerced.notna().mean()) if len(coerced) > 0 else 0.0
            if valid_ratio >= 0.5:
                feature_cols.append(col)

    return target_col, feature_cols, id_col


def _encode_binary_target(series: pd.Series) -> pd.Series:
    """Normalize diverse defect target representations into binary integers (0 or 1)."""
    positive_tokens = {"true", "t", "yes", "y", "1", "1.0", "buggy", "defective", "defect", "fault", "positive"}
    negative_tokens = {"false", "f", "no", "n", "0", "0.0", "clean", "non-defective", "none", "negative"}

    def _map_val(val: object) -> float:
        if pd.isna(val):
            return np.nan
        if isinstance(val, (bool, np.bool_)):
            return 1.0 if bool(val) else 0.0
        if isinstance(val, (int, float, np.integer, np.floating)):
            if np.isnan(val) or np.isinf(val):
                return np.nan
            return 1.0 if float(val) > 0.0 else 0.0

        token = str(val).strip().lower()
        if token in positive_tokens:
            return 1.0
        if token in negative_tokens:
            return 0.0
        try:
            num = float(token)
            if np.isnan(num) or np.isinf(num):
                return np.nan
            return 1.0 if num > 0.0 else 0.0
        except ValueError:
            return np.nan

    mapped = series.map(_map_val)
    # Fallback for arbitrary 2-class categorical strings (e.g., "HIGH" vs "LOW")
    if mapped.dropna().nunique() < 2 and series.dropna().nunique() == 2:
        counts = series.dropna().astype(str).str.strip().value_counts()
        minority_label = counts.index[-1]
        mapped = series.map(
            lambda v: np.nan if pd.isna(v) else (1.0 if str(v).strip() == minority_label else 0.0)
        )
    return mapped


def prepare_dataset(
    raw_df: pd.DataFrame,
    target_column: str | None = None,
    feature_columns: Sequence[str] | None = None,
    id_column: str | None = None,
) -> PreparedDataset:
    """
    Validate, clean, and normalize a raw DataFrame into modeling matrices X and y.

    Handles missing values (NaN, '?'), infinite values, string-to-numeric coercion,
    and binary defect target normalization.
    """
    if raw_df is None or raw_df.empty:
        raise ValueError("Dataset cannot be empty.")

    df = raw_df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    initial_rows = len(df)

    auto_target, auto_features, auto_id = detect_schema_columns(df)
    resolved_target = target_column if target_column is not None else auto_target
    if resolved_target not in df.columns:
        raise ValueError(f"Target column '{resolved_target}' not found in dataset.")

    resolved_id = id_column if id_column in df.columns else auto_id

    if feature_columns is not None:
        resolved_features = [c for c in feature_columns if c in df.columns and c != resolved_target]
    else:
        resolved_features = [c for c in auto_features if c != resolved_target]

    if not resolved_features:
        raise ValueError("At least one numeric metric column must be selected.")

    # Normalize missing tokens across target and features without deprecated silent downcasting
    missing_set = set(MISSING_TOKENS)
    for col in resolved_features + [resolved_target]:
        if df[col].dtype == object or pd.api.types.is_string_dtype(df[col]):
            stripped = df[col].astype(str).str.strip()
            mask_missing = df[col].isna() | df[col].isin(missing_set) | stripped.isin(missing_set)
            df[col] = df[col].where(~mask_missing, np.nan)

    # Encode target and drop rows with missing target
    encoded_target = _encode_binary_target(df[resolved_target])
    valid_target_mask = encoded_target.notna()
    dropped_target_missing = int((~valid_target_mask).sum())

    df = df.loc[valid_target_mask].copy()
    encoded_target = encoded_target.loc[valid_target_mask].astype(int)

    # Coerce features to numeric and count coercions / infinities / missing values
    non_numeric_coerced = 0
    infinite_replaced = 0
    feature_frame = pd.DataFrame(index=df.index)

    for col in resolved_features:
        raw_series = df[col]
        raw_non_null = raw_series.notna()
        numeric_series = pd.to_numeric(raw_series, errors="coerce")

        coerced_mask = raw_non_null & numeric_series.isna()
        non_numeric_coerced += int(coerced_mask.sum())

        inf_mask = np.isinf(numeric_series.to_numpy(dtype=float, na_value=0.0))
        infinite_replaced += int(inf_mask.sum())
        if inf_mask.any():
            numeric_series = numeric_series.replace([np.inf, -np.inf], np.nan)

        feature_frame[col] = numeric_series.astype(float)

    # Drop rows where ALL selected feature columns are NaN
    not_all_empty_mask = feature_frame.notna().any(axis=1)
    dropped_all_empty = int((~not_all_empty_mask).sum())
    if dropped_all_empty > 0:
        feature_frame = feature_frame.loc[not_all_empty_mask].copy()
        encoded_target = encoded_target.loc[not_all_empty_mask].copy()
        df = df.loc[not_all_empty_mask].copy()

    if len(feature_frame) < 15:
        raise ValueError("Dataset must contain at least 15 valid rows after cleaning.")

    if encoded_target.nunique() < 2:
        raise ValueError("Target column must contain both defective (1) and clean (0) classes.")

    # Drop any feature column that is completely NaN, impute remaining NaNs with median
    valid_feature_cols = [c for c in resolved_features if feature_frame[c].notna().any()]
    if not valid_feature_cols:
        raise ValueError("Selected feature columns contain no valid numeric measurements.")
    feature_frame = feature_frame[valid_feature_cols]

    missing_values_imputed = int(feature_frame.isna().sum().sum())
    medians = feature_frame.median(numeric_only=True).fillna(0.0)
    feature_frame = feature_frame.fillna(medians)

    # Module identifier resolution
    if resolved_id and resolved_id in df.columns:
        module_ids = df[resolved_id].astype(str).fillna("").str.strip()
        empty_ids = module_ids == ""
        if empty_ids.any():
            fallback_ids = pd.Series(
                [f"MOD-{i:04d}" for i in range(1, len(df) + 1)],
                index=df.index,
            )
            module_ids = module_ids.where(~empty_ids, fallback_ids)
    else:
        module_ids = pd.Series(
            [f"MOD-{i:04d}" for i in range(1, len(df) + 1)],
            index=df.index,
            name="module_id",
        )

    feature_frame = feature_frame.reset_index(drop=True)
    encoded_target = encoded_target.reset_index(drop=True)
    encoded_target.name = resolved_target
    module_ids = module_ids.reset_index(drop=True)
    module_ids.name = "module_id"

    clean_df = pd.concat([module_ids, feature_frame, encoded_target], axis=1)

    promise_lower = {p.lower() for p in PROMISE_FEATURE_COLUMNS}
    matched_promise = [c for c in valid_feature_cols if c.lower() in promise_lower]
    is_promise_schema = len(matched_promise) >= 10

    defect_count = int((encoded_target == 1).sum())
    clean_count = int((encoded_target == 0).sum())
    defect_rate = float(defect_count / len(encoded_target))

    report = CleaningReport(
        initial_rows=initial_rows,
        final_rows=len(feature_frame),
        dropped_target_missing_rows=dropped_target_missing,
        dropped_all_empty_rows=dropped_all_empty,
        missing_values_imputed=missing_values_imputed,
        infinite_values_replaced=infinite_replaced,
        non_numeric_coerced=non_numeric_coerced,
        is_promise_schema=is_promise_schema,
        matched_promise_features=matched_promise,
    )

    return PreparedDataset(
        dataframe=clean_df,
        X=feature_frame,
        y=encoded_target,
        module_ids=module_ids,
        feature_columns=valid_feature_cols,
        target_column=resolved_target,
        defect_count=defect_count,
        clean_count=clean_count,
        defect_rate=defect_rate,
        cleaning_report=report,
    )


PROMISE_COLUMN_ALIASES: dict[str, str] = {col.lower(): col for col in PROMISE_FEATURE_COLUMNS}
PROMISE_COLUMN_ALIASES["loccodeandcomment"] = "lOCodeAndComment"


@dataclass
class InferenceDataset:
    """Aligned feature matrix for unlabeled (or optionally labeled) end-user CSV analysis."""

    X_aligned: pd.DataFrame
    module_ids: pd.Series
    y_actual: pd.Series | None
    matched_features: list[str]
    imputed_features: list[str]
    initial_rows: int
    final_rows: int
    cells_imputed: int


def prepare_inference_csv(
    raw_df: pd.DataFrame,
    expected_features: Sequence[str],
    feature_medians: dict[str, float],
) -> InferenceDataset:
    """
    Align an unlabeled (or optionally labeled) metric CSV against an active model's features.

    Supports partial metric CSVs by filling unprovided optional columns with training medians,
    while enforcing a minimum overlap threshold to reject unrelated tables.
    """
    if raw_df is None or raw_df.empty:
        raise ValueError("Yüklenen CSV dosyası boş olamaz.")

    df = raw_df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    initial_rows = len(df)

    cols_lower = {c.lower(): c for c in df.columns}

    id_col: str | None = None
    for candidate in KNOWN_ID_COLUMNS:
        if candidate.lower() in cols_lower:
            id_col = cols_lower[candidate.lower()]
            break

    target_col: str | None = None
    for candidate in KNOWN_TARGET_NAMES:
        if candidate.lower() in cols_lower and cols_lower[candidate.lower()] not in expected_features:
            target_col = cols_lower[candidate.lower()]
            break

    # Map expected model features to uploaded CSV columns (exact, case-insensitive, or PROMISE alias)
    expected_to_source: dict[str, str] = {}
    alias_to_source: dict[str, str] = {}
    for src_col in df.columns:
        if src_col in (id_col, target_col):
            continue
        low = src_col.lower()
        alias_to_source[low] = src_col
        if low in PROMISE_COLUMN_ALIASES:
            alias_to_source[PROMISE_COLUMN_ALIASES[low].lower()] = src_col

    for feat in expected_features:
        if feat in df.columns and feat not in (id_col, target_col):
            expected_to_source[feat] = feat
        elif feat.lower() in alias_to_source:
            expected_to_source[feat] = alias_to_source[feat.lower()]

    min_required = min(3, len(expected_features))
    if len(expected_to_source) < min_required:
        raise ValueError(
            f"CSV sütunları aktif model metrikleriyle eşleşmedi "
            f"(en az {min_required} metrik gerekli, eşleşen: {len(expected_to_source)})."
        )

    missing_set = set(MISSING_TOKENS)
    matched_frame = pd.DataFrame(index=df.index)
    for feat, src_col in expected_to_source.items():
        series = df[src_col]
        if series.dtype == object or pd.api.types.is_string_dtype(series):
            stripped = series.astype(str).str.strip()
            mask_missing = series.isna() | series.isin(missing_set) | stripped.isin(missing_set)
            series = series.where(~mask_missing, np.nan)
        num_s = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)
        matched_frame[feat] = num_s.astype(float)

    valid_row_mask = matched_frame.notna().any(axis=1)
    matched_frame = matched_frame.loc[valid_row_mask].copy()
    df = df.loc[valid_row_mask].copy()

    if matched_frame.empty:
        raise ValueError("CSV dosyasında geçerli sayısal metrik satırı bulunamadı.")

    cells_imputed = int(matched_frame.isna().sum().sum())
    aligned = pd.DataFrame(index=matched_frame.index)
    matched_features: list[str] = []
    imputed_features: list[str] = []

    for feat in expected_features:
        fallback_med = float(feature_medians.get(feat, 0.0))
        if feat in matched_frame.columns and matched_frame[feat].notna().any():
            col_med = float(matched_frame[feat].median())
            aligned[feat] = matched_frame[feat].fillna(col_med if not np.isnan(col_med) else fallback_med)
            matched_features.append(feat)
        else:
            aligned[feat] = fallback_med
            imputed_features.append(feat)

    if id_col and id_col in df.columns:
        module_ids = df[id_col].astype(str).fillna("").str.strip()
        empty_ids = module_ids == ""
        if empty_ids.any():
            fallback_ids = pd.Series(
                [f"MOD-{i:04d}" for i in range(1, len(df) + 1)],
                index=df.index,
            )
            module_ids = module_ids.where(~empty_ids, fallback_ids)
    else:
        module_ids = pd.Series(
            [f"MOD-{i:04d}" for i in range(1, len(df) + 1)],
            index=df.index,
            name="module_id",
        )

    y_actual: pd.Series | None = None
    if target_col and target_col in df.columns:
        encoded = _encode_binary_target(df[target_col])
        if encoded.notna().all() and encoded.nunique() >= 1:
            y_actual = encoded.astype(int).reset_index(drop=True)

    return InferenceDataset(
        X_aligned=aligned.reset_index(drop=True),
        module_ids=module_ids.reset_index(drop=True),
        y_actual=y_actual,
        matched_features=matched_features,
        imputed_features=imputed_features,
        initial_rows=initial_rows,
        final_rows=len(aligned),
        cells_imputed=cells_imputed,
    )

