"""A baseline is the difference between a demo and something CI can adopt."""

import json
import tempfile
import unittest
from pathlib import Path

from seclint import baseline


def result(rule, uri, line, message, level="error"):
    return {
        "ruleId": rule,
        "level": level,
        "message": {"text": message},
        "locations": [
            {
                "physicalLocation": {
                    "artifactLocation": {"uri": uri},
                    "region": {"startLine": line},
                }
            }
        ],
    }


def document(*results):
    return {"version": "2.1.0", "runs": [{"results": list(results)}]}


class Fingerprint(unittest.TestCase):
    def test_same_finding_on_a_new_line_keeps_its_id(self):
        first = result("R1", "a/Dockerfile", 4, "literal secret")
        moved = result("R1", "a/Dockerfile", 40, "literal secret")
        self.assertEqual(baseline.fingerprint(first), baseline.fingerprint(moved))

    def test_different_file_or_rule_changes_the_id(self):
        base = baseline.fingerprint(result("R1", "a/Dockerfile", 4, "x"))
        self.assertNotEqual(base, baseline.fingerprint(result("R1", "b/Dockerfile", 4, "x")))
        self.assertNotEqual(base, baseline.fingerprint(result("R2", "a/Dockerfile", 4, "x")))

    def test_message_case_and_padding_are_ignored(self):
        self.assertEqual(
            baseline.fingerprint(result("R1", "a", 1, "Secret  Found ")),
            baseline.fingerprint(result("R1", "a", 1, "secret found")),
        )


class RoundTrip(unittest.TestCase):
    def test_apply_drops_only_accepted_findings(self):
        doc = document(
            result("R1", "a/Dockerfile", 2, "old"),
            result("R2", "a/Dockerfile", 9, "new"),
        )
        accepted = {baseline.fingerprint(doc["runs"][0]["results"][0])}
        dropped = baseline.apply(doc, accepted)
        self.assertEqual(dropped, 1)
        self.assertEqual([item["ruleId"] for item in doc["runs"][0]["results"]], ["R2"])

    def test_write_then_load_round_trips(self):
        doc = document(result("R1", "a/Dockerfile", 2, "old"))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nested" / "baseline.json"
            written = baseline.write(path, doc)
            self.assertEqual(written, 1)
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload["version"], baseline.FORMAT)
            self.assertEqual(len(baseline.load(path)), 1)
            again = document(result("R1", "a/Dockerfile", 7, "old"))
            self.assertEqual(baseline.apply(again, baseline.load(path)), 1)
            self.assertEqual(again["runs"][0]["results"], [])

    def test_missing_baseline_accepts_nothing(self):
        self.assertEqual(baseline.load(Path("/nonexistent/baseline.json")), set())
        doc = document(result("R1", "a", 1, "x"))
        self.assertEqual(baseline.apply(doc, set()), 0)


if __name__ == "__main__":
    unittest.main()
