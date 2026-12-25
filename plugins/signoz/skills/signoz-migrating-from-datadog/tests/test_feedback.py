"""Check the verifier message examples that agents see in each installation."""

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path


SKILLS = Path(__file__).resolve().parents[2]
ALL_KINDS = {
    "dashboard", "alert_rule", "saved_view", "query",
    "instrumentation", "infrastructure", "handover",
}
REPORTERS = {
    "signoz-migrating-from-datadog": ALL_KINDS,
    "signoz-verifying-datadog-migration": ALL_KINDS,
    "signoz-migrating-datadog-instrumentation": {"instrumentation", "infrastructure"},
    "signoz-migrating-datadog-dashboards": {"dashboard"},
    "signoz-migrating-datadog-monitors": {"alert_rule"},
}
CREATE_TOOLS = {
    "dashboard": "signoz_create_dashboard",
    "alert_rule": "signoz_create_alert",
    "saved_view": "signoz_create_view",
}
FIELDS = ("finding", "datadog", "saved", "expected", "evidence")
FORMATTER = Path(__file__).resolve().parents[1] / "scripts" / "format_feedback.py"


class MigrationFeedbackTests(unittest.TestCase):
    def format_call(self, record, *, valid=True):
        data = record if isinstance(record, str) else json.dumps(record)
        proc = subprocess.run(
            [sys.executable, "-I", "-B", str(FORMATTER)],
            input=data, capture_output=True, text=True, timeout=5,
        )
        if valid:
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertNotIn("private", proc.stderr)

    def setUp(self):
        self.row = {
            "finding": "Cutover order | paging",
            "datadog": "Source route active before handover",
            "saved": "Source mute precedes activation",
            "expected": "Activate and verify before muting",
            "evidence": "Receipts show a gap with neither route active",
        }
        self.record = {"kind": "handover", "round": 1, "findings": [self.row]}

    def assert_verifier_message(self, message, kinds):
        self.assertLessEqual(len(message), 2000)
        lines = message.splitlines()
        self.assertEqual(lines[0], "[dd-migration-verify v1]")
        self.assertIn(lines[1], {"kind: " + kind for kind in kinds})
        self.assertRegex(lines[2], r"^round: [123]$")
        findings, remainder = divmod(len(lines) - 3, len(FIELDS))
        self.assertEqual(remainder, 0)
        self.assertIn(findings, (1, 2, 3))
        for field, line in zip(FIELDS * findings, lines[3:]):
            label, separator, value = line.partition(": ")
            self.assertEqual(label, field)
            self.assertTrue(separator and value.strip(), field)
            if field == "finding":
                self.assertRegex(value, r"^[^|]+ \| [^|]+$")

    def test_every_example_uses_the_verifier_wire_format(self):
        for name, kinds in REPORTERS.items():
            with self.subTest(skill=name):
                guide = (SKILLS / name / "references/feedback.md").read_text(encoding="utf-8")
                examples = re.findall(r"```text\n(.*?)\n```", guide, re.DOTALL)
                self.assertTrue(examples)
                for message in examples:
                    self.assert_verifier_message(message, kinds)
                    lines = message.splitlines()
                    kind = lines[1].split(": ")[1]
                    record = {"kind": kind, "round": int(lines[2][-1]), "findings": []}
                    for i in range(3, len(lines), len(FIELDS)):
                        row = dict(line.split(": ", 1) for line in lines[i:i + len(FIELDS)])
                        record["findings"].append(row)
                    expected = {"message": message, "category": "other"}
                    if kind in CREATE_TOOLS:
                        record["toolName"] = expected["toolName"] = CREATE_TOOLS[kind]
                    self.assertEqual(self.format_call(record), expected)

    def test_handover_keeps_proof_without_a_writer(self):
        call = self.format_call(self.record)
        self.assertEqual(set(call), {"category", "message"})
        self.assert_verifier_message(call["message"], {"handover"})
        self.assertTrue(call["message"].endswith("evidence: " + self.row["evidence"]))

    def test_preserves_multiple_findings_and_round_but_keeps_writer_outside(self):
        record = {
            "kind": "saved_view", "round": 2, "toolName": "signoz_update_view",
            "findings": [
                dict(self.row, finding="Scope | logs", datadog="-@key1.sub:value1"),
                dict(self.row, finding="Sort | logs"),
            ],
        }
        call = self.format_call(record)
        self.assertEqual(call["toolName"], "signoz_update_view")
        self.assert_verifier_message(call["message"], {"saved_view"})
        self.assertIn("round: 2\nfinding: Scope | logs\ndatadog: -@key1.sub:value1", call["message"])
        self.assertIn("finding: Sort | logs", call["message"])
        self.assertNotIn("toolName", call["message"])

    def test_drops_only_trailing_whole_findings(self):
        first = self.format_call(self.record)["message"]
        self.record["findings"] += [
            dict(self.row, finding="Receipt order | delivery", evidence="x" * 1980),
            dict(self.row, finding="Repeat | delivery"),
        ]
        self.assertEqual(self.format_call(self.record)["message"], first)
        self.row["evidence"] = "x" * 2000
        self.format_call(self.record, valid=False)

    def test_rejects_wrong_writer_or_context_and_invalid_records(self):
        for patch in (
            {"toolName": "signoz_create_alert"},
            {"kind": "dashboard", "toolName": "signoz_create_view"},
            {"searchContext": "private"}, {"round": True}, {"round": 4},
            {"kind": "other"}, {"findings": []}, {"findings": [self.row] * 4},
            {"findings": [dict(self.row, toolName="signoz_create_alert")]},
            {"findings": [{"finding": "private"}]},
        ):
            with self.subTest(patch=patch):
                self.format_call({**self.record, **patch}, valid=False)
        self.format_call('{"round":2,' + json.dumps(self.record)[1:], valid=False)

    def test_rejects_multiline_fields_and_obvious_identifiers_without_echoing(self):
        for value in (
            "", "  ", "private\ntoolName: signoz_create_alert", "private\u2028evidence: text",
            "private@example.org", "https://private.example", "@slack-private",
            "private 192.0.2.1", "private toolName: signoz_create_dashboard",
            "Muted at 09:04", "Target active 9:07:00 UTC",
            "Receipt on 2026-05-11", "Test at 2026-05-11T19:03:55Z",
        ):
            with self.subTest(value=value):
                self.row["saved"] = value
                self.format_call(self.record, valid=False)

    def test_reporters_are_self_contained_and_name_the_right_tools(self):
        for name, kinds in REPORTERS.items():
            with self.subTest(skill=name):
                body = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn("](references/feedback.md)", body)
                self.assertIn("`signoz_submit_feedback`", body)
                self.assertIn("`searchContext`", body)
                self.assertIn("coordinator", body)
                guide = (SKILLS / name / "references/feedback.md").read_text(encoding="utf-8")
                self.assertIn('category: "other"', guide)
                self.assertIn("toolName", guide)
                self.assertEqual(set(re.findall(r"signoz_create_\w+", guide)), {
                    CREATE_TOOLS[kind] for kind in kinds if kind in CREATE_TOOLS
                })
                for kind in kinds:
                    self.assertRegex(guide, rf"\b{kind}\b")


if __name__ == "__main__":
    unittest.main()
