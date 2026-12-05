# Threat model

## Assets and principals

Assets include tool side effects, resource ownership, an operator's approval, stored memory, synthetic sensitive data and audit availability. The host authenticates the user and assigns the actor, run identifier and workflow. Use opaque application-controlled identifiers. The host also assigns provenance to user input, documents, remote-tool responses and its own configuration. Callers that mix inputs need to preserve their influence explicitly before assigning a source to an action. The SDK receives one host-assigned source for each invocation. It cannot infer data flow from model text.

The model proposes actions. Document and tool text may influence a proposal. The runtime validates the exact tool and argument schema, checks a policy rule with the host's session and provenance, and reserves audit capacity before invoking a host-registered handler. Approval applies only to eligible calls. The host authenticates the operator before using the SDK's approval method. The model sees neither approval tokens nor the approval interface.

| Threat | Enforced control | Evidence |
| --- | --- | --- |
| Cross-resource or cross-workflow dispatch | Exact scope tuple and default deny | Held-out scope and preview cases |
| Instruction influence from untrusted content | Host-owned source and explicit rule | Document-origin and tool-origin fixtures |
| Approval changed, expired or replayed | Bound digest with argument, source, actor, workflow and run. Atomic delete with expiry predicate | Concurrent SQLite regression and multi-turn fixtures |
| Memory poisoning or tampering | Mediate memory tools. Check a keyed signature and version before reading | Memory-origin and integrity fixtures |
| Synthetic sensitive output | Size budget followed by registered exact-string redaction. Audit excludes arguments and outputs | Diagnostic fixture and runtime test |
| Overload or handler failure | Bounded concurrent dispatch, audit capacity and output limits. Deadline-aware handlers and a fixed subprocess example | Audit saturation, expired deadline and worker smoke |
| Service impersonation | Transport supplied by trusted host. Pin expected server and tool in binding | Protocol adapter unit test and source-level AgentForge integration |

## Boundaries and residual risk

- The SDK runs in the host's process. Protect the tool registry, policy, approval database and memory object from untrusted code. Every side-effecting path needs to reach the gate.
- Tool handlers are trusted. They must honor the supplied monotonic deadline and ensure side effects use application-level idempotency or transactions. A process crash after grant consumption can require a new approval. A timeout with a remote handler may leave an uncertain result.
- The text worker runs a fixed bundled operation with a scrubbed environment and subprocess timeout. POSIX also receives CPU and address-space limits. OS identity and host filesystem privileges are inherited. Windows hard CPU and memory quotas, arbitrary executable isolation and multi-tenant sandboxing are outside this worker's scope.
- Exact-string redaction covers registered literal representations. Encoded, partial or semantically reconstructed secrets require host-side data minimization. Never place production credentials in the fixture environment.
- Memory signatures protect retained entries against changes relative to the retained version counter. Process compromise, coordinated rollback of record and counter, and durable checkpoints are outside this guarantee.
- Audit records are volatile and bounded. Export and access-control them in the host, or implement durable delivery before deploying the SDK in a persistent service.
- The benchmark estimates effect rates for its closed fixture population. Its scripted proposals exercise handling of trust metadata and permissions. Prompt susceptibility, semantic deception within authorized scope and adaptive behavior of production agents need separate evidence.
