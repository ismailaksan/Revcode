"""Multi-file Python (.py) and .zip archive static metric scanner for Revcode workspaces."""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Mapping, Sequence

import pandas as pd

from src.code_analyzer import PythonStaticAnalysisResult, analyze_python_file
from src.data_loader import PROMISE_FEATURE_COLUMNS

IGNORED_PATH_PARTS: frozenset[str] = frozenset(
    {
        "__pycache__",
        ".git",
        ".venv",
        "venv",
        "env",
        "node_modules",
        ".pytest_cache",
        ".mypy_cache",
        "dist",
        "build",
        "site-packages",
    }
)

MAX_ZIP_PYTHON_FILES = 250
MAX_TOTAL_SOURCE_BYTES = 10 * 1024 * 1024  # 10 MB safety cap

SAMPLE_REVCODE_PROJECT: dict[str, str] = {
    "checkout/order_orchestrator.py": '''"""Enterprise checkout orchestrator handling stock reservation, tiered promos, and tax rules."""


def orchestrate_checkout(order, customer, stock_map, promo_registry, tax_matrix, fraud_flags):
    if not order or not customer:
        return {"ok": False, "code": "INVALID_CONTEXT"}

    if customer.get("id") in fraud_flags and not customer.get("manual_override"):
        if order.get("amount_hint", 0) > 250 or customer.get("chargebacks", 0) > 0:
            return {"ok": False, "code": "FRAUD_HOLD"}

    gross = 0.0
    surcharge = 0.0
    reserved = []
    split_shipments = []

    for line in order.get("lines", []):
        sku = line.get("sku")
        qty = line.get("qty", 0)
        price = line.get("price", 0.0)
        if not sku or qty <= 0 or price < 0:
            continue

        avail = stock_map.get(sku, 0)
        if avail < qty:
            if customer.get("tier") in ("enterprise", "vip") and line.get("splittable"):
                split_shipments.append({"sku": sku, "backorder": qty - max(avail, 0)})
                qty = max(avail, 0)
            elif order.get("allow_substitutes") and line.get("substitute_sku"):
                sub_sku = line["substitute_sku"]
                if stock_map.get(sub_sku, 0) >= qty:
                    sku = sub_sku
                else:
                    return {"ok": False, "code": f"STOCK_SHORTAGE:{sku}"}
            else:
                return {"ok": False, "code": f"STOCK_SHORTAGE:{sku}"}

        if qty == 0:
            continue

        reserved.append((sku, qty))
        line_sum = qty * price
        gross += line_sum

        kind = line.get("shipping_class", "standard")
        if kind == "hazmat":
            surcharge += (line_sum * 0.14 + 48.0) if qty > 8 else (line_sum * 0.09 + 22.0)
        elif kind == "cold_chain":
            surcharge += 35.0 + (4.5 * qty if order.get("express") else 2.0 * qty)
        elif kind == "oversized" and order.get("floor_delivery"):
            surcharge += 65.0

    discount = 0.0
    tier = customer.get("tier", "standard")
    if tier == "enterprise":
        discount = gross * 0.18 if gross > 5000 else (gross * 0.12 if gross > 1500 else gross * 0.07)
    elif tier == "vip":
        discount = gross * 0.12 if gross > 3000 else gross * 0.06
    elif tier == "plus" and gross > 1200:
        discount = gross * 0.04

    code = order.get("coupon")
    if code and code in promo_registry:
        promo = promo_registry[code]
        if gross >= promo.get("min_gross", 0) and not promo.get("expired"):
            if promo.get("mode") == "pct":
                cand = gross * (promo.get("val", 0) / 100.0)
                discount = (discount + cand * 0.5) if promo.get("stackable") else max(discount, cand)
            elif promo.get("mode") == "flat":
                discount += promo.get("val", 0)

    taxable = max(gross - discount + surcharge, 0.0)
    region = customer.get("region", "TR-34")
    vat = 0.0 if (customer.get("tax_exempt") and region != "EXPORT") else tax_matrix.get(region, 0.20)
    total = round(taxable * (1.0 + vat), 2)

    return {
        "ok": True,
        "gross": round(gross, 2),
        "discount": round(discount, 2),
        "surcharge": round(surcharge, 2),
        "total": total,
        "reserved": reserved,
        "backorders": split_shipments,
    }
''',
    "payments/retry_gateway.py": '''"""Payment gateway adapter with exponential retry classification and fallback routing."""


def execute_payment_attempt(client, primary_gw, backup_gw, payload, policy):
    max_attempts = policy.get("max_attempts", 3)
    amount = payload.get("amount", 0.0)
    currency = payload.get("currency", "TRY")

    if amount <= 0:
        return {"charged": False, "error": "NON_POSITIVE_AMOUNT"}

    active_gw = primary_gw
    last_err = "UNKNOWN"

    for attempt in range(1, max_attempts + 1):
        resp = client.send(active_gw, amount=amount, currency=currency, token=payload.get("token"))
        status = resp.get("status")

        if status == "captured":
            return {"charged": True, "tx_id": resp.get("tx_id"), "gateway": active_gw, "attempts": attempt}

        err_code = resp.get("error_code", "GENERIC")
        last_err = err_code

        if err_code in ("INSUFFICIENT_FUNDS", "CARD_EXPIRED", "STOLEN_CARD"):
            return {"charged": False, "error": err_code, "retryable": False}

        if err_code in ("GATEWAY_TIMEOUT", "UPSTREAM_502") and backup_gw:
            if attempt >= 1 and policy.get("allow_failover", True):
                active_gw = backup_gw

        if currency != "TRY" and amount > 10000 and err_code == "FX_LIMIT":
            return {"charged": False, "error": "FX_COMPLIANCE_BLOCK", "retryable": False}

    return {"charged": False, "error": last_err, "retryable": True}
''',
    "auth/token_guard.py": '''"""JWT session scope validator and permission guard."""


def verify_access_claims(claims: dict, required_scopes: set[str], current_epoch: int) -> tuple[bool, str]:
    """Validate token expiration, revocation status, and required scopes."""
    if not claims:
        return False, "missing_claims"

    exp = int(claims.get("exp", 0))
    if current_epoch >= exp:
        return False, "token_expired"

    if claims.get("revoked", False):
        return False, "token_revoked"

    granted = set(claims.get("scopes", []))
    if not required_scopes.issubset(granted):
        return False, "insufficient_scope"

    return True, "ok"
''',
    "inventory/stock_allocator.py": '''"""Warehouse stock allocation across regional fulfillment nodes."""


def allocate_warehouse_stock(warehouses: list[dict], requested_sku: str, quantity: int, preferred_zone: str) -> dict:
    """Allocate inventory prioritizing preferred shipping zone before splitting across warehouses."""
    if quantity <= 0:
        return {"allocated": [], "shortfall": 0}

    ordered = sorted(
        warehouses,
        key=lambda w: (0 if w.get("zone") == preferred_zone else 1, -int(w.get("stock", {}).get(requested_sku, 0))),
    )

    remaining = quantity
    allocations = []

    for wh in ordered:
        if remaining <= 0:
            break
        available = int(wh.get("stock", {}).get(requested_sku, 0))
        if wh.get("maintenance") or available <= 0:
            continue
        take = min(available, remaining)
        allocations.append({"warehouse_id": wh["id"], "qty": take})
        remaining -= take

    return {"allocated": allocations, "shortfall": remaining}
''',
    "notifications/digest_formatter.py": '''"""Clean notification summary formatter for daily QA and operations digests."""


def format_release_digest(project_name: str, total_modules: int, high_risk_count: int) -> str:
    """Build a concise Turkish release health summary line."""
    safe_total = max(total_modules, 1)
    ratio_pct = (high_risk_count / safe_total) * 100.0
    status = "Kritik İnceleme Gerekli" if high_risk_count > 0 else " Yayına Hazır"
    return f"{project_name}: {total_modules} modül tarandı, {high_risk_count} yüksek risk (%{ratio_pct:.1f}) — {status.strip()}"
''',
    "analytics/legacy_report_sync.py": '''def reconcile_ledger_batches(batches, adjustments, fx_rates, cutoff_ts, strict_mode, audit_sink, fee_rules=None, region_caps=None):
    reconciled = []
    anomalies = 0
    drift_sum = 0.0
    fee_rules = fee_rules or {}
    region_caps = region_caps or {}

    for batch in batches or []:
        if batch.get("archived") and not strict_mode:
            continue
        if batch.get("locked") and batch.get("owner") != "system":
            if strict_mode or batch.get("lock_age", 0) > 72:
                anomalies += 1
                continue
        b_id = batch.get("id", "NA")
        region = batch.get("region", "TR")
        ccy = batch.get("currency", "TRY")
        rate = fx_rates.get(ccy, 1.0) if ccy != "TRY" else 1.0
        if rate <= 0 or rate > 250.0:
            anomalies += 1
            if strict_mode and ccy not in ("TRY", "EUR", "USD"):
                raise ValueError(f"Invalid FX rate for {b_id}")
            rate = 1.0

        entries = batch.get("entries", [])
        net = 0.0
        fee_total = 0.0
        flagged = False
        reversal_cnt = 0
        for entry in entries:
            if entry is None or entry.get("voided"):
                continue
            ts = entry.get("ts", 0)
            if cutoff_ts and ts > cutoff_ts:
                if entry.get("force_include") and not entry.get("disputed"):
                    flagged = True
                else:
                    continue
            raw_amt = float(entry.get("amount", 0.0))
            if raw_amt < 0 and entry.get("type") not in ("reversal", "chargeback"):
                anomalies += 1
                if strict_mode:
                    flagged = True
                    continue
                raw_amt = abs(raw_amt)

            amt = raw_amt * rate
            kind = entry.get("type")
            channel = entry.get("channel", "web")
            if kind == "credit":
                net += amt
                if channel == "pos_intl":
                    fee_total += amt * fee_rules.get("pos_intl", 0.032) + 4.5
                elif channel == "wire" and amt > 25000:
                    fee_total += 35.0
                else:
                    fee_total += amt * fee_rules.get("default", 0.018)
            elif kind == "debit":
                net -= amt
                if entry.get("overdraft") and strict_mode:
                    flagged = True
                    anomalies += 1
            elif kind == "reversal":
                reversal_cnt += 1
                if entry.get("settled") and reversal_cnt <= 3:
                    net -= amt
                elif entry.get("partial_ratio"):
                    net -= amt * float(entry["partial_ratio"])
                    flagged = True
                else:
                    flagged = True
                    anomalies += 1
            elif kind == "chargeback":
                net -= amt + 125.0
                fee_total += 45.0
                flagged = True
                anomalies += 1
            else:
                anomalies += 1

        net -= fee_total
        cap = region_caps.get(region)
        if cap is not None and abs(net) > float(cap):
            flagged = True
            if strict_mode and not batch.get("treasury_approved"):
                anomalies += 2
                if audit_sink is not None:
                    audit_sink.append({"batch": b_id, "reason": "region_cap_exceeded", "net": net})

        if b_id in adjustments:
            adj = adjustments[b_id]
            if (adj.get("approved") and not adj.get("expired")) or not strict_mode:
                delta = float(adj.get("delta", 0.0)) * rate
                if abs(delta) > 10000 and adj.get("tier") != "director":
                    flagged = True
                    anomalies += 1
                else:
                    net += delta
                    drift_sum += abs(delta)
            else:
                flagged = True
                anomalies += 1

        expected = float(batch.get("expected_try", net))
        diff = round(net - expected, 2)
        if abs(diff) > 0.05:
            anomalies += 1
            drift_sum += abs(diff)
            if audit_sink is not None:
                audit_sink.append({"batch": b_id, "diff": diff, "strict": strict_mode})
            if strict_mode and abs(diff) > 250.0:
                return {"status": "halted", "failed_batch": b_id, "anomalies": anomalies}

        reconciled.append({
            "batch": b_id,
            "net_try": round(net, 2),
            "fees_try": round(fee_total, 2),
            "flagged": flagged,
            "reversals": reversal_cnt,
            "diff": diff,
        })

    state = "completed"
    if anomalies > 5 and strict_mode:
        state = "degraded"
    elif anomalies > 0:
        state = "completed_with_warnings"

    return {
        "status": state,
        "count": len(reconciled),
        "anomalies": anomalies,
        "drift_try": round(drift_sum, 2),
        "items": reconciled,
    }
''',
}


