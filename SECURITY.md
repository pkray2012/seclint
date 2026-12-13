# Security policy

`seclint` is a dispatcher. It runs auditors as subprocesses, merges their SARIF,
and never imports an engine's parser into its own process. That boundary is the
security property this project is built around: a bug in one auditor costs one
file, not the run.

## Reporting

Open a private security advisory on this repository
(`Security` → `Report a vulnerability`) rather than a public issue.

Useful in a report:

- the engine and rule involved (`python -m seclint engines` lists them)
- the smallest input file that reproduces it
- what the dispatcher did wrong: crashed, hung, dropped findings, mis-anchored a
  path, or reported a finding on a line that does not exist

## What counts

- A crafted input that makes the dispatcher hang, exhaust memory, or exit `0`
  when it should have failed.
- A path traversal or symlink trick that makes a scan read files outside the
  target directory.
- A merged report that attributes a finding to the wrong file or line.

## What does not

- A missing rule. Rules belong to the engines; open an issue there (or here, and
  it will be forwarded).
- A false positive or false negative in a rule. Same answer, and please include
  the input — a finding without a reproducible input is a rumour in both
  directions.
- Findings on the intentionally broken files under `tests/fixtures/`. They are
  broken on purpose.

## Supported versions

The latest release on `main`. This is a young project; there is no backport
branch, and pretending otherwise would be dishonest.