"""Durable dispatch reservations and redacted decision observations."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from time import time

from .policy import Session, Source
from .runtime import AdmissionDenied, canonical


class SQLiteAudit:
    """One connection per transaction, with durable pending dispatches."""

    def __init__(self, path: Path, *, request_budget=16):
        if str(path) == ":memory:" or type(request_budget) is not int or request_budget < 1:
            raise ValueError("A durable path and positive dispatch budget are required")
        self.path = path
        self.request_budget = request_budget
        with self._transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS events (
                seq INTEGER PRIMARY KEY, run TEXT NOT NULL, call TEXT NOT NULL,
                event TEXT NOT NULL, reason TEXT NOT NULL, elapsed_ms REAL NOT NULL,
                tool TEXT, at REAL NOT NULL, scope TEXT
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS event_runs ON events (run, seq)")
            db.execute("CREATE INDEX IF NOT EXISTS event_calls ON events (call, seq)")
            db.execute("""CREATE TABLE IF NOT EXISTS reservations (
                actor TEXT NOT NULL, run TEXT NOT NULL, request TEXT NOT NULL, call TEXT NOT NULL UNIQUE,
                PRIMARY KEY (actor, run, request)
            )""")

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, timeout=2, isolation_level=None)
        try:
            db.row_factory = sqlite3.Row
            yield db
        finally:
            db.close()

    @contextmanager
    def _transaction(self):
        with self._connection() as db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    @staticmethod
    def _insert(db, run, event, reason, call_id, elapsed_ms, tool, scope=None):
        db.execute("""INSERT INTO events (run, call, event, reason, elapsed_ms, tool, at, scope)
                      VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                   (run, call_id, event, reason, elapsed_ms, tool, time(), scope))

    def append(self, run, event, reason, call_id, elapsed_ms=0, tool=None):
        with self._transaction() as db:
            self._insert(db, run, event, reason, call_id, elapsed_ms, tool)

    def dispatch(self, session, request, tool, resource, source, decision, call_id, elapsed_ms):
        scope = canonical({"actor": session.actor, "workflow": session.workflow,
                           "resource": resource, "source": source.value})
        with self._transaction() as db:
            try:
                db.execute("INSERT INTO reservations VALUES (?, ?, ?, ?)",
                           (session.actor, session.run, request, call_id))
            except sqlite3.IntegrityError as exc:
                raise AdmissionDenied("duplicate_request") from exc
            count = db.execute("SELECT count(*) FROM reservations WHERE actor = ? AND run = ?",
                               (session.actor, session.run)).fetchone()[0]
            if count > self.request_budget:
                raise AdmissionDenied("dispatch_budget")
            self._insert(db, session.run, "dispatch", decision, call_id, elapsed_ms, tool, scope)

    def snapshot(self, run=None, *, after=0, limit=10_000):
        if not 1 <= limit <= 10_000 or after < 0:
            raise ValueError("Invalid audit page")
        with self._connection() as db:
            rows = db.execute("""SELECT * FROM events WHERE seq > ? AND (? IS NULL OR run = ?)
                                 ORDER BY seq LIMIT ?""", (after, run, run, limit)).fetchall()
        return [dict(row) | {"scope": json.loads(row["scope"]) if row["scope"] else None}
                for row in rows]

    def dispatch_report(self, run, policy):
        """Replay the recorded policy inputs without invoking a tool or consuming approval."""
        with self._connection() as db:
            rows = db.execute("""
                SELECT entry.*, (SELECT event FROM events last
                    WHERE last.call = entry.call AND last.seq > entry.seq
                    ORDER BY last.seq LIMIT 1) AS outcome
                FROM events entry WHERE entry.run = ? AND entry.event = 'dispatch'
                ORDER BY entry.seq
            """, (run,)).fetchall()
        result = []
        for row in rows:
            if not row["scope"]:
                continue
            scope = json.loads(row["scope"])
            session = Session(scope["actor"], run, scope["workflow"])
            decision = policy.decide(session, row["tool"], scope["resource"], Source(scope["source"]))
            result.append({"call": row["call"], "tool": row["tool"], "recorded": row["reason"],
                           "replayed": decision, "outcome": row["outcome"] or "unknown"})
        return result
