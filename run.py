#!/usr/bin/env python3
"""
run.py — single entrypoint for the InterOpera compliance reporting system.

    python run.py --config config/firm_A.yaml
    python run.py --config config/firm_B.yaml
    python run.py --config config/firm_A.yaml --narrative   # optional LLM prose

Pipeline:
  ingest -> [human review gate] -> compute -> reconcile -> traceability
         -> narrative + firewall -> write report.xlsx -> audit every step.

Switching Firm A <-> Firm B is ONLY a different --config file. No engine edit.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from engine.config import FirmConfig
from engine.ingest import ingest
from engine.compute import compute_all, nav
from engine.audit import AuditLog
from engine.narrative import deterministic_narrative, llm_narrative
from engine.reconcile import (load_answer_key, firm_b_expected, reconcile,
                              traceability, firewall)
from engine.report import write_report

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "sample_docs"


def _slug(firm: str) -> str:
    return firm.lower().replace(" ", "_")


def print_table(figures: list[dict]) -> None:
    cols = [("figure", 34), ("value", 16), ("limit", 14),
            ("utilization", 12), ("status", 10)]
    header = "  ".join(name.upper().ljust(w) for name, w in cols)
    print(header)
    print("-" * len(header))
    for f in figures:
        print("  ".join(str(f.get(c, "")).ljust(w) for c, w in cols))


def main() -> int:
    ap = argparse.ArgumentParser(description="InterOpera compliance report")
    ap.add_argument("--config", default=str(ROOT / "config" / "firm_A.yaml"))
    ap.add_argument("--out", default=str(ROOT / "out"))
    ap.add_argument("--narrative", action="store_true",
                    help="use the LLM narrative layer (needs ANTHROPIC_API_KEY)")
    ap.add_argument("--approve-graph", action="store_true",
                    help="simulate human sign-off on low-confidence graph nodes")
    args = ap.parse_args()

    cfg = FirmConfig.load(args.config)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    run_id = f"{_slug(cfg.firm)}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:6]}"
    audit = AuditLog(out_dir / "audit.db", run_id)
    audit.record("run_started", {"firm": cfg.firm, "config": args.config,
                                 "config_resolved": cfg.raw})

    print(f"\n=== InterOpera compliance run — {cfg.firm} (run {run_id}) ===\n")

    # 1) INGEST -> graph -----------------------------------------------------
    graph, ingest_events = ingest(DOCS)
    audit.record("graph_constructed", {"summary": graph.summary(),
                                       "events": ingest_events})
    print(f"Graph: {graph.summary()['node_count']} nodes, "
          f"{graph.summary()['edge_count']} edges. NAV = SGD {int(nav(graph)):,}\n")

    # 2) HUMAN REVIEW GATE ---------------------------------------------------
    # Criterion: extraction_confidence >= threshold -> auto-pass;
    #            below threshold -> human review required.
    flagged = graph.low_confidence_nodes(cfg.review_confidence_threshold)
    gate = {"threshold": cfg.review_confidence_threshold,
            "criterion": "auto-pass if extraction_confidence >= threshold",
            "flagged": [{"id": n.id, "confidence": n.prov.extraction_confidence}
                        for n in flagged]}
    if not flagged:
        gate["outcome"] = "AUTO_PASS"
    elif args.approve_graph:
        gate["outcome"] = "APPROVED_BY_HUMAN"
    else:
        gate["outcome"] = "HELD_FOR_REVIEW"
    audit.record("graph_review_gate", gate, trigger="post-ingestion")
    if flagged:
        print("Graph review gate — nodes below confidence threshold "
              f"{cfg.review_confidence_threshold}:")
        for n in flagged:
            print(f"  ! {n.id} (confidence {n.prov.extraction_confidence}) "
                  f"-> {n.prov.source_doc} p{n.prov.page} {n.prov.chunk_id}")
        print(f"  Gate outcome: {gate['outcome']}"
              + ("  (re-run with --approve-graph to sign off)\n"
                 if gate["outcome"] == "HELD_FOR_REVIEW" else "\n"))

    # 3) COMPUTE -------------------------------------------------------------
    figures = compute_all(graph, cfg)
    audit.record("figures_computed",
                 {"figures": [{k: v for k, v in f.items() if k != "raw_value"}
                              for f in figures]})
    print_table(figures)
    print()

    errors = [f for f in figures if f["status"] == "ERROR"]
    if errors:
        print(f"WARNING: {len(errors)} figure(s) could not be traced and were "
              f"returned as ERROR: {[e['figure'] for e in errors]}\n")

    # 4) RECONCILE vs answer key --------------------------------------------
    firm_a_key = load_answer_key(DOCS / "firm_A_answer_key.xlsx")
    expected = firm_a_key if _slug(cfg.firm) == "firm_a" else firm_b_expected(firm_a_key)
    rec = reconcile(figures, expected)
    audit.record("reconciliation", {"firm": cfg.firm, "result": rec,
                 "answer_key": "firm_A_answer_key.xlsx" if _slug(cfg.firm) == "firm_a"
                 else "firm_B_brief.md (derived)"})
    print(f"Reconciliation vs {cfg.firm} answer key: "
          f"{'ALL PASS' if rec['all_pass'] else 'FAILURES PRESENT'}")
    for row in rec["rows"]:
        flag = "ok " if row["pass"] else "XX "
        print(f"  [{flag}] {row['metric']:<36} computed={row.get('computed_value')} "
              f"expected={row.get('expected_value')} delta={row.get('delta')} "
              f"status={row.get('computed_status')}")
    print()

    # 5) TRACEABILITY --------------------------------------------------------
    trace = traceability(figures, graph)
    audit.record("traceability_check", trace)
    print(f"Traceability (figure -> graph_path -> source): "
          f"{'ALL PASS' if trace['all_pass'] else 'FAILURES PRESENT'}")
    print()

    # 6) NARRATIVE + FIREWALL ------------------------------------------------
    if args.narrative:
        narrative = llm_narrative(figures, cfg.firm)
        mode = "llm"
    else:
        narrative = deterministic_narrative(figures, cfg.firm)
        mode = "deterministic"
    nav_str = f"{int(nav(graph)):,}"
    fw = firewall(narrative, figures, extra_allowed=[nav_str, str(len(figures))])
    audit.record("narrative_firewall", {"mode": mode, "firewall": fw,
                                        "narrative": narrative})
    print(f"Narrative layer ({mode}) firewall: "
          f"{'PASS — no ungrounded numbers' if fw['pass'] else 'FAIL'}")
    if not fw["pass"]:
        print(f"  Numbers in narrative not present in computed output: {fw['violations']}")
        print("  -> narrative REJECTED (constraint 3).")
    print()

    # 7) WRITE REPORT --------------------------------------------------------
    report_path = write_report(figures, DOCS / "report_template.xlsx",
                               out_dir / f"report_{_slug(cfg.firm)}.xlsx")
    figures_path = out_dir / f"figures_{_slug(cfg.firm)}.json"
    figures_path.write_text(json.dumps(
        [{k: v for k, v in f.items() if k != "raw_value"} for f in figures],
        indent=2), encoding="utf-8")
    recon_path = out_dir / f"reconciliation_{_slug(cfg.firm)}.json"
    recon_path.write_text(json.dumps(
        {"reconciliation": rec, "traceability": trace, "firewall": fw},
        indent=2), encoding="utf-8")
    audit.record("report_exported", {"report": str(report_path),
                 "figures": str(figures_path)})

    # 8) AUDIT INTEGRITY -----------------------------------------------------
    chain_ok = audit.verify_chain()
    print(f"Audit log: {len(audit.dump())} events, append-only hash chain "
          f"{'intact' if chain_ok else 'BROKEN'} ({out_dir / 'audit.db'})")
    print(f"Outputs written to {out_dir}/\n")
    audit.close()

    overall_ok = rec["all_pass"] and trace["all_pass"] and fw["pass"] and not errors
    return 0 if overall_ok else 1


if __name__ == "__main__":
    sys.exit(main())
