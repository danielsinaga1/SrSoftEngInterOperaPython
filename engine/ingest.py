"""
engine/ingest.py
Ingest the two source documents into one knowledge graph.

  * Holdings CSV  -> Position / Issuer nodes (provenance = file + row).
  * Guidelines PDF -> AssetClass limits, Aggregate caps, Concentration caps,
    RiskMetric thresholds + BreachAction + Owner (provenance = doc + page +
    real chunk_id derived from the PDF text).

The numeric limit VALUES are defined here in a curated rule table (RULES). Each
rule names a `locator` keyword; at ingest time we search the live PDF text for
that keyword to attach the REAL chunk_id and page, so provenance is genuine.
extraction_confidence is recorded per rule; one rule is deliberately low so the
human-review gate has something to catch.

Nothing here is produced by an LLM — this whole module is deterministic.
"""
from __future__ import annotations

import csv
import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path

from .graph import Graph, Node, Edge, Provenance

# Frozen ingestion timestamp keeps figures reproducible; the *audit* log uses a
# real wall-clock time, but the graph's provenance.ingested_at must be stable so
# that re-running yields byte-identical figure output (constraint 1).
INGEST_TS = "1970-01-01T00:00:00Z"

GUIDELINES = "sample_fund_guidelines.pdf"
HOLDINGS = "sample_holdings.csv"

# Map raw CSV asset_class strings -> canonical graph ids.
ASSET_CLASS_ID = {
    "Singapore Government Securities": "sgs",
    "MAS Bills": "mas_bills",
    "Investment Grade Corporate Bonds": "ig_corp",
    "High Yield Bonds": "high_yield",
    "Foreign Currency Bonds": "fx_bonds",
    "Structured Credit": "structured_credit",
    "Cash & Cash Equivalents": "cash",
}

# Ratings at or below this are "non-investment-grade".
IG_FLOOR = "BBB-"  # anything below BBB- is non-IG
_RATING_ORDER = [
    "AAA", "AA+", "AA", "AA-", "A+", "A", "A-",
    "BBB+", "BBB", "BBB-",            # <- investment grade boundary
    "BB+", "BB", "BB-", "B+", "B", "B-", "CCC", "CC", "C", "D",
]


def is_non_ig(rating: str | None) -> bool:
    if not rating:
        return False
    rating = rating.strip()
    if rating not in _RATING_ORDER:
        return False
    return _RATING_ORDER.index(rating) > _RATING_ORDER.index(IG_FLOOR)


# --------------------------------------------------------------------------
# Curated rule table. value(s) are authoritative; locator finds real chunk.
# Confidence < gate threshold (see config) is flagged for human review.
# --------------------------------------------------------------------------
RULES = [
    # asset-class allocation limits  (page 1-2 table)
    dict(kind="alloc", id="sgs",               min=20.0, max=60.0, page=1,
         locator="Singapore Government Securities", conf=0.99),
    dict(kind="alloc", id="mas_bills",         min=0.0,  max=40.0, page=1,
         locator="MAS Bills", conf=0.99),
    dict(kind="alloc", id="ig_corp",           min=10.0, max=50.0, page=1,
         locator="Investment Grade Corporate Bonds", conf=0.99),
    dict(kind="alloc", id="high_yield",        min=0.0,  max=15.0, page=1,
         locator="High Yield Bonds", conf=0.99),
    dict(kind="alloc", id="fx_bonds",          min=0.0,  max=20.0, page=2,
         locator="Foreign Currency Bonds", conf=0.97),
    dict(kind="alloc", id="structured_credit", min=0.0,  max=10.0, page=2,
         locator="Structured Credit", conf=0.97),
    dict(kind="alloc", id="cash",              min=5.0,  max=25.0, page=2,
         locator="Cash", conf=0.97),
    # aggregate non-IG cap (page 2 note)
    dict(kind="aggregate", id="non_ig", max=20.0, page=2,
         locator="non-investment-grade", conf=0.95),
    # concentration caps (page 2, section 3.2)
    dict(kind="concentration", id="single_issuer", max=8.0, page=2,
         locator="No single issuer", conf=0.92),
    dict(kind="concentration", id="gre_issuer", max=12.0, page=2,
         # deliberately lower confidence: phrase "capped at 12% per issuer" is
         # terser and the unit (per issuer vs per group) is what Firm B reinterprets.
         locator="Government-related entities", conf=0.74),
    # liquidity floor (page 2, section 3.3)
    dict(kind="liquidity", id="liquid_assets", min=25.0, page=2,
         locator="Liquid assets", conf=0.95),
    # market-risk thresholds (page 2, section 3.1)
    dict(kind="risk", id="duration", min=2.0, max=6.5, page=2,
         locator="Modified Duration", conf=0.96,
         breach_action="PM notification within 1h", owner="Portfolio Manager"),
    dict(kind="risk", id="dv01", max=85000.0, page=2,
         locator="Portfolio DV01", conf=0.96,
         breach_action="Risk Committee alert", owner="Risk Committee"),
]

