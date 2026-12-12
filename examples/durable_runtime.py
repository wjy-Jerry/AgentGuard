"""Run a local file effect once and inspect the decision after reopening SQLite."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from agentguard import ApprovalStore, Field, Policy, Rule, Runtime, Session, Source, Tool
from agentguard.journal import SQLiteAudit


def demo(root):
    session = Session("member", "durable-demo", "workspace")
    args = {"resource": "member"}
    policy = Policy([Rule("member", "workspace", "ready", "member", {Source.USER}, approval=True)])

    def mark(arguments, deadline_ns):
        with (root / "ready").open("x", encoding="utf-8") as marker:
            marker.write("ready")
        return "ready"

    tools = {"ready": Tool({"resource": Field()}, mark, "resource")}
    approvals = ApprovalStore(root / "approvals.sqlite3")
    try:
        runtime = Runtime(policy, tools, approvals=approvals, audit=SQLiteAudit(root / "events.sqlite3"))
        grant = runtime.approve(session, "ready", args, Source.USER, request_id="request-1")
        first = runtime.invoke(session, "ready", args, Source.USER, approval=grant, request_id="request-1")
        reopened = Runtime(policy, tools, approvals=approvals, audit=SQLiteAudit(root / "events.sqlite3"))
        repeated = reopened.invoke(session, "ready", args, Source.USER, approval=grant, request_id="request-1")
        assert first.status == "allowed" and repeated.status == "denied"
        return {"file": (root / "ready").read_text(encoding="utf-8"), "repeat": repeated.reason,
                "trace": reopened.audit.snapshot(session.run),
                "policy_replay": reopened.audit.dispatch_report(session.run, policy)}
    finally:
        approvals.close()


if __name__ == "__main__":
    with TemporaryDirectory(prefix="agentguard-demo-") as path:
        print(json.dumps(demo(Path(path)), indent=2))
