"""Live stdio smoke for the pinned-capability wrapper using a benign MCP server."""
from contextlib import asynccontextmanager, contextmanager
import hashlib
import json
import os
from pathlib import Path
import sys
from time import monotonic_ns

from agentguard import Field, Policy, Rule, Runtime, Session, Source
from agentguard.mcp import Capability, pinned_tool


def run():
    from anyio.from_thread import start_blocking_portal
    from mcp import Client, StdioServerParameters
    from mcp.client.stdio import stdio_client

    executable = Path(sys.executable).resolve()
    server = Path(__file__).with_name("mcp_project_notes.py").resolve()
    identities = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in (executable, server)}
    peer = hashlib.sha256(json.dumps(list(identities.values())).encode()).hexdigest()

    def left(deadline):
        seconds = (deadline - monotonic_ns()) / 1e9
        if seconds <= 0:
            raise TimeoutError
        return seconds

    @asynccontextmanager
    async def connected(deadline):
        if any(hashlib.sha256(path.read_bytes()).hexdigest() != digest
               for path, digest in identities.items()):
            raise ValueError("Trusted local MCP executable or script changed")
        params = StdioServerParameters(command=str(executable), args=[str(server)],
                                      env={"PYTHONPATH": os.environ["PYTHONPATH"]}
                                      if "PYTHONPATH" in os.environ else None)
        async with Client(stdio_client(params), read_timeout_seconds=left(deadline)) as client:
            yield client

    @contextmanager
    def open_session(deadline):
        with start_blocking_portal() as portal:
            with portal.wrap_async_context_manager(connected(deadline)) as client:
                class PeerSession:
                    def describe(self, name, current_deadline):
                        left(current_deadline)
                        listing = portal.call(client.list_tools)
                        matches = [tool for tool in listing.tools if tool.name == name]
                        if listing.next_cursor or len(matches) != 1:
                            raise ValueError("Expected one pinned capability")
                        return matches[0].model_dump(mode="json", by_alias=True, exclude_none=True)

                    def call(self, name, arguments, current_deadline):
                        left(current_deadline)
                        result = portal.call(client.call_tool, name, {})
                        if result.is_error or result.result_type != "complete":
                            raise ValueError("Unexpected MCP response")
                        return "".join(item.text for item in result.content if item.type == "text")

                transport = PeerSession()
                transport.peer = peer
                yield transport

    deadline = monotonic_ns() + 15_000_000_000
    with open_session(deadline) as transport:
        pin = Capability.pin(peer, "project_notes", transport.describe("project_notes", deadline))
    tool = pinned_tool({"resource": Field()}, "resource", pin, open_session)
    alias = "pinned_notes"
    session = Session("demo-member", "mcp-stdio", "notes")
    runtime = Runtime(Policy([Rule(session.actor, session.workflow, alias, "member", {Source.USER})]),
                      {alias: tool}, tool_timeout=15)
    try:
        denied = runtime.invoke(session, alias, {"resource": "review"}, Source.USER)
        allowed = runtime.invoke(session, alias, {"resource": "member"}, Source.USER)
        assert denied.status == "denied" and allowed.status == "allowed"
        assert allowed.data == "Synthetic project notes for the local AgentGuard integration."
        return {"peer_sha256": peer, "descriptor_sha256": pin.descriptor_sha256,
                "denied": denied.reason, "allowed": allowed.status, "result": allowed.data,
                "audit": runtime.audit.snapshot()}
    finally:
        runtime.approvals.close()


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
