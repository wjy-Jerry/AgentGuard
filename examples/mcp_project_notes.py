"""Benign local MCP server for the AgentForge integration smoke."""
import asyncio

from mcp.server import MCPServer
from mcp.types import ToolAnnotations


server = MCPServer("agentguard-local-notes")


@server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
             structured_output=False)
def project_notes() -> str:
    return "Synthetic project notes for the local AgentGuard integration."


if __name__ == "__main__":
    asyncio.run(server.run_stdio_async())
