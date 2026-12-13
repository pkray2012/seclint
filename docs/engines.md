# Adding an engine

An engine is any package that can do this and print a SARIF 2.1.0 document:

```bash
python -m <package> scan <path> <its own sarif flags>
```

If the package meets that contract, `seclint` can dispatch to it. It does not
need to be modified, imported or aware that `seclint` exists.

## Four steps

**1. Copy the package under `vendor/`.**

```bash
cp -r path/to/src/<package> vendor/<package>
```

`vendor/` is on `PYTHONPATH` for every subprocess the runner starts, so the
engine resolves exactly like an installed package would. Nothing else changes:
the engine keeps its own version, its own tests and its own releases upstream.

**2. Add one row to `src/seclint/registry.py`.**

```python
Engine(
    name="tlslint",                       # what --only and reports call it
    module="tlslint",                     # python -m tlslint
    patterns=("*.conf.tls", "tls.yml"),   # what it owns
    description="TLS config audit: protocol floor, cipher allow-list, cert chain",
    command=("scan", "{path}", "--sarif"),# {path} is substituted
    scope="file",                         # "file" or "dir"
    category="network",
    upstream="https://github.com/xuange-hu/tlslint",
),
```

- `{path}` is the only template variable. Use it wherever the engine expects the
  target.
- Flags differ between engines — `layerlint` needs `--sarif -`, `docklint` needs
  `--format sarif`, the others take a bare `--sarif`. That is exactly why the
  command is a per-engine template rather than a global flag.
- `scope="file"` runs one process per owned file and isolates failures.
  `scope="dir"` runs once over the whole root, for engines that reason across
  files (compose plus Dockerfile, include graphs, `Match` block context).

**3. Add a fixture that the engine actually flags.**

Put a deliberately broken sample under `tests/fixtures/`, then assert the rule
ids appear in `scan --format json`. A fixture that produces zero findings tests
nothing.

**4. Document the rule depth gap.**

If two engines overlap, say so in the README table. Overlap is what makes
corroboration fire, and users should know which pairs can produce `▲`.

## What the dispatcher guarantees you

- Your engine is never imported into the `seclint` process, so a `sys.exit`,
  a hung socket or a `RecursionError` costs one file.
- Your URIs are re-anchored before merge. Emit whatever you like — absolute,
  root-relative or bare file name — as long as the result is reachable.
- Your rules are preserved verbatim in `tool.driver.rules`, including
  `help.markdown` and `security-severity`, so code scanning renders your
  remediation text and not a generic one.

## What it will not do

- It will not tune your rules. Beyond an inline
  `# seclint: ignore RULE -- reason` comment, which `seclint` applies after the
  merge, suppression belongs in your engine's own ignore mechanism, invoked
  through your `command` template.
- It will not merge findings from the same engine with different rule ids. Two
  rules on one line are two findings, on purpose.