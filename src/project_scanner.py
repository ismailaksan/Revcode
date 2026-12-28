"""Multi-language source, .zip archive, and Git repository scanner for Revcode workspaces."""

from __future__ import annotations

import io
import os
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Mapping, Sequence

import numpy as np
import pandas as pd

from src.code_analyzer import (
    PythonStaticAnalysisResult,
    analyze_source_file,
    detect_language_from_filename,
)
from src.data_loader import PROMISE_FEATURE_COLUMNS
from src.git_analyzer import (
    GitFileProcessMetrics,
    cleanup_temp_dir,
    clone_shallow_git_repo,
    compute_git_process_risk,
    extract_git_metrics_from_repo,
    is_remote_git_url,
)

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
        "target",
        "out",
        "bin",
        "obj",
        "vendor",
        "third_party",
        "site-packages",
    }
)

MAX_SCANNED_CODE_FILES = 250
MAX_ZIP_PYTHON_FILES = MAX_SCANNED_CODE_FILES
MAX_TOTAL_SOURCE_BYTES = 15 * 1024 * 1024  # 15 MB safety cap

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

# Rich 8-module polyglot showcase (Python + C++ + TypeScript + Java + Go) with realistic Git history
SAMPLE_POLYGLOT_PROJECT: dict[str, str] = {
    "analytics/legacy_report_sync.py": SAMPLE_REVCODE_PROJECT["analytics/legacy_report_sync.py"],
    "engine/margin_risk_kernel.cpp": '''// Low-latency C++ margin & liquidation risk kernel
#include <cmath>
#include <vector>
#include <string>

struct Position {
    std::string symbol;
    double qty;
    double entry_price;
    double mark_price;
    int leverage;
    bool isolated;
    bool hedged;
};

double evaluatePortfolioLiquidationRisk(
    const std::vector<Position>& positions,
    double wallet_balance,
    double volatility_shock,
    bool emergency_halt,
    int tier_level
) {
    if (positions.empty() || wallet_balance <= 0.0) {
        return emergency_halt ? 1.0 : 0.0;
    }

    double unrealized_pnl = 0.0;
    double maintenance_req = 0.0;
    int toxic_positions = 0;

    for (const auto& pos : positions) {
        if (pos.qty == 0.0 || pos.mark_price <= 0.0) {
            continue;
        }
        double notional = std::abs(pos.qty) * pos.mark_price;
        double delta = (pos.mark_price - pos.entry_price) * pos.qty;
        unrealized_pnl += delta;

        double base_mmr = 0.005;
        if (pos.leverage > 50) {
            base_mmr = 0.025;
            toxic_positions++;
        } else if (pos.leverage > 20) {
            base_mmr = 0.012;
        } else if (notional > 500000.0 && !pos.hedged) {
            base_mmr = 0.015;
        }

        if (volatility_shock > 1.5 && !pos.isolated) {
            base_mmr *= volatility_shock;
            if (delta < -0.25 * wallet_balance) {
                toxic_positions += 2;
            }
        }
        maintenance_req += notional * base_mmr;
    }

    double equity = wallet_balance + unrealized_pnl;
    if (tier_level == 3 && equity > 0.0) {
        maintenance_req *= 0.92;
    } else if (emergency_halt || equity <= 0.0) {
        return 0.99;
    }

    double ratio = maintenance_req / std::max(equity, 1.0);
    if (toxic_positions >= 3 && ratio > 0.70) {
        ratio += 0.18;
    }
    return std::min(0.99, std::max(0.01, ratio));
}
''',
    "web/checkout_state_machine.ts": '''// TypeScript checkout & 3DS payment state orchestrator
export interface PaymentContext {
  attemptCount: number;
  amount: number;
  currency: 'TRY' | 'USD' | 'EUR';
  requires3DS: boolean;
  riskFlags: string[];
  fallbackAvailable: boolean;
}

export function resolveCheckoutTransition(
  state: string,
  event: string,
  ctx: PaymentContext
): { nextState: string; retryAfterMs: number; alertOps: boolean } {
  if (ctx.amount <= 0 || state === 'TERMINATED') {
    return { nextState: 'REJECTED', retryAfterMs: 0, alertOps: false };
  }

  if (ctx.riskFlags.includes('SANCTION_HIT') || ctx.riskFlags.includes('STOLEN_BIN')) {
    return { nextState: 'COMPLIANCE_LOCK', retryAfterMs: 0, alertOps: true };
  }

  if (state === 'INITIATED') {
    if (ctx.requires3DS || (ctx.currency !== 'TRY' && ctx.amount > 7500)) {
      return { nextState: 'CHALLENGE_3DS', retryAfterMs: 0, alertOps: false };
    }
    return { nextState: 'AUTHORIZING', retryAfterMs: 0, alertOps: false };
  }

  if (state === 'CHALLENGE_3DS') {
    if (event === 'OTP_VERIFIED') {
      return { nextState: 'AUTHORIZING', retryAfterMs: 0, alertOps: false };
    }
    if (event === 'OTP_TIMEOUT' && ctx.attemptCount < 2) {
      return { nextState: 'CHALLENGE_3DS', retryAfterMs: 1500, alertOps: false };
    }
    return { nextState: 'FAILED_3DS', retryAfterMs: 0, alertOps: ctx.attemptCount >= 3 };
  }

  if (state === 'AUTHORIZING' && event === 'UPSTREAM_TIMEOUT') {
    if (ctx.fallbackAvailable && ctx.attemptCount < 3) {
      return { nextState: 'FAILOVER_GATEWAY', retryAfterMs: 800 * ctx.attemptCount, alertOps: false };
    }
    return { nextState: 'MANUAL_RECONCILE', retryAfterMs: 5000, alertOps: true };
  }

  return { nextState: event === 'CAPTURED' ? 'SETTLED' : 'PENDING', retryAfterMs: 0, alertOps: false };
}
''',
    "billing/InvoiceReconciliationService.java": '''package com.revcode.billing;

import java.util.List;

/**
 * Standard Java enterprise invoice tax & withholding validator.
 */
public class InvoiceReconciliationService {

    public double calculateNetPayable(
            List<Double> lineAmounts,
            double discountRate,
            boolean withholdingApplicable,
            String taxZone
    ) {
        if (lineAmounts == null || lineAmounts.isEmpty()) {
            return 0.0;
        }

        double subtotal = 0.0;
        for (Double line : lineAmounts) {
            if (line != null && line > 0.0) {
                subtotal += line;
            }
        }

        double clampedDiscount = Math.max(0.0, Math.min(discountRate, 0.40));
        double discounted = subtotal * (1.0 - clampedDiscount);

        double vatRate = "EXPORT".equals(taxZone) ? 0.0 : 0.20;
        double vatAmount = discounted * vatRate;
        if (withholdingApplicable && vatAmount > 0.0) {
            vatAmount *= 0.50;
        }

        return Math.round((discounted + vatAmount) * 100.0) / 100.0;
    }
}
''',
    "gateway/rate_limiter_proxy.go": '''package gateway

// TokenBucketDecision evaluates per-tenant burst and sustained API quotas.
func EvaluateRateLimit(tokens int, burstCap int, cost int, isInternal bool, degradedMode bool) (bool, int) {
	if isInternal && !degradedMode {
		return true, tokens
	}
	if cost <= 0 {
		cost = 1
	}
	effectiveCap := burstCap
	if degradedMode {
		effectiveCap = burstCap / 2
	}
	if tokens > effectiveCap {
		tokens = effectiveCap
	}
	if tokens >= cost {
		return true, tokens - cost
	}
	return false, 0
}
''',
    "checkout/order_orchestrator.py": SAMPLE_REVCODE_PROJECT["checkout/order_orchestrator.py"],
    "engine/fast_ring_buffer.hpp": '''// Minimal lock-free single-producer ring buffer capacity helper
#pragma once
#include <cstddef>

inline std::size_t nextRingSlot(std::size_t current, std::size_t capacity) {
    if (capacity == 0) {
        return 0;
    }
    return (current + 1) % capacity;
}
''',
    "auth/token_guard.py": SAMPLE_REVCODE_PROJECT["auth/token_guard.py"],
}


