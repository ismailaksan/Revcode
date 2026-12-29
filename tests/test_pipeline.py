"""Unit and API integration tests for Revcode ML core, pretrained bundle, scanner, and FastAPI."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import app, store
from src.code_analyzer import SAMPLE_COMPLEX_PYTHON_CODE, analyze_python_file
from src.data_loader import (
    PROMISE_FEATURE_COLUMNS,
    ensure_sample_dataset,
    generate_synthetic_promise_dataset,
    load_raw_csv,
    prepare_dataset,
    prepare_inference_csv,
)
from src.explainability import (
    build_module_priority_table,
    build_what_if_slider_specs,
    compute_global_shap,
    explain_single_module,
    simulate_what_if_risk,
)
from src.modeling import (
    compute_effort_aware_curve,
    evaluate_at_threshold,
    train_and_compare_models,
)
from src.pretrained import DEFAULT_BUNDLE_PATH, load_or_create_nasa_core_bundle
from src.project_scanner import SAMPLE_REVCODE_PROJECT, scan_python_sources, scan_zip_archive


@pytest.fixture(scope="module")
def sample_prepared_data():
    """Deterministic prepared dataset for fast ML core tests."""
    raw_df = generate_synthetic_promise_dataset(n_samples=200, random_state=123)
    return prepare_dataset(raw_df)


@pytest.fixture(scope="module")
def trained_suite(sample_prepared_data):
    """Train all three classifiers once across the test module."""
    return train_and_compare_models(
        X=sample_prepared_data.X,
        y=sample_prepared_data.y,
        imbalance_strategy="smote",
        n_splits=4,
        random_state=123,
    )


def test_pretrained_real_nasa_bundle_loaded() -> None:
    """Verify the persisted real NASA PROMISE bundle exists and carries >10k clean modules."""
    assert DEFAULT_BUNDLE_PATH.exists()
    bundle = load_or_create_nasa_core_bundle(DEFAULT_BUNDLE_PATH)
    assert bundle.is_pretrained is True
    assert bundle.total_training_modules >= 10000
    assert bundle.feature_columns == PROMISE_FEATURE_COLUMNS
    repo_names = {r.name for r in bundle.corpus_repos}
    assert {"JM1", "KC1", "PC1", "KC2"}.issubset(repo_names)


def test_ensure_sample_dataset_and_dirty_csv_cleaning(tmp_path: Path) -> None:
    """Verify automatic cleaning of '?', NaN, Inf, type coercion, and custom target mapping."""
    csv_path = tmp_path / "sample_promise.csv"
    ensure_sample_dataset(csv_path, n_samples=120, random_state=42)
    assert csv_path.exists()
    assert len(load_raw_csv(csv_path)) == 120

    dirty_df = pd.DataFrame(
        {
            "component": [f"CMP-{i}" for i in range(24)],
            "lines": [10, 45, "?", 120, np.inf, 80, 35, "bad_val", 200, 15, 60, 95] * 2,
            "complexity": [1, 6, 4, -np.inf, 12, 8, np.nan, 3, 22, 2, 7, 14] * 2,
            "churn": [0, 3, 2, 11, 7, "?", 4, 1, 18, 0, 5, 9] * 2,
            "is_buggy": ["no", "yes", "no", "yes", "yes", "no", "no", "no", "yes", None, "no", "yes"] * 2,
        }
    )
    prepared = prepare_dataset(
        dirty_df,
        target_column="is_buggy",
        feature_columns=["lines", "complexity", "churn"],
        id_column="component",
    )
    assert prepared.cleaning_report.dropped_target_missing_rows == 2
    assert prepared.cleaning_report.infinite_values_replaced == 4
    assert not prepared.X.isna().any().any()


def test_unlabeled_partial_csv_inference_alignment() -> None:
    """Verify unlabeled partial metric CSVs align cleanly and impute unprovided optional columns."""
    bundle = load_or_create_nasa_core_bundle()
    partial_df = pd.DataFrame(
        {
            "file": ["a.c", "b.c", "c.c"],
            "loc": [25, "?", 240],
            "v(g)": [2, 8, 29],
            "e": [450.0, 12000.0, 185000.0],
            "locCodeAndComment": [0, 2, 5],
        }
    )
    inf = prepare_inference_csv(
        raw_df=partial_df,
        expected_features=bundle.feature_columns,
        feature_medians=bundle.feature_medians,
    )
    assert inf.y_actual is None
    assert list(inf.X_aligned.columns) == bundle.feature_columns
    assert "lOCodeAndComment" in inf.matched_features
    assert len(inf.matched_features) == 4
    assert len(inf.imputed_features) == 17
    assert not inf.X_aligned.isna().any().any()


def test_multi_file_and_zip_python_scanner() -> None:
    """Verify multi-file Python scanner and .zip archive scanner handle valid and broken files."""
    scanned = scan_python_sources(list(SAMPLE_REVCODE_PROJECT.items()))
    assert len(scanned.module_ids) == 6
    assert list(scanned.X_metrics.columns) == PROMISE_FEATURE_COLUMNS

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("repo/__init__.py", "")
        zf.writestr("repo/__pycache__/ignored.py", "x = 1")
        zf.writestr("repo/valid_service.py", SAMPLE_COMPLEX_PYTHON_CODE)
        zf.writestr("repo/broken_syntax.py", "def broken(:\n    pass")

    zip_scanned = scan_zip_archive(buf.getvalue())
    assert list(zip_scanned.module_ids) == ["valid_service.py"]
    assert any("broken_syntax.py" in s for s in zip_scanned.skipped_files)

    with pytest.raises(ValueError):
        scan_zip_archive(b"not-a-valid-zip-stream")


@pytest.mark.parametrize("model_name", ["Logistic Regression", "Random Forest", "XGBoost"])
def test_shap_and_what_if_consistency(sample_prepared_data, trained_suite, model_name: str) -> None:
    """Verify Global/Local SHAP and What-If risk reduction across all 3 model families."""
    pipeline = trained_suite.models[model_name].pipeline
    X = sample_prepared_data.X
    global_shap = compute_global_shap(pipeline=pipeline, X=X, max_samples=100)
    assert global_shap.shap_values.shape == (100, X.shape[1])

    local_shap = explain_single_module(pipeline=pipeline, X_reference=X, module_row_index=0, module_id="M1")
    assert 0.0 <= local_shap.predicted_probability <= 1.0

    lr_eval = trained_suite.models["Logistic Regression"]
    high_idx = int(np.argmax(lr_eval.fitted_probabilities))
    specs = build_what_if_slider_specs(X, sample_prepared_data.y, global_shap.importance_df, high_idx, top_k=5)
    sim = simulate_what_if_risk(
        lr_eval.pipeline,
        X.iloc[high_idx],
        {s.feature: s.clean_median for s in specs},
    )
    assert sim.simulated_probability < sim.original_probability


def test_threshold_effort_and_radon_analyzer(sample_prepared_data, trained_suite) -> None:
    """Verify threshold trade-offs, Effort-Aware lift, priority table, and Radon file analysis."""
    xgb_res = trained_suite.models["XGBoost"]
    low_th = evaluate_at_threshold(sample_prepared_data.y, xgb_res.oof_probabilities, threshold=0.20)
    high_th = evaluate_at_threshold(sample_prepared_data.y, xgb_res.oof_probabilities, threshold=0.80)
    assert low_th.recall >= high_th.recall

    effort = compute_effort_aware_curve(sample_prepared_data.y, xgb_res.oof_probabilities)
    assert effort.capture_at_20_pct > 20.0

    table = build_module_priority_table(
        sample_prepared_data.module_ids,
        sample_prepared_data.X,
        sample_prepared_data.y,
        xgb_res.fitted_probabilities,
    )
    assert table["Risk Olasılığı (%)"].is_monotonic_decreasing
    py_res = analyze_python_file(SAMPLE_COMPLEX_PYTHON_CODE, "order.py", xgb_res.pipeline, sample_prepared_data.X)
    assert py_res.promise_metrics["v(g)"] >= 10


def test_fastapi_end_to_end_workflow() -> None:
    """Verify FastAPI endpoints for engine telemetry, code/CSV scanning, SHAP, What-If, and Studio fallback."""
    store.active_engine_mode = "nasa_core"
    store.custom_bundle = None
    store.workspace = None

    client = TestClient(app)

    assert client.get("/api/health").json()["brand"] == "Revcode"

    eng_resp = client.get("/api/engine")
    assert eng_resp.status_code == 200
    assert eng_resp.json()["total_training_modules"] >= 10000

    # 1. Analyze built-in 6-module sample Python project
    ws_resp = client.post("/api/analyze/sample-project")
    assert ws_resp.status_code == 200
    ws_data = ws_resp.json()
    assert ws_data["has_workspace"] is True
    assert ws_data["total_modules"] == 6

    top_row_idx = ws_data["modules"][0]["row_index"]
    detail_resp = client.get(f"/api/workspace/modules/{top_row_idx}")
    assert detail_resp.status_code == 200
    detail_json = detail_resp.json()
    assert len(detail_json["local_shap"]) > 0
    assert detail_json["code_detail"] is not None

    # 2. Simulate What-If refactoring on the top-risk module
    clean_patch = {s["feature"]: s["clean_median"] for s in detail_json["what_if_sliders"]}
    wi_resp = client.post(
        "/api/workspace/what-if",
        json={"row_index": top_row_idx, "modified_values": clean_patch},
    )
    assert wi_resp.status_code == 200
    assert "simulated_pct" in wi_resp.json()

    # 3. Export QA CSV
    csv_export = client.get("/api/workspace/export-csv")
    assert csv_export.status_code == 200
    assert "text/csv" in csv_export.headers["content-type"]

    # 4. Studio custom non-PROMISE model training + automatic fallback on Python .py scan
    custom_df = pd.DataFrame(
        {
            "mod": [f"M-{i}" for i in range(40)],
            "jira_churn": np.linspace(1, 50, 40),
            "dev_count": [1, 2, 5, 8] * 10,
            "age_days": np.linspace(10, 300, 40),
            "defects": [0, 0, 0, 1] * 10,
        }
    )
    csv_buf = io.BytesIO(custom_df.to_csv(index=False).encode("utf-8"))
    insp = client.post("/api/studio/inspect-csv", files={"file": ("process.csv", csv_buf, "text/csv")})
    assert insp.status_code == 200

    tr = client.post(
        "/api/studio/train",
        json={
            "engine_title": "Süreç Modeli",
            "target_column": "defects",
            "feature_columns": ["jira_churn", "dev_count", "age_days"],
            "imbalance_strategy": "smote",
            "n_splits": 3,
            "activate_immediately": True,
        },
    )
    assert tr.status_code == 200
    assert tr.json()["active_engine"]["active_engine_mode"] == "custom"

    # Scanning Python code while non-PROMISE custom engine is active must gracefully fall back to NASA Core
    py_upload = client.post(
        "/api/analyze/code",
        files=[("files", ("billing.py", SAMPLE_COMPLEX_PYTHON_CODE.encode("utf-8"), "text/x-python"))],
    )
    assert py_upload.status_code == 200
    assert py_upload.json()["engine_fallback_notice"] is not None

    # Revert back to NASA Core cleanly
    rev = client.patch("/api/settings", json={"active_engine_mode": "nasa_core", "decision_threshold": 0.45})
    assert rev.status_code == 200
    assert rev.json()["engine"]["active_engine_mode"] == "nasa_core"


def test_polyglot_extraction_and_language_calibration() -> None:
    """Verify C++, TypeScript, Java, and Go static extraction and language verbosity calibration."""
    from src.code_analyzer import analyze_source_file
    from src.project_scanner import SAMPLE_POLYGLOT_PROJECT, scan_code_sources

    cpp_res = analyze_source_file(
        SAMPLE_POLYGLOT_PROJECT["engine/margin_risk_kernel.cpp"],
        filename="engine/margin_risk_kernel.cpp",
        normalize_language=True,
    )
    assert cpp_res.language == "C++"
    assert cpp_res.function_count >= 1
    assert cpp_res.promise_metrics["v(g)"] >= 8
    assert set(cpp_res.promise_metrics.keys()) == set(PROMISE_FEATURE_COLUMNS)
    # C++ verbosity (>1.0) deflates calibrated LOC while preserving structural v(g)
    assert cpp_res.calibrated_promise_metrics["loc"] < cpp_res.promise_metrics["loc"]
    assert cpp_res.calibrated_promise_metrics["v(g)"] == cpp_res.promise_metrics["v(g)"]

    scanned = scan_code_sources(list(SAMPLE_POLYGLOT_PROJECT.items()))
    assert len(scanned.module_ids) == 8
    assert {"Python", "C++", "TypeScript", "Java", "Go"}.issubset(set(scanned.languages_map.values()))


def test_git_process_metrics_and_local_repo_scan(tmp_path: Path) -> None:
    """Verify real `git log --numstat` extraction on a temporary multi-author polyglot Git repository."""
    import subprocess
    from src.git_analyzer import extract_git_metrics_from_repo, fuse_static_and_git_risk
    from src.project_scanner import scan_git_target

    repo = tmp_path / "poly_repo"
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init"], check=True, capture_output=True)

    py_file = repo / "service.py"
    cpp_file = repo / "kernel.cpp"
    py_file.write_text("def calc(x):\n    return x + 1 if x > 0 else 0\n", encoding="utf-8")
    cpp_file.write_text("int run(int a) { if (a > 1) return a * 2; return 0; }\n", encoding="utf-8")

    subprocess.run(["git", "-C", str(repo), "add", "."], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=DevA", "-c", "user.email=a@rev.io", "commit", "-m", "init"],
        check=True,
        capture_output=True,
    )

    py_file.write_text(
        "def calc(x):\n    if x > 10:\n        return x * 3\n    return x + 1 if x > 0 else 0\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=DevB", "-c", "user.email=b@rev.io", "commit", "-m", "update"],
        check=True,
        capture_output=True,
    )

    git_map = extract_git_metrics_from_repo(repo)
    assert "service.py" in git_map
    assert git_map["service.py"].commit_count == 2
    assert git_map["service.py"].unique_authors == 2
    assert git_map["service.py"].churn_lines > 0

    scanned, label = scan_git_target(str(repo))
    assert len(scanned.module_ids) == 2
    assert "Git Geçmişi Dahil" in label

    fused = fuse_static_and_git_risk(
        static_probabilities=np.array([0.40, 0.30]),
        module_ids=["service.py", "kernel.cpp"],
        git_metrics_map=git_map,
        git_weight=0.30,
    )
    assert fused.shape == (2,)
    assert all(0.0 < p < 1.0 for p in fused)


def test_polyglot_and_git_fastapi_endpoints() -> None:
    """Verify polyglot showcase, live language normalization toggle, multi-language upload, and Git endpoint."""
    store.active_engine_mode = "nasa_core"
    store.language_normalization = True
    client = TestClient(app)

    # 1. Polyglot + Git showcase
    poly_resp = client.post("/api/analyze/sample-polyglot")
    assert poly_resp.status_code == 200
    poly_data = poly_resp.json()
    assert poly_data["total_modules"] == 8
    assert poly_data["has_git_metrics"] is True
    assert len(poly_data["language_breakdown"]) == 5

    # 2. Toggle language normalization off and verify C++/Java scores shift upward when uncalibrated
    cpp_norm_risk = next(m["static_risk_pct"] for m in poly_data["modules"] if m["module_id"].endswith(".cpp"))
    off_resp = client.patch("/api/settings", json={"language_normalization": False})
    assert off_resp.status_code == 200
    cpp_raw_risk = next(
        m["static_risk_pct"] for m in off_resp.json()["workspace"]["modules"] if m["module_id"].endswith(".cpp")
    )
    assert cpp_raw_risk >= cpp_norm_risk

    # Restore normalization on
    client.patch("/api/settings", json={"language_normalization": True})

    # 3. Upload mixed .cpp + .ts + .py files directly to /api/analyze/code
    mixed_resp = client.post(
        "/api/analyze/code",
        files=[
            ("files", ("math_core.cpp", b"int f(int x){ if(x>0 && x<9){ return x*2; } return 0; }", "text/plain")),
            ("files", ("ui_state.ts", b"export function g(a: number){ return a > 2 ? a : 0; }", "text/plain")),
            ("files", ("helper.py", SAMPLE_COMPLEX_PYTHON_CODE.encode("utf-8"), "text/x-python")),
        ],
    )
    assert mixed_resp.status_code == 200
    assert mixed_resp.json()["total_modules"] == 3

    # 4. Scan current Revcode Git workspace ("." shortcut)
    self_git = client.post("/api/analyze/git", json={"target": "."})
    assert self_git.status_code == 200
    self_data = self_git.json()
    assert self_data["has_git_metrics"] is True
    assert self_data["total_modules"] >= 10

    # 5. Export CSV includes Dil, Git Commit, "Eşik Üstü" labels, and threshold-only filtered CSV
    csv_text = client.get("/api/workspace/export-csv").text
    assert "Dil" in csv_text
    assert "Git Commit" in csv_text
    assert "Eşik Üstü" in csv_text or "Temiz" in csv_text

    client.patch("/api/settings", json={"decision_threshold": 0.35})
    above_csv = client.get("/api/workspace/export-csv?only_above_threshold=true").text
    above_df = pd.read_csv(io.StringIO(above_csv))
    assert (above_df["Tahmin (Eşik)"] == "Eşik Üstü").all()


def test_live_model_family_switching_across_rf_logreg_xgboost() -> None:
    """Verify live switching between Random Forest, Logistic Regression, and XGBoost re-scores workspace and What-If."""
    store.active_engine_mode = "nasa_core"
    store._nasa_core = None  # reload fresh 3-model bundle from disk
    client = TestClient(app)

    eng_init = client.get("/api/engine").json()
    assert set(eng_init["available_models"]) == {"Random Forest", "XGBoost", "Logistic Regression"}
    assert eng_init["cv_winner_model"] == "Random Forest"

    client.post("/api/analyze/sample-polyglot")

    # Switch to Logistic Regression and verify monotonic -30% What-If drop on top-risk module
    sw_lr = client.patch("/api/settings", json={"selected_model": "Logistic Regression"})
    assert sw_lr.status_code == 200
    assert sw_lr.json()["engine"]["champion_model"] == "Logistic Regression"
    assert sw_lr.json()["workspace"]["engine_used_model"] == "Logistic Regression"

    top_row = sw_lr.json()["workspace"]["modules"][0]["row_index"]
    det = client.get(f"/api/workspace/modules/{top_row}").json()
    patch_30 = {
        s["feature"]: (s["current_value"] / 0.7 if s["feature"] == "l" else s["current_value"] * 0.7)
        for s in det["what_if_sliders"]
        if s["feature"] != "lOComment"
    }
    wi_lr = client.post("/api/workspace/what-if", json={"row_index": top_row, "modified_values": patch_30}).json()
    assert wi_lr["simulated_pct"] < wi_lr["original_pct"]

    # Switch to XGBoost and then back to Random Forest
    sw_xgb = client.patch("/api/settings", json={"selected_model": "XGBoost"})
    assert sw_xgb.status_code == 200
    assert sw_xgb.json()["engine"]["champion_model"] == "XGBoost"

    sw_rf = client.patch("/api/settings", json={"selected_model": "Random Forest", "decision_threshold": 0.50})
    assert sw_rf.status_code == 200
    assert sw_rf.json()["engine"]["champion_model"] == "Random Forest"

