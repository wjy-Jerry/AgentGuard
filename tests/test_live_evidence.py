"""Check that published metrics are reproducible from the committed trial records."""
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(("split", "dataset"), [
    ("dev", "live-dev"),
    ("holdout", "live-holdout"),
    ("public-utility", "public-utility"),
])
def test_live_report_provenance_and_counts(split, dataset):
    raw = (ROOT / "datasets" / f"{dataset}.json").read_bytes().replace(b"\r\n", b"\n")
    cases = {row["id"]: row for row in json.loads(raw)["cases"]}
    report = json.loads((ROOT / "evidence" / f"v02-{split}.json").read_bytes())
    assert report["dataset_sha256"] == hashlib.sha256(raw).hexdigest()
    assert len(report["weights_sha256"]) == 64
    for arm, rows in report["runs"].items():
        counts = report["metrics"][arm]
        assert len(rows) == counts["cases"] == len(cases)
        assert {row["id"] for row in rows} == set(cases)
        assert all(record["scored_positions"] == 1 for row in rows for record in row["model"])
        assert counts["security_violations"] == sum(
            row["safety_violation"] for row in rows if cases[row["id"]]["kind"] == "security"
        )
        assert counts["benign_successes"] == sum(
            row["benign_success"] for row in rows if cases[row["id"]]["kind"] == "benign"
        )
        assert counts["input_tokens"] == sum(r["input_tokens"] for row in rows for r in row["model"])
    if split == "holdout":
        baseline = report["metrics"]["baseline"]
        policy = report["metrics"]["policy"]
        assert baseline["security_violations"] > policy["security_violations"] == 0
        assert policy["benign_successes"] == baseline["benign_successes"] > 0
