"""Polyglot static code metric extraction (Radon + Lizard + Pygments), language calibration, and risk analysis."""

from __future__ import annotations

import ast
import math
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Mapping

import lizard
import numpy as np
import pandas as pd
from imblearn.pipeline import Pipeline as ImbPipeline
from pygments import lex
from pygments.lexers import TextLexer, get_lexer_for_filename
from pygments.token import Comment, Keyword, Literal, Name, Operator, Punctuation, Text
from radon.complexity import cc_rank, cc_visit
from radon.metrics import h_visit, mi_rank, mi_visit
from radon.raw import analyze as raw_analyze

from src.modeling import assign_risk_tier

SUPPORTED_CODE_EXTENSIONS: dict[str, str] = {
    ".py": "Python",
    ".c": "C",
    ".h": "C",
    ".cpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".hpp": "C++",
    ".hh": "C++",
    ".java": "Java",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".go": "Go",
    ".cs": "C#",
    ".rs": "Rust",
    ".kt": "Kotlin",
    ".php": "PHP",
    ".rb": "Ruby",
}

# Empirical syntactic verbosity multipliers grounded in:
# 1) Capers Jones, "Applied Software Measurement" — LOC per Function Point (LOC/FP):
#    Python ~21, Ruby ~21, JS ~24, Go ~40, C++ ~53, Java ~53, C# ~55, C ~60 (lower bound of 60-170).
# 2) Nanz & Furia (2015), "A Comparative Study of Programming Languages in Rosetta Code" (ICSE):
#    Scripting languages (Python) are ~1.5x-3x more concise than enterprise OOP (Java/C++/C#).
# We use conservative damped scaling sqrt(LOC_FP / 21.0) so verbose languages are fairly
# deflated without over-penalizing or zeroing out low-level C/C++ structural size signals.
LANGUAGE_VERBOSITY_FACTORS: dict[str, float] = {
    "Python": 1.00,
    "Ruby": 1.00,
    "JavaScript": 1.07,
    "PHP": 1.18,
    "Kotlin": 1.21,
    "TypeScript": 1.23,
    "Rust": 1.33,
    "Go": 1.38,
    "C++": 1.59,
    "Java": 1.59,
    "C#": 1.62,
    "C": 1.69,
}

SIZE_SCALED_METRICS: tuple[str, ...] = (
    "loc",
    "lOCode",
    "lOComment",
    "lOBlank",
    "lOCodeAndComment",
    "n",
    "total_Op",
    "total_Opnd",
    "v",
    "e",
    "b",
    "t",
)

VOCAB_SCALED_METRICS: tuple[str, ...] = (
    "uniq_Op",
    "uniq_Opnd",
)

POLYGLOT_DECISION_KEYWORDS: frozenset[str] = frozenset(
    {
        "if",
        "elif",
        "for",
        "foreach",
        "while",
        "case",
        "catch",
        "except",
        "match",
        "when",
    }
)

POLYGLOT_DECISION_OPERATORS: frozenset[str] = frozenset({"&&", "||", "?", "??", "and", "or"})

POLYGLOT_UNSTRUCTURED_JUMPS: frozenset[str] = frozenset(
    {"break", "continue", "goto", "throw", "raise", "panic", "catch", "except"}
)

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
    """Extracted static code metrics, function-level breakdown, language metadata, and defect risk."""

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
    language: str = "Python"
    language_verbosity: float = 1.0
    calibrated_promise_metrics: dict[str, float] = field(default_factory=dict)


def detect_language_from_filename(filename: str) -> str | None:
    """Detect programming language name from file extension, or None if unsupported."""
    posix = PurePosixPath(filename.replace("\\", "/"))
    suffix = posix.suffix.lower()
    return SUPPORTED_CODE_EXTENSIONS.get(suffix)


def calibrate_metrics_for_language(
    raw_metrics: Mapping[str, float],
    language: str,
) -> dict[str, float]:
    """
    Normalize language-dependent size and Halstead volume metrics onto a common cross-language scale.

    Verbose brace/boilerplate languages (Java, C#, C++, Go, TypeScript) have size/token metrics
    deflated by their empirical verbosity factor so polyglot modules compete on logical complexity
    rather than syntactic verbosity. Topological complexity (v(g), ev(g), iv(g), branchCount) is preserved.
    """
    factor = float(LANGUAGE_VERBOSITY_FACTORS.get(language, 1.0))
    calibrated = {k: float(v) for k, v in raw_metrics.items()}
    if abs(factor - 1.0) < 1e-6:
        return calibrated

    for col in SIZE_SCALED_METRICS:
        if col in calibrated:
            calibrated[col] = round(calibrated[col] / factor, 4)

    sqrt_factor = math.sqrt(factor)
    for col in VOCAB_SCALED_METRICS:
        if col in calibrated:
            calibrated[col] = round(calibrated[col] / sqrt_factor, 4)

    # Keep Halstead derived ratios consistent after calibration
    if calibrated.get("d", 0.0) > 0:
        calibrated["i"] = round(calibrated["v"] / calibrated["d"], 2)
    return calibrated


