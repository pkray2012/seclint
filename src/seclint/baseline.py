"""Accepted findings, remembered between runs.

A repository with forty pre-existing findings can never adopt a gate that fails
on all forty. A baseline says "these are known, tell me only what is new" and
turns the tool from a demo into something a real codebase can switch on.

A finding is identified by rule, file and message — deliberately not by line,
so reformatting a file or inserting a line above does not resurrect everything.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

FORMAT = 1


def _fields(result: dict) -> tuple[str, str, str]:
    rule = result.get("ruleId", "") or ""
    uri = ""
    for location in result.get("locations", []) or []:
        artifact = (location.get("physicalLocation", {}) or {}).get("artifactLocation", {}) or {}
        if artifact.get("uri"):
            uri = artifact["uri"]
            break
    message = (result.get("message", {}) or {}).get("text", "") or ""
    return rule, uri, message


def fingerprint(result: dict) -> str:
    """Stable id for one finding, insensitive to line numbers and ordering."""
    rule, uri, message = _fields(result)
    normalised = " ".join(message.split()).lower()
    blob = f"{rule}|{uri}|{normalised}".encode("utf-8")
    return hashlib.sha1(blob).hexdigest()[:16]


def build(document: dict) -> dict:
    """Turn a merged report into a baseline document."""
    entries = []
    seen = set()
    for result in document["runs"][0]["results"]:
        key = fingerprint(result)
        if key in seen:
            continue
        seen.add(key)
        rule, uri, message = _fields(result)
        entries.append(
            {
                "fingerprint": key,
                "rule": rule,
                "uri": uri,
                "level": result.get("level", "none"),
                "message": message.strip()[:200],
            }
        )
    entries.sort(key=lambda entry: (entry["uri"], entry["rule"], entry["message"]))
    return {"version": FORMAT, "accepted": entries}


def write(path: Path, document: dict) -> int:
    payload = build(document)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(payload["accepted"])


def load(path: Path) -> set[str]:
    """Fingerprints from a baseline file; missing file means nothing is accepted."""
    if not path.exists():
        return set()
    payload = json.loads(path.read_text(encoding="utf-8"))
    entries = payload.get("accepted") or payload.get("findings") or []
    return {entry.get("fingerprint", "") for entry in entries if entry.get("fingerprint")}


def apply(document: dict, accepted: set[str]) -> int:
    """Drop findings present in the baseline; return how many were dropped."""
    if not accepted:
        return 0
    results = document["runs"][0]["results"]
    kept = [result for result in results if fingerprint(result) not in accepted]
    dropped = len(results) - len(kept)
    document["runs"][0]["results"] = kept
    return dropped

