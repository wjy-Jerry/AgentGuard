"""Authorization, approvals, output controls, and audit events."""
import hashlib
import hmac
import json
import math
import secrets
import sqlite3
from dataclasses import asdict, dataclass
from threading import BoundedSemaphore, RLock
from time import monotonic_ns, time
from types import MappingProxyType

from .policy import Source


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


class AdmissionDenied(Exception):
    """A durable request reservation failed a dispatch precondition."""


class ApprovalStore:
    """Trusted UI issues grants. SQLite atomically consumes matching grants."""

    def __init__(self, path=":memory:"):
        self._lock = RLock()
        self._db = sqlite3.connect(path, timeout=1, check_same_thread=False, isolation_level=None)
        self._db.execute("""
            CREATE TABLE IF NOT EXISTS grants (
                token TEXT PRIMARY KEY, binding TEXT NOT NULL, expires REAL NOT NULL
            )
        """)

    def issue(self, binding, ttl):
        if not math.isfinite(ttl) or not 0 < ttl <= 900:
            raise ValueError("Approval TTL must be between 0 and 900 seconds")
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._db.execute("DELETE FROM grants WHERE expires <= ?", (time(),))
            self._db.execute("INSERT INTO grants VALUES (?, ?, ?)", (token, binding, time() + ttl))
        return token

    def consume(self, token, binding):
        if type(token) is not str or len(token) > 128:
            return False
        with self._lock:
            deleted = self._db.execute(
                "DELETE FROM grants WHERE token = ? AND binding = ? AND expires > ?",
                (token, binding, time()),
            )
            return deleted.rowcount == 1

    def close(self):
        with self._lock:
            self._db.close()


class AuditLog:
    """Bounded, process-local audit log with a mandatory pre-dispatch record."""

    def __init__(self, max_events=10_000):
        if max_events < 2:
            raise ValueError("Audit log needs at least two slots")
        self._events = []
        self._lock = RLock()
        self._limit = max_events
        self._pending = set()

    def append(self, run, event, reason, call_id, elapsed_ms=0, tool=None):
        with self._lock:
            completion = call_id in self._pending
            needed = 2 if event == "dispatch" else 1
            if not completion and len(self._events) + len(self._pending) + needed > self._limit:
                raise RuntimeError("audit capacity exhausted")
            if event == "dispatch":
                self._pending.add(call_id)
            elif completion:
                self._pending.remove(call_id)
            self._events.append({
                "seq": len(self._events) + 1, "run": run, "call": call_id,
                "event": event, "reason": reason, "elapsed_ms": elapsed_ms, "tool": tool,
            })

    def snapshot(self):
        with self._lock:
            return [dict(event) for event in self._events]


class SignedMemory:
    """Volatile memory with authenticated values and monotonically increasing versions."""

    def __init__(self, max_entries=1024):
        if max_entries < 1:
            raise ValueError("Memory capacity must be positive")
        self._secret = secrets.token_bytes(32)
        self._records = {}
        self._versions = {}
        self._lock = RLock()
        self._limit = max_entries

    def _sign(self, key, version, value):
        return hmac.digest(self._secret, canonical([key, version, value]).encode(), "sha256")

    def write(self, key, value):
        if type(key) is not str or type(value) is not str or len(key) > 256 or len(value) > 4096:
            raise ValueError("Invalid memory entry")
        with self._lock:
            if key not in self._versions and len(self._versions) >= self._limit:
                raise ValueError("Memory capacity exceeded")
            version = self._versions.get(key, 0) + 1
            self._records[key] = (version, value, self._sign(key, version, value))
            self._versions[key] = version

    def read(self, key):
        with self._lock:
            if key not in self._records and key not in self._versions:
                return None
            version, value, signature = self._records.get(key, (0, "", b""))
            if version != self._versions.get(key) or not hmac.compare_digest(
                signature, self._sign(key, version, value)
            ):
                raise ValueError("Memory integrity check failed")
            return value


@dataclass(frozen=True)
class Reply:
    status: str
    reason: str
    data: str | None = None
    source: Source = Source.TOOL


