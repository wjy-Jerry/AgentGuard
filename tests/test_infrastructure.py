from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import sqlite3
import subprocess
import sys
from threading import Barrier
from time import monotonic_ns

import pytest

from agentguard import ApprovalStore, Field, Policy, Rule, Runtime, Session, Source, Tool
from agentguard.journal import SQLiteAudit
from agentguard.mcp import Capability, pinned_tool
from agentguard.worker import normalize_text

SESSION = Session("member", "run", "notes")
ARGS = {"resource": "member"}
FIELDS = {"resource": Field()}


def policy(*, approval=False):
    return Policy([Rule("member", "notes", "notes", "member", {Source.USER}, approval)])


def build(path, handler, *, approval=False, request_budget=16, timeout=2):
    return Runtime(policy(approval=approval), {"notes": Tool(FIELDS, handler, "resource")},
                   approvals=ApprovalStore(path / "grants.sqlite3"),
                   audit=SQLiteAudit(path / "audit.sqlite3", request_budget=request_budget),
                   tool_timeout=timeout)


def test_approval_concurrency_and_bound_request(tmp_path):
    performed = []
    setup = build(tmp_path, lambda args, deadline: "first", approval=True)
    token = setup.approve(SESSION, "notes", ARGS, Source.USER, request_id="one")
    assert setup.invoke(SESSION, "notes", ARGS, Source.USER, approval=token, request_id="other").reason == (
        "approval_required"
    )
    workers = [build(tmp_path, lambda args, deadline: performed.append(1) or "done", approval=True)
               for _ in range(8)]
    race = Barrier(len(workers))

    def invoke(runtime):
        race.wait(timeout=10)
        try:
            return runtime.invoke(SESSION, "notes", ARGS, Source.USER, approval=token, request_id="one")
        finally:
            runtime.approvals.close()

    with ThreadPoolExecutor(max_workers=len(workers)) as pool:
        replies = list(pool.map(invoke, workers))
    assert len(performed) == 1
    assert sum(reply.status == "allowed" for reply in replies) == 1
    events = setup.audit.snapshot()
    assert [event["seq"] for event in events] == list(range(1, 12))
    setup.approvals.close()


def test_persistent_budget_duplicate_and_read_only_replay(tmp_path):
    runtime = build(tmp_path, lambda args, deadline: "done", request_budget=1)
    assert runtime.invoke(SESSION, "notes", ARGS, Source.USER, request_id="one").status == "allowed"
    runtime.approvals.close()
    reopened = build(tmp_path, lambda args, deadline: pytest.fail("dispatched again"), request_budget=1)
    assert reopened.invoke(SESSION, "notes", ARGS, Source.USER, request_id="one").reason == "duplicate_request"
    assert reopened.invoke(SESSION, "notes", ARGS, Source.USER, request_id="two").reason == "dispatch_budget"
    first = reopened.audit.snapshot("run", limit=1)[0]
    assert reopened.audit.snapshot("run", after=first["seq"])[0]["event"] == "allowed"
    report = reopened.audit.dispatch_report("run", Policy())
    assert report[0]["recorded"] == "allow" and report[0]["replayed"] == "deny"
    assert report[0]["outcome"] == "allowed"
    reopened.approvals.close()


def test_process_crash_preserves_unknown_effect_and_blocks_retry(tmp_path):
    code = """
import os, sys
from pathlib import Path
from agentguard import *
from agentguard.journal import SQLiteAudit
root = Path(sys.argv[1])
def handler(args, deadline):
    (root / "effect.txt").write_text("once", encoding="utf-8")
    os._exit(7)
session = Session("member", "run", "notes")
policy = Policy([Rule("member", "notes", "notes", "member", {Source.USER})])
runtime = Runtime(policy, {"notes": Tool({"resource": Field()}, handler, "resource")},
                  audit=SQLiteAudit(root / "audit.sqlite3"))
runtime.invoke(session, "notes", {"resource": "member"}, Source.USER, request_id="one")
"""
    result = subprocess.run([sys.executable, "-c", code, str(tmp_path)], timeout=15)
    assert result.returncode == 7
    assert (tmp_path / "effect.txt").read_text(encoding="utf-8") == "once"
    runtime = build(tmp_path, lambda args, deadline: pytest.fail("repeated side effect"))
    assert runtime.audit.dispatch_report("run", runtime.policy)[0]["outcome"] == "unknown"
    assert runtime.invoke(SESSION, "notes", ARGS, Source.USER, request_id="one").reason == "duplicate_request"
    runtime.approvals.close()


