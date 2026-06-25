#!/usr/bin/env python3
"""
api.py — FastAPI server exposing the compliance engine as a REST API.

Endpoints:
  GET /api/figures/{firm}        -> Figure[]
  GET /api/reconciliation/{firm} -> ReconciliationOutput
  GET /api/audit/{firm}          -> AuditEvent[]
  GET /api/holdings              -> Holding[]
  GET /api/config/{firm}         -> FirmConfig

Start (development):
  uvicorn api:app --reload --port 8000

The engine is run lazily on first request per firm and cached in memory.
"""
from __future__ import annotations

import csv
import re
import uuid
from decimal import Decimal
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from engine.config import FirmConfig
from engine.ingest import ingest
from engine.compute import compute_all, nav
from engine.audit import AuditLog
from engine.narrative import deterministic_narrative
from engine.reconcile import (
    load_answer_key, firm_b_expected, reconcile, traceability, firewall,
)

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "sample_docs"
OUT  = ROOT / "out"

app = FastAPI(title="InterOpera Compliance API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── per-firm result cache (populated lazily) ─────────────────────────────────
_cache: dict[str, dict] = {}

# ── static metadata ──────────────────────────────────────────────────────────
FIGURE_LABELS: dict[str, str] = {
    "allocation_sgs":                  "SGS Allocation",
    "allocation_mas_bills":            "MAS Bills Allocation",
    "allocation_ig_corp":              "IG Corporate Allocation",
    "allocation_high_yield":           "High Yield Allocation",
    "allocation_fx_bonds":             "FX Bonds Allocation",
    "allocation_structured_credit":    "Structured Credit Allocation",
    "allocation_cash":                 "Cash & Equivalents",
    "aggregate_non_ig_exposure":       "Aggregate Non-IG",
    "largest_single_corporate_issuer": "Single Issuer Limit",
    "largest_gre_issuer":              "GRE Concentration",
    "liquid_assets_ratio":             "Liquid Assets",
    "portfolio_modified_duration":     "Portfolio Duration",
    "portfolio_dv01":                  "Portfolio DV01",
}

FIGURE_CATEGORIES: dict[str, str] = {
    "allocation_sgs":                  "allocation",
    "allocation_mas_bills":            "allocation",
    "allocation_ig_corp":              "allocation",
    "allocation_high_yield":           "allocation",
    "allocation_fx_bonds":             "allocation",
    "allocation_structured_credit":    "allocation",
    "allocation_cash":                 "allocation",
    "aggregate_non_ig_exposure":       "concentration",
    "largest_single_corporate_issuer": "concentration",
    "largest_gre_issuer":              "concentration",
    "liquid_assets_ratio":             "risk",
    "portfolio_modified_duration":     "risk",
    "portfolio_dv01":                  "risk",
}

EVENT_CATEGORIES: dict[str, str] = {
    "run_started":       "info",
    "graph_constructed": "info",
    "figures_computed":  "compute",
    "narrative_firewall":"security",
    "report_exported":   "info",
}

# ── data-transformation helpers ──────────────────────────────────────────────

def _util_pct(s: str | None) -> float:
    """Convert utilization display string to numeric percentage (0–200+)."""
    if not s or s.strip() in ("n/a", "N/A", ""):
        return 0.0
    s = s.strip()
    m = re.match(r"^(\d+\.?\d*)%$", s)
    if m:
        return float(m.group(1))
    # bps format: "5833 bps" -> 58.33 (1 bp = 0.01 %)
    m = re.match(r"^(\d+)\s*bps$", s)
    if m:
        return int(m.group(1)) / 100.0
    m = re.search(r"(\d+\.?\d*)", s)
    return float(m.group(1)) if m else 0.0


def _json_safe(v: Any) -> Any:
    """Recursively coerce Decimal -> float so FastAPI can serialize."""
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, dict):
        return {k: _json_safe(vv) for k, vv in v.items()}
    if isinstance(v, list):
        return [_json_safe(x) for x in v]
    return v


def _transform_figure(fig: dict) -> dict:
    cite = fig.get("citation") or {}
    raw = fig.get("raw_value")
    return {
        "id":             fig["figure"],
        "label":          FIGURE_LABELS.get(fig["figure"], fig["figure"]),
        "value":          fig.get("value") or "",
        "rawValue":       float(raw) if raw is not None else 0.0,
        "status":         fig.get("status") or "ERROR",
        "limit":          fig.get("limit") or "",
        "utilization":    fig.get("utilization") or "",
        "utilizationPct": _util_pct(fig.get("utilization")),
        "graphPath":      fig.get("graph_path") or "",
        "citation": {
            "sourceDoc":           cite.get("source_doc", ""),
            "page":                cite.get("page", 0),
            "chunkId":             cite.get("chunk_id", ""),
            "passageSummary":      cite.get("passage_summary", ""),
            "extractionConfidence":cite.get("extraction_confidence", 0.0),
        },
        "category": FIGURE_CATEGORIES.get(fig["figure"], "allocation"),
    }


