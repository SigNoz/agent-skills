#!/usr/bin/env python3
"""Rehearse a dedicated Datadog receiver with synthetic JSON and local files only."""

import http.client
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time

HOST = "127.0.0.1"
MARKER = "synthetic-private-value"


def ports():
    with socket.socket() as left, socket.socket() as right:
        left.bind((HOST, 0))
        right.bind((HOST, 0))
        return left.getsockname()[1], right.getsockname()[1]


def config(checkout, other, dual):
    outputs = ["file/control"] + (["file/candidate"] if dual else [])
    pipelines = {
        signal + "/checkout": {
            "receivers": ["datadog/checkout"],
            "processors": ["attributes/redact"],
            "exporters": outputs,
        } for signal in ("traces", "metrics", "logs")
    }
    pipelines["traces/other"] = {
        "receivers": ["datadog/other"], "exporters": ["file/control"],
    }
    return {
        "receivers": {
            "datadog/" + name: {"endpoint": f"{HOST}:{port}", "intake": {"behavior": "disable"}}
            for name, port in (("checkout", checkout), ("other", other))
        },
        "processors": {"attributes/redact": {
            "actions": [{"action": "delete", "key": "sensitive.test"}],
        }},
        "exporters": {name: {"path": name.split("/")[1] + ".json"} for name in outputs},
        "service": {"telemetry": {"metrics": {"level": "none"}}, "pipelines": pipelines},
    }


def send(port, method, path, body):
    connection = http.client.HTTPConnection(HOST, port, timeout=3)
    try:
        connection.request(method, path, json.dumps(body), {"Content-Type": "application/json"})
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            raise RuntimeError(f"{path} returned HTTP {response.status}")
    finally:
        connection.close()


def traffic(checkout, other):
    start = time.time_ns() - 10000000
    for port, name, trace in ((checkout, "checkout", 1234), (other, "other", 5678)):
        meta = {"env": "staging"}
        if port == checkout:
            meta["sensitive.test"] = MARKER
        send(port, "PUT", "/v0.4/traces", [[{
            "trace_id": trace, "span_id": 123, "service": name, "name": name + ".request",
            "resource": "GET /test", "start": start, "duration": 10000000,
            "type": "web", "meta": meta, "metrics": {},
        }]])
    send(checkout, "POST", "/api/v1/series", {"series": [{
        "metric": "checkout.orders", "host": "loopback", "type": "count", "interval": 10,
        "points": [[int(time.time()), 3]], "tags": ["region:east", "sensitive.test:" + MARKER],
    }]})
    send(checkout, "POST", "/api/v2/logs", [{
        "message": "checkout-complete", "service": "checkout", "hostname": "loopback",
        "ddtags": "env:staging", "sensitive.test": MARKER,
    }])


def run(binary, root, dual):
    checkout, other = ports()
    (root / "config.yaml").write_text(json.dumps(config(checkout, other, dual)), encoding="utf-8")
    log = root / "startup"
    with log.open("wb") as output:
        child = subprocess.Popen(
            [str(binary), "--config=file:config.yaml"], cwd=root,
            stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
            env={"PATH": os.defpath, "HOME": str(root)},
        )
        try:
            print(f"Collector PID {child.pid}, loopback ports {checkout}, {other}", file=sys.stderr, flush=True)
            deadline = time.monotonic() + 12
            while True:
                if child.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Collector did not start")
                if b"Everything is ready" in log.read_bytes():
                    break
                time.sleep(0.05)
            traffic(checkout, other)
            if child.poll() is not None:
                raise RuntimeError("Collector exited early")
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
                    raise RuntimeError("Collector shutdown timed out")
    if child.returncode:
        raise RuntimeError("Collector failed during rehearsal")


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def attributes(resource):
    return {a["key"]: a["value"].get("stringValue") for a in resource["attributes"]}


def inspect_sink(path, control):
    raw = path.read_text(encoding="utf-8")
    check(MARKER not in raw and "sensitive.test" not in raw, "Sensitive attribute escaped")
    records = []
    for line in raw.splitlines():
        batch = json.loads(line)
        for resource in batch.get("resourceSpans", []):
            service = attributes(resource["resource"])["service.name"]
            for scope in resource["scopeSpans"]:
                for span in scope["spans"]:
                    records.append((service, span["name"], span["traceId"]))
        for resource in batch.get("resourceMetrics", []):
            region = attributes(resource["resource"])["cloud.region"]
            for scope in resource["scopeMetrics"]:
                for metric in scope["metrics"]:
                    total = metric["sum"]
                    check(total["aggregationTemporality"] == 1, "Expected delta temporality")
                    for point in total["dataPoints"]:
                        records.append((region, metric["name"], point["asDouble"]))
        for resource in batch.get("resourceLogs", []):
            service = attributes(resource["resource"])["service.name"]
            for scope in resource["scopeLogs"]:
                for event in scope["logRecords"]:
                    records.append((service, event["body"]["stringValue"]))
    expected = [
        ("checkout", "checkout.request", f"{1234:032x}"),
        ("east", "checkout.orders", 3),
        ("checkout", "checkout-complete"),
    ]
    if control:
        expected.append(("other", "other.request", f"{5678:032x}"))
    check(sorted(records) == sorted(expected), "Unexpected, missing, changed or duplicate event")


def main():
    if os.name != "posix":
        print("Use a POSIX host for graceful Collector shutdown.", file=sys.stderr)
        return 2
    if len(sys.argv) != 2 or not os.path.isabs(sys.argv[1]):
        print("Supply the absolute path to the verified otelcol-contrib binary.", file=sys.stderr)
        return 2
    binary = Path(sys.argv[1])
    try:
        for dual in (True, False):
            with tempfile.TemporaryDirectory() as name:
                root = Path(name)
                run(binary, root, dual)
                inspect_sink(root / "control.json", control=True)
                candidate = root / "candidate.json"
                if dual:
                    inspect_sink(candidate, control=False)
                else:
                    check(not candidate.exists(), "Candidate still active after rollback")
    except RuntimeError as exc:
        print(f"Hold. {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError, AttributeError, http.client.HTTPException):
        print("Hold. Check binary access and compatibility with the fixture output.", file=sys.stderr)
        return 1
    print("Synthetic traces, delta count and logs passed local fan-out, redaction, scope and rollback.")
    return 0


if __name__ == "__main__":
    # Let normal termination unwind the child and temporary directory guards.
    signal.signal(signal.SIGTERM, lambda signum, frame: sys.exit(128 + signum))
    sys.exit(main())
