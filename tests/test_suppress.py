"""Inline suppression: approved at the line, with a reason, and counted."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from seclint import report, suppress

ROOT = Path(__file__).resolve().parents[1]


def result(rule, uri, line, level="warning"):
    return {
        "ruleId": rule,
        "level": level,
        "message": {"text": rule},
        "locations": [
            {
                "physicalLocation": {
                    "artifactLocation": {"uri": uri},
                    "region": {"startLine": line},
                }
            }
        ],
        "properties": {"engine": "cron"},
    }


def document(*results):
    return {"version": "2.1.0", "runs": [{"tool": {"driver": {"rules": []}}, "results": list(results)}]}


def rules_of(doc):
    return [(item["ruleId"], item["locations"][0]["physicalLocation"]["region"]["startLine"]) for item in doc["runs"][0]["results"]]


class Parse(unittest.TestCase):
    def test_trailing_comment_with_reason(self):
        directive = suppress.parse_line("*/1 * * * * /usr/local/bin/run  # seclint: ignore CRN023 -- intentional heartbeat", 4)
        self.assertEqual(directive.rules, ("CRN023",))
        self.assertEqual(directive.reason, "intentional heartbeat")
        self.assertIsNone(directive.problem)
        self.assertEqual(directive.applies_to, (4,))

    def test_several_rules(self):
        directive = suppress.parse_line("x  # seclint: ignore CRN023, CRN054 CRN052 -- lock is in the script", 1)
        self.assertEqual(directive.rules, ("CRN023", "CRN054", "CRN052"))

    def test_comment_alone_also_covers_the_next_line(self):
        directive = suppress.parse_line("  # seclint: ignore DRL012 -- dev image only", 7)
        self.assertEqual(directive.applies_to, (7, 8))

    def test_missing_or_empty_reason_is_a_problem(self):
        for text in ("x # seclint: ignore CRN023", "x # seclint: ignore CRN023 --", "x # seclint: ignore CRN023 --   "):
            self.assertIn("no reason", suppress.parse_line(text, 1).problem, text)

    def test_missing_rule_is_a_problem(self):
        self.assertIn("no rule", suppress.parse_line("x # seclint: ignore -- because", 1).problem)

    def test_unrelated_comments_are_not_directives(self):
        self.assertIsNone(suppress.parse_line("x # seclint is great", 1))
        self.assertIsNone(suppress.parse_line("x # ignore CRN023 -- reason", 1))


class Apply(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.root = Path(self._folder.name)

    def tearDown(self):
        self._folder.cleanup()

    def write(self, text):
        path = self.root / "crontab"
        path.write_text(text, encoding="utf-8")
        return path

    def test_drops_only_the_named_rule_on_that_line(self):
        path = self.write("* * * * * run  # seclint: ignore CRN023 -- intentional heartbeat\n* * * * * other\n")
        doc = document(result("CRN023", "crontab", 1), result("CRN054", "crontab", 1, "error"), result("CRN023", "crontab", 2))
        self.assertEqual(suppress.apply(doc, [path], self.root), 1)
        self.assertEqual(rules_of(doc), [("CRN054", 1), ("CRN023", 2)])

    def test_standalone_comment_covers_the_line_below(self):
        path = self.write("# seclint: ignore CRN023 -- intentional heartbeat\n* * * * * run\n* * * * * other\n")
        doc = document(result("CRN023", "crontab", 2), result("CRN023", "crontab", 3))
        self.assertEqual(suppress.apply(doc, [path], self.root), 1)
        self.assertEqual(rules_of(doc), [("CRN023", 3)])

    def test_suppression_without_reason_is_a_finding_and_suppresses_nothing(self):
        path = self.write("* * * * * run  # seclint: ignore CRN023\n")
        doc = document(result("CRN023", "crontab", 1))
        self.assertEqual(suppress.apply(doc, [path], self.root), 0)
        self.assertEqual(rules_of(doc), [("CRN023", 1), (suppress.RULE_ID, 1)])
        added = doc["runs"][0]["results"][1]
        self.assertEqual(added["level"], "warning")
        self.assertEqual(added["properties"]["engine"], "seclint")
        self.assertEqual([rule["id"] for rule in doc["runs"][0]["tool"]["driver"]["rules"]], [suppress.RULE_ID])

    def test_reasonless_directive_is_found_even_where_no_engine_objected(self):
        path = self.write("0 3 * * * backup  # seclint: ignore CRN023\n")
        doc = document()
        self.assertEqual(suppress.apply(doc, [path], self.root), 0)
        self.assertEqual(rules_of(doc), [(suppress.RULE_ID, 1)])

    def test_text_report_ends_with_the_count(self):
        path = self.write("* * * * * run  # seclint: ignore CRN023 -- intentional heartbeat\n")
        doc = document(result("CRN023", "crontab", 1), result("CRN054", "crontab", 1, "error"))
        count = suppress.apply(doc, [path], self.root)
        text = report.to_text(doc, [], "0", 1, 1, 0, count)
        self.assertEqual(text.splitlines()[-1], "1 suppressed")
        self.assertEqual(report.exit_code(doc, "error"), 1)

    def test_text_report_ends_with_the_count_when_everything_is_suppressed(self):
        path = self.write("* * * * * run  # seclint: ignore CRN023 -- intentional heartbeat\n")
        doc = document(result("CRN023", "crontab", 1))
        count = suppress.apply(doc, [path], self.root)
        lines = report.to_text(doc, [], "0", 1, 1, 0, count).splitlines()
        self.assertEqual(lines[-2:], ["no findings", "1 suppressed"])
        self.assertEqual(report.exit_code(doc, "note"), 0)


def run(*args, cwd):
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(ROOT / "src"), str(ROOT / "vendor")])
    env["NO_COLOR"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "-m", "seclint", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        cwd=cwd,
        timeout=180,
    )


class Cli(unittest.TestCase):
    def scan(self, crontab, *args):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "crontab").write_text(crontab, encoding="utf-8")
            return run("scan", "crontab", "--only", "cron", *args, cwd=folder)

    def test_suppressed_rule_disappears_and_is_counted(self):
        finished = self.scan("* * * * * /usr/local/bin/run  # seclint: ignore CRN023 -- intentional heartbeat\n", "--fail-on", "none")
        self.assertEqual(finished.returncode, 0, finished.stderr)
        self.assertNotIn("CRN023", finished.stdout)
        self.assertIn("CRN054", finished.stdout)
        self.assertEqual(finished.stdout.strip().splitlines()[-1], "1 suppressed")

    def test_fail_on_still_sees_unsuppressed_findings(self):
        finished = self.scan("* * * * * /usr/local/bin/run  # seclint: ignore CRN023 -- intentional heartbeat\n", "--fail-on", "error")
        self.assertEqual(finished.returncode, 1, "CRN054 is an error and was not suppressed")

    def test_suppression_without_reason_is_reported(self):
        finished = self.scan("* * * * * /usr/local/bin/run  # seclint: ignore CRN023\n", "--format", "json", "--fail-on", "none")
        payload = json.loads(finished.stdout)
        rules = [item["rule"] for item in payload["findings"]]
        self.assertIn(suppress.RULE_ID, rules)
        self.assertIn("CRN023", rules, "a reason-less suppression must not suppress")
        self.assertEqual(payload["summary"]["inline_suppressed"], 0)

    def test_report_without_suppressions_says_zero(self):
        finished = self.scan("0 3 * * * /usr/bin/backup >/dev/null 2>&1\n", "--fail-on", "none")
        self.assertEqual(finished.stdout.strip().splitlines()[-1], "0 suppressed")


if __name__ == "__main__":
    unittest.main()
