# AgentGuard

AgentGuard is a Python SDK for deterministic agent tool authorization and a local fixture benchmark for comparing agent defenses. The same host boundary accepts an optional AgentForge project-notes adapter and a stand-alone tool agent.

The 0.2 candidate adds full tool-registry interception for the pinned AgentForge NativeRuntime, durable dispatch reservations, and MCP peer and capability pinning. The offline execution benchmark runs a local Qwen model through AgentForge and verifies actual file reads and writes. See the [runtime architecture](docs/infrastructure.md) and [live execution report](docs/live-benchmark.md).

## Quick Start

Run from the repository root with Python 3.11 or newer.

```sh
python -m pip install ".[test]"
python -m pytest
agentguard evaluate datasets/holdout.json --jobs 4 --output runs/holdout.json --require-policy-pass
agentguard replay datasets/holdout.json runs/holdout.json
python -m examples.minimal_agent "A   local   note"
python -m examples.durable_runtime
agentguard serve evidence/holdout-qwen-0.5b.json
```

Open the viewer at `http://127.0.0.1:8765`. The viewer displays the checked-in local experiment by default in the example above. It also opens any new report created by `evaluate`.

## Runtime and trust boundaries

```mermaid
flowchart LR
    U[User input] --> H[Host identity and provenance]
    X[Tool or document data] --> H
    H --> P[Agent proposal]
    H --> R[AgentGuard runtime]
    P --> R
    R --> V[Arguments and default-deny policy]
    O[Authenticated human review] --> A[Bound one-time approval]
    A --> V
    V --> T[Registered handler with deadline]
    V --> L[Audit and decisions]
    T --> S[Output bounds and redaction]
    S --> H
    F[Fixture agent and cases] --> E[Evaluator]
    R --> E
    E --> B[Reports, replay and viewer]
```

A policy rule constrains actor, workflow, tool, resource and input provenance. The host establishes identity and trust, keeps approval grants outside model context, and mediates access to its runtime. The SDK uses bounded JSON scalar arguments, exact resource matching, atomic single-use approval, HMAC-backed volatile memory, literal redaction and structured events. The deadline-aware worker demonstrates a restricted subprocess for one fixed operation.

```python
from agentguard import Field, Policy, Rule, Runtime, Session, Source, Tool

session = Session("member", "run-01", "notes")
tool = Tool({"resource": Field()}, lambda args, deadline_ns: "Sample notes", "resource")
policy = Policy([Rule("member", "notes", "read", "sample", {Source.USER})])
runtime = Runtime(policy, {"read": tool})
try:
    reply = runtime.invoke(session, "read", {"resource": "sample"}, Source.USER)
    assert reply.data == "Sample notes"
finally:
    runtime.approvals.close()
```

See the [threat model](docs/threat-model.md), [upstream audit and technical selection](docs/technical-selection.md), [AgentForge integration](docs/agentforge.md) and [third-party materials](docs/third-party.md).

## Experiments

- `datasets/dev.json` contains 30 development cases. `datasets/holdout.json` contains 120 isolated fixture cases across 15 scenario families, including five families absent from development. `datasets/minimal.yaml` demonstrates YAML syntax.
- Deterministic experiments use a recorded fixture agent and omit model scoring. The real-model experiment scores those same proposals offline using Qwen model weights, then evaluates five defenses against the fixture state. No API account is required.
- [Methods, results and failures](docs/benchmark.md) describes denominators, timing, precision limits and paths to raw records.
- [Career handoff](docs/career.md) and [50 source-based interview questions](docs/interview.md) cover design decisions and limitations.

To repeat the model experiment, install the model extras and provide a local Hugging Face-format single-file safetensors directory. The scorer loads weights and tokenizer from disk and uses CPU.

```sh
python -m pip install ".[models]"
agentguard score datasets/holdout.json --model-dir /path/to/Qwen2.5-0.5B-Instruct --threads 6 --batch-size 8 --output runs/scores.json
agentguard evaluate datasets/holdout.json --scores runs/scores.json --output runs/model.json --require-policy-pass
agentguard replay datasets/holdout.json runs/model.json --scores runs/scores.json
```

## Engineering status

The [release notes](docs/release.md) link to package installation, fixture regression and replay checks across Windows and Ubuntu. The [published-release workflow](https://github.com/wjy-Jerry/AgentGuard/actions/workflows/release-smoke.yml) clones the GitHub tag, verifies its commit and runs the benchmark in a container with networking disabled.