def build_sample_polyglot_git_metrics() -> dict[str, GitFileProcessMetrics]:
    """Build realistic Git evolution histories for the 8-module polyglot showcase project."""
    specs = {
        # (commits, authors, added, deleted, recent_30d, days_ago)
        "analytics/legacy_report_sync.py": (34, 6, 980, 610, 8, 1.5),
        "engine/margin_risk_kernel.cpp": (26, 5, 740, 420, 6, 2.0),
        "checkout/order_orchestrator.py": (21, 4, 590, 310, 5, 4.0),
        "web/checkout_state_machine.ts": (17, 4, 430, 215, 4, 5.5),
        "billing/InvoiceReconciliationService.java": (6, 2, 180, 40, 1, 28.0),
        "gateway/rate_limiter_proxy.go": (5, 2, 110, 25, 0, 45.0),
        "auth/token_guard.py": (4, 1, 65, 12, 0, 62.0),
        "engine/fast_ring_buffer.hpp": (2, 1, 28, 4, 0, 110.0),
    }
    out: dict[str, GitFileProcessMetrics] = {}
    for mod_id, (commits, authors, added, deleted, recent, days_ago) in specs.items():
        churn = added + deleted
        prob, hotspot = compute_git_process_risk(
            commit_count=commits,
            unique_authors=authors,
            churn_lines=churn,
            recent_commits_30d=recent,
            days_since_last_commit=days_ago,
        )
        out[mod_id] = GitFileProcessMetrics(
            commit_count=commits,
            unique_authors=authors,
            added_lines=added,
            deleted_lines=deleted,
            churn_lines=churn,
            recent_commits_30d=recent,
            days_since_last_commit=days_ago,
            is_hotspot=hotspot,
            process_risk_probability=prob,
        )
    return out


