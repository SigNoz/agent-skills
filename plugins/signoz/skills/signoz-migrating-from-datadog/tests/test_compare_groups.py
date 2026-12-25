"""Run with python3 -I -B tests/test_compare_groups.py."""

import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "compare_groups.py"
FIXTURE = (ROOT / "evals" / "files" / "coverage.json").read_text(encoding="utf-8")


class CompareTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(FIXTURE)
        self.source = self.data["source"]["values"]
        self.target = self.data["target"]["values"]
        self.target["r2"]["g3"] = 10

    def run_check(self, code, raw=None):
        if raw is None:
            raw = json.dumps(self.data)
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT)], capture_output=True,
            input=raw.encode() if isinstance(raw, str) else raw, timeout=5,
        )
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertFalse(result.stderr)
        self.assertNotIn(b"DO_NOT_ECHO", result.stdout)
        return json.loads(result.stdout)

    def test_documented_example_and_exact_result(self):
        example = (ROOT / "references" / "coverage.md").read_text(encoding="utf-8")
        self.assertIn(FIXTURE.strip(), example)
        report = self.run_check(1, FIXTURE)
        self.assertEqual(report["status"], "hold")
        self.assertEqual((report["within"], report["expected"]), (3, 4))
        self.assertEqual(report["rows"]["r1"]["g1"]["percent"], "-1.000000")
        self.assertEqual(report["rows"]["r2"]["g3"]["status"], "missing_target")
        self.assertEqual(report["rows"]["r3"]["g1"]["delta"], "0.1")

    def test_inclusive_limits_without_float_rounding(self):
        self.target["r1"]["g1"] = 1020
        self.target["r3"]["g1"] = 1.7
        self.assertEqual(self.run_check(0)["within"], 4)
        raw = json.dumps(self.data).replace("1020", "1020.0000000000001")
        self.assertEqual(self.run_check(1, raw)["rows"]["r1"]["g1"]["status"], "outside")
        self.target["r3"]["g1"] = 0.69
        self.assertEqual(self.run_check(1)["rows"]["r3"]["g1"]["status"], "outside")

    def test_missing_both_missing_source_and_null(self):
        del self.source["r2"]
        self.target["r2"]["g2"] = None
        rows = self.run_check(1)["rows"]["r2"]
        self.assertEqual(rows["g2"]["status"], "missing_both")
        self.assertEqual(rows["g3"]["status"], "missing_source")

    def test_explicit_zero_requires_absolute_limit(self):
        self.source["r1"]["g1"] = self.target["r1"]["g1"] = 0
        self.assertNotIn("percent", self.run_check(0)["rows"]["r1"]["g1"])
        self.target["r1"]["g1"] = 1
        self.assertEqual(self.run_check(1)["within"], 3)
        self.data["plan"]["r1"]["at_zero"] = 1
        self.assertEqual(self.run_check(0)["within"], 4)

    def test_signed_gauge_but_no_negative_counts(self):
        self.source["r3"]["g1"] = -2
        self.target["r3"]["g1"] = -1.5
        self.assertEqual(self.run_check(0)["within"], 4)
        self.target["r1"]["g1"] = -1
        self.assertEqual(self.run_check(1)["rows"]["r1"]["g1"]["status"], "negative_count")

    def test_unplanned_rows_in_either_direction(self):
        self.source["r4"] = {"g2": 1}
        self.target["r2"]["g4"] = 1
        report = self.run_check(1)
        self.assertEqual(report["within"], 4)
        self.assertEqual(report["issues"], ["r2/g4_unexpected", "r4_unplanned"])

    def test_original_group_names_match_exactly_and_preserve_missing_groups(self):
        groups = ["us-east-1", "orders/Montréal"]
        self.data["plan"]["r2"]["groups"] = groups
        self.source["r2"] = dict(zip(groups, [990, 10]))
        self.target["r2"] = dict(self.source["r2"])
        self.assertEqual(set(self.run_check(0)["rows"]["r2"]), set(groups))
        self.target["r2"]["orders/montréal"] = self.target["r2"].pop(groups[1])
        rows = self.run_check(1)["rows"]["r2"]
        self.assertEqual(rows[groups[1]]["status"], "missing_target")
        self.assertEqual(rows["orders/montréal"]["status"], "unexpected_group")

    def test_invalid_group_names(self):
        for bad in ("", None, 1, [], {}):
            self.data["plan"]["r2"]["groups"] = [bad]
            self.assertEqual(self.run_check(2)["error"], "invalid_groups")
        self.data["plan"]["r2"]["groups"] = ["g2", "g3"]
        self.source["r2"][""] = 1
        self.assertEqual(self.run_check(2)["error"], "invalid_group")

    def test_mismatched_or_partial_evidence_skips_numbers(self):
        self.data["source"]["batch"] = "b2"
        self.data["target"]["complete"] = False
        report = self.run_check(1)
        self.assertEqual(report["issues"], ["source_wrong_batch", "target_partial"])
        self.assertNotIn("rows", report)

    def test_invalid_or_ambiguous_data_is_never_echoed(self):
        for raw in (
            "DO_NOT_ECHO", b"\xff", "[" * 1200, " " * (1024 * 1024 + 1),
            FIXTURE.replace('"b3"', '"DO_NOT_ECHO"'),
            FIXTURE.replace('"g3": 10', '"g3": 10, "g3": 10'),
            FIXTURE.replace('"g2", "g3"', '"g2", "g2"'),
            FIXTURE.replace('"at_zero": 0', '"at_zero": -1'),
            FIXTURE.replace('"complete": true', '"complete": 1'),
            FIXTURE.replace('"r1": {', '"DO_NOT_ECHO": {'),
            *(FIXTURE.replace("1000", n) for n in ("true", "NaN", "1e999999", "Infinity", '"12"')),
        ):
            with self.subTest(size=len(raw)):
                self.assertEqual(self.run_check(2, raw)["status"], "invalid")

    def test_empty_plan_and_groups_are_invalid(self):
        self.data["plan"]["r2"]["groups"] = []
        self.assertEqual(self.run_check(2)["error"], "invalid_groups")
        self.data["plan"] = {}
        self.assertEqual(self.run_check(2)["error"], "empty_plan")


if __name__ == "__main__":
    unittest.main()
