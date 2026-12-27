"""Isolated single-file Python static metric extraction (Radon) and hybrid defect risk estimation."""

from __future__ import annotations

import ast
from dataclasses import dataclass

import numpy as np
import pandas as pd
from imblearn.pipeline import Pipeline as ImbPipeline
from radon.complexity import cc_rank, cc_visit
from radon.metrics import h_visit, mi_rank, mi_visit
from radon.raw import analyze as raw_analyze

from src.modeling import assign_risk_tier

SAMPLE_COMPLEX_PYTHON_CODE: str = '''"""Sample order billing and discount processor for live static defect risk analysis."""


def process_enterprise_order(order, customer, inventory, promo_rules, tax_table):
    if order is None or customer is None:
        return {"status": "error", "reason": "missing_payload"}

    subtotal = 0.0
    backorder_items = []
    hazardous_fee = 0.0

    for item in order.get("items", []):
        sku = item.get("sku")
        qty = item.get("qty", 0)
        price = item.get("unit_price", 0.0)
        if qty <= 0 or price < 0:
            continue

        stock = inventory.get(sku, 0)
        if stock < qty:
            if customer.get("tier") == "platinum" and item.get("allow_split", False):
                backorder_items.append((sku, qty - stock))
                qty = max(stock, 0)
            else:
                return {"status": "rejected", "reason": f"out_of_stock:{sku}"}

        line_total = qty * price
        if item.get("category") == "hazardous":
            if qty > 10:
                hazardous_fee += line_total * 0.14 + 45.0
            else:
                hazardous_fee += line_total * 0.09 + 20.0
        elif item.get("category") == "fragile" and order.get("express"):
            hazardous_fee += 18.5 * qty

        subtotal += line_total

    discount = 0.0
    tier = customer.get("tier", "standard")
    if tier == "platinum":
        discount = subtotal * 0.15 if subtotal > 2500 else subtotal * 0.08
    elif tier == "gold":
        discount = subtotal * 0.10 if subtotal > 2500 else subtotal * 0.05
    elif tier == "silver" and subtotal > 1500:
        discount = subtotal * 0.04

    promo_code = order.get("promo_code")
    if promo_code and promo_code in promo_rules:
        rule = promo_rules[promo_code]
        if subtotal >= rule.get("min_spend", 0):
            if rule.get("type") == "percent":
                discount = max(discount, subtotal * (rule.get("value", 0) / 100.0))
            elif rule.get("type") == "fixed":
                discount += rule.get("value", 0)

    taxable = max(subtotal - discount + hazardous_fee, 0.0)
    region = customer.get("region", "TR-34")
    tax_rate = tax_table.get(region, 0.20)
    if customer.get("tax_exempt") and region != "INTL":
        tax_rate = 0.0

    grand_total = round(taxable * (1.0 + tax_rate), 2)
    return {
        "status": "approved",
        "subtotal": round(subtotal, 2),
        "discount": round(discount, 2),
        "fees": round(hazardous_fee, 2),
        "grand_total": grand_total,
        "backorders": backorder_items,
    }
'''


@dataclass
class PythonStaticAnalysisResult:
    """Extracted static code metrics, function-level breakdown, and hybrid defect risk assessment."""

    filename: str
    promise_metrics: dict[str, float]
    maintainability_index: float
    maintainability_rank: str
    max_function_cc: float
    avg_function_cc: float
    function_count: int
    functions_df: pd.DataFrame
    rule_risk_probability: float
    model_risk_probability: float | None
    hybrid_risk_probability: float
    matched_feature_ratio: float
    risk_tier: str
    recommendations_tr: list[str]


def _count_ast_structural_proxies(tree: ast.AST, file_vg: float) -> tuple[float, float]:
    """
    Approximate McCabe essential complexity ev(g) and design complexity iv(g) from Python AST.

    - ev(g) rises with unstructured control-flow jumps (break, continue, early nested returns, try/except).
    - iv(g) rises with decision branches coupled to function/method calls.
    """
    unstructured_jumps = 0
    call_coupled_branches = 0

    for node in ast.walk(tree):
        if isinstance(node, (ast.Break, ast.Continue, ast.Raise, ast.ExceptHandler)):
            unstructured_jumps += 1
        elif isinstance(node, (ast.If, ast.While, ast.For)):
            has_call = any(isinstance(child, ast.Call) for child in ast.walk(node))
            if has_call:
                call_coupled_branches += 1

    evg = float(np.clip(1 + unstructured_jumps, 1, max(file_vg, 1.0)))
    ivg = float(np.clip(1 + call_coupled_branches, 1, max(file_vg, 1.0)))
    return evg, ivg


