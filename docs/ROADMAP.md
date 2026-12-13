# Roadmap

Ordered by what makes the product more useful to a user who has never heard of
it, not by what is easiest.

## Shipped — 0.2

- [x] Dispatch table: file name decides the engine
- [x] Subprocess isolation, one process per file, engines in parallel
- [x] URI re-anchoring so heterogeneous engines can merge
- [x] Dedupe within an engine, corroborate across engines
- [x] `text` / `json` / `sarif` output, `--fail-on` exit codes
- [x] MCP server with three tools, newline and `Content-Length` framing
- [x] Five engines vendored: `layerlint`, `docklint`, `secretsweep`, `sshdguard`, `cronlint`
- [x] Both SARIF transports: stdout, and `--sarif PATH` for file-only engines
- [x] `--baseline` / `--write-baseline`: adopt the gate on a repo that already fails
- [x] 32 tests, including one that fails if corroboration silently drops to zero

## Next — 0.3 (highest value first)

- [x] **Wider overlap.** Compose joined Dockerfile in having three engines that
  can triangulate on one line (`docklint`, `composelint`, `secretsweep`).
- [x] **`tlslint` on certificates** (`*.pem`, `*.crt`, `*.der`), offline.
- [ ] **`envlint` on `.env` files**, so the remaining category gets the same
  treatment.
- [ ] **Inline suppression comments.** `# seclint: ignore CRN023 -- reason`,
  with the reason required and the suppression counted in the summary so it
  cannot rot silently.
- [ ] **GitHub Action on the marketplace.** `action.yml` exists; it needs a
  published tag and a listing.
- [ ] **`seclint diff`.** Scan two refs and report only findings introduced by
  the change. This is what makes it usable on a 200k-line repo.

## Later — 1.0

- [ ] **Remaining engines from the fleet.** Each one is a `vendor/` copy plus a
  registry row (see [engines.md](engines.md)): `tlslint`, `sudolint`, `envlint`,
  `sysctllint`, `nginxlint`, `pamguard`, `firewalllint`.
- [ ] **Severity normalisation.** Engines disagree on what "high" means. Publish
  one scale mapped from each engine's own levels, and say in the report which
  mapping was used.
- [ ] **Findings as a graph.** Cross-file relationships the current per-file
  model cannot see: a cron job calling a script that sshd exposes, a compose
  service mounting the key that a Dockerfile bakes in.
- [ ] **`--watch` mode** for local development loops.

## Explicitly not planned

- Writing our own rules. Rule depth belongs to the upstream engines; duplicating
  it would make this another mediocre linter instead of a good dispatcher.
- A hosted dashboard. The report is SARIF, and GitHub already renders it.
- A plugin API that imports engines in-process. The subprocess boundary is what
  makes a broken engine cheap, and that trade is not worth a little speed.