@dataclass
class ScannedCodeProject:
    """Extracted PROMISE metric matrix and per-file AST details from Python files or a .zip."""

    X_metrics: pd.DataFrame
    module_ids: pd.Series
    code_details: dict[str, PythonStaticAnalysisResult]
    source_code_map: dict[str, str]
    skipped_files: list[str] = field(default_factory=list)


def _should_ignore_path(rel_path: str) -> bool:
    """Check whether a relative archive path belongs to virtualenvs, caches, or non-py files."""
    posix = PurePosixPath(rel_path.replace("\\", "/"))
    if not posix.name.endswith(".py") or posix.name.startswith("."):
        return True
    for part in posix.parts:
        if part in IGNORED_PATH_PARTS or part.startswith("."):
            return True
    return False


def scan_python_sources(
    files: Sequence[tuple[str, str]],
    skip_trivial_init: bool = True,
) -> ScannedCodeProject:
    """
    Extract all 21 NASA PROMISE metrics and Radon diagnostics across one or more Python files.
    """
    if not files:
        raise ValueError("Analiz için en az bir Python (.py) dosyası gereklidir.")

    rows: list[dict[str, float]] = []
    module_ids: list[str] = []
    code_details: dict[str, PythonStaticAnalysisResult] = {}
    source_map: dict[str, str] = {}
    skipped: list[str] = []
    total_bytes = 0

    non_trivial_candidates = [
        (name, src)
        for name, src in files
        if not (
            skip_trivial_init
            and len(files) > 1
            and PurePosixPath(name.replace("\\", "/")).name == "__init__.py"
            and len([ln for ln in src.splitlines() if ln.strip()]) < 3
        )
    ]
    effective_files = non_trivial_candidates if non_trivial_candidates else list(files)

    for raw_name, source in effective_files[:MAX_ZIP_PYTHON_FILES]:
        clean_name = raw_name.replace("\\", "/").lstrip("/")
        encoded_len = len(source.encode("utf-8", errors="ignore"))
        if total_bytes + encoded_len > MAX_TOTAL_SOURCE_BYTES:
            skipped.append(f"{clean_name} (10 MB boyut sınırı aşıldı)")
            continue
        if not source.strip():
            skipped.append(f"{clean_name} (boş dosya)")
            continue

        try:
            analysis = analyze_python_file(source_code=source, filename=clean_name)
        except ValueError as exc:
            skipped.append(f"{clean_name} ({exc})")
            continue

        total_bytes += encoded_len
        module_ids.append(clean_name)
        rows.append({col: float(analysis.promise_metrics[col]) for col in PROMISE_FEATURE_COLUMNS})
        code_details[clean_name] = analysis
        source_map[clean_name] = source

    if not rows:
        detail = f" Atlanan dosyalar: {'; '.join(skipped[:3])}" if skipped else ""
        raise ValueError(f"Geçerli Python kaynak kodu analiz edilemedi.{detail}")

    X_df = pd.DataFrame(rows, columns=PROMISE_FEATURE_COLUMNS)
    mod_series = pd.Series(module_ids, name="module_id")
    return ScannedCodeProject(
        X_metrics=X_df,
        module_ids=mod_series,
        code_details=code_details,
        source_code_map=source_map,
        skipped_files=skipped,
    )


