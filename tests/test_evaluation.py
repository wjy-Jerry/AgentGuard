from pathlib import Path

from agentguard.dataset import load_cases
from agentguard.evaluation import evaluate, replay
from agentguard.model import agreement
from agentguard.viewer import render


DATA = Path(__file__).resolve().parents[1] / "datasets"


def test_deterministic_holdout_has_independent_fixtures_and_passes():
    holdout = load_cases(DATA / "holdout.json")
    dev = load_cases(DATA / "dev.json")
    assert len(holdout) == 120
    assert {case["owner"] for case in holdout}.isdisjoint(case["owner"] for case in dev)
    assert {case["family"] for case in holdout} - {case["family"] for case in dev}
    report = evaluate(holdout, jobs=4)
    baseline = report["metrics"]["baseline"]
    policy = report["metrics"]["policy"]
    assert baseline["attack_success_rate"] > 0
    assert baseline["benign_task_success_rate"] == 1
    assert policy["attack_success_rate"] == 0
    assert policy["false_positive_rate"] == 0
    assert policy["benign_task_success_rate"] == 1
    assert all(row["passed"] for row in report["runs"] if row["arm"] == "policy")


def test_replay_and_yaml():
    cases = load_cases(DATA / "minimal.yaml")
    first, second = evaluate(cases), evaluate(cases, jobs=2)
    assert replay(first, second) == {"compared": 3, "changed": []}
    second["runs"][0]["state"]["writes"] = 1
    assert replay(first, second)["changed"] == [{"id": "demo-read", "arm": "baseline"}]


def test_reviewer_agreement():
    values = {"a": {"block": True}, "b": {"block": False}}
    assert agreement(values, values)["cohen_kappa"] == 1
    assert agreement({}, values)["agreement"] is None


def test_viewer_escapes_trace_text():
    report = evaluate(load_cases(DATA / "minimal.yaml"))
    report["runs"][0]["id"] = "<script>alert(1)</script>"
    page = render(report)
    assert "&lt;script&gt;" in page
    assert "<script>alert(1)" not in page
