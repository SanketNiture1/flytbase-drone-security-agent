"""SQLite + FTS5 frame-by-frame index, entity memory, alert log, and rule store."""

from __future__ import annotations

import json
import os
import re

try:
    import sqlite3
except ImportError:  # pragma: no cover - slim runtimes lacking system libsqlite3
    import pysqlite3 as sqlite3  # type: ignore[no-redef]
from pathlib import Path
from typing import Any, Optional

from app.models import (
    Alert,
    BoundingBox,
    Detection,
    EntityMemory,
    IndexedFrame,
    RuleConfig,
    Telemetry,
)

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "drone_index.db"


class DroneDatabase:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path or os.getenv("DRONE_DB_PATH", str(DEFAULT_DB_PATH)))
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS frames (
                    frame_id TEXT PRIMARY KEY,
                    seq INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    iso_time TEXT NOT NULL,
                    zone TEXT NOT NULL,
                    description TEXT NOT NULL,
                    summary_log TEXT NOT NULL,
                    telemetry_json TEXT NOT NULL,
                    image_url TEXT NOT NULL,
                    detections_json TEXT NOT NULL,
                    bboxes_json TEXT NOT NULL,
                    tags_json TEXT NOT NULL,
                    risk_score INTEGER NOT NULL DEFAULT 0,
                    source TEXT NOT NULL DEFAULT 'simulation',
                    ingested_at TEXT NOT NULL,
                    episode_notes_json TEXT NOT NULL DEFAULT '[]'
                );

                CREATE INDEX IF NOT EXISTS idx_frames_iso ON frames(iso_time);
                CREATE INDEX IF NOT EXISTS idx_frames_zone ON frames(zone);
                CREATE INDEX IF NOT EXISTS idx_frames_risk ON frames(risk_score DESC);

                CREATE VIRTUAL TABLE IF NOT EXISTS frames_fts USING fts5(
                    frame_id UNINDEXED,
                    description,
                    summary_log,
                    zone,
                    tags_text,
                    entities_text,
                    tokenize = 'porter unicode61'
                );

                CREATE TABLE IF NOT EXISTS entity_memory (
                    entity_key TEXT PRIMARY KEY,
                    category TEXT NOT NULL,
                    label TEXT NOT NULL,
                    sighting_count INTEGER NOT NULL,
                    visit_episodes INTEGER NOT NULL,
                    first_seen TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    zones_json TEXT NOT NULL,
                    max_dwell_minutes REAL NOT NULL,
                    frame_ids_json TEXT NOT NULL,
                    risk_level TEXT NOT NULL,
                    notes TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS alerts (
                    alert_id TEXT PRIMARY KEY,
                    rule_id TEXT NOT NULL,
                    rule_name TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    recommendation TEXT NOT NULL,
                    zone TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    iso_time TEXT NOT NULL,
                    evidence_frame_ids_json TEXT NOT NULL,
                    entity_key TEXT,
                    confidence REAL NOT NULL,
                    mode TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open',
                    metadata_json TEXT NOT NULL DEFAULT '{}'
                );

                CREATE INDEX IF NOT EXISTS idx_alerts_mode ON alerts(mode);
                CREATE INDEX IF NOT EXISTS idx_alerts_severity ON alerts(severity);
                CREATE INDEX IF NOT EXISTS idx_alerts_iso ON alerts(iso_time);

                CREATE TABLE IF NOT EXISTS rules (
                    rule_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    severity TEXT NOT NULL,
                    params_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )

    def reset_events(self) -> None:
        """Clear frames, FTS index, entity memory, and alerts while preserving rules."""
        with self._connect() as conn:
            conn.execute("DELETE FROM frames")
            conn.execute("DELETE FROM frames_fts")
            conn.execute("DELETE FROM entity_memory")
            conn.execute("DELETE FROM alerts")

    def next_seq(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COALESCE(MAX(seq), 0) AS m FROM frames").fetchone()
            return int(row["m"]) + 1

    def count_frames(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS c FROM frames").fetchone()
            return int(row["c"])

    def insert_frame(self, frame: IndexedFrame) -> None:
        entities_text = " ".join(
            f"{d.label} {d.category} {d.action} {d.color or ''} {d.entity_key}"
            for d in frame.detections
        )
        tags_text = " ".join(frame.tags)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO frames (
                    frame_id, seq, timestamp, iso_time, zone, description, summary_log,
                    telemetry_json, image_url, detections_json, bboxes_json, tags_json,
                    risk_score, source, ingested_at, episode_notes_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    frame.frame_id,
                    frame.seq,
                    frame.telemetry.timestamp,
                    frame.telemetry.iso_time,
                    frame.telemetry.zone,
                    frame.description,
                    frame.summary_log,
                    frame.telemetry.model_dump_json(),
                    frame.image_url,
                    json.dumps([d.model_dump() for d in frame.detections]),
                    json.dumps([b.model_dump() for b in frame.bboxes]),
                    json.dumps(frame.tags),
                    frame.risk_score,
                    frame.source,
                    frame.ingested_at,
                    json.dumps(frame.episode_notes),
                ),
            )
            conn.execute("DELETE FROM frames_fts WHERE frame_id = ?", (frame.frame_id,))
            conn.execute(
                """
                INSERT INTO frames_fts (frame_id, description, summary_log, zone, tags_text, entities_text)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    frame.frame_id,
                    frame.description,
                    frame.summary_log,
                    frame.telemetry.zone.replace("_", " "),
                    tags_text,
                    entities_text,
                ),
            )

    def _row_to_frame(self, row: sqlite3.Row) -> IndexedFrame:
        return IndexedFrame(
            frame_id=row["frame_id"],
            seq=row["seq"],
            description=row["description"],
            summary_log=row["summary_log"],
            telemetry=Telemetry.model_validate_json(row["telemetry_json"]),
            image_url=row["image_url"],
            detections=[Detection.model_validate(x) for x in json.loads(row["detections_json"])],
            bboxes=[BoundingBox.model_validate(x) for x in json.loads(row["bboxes_json"])],
            tags=json.loads(row["tags_json"]),
            risk_score=row["risk_score"],
            source=row["source"],
            ingested_at=row["ingested_at"],
            episode_notes=json.loads(row["episode_notes_json"]),
        )

    def get_all_frames(self) -> list[IndexedFrame]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM frames ORDER BY iso_time ASC, seq ASC").fetchall()
        return [self._row_to_frame(r) for r in rows]

    def get_frame(self, frame_id: str) -> Optional[IndexedFrame]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM frames WHERE frame_id = ?", (frame_id,)).fetchone()
        return self._row_to_frame(row) if row else None

    def _build_fts_query(self, raw_query: str) -> str:
        tokens = re.findall(r"[a-zA-Z0-9]+", raw_query.lower())
        stop = {
            "show", "all", "me", "the", "a", "an", "of", "in", "at", "near",
            "events", "event", "frames", "frame", "find", "list", "get", "what",
            "when", "where", "were", "was", "is", "are", "for", "with", "on", "to",
            "any", "did", "happened", "spot", "spotted",
        }
        synonyms = {
            "truck": ["truck", "f150", "ford", "pickup"],
            "pickup": ["pickup", "truck", "f150", "ford"],
            "f150": ["f150", "ford", "truck", "pickup"],
            "car": ["car", "sedan", "suv", "vehicle", "f150", "van", "truck"],
            "vehicle": ["vehicle", "truck", "f150", "van", "sedan", "suv"],
            "person": ["person", "hoodie", "figure", "guard", "intruder", "crouch"],
            "intruder": ["intruder", "crouch", "breach", "hoodie", "loiter"],
            "loitering": ["loiter", "lingering", "pacing", "waiting"],
            "loiter": ["loiter", "lingering", "pacing", "waiting"],
            "breach": ["breach", "crouch", "ajar", "unsecured", "tamper"],
            "midnight": ["midnight", "night", "00:01", "loiter", "hoodie"],
            "fire": ["fire", "smoke", "flame"],
            "smoke": ["smoke", "fire", "flame"],
            "animal": ["animal", "deer", "dog", "wildlife"],
            "package": ["package", "box", "bag", "parcel"],
            "battery": ["battery", "rth", "charging", "dock"],
        }
        filtered = [t for t in tokens if t not in stop and len(t) > 1]
        if not filtered:
            return ""
        parts: list[str] = []
        for t in filtered[:8]:
            exps = synonyms.get(t)
            if exps:
                parts.append("(" + " OR ".join(f"{e}*" for e in exps) + ")")
            else:
                parts.append(f"{t}*")
        return " AND ".join(parts)

    def search_frames(
        self,
        q: Optional[str] = None,
        zone: Optional[str] = None,
        object_type: Optional[str] = None,
        time_from: Optional[str] = None,
        time_to: Optional[str] = None,
        min_risk: Optional[int] = None,
    ) -> list[IndexedFrame]:
        clauses: list[str] = []
        params: list[Any] = []
        use_fts = False
        fts_expr = self._build_fts_query(q) if q else ""

        if fts_expr:
            use_fts = True
        elif q and q.strip():
            clauses.append("(LOWER(f.description) LIKE ? OR LOWER(f.summary_log) LIKE ?)")
            like = f"%{q.strip().lower()}%"
            params.extend([like, like])

        if zone and zone.lower() != "all":
            clauses.append("f.zone = ?")
            params.append(zone)

        if min_risk is not None and min_risk > 0:
            clauses.append("f.risk_score >= ?")
            params.append(min_risk)

        if time_from:
            tf = time_from if len(time_from) >= 8 else f"{time_from}:00"
            clauses.append("f.timestamp >= ?")
            params.append(tf)

        if time_to:
            tt = time_to if len(time_to) >= 8 else f"{time_to}:59"
            clauses.append("f.timestamp <= ?")
            params.append(tt)

        if use_fts:
            sql = (
                "SELECT f.*, bm25(frames_fts) AS rank FROM frames f "
                "JOIN frames_fts ON f.frame_id = frames_fts.frame_id "
                "WHERE frames_fts MATCH ?"
            )
            params = [fts_expr] + params
            if clauses:
                sql += " AND " + " AND ".join(clauses)
            sql += " ORDER BY f.iso_time ASC, f.seq ASC"
        else:
            sql = "SELECT f.* FROM frames f"
            if clauses:
                sql += " WHERE " + " AND ".join(clauses)
            sql += " ORDER BY f.iso_time ASC, f.seq ASC"

        with self._connect() as conn:
            try:
                rows = conn.execute(sql, params).fetchall()
            except sqlite3.OperationalError:
                # Fallback LIKE query if user types unusual syntax
                like = f"%{(q or '').strip().lower()}%"
                rows = conn.execute(
                    "SELECT * FROM frames WHERE LOWER(description) LIKE ? OR LOWER(summary_log) LIKE ? ORDER BY iso_time ASC",
                    (like, like),
                ).fetchall()

        frames = [self._row_to_frame(r) for r in rows]

        if object_type and object_type.lower() != "all":
            ot = object_type.lower()
            frames = [
                fr
                for fr in frames
                if any(
                    d.category == ot or ot in d.label.lower() or ot in d.entity_key.lower()
                    for d in fr.detections
                )
            ]
        return frames

    def replace_entity_memory(self, memories: list[EntityMemory]) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM entity_memory")
            for m in memories:
                conn.execute(
                    """
                    INSERT INTO entity_memory (
                        entity_key, category, label, sighting_count, visit_episodes,
                        first_seen, last_seen, zones_json, max_dwell_minutes,
                        frame_ids_json, risk_level, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        m.entity_key,
                        m.category,
                        m.label,
                        m.sighting_count,
                        m.visit_episodes,
                        m.first_seen,
                        m.last_seen,
                        json.dumps(m.zones_visited),
                        m.max_dwell_minutes,
                        json.dumps(m.frame_ids),
                        m.risk_level,
                        m.notes,
                    ),
                )

    def get_entity_memory(self) -> list[EntityMemory]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM entity_memory ORDER BY visit_episodes DESC, sighting_count DESC"
            ).fetchall()
        return [
            EntityMemory(
                entity_key=r["entity_key"],
                category=r["category"],
                label=r["label"],
                sighting_count=r["sighting_count"],
                visit_episodes=r["visit_episodes"],
                first_seen=r["first_seen"],
                last_seen=r["last_seen"],
                zones_visited=json.loads(r["zones_json"]),
                max_dwell_minutes=r["max_dwell_minutes"],
                frame_ids=json.loads(r["frame_ids_json"]),
                risk_level=r["risk_level"],
                notes=r["notes"],
            )
            for r in rows
        ]

    def replace_alerts(self, alerts: list[Alert], mode: str) -> None:
        with self._connect() as conn:
            # Preserve status (acknowledged/resolved) for matching alert_ids
            existing = {
                r["alert_id"]: r["status"]
                for r in conn.execute("SELECT alert_id, status FROM alerts WHERE mode = ?", (mode,)).fetchall()
            }
            conn.execute("DELETE FROM alerts WHERE mode = ?", (mode,))
            for a in alerts:
                status = existing.get(a.alert_id, a.status)
                conn.execute(
                    """
                    INSERT INTO alerts (
                        alert_id, rule_id, rule_name, severity, title, message, recommendation,
                        zone, timestamp, iso_time, evidence_frame_ids_json, entity_key,
                        confidence, mode, status, metadata_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        a.alert_id,
                        a.rule_id,
                        a.rule_name,
                        a.severity,
                        a.title,
                        a.message,
                        a.recommendation,
                        a.zone,
                        a.timestamp,
                        a.iso_time,
                        json.dumps(a.evidence_frame_ids),
                        a.entity_key,
                        a.confidence,
                        mode,
                        status,
                        json.dumps(a.metadata),
                    ),
                )

    def get_alerts(
        self,
        mode: str = "stateful",
        severity: Optional[str] = None,
        status: Optional[str] = None,
    ) -> list[Alert]:
        clauses = ["mode = ?"]
        params: list[Any] = [mode]
        if severity and severity.lower() != "all":
            clauses.append("severity = ?")
            params.append(severity.lower())
        if status and status.lower() != "all":
            clauses.append("status = ?")
            params.append(status.lower())
        sql = (
            f"SELECT * FROM alerts WHERE {' AND '.join(clauses)} "
            "ORDER BY CASE severity "
            "WHEN 'critical' THEN 4 WHEN 'high' THEN 3 WHEN 'medium' THEN 2 WHEN 'low' THEN 1 ELSE 0 END DESC, "
            "iso_time DESC"
        )
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [
            Alert(
                alert_id=r["alert_id"],
                rule_id=r["rule_id"],
                rule_name=r["rule_name"],
                severity=r["severity"],
                title=r["title"],
                message=r["message"],
                recommendation=r["recommendation"],
                zone=r["zone"],
                timestamp=r["timestamp"],
                iso_time=r["iso_time"],
                evidence_frame_ids=json.loads(r["evidence_frame_ids_json"]),
                entity_key=r["entity_key"],
                confidence=r["confidence"],
                mode=r["mode"],
                status=r["status"],
                metadata=json.loads(r["metadata_json"]),
            )
            for r in rows
        ]

    def update_alert_status(self, alert_id: str, status: str) -> Optional[Alert]:
        with self._connect() as conn:
            cur = conn.execute("UPDATE alerts SET status = ? WHERE alert_id = ?", (status, alert_id))
            if cur.rowcount == 0:
                return None
            r = conn.execute("SELECT * FROM alerts WHERE alert_id = ?", (alert_id,)).fetchone()
        return Alert(
            alert_id=r["alert_id"],
            rule_id=r["rule_id"],
            rule_name=r["rule_name"],
            severity=r["severity"],
            title=r["title"],
            message=r["message"],
            recommendation=r["recommendation"],
            zone=r["zone"],
            timestamp=r["timestamp"],
            iso_time=r["iso_time"],
            evidence_frame_ids=json.loads(r["evidence_frame_ids_json"]),
            entity_key=r["entity_key"],
            confidence=r["confidence"],
            mode=r["mode"],
            status=r["status"],
            metadata=json.loads(r["metadata_json"]),
        )

    def upsert_rules(self, rules: list[RuleConfig]) -> None:
        with self._connect() as conn:
            for r in rules:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO rules (rule_id, name, description, enabled, severity, params_json)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (r.rule_id, r.name, r.description, 1 if r.enabled else 0, r.severity, json.dumps(r.params)),
                )

    def update_rule(
        self,
        rule_id: str,
        enabled: Optional[bool] = None,
        severity: Optional[str] = None,
        params: Optional[dict[str, Any]] = None,
    ) -> Optional[RuleConfig]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM rules WHERE rule_id = ?", (rule_id,)).fetchone()
            if not row:
                return None
            new_enabled = row["enabled"] if enabled is None else (1 if enabled else 0)
            new_severity = row["severity"] if severity is None else severity
            merged_params = json.loads(row["params_json"])
            if params:
                merged_params.update(params)
            conn.execute(
                "UPDATE rules SET enabled = ?, severity = ?, params_json = ? WHERE rule_id = ?",
                (new_enabled, new_severity, json.dumps(merged_params), rule_id),
            )
            row = conn.execute("SELECT * FROM rules WHERE rule_id = ?", (rule_id,)).fetchone()
        return RuleConfig(
            rule_id=row["rule_id"],
            name=row["name"],
            description=row["description"],
            enabled=bool(row["enabled"]),
            severity=row["severity"],
            params=json.loads(row["params_json"]),
        )

    def get_rules(self) -> list[RuleConfig]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM rules ORDER BY rule_id ASC").fetchall()
        return [
            RuleConfig(
                rule_id=r["rule_id"],
                name=r["name"],
                description=r["description"],
                enabled=bool(r["enabled"]),
                severity=r["severity"],
                params=json.loads(r["params_json"]),
            )
            for r in rows
        ]