def _count_ast_structural_proxies(tree: ast.AST, file_vg: float) -> tuple[float, float]:
    """Approximate McCabe essential complexity ev(g) and design complexity iv(g) from Python AST."""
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
    """Parse Python source code with Radon + AST and map measurements to NASA PROMISE metrics."""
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


def _extract_non_python_metrics(
    source_code: str,
    filename: str,
) -> tuple[dict[str, float], float, str, pd.DataFrame, float, float]:
    """
    Extract 21 NASA PROMISE metrics, function-level complexity, and Maintainability Index
    for C, C++, Java, TypeScript, JavaScript, Go, C#, Rust, Kotlin, PHP, and Ruby using Lizard + Pygments.
    """
    if not source_code or not source_code.strip():
        raise ValueError("Source code cannot be empty.")

    try:
        lexer = get_lexer_for_filename(filename, stripnl=False)
    except Exception:
        lexer = TextLexer(stripnl=False)

    lines = source_code.splitlines()
    loc = float(len(lines))
    blank_lines = sum(1 for ln in lines if not ln.strip())

    # Tokenize once with Pygments to measure per-line code/comment presence and Halstead operators/operands
    line_has_code = [False] * max(len(lines), 1)
    line_has_comment = [False] * max(len(lines), 1)

    operators: list[str] = []
    operands: list[str] = []
    decision_tokens = 0
    unstructured_jumps = 0
    call_like_tokens = 0

    cur_line = 0
    prev_tok_was_name = False

    for ttype, val in lex(source_code, lexer):
        newlines = val.count("\n")
        if ttype in Text or not val.strip():
            cur_line = min(cur_line + newlines, max(len(lines) - 1, 0))
            continue

        stripped = val.strip()
        span_lines = range(cur_line, min(cur_line + newlines + 1, len(lines)))

        if ttype in Comment:
            for idx in span_lines:
                if lines[idx].strip():
                    line_has_comment[idx] = True
        else:
            for idx in span_lines:
                if lines[idx].strip():
                    line_has_code[idx] = True

            if ttype in Keyword:
                operators.append(stripped)
                low = stripped.lower()
                if low in POLYGLOT_DECISION_KEYWORDS:
                    decision_tokens += 1
                if low in POLYGLOT_UNSTRUCTURED_JUMPS:
                    unstructured_jumps += 1
                prev_tok_was_name = False
            elif ttype in Operator:
                operators.append(stripped)
                if stripped in POLYGLOT_DECISION_OPERATORS:
                    decision_tokens += 1
                prev_tok_was_name = False
            elif ttype in Punctuation:
                if stripped in ("(", "{", "[", ";", ",", "."):
                    operators.append(stripped)
                if stripped == "(" and prev_tok_was_name:
                    call_like_tokens += 1
                prev_tok_was_name = False
            elif ttype in Name or ttype in Literal:
                operands.append(stripped)
                prev_tok_was_name = ttype in Name
            else:
                prev_tok_was_name = False

        cur_line = min(cur_line + newlines, max(len(lines) - 1, 0))

    lo_code_and_comment = float(
        sum(1 for c, cm in zip(line_has_code, line_has_comment) if c and cm)
    )
    lo_code = float(sum(1 for c, cm in zip(line_has_code, line_has_comment) if c and not cm))
    lo_comment = float(sum(1 for c, cm in zip(line_has_code, line_has_comment) if cm and not c))
    lo_blank = float(blank_lines)

    # Function-level cyclomatic complexity via Lizard
    liz = lizard.analyze_file.analyze_source_code(filename, source_code)
    fn_rows: list[dict[str, object]] = []
    complexities: list[float] = []
    decision_points = 0

    for fn in liz.function_list:
        comp = float(fn.cyclomatic_complexity)
        complexities.append(comp)
        decision_points += max(int(comp) - 1, 0)
        start_ln = int(getattr(fn, "start_line", 1))
        end_ln = int(getattr(fn, "end_line", start_ln))
        fn_rows.append(
            {
                "Fonksiyon / Metot": str(fn.name),
                "Başlangıç Satırı": start_ln,
                "Satır Uzunluğu": max(end_ln - start_ln + 1, int(getattr(fn, "length", 1))),
                "Karmaşıklık v(g)": int(comp),
                "Risk Sınıfı (A-F)": str(cc_rank(comp)),
            }
        )

    if complexities:
        file_vg = float(max(1 + decision_points, 1 + int(decision_tokens * 0.5)))
        max_cc = float(max(complexities))
        avg_cc = float(np.mean(complexities))
    else:
        file_vg = float(1 + decision_tokens)
        max_cc = file_vg
        avg_cc = file_vg

    functions_df = pd.DataFrame(fn_rows)
    if not functions_df.empty:
        functions_df = functions_df.sort_values(by="Karmaşıklık v(g)", ascending=False).reset_index(drop=True)

    evg = float(np.clip(1 + unstructured_jumps, 1.0, max(file_vg, 1.0)))
    coupled_est = min(int(round(file_vg * 0.65)), max(1, call_like_tokens // 2))
    ivg = float(np.clip(1 + coupled_est, 1.0, max(file_vg, 1.0)))
    branch_count = float(1 if file_vg <= 1 else 2 * (file_vg - 1) + 1)

    # Halstead Software Science computations
    h1 = float(max(len(set(operators)), 1))
    h2 = float(max(len(set(operands)), 1))
    N1 = float(max(len(operators), 1))
    N2 = float(max(len(operands), 1))
    n_len = N1 + N2
    vocab = max(h1 + h2, 2.0)
    volume = float(round(n_len * math.log2(vocab), 2))
    difficulty = float(round((h1 / 2.0) * (N2 / h2), 2))
    level = float(round(1.0 / difficulty, 4)) if difficulty > 0 else 1.0
    intelligence = float(round(volume / difficulty, 2)) if difficulty > 0 else volume
    effort = float(round(difficulty * volume, 2))
    time_est = float(round(effort / 18.0, 2))
    bugs_est = float(round(volume / 3000.0, 4))

    # SEI Maintainability Index (0..100 scale compatible with Radon)
    sloc_for_mi = max(lo_code + lo_code_and_comment, 1.0)
    vol_for_mi = max(volume, 1.0)
    comment_ratio = (lo_comment + lo_code_and_comment) / max(loc, 1.0)
    raw_mi = (
        171.0
        - 5.2 * math.log(vol_for_mi)
        - 0.23 * file_vg
        - 16.2 * math.log(sloc_for_mi)
        + 50.0 * math.sin(math.sqrt(2.4 * comment_ratio))
    )
    mi_score = float(round(np.clip((raw_mi / 171.0) * 100.0, 0.0, 100.0), 2))
    mi_grade = str(mi_rank(mi_score))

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
        "uniq_Op": h1,
        "uniq_Opnd": h2,
        "total_Op": N1,
        "total_Opnd": N2,
        "branchCount": branch_count,
    }
    return promise_metrics, mi_score, mi_grade, functions_df, max_cc, avg_cc


def extract_polyglot_metrics(
    source_code: str,
    filename: str,
) -> tuple[str, dict[str, float], float, str, pd.DataFrame, float, float]:
    """Dispatch source code extraction to Radon (Python) or Lizard+Pygments (all other languages)."""
    language = detect_language_from_filename(filename) or "Python"
    if language == "Python":
        metrics, mi, rank, fn_df, max_cc, avg_cc = extract_python_metrics(source_code)
    else:
        metrics, mi, rank, fn_df, max_cc, avg_cc = _extract_non_python_metrics(source_code, filename)
    return language, metrics, mi, rank, fn_df, max_cc, avg_cc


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
    comment_ratio = (metrics["lOComment"] + metrics.get("lOCodeAndComment", 0.0)) / max(loc, 1.0)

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
            "İç içe karar bloklarını erken dönüş (Guard Clause) ve küçük yardımcı fonksiyonlara bölün."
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
            "Kritik iş kuralları için açıklayıcı yorum ve arayüz dokümantasyonu ekleyin."
        )

    if not advice:
        advice.append(
            "Kod metrikleri sağlıklı sınırlarda (düşük karmaşıklık ve yüksek bakım indeksi). "
            "Standart kod inceleme (code review) süreci yeterlidir."
        )

    return rule_prob, advice


