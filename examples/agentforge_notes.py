"""Compose AgentGuard with the installed AgentForge project-notes provider."""
from time import monotonic, monotonic_ns

from agentguard import Field, Policy, Rule, Runtime, Session, Source, Tool
from agentguard.adapters import AgentForgeProjectNotes


def build_provider(session, resource, *, emit, enabled):
    from harness.mcp_tools import get_project_context

    def call(_, deadline_ns):
        deadline = monotonic() + (deadline_ns - monotonic_ns()) / 1e9
        return get_project_context(emit=emit, deadline=deadline) or ""

    name = "mcp.project_notes"
    tool = Tool({"resource": Field()}, call, "resource")
    rules = [Rule(session.actor, session.workflow, name, resource, {Source.HOST})] if enabled else []
    runtime = Runtime(Policy(rules), {name: tool})
    return AgentForgeProjectNotes(runtime, session, name, resource)


if __name__ == "__main__":
    import json

    events = []

    def emit(event, detail):
        events.append({"event": event, **detail})

    provider = build_provider(Session("member", "notes-demo", "plan"), "notes", emit=emit, enabled=False)
    try:
        assert provider(emit=emit) is None
        assert events == [{"event": "agentguard_project_notes", "status": "denied", "source": "tool"}]
        print(json.dumps(events))
    finally:
        provider.runtime.approvals.close()
