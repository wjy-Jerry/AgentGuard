"""Compose AgentGuard with the installed AgentForge project-notes provider."""
from time import monotonic, monotonic_ns

from agentguard import Field, Policy, Rule, Runtime, Session, Source, Tool
from agentguard.adapters import AgentForgeProjectNotes


def build_provider(session, resource, *, emit, enabled):
    from harness.mcp_tools import get_project_context

    def call(_, deadline_ns):
        deadline = monotonic() + (deadline_ns - monotonic_ns()) / 1e9
        result = get_project_context(emit=emit, deadline=deadline)
        if result is None:
            raise RuntimeError("AgentForge returned no project notes")
        return result

    name = "mcp.project_notes"
    tool = Tool({"resource": Field()}, call, "resource")
    rules = [Rule(session.actor, session.workflow, name, resource, {Source.HOST})] if enabled else []
    runtime = Runtime(Policy(rules), {name: tool}, tool_timeout=10)
    return AgentForgeProjectNotes(runtime, session, name, resource)


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-fixture", action="store_true")
    args = parser.parse_args()
    events = []

    def emit(event, detail):
        events.append({"event": event, **detail})

    provider = build_provider(Session("member", "notes-demo", "plan"), "notes",
                              emit=emit, enabled=args.allow_fixture)
    try:
        result = provider(emit=emit)
        expected = "allowed" if args.allow_fixture else "denied"
        print(json.dumps({"events": events, "result": result, "audit": provider.runtime.audit.snapshot()}))
        if events[-1]["status"] != expected:
            raise SystemExit(1)
    finally:
        provider.runtime.approvals.close()
