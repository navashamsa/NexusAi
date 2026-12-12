import json
import sqlite3
from pathlib import Path
from threading import RLock
from typing import Any
from uuid import uuid4

from backend.config.settings import settings
from backend.models.incident import Incident


class SQLiteStore:
    def __init__(self, database_path: str | None = None):
        self.database_path = database_path or settings.database_path
        self._lock = RLock()
        if self.database_path != ":memory:":
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self):
        with self._lock, self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS incidents (
                    incident_id TEXT PRIMARY KEY,
                    service_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_events (
                    event_id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    details_json TEXT NOT NULL,
                    occurred_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS approvals (
                    approval_id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );
                """
            )

    def save_incident(self, incident: Incident):
        payload = incident.model_dump_json()
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO incidents (
                    incident_id, service_id, status, payload_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(incident_id) DO UPDATE SET
                    service_id=excluded.service_id,
                    status=excluded.status,
                    payload_json=excluded.payload_json,
                    created_at=excluded.created_at,
                    updated_at=excluded.updated_at
                """,
                (
                    incident.incident_id,
                    incident.service_id,
                    incident.status.value,
                    payload,
                    incident.created_at.isoformat(),
                    incident.updated_at.isoformat(),
                ),
            )

    def load_incidents(self):
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT payload_json FROM incidents ORDER BY created_at"
            ).fetchall()
        return [Incident.model_validate_json(row["payload_json"]) for row in rows]

    def record_audit(
        self,
        incident_id: str,
        action: str,
        actor: str,
        details: dict[str, Any],
        occurred_at: str,
    ):
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO audit_events (
                    event_id, incident_id, action, actor,
                    details_json, occurred_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    f"AUD-{uuid4().hex.upper()}",
                    incident_id,
                    action,
                    actor,
                    json.dumps(details),
                    occurred_at,
                ),
            )

    def get_audit_events(self, incident_id: str):
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                """
                SELECT event_id, incident_id, action, actor,
                       details_json, occurred_at
                FROM audit_events
                WHERE incident_id = ?
                ORDER BY occurred_at, event_id
                """,
                (incident_id,),
            ).fetchall()
        return [
            {
                "event_id": row["event_id"],
                "incident_id": row["incident_id"],
                "action": row["action"],
                "actor": row["actor"],
                "details": json.loads(row["details_json"]),
                "occurred_at": row["occurred_at"],
            }
            for row in rows
        ]

    def save_approval(self, approval):
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO approvals (approval_id, incident_id, payload_json)
                VALUES (?, ?, ?)
                ON CONFLICT(approval_id) DO UPDATE SET
                    incident_id=excluded.incident_id,
                    payload_json=excluded.payload_json
                """,
                (
                    approval.approval_id,
                    approval.incident_id,
                    approval.model_dump_json(),
                ),
            )

    def load_approvals(self):
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT payload_json FROM approvals"
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    def clear(self):
        with self._lock, self._connect() as connection:
            connection.execute("DELETE FROM incidents")
            connection.execute("DELETE FROM audit_events")
            connection.execute("DELETE FROM approvals")

    def check_health(self) -> bool:
        with self._lock, self._connect() as connection:
            connection.execute("SELECT 1").fetchone()
        return True


database_store = SQLiteStore()
