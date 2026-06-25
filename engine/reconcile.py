"""
engine/reconcile.py
Three independent checks (Phase 5):

  1. reconcile()   -- per-figure value/status vs the answer key, with delta.
  2. traceability()-- every figure resolves figure -> graph_path -> source.
  3. firewall()    -- proves the narrative introduces NO number absent from the
                      computed output (constraint 3, verified not asserted).

Tolerance (justified): percentages compared to 0.1 percentage points (the answer
key's display precision), duration to 0.01 yrs, DV01 exact to the SGD. Because
the computation is deterministic and the dataset's NAV is exactly SGD 100,000,000,
every delta is 0.000 in practice; the tolerance only absorbs display rounding.
"""
from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

import openpyxl

D = Decimal
_NUM = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")

# figure name (compute order) -> answer-key row metric label
FIGURE_TO_METRIC = [
    ("allocation_sgs", "Singapore Government Securities"),
    ("allocation_mas_bills", "MAS Bills"),
    ("allocation_ig_corp", "Investment Grade Corporate Bonds"),
    ("allocation_high_yield", "High Yield Bonds"),
    ("allocation_fx_bonds", "Foreign Currency Bonds (hedged)"),
    ("allocation_structured_credit", "Structured Credit (ABS/MBS)"),
    ("allocation_cash", "Cash & Cash Equivalents"),
    ("aggregate_non_ig_exposure", "Aggregate non-IG exposure"),
    ("largest_single_corporate_issuer", "Largest single corporate issuer"),
    ("largest_gre_issuer", "Largest GRE issuer"),
    ("liquid_assets_ratio", "Liquid assets ratio"),
    ("portfolio_modified_duration", "Portfolio modified duration"),
    ("portfolio_dv01", "Portfolio DV01"),
]

TOL = {"pct": D("0.1"), "yrs": D("0.01"), "dv01": D("0")}


def _first_num(s: str | None) -> Decimal | None:
    if s is None:
        return None
    m = _NUM.search(str(s))
    if not m:
        return None
    return D(m.group(0).replace(",", ""))


def load_answer_key(xlsx_path: str | Path) -> dict[str, dict]:
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    out: dict[str, dict] = {}
    for r in rows[1:]:
        if not r or r[1] is None:
            continue
        section, metric, value, limit, util, status = r[0], r[1], r[2], r[3], r[4], r[5]
        out[str(metric)] = {"value": value, "limit": limit,
                            "utilization": util, "status": status}
    return out


def firm_b_expected(firm_a_key: dict[str, dict]) -> dict[str, dict]:
    """Firm B answer key derived from firm_B_brief.md: identical to Firm A except
    the two figures the brief overrides."""
    key = {k: dict(v) for k, v in firm_a_key.items()}
    key["Aggregate non-IG exposure"].update(value="21.0%", status="BREACH")
    key["Largest GRE issuer"].update(value="13.0%", status="BREACH")
    return key


def _tol_for(metric: str) -> Decimal:
    if "duration" in metric.lower():
        return TOL["yrs"]
    if "dv01" in metric.lower():
        return TOL["dv01"]
    return TOL["pct"]


def reconcile(figures: list[dict], answer_key: dict[str, dict]) -> dict:
    results = []
    by_name = {f["figure"]: f for f in figures}
    all_pass = True
    for fig_name, metric in FIGURE_TO_METRIC:
        fig = by_name.get(fig_name)
        exp = answer_key.get(metric)
        if fig is None or exp is None:
            results.append({"figure": fig_name, "metric": metric, "pass": False,
                            "reason": "missing figure or answer-key row"})
            all_pass = False
            continue
        got_v, exp_v = _first_num(fig["value"]), _first_num(exp["value"])
        delta = None
        if got_v is not None and exp_v is not None:
            delta = got_v - exp_v
        tol = _tol_for(metric)
        value_ok = (delta is not None and abs(delta) <= tol)
        status_ok = (str(fig["status"]).strip().upper() ==
                     str(exp["status"]).strip().upper())
        ok = value_ok and status_ok
        all_pass = all_pass and ok
        results.append({
            "figure": fig_name, "metric": metric,
            "computed_value": fig["value"], "expected_value": exp["value"],
            "delta": (f"{delta:+}" if delta is not None else None),
            "computed_status": fig["status"], "expected_status": exp["status"],
            "pass": ok,
        })
    return {"all_pass": all_pass, "rows": results}


def traceability(figures: list[dict], graph) -> dict:
    rows = []
    all_ok = True
    for f in figures:
        has_path = bool(f.get("graph_path"))
        cit = f.get("citation") or {}
        has_cite = bool(cit.get("source_doc") and cit.get("chunk_id"))
        ok = has_path and has_cite and f.get("status") != "ERROR"
        all_ok = all_ok and ok
        rows.append({"figure": f["figure"], "has_graph_path": has_path,
                     "has_citation": has_cite,
                     "source": f"{cit.get('source_doc')}#p{cit.get('page')}"
                               f"/{cit.get('chunk_id')}" if has_cite else None,
                     "pass": ok})
    return {"all_pass": all_ok, "rows": rows}


def allowed_numbers(figures: list[dict], extra: list[str] | None = None) -> set[Decimal]:
    allowed: set[Decimal] = set()
    for f in figures:
        for field in ("value", "limit", "utilization"):
            s = f.get(field)
            if s is None:
                continue
            for m in _NUM.finditer(str(s)):
                allowed.add(D(m.group(0).replace(",", "")))
    for s in (extra or []):
        for m in _NUM.finditer(str(s)):
            allowed.add(D(m.group(0).replace(",", "")))
    return allowed


def firewall(narrative: str, figures: list[dict],
             extra_allowed: list[str] | None = None) -> dict:
    """Every number in the narrative must already exist in the computed output."""
    allowed = allowed_numbers(figures, extra_allowed)
    violations = []
    for m in _NUM.finditer(narrative or ""):
        val = D(m.group(0).replace(",", ""))
        if val not in allowed:
            violations.append(m.group(0))
    return {"pass": not violations, "violations": sorted(set(violations)),
            "allowed_count": len(allowed)}
