"""Merge many engines' SARIF into one document, and mark corroboration.

Two engines flagging the same line is not duplicate noise, it is the strongest
signal in the report: independent parsers agreeing that a specific byte
position is wrong. Deduplication and corroboration therefore have to be
distinct operations — dedupe within one engine, corroborate across engines.
"""

from __future__ import annotations

from pathlib import Path

SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
VERSION = "2.1.0"
LEVEL_ORDER = {"none": 0, "note": 1, "warning": 2, "error": 3}


def _uri(result: dict) -> str:
    for location in result.get("locations", []) or []:
        physical = location.get("physicalLocation", {}) or {}
        artifact = physical.get("artifactLocation", {}) or {}
        if artifact.get("uri"):
            return artifact["uri"]
    return ""


def _line(result: dict) -> int:
    for location in result.get("locations", []) or []:
        physical = location.get("physicalLocation", {}) or {}
        region = physical.get("region", {}) or {}
        if region.get("startLine"):
            return int(region["startLine"])
    return 0


def _text(result: dict) -> str:
    message = result.get("message", {}) or {}
    return message.get("text", "") or ""


def relativize(document: dict, root: Path) -> dict:
    """Rewrite absolute artifact URIs as paths relative to the scanned root.

    Accepts a full SARIF document or a single run; engines return one or the
    other depending on how many files they merged internally.
    """
    runs = document.get("runs") if "runs" in document else [document]
    for run in runs or []:
        for result in run.get("results", []) or []:
            for location in result.get("locations", []) or []:
                physical = location.get("physicalLocation", {}) or {}
                artifact = physical.get("artifactLocation", {}) or {}
                uri = artifact.get("uri")
                if not uri:
                    continue
                path = Path(uri)
                if path.is_absolute():
                    try:
                        artifact["uri"] = path.resolve().relative_to(root.resolve()).as_posix()
                    except ValueError:
                        artifact["uri"] = uri.replace("\\", "/")
                else:
                    artifact["uri"] = uri.replace("\\", "/")
    return document


def dedupe_key(result: dict) -> tuple[str, str, int, str]:
    return (result.get("ruleId", ""), _uri(result), _line(result), _text(result))


def merge(runs: list[tuple[str, dict]], tool_name: str = "seclint", version: str = "0.1.0") -> dict:
    """Combine ``(engine_name, sarif_document)`` pairs into one SARIF document."""
    document = {
        "$schema": SCHEMA,
        "version": VERSION,
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": tool_name,
                        "version": version,
                        "informationUri": "https://github.com/xuange-hu/seclint",
                        "rules": [],
                    }
                },
                "results": [],
            }
        ],
    }
    driver = document["runs"][0]["tool"]["driver"]
    results: list[dict] = []
    seen_rules: dict[str, dict] = {}
    seen_keys: set[tuple[str, str, int, str]] = set()

    for engine_name, payload in runs:
        engine_runs = payload.get("runs") if "runs" in payload else [payload]
        for run in engine_runs or []:
            for rule in (run.get("tool", {}).get("driver", {}) or {}).get("rules", []) or []:
                rule_id = rule.get("id")
                if rule_id and rule_id not in seen_rules:
                    seen_rules[rule_id] = _dedupe_tags(rule)
            for result in run.get("results", []) or []:
                properties = result.setdefault("properties", {})
                properties.setdefault("engine", engine_name)
                key = dedupe_key(result)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                results.append(result)

    driver["rules"] = list(seen_rules.values())
    corroborate(results)
    results.sort(key=lambda item: (_uri(item).lower(), _line(item), -LEVEL_ORDER.get(item.get("level", "none"), 0)))
    document["runs"][0]["results"] = results
    return document


def _dedupe_tags(rule: dict) -> dict:
    """Engines emit their own tags, and some emit the same tag twice.

    The SARIF schema forbids duplicate array items, and GitHub's upload action
    enforces it — a report rejected at upload is a report nobody reads.
    """
    tags = (rule.get("properties") or {}).get("tags")
    if isinstance(tags, list):
        seen: list[str] = []
        for tag in tags:
            if tag not in seen:
                seen.append(tag)
        rule["properties"]["tags"] = seen
    return rule


def corroborate(results: list[dict]) -> None:
    """Mark findings that two different engines place on the same file and line."""
    sites: dict[tuple[str, int], set[str]] = {}
    for result in results:
        engine = (result.get("properties", {}) or {}).get("engine", "")
        line = _line(result)
        if not engine or line <= 0:
            continue
        sites.setdefault((_uri(result), line), set()).add(engine)
    for result in results:
        properties = result.setdefault("properties", {})
        engines = sites.get((_uri(result), _line(result)), set())
        if len(engines) > 1:
            properties["corroborated"] = True
            properties["corroboration"] = sorted(engines)
        else:
            properties.setdefault("corroborated", False)


def summarise(document: dict) -> dict:
    """Counts used by the text report, the CLI exit code and the MCP tool."""
    results = document["runs"][0]["results"]
    by_level = {"error": 0, "warning": 0, "note": 0, "none": 0}
    for result in results:
        level = result.get("level", "none")
        by_level[level] = by_level.get(level, 0) + 1
    corroborated = sum(1 for result in results if (result.get("properties", {}) or {}).get("corroborated"))
    files = sorted({_uri(result) for result in results if _uri(result)})
    return {
        "total": len(results),
        "by_level": by_level,
        "corroborated": corroborated,
        "files": files,
        "max_level": max((result.get("level", "none") for result in results), key=lambda level: LEVEL_ORDER.get(level, 0), default="none"),
    }