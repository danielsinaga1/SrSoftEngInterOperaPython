# 03 — RFC: An Auditable Fund-Compliance Reporting System

**Status:** Implemented · **Audience:** Risk, Compliance, Engineering reviewers

This memo explains *why* the system is built the way it is. Each design choice is
derived from a hard constraint; the four load-bearing mechanisms are spelled out.

---

## 1. Problem

Produce a regulatory compliance report for the Meridian Fixed Income Fund from
two source documents (guidelines PDF, holdings CSV) such that an auditor can
trust every number. "Trust" decomposes into five non-negotiable constraints:

1. **Reproducible** — run twice, identical figures.
2. **Traceable** — every figure → graph path → source passage.
3. **No LLM-produced numbers** — verifiable, not asserted.
4. **Reconciles** to the firm's answer key.
5. **Reconfigurable** to a second firm (different conventions) without engine edits.

The interesting tension: an LLM is useful for reading messy documents and writing
prose, but an LLM is the *least* auditable component imaginable. The architecture
exists to get the LLM's usefulness while structurally denying it any influence
over a reported figure.

## 2. Key decision: isolate number production

We split the system so that **all arithmetic lives in one module
(`engine/compute.py`) that imports no model client.** Everything else feeds it or
checks it. This single decision is what makes constraints 1 and 3 achievable
rather than aspirational, and it shapes everything below.

Rejected alternative: "ask the LLM to compute and cite, then validate." This puts
the number's origin inside the model and reduces the auditor to trusting a
post-hoc check. We preferred to make the model incapable of being the source.

## 3. The four load-bearing mechanisms

### 3.1 Structural no-LLM-numbers guarantee (constraint 3)

Two facts, both machine-checkable:

* **Production:** `compute.py` has no import of `anthropic`/`openai`/`requests`.
  Numbers are produced by `Decimal` arithmetic over graph nodes. `verify.py`
  asserts the absence of any model import.
* **Commentary:** the LLM may write prose in `narrative.py`, but its output is
  passed through a **firewall** that extracts every numeric token and rejects the
  text if any number is not already present in the computed figures. A fabricated
  "VaR 2.7%" is caught and the narrative is rejected.

So the LLM cannot introduce a number two ways at once: it isn't in the
computation path, and anything numeric it says is filtered against ground truth.

### 3.2 Figure-through-graph tracing (constraint 2)

A common failure is to build a knowledge graph for show while computing numbers
off to the side. We avoid that by making the **limit a property of the node the
traversal ends on**. To compute an allocation, the code walks
`(Position)-[:IN_ASSET_CLASS]->(AssetClass)` and reads the limit from the
`AssetClass` node; it physically cannot get the value without walking to its
governing limit and that node's provenance. Every figure therefore emits:

* a `graph_path` — the Cypher-like traversal actually taken, and
* a `citation` — `{source_doc, page, chunk_id, passage_summary}` taken from the
  provenance of the limit node on that path.

Provenance is attached to **every** node and edge at ingest time, and chunk_ids
are derived from the live PDF text (not invented), so the chain figure → path →
page/chunk is real. A figure whose limit has no resolvable provenance is returned
with `status="ERROR"` instead of being emitted — demonstrated in `verify.py`.

### 3.3 Firm method as data, not code (constraint 5)

The three ways Firm B differs from Firm A are exactly the three things that vary
between real fund administrators: *what counts* toward an aggregate, *at what
level* concentration is measured, and *how* a number is presented. We expressed
each as a config key, not a branch:

| Convention | Config key | Firm A | Firm B |
|---|---|---|---|
| Fallen angels in non-IG | `non_ig.include_fallen_angels` | false | true |
| GRE measured at parent | `gre_concentration.aggregation` | `issuer` | `parent` |
| Utilization units | `utilization.format` | `percent` | `bps_truncated` |

The engine reads these flags; it never branches on a firm name. Switching firms
is `--config config/firm_B.yaml`. Adding Firm C is a new YAML file. This keeps
the auditable computation logic identical across firms — only the declared
policy changes — which is itself an audit property.

Rejected alternative: subclass-per-firm. That spreads firm logic through the
codebase and makes "did the engine change between firms?" impossible to answer at
a glance. Config makes the answer trivially "no".

### 3.4 Answer-key reconciliation (constraint 4)

`reconcile.py` compares each computed figure to the answer key by numeric delta
and status. Tolerance is stated and justified: percentages to 0.1pp (the key's
display precision), duration to 0.01 yr, DV01 exact. Because the computation is
deterministic and the dataset's NAV is exactly SGD 100,000,000, every observed
delta is 0.000; the tolerance only absorbs display rounding. Firm A reconciles
against the provided xlsx; Firm B against the figures stated in `firm_B_brief.md`
(no xlsx was provided), with the two overridden figures encoded and sourced.

## 4. Reproducibility, concretely (constraint 1)

* `Decimal` arithmetic with fixed rounding modes (`ROUND_HALF_UP`; `ROUND_DOWN`
  for truncated bps) — no float nondeterminism.
* All graph traversals iterate in sorted order, so emitted paths are stable.
* `provenance.ingested_at` is frozen; wall-clock time appears only in the audit
  log, which records *when a run happened* and does not enter any figure.

`verify.py` runs the computation twice and asserts byte-identical output.

## 5. Audit & immutability

Every pipeline step appends an event to a SQLite log that is append-only via
`BEFORE UPDATE`/`BEFORE DELETE` triggers, with a SHA-256 hash chain so any
out-of-band edit is detectable. This satisfies the guidelines' §5.1 requirement
for write-once, append-only audit records with source-to-output traceability.

## 6. What we would add next

Replay viewer over the audit log; a small config DSL with validation; and
retrieval-grounded narrative (cite the actual passage in prose). None of these
change the trust model — the firewall and the compute/ingest split already bound
what the LLM can affect.

## 7. How to review this in five minutes

```bash
pip install -r requirements.txt
python verify.py                       # 9/9 checks: all five constraints + failure modes
python run.py --config config/firm_A.yaml   # Firm A: reconciles, gate flags the 0.74 node
python run.py --config config/firm_B.yaml   # Firm B: same engine, breaches appear
```

Then open `out/report_firm_a.xlsx` and read any row's Source column: it shows the
graph path and the page/chunk the limit came from.
