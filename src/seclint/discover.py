"""Walk a tree once and decide which files any engine cares about.

The dispatcher must not scan a whole repository 26 times. It walks once, keeps
the relative paths, and hands each engine only the files it claims.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .registry import Engine

SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    "dist",
    "build",
    ".idea",
    ".vscode",
}

MAX_BYTES = 4 * 1024 * 1024
"""Skip anything bigger; a 200MB blob is not a config file."""


def walk(root: Path, excludes: Iterable[str] = ()) -> list[Path]:
    """Every candidate file under ``root``, with noise directories removed."""
    root = root.resolve()
    if root.is_file():
        return [root]
    skip = tuple(excludes)
    found: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        relative = path.relative_to(root).as_posix()
        if any(part in relative for part in skip):
            continue
        try:
            if path.stat().st_size > MAX_BYTES:
                continue
        except OSError:
            continue
        found.append(path)
    return found


def relative(path: Path, root: Path) -> str:
    """Repository-relative POSIX path, which is what SARIF wants."""
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def plan(
    roots: Iterable[Path], engines: tuple[Engine, ...], excludes: Iterable[str] = ()
) -> tuple[dict[str, list[Path]], int]:
    """Map ``engine.name`` to the files it should scan, and count files walked.

    A file matched by several engines goes to all of them: that overlap is what
    cross-engine corroboration is built on.
    """
    buckets: dict[str, list[Path]] = {engine.name: [] for engine in engines}
    seen: set[Path] = set()
    for root in roots:
        for path in walk(root, excludes):
            if path in seen:
                continue
            seen.add(path)
            base = root if root.is_dir() else root.parent
            label = relative(path, base)
            for engine in engines:
                if engine.matches(label):
                    buckets[engine.name].append(path)
    return buckets, len(seen)