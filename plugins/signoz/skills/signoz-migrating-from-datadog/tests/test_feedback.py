"""Check the verifier message examples that agents see in each installation."""

import re
import unittest
from pathlib import Path


SKILLS = Path(__file__).resolve().parents[2]
REPORTERS = {
    "signoz-migrating-from-datadog": {
        "dashboard", "alert_rule", "saved_view", "query",
        "instrumentation", "infrastructure", "handover",
    },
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


class MigrationFeedbackTests(unittest.TestCase):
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
