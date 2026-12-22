# Release process

The one release path for Skyrim Forge. `AGENTS.md` points here. A release ends on the owner's PC with the installed copy updated and its doctor run.

## Repository release

1. Bump the product version: `python scripts/bump_version.py X.Y.Z` writes every mirror; `python scripts/bump_version.py --check` lists them and exits 1 on drift. Patch for fixes, minor when behaviour or the CLI contract changes. Add the `## X.Y.Z (YYYY-MM-DD)` entry at the top of `CHANGELOG.md`.
2. Native helpers: only when `writer/native-go` or the Go pin changed, set the new `NATIVE_VERSION` in `skyrim_forge/native_helper.py` and `writer/native-go/main.go`, then run `python scripts/rebuild_native_helpers.py` twice and require equal SHA-256. It builds with the Go version pinned in `.github/workflows/ci.yml`, `-trimpath`, `-buildvcs=false`, stripped symbols and an empty build ID. Otherwise the helpers and `NATIVE_VERSION` stay as they are.
3. Gate: `python scripts/validate_repository.py --scope full --write-reports`, one pass. It refreshes `MANIFEST.json` before the checks (the only report the tree is checked against) and writes `VALIDATION.json`, `BUILD-RECEIPT.json`, `CHECKSUMS-SHA256.txt` and the SBOM after them. It must print `"result": "PASS"`; its summary gives seconds per check and the `failures` list (check, file, cause). `python scripts/preflight.py` is the quick mode while iterating.
4. Installer check on the final tree, the way a user runs it: Windows PowerShell 5.1 with `PSModulePath` cleared for the child, for example `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Update-Forge.ps1 -Root <a scratch copy of an installed Forge> -SourceDir <extracted release folder> -SkipSetup`. CI's Windows installer job runs `Install-or-Update.ps1` twice on every push.
5. Commit, push `main`, and wait for every check on that exact SHA: CI (unit tests on Windows and Linux, Python 3.11 and current, the reproducible repository gate, the Windows installer run twice, the native helper self-test) and CodeQL. Query open Dependabot, code-scanning and secret-scanning alerts in the same pass.
6. The release workflow tags the validated commit and publishes the ZIP, wheel, source distribution, `SHA256SUMS.txt`, manifest, build receipt, validation report and SBOM. Never push a tag by hand, never move a published tag, never replace a published asset; a mistake gets a new patch version. Rerunning the workflow resumes a partial release when the tag names the same SHA; if the run can no longer be rerun, `gh run rerun <run-id>` is the manual path for the same SHA.
7. Download the assets, verify each against `SHA256SUMS.txt`, extract the ZIP and run `forge.cmd version`, `doctor` and `python forge_mcp.py --check` from outside the extracted folder.
8. Install on this PC: `Update-Forge.ps1 -ReleaseVersion X.Y.Z` from the installed copy (it keeps the previous release as `.forge-backup-*` and ages out older ones), then `skyrim-forge doctor --json`: `result` PASS, the new version, and the `skills` group shows whether every provider's skill copies match the pack by content hash.
9. Record what ran in `RELEASE-LOG.md` and `STATE.md`, refresh `QUALITY.md`, and state separately which installed tools and which Skyrim runtime tests were exercised. Then refresh the manifest, or CI fails on that commit: `python -c "import sys; sys.path.insert(0, 'scripts'); import validate_repository as v; v.write_manifest()"`.

`MANIFEST.json` and the SBOM cover every tracked file except the reports themselves and `.github/`: GitHub edits workflow files through Dependabot, and a manifest that hashed them failed every such pull request.

## Nexus Mods or other public redistribution of a mod

When publication intent is present, run the target-specific rights gate before tagging or uploading:

```text
forge release-validate <release-root> --target nexus --publication-plan NEXUS-PUBLICATION-PLAN.json
forge release-build <release-root> <output.zip> --target nexus --publication-plan NEXUS-PUBLICATION-PLAN.json --approve
```

A generic successful release-tree check proves packaging hygiene only. It must not be described as Nexus-ready. Store permission screenshots, messages, invoices, licence copies, and review notes outside the public archive; Forge hashes them into the private audit without publishing them.
