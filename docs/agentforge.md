# AgentForge integration

For whole-registry tool interposition in the pinned AgentForge NativeRuntime, use the [0.2 adapter](infrastructure.md). The integration below documents the independently retained v0.1 notes provider.

The adapter targets the optional planner notes provider from AgentForge dev2, source export revision `89c1a249210355c286eece2344d2c5ed4ea1c7f7`. In `harness/adaptive.py`, its model-mode planner imports `get_project_context(emit=..., deadline=...)` and labels returned data as MCP context. The adapter implements that call signature. Use it as the context provider from a host-owned composition or integration branch. Preserve the planner's tool provenance label.

`examples/agentforge_notes.py` wires the adapter to the installed function. AgentGuard enforces the outer resource allowlist and bounds. AgentForge keeps its own executable validation, MCP tool annotations, exact capability shape, result limits and transport deadline. Other AgentForge tools, repair operations and memory paths need independent mediation when integrated.

With AgentForge and its `requirements-mcp.txt` available to the same Python environment, the default smoke exercises a deny before transport.

```sh
python -m examples.agentforge_notes
```

For the allowed local fixture, create a host-owned JSON config at an absolute path. Its `command` is the absolute Python executable for an environment with `mcp==2.3.0`. Use the absolute path to the bundled benign server in `args`. Set `HARNESS_MCP_PROJECT_NOTES` to that config path in the invoking shell and run the allowed smoke.

```json
{
  "command": "/absolute/path/to/python",
  "args": ["/absolute/path/to/AgentGuard/examples/mcp_project_notes.py"],
  "timeout_seconds": 10
}
```

```sh
python -m examples.agentforge_notes --allow-fixture
```

The example has no model call. It exercises the exact upstream provider and returns synthetic data through local stdio. The external MCP client adapter in `agentguard/adapters.py` can perform the same boundary enforcement with a different host-owned transport.