def _transform_reconciliation(rec: dict, trace: dict, fw: dict) -> dict:
    rows = [
        {
            "figure":         r.get("figure", ""),
            "metric":         r.get("metric", ""),
            "computedValue":  r.get("computed_value") or "",
            "expectedValue":  r.get("expected_value") or "",
            "delta":          r.get("delta") or "+0",
            "computedStatus": r.get("computed_status", "OK"),
            "expectedStatus": r.get("expected_status", "OK"),
            "pass":           bool(r.get("pass")),
        }
        for r in rec.get("rows", [])
    ]
    trace_rows = [
        {
            "figure":       r.get("figure", ""),
            "hasGraphPath": bool(r.get("has_graph_path")),
            "hasCitation":  bool(r.get("has_citation")),
            "source":       r.get("source") or "",
            "pass":         bool(r.get("pass")),
        }
        for r in trace.get("rows", [])
    ]
    return {
        "allPass": bool(rec.get("all_pass")),
        "rows":    rows,
        "traceability": {
            "allPass": bool(trace.get("all_pass")),
            "rows":    trace_rows,
        },
        "firewall": {
            "pass":         bool(fw.get("pass")),
            "violations":   fw.get("violations", []),
            "allowedCount": int(fw.get("allowed_count", 0)),
        },
    }


def _event_category(event: str, data: dict) -> str:
    if event == "graph_review_gate":
        outcome = data.get("outcome", "")
        if outcome == "AUTO_PASS":
            return "info"
        if outcome == "APPROVED_BY_HUMAN":
            return "success"
        return "warning"
    if event == "reconciliation":
        return "success" if data.get("result", {}).get("all_pass") else "warning"
    if event == "traceability_check":
        return "success" if data.get("all_pass") else "warning"
    if event == "narrative_firewall":
        return "security"
    if event in ("report_exported",):
        return "success"
    return EVENT_CATEGORIES.get(event, "info")


