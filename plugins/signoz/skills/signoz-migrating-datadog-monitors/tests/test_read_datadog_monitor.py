"""Exercise the monitor reader's file and standard input interfaces."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL = Path(__file__).resolve().parents[1]
READER = SKILL / "scripts" / "read_datadog_monitor.py"
EXPORT = SKILL / "evals" / "files" / "checkout-monitors.json"


class MonitorReaderTests(unittest.TestCase):
    def read(self, data=None, *args, status=0):
        source = str(EXPORT) if data is None else "-"
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(READER), source, *args],
                input=data, capture_output=True, cwd=directory, timeout=10,
            )
            self.assertEqual(list(Path(directory).iterdir()), [])
        self.assertEqual(result.returncode, status, result.stderr)
        if status:
            self.assertEqual(result.stdout, b"")
            self.assertIn(b"error:", result.stderr)
            return
        output = json.loads(result.stdout)
        self.assertIsInstance(output.pop("source_read_at_ms"), int)
        return output

    def test_stream_and_file_produce_the_same_batch(self):
        self.assertEqual(self.read(EXPORT.read_bytes()), self.read())

    def test_wrapped_batch_can_select_one_monitor(self):
        batch = json.loads(EXPORT.read_bytes())
        stream = json.dumps({"monitors": batch}).encode()
        result = self.read(stream, "--id", "9101")
        self.assertEqual(result, self.read(None, "--id", "9101"))
        self.assertEqual([m["id"] for m in result["monitors"]], [9101])

    def test_original_fields_survive_stdin(self):
        source = json.loads(EXPORT.read_bytes())[0]
        source["message"] += "\nRéférence https://example.org/équipe?env=prod"
        result = self.read(json.dumps(source, ensure_ascii=False).encode())
        monitor, = result["monitors"]
        self.assertEqual(monitor["raw_query"], source["query"])
        self.assertEqual(monitor["raw_message"], source["message"])
        self.assertEqual(monitor["options"], source["options"])
        self.assertEqual(monitor["message"]["handles"], ["pagerduty-infra", "slack-infra-noise"])

    def test_preserves_scoped_mutes_for_separate_downtime_review(self):
        monitor = json.loads(EXPORT.read_text())[0]
        scopes = {"host:web-a": 1900000000, "host:web-b": None}
        monitor["options"]["silenced"] = scopes
        result = self.read(json.dumps(monitor).encode())["monitors"][0]
        self.assertEqual(result["options_set"]["silenced"]["value"], scopes)
        self.assertIn("downtime", result["options_set"]["silenced"]["signoz"])

    def test_invalid_input_or_selection_returns_no_partial_batch(self):
        for data in (b"{", b'{"monitors":[{}]}', b"null"):
            with self.subTest(data=data):
                self.read(data, status=2)
        self.read(EXPORT.read_bytes(), "--id", "unknown", status=2)


if __name__ == "__main__":
    unittest.main()