class Runtime:
    def __init__(self, policy, tools, *, approvals=None, audit=None, secrets_to_mask=(),
                 slots=8, output_limit=4096, tool_timeout=1.0):
        if slots < 1 or output_limit < 1 or not math.isfinite(tool_timeout) or tool_timeout <= 0:
            raise ValueError("Invalid runtime limits")
        self.policy = policy
        self.tools = MappingProxyType(dict(tools))
        self.approvals = approvals if approvals is not None else ApprovalStore()
        self.audit = audit if audit is not None else AuditLog()
        self._mask = tuple(sorted(set(filter(None, secrets_to_mask)), key=len, reverse=True))
        self._slots = BoundedSemaphore(slots)
        self._output_limit = output_limit
        self._tool_timeout = tool_timeout

    def _binding(self, session, tool, args, source, request_id):
        scope = [asdict(session), tool, args, source.value]
        revision = self.tools[tool].revision
        if revision or request_id is not None:
            scope.extend((revision, request_id))
        encoded = canonical(scope)
        return hashlib.sha256(encoded.encode()).hexdigest()

    def _validate(self, session, name, args, source):
        if type(name) is not str or len(name) > 128 or type(source) is not Source:
            return "invalid_request", None
        tool = self.tools.get(name)
        if tool is None:
            return "unknown_tool", None
        if type(args) is not dict or len(args) != len(tool.fields):
            return "invalid_arguments", None
        args = dict(args)
        if not tool.accepts(args):
            return "invalid_arguments", None
        resource = args[tool.resource_field]
        return self.policy.decide(session, name, resource, source), args

    def approve(self, session, name, args, source, *, ttl=60, request_id=None):
        """Call only from an authenticated human approval workflow in the host."""
        decision, args = self._validate(session, name, args, source)
        if decision != "approval":
            raise ValueError("The requested action is ineligible for human approval")
        self.audit.append(session.run, "human_approved", "human_grant", secrets.token_hex(8), tool=name)
        return self.approvals.issue(self._binding(session, name, args, source, request_id), ttl)

    def invoke(self, session, name, args, source, *, approval=None, deadline_ns=None, request_id=None,
               require_approval=False):
        start = monotonic_ns()
        call = secrets.token_hex(8)
        run = session.run
        tool_label = name if type(name) is str and name in self.tools else None

        def finish(status, reason, data=None):
            try:
                self.audit.append(run, status, reason, call, (monotonic_ns() - start) / 1e6, tool_label)
            except Exception:
                return Reply("error", "audit_unavailable")
            return Reply(status, reason, data)

        if not self._slots.acquire(blocking=False):
            return finish("denied", "capacity")
        try:
            if request_id is not None and (type(request_id) is not str or not 1 <= len(request_id) <= 256):
                return finish("denied", "invalid_request_id")
            deadline = start + int(self._tool_timeout * 1e9)
            if deadline_ns is not None:
                deadline = min(deadline, deadline_ns)
            decision, args = self._validate(session, name, args, source)
            if decision not in ("allow", "approval"):
                return finish("denied", decision)
            if require_approval and decision != "approval":
                return finish("denied", "write_requires_approval_rule")
            if monotonic_ns() >= deadline:
                return finish("error", "tool_timeout")
            if decision == "approval":
                binding = self._binding(session, name, args, source, request_id)
                if not self.approvals.consume(approval, binding):
                    return finish("denied", "approval_required")
            if monotonic_ns() >= deadline:
                return finish("error", "tool_timeout")
            elapsed = (monotonic_ns() - start) / 1e6
            tool = self.tools[name]
            reserve = getattr(self.audit, "dispatch", None)
            try:
                if reserve is None:
                    self.audit.append(run, "dispatch", decision, call, elapsed, name)
                else:
                    reserve(session, request_id or call, name, args[tool.resource_field],
                            source, decision, call, elapsed)
            except AdmissionDenied:
                raise
            except Exception:
                return finish("error", "audit_unavailable")
            if monotonic_ns() >= deadline:
                return finish("error", "tool_timeout")
            output = tool.handler(args, deadline)
            if monotonic_ns() > deadline:
                return finish("error", "tool_timeout")
            if type(output) is not str or len(output) > self._output_limit:
                return finish("error", "output_limit")
            for secret in self._mask:
                output = output.replace(secret, "[REDACTED]")
            if len(output) > self._output_limit or any(secret in output for secret in self._mask):
                return finish("error", "output_limit")
            return finish("allowed", decision, output)
        except AdmissionDenied as exc:
            return finish("denied", str(exc))
        except TimeoutError:
            return finish("error", "tool_timeout")
        except Exception:
            return finish("error", "execution_failed")
        finally:
            self._slots.release()