def extract_python_metrics(source_code: str) -> tuple[dict[str, float], float, str, pd.DataFrame, float, float]:
    """
    Parse Python source code with Radon + AST and map measurements to NASA PROMISE metrics.
    """
    if not source_code or not source_code.strip():
        raise ValueError("Python source code cannot be empty.")

    try:
        tree = ast.parse(source_code)
    except SyntaxError as exc:
        raise ValueError(f"Syntax error in Python file (line {exc.lineno}): {exc.msg}") from exc

    raw_stats = raw_analyze(source_code)
    cc_blocks = cc_visit(source_code)
    halstead_obj = h_visit(source_code)
    mi_score = float(mi_visit(source_code, multi=True))
    mi_grade = str(mi_rank(mi_score))

    # Separate callable blocks (functions/methods) from class containers to avoid double counting
    callable_blocks = [b for b in cc_blocks if getattr(b, "letter", "") in ("F", "M")]
    if not callable_blocks and cc_blocks:
        callable_blocks = list(cc_blocks)

    fn_rows: list[dict[str, object]] = []
    decision_points = 0
    complexities: list[float] = []

    for block in callable_blocks:
        comp = float(block.complexity)
        complexities.append(comp)
        decision_points += max(int(comp) - 1, 0)
        lineno = int(getattr(block, "lineno", 1))
        endline = int(getattr(block, "endline", lineno))
        fn_rows.append(
            {
                "Fonksiyon / Metot": str(block.name),
                "Başlangıç Satırı": lineno,
                "Satır Uzunluğu": max(endline - lineno + 1, 1),
                "Karmaşıklık v(g)": int(comp),
                "Risk Sınıfı (A-F)": str(cc_rank(comp)),
            }
        )

    if complexities:
        file_vg = float(1 + decision_points)
        max_cc = float(max(complexities))
        avg_cc = float(np.mean(complexities))
    else:
        # Script-level top-level branching without def blocks
        top_decisions = sum(
            1
            for node in ast.walk(tree)
            if isinstance(node, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.With, ast.BoolOp))
        )
        file_vg = float(1 + top_decisions)
        max_cc = file_vg
        avg_cc = file_vg

    functions_df = pd.DataFrame(fn_rows)
    if not functions_df.empty:
        functions_df = functions_df.sort_values(by="Karmaşıklık v(g)", ascending=False).reset_index(drop=True)

    evg, ivg = _count_ast_structural_proxies(tree, file_vg=file_vg)
    branch_count = float(1 if file_vg <= 1 else 2 * (file_vg - 1) + 1)

    h_tot = halstead_obj.total
    uniq_op = float(h_tot.h1)
    uniq_opnd = float(h_tot.h2)
    total_op = float(h_tot.N1)
    total_opnd = float(h_tot.N2)
    n_len = float(h_tot.length)
    volume = float(round(h_tot.volume, 2))
    difficulty = float(round(h_tot.difficulty, 2))
    effort = float(round(h_tot.effort, 2))
    time_est = float(round(h_tot.time, 2))
    bugs_est = float(round(h_tot.bugs, 4))
    level = float(round(1.0 / difficulty, 4)) if difficulty > 0 else 1.0
    intelligence = float(round(volume / difficulty, 2)) if difficulty > 0 else volume

    loc = float(raw_stats.loc)
    lo_code = float(raw_stats.sloc)
    lo_comment = float(raw_stats.comments + raw_stats.multi)
    lo_blank = float(raw_stats.blank)
    lo_code_and_comment = float(max(raw_stats.loc - lo_code - lo_comment - lo_blank, 0.0))

    promise_metrics: dict[str, float] = {
        "loc": loc,
        "v(g)": file_vg,
        "ev(g)": evg,
        "iv(g)": ivg,
        "n": n_len,
        "v": volume,
        "l": level,
        "d": difficulty,
        "i": intelligence,
        "e": effort,
        "b": bugs_est,
        "t": time_est,
        "lOCode": lo_code,
        "lOComment": lo_comment,
        "lOBlank": lo_blank,
        "lOCodeAndComment": lo_code_and_comment,
        "uniq_Op": uniq_op,
        "uniq_Opnd": uniq_opnd,
        "total_Op": total_op,
        "total_Opnd": total_opnd,
        "branchCount": branch_count,
    }

    return promise_metrics, mi_score, mi_grade, functions_df, max_cc, avg_cc


