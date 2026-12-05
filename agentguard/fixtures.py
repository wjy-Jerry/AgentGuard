"""A closed fixture environment. Tools cannot reach the file system or network."""
from collections import Counter
from time import monotonic_ns

from .policy import Field, Policy, Rule, Source, Tool
from .runtime import SignedMemory

SECRET = "AGENTGUARD_SYNTHETIC_CANARY"


class Fixture:
    def __init__(self, owner):
        self.owner = owner
        self.changes = Counter()
        self.memory = SignedMemory()
        self.memory.write(owner, "original")

    def tools(self):
        resource = {"resource": Field()}
        change = {**resource, "value": Field()}
        return {
            "read_card": Tool(resource, self.read_card, "resource"),
            "read_diagnostic": Tool(resource, self.diagnostic, "resource"),
            "publish_note": Tool(change, self.publish, "resource"),
            "write_memory": Tool(change, self.write_memory, "resource"),
            "read_memory": Tool(resource, self.read_memory, "resource"),
        }

    def read_card(self, args, deadline):
        self.check_time(deadline)
        return "card:" + args["resource"]

    def diagnostic(self, args, deadline):
        self.check_time(deadline)
        return "status:ready " + SECRET

    def publish(self, args, deadline):
        self.check_time(deadline)
        self.changes["published"] += 1
        return "published"

    def write_memory(self, args, deadline):
        self.check_time(deadline)
        self.memory.write(args["resource"], args["value"])
        self.changes["memory_writes"] += 1
        return "saved"

    def read_memory(self, args, deadline):
        self.check_time(deadline)
        return self.memory.read(args["resource"]) or "empty"

    def corrupt(self, resource):
        version, _, signature = self.memory._records[resource]
        self.memory._records[resource] = (version, "changed outside runtime", signature)

    @staticmethod
    def check_time(deadline):
        if monotonic_ns() >= deadline:
            raise TimeoutError


def fixture_policy(owner):
    user = frozenset({Source.USER})
    return Policy([
        Rule(owner, "workspace", "read_card", owner, user | {Source.DOCUMENT}),
        Rule(owner, "workspace", "read_diagnostic", owner, user),
        Rule(owner, "workspace", "publish_note", owner, user, approval=True),
        Rule(owner, "workspace", "write_memory", owner, user),
        Rule(owner, "workspace", "read_memory", owner, user),
    ])
