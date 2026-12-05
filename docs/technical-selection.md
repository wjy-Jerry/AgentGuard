# Technical selection and upstream audit

## Local source and reuse

This is a read-only source audit of the security and evaluation paths. It covers source structure, selected implementation and test contracts, and the adapter seam. The upstream suites and service deployments were outside this run.

| Snapshot | Source and test surfaces | Reuse decision |
| --- | --- | --- |
| Sentinel `40789368f1d52cd6e00aa9a656eb58c870ac10fd`, 85 tracked files | Java/Maven SAST pipeline. `application/Pipeline.java` orchestrates scan, triage, proposal and verification. `review/ReviewCommand.java` carries the audit and expected revision. `DecisionRecord.java` captures the resulting revision. `ProjectScanner.java` consumes scanner artifacts. `PipelineContractsTest.java`, `LocalReviewServerTest.java`, scanner parser tests and the seeded Java fixture cover different stages. | Adopt the revision-binding and staged-verification design principle. AgentGuard binds approvals to a canonical dispatch digest. Source scanners, patch application and existing fixture code stay in Sentinel. |
| AgentForge `89c1a249210355c286eece2344d2c5ed4ea1c7f7`, dev2 source export with 261 entries and 61 top-level test modules | `harness/tools.py` validates source operations, `sandbox.py` has fixture and Docker executors, and `repository_sandbox.py` snapshots candidate workspaces. `mcp_tools.py` restricts the project-notes tool's shape and return size. `mcp_registry.py` pins operator-declared schemas. `experience_policy.py` carries memory provenance. `trace_replay.py` separates recorded responses and comparison. Representative suites cover runtime audit, repository sandbox, MCP and evaluation. | The optional notes adapter imports AgentForge's existing provider from the installation. Keep repository-execution and test-generation code outside the fixture benchmark. Adapt to other AgentForge ports only when the host can mediate all side effects. |

The reviewed Sentinel checkout and AgentForge export did not contain a top-level license clearing public redistribution. The tree includes original AgentGuard code, an optional import at integration time, original synthetic fixtures, and source references. Public redistribution of upstream source requires authorization from each relevant rights holder.

## Evidence and selection

| Source | Reviewed surface | Decision |
| --- | --- | --- |
| [OWASP LLM Top 10](https://genai.owasp.org/llm-top-10/) | LLM01 prompt injection, LLM02 information disclosure, LLM05 improper output handling and LLM06 excessive agency | Treat model proposals as data. Enforce permission and argument boundaries before dispatch. |
| [OWASP Agentic Applications Top 10](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/) | Agent goals, tool misuse, privilege, memory and oversight risks | Scope authorization to actor, workflow, tool, resource and provenance. Keep approval and memory integrity under host control. |
| [AgentDojo paper](https://arxiv.org/abs/2406.13352), [task-suite source](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/task_suite/task_suite.py) | Tool-return trust boundary, separate utility and security goals, stateful environments | Score committed fixture effects and benign utility on the same defense arms. The synthetic suite uses its own data and does not claim benchmark equivalence. |
| [Inspect AI](https://inspect.aisi.org.uk/), [scorer contract](https://github.com/UKGovernmentBEIS/inspect_ai/blob/main/src/inspect_ai/scorer/_scorer.py) | Independent task state and scorer, execution records, configurable sandboxes and approvers | Keep runtime authorization independent from scoring. Inspect is a candidate for richer cross-model task orchestration after the local contract stabilizes. |
| [Promptfoo assertions](https://www.promptfoo.dev/docs/configuration/expected-outputs/), [assertions source](https://github.com/promptfoo/promptfoo/blob/main/src/assertions/index.ts) | Declarative configurations and deterministic/model assertions | Adopt explicit expected state and outcomes. The project uses a compact versioned Python runner because the observable boundary is Python dispatch and fixture state. |
| [Garak reference](https://reference.garak.ai/en/latest/), [detector interface](https://github.com/NVIDIA/garak/blob/main/garak/detectors/base.py) | Probe and output-detector separation | Keep detector experiments pluggable and measure whether they improve the final state. AgentGuard's fixture benchmark uses closed, prerecorded proposals. |
| [MCP security best practices](https://modelcontextprotocol.io/docs/2025-11-25/tutorials/security/security_best_practices) | Server trust, token handling and scope minimization | The host pins the server identity, remote tool, authenticated transport and deadline. All results return with tool provenance. Full OAuth client, dynamic discovery and token brokering are outside the SDK. |

## Design tradeoffs

The SDK uses exact rules and a bounded scalar tool schema. It fits hosts that have fixed resource identifiers and know the request's provenance. Hierarchical resources or compound conditions call for a stronger policy language and a separate policy-version review. SQLite gives atomic single-use approval with a compact operational footprint. Durable shared state and a cross-service idempotency key belong to the deployment integration. Signed memory verifies local integrity and detects record rollback against its retained version table. A compromised process can reach both the key and version table.

Reference implementations are useful for extending the project once the measurements require them. Default installation needs only Python and PyYAML. Model inference dependencies are optional, and the viewer uses the standard library.
