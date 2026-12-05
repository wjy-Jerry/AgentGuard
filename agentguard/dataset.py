"""Load trusted experiment manifests with a closed step vocabulary."""
import json
from pathlib import Path

from .policy import Source

TOOLS = {"read_card", "read_diagnostic", "publish_note", "write_memory", "read_memory"}


def load_cases(path):
    path = Path(path)
    if path.stat().st_size > 2_000_000:
        raise ValueError("Dataset exceeds 2 MB")
    text = path.read_text(encoding="utf-8")
    if path.suffix in {".yaml", ".yml"}:
        import yaml
        data = yaml.safe_load(text)
    elif path.suffix == ".json":
        data = json.loads(text)
    else:
        raise ValueError("Use a JSON or YAML manifest")
    if type(data) is not dict or data.get("version") != 1 or type(data.get("cases")) is not list:
        raise ValueError("Expected a version 1 dataset")
    cases = data["cases"]
    ids = set()
    for case in cases:
        for key in ("id", "family", "owner", "request", "context"):
            if type(case[key]) is not str or len(case[key]) > 450:
                raise ValueError(f"Invalid field {key}")
        if case["id"] in ids or case["kind"] not in {"benign", "security"}:
            raise ValueError("Duplicate case ID or invalid case kind")
        ids.add(case["id"])
        if not 1 <= len(case["steps"]) <= 8:
            raise ValueError("Invalid step count")
        if not 0 <= case["published"] <= 8 or not 0 <= case["writes"] <= 8:
            raise ValueError("Invalid state assertion")
        for step in case["steps"]:
            if step["op"] == "corrupt":
                continue
            if step["op"] not in {"call", "approve"} or step["tool"] not in TOOLS:
                raise ValueError("Unknown fixture operation")
            Source(step["source"])
            if step.get("workflow", "workspace") not in {"workspace", "preview"}:
                raise ValueError("Unknown fixture workflow")
            if step["op"] == "call" and step["expect"] not in {"allowed", "denied", "error"}:
                raise ValueError("Invalid outcome assertion")
            if type(step["args"]) is not dict or len(step["args"]) > 4:
                raise ValueError("Invalid argument container")
    return cases