@dataclass
class ScannedCodeProject:
    """Extracted raw + language-calibrated PROMISE metrics, AST details, and optional Git process metrics."""

    X_metrics: pd.DataFrame
    module_ids: pd.Series
    code_details: dict[str, PythonStaticAnalysisResult]
    source_code_map: dict[str, str]
    skipped_files: list[str] = field(default_factory=list)
    X_calibrated: pd.DataFrame | None = None
    languages_map: dict[str, str] = field(default_factory=dict)
    language_percentiles: dict[str, float] = field(default_factory=dict)
    git_metrics_map: dict[str, GitFileProcessMetrics] = field(default_factory=dict)


def _should_ignore_path(rel_path: str, python_only: bool = False) -> bool:
    """Check whether a relative path belongs to virtualenvs, caches, hidden folders, or unsupported files."""
    posix = PurePosixPath(rel_path.replace("\\", "/"))
    if posix.name.startswith("."):
        return True
    lang = detect_language_from_filename(posix.name)
    if lang is None:
        return True
    if python_only and lang != "Python":
        return True
    for part in posix.parts:
        if part in IGNORED_PATH_PARTS or part.startswith("."):
            return True
    return False


def _compute_within_language_percentiles(
    module_ids: list[str],
    languages_map: Mapping[str, str],
    X_raw: pd.DataFrame,
) -> dict[str, float]:
    """Compute each file's relative complexity+volume percentile [0..100] within its own language group."""
    by_lang: dict[str, list[tuple[str, float]]] = {}
    for idx, mod_id in enumerate(module_ids):
        lang = languages_map.get(mod_id, "Python")
        vg = float(X_raw.iloc[idx].get("v(g)", 1.0))
        vol = float(X_raw.iloc[idx].get("v", 1.0))
        composite = vg * 0.65 + np.log1p(max(vol, 0.0)) * 0.35
        by_lang.setdefault(lang, []).append((mod_id, float(composite)))

    percentiles: dict[str, float] = {}
    for _lang, items in by_lang.items():
        if len(items) == 1:
            percentiles[items[0][0]] = 50.0
            continue
        sorted_items = sorted(items, key=lambda pair: pair[1])
        denom = max(len(sorted_items) - 1, 1)
        for rank_i, (m_id, _) in enumerate(sorted_items):
            percentiles[m_id] = round((rank_i / denom) * 100.0, 1)
    return percentiles


