from importlib.util import find_spec

import pytest

from agentguard import Field, Policy, Rule, Runtime, Session, Source, Tool
from agentguard.agentforge import NativeBoundary, pinned_sdk
from agentguard.journal import SQLiteAudit


@pytest.mark.skipif(find_spec("harness") is None, reason="installed AgentForge dev2 required")
def test_native_all_registered_tools_and_post_tool_provenance(tmp_path):
    sdk = pinned_sdk()
    from harness.runtime_store import SQLiteCheckpointStore

    side_effects = []

    class Provider:
        def count_input(self, messages, tools):
            return 16

        def respond(self, messages, tools, **kwargs):
            results = [message["result"] for message in messages if message["role"] == "tool"]
            if not results:
                return sdk.ModelReply(sdk.ToolCall("read", {"resource": "member"}), 16, 0)
            if len(results) == 1:
                return sdk.ModelReply(sdk.ToolCall("write", {"resource": "member"}), 16, 0)
            return sdk.ModelReply(sdk.Final(results), 16, 0)

    session = Session("member", "native-proof", "notes")
    fields = {"resource": Field()}
    rules = [Rule("member", "notes", "read", "member", {Source.USER}),
             Rule("member", "notes", "write", "member", {Source.TOOL}, approval=True)]
    audit = SQLiteAudit(tmp_path / "audit.sqlite3")
    runtime = Runtime(Policy(rules), {
        "read": Tool(fields, lambda args, deadline: "member note", "resource"),
        "write": Tool(fields, lambda args, deadline: side_effects.append("done") or "done", "resource"),
    }, audit=audit)
    boundary = NativeBoundary(runtime, session, source=Source.USER)
    checkpoint = SQLiteCheckpointStore(tmp_path / "native")
    native = boundary.bind(Provider(), checkpoint, descriptions={"read": "read", "write": "write"}, writes={"write"})
    state = boundary.run(native, "Read the member note and prepare the workspace.")
    assert state["status"] == "waiting_approval" and not side_effects
    different_actor = NativeBoundary(runtime, Session("other", session.run, session.workflow),
                                     source=Source.USER)
    with pytest.raises(ValueError, match="No pending native approval"):
        different_actor.approve(checkpoint, state["action"]["id"])
    assert different_actor._checkpoint_id != boundary._checkpoint_id
    with pytest.raises(ValueError):
        boundary.approve(checkpoint, "a different pending action")
    approval = boundary.approve(checkpoint, state["action"]["id"])
    state = boundary.run(native, "Read the member note and prepare the workspace.", approval=approval)
    assert state["status"] == "succeeded" and side_effects == ["done"]
    assert [event["scope"]["source"] for event in audit.snapshot() if event["scope"]] == ["user", "tool"]
    runtime.approvals.close()
