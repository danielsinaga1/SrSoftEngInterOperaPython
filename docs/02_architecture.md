# 02 — Architecture

## Module map

```mermaid
flowchart TD
    subgraph sources [Source documents]
        PDF[sample_fund_guidelines.pdf]
        CSV[sample_holdings.csv]
        TPL[report_template.xlsx]
        AK[firm_A_answer_key.xlsx]
    end

    subgraph engine [engine/ — clear module boundaries]
        ING[ingest.py<br/>docs → graph + provenance]
        GR[graph.py<br/>property graph + traversals]
        CFG[config.py<br/>firm method as data]
        CMP[compute.py<br/>deterministic figures]
        REC[reconcile.py<br/>reconcile + trace + firewall]
        NAR[narrative.py<br/>LLM prose, optional]
        REP[report.py<br/>populate xlsx]
        AUD[audit.py<br/>append-only log]
    end

    RUN[run.py<br/>single entrypoint]
    VER[verify.py<br/>constraint evidence]

    PDF --> ING
    CSV --> ING
    ING --> GR
    GR --> CMP
    CFG --> CMP
    CMP --> REC
    AK --> REC
    CMP --> NAR
    NAR --> REC
    CMP --> REP
    TPL --> REP
    RUN --- ING & CMP & REC & NAR & REP & AUD
    VER --- CMP & REC & AUD
```

## Why these boundaries

The system is split so that the **one thing examiners must trust — number
production — is isolated in a single auditable module** (`compute.py`) that has
no dependency on the LLM, the report writer, or the reconciler. Everything else
either feeds it (ingest, graph, config) or checks it (reconcile, traceability,
firewall, audit). This is what makes the no-LLM-numbers guarantee *structural*
rather than a promise.

## Data shapes

**Graph node / edge** (every one carries provenance):

```
Node(id, label, props, prov)
Edge(src, dst, rel, props, prov)
Provenance(source_doc, page, chunk_id, ingested_at, extraction_confidence)
```

**Figure** (the contract every computed metric satisfies):

```json
{
  "figure": "aggregate_non_ig_exposure",
  "value": "21.0%",
  "status": "BREACH",
  "limit": "max 20%",
  "utilization": "10500 bps",
  "graph_path": "(AssetClass:high_yield)-[:CONTRIBUTES_TO]->(Aggregate:non_ig)<-[:CONTRIBUTES_TO]-(AssetClass:structured_credit)<-[:CONTRIBUTES_TO]-(Position:COR-05)",
  "citation": {
    "source_doc": "sample_fund_guidelines.pdf",
    "page": 2,
    "chunk_id": "chunk_20fc",
    "passage_summary": "Aggregate non-investment-grade exposure cap"
  }
}
```

## Graph schema (labels and relationships)

```
(Fund)-[:PERMITS]->(AssetClass)                  # allocation limits live here
(Position)-[:IN_ASSET_CLASS]->(AssetClass)
(Position)-[:ISSUED_BY]->(Issuer)
(Issuer)-[:SUBSIDIARY_OF]->(Issuer)              # parent rollup (Firm B GRE)
(AssetClass)-[:CONTRIBUTES_TO]->(Aggregate)      # non_ig, liquid_assets
(Position)-[:CONTRIBUTES_TO]->(Aggregate)        # fallen angels (Firm B)
(Issuer)-[:GOVERNED_BY]->(ConcentrationRule)     # single_issuer 8%, gre 12%
(Position)-[:MEASURED_BY]->(RiskMetric)          # duration, dv01
(RiskMetric)-[:HAS_BREACH_ACTION]->(BreachAction)-[:OWNED_BY]->(Owner)
```

The limit for each figure is a property of the node the traversal ends on
(AssetClass / Aggregate / ConcentrationRule / RiskMetric), so the computation
cannot obtain a value without also walking to its governing limit and its
provenance. (Sample graph: 44 nodes, 78 edges.)

## Runtime

Pure Python 3.10+ plus three small libraries (`pdfplumber`, `openpyxl`,
`PyYAML`); `anthropic` only if the optional LLM narrative is used. No database
server — the audit log is a local SQLite file. One command runs end to end; see
the README.
