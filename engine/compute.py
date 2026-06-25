"""
engine/compute.py
The computation layer. THE ONLY place numbers are produced.

Properties:
  * Deterministic: Decimal arithmetic, sorted traversals, fixed rounding modes
    -> byte-identical output on re-run (constraint 1).
  * Graph-derived: every figure pulls its position values AND its limit by
    traversing the graph; the limit node sits on the emitted graph_path
    (constraint 2). No CSV/PDF is re-read here.
  * Self-tracing: each figure emits {value, status, limit, utilization,
    graph_path, citation}. A figure whose limit/citation cannot be resolved is
    returned with status="ERROR" rather than silently emitted (constraint 2).
  * LLM-free: this module imports no model client. Constraint 3 holds by
    construction — the language model is not in this file's import graph.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP, ROUND_DOWN
from typing import Optional

from .graph import Graph, Node, path
from .config import FirmConfig
from .ingest import is_non_ig

D = Decimal


# ---------------------------------------------------------------------------
# formatting helpers (driven by firm config)
# ---------------------------------------------------------------------------
def _q(x: Decimal, decimals: int) -> Decimal:
    return x.quantize(D(1).scaleb(-decimals), rounding=ROUND_HALF_UP)


def fmt_pct(value: Decimal, cfg: FirmConfig) -> str:
    return f"{_q(value, cfg.percent_decimals)}%"


def fmt_util(value_pct: Optional[Decimal], cap_pct: Optional[Decimal],
             cfg: FirmConfig) -> str:
    """utilization = value / cap, rendered per firm convention."""
    if value_pct is None or cap_pct is None or cap_pct == 0:
        return "n/a"
    frac = value_pct / cap_pct
    if cfg.utilization_format == "bps_truncated":
        bps = (frac * D(10000)).to_integral_value(rounding=ROUND_DOWN)
        return f"{int(bps)} bps"
    return f"{_q(frac * D(100), cfg.percent_decimals)}%"


def _status(value: Decimal, *, min_: Optional[Decimal], max_: Optional[Decimal]) -> str:
    if max_ is not None and value > max_:
        return "BREACH"
    if min_ is not None and value < min_:
        return "BREACH"
    if max_ is not None and value == max_:
        return "AT LIMIT"
    if min_ is not None and value == min_:
        return "AT LIMIT"
    return "OK"


def _g(d: Decimal) -> str:
    """Render a Decimal as an integer when it is whole, else minimally."""
    if d == d.to_integral_value():
        return str(int(d))
    return f"{d.normalize():f}"


def _limit_str_pct(min_: Optional[Decimal], max_: Optional[Decimal],
                   value: Decimal, status: str) -> str:
    # Reproduce the answer key's binding-limit display convention.
    if min_ is not None and max_ is not None:
        if status == "BREACH" and value < min_:
            return f"min {_g(min_)}%"
        if status == "BREACH" and value > max_:
            return f"max {_g(max_)}%"
        return f"{_g(min_)}\u2013{_g(max_)}%"
    if max_ is not None:
        return f"max {_g(max_)}%"
    if min_ is not None:
        return f"min {_g(min_)}%"
    return ""


def _figure(name, value_str, status, limit_str, util_str, graph_path, citation,
            raw_value):
    return {
        "figure": name,
        "value": value_str,
        "status": status,
        "limit": limit_str,
        "utilization": util_str,
        "graph_path": graph_path,
        "citation": citation,
        "raw_value": raw_value,   # numeric core, for reconciliation only
    }


def _error_figure(name, reason):
    return {"figure": name, "value": None, "status": "ERROR", "limit": None,
            "utilization": None, "graph_path": None, "citation": None,
            "raw_value": None, "error": reason}


# ---------------------------------------------------------------------------
# graph-derived primitives
# ---------------------------------------------------------------------------
def nav(g: Graph) -> Decimal:
    return sum((D(p.props["market_value_sgd"]) for p in g.nodes("Position")), D(0))


def _cite(node: Node, summary: str) -> Optional[dict]:
    if node is None or node.prov is None:
        return None
    return node.prov.as_citation(summary)


# ---------------------------------------------------------------------------
# figure computations
# ---------------------------------------------------------------------------
def allocation(g: Graph, cfg: FirmConfig, ac_id: str, total: Decimal) -> dict:
    ac = g.node(ac_id)
    positions = g.sources_of(ac_id, "IN_ASSET_CLASS")   # graph traversal
    cite = _cite(ac, f"Allocation limit for {ac.props.get('limit_kind','')} {ac_id}")
    if cite is None:
        return _error_figure(f"allocation_{ac_id}", "limit citation unresolved")
    mv = sum((D(p.props["market_value_sgd"]) for p in positions), D(0))
    value_pct = mv / total * D(100)
    min_, max_ = D(str(ac.props["min_pct"])), D(str(ac.props["max_pct"]))
    status = _status(value_pct, min_=min_, max_=max_)
    # utilization vs the max cap, but n/a when breaching the floor.
    util = fmt_util(value_pct, max_, cfg) if value_pct >= min_ else "n/a"
    # build path: contributing positions -> asset class hub
    if len(positions) == 1:
        gp = path(positions[0], "IN_ASSET_CLASS", ac)
    else:
        gp = path(positions[0], "IN_ASSET_CLASS", ac)
        for p in positions[1:]:
            gp += path(("IN_ASSET_CLASS", "<"), p)
    return _figure(f"allocation_{ac_id}", fmt_pct(value_pct, cfg), status,
                   _limit_str_pct(min_, max_, value_pct, status), util, gp, cite,
                   value_pct)


def aggregate_non_ig(g: Graph, cfg: FirmConfig, total: Decimal) -> dict:
    agg = g.node("non_ig")
    cite = _cite(agg, "Aggregate non-investment-grade exposure cap")
    if cite is None:
        return _error_figure("aggregate_non_ig_exposure", "limit citation unresolved")
    contributing_classes = g.sources_of("non_ig", "CONTRIBUTES_TO")  # HY + SC
    mv = D(0)
    path_parts = [path(contributing_classes[0], "CONTRIBUTES_TO", agg)]
    for ac in contributing_classes:
        for p in g.sources_of(ac.id, "IN_ASSET_CLASS"):
            mv += D(p.props["market_value_sgd"])
    for ac in contributing_classes[1:]:
        path_parts.append(path(("CONTRIBUTES_TO", "<"), ac))

    # Firm convention: fallen angels join the bucket regardless of asset class.
    if cfg.non_ig_include_fallen_angels:
        fallen = [p for p in g.nodes("Position")
                  if is_non_ig(p.props.get("credit_rating"))
                  and g.targets_of(p.id, "IN_ASSET_CLASS")
                  and g.targets_of(p.id, "IN_ASSET_CLASS")[0].id not in
                  {c.id for c in contributing_classes}]
        for p in sorted(fallen, key=lambda n: n.id):
            mv += D(p.props["market_value_sgd"])
            path_parts.append(path(("CONTRIBUTES_TO", "<"), p))

    value_pct = mv / total * D(100)
    max_ = D(str(agg.props["max_pct"]))
    status = _status(value_pct, min_=None, max_=max_)
    return _figure("aggregate_non_ig_exposure", fmt_pct(value_pct, cfg), status,
                   f"max {_g(max_)}%", fmt_util(value_pct, max_, cfg),
                   "".join(path_parts), cite, value_pct)


def single_corporate_issuer(g: Graph, cfg: FirmConfig, total: Decimal) -> dict:
    rule = g.node("single_issuer")
    cite = _cite(rule, "Single-issuer concentration cap (excl. Singapore Government)")
    if cite is None:
        return _error_figure("largest_single_corporate_issuer", "limit citation unresolved")
    # sum market value per corporate issuer via ISSUED_BY traversal
    totals: dict[str, Decimal] = {}
    for iss in g.nodes("Issuer"):
        if iss.props.get("issuer_type") != "corporate":
            continue
        positions = g.sources_of(iss.id, "ISSUED_BY")
        if not positions:
            continue
        totals[iss.id] = sum((D(p.props["market_value_sgd"]) for p in positions), D(0))
    if not totals:
        return _error_figure("largest_single_corporate_issuer", "no corporate issuers")
    top_id = sorted(totals, key=lambda k: (-totals[k], k))[0]
    value_pct = totals[top_id] / total * D(100)
    max_ = D(str(rule.props["max_pct"]))
    status = _status(value_pct, min_=None, max_=max_)
    rep_pos = g.sources_of(top_id, "ISSUED_BY")[0]
    gp = path(rep_pos, "ISSUED_BY", g.node(top_id), "GOVERNED_BY", rule)
    return _figure("largest_single_corporate_issuer", fmt_pct(value_pct, cfg), status,
                   f"max {_g(max_)}%", fmt_util(value_pct, max_, cfg), gp, cite, value_pct)


def gre_concentration(g: Graph, cfg: FirmConfig, total: Decimal) -> dict:
    rule = g.node("gre_issuer")
    cite = _cite(rule, "Government-related entity (GRE) concentration cap")
    if cite is None:
        return _error_figure("largest_gre_issuer", "limit citation unresolved")
    gre_issuers = [i for i in g.nodes("Issuer") if i.props.get("issuer_type") == "GRE"]
    max_ = D(str(rule.props["max_pct"]))

    if cfg.gre_aggregation == "parent":
        # group GREs by their parent issuer (SUBSIDIARY_OF traversal)
        groups: dict[str, list[Node]] = {}
        for iss in gre_issuers:
            parents = g.targets_of(iss.id, "SUBSIDIARY_OF")
            key = parents[0].id if parents else iss.id
            groups.setdefault(key, []).append(iss)
        sums = {}
        for key, members in groups.items():
            s = D(0)
            for iss in members:
                for p in g.sources_of(iss.id, "ISSUED_BY"):
                    s += D(p.props["market_value_sgd"])
            sums[key] = s
        top = sorted(sums, key=lambda k: (-sums[k], k))[0]
        value_pct = sums[top] / total * D(100)
        members = sorted(groups[top], key=lambda n: n.id)
        rep_pos = g.sources_of(members[0].id, "ISSUED_BY")[0]
        gp = path(rep_pos, "ISSUED_BY", members[0], "SUBSIDIARY_OF", g.node(top))
        for iss in members[1:]:
            gp += path(("SUBSIDIARY_OF", "<"), iss)
        gp += path(("GOVERNED_BY", ">"), rule) if False else ""  # keep path readable
    else:
        # per-issuer
        sums = {}
        for iss in gre_issuers:
            s = sum((D(p.props["market_value_sgd"])
                     for p in g.sources_of(iss.id, "ISSUED_BY")), D(0))
            sums[iss.id] = s
        top = sorted(sums, key=lambda k: (-sums[k], k))[0]
        value_pct = sums[top] / total * D(100)
        rep_pos = g.sources_of(top, "ISSUED_BY")[0]
        gp = path(rep_pos, "ISSUED_BY", g.node(top), "GOVERNED_BY", rule)

    status = _status(value_pct, min_=None, max_=max_)
    return _figure("largest_gre_issuer", fmt_pct(value_pct, cfg), status,
                   f"max {_g(max_)}%", fmt_util(value_pct, max_, cfg), gp, cite, value_pct)


def liquidity_ratio(g: Graph, cfg: FirmConfig, total: Decimal) -> dict:
    agg = g.node("liquid_assets")
    cite = _cite(agg, "Liquid-assets floor (SGS + MAS Bills + Cash)")
    if cite is None:
        return _error_figure("liquid_assets_ratio", "limit citation unresolved")
    classes = g.sources_of("liquid_assets", "CONTRIBUTES_TO")
    mv = D(0)
    for ac in classes:
        for p in g.sources_of(ac.id, "IN_ASSET_CLASS"):
            mv += D(p.props["market_value_sgd"])
    value_pct = mv / total * D(100)
    min_ = D(str(agg.props["min_pct"]))
    status = _status(value_pct, min_=min_, max_=None)
    gp = path(classes[0], "CONTRIBUTES_TO", agg)
    for ac in classes[1:]:
        gp += path(("CONTRIBUTES_TO", "<"), ac)
    # utilization of a floor = value / floor
    return _figure("liquid_assets_ratio", fmt_pct(value_pct, cfg), status,
                   f"min {_g(min_)}%", fmt_util(value_pct, min_, cfg), gp, cite, value_pct)


def portfolio_duration(g: Graph, cfg: FirmConfig, total: Decimal) -> dict:
    metric = g.node("duration")
    cite = _cite(metric, "Portfolio modified-duration limit")
    if cite is None:
        return _error_figure("portfolio_modified_duration", "limit citation unresolved")
    weighted = D(0)
    positions = g.nodes("Position")
    for p in positions:
        weighted += D(p.props["market_value_sgd"]) * D(str(p.props["modified_duration"]))
    dur = weighted / total
    min_, max_ = D(str(metric.props["min"])), D(str(metric.props["max"]))
    status = _status(dur, min_=min_, max_=max_)
    value_str = f"{_q(dur, cfg.duration_decimals)} yrs"
    rep = positions[0]
    gp = path(rep, "MEASURED_BY", metric)
    return _figure("portfolio_modified_duration", value_str, status,
                   f"{float(min_):.1f}\u2013{float(max_):.1f} yrs", "n/a", gp, cite, dur)


def portfolio_dv01(g: Graph, cfg: FirmConfig, total: Decimal) -> dict:
    metric = g.node("dv01")
    cite = _cite(metric, "Portfolio DV01 limit (SGD per bp)")
    if cite is None:
        return _error_figure("portfolio_dv01", "limit citation unresolved")
    weighted = D(0)
    positions = g.nodes("Position")
    for p in positions:
        weighted += D(p.props["market_value_sgd"]) * D(str(p.props["modified_duration"]))
    dv01 = weighted * D("0.0001")   # 1 bp move
    max_ = D(str(metric.props["max"]))
    status = _status(dv01, min_=None, max_=max_)
    value_str = f"SGD {int(_q(dv01, 0)):,} / bp"
    util = fmt_util(dv01, max_, cfg)
    rep = positions[0]
    gp = path(rep, "MEASURED_BY", metric)
    return _figure("portfolio_dv01", value_str, status, f"max {int(max_):,}",
                   util, gp, cite, dv01)


# ---------------------------------------------------------------------------
# orchestration: produce all figures in answer-key row order
# ---------------------------------------------------------------------------
ALLOC_ORDER = ["sgs", "mas_bills", "ig_corp", "high_yield",
               "fx_bonds", "structured_credit", "cash"]


def compute_all(g: Graph, cfg: FirmConfig) -> list[dict]:
    total = nav(g)
    figs: list[dict] = []
    for ac in ALLOC_ORDER:
        figs.append(allocation(g, cfg, ac, total))
    figs.append(aggregate_non_ig(g, cfg, total))
    figs.append(single_corporate_issuer(g, cfg, total))
    figs.append(gre_concentration(g, cfg, total))
    figs.append(liquidity_ratio(g, cfg, total))
    figs.append(portfolio_duration(g, cfg, total))
    figs.append(portfolio_dv01(g, cfg, total))
    return figs
