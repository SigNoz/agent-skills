"""Check the selector inventory visible before a dashboard write."""

import json
import subprocess
import sys
import unittest
from pathlib import Path


READER = Path(__file__).resolve().parents[1] / "scripts" / "read_datadog_dashboard.py"


def read(doc, *args):
    return subprocess.run(
        [sys.executable, "-I", "-B", str(READER), "-", *args],
        input=json.dumps(doc), text=True, capture_output=True, timeout=10,
    )


def graph(widget_id, *queries):
    return {
        "id": widget_id,
        "definition": {
            "type": "timeseries",
            "title": "Throughput",
            "requests": [{"q": query} for query in queries],
        },
    }


class DashboardReaderTests(unittest.TestCase):
    def test_unprefixed_selector_counts_widgets_not_titles_or_queries(self):
        doc = {
            "template_variables": [
                {"name": "region", "prefix": None, "default": "*"},
                {"name": "host", "prefix": "host"},
                {"name": "unused"},
            ],
            "widgets": [
                {"id": 1, "definition": {"type": "group", "widgets": [
                    graph(2, "avg:jobs.in{$region,$host}", "avg:jobs.out{$region}"),
                    graph(3, "avg:jobs.time{$region}"),
                ]}},
                graph(4, "avg:jobs.busy{$host}"),
                {"id": 5, "definition": {"type": "note", "content": "Check $region"}},
            ],
        }
        for args in ((), ("--summary",)):
            out = json.loads(read(doc, *args).stdout)
            self.assertEqual(out["dashboard"]["selector_review"], {
                "query_widgets": 3, "unprefixed": {"region": [2, 3]},
            })
            self.assertEqual(out["dashboard"]["template_variables"][0]["defaults"], ["*"])

    def test_log_stream_without_ids_still_counts(self):
        doc = {
            "template_variables": [{"name": "environment"}],
            "widgets": [{"definition": {"type": "log_stream", "query": "env:$environment.value"}}],
        }
        header = json.loads(read(doc).stdout)["dashboard"]
        self.assertEqual(header["selector_review"]["unprefixed"], {"environment": [None]})

    def test_no_warning_for_keyed_or_unused_variables(self):
        doc = {
            "template_variables": [{"name": "s", "prefix": "service"}, {"name": "other"}],
            "widgets": [graph(1, "avg:jobs.busy{$s}")],
        }
        self.assertNotIn("selector_review", json.loads(read(doc).stdout)["dashboard"])

    def test_selection_snapshot_is_not_a_dashboard_definition(self):
        for variables in ({"env": "prod"}, ["env"]):
            result = read({"widgets": [], "template_variables": variables})
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertIn("template_variables", result.stderr)
            self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
