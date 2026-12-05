"""A stand-alone tool agent with a trusted, explicit user intent menu."""
from agentguard import Field, Policy, Rule, Runtime, Session, Source, Tool
from agentguard.worker import normalize_text


def run_demo(text):
    session = Session("demo-member", "local-demo", "normalize")
    tool = Tool({"resource": Field(), "text": Field()}, normalize_text, "resource")
    rules = [Rule(session.actor, session.workflow, "normalize", session.actor, {Source.USER})]
    runtime = Runtime(Policy(rules), {"normalize": tool}, tool_timeout=2)
    try:
        arguments = {"resource": session.actor, "text": text}
        allowed = runtime.invoke(session, "normalize", arguments, Source.USER)
        rejected = runtime.invoke(session, "normalize", arguments, Source.DOCUMENT)
        return allowed, rejected, runtime.audit.snapshot()
    finally:
        runtime.approvals.close()


if __name__ == "__main__":
    import json
    import sys
    from dataclasses import asdict

    allowed, rejected, events = run_demo(" ".join(sys.argv[1:]) or "A   local   note")
    print(json.dumps({"user": asdict(allowed), "document": asdict(rejected), "audit": events}, indent=2))
