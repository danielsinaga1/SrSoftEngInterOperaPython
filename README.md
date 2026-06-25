# InterOpera — Auditable Fund-Compliance Reporting

Produces an audit-defensible regulatory compliance report for the Meridian Fixed
Income Fund from a guidelines PDF and a holdings CSV. Every figure is computed
deterministically, traced through a knowledge graph to its source passage, and
reconciled against the firm's answer key. The same engine serves a second firm
with different conventions through configuration alone.

## Quick start

```bash
pip install -r requirements.txt

python verify.py                            # proves all 5 constraints (9/9 checks)
python run.py --config config/firm_A.yaml   # generate Firm A report
python run.py --config config/firm_B.yaml   # generate Firm B report (config only)
```

Or with Docker:

```bash
docker compose up        # runs verify.py, then Firm A, then Firm B
```

Outputs land in `out/`: `report_<firm>.xlsx`, `figures_<firm>.json`,
`reconciliation_<firm>.json`, and the append-only `audit.db`.

## What it guarantees (and how to see it)

| Constraint | Mechanism | See it |
|---|---|---|
| **Reproducible** | Decimal math, sorted traversals, frozen ingest time | `verify.py` runs twice, byte-identical |
| **Traceable** | limit is a property of the node the traversal ends on; every node/edge has provenance | any figure's `graph_path` + `citation`; Source column in the xlsx |
| **No LLM numbers** | `compute.py` imports no model client; narrative firewalled against computed figures | `verify.py` rejects a fabricated "VaR 2.7%" |
| **Reconciles (Firm A)** | per-figure delta + status vs `firm_A_answer_key.xlsx` | run prints `ALL PASS` |
| **Reconfigures (Firm B)** | three house conventions are config keys, not code | `--config config/firm_B.yaml`, no engine edit |

## Repository map

```
run.py                  single entrypoint (ingest → gate → compute → reconcile → firewall → report)
verify.py               one-shot evidence script for all five constraints + failure modes
config/
  firm_A.yaml           default conventions
  firm_B.yaml           three differing conventions (fallen angels, GRE-at-parent, bps utilization)
engine/
  graph.py              property graph; provenance on every node and edge; deterministic traversals
  ingest.py             PDF + CSV → graph (no LLM); curated limits with real page/chunk provenance
  config.py             firm method loaded as data
  compute.py            THE ONLY place numbers are produced; traverses the graph; LLM-free
  reconcile.py          reconciliation + traceability + no-LLM-numbers firewall
  narrative.py          optional LLM prose; deterministic fallback; output is firewalled
  report.py             populate report_template.xlsx (Source column = path + citation)
  audit.py              append-only SQLite log (UPDATE/DELETE triggers + SHA-256 hash chain)
docs/
  01_flow_and_audit_events.md   AS-IS/TO-BE flow, review gate, audit catalogue
  02_architecture.md            module map, schema, data shapes
  03_rfc.md                     why the architecture follows from the constraints
sample_docs/            the provided inputs
```

## The dataset in one line

NAV is exactly **SGD 100,000,000**, so each SGD-million of market value is 1% of
NAV. Two breaches surface for Firm A (Cash below its 5% floor; the largest
corporate issuer exactly at its 8% cap), and two more appear for Firm B once its
conventions apply (non-IG 21% and grouped GRE 13%).

## Notes for reviewers

* The graph review gate intentionally flags the GRE rule (ingested at confidence
  0.74) so the human-sign-off path is exercised; re-run with `--approve-graph` to
  record approval.
* The LLM narrative is optional. Without `ANTHROPIC_API_KEY` the system uses a
  deterministic, firewall-clean commentary, so nothing about the numeric output
  depends on a network call.
* Requires Python 3.10+.
