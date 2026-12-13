# Changelog

## 0.2.0 — 2026-12-14

**Three engines now agree on the same line, and a real repository can adopt the gate.**

- `secrets` engine: `secretsweep` vendored, scanning every text file. On the
  bundled fixture, `layerlint`, `docklint` and `secretsweep` all flag the same
  `ENV DB_PASSWORD` line — the first three-way corroboration in the report.
- Support for engines that only write SARIF to a file (`--sarif PATH`) instead
  of stdout. `secretsweep` is one; the dispatcher uses a temp file per run.
- `--baseline` / `--write-baseline`: accept the findings a repository already
  has, report only what is new. Fingerprints are rule + file + message, so moving
  code around does not resurrect the baseline.
- Report: `N accepted by the baseline` in text, `summary.suppressed` in JSON,
  rule column capped so long ids no longer push every message off-axis.
- Engines that scan a directory now report the number of files they actually
  flagged instead of the number of files they were handed.
- 32 tests (was 26).

## 0.1.0 — 2026-12-13

First public cut: dispatch table, four engines (`layerlint`, `docklint`,
`sshdguard`, `cronlint`), URI re-anchoring, cross-engine corroboration,
text/json/SARIF output, `--fail-on` exit codes, MCP server, CI on three
platforms.