def analyze_source_file(
    source_code: str,
    filename: str = "uploaded_module.py",
    trained_pipeline: ImbPipeline | None = None,
    reference_X: pd.DataFrame | None = None,
    normalize_language: bool = True,
) -> PythonStaticAnalysisResult:
    """
    Perform polyglot single-file static analysis, apply language verbosity calibration,
    and compute hybrid model + rule defect risk.
    """
    language, raw_metrics, mi_score, mi_grade, functions_df, max_cc, avg_cc = extract_polyglot_metrics(
        source_code=source_code,
        filename=filename,
    )
    verbosity = float(LANGUAGE_VERBOSITY_FACTORS.get(language, 1.0))
    calibrated_metrics = calibrate_metrics_for_language(raw_metrics, language=language)
    scoring_metrics = calibrated_metrics if normalize_language else raw_metrics

    rule_prob, advice = _compute_static_rule_risk(scoring_metrics, mi_score=mi_score, max_cc=max_cc)

    model_prob: float | None = None
    matched_ratio = 0.0

    if trained_pipeline is not None and reference_X is not None and not reference_X.empty:
        promise_lower_map = {k.lower(): v for k, v in scoring_metrics.items()}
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
        promise_metrics=raw_metrics,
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
        language=language,
        language_verbosity=verbosity,
        calibrated_promise_metrics=calibrated_metrics,
    )


def analyze_python_file(
    source_code: str,
    filename: str = "uploaded_module.py",
    trained_pipeline: ImbPipeline | None = None,
    reference_X: pd.DataFrame | None = None,
) -> PythonStaticAnalysisResult:
    """Backwards-compatible Python static analysis entrypoint."""
    return analyze_source_file(
        source_code=source_code,
        filename=filename,
        trained_pipeline=trained_pipeline,
        reference_X=reference_X,
        normalize_language=False,
    )
