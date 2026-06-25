"""
engine/audit.py
Persistent, append-only audit log (the record an examiner replays).

Immutability is enforced two ways, both demonstrable:
  1. SQLite BEFORE UPDATE / BEFORE DELETE triggers that RAISE(ABORT,...). There
     is no code path in this system that issues UPDATE or DELETE.
  2. A hash chain: each row stores prev_hash and row_hash = sha256(prev_hash +
     payload). Any retroactive edit breaks the chain and is detectable by
     verify_chain().

Note: audit rows carry a real wall-clock timestamp (they record *when a run
happened*). This does NOT affect figure reproducibility — figures are computed
by engine/compute.py with no timestamps in them.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_log (
    seq        INTEGER PRIMARY KEY AUTOINCREMENT,
    ts         TEXT    NOT NULL,
    run_id     TEXT    NOT NULL,
    event      TEXT    NOT NULL,
    trigger    TEXT,
    data_json  TEXT    NOT NULL,
    prev_hash  TEXT    NOT NULL,
    row_hash   TEXT    NOT NULL
);

CREATE TRIGGER IF NOT EXISTS audit_no_update
BEFORE UPDATE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only: UPDATE is forbidden');
END;

CREATE TRIGGER IF NOT EXISTS audit_no_delete
BEFORE DELETE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only: DELETE is forbidden');
END;
"""

GENESIS = "0" * 64


class AuditLog:
    def __init__(self, db_path: str | Path, run_id: str) -> None:
        self.db_path = str(db_path)
        self.run_id = run_id
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.executescript(_SCHEMA)
        self.conn.commit()

    def _last_hash(self) -> str:
        cur = self.conn.execute("SELECT row_hash FROM audit_log ORDER BY seq DESC LIMIT 1")
        row = cur.fetchone()
        return row[0] if row else GENESIS

    def record(self, event: str, data: dict, trigger: str | None = None) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        data_json = json.dumps(data, sort_keys=True, separators=(",", ":"))
        prev = self._last_hash()
        payload = f"{prev}|{ts}|{self.run_id}|{event}|{trigger or ''}|{data_json}"
        row_hash = hashlib.sha256(payload.encode()).hexdigest()
        self.conn.execute(
            "INSERT INTO audit_log (ts,run_id,event,trigger,data_json,prev_hash,row_hash)"
            " VALUES (?,?,?,?,?,?,?)",
            (ts, self.run_id, event, trigger, data_json, prev, row_hash),
        )
        self.conn.commit()
        return row_hash

    def verify_chain(self) -> bool:
        """Recompute the chain; return True iff intact."""
        prev = GENESIS
        for seq, ts, run_id, event, trigger, data_json, prev_hash, row_hash in \
                self.conn.execute(
                    "SELECT seq,ts,run_id,event,trigger,data_json,prev_hash,row_hash"
                    " FROM audit_log ORDER BY seq"):
            if prev_hash != prev:
                return False
            payload = f"{prev}|{ts}|{run_id}|{event}|{trigger or ''}|{data_json}"
            if hashlib.sha256(payload.encode()).hexdigest() != row_hash:
                return False
            prev = row_hash
        return True

    def dump(self) -> list[dict]:
        cols = ["seq", "ts", "run_id", "event", "trigger", "data_json", "prev_hash", "row_hash"]
        out = []
        for r in self.conn.execute(f"SELECT {','.join(cols)} FROM audit_log ORDER BY seq"):
            d = dict(zip(cols, r))
            d["data"] = json.loads(d.pop("data_json"))
            out.append(d)
        return out

    def close(self) -> None:
        self.conn.close()
