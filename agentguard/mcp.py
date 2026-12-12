"""Pinned capability descriptors over a trusted, same-session transport."""
from dataclasses import dataclass
import hashlib
import hmac
from time import monotonic_ns

from .policy import Tool
from .runtime import canonical


@dataclass(frozen=True)
class Capability:
    peer: str
    name: str
    descriptor_sha256: str

    @classmethod
    def pin(cls, peer, name, descriptor):
        if (type(peer) is not str or not peer.isascii() or not 1 <= len(peer) <= 256
                or type(name) is not str or not 1 <= len(name) <= 128
                or type(descriptor) is not dict or descriptor.get("name") != name):
            raise ValueError("Expected a named capability and an authenticated peer ID")
        encoded = canonical(descriptor).encode()
        if len(encoded) > 32_768:
            raise ValueError("MCP capability descriptor exceeds the configured bound")
        return cls(peer, name, hashlib.sha256(encoded).hexdigest())

    @property
    def revision(self):
        return hashlib.sha256(canonical([self.peer, self.name, self.descriptor_sha256]).encode()).hexdigest()


def pinned_tool(fields, resource_field, pin, open_session):
    """The port supplies transport-verified peer identity and fresh descriptor lookup."""
    def invoke(arguments, deadline_ns):
        with open_session(deadline_ns) as session:
            if not hmac.compare_digest(session.peer, pin.peer):
                raise PermissionError("MCP peer identity changed")
            current = Capability.pin(session.peer, pin.name, session.describe(pin.name, deadline_ns))
            if not hmac.compare_digest(current.descriptor_sha256, pin.descriptor_sha256):
                raise PermissionError("MCP capability descriptor changed")
            if monotonic_ns() >= deadline_ns:
                raise TimeoutError
            return session.call(pin.name, arguments, deadline_ns)
    return Tool(fields, invoke, resource_field, revision=pin.revision)
