# Release process

`AGENTS.md` holds the short version. This file adds the reasons and the publication gate.

## Repository release

1. Bump the five version mirrors together (`skyrim_forge/version.py`, `VERSION.txt`, `CURRENT.txt`, `server.json`, `START-HERE.bat`) and `pyproject.toml`; `python scripts/preflight.py` fails when they disagree.
2. Rebuild the native helpers only when `writer/native-go` or the Go pin changed: `python scripts/rebuild_native_helpers.py`. It reads the Go version from `go-version` in `.github/workflows/ci.yml` and builds with `-trimpath`, `-buildvcs=false`, stripped symbols and an empty build ID. Run it twice and require equal SHA-256.
3. Run `python scripts/validate_repository.py --scope full --write-reports` **twice**. The report files hash the tree they ship with, so a source change makes the committed manifest stale by definition: the first pass rewrites the evidence and may fail on that staleness, the second pass is the gate and must return `PASS`. A third run without `--write-reports` confirms idempotence. The output ends with a `failures` list (check, file, cause); `python scripts/preflight.py` is the quick mode while iterating.
4. Commit, push, and wait for every check on that exact SHA: CI (unit tests on Windows and Linux, the reproducible repository gate, the Windows installer run twice, the native helper self-test) and CodeQL. Query open Dependabot, code-scanning and secret-scanning alerts in the same pass.
5. The release workflow tags the validated commit and publishes the ZIP, wheel, source distribution, `SHA256SUMS.txt`, manifest, build receipt, validation report and SBOM. Rerunning it resumes a partial release when the tag names the same SHA. It never rebuilds an existing tag. If the run can no longer be rerun, `gh run rerun <run-id>` is the manual path for the same SHA; do not move the tag.
6. Download the assets, verify each against `SHA256SUMS.txt`, extract the ZIP and run `forge.cmd version`, `doctor` and an MCP handshake from outside the extracted folder.
7. Update the live install with `Update-Forge.ps1 -ReleaseVersion <version>` and run `skyrim-forge doctor`.
8. State separately which installed tools and which Skyrim runtime tests were actually exercised.

`MANIFEST.json` and the SBOM cover every tracked file except the reports themselves and `.github/`: GitHub edits workflow files through Dependabot, and a manifest that hashed them failed every such pull request.

## Nexus Mods or other public redistribution of a mod

When publication intent is present, run the target-specific rights gate before tagging or uploading:

```text
forge release-validate <release-root> --target nexus --publication-plan NEXUS-PUBLICATION-PLAN.json
forge release-build <release-root> <output.zip> --target nexus --publication-plan NEXUS-PUBLICATION-PLAN.json --approve
```

A generic successful release-tree check proves packaging hygiene only. It must not be described as Nexus-ready. Store permission screenshots, messages, invoices, licence copies, and review notes outside the public archive; Forge hashes them into the private audit without publishing them.