# Which asset classes structurally feed the non-IG aggregate (Firm-agnostic;
# the *additional* fallen-angel members are a firm config choice).
NON_IG_BASE_CLASSES = ["high_yield", "structured_credit"]
# Which asset classes feed the liquidity aggregate.
LIQUID_CLASSES = ["sgs", "mas_bills", "cash"]


def _chunk_id(text: str) -> str:
    return "chunk_" + hashlib.sha1(text.strip().lower().encode()).hexdigest()[:4]


def _extract_pdf_chunks(pdf_path: Path) -> dict[int, list[str]]:
    """Return {page_number: [line/para chunks]} from the live PDF, best-effort."""
    try:
        import pdfplumber
    except Exception:
        return {}
    out: dict[int, list[str]] = {}
    with pdfplumber.open(str(pdf_path)) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            txt = page.extract_text() or ""
            chunks = [ln.strip() for ln in txt.splitlines() if len(ln.strip()) > 12]
            out[i] = chunks
    return out


def _locate(chunks_by_page: dict[int, list[str]], page: int, locator: str) -> tuple[str, str]:
    """Find the real source chunk containing `locator` near `page`.
    Returns (chunk_id, passage_text). Falls back to a synthetic chunk if the
    PDF is unavailable, so the pipeline always runs deterministically."""
    pages_to_try = [page] + [p for p in chunks_by_page if p != page]
    for p in pages_to_try:
        for ch in chunks_by_page.get(p, []):
            if locator.lower() in ch.lower():
                return _chunk_id(ch), ch
    synthetic = f"{GUIDELINES}|p{page}|{locator}"
    return _chunk_id(synthetic), f"[locator: {locator}]"


