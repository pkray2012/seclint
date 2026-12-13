"""Merge behaviour is the product promise: one report, no duplicates, visible agreement."""

import unittest

from seclint import sarif


def result(rule, line, level="warning", engine="a", message="boom", uri="Dockerfile"):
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
        "properties": {"engine": engine},
    }


def document(*results, name="a", rules=("R1",)):
    return {
        "version": "2.1.0",
        "runs": [
            {
                "tool": {"driver": {"name": name, "version": "0.1.0", "rules": [{"id": rule} for rule in rules]}},
                "results": list(results),
            }
        ],
    }


class Merge(unittest.TestCase):
    def test_two_engines_on_one_line_are_corroborated(self):
        merged = sarif.merge(
            [
                ("dockerfile", document(result("LYR104", 5, engine="dockerfile"), rules=("LYR104",))),
                ("docklint", document(result("DCK010", 5, engine="docklint"), name="docklint", rules=("DCK010",))),
            ]
        )
        results = merged["runs"][0]["results"]
        self.assertEqual(len(results), 2)
        for item in results:
            self.assertTrue(item["properties"]["corroborated"])
            self.assertEqual(item["properties"]["corroboration"], ["dockerfile", "docklint"])

    def test_same_engine_duplicate_is_dropped(self):
        merged = sarif.merge(
            [
                (
                    "dockerfile",
                    document(result("LYR104", 5), result("LYR104", 5), rules=("LYR104",)),
                )
            ]
        )
        self.assertEqual(len(merged["runs"][0]["results"]), 1)

    def test_different_lines_are_not_corroborated(self):
        merged = sarif.merge(
            [
                ("a", document(result("R1", 1, engine="a"), rules=("R1",))),
                ("b", document(result("R2", 2, engine="b"), name="b", rules=("R2",))),
            ]
        )
        for item in merged["runs"][0]["results"]:
            self.assertFalse(item["properties"]["corroborated"])

    def test_rules_from_every_engine_survive(self):
        merged = sarif.merge(
            [
                ("a", document(rules=("LYR104", "LYR106"))),
                ("b", document(name="b", rules=("SHD001",))),
            ]
        )
        ids = [rule["id"] for rule in merged["runs"][0]["tool"]["driver"]["rules"]]
        self.assertEqual(ids, ["LYR104", "LYR106", "SHD001"])

    def test_results_sorted_by_file_then_line(self):
        merged = sarif.merge(
            [
                (
                    "a",
                    document(
                        result("R1", 9),
                        result("R2", 2),
                        result("R3", 1, uri="a-crontab"),
                        rules=("R1", "R2", "R3"),
                    ),
                )
            ]
        )
        order = [(item["locations"][0]["physicalLocation"]["artifactLocation"]["uri"], item["locations"][0]["physicalLocation"]["region"]["startLine"]) for item in merged["runs"][0]["results"]]
        self.assertEqual(order, [("a-crontab", 1), ("Dockerfile", 2), ("Dockerfile", 9)])

    def test_summary_counts_levels_and_corroboration(self):
        merged = sarif.merge(
            [
                ("a", document(result("R1", 1, level="error", engine="a"), rules=("R1",))),
                ("b", document(result("R2", 1, level="note", engine="b"), name="b", rules=("R2",))),
            ]
        )
        summary = sarif.summarise(merged)
        self.assertEqual(summary["total"], 2)
        self.assertEqual(summary["by_level"]["error"], 1)
        self.assertEqual(summary["by_level"]["note"], 1)
        self.assertEqual(summary["corroborated"], 2)
        self.assertEqual(summary["max_level"], "error")


class Relativize(unittest.TestCase):
    def test_absolute_uri_becomes_relative(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            target = root / "sub" / "Dockerfile"
            target.parent.mkdir(parents=True)
            target.write_text("FROM scratch\n", encoding="utf-8")
            doc = result("R1", 3)
            doc["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] = str(target)
            sarif.relativize({"results": [doc]}, root)
            self.assertEqual(
                doc["locations"][0]["physicalLocation"]["artifactLocation"]["uri"],
                "sub/Dockerfile",
            )

    def test_uri_outside_root_is_kept_but_normalised(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as other:
            outside = Path(other) / "x.txt"
            outside.write_text("x\n", encoding="utf-8")
            doc = result("R1", 3)
            doc["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] = str(outside)
            sarif.relativize({"results": [doc]}, Path(root))
            self.assertEqual(
                doc["locations"][0]["physicalLocation"]["artifactLocation"]["uri"],
                outside.as_posix(),
            )


if __name__ == "__main__":
    unittest.main()

class RuleMetadata(unittest.TestCase):
    def test_duplicate_tags_are_removed(self):
        """GitHub rejects a SARIF upload whose rule tags repeat."""
        from seclint import sarif

        rule = {"id": "X1", "properties": {"tags": ["docker", "docker", "security"]}}
        self.assertEqual(sarif._dedupe_tags(rule)["properties"]["tags"], ["docker", "security"])

    def test_merge_dedupes_tags_from_a_vendored_engine(self):
        from seclint import sarif

        payload = {
            "runs": [
                {
                    "tool": {"driver": {"name": "e", "rules": [
                        {"id": "R1", "properties": {"tags": ["a", "a", "b"]}}
                    ]}},
                    "results": [],
                }
            ]
        }
        document = sarif.merge([("e", payload)])
        tags = document["runs"][0]["tool"]["driver"]["rules"][0]["properties"]["tags"]
        self.assertEqual(tags, ["a", "b"])
