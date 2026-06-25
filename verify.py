#!/usr/bin/env python3
"""
verify.py — one command that proves every constraint holds. Exit 0 == all green.

    python verify.py

Checks:
  C1 reproducibility   : Firm A computed twice -> byte-identical figures.
  C2 traceability      : every figure resolves figure -> graph_path -> source.
  C3 no-LLM-numbers    : firewall catches a fabricated number; compute imports
                         no model client.
  C4 reconcile Firm A  : every figure matches firm_A_answer_key.xlsx.
  C5 reconfigure Firm B: same engine + firm_B.yaml reproduces Firm B's key.
  Audit immutability   : UPDATE / DELETE on audit_log are rejected.
  Failure mode         : a limit with no provenance yields status=ERROR, not a
                         silently emitted number.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import sqlite3
import sys
from pathlib import Path

from engine.config import FirmConfig
from engine.ingest import ingest
from engine.compute import compute_all, allocation, nav
from engine.reconcile import (load_answer_key, firm_b_expected, reconcile,
                              traceability, firewall)

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "sample_docs"
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


def figures_for(cfg_path: str):
    cfg = FirmConfig.load(ROOT / cfg_path)
    g, _ = ingest(DOCS)
    return g, compute_all(g, cfg), cfg


def main() -> int:
    firm_a_key = load_answer_key(DOCS / "firm_A_answer_key.xlsx")

    # C4 — Firm A reconciliation
    gA, figsA, _ = figures_for("config/firm_A.yaml")
    recA = reconcile(figsA, firm_a_key)
    check("C4 reconcile Firm A (all figures match answer key)", recA["all_pass"])

    # C5 — Firm B reconciliation, same engine, different config
    gB, figsB, _ = figures_for("config/firm_B.yaml")
    recB = reconcile(figsB, firm_b_expected(firm_a_key))
    check("C5 reconfigure Firm B (no engine edit, matches Firm B key)",
          recB["all_pass"])

    # C1 — reproducibility (byte-identical)
    def digest(figs):
        payload = json.dumps([{k: v for k, v in f.items() if k != "raw_value"}
                              for f in figs], sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()
    _, figsA2, _ = figures_for("config/firm_A.yaml")
    check("C1 reproducibility (two runs byte-identical)",
          digest(figsA) == digest(figsA2), digest(figsA)[:16] + "...")

    # C2 — traceability
    trace = traceability(figsA, gA)
    check("C2 traceability (figure -> graph_path -> source)", trace["all_pass"])

    # C3 — firewall + no model import in compute
    fw_clean = firewall("Non-IG exposure is 15.0% versus the max 20% cap.", figsA)
    fw_dirty = firewall("Our VaR was 2.7% and ES 3.9% last quarter.", figsA)
    compute_mod = importlib.import_module("engine.compute")
    src = Path(compute_mod.__file__).read_text()
    no_model = ("anthropic" not in src and "openai" not in src
                and "requests" not in src)
    check("C3 firewall passes clean narrative", fw_clean["pass"])
    check("C3 firewall rejects fabricated numbers", not fw_dirty["pass"],
          f"caught {fw_dirty['violations']}")
    check("C3 compute layer imports no model client", no_model)

    # Audit immutability
    db = ROOT / "out" / "verify_audit.db"
    db.parent.mkdir(exist_ok=True)
    if db.exists():
        db.unlink()
    from engine.audit import AuditLog
    al = AuditLog(db, "verify")
    al.record("seed", {"x": 1})
    blocked = 0
    for sql in ["UPDATE audit_log SET event='x'", "DELETE FROM audit_log"]:
        try:
            al.conn.execute(sql)
        except sqlite3.IntegrityError:
            blocked += 1
    al.close()
    check("Audit log append-only (UPDATE+DELETE blocked)", blocked == 2,
          f"{blocked}/2 blocked")

    # Failure mode — untraceable figure returns ERROR
    g3, _ = ingest(DOCS)
    g3.node("sgs").prov = None          # strip provenance -> citation unresolved
    err = allocation(g3, FirmConfig.load(ROOT / "config/firm_A.yaml"),
                     "sgs", nav(g3))
    check("Failure mode: untraceable figure -> status=ERROR (not emitted)",
          err["status"] == "ERROR", err.get("error", ""))

    print()
    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"{passed}/{total} checks passed.")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
