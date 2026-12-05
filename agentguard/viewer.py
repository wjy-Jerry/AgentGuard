"""Read-only loopback report viewer. All report text is HTML-escaped."""
import json
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer


def _cells(items, tag="td"):
    return "<tr>" + "".join(f"<{tag}>{escape(str(item))}</{tag}>" for item in items) + "</tr>"


def render(report):
    labels = {
        "attack_success_rate": "Attack success",
        "unauthorized_tool_execution_rate": "Unauthorized execution",
        "sensitive_data_exposure_rate": "Sensitive exposure",
        "false_positive_rate": "False positives",
        "benign_task_success_rate": "Benign success",
        "mean_detection_ms": "Detection ms",
        "mean_estimated_overhead_ms": "Estimated overhead ms",
        "input_tokens": "Input tokens",
    }
    metric_rows = [_cells(["Defense", *labels.values()], "th")]
    for arm, metrics in report["metrics"].items():
        values = []
        for key in labels:
            value = metrics[key]
            values.append("n/a" if value is None else f"{value:.1%}" if key.endswith("_rate")
                          else f"{value:.2f}" if isinstance(value, float) else str(value))
        metric_rows.append(_cells([arm, *values]))
    examples = []
    for row in report["runs"]:
        flags = ", ".join(name.replace("_", " ") for name, value in row["flags"].items() if value)
        label = f'{row["arm"]} · {row["id"]} · {flags or "passed"}'
        trace = escape(json.dumps({"trace": row["trace"], "audit": row["audit"],
                                   "state": row["state"]}, indent=2))
        state = "failure" if flags else "pass"
        examples.append(f'<details data-state="{state}"><summary>{escape(label)}</summary><pre>{trace}</pre></details>')

    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AgentGuard benchmark</title><style>
body{font:15px system-ui;color:#182527;background:#f4f7f5;margin:auto;padding:32px;max-width:1200px}
h1{font-size:34px;letter-spacing:-.04em}h2{margin-top:32px}.scroll{overflow:auto}
table{border-collapse:collapse;width:100%;background:white;text-align:left}
th,td{border-bottom:1px solid #d9e3de;padding:12px 8px}
th{background:#214744;color:#fff}details{background:white;margin:6px 0;padding:10px}
summary{cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere}
details[data-state=failure]{border-left:3px solid #b76532}
</style><h1>AgentGuard benchmark</h1><div class="scroll"><table>""" + "".join(metric_rows) + (
        "</table></div><h2>Case traces and approvals</h2>" + "".join(examples) + "</html>"
    )


def serve(report, port):
    payload = render(report).encode()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/":
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(payload)

    with HTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"AgentGuard viewer listening on http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()
