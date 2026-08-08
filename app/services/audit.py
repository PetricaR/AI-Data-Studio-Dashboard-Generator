"""Persistence/Audit (working-plan.md section 19: persist_dashboard_run).

Default implementation appends one JSON line per run to a local file so the
MVP runs without provisioning Firestore/BigQuery first. Swap in a Firestore-
or BigQuery-backed AuditStore later by implementing the same interface —
services/compiler.py depends only on this Protocol, not on a concrete store.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol


class AuditStore(Protocol):
    def persist_dashboard_run(self, run_metadata: dict[str, Any]) -> None: ...


class LocalJsonlAuditStore:
    def __init__(self, path: str):
        self._path = Path(path)

    def persist_dashboard_run(self, run_metadata: dict[str, Any]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        record = {"timestamp": datetime.now(timezone.utc).isoformat(), **run_metadata}
        with self._path.open("a") as f:
            f.write(json.dumps(record, default=str) + "\n")
