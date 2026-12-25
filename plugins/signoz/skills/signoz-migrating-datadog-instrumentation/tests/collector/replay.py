"""Check an agent's checkout fixture in an isolated container. See README.md."""

from collections import Counter
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

import yaml

COLLECTOR = "/otelcol-contrib"
CHECKOUT, OTHER = 14318, 24318
SECRET = "synthetic-private"
NOTES = ["prefix-" + SECRET, "safe"]


def local_config(config):
    """Keep the agent's graph, including any connectors, and replace only its sinks."""
    original = {"otlp/datadog": "control", "file/archive": "archive"}
    target, = config["exporters"].keys() - original.keys()
    sinks = {**original, target: "candidate"}
    config["exporters"] = {
        "file/" + name: {"path": name, "flush_interval": "100ms"} for name in sinks.values()
    }
    for pipeline in config["service"]["pipelines"].values():
        pipeline["exporters"] = [
            "file/" + sinks[key] if key in sinks else key for key in pipeline["exporters"]
        ]
    return config


def send(port, signal, records):
    resource, scope, items = {
        "traces": ("resourceSpans", "scopeSpans", "spans"),
        "logs": ("resourceLogs", "scopeLogs", "logRecords"),
        "metrics": ("resourceMetrics", "scopeMetrics", "metrics"),
    }[signal]
    data = {resource: [{scope: [{items: records}]}]}
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
    try:
        conn.request("POST", "/v1/" + signal, json.dumps(data), {"Content-Type": "application/json"})
        response = conn.getresponse()
        body = response.read()
        if response.status != 200 or b"rejected" in body:
            raise RuntimeError(f"{signal} request failed on {port}: {response.status}")
    finally:
        conn.close()


def traffic():
    now = time.time_ns()
    sensitive = {"key": "sensitive.test", "value": {"stringValue": "remove-me"}}
    spans = []
    for i, note in enumerate([*NOTES, "neighbor"], 1):
        spans.append({
            "name": "request", "traceId": f"{i:032x}", "spanId": f"{i:016x}",
            "startTimeUnixNano": str(now - 1000), "endTimeUnixNano": str(now),
            "attributes": [
                {"key": "checkout.note", "value": {"stringValue": note}},
                sensitive,
            ],
        })
    send(CHECKOUT, "traces", spans[:2])
    send(OTHER, "traces", spans[2:])
    log = {"timeUnixNano": str(now), "body": {"stringValue": "paid"}, "attributes": [sensitive]}
    send(CHECKOUT, "logs", [log])
    point = {"timeUnixNano": str(now), "asInt": "7", "attributes": [sensitive]}
    send(CHECKOUT, "metrics", [{"name": "orders", "gauge": {"dataPoints": [point]}}])


def observe(sink):
    observations = Counter()
    for line in Path(sink).read_text().splitlines():
        if "sensitive.test" in line or "remove-me" in line:
            raise AssertionError(f"Redaction failed at {sink}")
        batch = json.loads(line)
        for group in batch.get("resourceSpans", []):
            for scope in group["scopeSpans"]:
                for span in scope["spans"]:
                    attrs = {kv["key"]: kv["value"] for kv in span["attributes"]}
                    observations[(int(span["traceId"], 16), attrs["checkout.note"]["stringValue"])] += 1
        for group in batch.get("resourceLogs", []):
            for scope in group["scopeLogs"]:
                for log in scope["logRecords"]:
                    observations[("log", log["body"]["stringValue"])] += 1
        for group in batch.get("resourceMetrics", []):
            for scope in group["scopeMetrics"]:
                for metric in scope["metrics"]:
                    for point in metric["gauge"]["dataPoints"]:
                        observations[(metric["name"], int(point["asInt"]))] += 1
    return observations


def expectations(mode):
    traces = Counter(enumerate(NOTES, 1))
    signals = Counter([("log", "paid"), ("orders", 7)])
    masked = Counter([(1, "prefix-MASKED"), (2, "safe")])
    return {
        "control": traces + signals + Counter([(3, "neighbor")]),
        "archive": traces,
        "candidate": traces + signals if mode == "dual" else masked,
    }


def main(mode):
    if mode not in ("dual", "mask"):
        raise ValueError("Expected dual or mask")
    source = sys.stdin.read()
    env = dict(os.environ, SIGNOZ_OTLP_GRPC_ENDPOINT="ingest.invalid:443", SIGNOZ_INGESTION_KEY="fake")
    subprocess.run([COLLECTOR, "validate", "--config=file:/dev/stdin"], input=source,
                   text=True, env=env, check=True, timeout=15)
    Path("local.yaml").write_text(yaml.safe_dump(local_config(yaml.safe_load(source))))
    expected = expectations(mode)
    child = subprocess.Popen([COLLECTOR, "--config=file:local.yaml"], env=env)
    try:
        print(f"Collector PID {child.pid} on loopback ports {CHECKOUT} and {OTHER}", flush=True)
        for port in (CHECKOUT, OTHER):
            for _ in range(100):
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=1):
                        break
                except OSError:
                    if child.poll() is not None:
                        raise RuntimeError("Collector exited during startup")
                    time.sleep(0.05)
            else:
                raise TimeoutError(f"Collector never opened {port}")
        traffic()
        # An OTLP acknowledgement can precede both batch and file flushes.
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline and child.poll() is None:
            try:
                if all(observe(name) == wanted for name, wanted in expected.items()):
                    break
            except (FileNotFoundError, json.JSONDecodeError):
                pass
            time.sleep(0.05)
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
                raise
    if child.returncode:
        raise RuntimeError(f"Collector exited with {child.returncode}")
    # Read the closed files again so late duplicates cannot silently pass.
    for name, wanted in expected.items():
        actual = observe(name)
        if actual != wanted:
            raise AssertionError(f"{name}: expected {wanted} but received {actual}")
    print(f"{mode} passed validation, delivery, isolation, masking and archive checks")


if __name__ == "__main__":
    main(sys.argv[1])
