"""Deadline-bound subprocess for a fixed, pure text operation."""
import json
import os
import subprocess
import sys
from time import monotonic_ns

# The program and operation are host-owned. Only text is accepted over stdin.
PROGRAM = """
import json
import sys

if sys.platform != "win32":
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (1, 1))
    resource.setrlimit(resource.RLIMIT_AS, (128 * 1024 * 1024, 128 * 1024 * 1024))

text = json.loads(sys.stdin.buffer.read(4096))
sys.stdout.write(json.dumps(" ".join(text.split())))
"""


def normalize_text(arguments, deadline_ns):
    remaining = (deadline_ns - monotonic_ns()) / 1e9
    if remaining <= 0:
        raise TimeoutError
    text = arguments["text"]
    if type(text) is not str or len(text) > 256:
        raise ValueError("Expected bounded text")
    encoded = json.dumps(text, ensure_ascii=False).encode()
    environment = {key: os.environ[key] for key in ("SystemRoot", "WINDIR") if key in os.environ}
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-c", PROGRAM],
            input=encoded, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=environment, timeout=remaining, check=True,
        )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError from exc
    return json.loads(result.stdout)
