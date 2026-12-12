# Agent security infrastructure

## Audit of the v0.1.0 entry points

| Surface | Existing implementation | Candidate change |
| --- | --- | --- |
| `runtime.py` | Scalar preflight, exactly scoped policy, expiring SQLite grants, in-process concurrency and bounded audit | Reuses validation and dispatch. Binds grants to request IDs and registered tool revisions. Adds durable admission, deduplication and shared dispatch quota when configured. |
| `policy.py` | Exact actor, workflow, tool, resource and provenance tuples | Keeps exact matching and defaults. Adds a host-owned revision to the registered tool. |
| `adapters.py` | MCP callback binding and optional AgentForge planner-notes bridge | Retains the v0.1 API. Adds a distinct full registry bridge for the pinned NativeRuntime and checked MCP capability wrapper. |
| `evaluation.py` | Static fixture proposals and classification replay | Preserved for regression. The live runner uses native AgentForge calls, real model inference and files with separate reports. |
| `worker.py` | Fixed bounded subprocess with process timeout | Reused for timeout verification. Trusted inline handlers still receive a deadline and are responsible for safe cancellation and transactions. |
| AgentForge | dev2 NativeRuntime owns proposal validation, context, model and tool budgets, writes, approval and SQLite checkpoints. Its adaptive repair and repository paths have separate execution gates. | The fixed-version adapter builds every NativeRuntime tool wrapper and preserves its checkpoints and write workflow. The frozen AgentForge checkout remains untouched. |

## Architecture

```mermaid
flowchart LR
    Host["Trusted host identity and workflow"] --> Bound["Bound native run"]
    Provider["Trusted model client"] --> Native["Pinned AgentForge NativeRuntime"]
    Model["Untrusted model proposal"] --> Provider
    Bound --> Native
    Native --> Checkpoint["Native SQLite checkpoint"]
    Native --> Dispatch["AgentGuard tool wrapper"]
    Operator["Authenticated reviewer"] --> Grant["Exact one-time approval"]
    Grant --> Dispatch
    Dispatch --> Gate["Schema, resource, provenance and policy"]
    Gate --> SQLite["Durable reservation and audit"]
    Gate --> Handler["Bound local tool or pinned MCP capability"]
    Handler --> Output["Bounded tool-origin response"]
    Output --> Native
```

The host authenticates the caller and creates an opaque `Session` and starting provenance. The model platform's Python transport, checkpoint, runtime, handlers and registries execute trusted host code. Model payloads cannot set the principal, run, workflow, provenance, approval grant or request ID. The native checkpoint namespace binds the actor, workflow, logical run and starting provenance. The native action ID comes from that checkpoint. A tool response or external context in the checkpoint makes later proposals conservatively tool- or document-sourced, respectively. This is a coarse run-level taint. It can deny a legitimate later write if the host's rule omits tool provenance. Use a new logical run after changing a principal's entitlements.

Register the entire native tool catalog through `NativeBoundary.bind`, annotate every effectful tool in `writes`, and configure approval-required rules for eligible writes. The host presents the pending tool and canonical arguments to the authenticated reviewer. It calls `boundary.approve(checkpoint, reviewed_action_id)` and resumes the same native run with the returned decision. The wrapper also requires the matching AgentGuard grant for writes. Restart while waiting requires a fresh review if the host did not persist its transient grant reference. A pending dispatched write is treated as having an unknown outcome. AgentForge's planner-notes and repository-repair flows retain their original entry points. The complete interposition described here applies to the pinned native registry.

The SDK binding was tested with AgentForge `2.0.0.dev2`, `89c1a249210355c286eece2344d2c5ed4ea1c7f7`. It checks the version and SHA-256 of the two native SDK files before using the port. Install the already-authorized distribution in an isolated environment. The repository distributes only the adapter.

## MCP identity and capability change

`pinned_tool` matches the transport-verified peer identity and the SHA-256 digest of the full named descriptor on the same session. Replacing a registered revision also invalidates outstanding approval bindings. Policy and argument checks run before opening transport. Only the authenticated transport is authoritative for identity. MCP annotations and server-provided identity text are inputs to policy review. The local smoke pins the Python binary and fixture script under a trusted filesystem and uses actual MCP stdio. A remote host must supply certificate or equivalent authenticated transport identity and enforce I/O deadlines. The remote service must remain trusted during the describe-to-call interval. MCP does not supply atomic catalog verification and execution through this adapter.

## Crash and timeout semantics

`SQLiteAudit` atomically records the request reservation and dispatch observation before the handler. The quota and uniqueness key use the authenticated actor and run. Callers must reuse the same stable request ID for retries. The runtime claims approval and dispatch in separate transactions. A failed or delayed reservation can consume an approval without performing work. A fault after the effect can leave a durable dispatch with outcome `unknown`. The runtime never transparently retries that request. A service-level idempotency key and reconciliation are required for uncertain external effects.

Use `snapshot(run, after=..., limit=...)` for paginated observations and `dispatch_report(run, policy)` to compare each recorded dispatch's scope against a supplied policy revision. The replay does no tool I/O, covers the recorded dispatch inputs and reports missing completion. It does not reconstruct rejected argument payloads, prove the remote effect, or re-issue approval. SQLite storage must remain on a trusted local volume. Resource IDs and run IDs should be opaque. Dispatch and grant storage growth require an operator retention strategy aware of deduplication and audit retention.

The semaphore is per runtime instance. The SQLite quota is shared across processes that use the same database and budget configuration. Native SDK budgets bound steps, model calls, tokens, tool attempts and wall time. The SDK withholds late results. The fixed worker applies an actual subprocess deadline. Arbitrary Python callbacks can block or finish external side effects after a deadline. OS-level sandboxing and process quotas are deployment responsibilities.

Run `python -m examples.durable_runtime` for the standalone effect and trace demo. Run `python -m examples.mcp_pinned_smoke` with `mcp==2.3.0` for the live stdio demonstration.
