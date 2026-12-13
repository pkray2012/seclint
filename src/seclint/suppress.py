"""Inline suppression: ``# seclint: ignore CRN023 -- reason``.

A baseline accepts a finding somewhere else; a suppression comment accepts it
next to the line it is about, and says why. The reason is not optional: a
suppression without one is reported as a finding of its own and suppresses
nothing, so an approval cannot be written without leaving a trace.

A comment applies to findings on its own line. On a line that holds only the
comment it also applies to the next line, because a Dockerfile ``ENV`` or an
``sshd_config`` keyword has no room for a trailing comment.

Every suppression is counted, so the summary shows how many findings were
approved this way and they cannot rot silently.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from .discover import relative
from .sarif import LEVEL_ORDER, _line, _uri

RULE_ID = "SECLINT001"
LEVEL = "warning"

DIRECTIVE = re.compile(r"#\s*seclint:\s*ignore\b(?P<body>.*)$")

RULE = {
    "id": RULE_ID,
    "name": "SuppressionWithoutReason",
    "shortDescription": {"text": "Inline suppression without a reason"},
    "fullDescription": {
        "text": "A `# seclint: ignore RULE -- reason` comment must name the rules it suppresses "
        "and give a reason after `--`. Without both it suppresses nothing."
    },
    "help": {
        "text": "Write the suppression as `# seclint: ignore RULE -- reason`.",
        "markdown": "Write the suppression as `# seclint: ignore RULE -- reason`.",
    },
    "defaultConfiguration": {"level": LEVEL},
    "properties": {"tags": ["seclint", "suppression"]},
}


@dataclass
class Directive:
    line: int
    rules: tuple[str, ...]
    reason: str
    standalone: bool = False
    applies_to: tuple[int, ...] = field(default_factory=tuple)

    @property
    def problem(self) -> str | None:
        if not self.rules:
            return "suppression names no rule, so it suppresses nothing"
        if not self.reason:
            return "suppression of " + ", ".join(self.rules) + " gives no reason after `--`, so it suppresses nothing"
        return None


def parse_line(text: str, line: int) -> Directive | None:
    """The directive on one line, or None when the line has none."""
    match = DIRECTIVE.search(text)
    if match is None:
        return None
    body = match.group("body")
    if "--" in body:
        rules_part, reason = body.split("--", 1)
    else:
        rules_part, reason = body, ""
    rules = tuple(item for item in re.split(r"[\s,]+", rules_part.strip()) if item)
    standalone = text[: match.start()].strip() == ""
    applies_to = (line, line + 1) if standalone else (line,)
    return Directive(line=line, rules=rules, reason=reason.strip(), standalone=standalone, applies_to=applies_to)


def parse(text: str) -> list[Directive]:
    """Every directive in a file, in line order."""
    found = []
    for number, content in enumerate(text.splitlines(), start=1):
        directive = parse_line(content, number)
        if directive is not None:
            found.append(directive)
    return found


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _finding(uri: str, directive: Directive) -> dict:
    return {
        "ruleId": RULE_ID,
        "level": LEVEL,
        "message": {"text": directive.problem},
        "locations": [
            {
                "physicalLocation": {
                    "artifactLocation": {"uri": uri},
                    "region": {"startLine": directive.line},
                }
            }
        ],
        "properties": {"engine": "seclint", "corroborated": False},
    }


def apply(document: dict, files: Iterable[Path], root: Path) -> int:
    """Drop findings approved by a directive; report directives with no reason.

    ``files`` are the files the scan read, so a reason-less directive is caught
    even on a line no engine objected to. URIs are matched the way
    :func:`seclint.sarif.relativize` writes them, relative to ``root``.

    Returns how many findings were suppressed.
    """
    run = document["runs"][0]
    results = run["results"]

    paths: dict[str, Path] = {}
    for path in files:
        paths.setdefault(relative(path, root), path)
    for result in results:
        uri = _uri(result)
        if uri and uri not in paths:
            candidate = Path(uri)
            paths[uri] = candidate if candidate.is_absolute() else root / candidate

    approved: dict[tuple[str, int], set[str]] = {}
    problems: list[dict] = []
    for uri, path in paths.items():
        text = _read(path)
        if "seclint:" not in text:
            continue
        for directive in parse(text):
            if directive.problem:
                problems.append(_finding(uri, directive))
                continue
            for line in directive.applies_to:
                approved.setdefault((uri, line), set()).update(directive.rules)

    kept = [result for result in results if result.get("ruleId", "") not in approved.get((_uri(result), _line(result)), set())]
    suppressed = len(results) - len(kept)

    if problems:
        kept.extend(problems)
        kept.sort(key=lambda item: (_uri(item).lower(), _line(item), -LEVEL_ORDER.get(item.get("level", "none"), 0)))
        rules = run.setdefault("tool", {}).setdefault("driver", {}).setdefault("rules", [])
        if not any(rule.get("id") == RULE_ID for rule in rules):
            rules.append(dict(RULE))

    run["results"] = kept
    return suppressed