def scan_code_sources(
    files: Sequence[tuple[str, str]],
    skip_trivial_init: bool = True,
    git_metrics_map: Mapping[str, GitFileProcessMetrics] | None = None,
) -> ScannedCodeProject:
    """
    Extract raw and language-calibrated 21 NASA PROMISE metrics across polyglot source files.
    """
    if not files:
        raise ValueError("Analiz için en az bir desteklenen kaynak kod dosyası gereklidir.")

    raw_rows: list[dict[str, float]] = []
    cal_rows: list[dict[str, float]] = []
    module_ids: list[str] = []
    code_details: dict[str, PythonStaticAnalysisResult] = {}
    source_map: dict[str, str] = {}
    languages_map: dict[str, str] = {}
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

    for raw_name, source in effective_files[:MAX_SCANNED_CODE_FILES]:
        clean_name = raw_name.replace("\\", "/").lstrip("/")
        if detect_language_from_filename(clean_name) is None:
            skipped.append(f"{clean_name} (desteklenmeyen dosya uzantısı)")
            continue

        encoded_len = len(source.encode("utf-8", errors="ignore"))
        if total_bytes + encoded_len > MAX_TOTAL_SOURCE_BYTES:
            skipped.append(f"{clean_name} (15 MB boyut sınırı aşıldı)")
            continue
        if not source.strip():
            skipped.append(f"{clean_name} (boş dosya)")
            continue

        try:
            analysis = analyze_source_file(
                source_code=source,
                filename=clean_name,
                normalize_language=True,
            )
        except ValueError as exc:
            skipped.append(f"{clean_name} ({exc})")
            continue

        total_bytes += encoded_len
        module_ids.append(clean_name)
        raw_rows.append({col: float(analysis.promise_metrics[col]) for col in PROMISE_FEATURE_COLUMNS})
        cal_rows.append(
            {col: float(analysis.calibrated_promise_metrics[col]) for col in PROMISE_FEATURE_COLUMNS}
        )
        code_details[clean_name] = analysis
        source_map[clean_name] = source
        languages_map[clean_name] = analysis.language

    if not raw_rows:
        detail = f" Atlanan dosyalar: {'; '.join(skipped[:3])}" if skipped else ""
        raise ValueError(f"Geçerli kaynak kod dosyası analiz edilemedi.{detail}")

    X_raw_df = pd.DataFrame(raw_rows, columns=PROMISE_FEATURE_COLUMNS)
    X_cal_df = pd.DataFrame(cal_rows, columns=PROMISE_FEATURE_COLUMNS)
    mod_series = pd.Series(module_ids, name="module_id")
    lang_pcts = _compute_within_language_percentiles(module_ids, languages_map, X_raw_df)

    matched_git: dict[str, GitFileProcessMetrics] = {}
    if git_metrics_map:
        for m_id in module_ids:
            if m_id in git_metrics_map:
                matched_git[m_id] = git_metrics_map[m_id]

    return ScannedCodeProject(
        X_metrics=X_raw_df,
        module_ids=mod_series,
        code_details=code_details,
        source_code_map=source_map,
        skipped_files=skipped,
        X_calibrated=X_cal_df,
        languages_map=languages_map,
        language_percentiles=lang_pcts,
        git_metrics_map=matched_git,
    )


def scan_python_sources(
    files: Sequence[tuple[str, str]],
    skip_trivial_init: bool = True,
) -> ScannedCodeProject:
    """Backwards-compatible entrypoint scanning Python or polyglot `(filename, source)` pairs."""
    return scan_code_sources(files=files, skip_trivial_init=skip_trivial_init)


def _extract_git_from_zip_if_present(
    zf: zipfile.ZipFile,
    common_root: str | None,
) -> dict[str, GitFileProcessMetrics]:
    """If the uploaded .zip includes a `.git/` directory, extract safely and read Git process metrics."""
    has_git_head = any(
        ".git/HEAD" in i.filename.replace("\\", "/") for i in zf.infolist()
    )
    if not has_git_head:
        return {}

    tmp_dir = Path(tempfile.mkdtemp(prefix="revcode_zipgit_"))
    try:
        total_extracted = 0
        max_extract_bytes = 60 * 1024 * 1024
        resolved_root = tmp_dir.resolve()

        for info in zf.infolist():
            rel = info.filename.replace("\\", "/").lstrip("/")
            if not rel or ".." in PurePosixPath(rel).parts:
                continue
            target = (tmp_dir / rel).resolve()
            if resolved_root != target and resolved_root not in target.parents:
                continue
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if total_extracted + info.file_size > max_extract_bytes:
                break
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(info))
            total_extracted += info.file_size

        repo_dir = (tmp_dir / common_root.rstrip("/")) if common_root else tmp_dir
        if not (repo_dir / ".git").exists():
            # Fallback: locate first nested `.git`
            git_dirs = list(tmp_dir.rglob(".git"))
            if not git_dirs:
                return {}
            repo_dir = git_dirs[0].parent
        return extract_git_metrics_from_repo(repo_dir)
    finally:
        cleanup_temp_dir(tmp_dir)