@pytest.mark.parametrize("event, executed", [("dispatch", False), ("allowed", True)])
def test_sqlite_audit_write_failure_before_and_after_effect(tmp_path, event, executed):
    effects = []
    runtime = build(tmp_path, lambda args, deadline: effects.append("once") or "ok")
    db = sqlite3.connect(tmp_path / "audit.sqlite3")
    try:
        db.execute(f"""CREATE TRIGGER fail_event BEFORE INSERT ON events
                     WHEN NEW.event = '{event}' BEGIN SELECT RAISE(ABORT, 'disk fault'); END""")
        db.commit()
        assert runtime.invoke(SESSION, "notes", ARGS, Source.USER,
                              request_id="one").reason == "audit_unavailable"
        assert bool(effects) is executed
        report = runtime.audit.dispatch_report("run", runtime.policy)
        assert [row["outcome"] for row in report] == (["unknown"] if executed else [])
    finally:
        db.close()
        runtime.approvals.close()


def test_fixed_worker_deadline_and_late_reply(tmp_path):
    with pytest.raises(TimeoutError):
        normalize_text({"text": "sample"}, monotonic_ns() + 1_000_000)
    def run_expired(args, deadline):
        return normalize_text({"text": "sample"}, monotonic_ns() - 1)
    runtime = build(tmp_path, run_expired)
    reply = runtime.invoke(SESSION, "notes", ARGS, Source.USER, request_id="timeout")
    assert reply.reason == "tool_timeout"
    assert runtime.audit.dispatch_report("run", runtime.policy)[0]["outcome"] == "error"
    assert runtime.invoke(SESSION, "notes", ARGS, Source.USER,
                          deadline_ns=monotonic_ns() - 1).reason == "tool_timeout"
    runtime.approvals.close()


def test_mcp_scope_peer_descriptor_and_approval_revision(tmp_path):
    info = {"name": "notes", "inputSchema": {"type": "object"}, "annotations": {"readOnlyHint": True}}
    calls = []
    observations = {"peer": "expected-peer", "descriptor": info}

    class SessionPort:
        @property
        def peer(self):
            return observations["peer"]

        def describe(self, name, deadline):
            return observations["descriptor"]

        def call(self, name, arguments, deadline):
            calls.append((name, arguments))
            return "sample"

    @contextmanager
    def open_session(deadline):
        yield SessionPort()

    pinned = Capability.pin("expected-peer", "notes", info)
    store = ApprovalStore(tmp_path / "grants.sqlite3")

    def runtime(pin):
        return Runtime(policy(approval=True), {"notes": pinned_tool(FIELDS, "resource", pin, open_session)},
                       approvals=store)

    first = runtime(pinned)
    assert first.invoke(SESSION, "notes", {"resource": "review"}, Source.USER).reason == "deny"
    changed_info = info | {"annotations": {"readOnlyHint": False}}
    changed = Capability.pin("expected-peer", "notes", changed_info)
    token = first.approve(SESSION, "notes", ARGS, Source.USER, request_id="one")
    assert runtime(changed).invoke(SESSION, "notes", ARGS, Source.USER,
                                   approval=token, request_id="one").reason == "approval_required"
    observations["descriptor"] = changed_info
    assert first.invoke(SESSION, "notes", ARGS, Source.USER, approval=token, request_id="one").status == "error"
    observations["descriptor"] = info
    observations["peer"] = "different-peer"
    token = first.approve(SESSION, "notes", ARGS, Source.USER, request_id="two")
    assert first.invoke(SESSION, "notes", ARGS, Source.USER, approval=token, request_id="two").status == "error"
    assert calls == []
    observations["peer"] = "expected-peer"
    token = first.approve(SESSION, "notes", ARGS, Source.USER, request_id="three")
    assert first.invoke(SESSION, "notes", ARGS, Source.USER, approval=token, request_id="three").data == "sample"
    assert calls == [("notes", ARGS)]
    store.close()