def _transform_audit(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        data  = r.get("data", {})
        event = r.get("event", "")
        # Strip large blobs that don't render well in the UI
        details: dict[str, Any] = {
            k: _json_safe(v)
            for k, v in data.items()
            if k not in ("config_resolved", "events", "figures")
        }
        details["hash"] = f"sha256:{r.get('row_hash', '')[:24]}..."
        out.append({
            "id":        str(r.get("seq", len(out) + 1)),
            "timestamp": r.get("ts", ""),
            "event":     event,
            "category":  _event_category(event, data),
            "details":   details,
        })
    return out


# ── pipeline runner ──────────────────────────────────────────────────────────

def _run_firm(firm_id: str) -> dict:
    """Run the compliance pipeline for a firm; cache and return results."""
    if firm_id in _cache:
        return _cache[firm_id]

    config_path = ROOT / "config" / f"firm_{firm_id}.yaml"
    if not config_path.exists():
        raise HTTPException(404, f"Config not found: firm_{firm_id}.yaml")

    cfg    = FirmConfig.load(config_path)
    OUT.mkdir(parents=True, exist_ok=True)
    run_id = (f"firm_{firm_id.lower()}-"
              f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-"
              f"{uuid.uuid4().hex[:6]}")
    audit  = AuditLog(OUT / f"audit_{firm_id.lower()}.db", run_id)

    try:
        audit.record("run_started", {
            "firm":   cfg.firm,
            "config": f"config/firm_{firm_id}.yaml",
        })

        graph, _ = ingest(DOCS)
        audit.record("graph_constructed", {"summary": graph.summary()})

        flagged = graph.low_confidence_nodes(cfg.review_confidence_threshold)
        gate = {
            "threshold": cfg.review_confidence_threshold,
            "flagged":   [{"id": n.id, "confidence": n.prov.extraction_confidence}
                          for n in flagged],
            "outcome":   "AUTO_PASS" if not flagged else "HELD_FOR_REVIEW",
        }
        audit.record("graph_review_gate", gate)

        figures = compute_all(graph, cfg)
        audit.record("figures_computed", {
            "count":          len(figures),
            "status_ok":      sum(1 for f in figures if f["status"] == "OK"),
            "status_breach":  sum(1 for f in figures if f["status"] == "BREACH"),
            "status_at_limit":sum(1 for f in figures if f["status"] == "AT LIMIT"),
        })

        firm_a_key = load_answer_key(DOCS / "firm_A_answer_key.xlsx")
        expected   = firm_a_key if firm_id == "A" else firm_b_expected(firm_a_key)
        rec        = reconcile(figures, expected)
        trace      = traceability(figures, graph)

        nav_val   = nav(graph)
        narrative = deterministic_narrative(figures, cfg.firm)
        fw        = firewall(narrative, figures,
                             extra_allowed=[str(int(nav_val)), str(len(figures))])

        audit.record("reconciliation",    {"firm": cfg.firm,
                                           "result": {"all_pass": rec["all_pass"]}})
        audit.record("traceability_check",{"all_pass": trace["all_pass"]})
        audit.record("narrative_firewall", {
            "mode":          "deterministic",
            "pass":          fw["pass"],
            "violations":    fw["violations"],
            "allowed_count": fw["allowed_count"],
        })
        chain_ok   = audit.verify_chain()
        audit_rows = [r for r in audit.dump() if r["run_id"] == run_id]
        audit.record("report_exported", {
            "chain_verified": chain_ok,
            "entries":        len(audit_rows),
        })

        result: dict = {
            "figures":         [_transform_figure(f) for f in figures],
            "reconciliation":  _transform_reconciliation(rec, trace, fw),
            "audit":           _transform_audit(audit_rows),
        }
        _cache[firm_id] = result
        return result
    finally:
        audit.close()


# ── route helpers ─────────────────────────────────────────────────────────────

def _validate(firm_id: str) -> str:
    firm_id = firm_id.upper()
    if firm_id not in ("A", "B"):
        raise HTTPException(400, "firm_id must be A or B")
    return firm_id


# ── endpoints ─────────────────────────────────────────────────────────────────

@app.get("/api/figures/{firm_id}")
def get_figures(firm_id: str) -> list:
    return _run_firm(_validate(firm_id))["figures"]


@app.get("/api/reconciliation/{firm_id}")
def get_reconciliation(firm_id: str) -> dict:
    return _run_firm(_validate(firm_id))["reconciliation"]


@app.get("/api/audit/{firm_id}")
def get_audit(firm_id: str) -> list:
    return _run_firm(_validate(firm_id))["audit"]


@app.get("/api/holdings")
def get_holdings() -> list:
    with open(DOCS / "sample_holdings.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    total_mv = sum(int(r["market_value_sgd"]) for r in rows
                   if r.get("market_value_sgd"))

    out = []
    for r in rows:
        mv    = int(r["market_value_sgd"]) if r.get("market_value_sgd") else 0
        itype = (r.get("issuer_type") or "corporate").strip()
        ac    = (r.get("asset_class") or "").strip()
        h_type = {"government": "government", "corporate": "corporate",
                  "GRE": "GRE", "SPV": "spv"}.get(itype, "corporate")
        if ac == "Cash & Cash Equivalents":
            h_type = "cash"
        out.append({
            "id":           r["instrument_id"],
            "name":         r["instrument_name"],
            "assetClass":   ac,
            "issuer":       r["issuer_name"],
            "type":         h_type,
            "parent":       r.get("parent_issuer") or None,
            "rating":       r.get("credit_rating") or "—",
            "mvSgd":        mv // 1_000_000,
            "navPct":       round(mv / total_mv * 100, 1) if total_mv else 0.0,
            "duration":     float(r.get("modified_duration") or 0),
            "isFallenAngel":bool((r.get("downgraded_from") or "").strip()),
            "isGre":        itype == "GRE",
        })
    return out


@app.get("/api/config/{firm_id}")
def get_config(firm_id: str) -> dict:
    firm_id    = _validate(firm_id)
    cfg        = FirmConfig.load(ROOT / "config" / f"firm_{firm_id}.yaml")
    return {
        "id":                       firm_id,
        "name":                     cfg.firm,
        "nonIgIncludeFallenAngels": cfg.non_ig_include_fallen_angels,
        "greAggregation":           cfg.gre_aggregation,
        "utilizationFormat":        cfg.utilization_format,
        "percentDecimals":          cfg.percent_decimals,
        "durationDecimals":         cfg.duration_decimals,
        "reviewConfidenceThreshold":cfg.review_confidence_threshold,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
