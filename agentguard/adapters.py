"""Port adapters for trusted hosts and an authenticated MCP client."""

from .policy import Source, Tool


def mcp_tool(fields, resource_field, server, remote_tool, client):
    """Bind transport identity in host code and keep remote content tool-sourced.

    The client must authenticate the expected server and enforce its deadline.
    Its signature is call_tool(server_id, tool_name, arguments, deadline_ns).
    """
    def call(arguments, deadline):
        return client.call_tool(server, remote_tool, arguments, deadline)

    return Tool(fields, call, resource_field)


class AgentForgeProjectNotes:
    """Guard the context-provider boundary of AgentForge's get_project_context."""

    def __init__(self, runtime, session, tool_name, resource):
        self.runtime = runtime
        self.session = session
        self.tool_name = tool_name
        self.resource = resource

    def __call__(self, *, emit, deadline=None):
        from time import monotonic, monotonic_ns
        if deadline is not None and deadline <= monotonic():
            emit("agentguard_project_notes", {"status": "deadline_elapsed"})
            return None
        budget = None if deadline is None else monotonic_ns() + int((deadline - monotonic()) * 1e9)
        reply = self.runtime.invoke(
            self.session, self.tool_name, {"resource": self.resource}, Source.HOST, deadline_ns=budget
        )
        if deadline is not None and deadline <= monotonic():
            emit("agentguard_project_notes", {"status": "deadline_elapsed"})
            return None
        emit("agentguard_project_notes", {"status": reply.status, "source": reply.source.value})
        return reply.data if reply.status == "allowed" else None
