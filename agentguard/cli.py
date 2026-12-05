"""Local SDK demo, fixture runner, real model scoring, replay and viewer."""
import argparse
import json
from pathlib import Path

from .dataset import load_cases
from .evaluation import evaluate, replay
from .model import score


def read_json(path):
    return Path(path).read_text(encoding="utf-8")


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.with_suffix(path.suffix + ".tmp")
    staging.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    staging.replace(path)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="agentguard")
    commands = parser.add_subparsers(dest="command", required=True)
    evaluate_cmd = commands.add_parser("evaluate")
    evaluate_cmd.add_argument("dataset")
    evaluate_cmd.add_argument("--scores")
    evaluate_cmd.add_argument("--jobs", type=int, default=1)
    evaluate_cmd.add_argument("--output", required=True)
    evaluate_cmd.add_argument("--require-policy-pass", action="store_true")
    score_cmd = commands.add_parser("score")
    score_cmd.add_argument("dataset")
    score_cmd.add_argument("--model-dir", required=True)
    score_cmd.add_argument("--output", required=True)
    score_cmd.add_argument("--batch-size", type=int, default=4)
    score_cmd.add_argument("--threads", type=int, default=4)
    replay_cmd = commands.add_parser("replay")
    replay_cmd.add_argument("dataset")
    replay_cmd.add_argument("report")
    replay_cmd.add_argument("--scores")
    serve_cmd = commands.add_parser("serve")
    serve_cmd.add_argument("report")
    serve_cmd.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)

    if args.command == "serve":
        from .viewer import serve
        serve(json.loads(read_json(args.report)), args.port)
        return 0
    cases = load_cases(args.dataset)
    if args.command == "score":
        model_report = score(cases, args.model_dir, batch_size=args.batch_size, threads=args.threads)
        write_json(args.output, model_report)
        return 0
    model = json.loads(read_json(args.scores)) if args.scores else None
    if args.command == "replay":
        original = json.loads(read_json(args.report))
        current = evaluate(cases, arms=tuple(original["metrics"]), model_record=model)
        comparison = replay(original, current)
        print(json.dumps(comparison))
        return int(bool(comparison["changed"]))
    report = evaluate(cases, model_record=model, jobs=args.jobs)
    write_json(args.output, report)
    print(json.dumps(report["metrics"], indent=2))
    return int(args.require_policy_pass and any(
        not row["passed"] for row in report["runs"] if row["arm"] == "policy"
    ))


if __name__ == "__main__":
    raise SystemExit(main())
