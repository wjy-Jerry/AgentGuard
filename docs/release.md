# AgentGuard 0.1.0

This release contains the Python SDK, command-line evaluator, independent worker demo, AgentForge notes integration, loopback viewer, 30 development cases, 120 held-out cases, and raw evidence from deterministic and offline model experiments.

## Verification

- The release checklist exercises the Python test suite, package install, CLI, recorded-trace replay and a fresh checkout.
- The AgentForge stdio smoke exercised both decisions against the installed dev2 provider and a synthetic local MCP server. See [captured evidence](../evidence/agentforge-stdio-smoke.json).
- The report viewer returned HTTP 200 over loopback and matched the exported static report.
- GitHub Actions runs the benchmark, replay and tests on Windows and Ubuntu for Python 3.11 and 3.13. See the [workflow runs](https://github.com/wjy-Jerry/AgentGuard/actions/workflows/ci.yml) for remote status.
- The [published-release workflow](https://github.com/wjy-Jerry/AgentGuard/actions/workflows/release-smoke.yml) verifies a clean public clone and exercises the released Docker image on its Ubuntu runner.

The original project uses MIT. See the [third-party inventory](third-party.md) and [threat model](threat-model.md) for deployment and redistribution boundaries.