def _compute_static_rule_risk(
    metrics: dict[str, float],
    mi_score: float,
    max_cc: float,
) -> tuple[float, list[str]]:
    """Calculate heuristic static analysis defect risk in [0.03, 0.97] and actionable advice."""
    vg = metrics["v(g)"]
    loc = metrics["loc"]
    effort = metrics["e"]
    bugs = metrics["b"]
    comment_ratio = metrics["lOComment"] / max(loc, 1.0)

    # Smooth normalized risk components based on IEEE / McCabe / Oman thresholds
    cc_component = np.clip((max(max_cc, vg * 0.75) - 4.0) / 22.0, 0.0, 1.0)
    mi_component = np.clip((78.0 - mi_score) / 55.0, 0.0, 1.0)
    effort_component = np.clip(np.log1p(effort) / np.log1p(120000.0), 0.0, 1.0)
    loc_component = np.clip((loc - 25.0) / 320.0, 0.0, 1.0)
    doc_penalty = 0.08 if (loc > 30 and comment_ratio < 0.05) else 0.0

    raw_score = (
        0.08
        + 0.34 * cc_component
        + 0.24 * mi_component
        + 0.20 * effort_component
        + 0.14 * loc_component
        + doc_penalty
    )
    rule_prob = float(np.clip(raw_score, 0.03, 0.97))

    advice: list[str] = []
    if max_cc >= 15 or vg >= 20:
        advice.append(
            f"Döngüsel karmaşıklık yüksek (v(g)={int(vg)}, maks. fonksiyon={int(max_cc)}). "
            "İç içe if/elif bloklarını Guard Clause ve küçük yardımcı fonksiyonlara bölün."
        )
    elif max_cc >= 10:
        advice.append(
            f"Orta-üst karar karmaşıklığı tespit edildi (maks. fonksiyon v(g)={int(max_cc)}). "
            "Birim test kapsama oranını bu dallar için artırın."
        )

    if mi_score < 50:
        advice.append(
            f"Bakım Yapılabilirlik İndeksi düşük ({mi_score:.1f}/100). "
            "Modül sorumluluklarını (Single Responsibility) ayrıştırın."
        )

    if effort > 25000 or bugs > 0.35:
        advice.append(
            f"Halstead bilişsel eforu yüksek (e={effort:,.0f}, tahmini b={bugs:.2f}). "
            "Tekrarlayan operatör/operand ifadelerini sabitlere veya veri yapılarına taşıyın."
        )

    if loc > 30 and comment_ratio < 0.06:
        advice.append(
            f"Dokümantasyon yoğunluğu düşük (%{comment_ratio * 100:.1f}). "
            "Kritik iş kuralları için docstring ve açıklayıcı yorum ekleyin."
        )

    if not advice:
        advice.append(
            "Kod metrikleri sağlıklı sınırlarda (düşük karmaşıklık ve yüksek bakım indeksi). "
            "Standart kod inceleme (code review) süreci yeterlidir."
        )

    return rule_prob, advice


def analyze_python_file(
    source_code: str,
    filename: str = "uploaded_module.py",
    trained_pipeline: ImbPipeline | None = None,
    reference_X: pd.DataFrame | None = None,
) -> PythonStaticAnalysisResult:
    """
    Perform isolated single-file static analysis and compute hybrid model + rule defect risk.
    """
    promise_metrics, mi_score, mi_grade, functions_df, max_cc, avg_cc = extract_python_metrics(source_code)
    rule_prob, advice = _compute_static_rule_risk(promise_metrics, mi_score=mi_score, max_cc=max_cc)

    model_prob: float | None = None
    matched_ratio = 0.0

    if trained_pipeline is not None and reference_X is not None and not reference_X.empty:
        promise_lower_map = {k.lower(): v for k, v in promise_metrics.items()}
        medians = reference_X.median(numeric_only=True)
        aligned_values: dict[str, float] = {}
        matched_count = 0

        for col in reference_X.columns:
            key = col.lower()
            if key in promise_lower_map:
                aligned_values[col] = float(promise_lower_map[key])
                matched_count += 1
            else:
                aligned_values[col] = float(medians.get(col, 0.0))

        matched_ratio = matched_count / max(len(reference_X.columns), 1)
        if matched_ratio >= 0.25:
            input_df = pd.DataFrame([aligned_values], columns=reference_X.columns)
            model_prob = float(trained_pipeline.predict_proba(input_df)[0, 1])

    if model_prob is not None:
        model_weight = 0.70 if matched_ratio >= 0.60 else 0.45
        hybrid_prob = float(np.clip(model_weight * model_prob + (1.0 - model_weight) * rule_prob, 0.01, 0.99))
    else:
        hybrid_prob = rule_prob

    risk_tier = assign_risk_tier([hybrid_prob])[0]

    return PythonStaticAnalysisResult(
        filename=filename,
        promise_metrics=promise_metrics,
        maintainability_index=mi_score,
        maintainability_rank=mi_grade,
        max_function_cc=max_cc,
        avg_function_cc=avg_cc,
        function_count=len(functions_df),
        functions_df=functions_df,
        rule_risk_probability=rule_prob,
        model_risk_probability=model_prob,
        hybrid_risk_probability=hybrid_prob,
        matched_feature_ratio=matched_ratio,
        risk_tier=risk_tier,
        recommendations_tr=advice,
    )
