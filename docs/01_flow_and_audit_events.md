# 01 — Process Flow & Audit Event Catalogue

This document covers the workflow design: how a report is produced today (AS-IS),
how this system produces it (TO-BE), where the human sign-off sits, where the
deterministic/LLM boundary is drawn, and the full catalogue of audit events.

---

## 1. AS-IS (typical manual process)

```mermaid
flowchart LR
    A[Guidelines PDF] --> H[Analyst reads limits by hand]
    B[Holdings CSV] --> S[Analyst builds spreadsheet]
    H --> S
    S --> C[Manual formulas compute figures]
    C --> R[Report pasted together]
    R --> X[Email to Risk & Compliance]
    style C fill:#fdd
    style R fill:#fdd
```

Failure points (red): figures live in ad-hoc spreadsheet formulas with no
provenance; a number cannot be traced back to the guideline clause that governs
it; re-running next quarter is not guaranteed to reproduce the same logic; and
nothing prevents a hand-typed figure from drifting from its source.

## 2. TO-BE (this system)

```mermaid
flowchart TD
    G[sample_fund_guidelines.pdf] --> ING[ingest.py]
    H[sample_holdings.csv] --> ING
    ING --> KG[(Knowledge Graph<br/>nodes+edges with provenance)]
    KG --> GATE{Human review gate<br/>confidence ≥ threshold?}
    GATE -- below threshold --> REV[Hold for human sign-off]
    REV -- approved --> COMP
    GATE -- auto-pass --> COMP[compute.py<br/>deterministic figures]
    CFG[firm_A.yaml / firm_B.yaml] --> COMP
    COMP --> FIG[Figures: value, status, limit,<br/>graph_path, citation]
    FIG --> REC[reconcile.py vs answer key]
    FIG --> TRC[traceability check]
    FIG --> NAR[narrative.py prose only]
    NAR --> FW{firewall:<br/>every number ∈ computed?}
    FW -- yes --> OUT[report.xlsx + JSON]
    FW -- no --> REJ[reject narrative]
    REC --> AUD[(append-only audit log)]
    TRC --> AUD
    FW --> AUD
    COMP --> AUD
    ING --> AUD
    style COMP fill:#dfd
    style NAR fill:#ddf
    style FW fill:#ffd
    style AUD fill:#eee
```

Green = deterministic number production. Blue = the only LLM-permitted step.
Yellow = the firewall that guarantees the blue box never becomes a number source.

## 3. The human review gate

Entity extraction from a PDF is error-prone, so the extracted graph is **not
trusted automatically**. Each extracted limit node carries an
`extraction_confidence`. The gate criterion is:

> `extraction_confidence >= review_confidence_threshold` (default **0.80**,
> set in firm config) → **auto-pass**. Otherwise → **HELD_FOR_REVIEW** until a
> human signs off (`run.py --approve-graph`).

In the sample data the GRE concentration rule is ingested at confidence **0.74**
(its "12% per issuer" wording is exactly what Firm B reinterprets), so it is
deliberately flagged. The gate decision — threshold, flagged nodes, and outcome
— is written to the audit log every run, so an examiner sees what a human was
asked to approve and whether they did.

## 4. Deterministic / LLM boundary

| Concern | Who does it | Where |
|---|---|---|
| Extracting limits & positions | Deterministic code | `engine/ingest.py` |
| Building the graph | Deterministic code | `engine/graph.py` |
| **Producing every number** | **Deterministic code** | **`engine/compute.py`** |
| Reconciliation, traceability | Deterministic code | `engine/reconcile.py` |
| Writing prose commentary | LLM (optional) | `engine/narrative.py` |
| Verifying prose has no new numbers | Deterministic firewall | `engine/reconcile.py::firewall` |

The boundary is enforced structurally, not by convention: `compute.py` imports no
model client (checked in `verify.py`), and any number the LLM emits in the
narrative is rejected unless it already appears in the computed figures.

## 5. Audit event catalogue

Every run appends the following events to the append-only log
(`out/audit.db`). Each row also carries `ts`, `run_id`, `prev_hash`, and
`row_hash` (a SHA-256 hash chain). Retention targets follow the guidelines
§5.1 (7 years transaction data, 10 years investor-facing reports).

| Event | Trigger | Data captured | Retention |
|---|---|---|---|
| `run_started` | Pipeline invoked | firm, config path, resolved config | 7y |
| `graph_constructed` | After ingestion | node/edge counts by type, per-node page + chunk_id + confidence | 7y |
| `graph_review_gate` | After ingestion | threshold, criterion, flagged nodes, outcome (AUTO_PASS / HELD_FOR_REVIEW / APPROVED_BY_HUMAN) | 7y |
| `figures_computed` | After computation | every figure: value, status, limit, utilization, graph_path, citation | 10y |
| `reconciliation` | After reconcile | per-figure computed vs expected, delta, pass/fail, answer-key source | 10y |
| `traceability_check` | After trace | per-figure has_graph_path / has_citation / source / pass | 10y |
| `narrative_firewall` | After narrative | mode (deterministic/llm), firewall pass + violations, narrative text | 10y |
| `report_exported` | After write | output file paths | 10y |

Immutability: `audit_log` has `BEFORE UPDATE` and `BEFORE DELETE` triggers that
`RAISE(ABORT, ...)`. There is no UPDATE/DELETE code path anywhere in the system.
`AuditLog.verify_chain()` recomputes the hash chain to detect any out-of-band
tampering. Both properties are demonstrated in `verify.py`.
