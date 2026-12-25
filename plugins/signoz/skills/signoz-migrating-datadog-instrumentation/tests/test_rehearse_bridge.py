"""Check the fixture offline without starting a Collector or opening sockets."""

import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "rehearse_bridge.py"
SPEC = importlib.util.spec_from_file_location("rehearse_bridge", SCRIPT)
bridge = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bridge)


def batch(signal, key, value, records):
    resource = {"attributes": [{"key": key, "value": {"stringValue": value}}]}
    return {"resource" + signal: [{"resource": resource, "scope" + signal: [records]}]}


class RehearsalTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.sink = self.root / "test.json"
        self.span = batch("Spans", "service.name", "checkout", {
            "spans": [{"traceId": f"{1234:032x}", "name": "checkout.request"}],
        })
        self.other = batch("Spans", "service.name", "other", {
            "spans": [{"traceId": f"{5678:032x}", "name": "other.request"}],
        })
        self.log = batch("Logs", "service.name", "checkout", {
            "logRecords": [{"body": {"stringValue": "checkout-complete"}}],
        })
        self.count = {"aggregationTemporality": 1, "dataPoints": [{"asDouble": 3}]}
        self.metric = batch("Metrics", "cloud.region", "east", {
            "metrics": [{"name": "checkout.orders", "sum": self.count}],
        })
        self.checkout = [self.span, self.log, self.metric]

    def inspect(self, rows, control=False):
        self.sink.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
        bridge.inspect_sink(self.sink, control)

    def test_loopback_only_file_sinks_and_exact_rollback(self):
        for dual in (False, True):
            cfg = bridge.config(41111, 41112, dual)
            self.assertEqual({v["endpoint"] for v in cfg["receivers"].values()},
                             {"127.0.0.1:41111", "127.0.0.1:41112"})
            for receiver in cfg["receivers"].values():
                self.assertEqual(receiver["intake"]["behavior"], "disable")
            sinks = ["file/control"] + (["file/candidate"] if dual else [])
            self.assertEqual(list(cfg["exporters"]), sinks)
            pipelines = cfg["service"]["pipelines"]
            self.assertEqual(pipelines["traces/other"]["exporters"], ["file/control"])
            for signal in ("traces", "metrics", "logs"):
                route = pipelines[signal + "/checkout"]
                self.assertEqual(route["exporters"], sinks)
                self.assertEqual(route["processors"], ["attributes/redact"])

    def test_expected_records_ignore_arrival_order(self):
        self.inspect(self.checkout[::-1])
        self.inspect([self.other] + self.checkout, control=True)

    def test_missing_duplicate_or_cross_service_output(self):
        for records in (self.checkout[:2], self.checkout + [self.span], self.checkout + [self.other]):
            with self.assertRaises(RuntimeError):
                self.inspect(records)
        with self.assertRaises(RuntimeError):
            self.inspect(self.checkout, control=True)

    def test_leaked_marker_even_outside_expected_attributes(self):
        self.log["nested"] = {"credential": bridge.MARKER}
        with self.assertRaisesRegex(RuntimeError, "Sensitive"):
            self.inspect(self.checkout)

    def test_wrong_temporality_or_delta_value(self):
        self.count["aggregationTemporality"] = 2
        with self.assertRaisesRegex(RuntimeError, "delta"):
            self.inspect(self.checkout)
        self.count["aggregationTemporality"] = 1
        self.count["dataPoints"][0]["asDouble"] = 6
        with self.assertRaises(RuntimeError):
            self.inspect(self.checkout)

    def test_failed_request_still_stops_only_its_collector(self):
        with patch.object(bridge, "ports", return_value=(41111, 41112)), \
                patch.object(subprocess, "Popen") as launch, \
                patch.object(bridge, "traffic", side_effect=OSError), \
                patch.object(Path, "read_bytes", return_value=b"Everything is ready"), \
                patch("sys.stderr"):
            child = launch.return_value
            child.poll.return_value = None
            with self.assertRaises(OSError):
                bridge.run(Path("/fixture/collector"), self.root, True)
            child.terminate.assert_called_once()
            child.wait.assert_called_once_with(timeout=8)
            child.kill.assert_not_called()
            self.assertEqual(set(launch.call_args.kwargs["env"]), {"HOME", "PATH"})


if __name__ == "__main__":
    unittest.main()