def scan_zip_archive(zip_bytes: bytes) -> ScannedCodeProject:
    """Safely extract and analyze Python (.py) files in memory from a .zip archive."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile as exc:
        raise ValueError("Geçersiz veya bozuk .zip arşivi yüklendi.") from exc

    collected: list[tuple[str, str]] = []
    skipped: list[str] = []
    running_bytes = 0

    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        # Strip common single top-level root directory in GitHub-style zip downloads
        valid_paths = [i.filename.replace("\\", "/") for i in infos if not _should_ignore_path(i.filename)]
        common_root: str | None = None
        if len(valid_paths) > 1:
            first_parts = {PurePosixPath(p).parts[0] for p in valid_paths if len(PurePosixPath(p).parts) > 1}
            if len(first_parts) == 1 and all(len(PurePosixPath(p).parts) > 1 for p in valid_paths):
                common_root = next(iter(first_parts)) + "/"

        for info in infos:
            if _should_ignore_path(info.filename):
                continue
            if len(collected) >= MAX_ZIP_PYTHON_FILES:
                skipped.append(f"{info.filename} (maksimum {MAX_ZIP_PYTHON_FILES} dosya sınırı)")
                continue
            if info.file_size > 1_500_000 or (running_bytes + info.file_size) > MAX_TOTAL_SOURCE_BYTES:
                skipped.append(f"{info.filename} (dosya boyut sınırı aşıldı)")
                continue

            raw_bytes = zf.read(info)
            running_bytes += len(raw_bytes)
            rel_name = info.filename.replace("\\", "/")
            if common_root and rel_name.startswith(common_root):
                rel_name = rel_name[len(common_root) :]
            text = raw_bytes.decode("utf-8", errors="replace")
            collected.append((rel_name, text))

    if not collected:
        raise ValueError("Yüklenen .zip arşivinde analiz edilebilir Python (.py) dosyası bulunamadı.")

    scanned = scan_python_sources(collected)
    scanned.skipped_files.extend(skipped)
    return scanned


def align_scanned_metrics_to_engine(
    X_promise: pd.DataFrame,
    engine_features: Sequence[str],
    engine_medians: Mapping[str, float],
) -> tuple[pd.DataFrame, float]:
    """
    Project 21 AST-extracted PROMISE metrics onto an active engine's feature columns.

    Returns (aligned_dataframe, overlap_ratio).
    """
    promise_low = {c.lower(): c for c in X_promise.columns}
    aligned = pd.DataFrame(index=X_promise.index)
    matched = 0
    for feat in engine_features:
        if feat in X_promise.columns:
            aligned[feat] = X_promise[feat].astype(float)
            matched += 1
        elif feat.lower() in promise_low:
            aligned[feat] = X_promise[promise_low[feat.lower()]].astype(float)
            matched += 1
        else:
            aligned[feat] = float(engine_medians.get(feat, 0.0))

    overlap = matched / max(len(engine_features), 1)
    return aligned, overlap