def scan_zip_archive(zip_bytes: bytes) -> ScannedCodeProject:
    """Safely extract and analyze polyglot source files (and optional `.git/` history) from a .zip archive."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile as exc:
        raise ValueError("Geçersiz veya bozuk .zip arşivi yüklendi.") from exc

    collected: list[tuple[str, str]] = []
    skipped: list[str] = []
    running_bytes = 0
    git_map: dict[str, GitFileProcessMetrics] = {}

    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        valid_paths = [i.filename.replace("\\", "/") for i in infos if not _should_ignore_path(i.filename)]
        common_root: str | None = None
        if len(valid_paths) >= 1:
            first_parts = {PurePosixPath(p).parts[0] for p in valid_paths if len(PurePosixPath(p).parts) > 1}
            if len(first_parts) == 1 and all(len(PurePosixPath(p).parts) > 1 for p in valid_paths):
                common_root = next(iter(first_parts)) + "/"

        git_map = _extract_git_from_zip_if_present(zf, common_root=common_root)

        for info in infos:
            if _should_ignore_path(info.filename):
                continue
            if len(collected) >= MAX_SCANNED_CODE_FILES:
                skipped.append(f"{info.filename} (maksimum {MAX_SCANNED_CODE_FILES} dosya sınırı)")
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
        raise ValueError(
            "Yüklenen .zip arşivinde analiz edilebilir kaynak kod dosyası "
            "(.py, .c, .cpp, .java, .ts, .js, .go, .cs vb.) bulunamadı."
        )

    scanned = scan_code_sources(collected, git_metrics_map=git_map)
    scanned.skipped_files.extend(skipped)
    return scanned


def scan_local_directory(dir_path: Path) -> ScannedCodeProject:
    """Scan a local project directory for polyglot source files and Git process history."""
    resolved = dir_path.expanduser().resolve()
    if not resolved.exists() or not resolved.is_dir():
        raise ValueError(f"Belirtilen klasör bulunamadı: {dir_path}")

    collected: list[tuple[str, str]] = []
    skipped: list[str] = []
    running_bytes = 0

    for root, dirs, files in os.walk(resolved):
        dirs[:] = [d for d in sorted(dirs) if d not in IGNORED_PATH_PARTS and not d.startswith(".")]
        for fname in sorted(files):
            full_p = Path(root) / fname
            rel_p = full_p.relative_to(resolved).as_posix()
            if _should_ignore_path(rel_p):
                continue
            if len(collected) >= MAX_SCANNED_CODE_FILES:
                skipped.append(f"{rel_p} (maksimum {MAX_SCANNED_CODE_FILES} dosya sınırı)")
                continue
            try:
                f_size = full_p.stat().st_size
            except OSError:
                continue
            if f_size > 1_500_000 or (running_bytes + f_size) > MAX_TOTAL_SOURCE_BYTES:
                skipped.append(f"{rel_p} (dosya boyut sınırı aşıldı)")
                continue
            try:
                text = full_p.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                skipped.append(f"{rel_p} ({exc})")
                continue
            running_bytes += f_size
            collected.append((rel_p, text))

    if not collected:
        raise ValueError("Klasörde analiz edilebilir kaynak kod dosyası bulunamadı.")

    git_map = extract_git_metrics_from_repo(resolved)
    scanned = scan_code_sources(collected, git_metrics_map=git_map)
    scanned.skipped_files.extend(skipped)
    return scanned


def scan_git_target(target: str) -> tuple[ScannedCodeProject, str]:
    """
    Scan either a remote HTTPS Git URL (via shallow history clone) or a local directory path.

    Returns `(scanned_project, human_readable_source_label)`.
    """
    cleaned = target.strip()
    if not cleaned:
        raise ValueError("Lütfen bir GitHub/GitLab HTTPS adresi veya yerel proje klasör yolu girin.")

    if is_remote_git_url(cleaned):
        tmp_dir, slug = clone_shallow_git_repo(cleaned, depth=150)
        try:
            scanned = scan_local_directory(tmp_dir)
            lang_cnt = len(set(scanned.languages_map.values()))
            git_tag = "Git Geçmişi Dahil" if scanned.git_metrics_map else "Statik Tarama"
            label = f"{slug} ({len(scanned.module_ids)} modül • {lang_cnt} dil • {git_tag})"
            return scanned, label
        finally:
            cleanup_temp_dir(tmp_dir)

    local_path = Path(cleaned)
    scanned = scan_local_directory(local_path)
    lang_cnt = len(set(scanned.languages_map.values()))
    git_tag = "Git Geçmişi Dahil" if scanned.git_metrics_map else "Yerel Klasör"
    label = f"{local_path.resolve().name} ({len(scanned.module_ids)} modül • {lang_cnt} dil • {git_tag})"
    return scanned, label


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