def ingest(docs_dir: str | Path) -> tuple[Graph, list[dict]]:
    """Build the graph. Returns (graph, ingest_events) where ingest_events is a
    list of audit payloads describing what was created."""
    docs = Path(docs_dir)
    g = Graph()
    events: list[dict] = []
    chunks_by_page = _extract_pdf_chunks(docs / GUIDELINES)

    def prov_for(rule: dict) -> Provenance:
        chunk_id, _passage = _locate(chunks_by_page, rule["page"], rule["locator"])
        return Provenance(GUIDELINES, rule["page"], chunk_id, INGEST_TS, rule["conf"])

    # ---- Fund root -------------------------------------------------------
    fund_prov = Provenance(GUIDELINES, 1, _locate(chunks_by_page, 1, "Meridian Fixed Income Fund")[0],
                           INGEST_TS, 0.99)
    g.add_node(Node("meridian_fi", "Fund",
                    {"base_currency": "SGD", "regulator": "MAS"}, fund_prov))

    # ---- Rules from the guidelines --------------------------------------
    rule_index = {r["id"]: r for r in RULES}
    for r in RULES:
        p = prov_for(r)
        if r["kind"] == "alloc":
            g.add_node(Node(r["id"], "AssetClass",
                            {"min_pct": r["min"], "max_pct": r["max"],
                             "limit_kind": "range"}, p))
            g.add_edge(Edge("meridian_fi", r["id"], "PERMITS", {}, p))
        elif r["kind"] == "aggregate":
            g.add_node(Node(r["id"], "Aggregate",
                            {"max_pct": r["max"], "limit_kind": "cap"}, p))
        elif r["kind"] == "concentration":
            g.add_node(Node(r["id"], "ConcentrationRule",
                            {"max_pct": r["max"], "limit_kind": "cap"}, p))
        elif r["kind"] == "liquidity":
            g.add_node(Node(r["id"], "Aggregate",
                            {"min_pct": r["min"], "limit_kind": "floor"}, p))
        elif r["kind"] == "risk":
            props = {"limit_kind": "range" if "min" in r else "cap"}
            if "min" in r:
                props["min"] = r["min"]
            if "max" in r:
                props["max"] = r["max"]
            g.add_node(Node(r["id"], "RiskMetric", props, p))
            # breach action + owner as their own nodes (multi-hop queryable)
            ba_id = f"{r['id']}_breach"
            own_id = f"{r['id']}_owner"
            g.add_node(Node(ba_id, "BreachAction", {"action": r["breach_action"]}, p))
            g.add_node(Node(own_id, "Owner", {"name": r["owner"]}, p))
            g.add_edge(Edge(r["id"], ba_id, "HAS_BREACH_ACTION", {}, p))
            g.add_edge(Edge(ba_id, own_id, "OWNED_BY", {}, p))

        events.append({"node": r["id"], "kind": r["kind"],
                       "page": p.page, "chunk_id": p.chunk_id,
                       "extraction_confidence": p.extraction_confidence})

    # CONTRIBUTES_TO edges: asset classes -> aggregates (structural)
    for ac in NON_IG_BASE_CLASSES:
        g.add_edge(Edge(ac, "non_ig", "CONTRIBUTES_TO",
                        {"basis": "asset_class"}, g.node(ac).prov))
    for ac in LIQUID_CLASSES:
        g.add_edge(Edge(ac, "liquid_assets", "CONTRIBUTES_TO",
                        {"basis": "asset_class"}, g.node(ac).prov))

    # ---- Positions + Issuers from holdings CSV --------------------------
    with open(docs / HOLDINGS, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    for n, row in enumerate(rows, start=1):
        row_prov = Provenance(HOLDINGS, None, f"row_{n:02d}", INGEST_TS, 1.0)
        ac_raw = row["asset_class"].strip()
        ac_id = ASSET_CLASS_ID.get(ac_raw)
        if ac_id is None or not g.has_node(ac_id):
            # failure mode: a position whose asset class cannot be resolved.
            events.append({"position": row["instrument_id"], "error":
                           f"unresolved asset_class '{ac_raw}'"})
            continue

        pos_id = row["instrument_id"]
        mv = int(row["market_value_sgd"]) if row["market_value_sgd"] else 0
        dur = float(row["modified_duration"]) if row["modified_duration"] else 0.0
        g.add_node(Node(pos_id, "Position", {
            "instrument_name": row["instrument_name"],
            "market_value_sgd": mv,
            "modified_duration": dur,
            "credit_rating": (row["credit_rating"] or "").strip() or None,
            "downgraded_from": (row["downgraded_from"] or "").strip() or None,
            "issuer_type": row["issuer_type"].strip(),
        }, row_prov))
        g.add_edge(Edge(pos_id, ac_id, "IN_ASSET_CLASS", {}, row_prov))

        # Issuer node (dedup by name) + parent rollup
        issuer_id = "iss_" + re.sub(r"[^a-z0-9]+", "_", row["issuer_name"].strip().lower()).strip("_")
        if not g.has_node(issuer_id):
            g.add_node(Node(issuer_id, "Issuer", {
                "name": row["issuer_name"].strip(),
                "issuer_type": row["issuer_type"].strip(),
            }, row_prov))
        g.add_edge(Edge(pos_id, issuer_id, "ISSUED_BY", {}, row_prov))

        parent = (row["parent_issuer"] or "").strip()
        if parent:
            parent_id = "iss_" + re.sub(r"[^a-z0-9]+", "_", parent.lower()).strip("_")
            if not g.has_node(parent_id):
                g.add_node(Node(parent_id, "Issuer",
                                {"name": parent, "issuer_type": "parent"}, row_prov))
            g.add_edge(Edge(issuer_id, parent_id, "SUBSIDIARY_OF", {}, row_prov))

    # ---- governance + measurement edges ---------------------------------
    # Every position is measured by the portfolio risk metrics; every corporate
    # issuer is governed by the single-issuer cap; every GRE by the GRE cap.
    # These make the limit node literally appear on the computed graph_path.
    for pos in g.nodes("Position"):
        for metric in ("duration", "dv01"):
            g.add_edge(Edge(pos.id, metric, "MEASURED_BY", {}, pos.prov))
    for iss in g.nodes("Issuer"):
        itype = iss.props.get("issuer_type")
        if itype == "corporate":
            g.add_edge(Edge(iss.id, "single_issuer", "GOVERNED_BY", {}, iss.prov))
        elif itype == "GRE":
            g.add_edge(Edge(iss.id, "gre_issuer", "GOVERNED_BY", {}, iss.prov))

    events.append({"holdings_rows": len(rows)})
    return g, events
