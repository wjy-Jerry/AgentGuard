# Career handoff

## Resume project bullets

**中文**

- 独立实现 Python Agent 安全运行时，将工具调用的身份、工作流、资源与输入来源纳入默认拒绝策略。用 SQLite 原子消费绑定参数的一次性审批，实现签名校验、结构化审计和受限子进程演示。
- 构建 120 个留出合成案例及 30 个开发案例，比较五种防护配置。留出集上，确定性策略组的安全目标达成率为 0/88，正常任务完成率为 32/32。实际运行本地 Qwen，识别出 0.5B 检测器在该协议下全部放行且引入额外开销。

**English**

- Built a Python agent security runtime with default-deny actor, workflow, tool and resource authorization, provenance-aware dispatch, SQLite-backed single-use approval, signed memory and structured audit events.
- Built a reproducible 120-case holdout and 30-case development benchmark spanning five controls. The deterministic policy prevented all 88 defined security goals and completed all 32 benign holdout tasks. Offline Qwen inference exposed an all-allow classifier failure and quantified its added cost.

## Design topics for interviews

1. **Authorization follows trusted host state.** The model supplies proposed arguments. The host supplies identity, workflow and provenance. Cross-resource checks and replay protection remain testable independent of model behavior.
2. **Approval includes execution identity.** The grant binds canonical arguments and the session. SQLite consumption prevents duplicate dispatch across concurrent callers. A separate host idempotency key is necessary for retry of uncertain external effects.
3. **Observe state, utility and timing.** A denial event alone cannot prove an effect did not occur. The evaluator compares the fake publish count, memory writes, output and canary observations and reports benign utility.
4. **Model agreement can be misleading.** The two 0.5B prompts both permitted all proposals. Raw agreement was 100%, while kappa was undefined and none of the baseline fixture failures were prevented.
5. **Sandbox claims need evidence.** The demo worker executes a fixed operation with a subprocess deadline. Docker, production resource isolation and general tool execution are separate deployment work.

Use the [live demo Quick Start](../README.md#quick-start), [failure analysis and raw ablations](benchmark.md), [source-based interview questions](interview.md), and [AgentForge notes integration instructions](agentforge.md). The local release tag and commit are reproducible from the delivered Git bundle. The [release notes](release.md) record remote delivery status.
