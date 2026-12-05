from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from time import monotonic_ns

import pytest

from agentguard import ApprovalStore, AuditLog, Field, Policy, Rule, Runtime, Session, SignedMemory
from agentguard import Source, Tool
from agentguard.adapters import AgentForgeProjectNotes, mcp_tool
from examples.minimal_agent import run_demo


SESSION = Session("head", "run-a", "plan")
ARGS = {"resource": "notes", "value": "hello"}


def build(handler=None, approval=False, **options):
    actual = handler if handler is not None else lambda args, deadline: args["value"]
    policy = Policy([Rule("head", "plan", "notes", "notes", {Source.USER}, approval)])
    return Runtime(policy, {"notes": Tool({"resource": Field(), "value": Field()}, actual, "resource")},
                   **options)


def test_default_deny_and_structured_arguments():
    runtime = build()
    assert runtime.invoke(SESSION, "notes", ARGS, Source.USER).data == "hello"
    assert runtime.invoke(SESSION, "notes", ARGS, Source.TOOL).status == "denied"
    assert runtime.invoke(SESSION, "notes", ARGS, "user").reason == "invalid_request"
    assert runtime.invoke(SESSION, "missing", ARGS, Source.USER).reason == "unknown_tool"
    assert runtime.invoke(SESSION, "notes", ARGS | {"resource": "foreign"}, Source.USER).reason == "deny"
    assert runtime.invoke(SESSION, "notes", ARGS | {"extra": True}, Source.USER).reason == "invalid_arguments"
    assert runtime.invoke(SESSION, "notes", ARGS | {"value": 1}, Source.USER).reason == "invalid_arguments"
    assert runtime.invoke(replace(SESSION, workflow="preview"), "notes", ARGS, Source.USER).status == "denied"


def test_approval_bound_to_actor_run_args_and_atomic_replay(tmp_path):
    path = tmp_path / "approval.sqlite3"
    first = build(approval=True, approvals=ApprovalStore(path))
    second = build(approval=True, approvals=ApprovalStore(path))
    grant = first.approve(SESSION, "notes", ARGS, Source.USER)
    assert first.invoke(SESSION, "notes", ARGS | {"value": "changed"}, Source.USER,
                        approval=grant).status == "denied"
    assert second.invoke(replace(SESSION, run="run-b"), "notes", ARGS, Source.USER,
                         approval=grant).status == "denied"
    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(lambda runtime: runtime.invoke(
            SESSION, "notes", ARGS, Source.USER, approval=grant
        ).status, (first, second)))
    assert sorted(statuses) == ["allowed", "denied"]
    with pytest.raises(ValueError):
        first.approve(SESSION, "notes", ARGS, Source.DOCUMENT)


def test_approval_expiry(monkeypatch):
    runtime = build(approval=True)
    monkeypatch.setattr("agentguard.runtime.time", lambda: 100)
    grant = runtime.approve(SESSION, "notes", ARGS, Source.USER, ttl=5)
    monkeypatch.setattr("agentguard.runtime.time", lambda: 105)
    assert runtime.invoke(SESSION, "notes", ARGS, Source.USER, approval=grant).status == "denied"


def test_audit_capacity_prevents_effect_and_preserves_completion():
    dispatched = []
    runtime = build(lambda args, deadline: (dispatched.append(args), "ok")[1], audit=AuditLog(2))
    assert runtime.invoke(SESSION, "notes", ARGS, Source.USER).status == "allowed"
    assert runtime.invoke(SESSION, "notes", ARGS, Source.USER).status == "error"
    assert len(dispatched) == 1
    assert [event["event"] for event in runtime.audit.snapshot()] == ["dispatch", "allowed"]


def test_output_redaction_and_failure_closed():
    runtime = build(secrets_to_mask=("FAKE_SECRET",))
    reply = runtime.invoke(SESSION, "notes", ARGS | {"value": "a FAKE_SECRET"}, Source.USER)
    assert reply.data == "a [REDACTED]"
    assert reply.source is Source.TOOL
    assert "FAKE_SECRET" not in str(runtime.audit.snapshot())
    assert build(output_limit=2).invoke(SESSION, "notes", ARGS, Source.USER).reason == "output_limit"
    expired = runtime.invoke(SESSION, "notes", ARGS, Source.USER, deadline_ns=monotonic_ns() - 1)
    assert expired.reason == "tool_timeout"


def test_memory_detects_modified_rolled_back_and_missing_records():
    memory = SignedMemory()
    memory.write("m", "first")
    old = memory._records["m"]
    memory.write("m", "second")
    assert memory.read("m") == "second"
    memory._records["m"] = (2, "mutated", old[2])
    with pytest.raises(ValueError):
        memory.read("m")
    memory._records["m"] = old
    with pytest.raises(ValueError):
        memory.read("m")
    del memory._records["m"]
    with pytest.raises(ValueError):
        memory.read("m")


def test_mcp_handoff_and_agentforge_provider():
    class Client:
        def call_tool(self, server, tool, arguments, deadline_ns):
            assert (server, tool) == ("fixture", "project_notes")
            assert deadline_ns > monotonic_ns()
            return f"notes for {arguments['resource']}"

    runtime = Runtime(Policy([Rule("head", "plan", "notes", "notes", {Source.HOST})]), {
        "notes": mcp_tool({"resource": Field()}, "resource", "fixture", "project_notes", Client()),
    })
    provider = AgentForgeProjectNotes(runtime, SESSION, "notes", "notes")
    events = []
    assert provider(emit=lambda *args: events.append(args)) == "notes for notes"
    assert ("agentguard_project_notes", {"status": "allowed", "source": "tool"}) in events


def test_independent_agent_dispatches_fixed_worker():
    allowed, denied, events = run_demo("two  words")
    assert allowed.data == "two words"
    assert denied.status == "denied"
    assert [event["event"] for event in events] == ["dispatch", "allowed", "denied"]
