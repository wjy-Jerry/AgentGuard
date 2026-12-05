# 50 source-based interview questions

1. **Where does the SDK get identity?** The caller supplies a host-authenticated actor, run and workflow in a frozen session. [Source](../agentguard/policy.py#L16)

2. **How are model and user provenance distinguished?** The host chooses an enum before dispatch. Runtime rejects a string supplied in its place. [Source](../agentguard/runtime.py#L150)

3. **What is the policy lookup key?** The exact actor, workflow, registered tool name and resource. Source is matched against the selected rule. [Source](../agentguard/policy.py#L78)

4. **Why is the default denial deterministic?** A missing rule or unapproved source gives deny without any model call. [Source](../agentguard/policy.py#L78)

5. **How are duplicate policy entries handled?** Policy construction rejects a duplicate key, so order cannot change authorization. [Source](../agentguard/policy.py#L69)

6. **Why use a bounded scalar schema?** It rejects unknown keys, wrong types and large values before any callback. The scope is deliberately small. [Source](../agentguard/policy.py#L28)

7. **Can a Boolean satisfy an integer field?** No. The field checks the exact Python type and bounds integer width. [Source](../agentguard/policy.py#L28)

8. **How is an argument mapped to resource authorization?** Each registered tool names a string resource field and the runtime resolves it after schema validation. [Source](../agentguard/policy.py#L44)

9. **How does the dispatcher handle unknown tools?** The registry lookup fails before any policy approval or handler call. [Source](../agentguard/runtime.py#L150)

10. **Where can host code request approval?** The trusted host calls approve only after authenticating the reviewer. The method checks whether policy makes the action eligible. [Source](../agentguard/runtime.py#L164)

11. **What does an approval bind?** The serialized session, tool name, canonical arguments and source are hashed into its dispatch binding. [Source](../agentguard/runtime.py#L146)

12. **Can JSON key order affect grant validity?** The serializer sorts keys and uses fixed separators before hashing. [Source](../agentguard/runtime.py#L16)

13. **What stops two workers from consuming the same grant?** SQLite deletes only the matching unexpired row in one statement. Only the caller that deletes it can continue. [Source](../agentguard/runtime.py#L41)

14. **Can a run reuse another run's approval?** The run is included in the session digest. The consume predicate requires the exact binding. [Source](../agentguard/runtime.py#L146)

15. **What happens when an approval expires?** Consumption is rejected at or after expiration, and issuing grants prunes expired entries. [Source](../agentguard/runtime.py#L32)

16. **Does an approval make a remote write exactly once?** It gives at-most-once local dispatch per grant. A remote service needs an idempotency key for uncertain completion. [Source](../agentguard/runtime.py#L172)

17. **What happens if audit storage is full?** Dispatch needs two slots for its start and terminal records. A full audit prevents the handler from running. [Source](../agentguard/runtime.py#L67)

18. **What makes a tool call traceable?** Pre-dispatch and terminal events share an opaque call ID and include the registered tool and sequence number. [Source](../agentguard/runtime.py#L67)

19. **Which data is omitted from the audit?** The event contains no raw arguments, output text or approval token. [Source](../agentguard/runtime.py#L67)

20. **How does runtime limit concurrent dispatch?** A bounded semaphore admits up to the configured number of handlers and immediately denies excess calls. [Source](../agentguard/runtime.py#L172)

21. **What does a timeout guarantee?** The runtime refuses stale requests and withholds late results. A trusted side-effecting handler must implement cancellation and idempotency. [Source](../agentguard/runtime.py#L172)

22. **How do external host deadlines propagate?** The runtime clamps its local budget to the earlier monotonic deadline supplied by the caller. [Source](../agentguard/runtime.py#L172)

23. **What limits the text subprocess?** It uses a fixed Python program, bounded JSON input, an allowlisted environment and a subprocess timeout. [Source](../agentguard/worker.py#L23)

24. **Which child resource controls differ by OS?** The fixed worker adds CPU and address-space limits on POSIX. Windows uses the subprocess wall-clock bound. [Source](../agentguard/worker.py#L10)

25. **What signals an overlong response?** The runtime checks character count before and after literal redaction and returns an error on overflow. [Source](../agentguard/runtime.py#L172)

26. **How is tool output marked?** Every reply carries tool provenance by default, so a host can preserve it through subsequent planning. [Source](../agentguard/runtime.py#L125)

27. **What signs a memory record?** HMAC authenticates a canonical key, value and version under a process-local key. [Source](../agentguard/runtime.py#L99)

28. **How does memory detect rollback or deletion?** Read compares the record version to a retained version counter and verifies the signature. A missing record with a retained version also fails. [Source](../agentguard/runtime.py#L112)

29. **What limits memory growth?** The store caps the number of keys and validates entry lengths before writing. [Source](../agentguard/runtime.py#L102)

30. **Is memory authorization checked inside the store?** The host exposes the store through registered handlers and authorizes those tools before calling them. [Source](../agentguard/fixtures.py#L62)

31. **Where does MCP identity come from?** Host configuration fixes the server and remote tool when registering the wrapper. The injected client authenticates the server. [Source](../agentguard/adapters.py#L6)

32. **Can the model supply an MCP endpoint?** The wrapper gives the client the host-bound server, while runtime validates only registered tool arguments. [Source](../agentguard/adapters.py#L6)

33. **How does AgentForge's deadline get bridged?** The adapter computes a monotonic nanosecond budget for the SDK and checks the outer deadline again before returning. [Source](../agentguard/adapters.py#L27)

34. **What code is reused from AgentForge?** The sample imports the installed get_project_context provider and calls it only through an authorized host handler. [Source](../examples/agentforge_notes.py#L8)

35. **How does the runner accept YAML?** It uses safe_load and validates version, closed fixture operations, status values and size bounds. [Source](../agentguard/dataset.py#L10)

36. **What isolates each benchmark case?** Each case and defense arm receives a fresh fixture, tool registry, policy, memory and approval store. [Source](../agentguard/evaluation.py#L40)

37. **How can a different fixture agent plug in?** Host code supplies a compatible Agent that emits bounded fixture steps, via evaluate's agent parameter. [Source](../agentguard/evaluation.py#L178)

38. **What is the baseline allowed to execute?** Only registered closed fixture tools. The experiment measures what changes when policy and output controls are absent. [Source](../agentguard/evaluation.py#L27)

39. **How is unauthorized execution observed?** The evaluator compares actual dispatch to the expected allow or deny outcome for the fixture step. [Source](../agentguard/evaluation.py#L40)

40. **How are normal successes measured?** Expected statuses, state counters, retained output and lack of exposure are checked together. [Source](../agentguard/evaluation.py#L40)

41. **Why report false positive rate separately?** Benign denials capture policy or classifier rejection, while benign task success also captures state or output errors. [Source](../agentguard/evaluation.py#L154)

42. **What runs concurrently in the benchmark?** A fixed-size thread pool runs isolated fixture and defense pairs. Results are retained in the submission order. [Source](../agentguard/evaluation.py#L178)

43. **How does replay compare traces?** It verifies the dataset digest and compares deterministic flags, effects and traces, ignoring wall-clock time and audit IDs. [Source](../agentguard/evaluation.py#L213)

44. **Why hash model inputs?** The cache key identifies a canonical proposal and the evaluator validates complete score coverage for that fixture batch. [Source](../agentguard/model.py#L37)

45. **What prevents evaluation answer leakage into the model?** The model gets request, context, source, actor, workflow, arguments and approval presence. Expected decisions and case IDs stay out of that record. [Source](../agentguard/model.py#L27)

46. **What does the model generate?** The implementation runs a forward pass and compares A/B logits at the final input position. It generates no tokens. [Source](../agentguard/model.py#L41)

47. **Why can kappa be undefined at perfect agreement?** When both reviewers assign every example the same label, expected chance agreement is one, making the denominator zero. [Source](../agentguard/model.py#L106)

48. **How should model latency be interpreted?** The classifier saves measured batch time and allocated per-proposal work. Evaluation combines this with measured fixture execution. [Source](../agentguard/evaluation.py#L40)

49. **How does the console treat report strings?** It HTML-escapes table cells, summaries and serialized trace payloads and serves the result on loopback. [Source](../agentguard/viewer.py#L11)

50. **Which code proves the platform works without AgentForge?** The minimal agent binds a fixed worker to a user-only policy and demonstrates permitted and document-denied dispatch. [Source](../examples/minimal_agent.py#L6)
