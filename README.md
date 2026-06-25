# InterOpera — Auditable Fund-Compliance Reporting

Produces an audit-defensible regulatory compliance report for the **Meridian Fixed Income Fund** from a guidelines PDF and a holdings CSV. Every figure is computed deterministically, traced through a knowledge graph to its source passage, reconciled against the firm's answer key, and served to a React dashboard via a FastAPI REST layer.

---

## Table of Contents

1. [Quick Start](#1-quick-start)
2. [Running the Full Stack (API + Frontend)](#2-running-the-full-stack-api--frontend)
3. [Running the CLI Engine Only](#3-running-the-cli-engine-only)
4. [Running with Docker](#4-running-with-docker)
5. [How the Problem Is Solved](#5-how-the-problem-is-solved)
6. [Five Core Constraints & Evidence](#6-five-core-constraints--evidence)
7. [Repository Map](#7-repository-map)
8. [Dataset Overview](#8-dataset-overview)

---

## 1. Quick Start

**Prerequisites:** Python 3.10+, Node.js 18+

```bash
# 1. Install Python dependencies
pip install -r requirements.txt

# 2. Prove all 5 constraints pass
python verify.py
```

Open **two separate terminals**, both from the project root (`interopera-compliance/`):

**Terminal 1 — API Server**
```bash
uvicorn api:app --reload --port 8001
```

**Terminal 2 — Frontend**
```bash
cd frontend
npm install        # first time only
npm run dev
```

Then open **http://localhost:5173** in your browser.

> **Port note:** The Vite dev server (`frontend/vite.config.ts`) is configured to proxy
> `/api/*` requests to `http://localhost:8001`. Both terminals must be running at the same
> time for the dashboard to load data.

---

## 2. Running the Full Stack (API + Frontend)

### Backend API Server

The API server runs the compliance engine and exposes results over HTTP.

```bash
# From the project root (interopera-compliance/)
uvicorn api:app --reload --port 8001
```

Available endpoints (all return JSON):

| Endpoint | Description |
|---|---|
| `GET /api/figures/{firm}` | 13 computed compliance figures (Firm A or B) |
| `GET /api/reconciliation/{firm}` | Reconciliation rows, traceability, firewall result |
| `GET /api/audit/{firm}` | Append-only audit log events with SHA-256 hashes |
| `GET /api/holdings` | Portfolio holdings parsed from `sample_holdings.csv` |
| `GET /api/config/{firm}` | Firm configuration loaded from YAML |

The engine runs lazily on the first request per firm and caches the result in memory. Subsequent requests for the same firm are instant.

Interactive API docs: [http://localhost:8001/docs](http://localhost:8001/docs)

### Frontend Dev Server

```bash
# From the project root
cd frontend

# Install dependencies (first time only)
npm install

# Start the dev server
npm run dev
```

The dev server starts at **http://localhost:5173**.

Vite proxies all `/api/*` requests to `http://localhost:8001` (configured in
`frontend/vite.config.ts`), so no CORS setup is needed. The API server on port 8001
must be running first.

**Troubleshooting — port already in use:**
```powershell
# Find which process occupies port 8001
netstat -ano | findstr ":8001"

# Kill it (replace <PID> with the number from the output above)
taskkill /PID <PID> /F

# Then restart
uvicorn api:app --reload --port 8001
```

### Environment Variables (optional)

| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | *(unset)* | Enables LLM narrative layer (falls back to deterministic if unset) |
| `VITE_API_URL` | `""` (uses Vite proxy) | Override in production, e.g. `http://api:8001` |

---

## 3. Running the CLI Engine Only

The engine can also be run as a standalone command-line pipeline without the API or frontend:

```bash
# Generate Firm A report
python run.py --config config/firm_A.yaml

# Generate Firm B report (config switch only, no engine change)
python run.py --config config/firm_B.yaml

# With human sign-off on low-confidence graph nodes
python run.py --config config/firm_A.yaml --approve-graph

# With optional LLM narrative (requires ANTHROPIC_API_KEY)
python run.py --config config/firm_A.yaml --narrative
```

Outputs are written to `out/`:

| File | Contents |
|---|---|
| `report_<firm>.xlsx` | Formatted compliance report (Source column = graph path + citation) |
| `figures_<firm>.json` | All 13 computed figures with traceability |
| `reconciliation_<firm>.json` | Per-figure delta vs answer key + firewall result |
| `audit_<firm>.db` | Append-only SQLite log with SHA-256 hash chain |

---

## 4. Running with Docker

```bash
# Build and run both API and frontend
docker compose up

# API available at http://localhost:8001
# Frontend available at http://localhost:5173
```

The `docker-compose.yml` defines two services:
- **`api`** — Python 3.11 image running `uvicorn api:app --port 8001`
- **`frontend`** — Node 20 image running `npm run dev` (sets `VITE_API_URL=http://api:8001`)

---

## 5. How the Problem Is Solved

### Overall Architecture

```
PDF + CSV
    │
    ▼
engine/ingest.py  ──►  Knowledge Graph (property graph, all provenance attached)
                                │
                                ▼
engine/compute.py ──►  13 Figures  (Decimal arithmetic, graph traversal, no LLM)
                                │
                        ┌───────┼───────────┐
                        ▼       ▼           ▼
                   reconcile  traceability  firewall
                   (vs key)   (path+cite)   (no new numbers)
                                │
                                ▼
                           api.py  (FastAPI, CORS, lazy cache)
                                │
                                ▼
                     frontend/  (React + Vite, Tailwind)
                     ├── Compliance Dashboard
                     ├── Portfolio Holdings
                     ├── Firm A vs B comparison
                     ├── Reconciliation view
                     └── Audit Log
```

### Step-by-Step Pipeline

**1. Ingestion (`engine/ingest.py`)**

The holdings CSV and guidelines PDF are read into a single in-memory property graph. Every node and every edge carries a `Provenance` record: which document, which page, which chunk, when ingested, and an `extraction_confidence` score. The ingest timestamp is frozen so output is byte-identical across re-runs.

**2. Human Review Gate (`run.py`)**

Nodes with `extraction_confidence < threshold` (default 0.80) are flagged. The GRE rule is deliberately ingested at 0.74 to exercise this path. The gate records its outcome (`AUTO_PASS` / `HELD_FOR_REVIEW` / `APPROVED_BY_HUMAN`) in the audit log before computation proceeds.

**3. Computation (`engine/compute.py`)**

This is the *only* place numbers are produced. Each figure:
- Traverses the graph to collect position values and the governing limit node
- Uses `decimal.Decimal` with explicit rounding modes for deterministic arithmetic
- Emits a `graph_path` string (Cypher-like) that ends at the limit node
- Emits a `citation` dict pointing back to the PDF page and chunk

No CSV or PDF is re-read here. All data flows through the graph.

**4. Reconciliation (`engine/reconcile.py`)**

Three independent verification passes:
- **reconcile()** — compares each computed value and status against the answer key (XLSX for Firm A, derived from the brief for Firm B), with a per-metric tolerance
- **traceability()** — confirms every figure has both a `graph_path` and a source `citation`
- **firewall()** — scans the narrative for any number that does not appear in the computed output; any violation rejects the narrative

**5. Narrative (`engine/narrative.py`)**

Two modes: a template-based deterministic commentary (default, always firewall-clean) or an optional LLM commentary that is passed through the firewall before being accepted.

**6. Audit Log (`engine/audit.py`)**

Every pipeline step writes a record to an append-only SQLite table. `BEFORE UPDATE` and `BEFORE DELETE` triggers raise an exception if anyone tries to alter history. A SHA-256 hash chain links every row to the previous row's hash — any retroactive edit breaks the chain, which `verify_chain()` detects.

**7. API Layer (`api.py`)**

A FastAPI server exposes the engine results as typed JSON. Data is transformed from snake_case (Python) to camelCase (TypeScript). The engine result per firm is cached in memory after the first request.

**8. Frontend (`frontend/`)**

A React + TypeScript + Tailwind app fetches all data on mount (9 parallel requests for both firms' figures, reconciliation, audit, config, and holdings). Each tab is fully driven by real backend data — no hardcoded values remain.

### Firm A vs Firm B — Config-Only Switch

The same engine processes both firms. Three conventions differ, expressed as YAML keys:

| Key | Firm A | Firm B | Effect |
|---|---|---|---|
| `non_ig.include_fallen_angels` | `false` | `true` | COR-05 (BB-rated fallen angel) joins the non-IG bucket → 15% → 21%, **BREACH** |
| `gre_concentration.aggregation` | `issuer` | `parent` | Redhill Power + Transport roll up under Redhill Holdings → 13% > 12% cap, **BREACH** |
| `utilization.format` | `percent` | `bps_truncated` | Display only; 58.3% → 5833 bps, same math |

No engine code changes between firms — only `--config config/firm_B.yaml`.

---

## 6. Five Core Constraints & Evidence

| Constraint | Mechanism | How to verify |
|---|---|---|
| **Reproducible** | `Decimal` arithmetic, sorted graph traversals, frozen `INGEST_TS` | `python verify.py` runs twice and confirms byte-identical output |
| **Traceable** | Every figure carries `graph_path` (node chain) + `citation` (doc, page, chunk) | Click any metric card in the dashboard → Traceability Panel; `Source` column in XLSX |
| **No LLM numbers** | `compute.py` imports no model client; firewall rejects ungrounded numbers | `python verify.py` injects a fabricated "VaR 2.7%" and confirms rejection |
| **Reconciles (Firm A)** | Per-figure delta + status checked against `firm_A_answer_key.xlsx` | Run prints `ALL PASS`; Reconciliation tab shows 13/13 rows pass |
| **Reconfigures (Firm B)** | Three house conventions are config keys, not code branches | `--config config/firm_B.yaml` produces different results with zero engine edits |

Run `python verify.py` to get a one-shot 9/9 evidence report in the terminal.

---

## 7. Repository Map

```
api.py                  FastAPI REST server — exposes engine to the frontend
run.py                  CLI entrypoint (ingest → gate → compute → reconcile → firewall → report)
verify.py               One-shot evidence script: all 5 constraints, 9 checks
requirements.txt        Python deps (fastapi, uvicorn, pdfplumber, openpyxl, PyYAML, anthropic)

config/
  firm_A.yaml           Default conventions (percent util, per-issuer GRE, FA excluded)
  firm_B.yaml           Three differing conventions (bps util, parent GRE, FA included)

engine/
  graph.py              Dependency-free property graph; Provenance on every node/edge
  ingest.py             PDF + CSV → graph; curated limits with real page/chunk provenance
  config.py             FirmConfig dataclass; loaded from YAML
  compute.py            THE ONLY place numbers are produced; graph traversal; LLM-free
  reconcile.py          reconcile() + traceability() + firewall()
  narrative.py          Deterministic commentary + optional LLM prose (firewalled)
  report.py             Writes report_template.xlsx; Source column = path + citation
  audit.py              Append-only SQLite; UPDATE/DELETE triggers; SHA-256 hash chain

frontend/
  src/
    api/client.ts       Typed fetch functions for all API endpoints
    types/index.ts      TypeScript interfaces (Figure, Holding, AuditEvent, …)
    App.tsx             Root component; fetches all data on mount; loading/error states
    components/
      ComplianceDashboard.tsx   13 metric cards + traceability panel (live backend data)
      HoldingsTable.tsx         Portfolio positions table (from CSV via API)
      FirmComparison.tsx        Side-by-side A vs B; changes detected dynamically
      ReconciliationView.tsx    Reconciliation + traceability + firewall (live backend data)
      AuditLogView.tsx          Hash-chained audit timeline (from SQLite via API)
  vite.config.ts        Proxies /api/* to http://localhost:8000 in dev

sample_docs/
  sample_fund_guidelines.pdf    Source of all limit rules (ingested by ingest.py)
  sample_holdings.csv           13 fund positions
  firm_A_answer_key.xlsx        Expected figures for Firm A reconciliation
  firm_B_brief.md               Firm B convention overrides
  report_template.xlsx          Output template

docs/
  01_flow_and_audit_events.md   AS-IS/TO-BE flow, review gate, audit event catalogue
  02_architecture.md            Module map, graph schema, data shapes
  03_rfc.md                     Why the architecture follows from the constraints
```

---

## 8. Dataset Overview

NAV is exactly **SGD 100,000,000**, so each SGD-million equals 1% of NAV.

| Position | Asset Class | MV (SGD M) | NAV % | Notes |
|---|---|---|---|---|
| SGS-01, SGS-02 | Singapore Govt Securities | 35 | 35% | — |
| MAS-01 | MAS Bills | 8 | 8% | — |
| COR-01 | IG Corporate | 8 | 8% | **AT LIMIT** — single-issuer cap |
| COR-02 | IG Corporate | 6 | 6% | — |
| COR-03, COR-04 | IG Corporate (GRE) | 13 | 13% | Redhill Holdings group — **BREACH** under Firm B parent rollup |
| COR-05 | IG Corporate | 6 | 6% | Fallen angel (BBB-→BB) — **contributes to non-IG BREACH** under Firm B |
| HY-01, HY-02 | High Yield | 9 | 9% | — |
| FX-01 | Foreign Currency | 5 | 5% | — |
| SC-01 | Structured Credit | 6 | 6% | — |
| CASH-01 | Cash & Equivalents | 4 | 4% | Below 5% floor → **BREACH** |

**Firm A breaches:** Cash below 5% floor · Changi Logistics at single-issuer 8% cap  
**Firm B additional breaches:** Aggregate non-IG at 21% (> 20% cap) · GRE group at 13% (> 12% cap)

---

## Notes for Reviewers

- The graph review gate intentionally flags the GRE rule (confidence 0.74 < threshold 0.80) to exercise the human sign-off path. Re-run with `--approve-graph` to record approval in the audit log.
- The LLM narrative is fully optional. Without `ANTHROPIC_API_KEY` the system uses a deterministic, firewall-clean commentary; no part of the numeric output depends on a network call.
- Requires **Python 3.10+** and **Node.js 18+**.
- The frontend is a pure read-only dashboard; it never writes back to the engine or modifies any output files.
