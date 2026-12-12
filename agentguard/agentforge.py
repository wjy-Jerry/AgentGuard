"""Adapter for every registered tool of the pinned AgentForge NativeRuntime."""
import hashlib
from importlib.metadata import version
from pathlib import Path
from threading import RLock
from time import monotonic_ns

from .policy import Session, Source
from .runtime import canonical

FORGE_VERSION = "2.0.0.dev2"
FORGE_REVISION = "89c1a249210355c286eece2344d2c5ed4ea1c7f7"
SOURCE_HASHES = {
    "sdk.py": "f3dde8ae6b0c62eab4cc81e537387b226ba91d590a82d731204fdcdf77487b8d",
    "runtime_store.py": "11507cef484bdd0c54ebe7129ac060615b2e74712affe4f5fd90d9090957de00",
}


def pinned_sdk():
    from harness import sdk

    if version("agentforge-local-harness") != FORGE_VERSION:
        raise ValueError("Unsupported AgentForge distribution version")
    for filename, expected in SOURCE_HASHES.items():
        text = Path(sdk.__file__).with_name(filename).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(text).hexdigest() != expected:
            raise ValueError(f"Unsupported AgentForge source revision: {filename}")
    return sdk


class NativeBoundary:
    """An authenticated host creates one boundary per run, outside the model port."""

    def __init__(self, runtime, session: Session, *, source: Source):
        if type(session) is not Session or type(source) is not Source:
            raise ValueError("Construct the boundary with host-authenticated identity and provenance")
        self._runtime = runtime
        self._session = session
        self._source = source
        scope = [session.actor, session.run, session.workflow, source.value]
        self._checkpoint_id = hashlib.sha256(canonical(scope).encode()).hexdigest()
        self._grants = {}
        self._lock = RLock()
        self._authorized_approvals = set()

    def bind(self, model, checkpoint, *, descriptions, writes=(), **options):
        sdk = pinned_sdk()
        if set(descriptions) != set(self._runtime.tools) or not set(writes) <= set(descriptions):
            raise ValueError("Native tool metadata must cover the full guarded registry")
        registry = {}
        for name, tool in self._runtime.tools.items():
            properties = {}
            for key, field in tool.fields.items():
                properties[key] = {"type": {str: "string", int: "integer", bool: "boolean"}[field.kind]}
                if field.kind is str:
                    properties[key]["maxLength"] = field.max_chars
                if field.choices:
                    properties[key]["enum"] = list(field.choices)
            schema = {"type": "object", "properties": properties, "required": sorted(properties),
                      "additionalProperties": False}
            registry[name] = sdk.Tool(self._validate(tool), self._dispatch(name, checkpoint, name in writes),
                                      "write" if name in writes else "read", descriptions[name], schema)
        revisions = [(name, tool.revision) for name, tool in sorted(self._runtime.tools.items())]
        registry_revision = hashlib.sha256(canonical(revisions).encode()).hexdigest()
        return sdk.NativeRuntime(model, registry, checkpoint,
                                 version=f"agentguard:{FORGE_REVISION}:{registry_revision}", **options)

    @staticmethod
    def _validate(tool):
        def validate(args):
            if not tool.accepts(args):
                raise ValueError("Invalid tool arguments")
            return args
        return validate

    def _source_for(self, state):
        if any(message["role"] == "tool" for message in state["messages"]):
            return Source.TOOL
        if any(message["role"] == "context" for message in state["messages"]):
            return Source.DOCUMENT
        return self._source

    def _dispatch(self, name, checkpoint, write):
        def invoke(args, invocation):
            with self._lock:
                grant = self._grants.pop(invocation.id, None)
            state = checkpoint.load(self._checkpoint_id)
            if not state or (state.get("pending") or {}).get("action") != invocation.id:
                raise RuntimeError("Native invocation has no matching host checkpoint")
            reply = self._runtime.invoke(
                self._session, name, args, self._source_for(state), approval=grant, request_id=invocation.id,
                deadline_ns=monotonic_ns() + int(invocation.timeout * 1e9), require_approval=write,
            )
            return {"status": reply.status, "reason": reply.reason, "data": reply.data}
        return invoke

    def approve(self, checkpoint, action_id, *, ttl=60):
        """Called by an authenticated operator UI after reviewing the pending checkpoint."""
        with checkpoint.claim(self._checkpoint_id), self._lock:
            state = checkpoint.load(self._checkpoint_id)
            if not state or state["status"] != "waiting_approval":
                raise ValueError("No pending native approval")
            action = state["action"]
            if action["id"] != action_id:
                raise ValueError("Reviewed action does not match the pending checkpoint")
            if action["id"] in self._authorized_approvals:
                raise ValueError("Approval was already issued for this pending action")
            token = self._runtime.approve(self._session, action["name"], action["arguments"], self._source_for(state),
                                          ttl=ttl, request_id=action["id"])
            self._grants[action["id"]] = token
            self._authorized_approvals.add(action["id"])
            return action["id"], True

    def run(self, native, task, *, approval=None):
        return native.run(self._checkpoint_id, task, approval=approval)
