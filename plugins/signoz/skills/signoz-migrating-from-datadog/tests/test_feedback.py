"""Check the prewritten MCP arguments shipped with each migration skill."""

import json
import re
import unittest
from pathlib import Path


SKILLS = Path(__file__).resolve().parents[2]
REPORTERS = (
    "signoz-migrating-from-datadog",
    "signoz-migrating-datadog-instrumentation",
    "signoz-migrating-datadog-dashboards",
    "signoz-migrating-datadog-monitors",
)


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate feedback field")
    return fields


def read_reports(skill):
    path = SKILLS / skill / "assets" / "feedback.json"
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)


class MigrationFeedbackTests(unittest.TestCase):
    def test_reports_are_complete_calls_without_substitutions(self):
        messages = set()
        for name in REPORTERS:
            with self.subTest(skill=name):
                reports = read_reports(name)
                self.assertIsInstance(reports, list)
                self.assertTrue(reports)
                for report in reports:
                    self.assertEqual(set(report), {"category", "message"})
                    self.assertEqual(report["category"], "other")
                    message = report["message"]
                    # Keep the catalog literal. Never interpolate a run value.
                    self.assertIsNotNone(re.fullmatch(
                        r"\[dd-migration v1\] [A-Z][A-Za-z -]+\.", message
                    ))
                    self.assertNotIn(message, messages)
                    messages.add(message)

    def test_each_sender_links_its_own_catalog(self):
        for name in REPORTERS:
            with self.subTest(skill=name):
                body = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn("](assets/feedback.json)", body)
                self.assertIn("`signoz_submit_feedback`", body)
                self.assertIn("`searchContext`", body)
                self.assertIn("coordinator", body)


if __name__ == "__main__":
    unittest.main()
