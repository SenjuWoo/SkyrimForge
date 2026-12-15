from __future__ import annotations

import importlib.util
import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from _workflows import workflows_dir


class CIValidationScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        script = Path(__file__).resolve().parents[1] / "scripts" / "validate_repository.py"
        spec = importlib.util.spec_from_file_location("forge_validate_repository", script)
        assert spec and spec.loader
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)

    def test_version_gate_checks_the_installed_canonical_skill(self):
        skill = self.module.ROOT / 'integrations/skyrim-pack/skills/skyrim-forge/SKILL.md'
        original = Path.read_text
        def stale(path, *args, **kwargs):
            text = original(path, *args, **kwargs)
            return text + ' Skyrim Forge ' + '0.0 ' if path == skill else text
        errors=[]
        with patch.object(Path,'read_text',stale):
            self.module.validate_version_sources(errors)
        self.assertTrue(any('integrations/skyrim-pack/skills/skyrim-forge/SKILL.md advertises' in e for e in errors), errors)
        clean=[]
        self.module.validate_version_sources(clean)
        self.assertFalse([e for e in clean if 'skyrim-forge/SKILL.md' in e], 'a version-free skill must pass')
        self.assertFalse((self.module.ROOT/'integrations/skyrim-forge/SKILL.md').exists(),'Unused duplicate skill must not return')

    def test_bump_script_writes_exactly_the_mirrors_the_validator_checks(self):
        import shutil
        import tempfile
        from scripts import bump_version
        report = self.module.validate_version_sources([])
        # The validator adds one non-mirror row: the pack skill must stay version-free.
        self.assertEqual(set(report["sources"]) - set(bump_version.read_mirrors()),
                         {"integrations/skyrim-pack/skills/skyrim-forge/SKILL.md (series)"})
        self.assertLessEqual(set(bump_version.read_mirrors()), set(report["sources"]))
        self.assertEqual(report["result"], "PASS", report)
        self.assertNotIn("writer/native-go/main.go", report["sources"], "the helper has its own NATIVE_VERSION")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for rel, _pattern in bump_version.MIRRORS:
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(self.module.ROOT / rel, root / rel)
            before = {rel: (root / rel).read_bytes() for rel, _ in bump_version.MIRRORS}
            changed = bump_version.write_version("99.98.97", root)
            self.assertEqual(set(changed), {rel for rel, _ in bump_version.MIRRORS})
            self.assertEqual(set(bump_version.read_mirrors(root).values()), {"99.98.97"})
            for rel, data in before.items():
                after = (root / rel).read_bytes()
                self.assertEqual(after.count(b"\r\n"), data.count(b"\r\n"), f"{rel} line endings changed")
                self.assertEqual(after.startswith(b"\xef\xbb\xbf"), data.startswith(b"\xef\xbb\xbf"), rel)

    def test_native_helper_version_is_pinned_apart_from_the_product(self):
        import re
        from skyrim_forge.native_helper import NATIVE_VERSION
        main_go = (self.module.ROOT / "writer/native-go/main.go").read_text(encoding="utf-8")
        self.assertEqual(re.search(r'^const version = "([^"]+)"', main_go, re.M).group(1), NATIVE_VERSION)
        errors = []
        with patch("skyrim_forge.native_helper.NATIVE_VERSION", "0.0.1"):
            self.module.validate_version_sources(errors)
        self.assertTrue(any("NATIVE_VERSION 0.0.1" in error for error in errors), errors)

    def test_python_scope_never_rebuilds_native_binaries(self):
        checks = self.module.validation_checks("python")
        self.assertIn("python", checks)
        self.assertIn("packaging", checks)
        self.assertNotIn("native", checks)
        self.assertNotIn("go", checks)

    def test_full_scope_contains_reproducibility_checks(self):
        checks = self.module.validation_checks("full")
        self.assertIn("native", checks)
        self.assertIn("go", checks)

    def test_unknown_scope_is_rejected(self):
        with self.assertRaises(ValueError):
            self.module.validation_checks("unknown")

    def test_embedded_validator_resolves_root_go_toolchain(self):
        self.assertEqual(
            self.module.GO_TOOLCHAIN,
            "go1.27.5",
            "embedded Forge validator lost the repository-root Go pin",
        )

    def test_embedded_rebuild_helper_resolves_root_go_toolchain(self):
        script = Path(__file__).resolve().parents[1] / "scripts" / "rebuild_native_helpers.py"
        spec = importlib.util.spec_from_file_location("forge_rebuild_native_helpers", script)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(
            module.TOOLCHAIN,
            "go1.27.5",
            "embedded Forge rebuild helper lost the repository-root Go pin",
        )

    def test_portable_report_redacts_paths_inside_nested_json(self):
        home = str(Path.home())
        nested = json.dumps({"path": str(Path.home() / "Private" / "fixture.txt")})
        cleaned = self.module.portable({"raw": home, "nested": nested})
        self.assertEqual(cleaned["raw"], "<HOME>")
        self.assertIn("<HOME>", cleaned["nested"])
        self.assertNotIn(json.dumps(home)[1:-1], cleaned["nested"])

    def test_write_reports_refreshes_manifest_before_validation(self):
        events = []
        report = {"result": "PASS"}
        with patch.object(self.module, "write_manifest", side_effect=lambda: events.append("manifest")), \
             patch.object(self.module, "validate", side_effect=lambda scope: events.append("validate") or report), \
             patch.object(self.module, "write_reports", side_effect=lambda result: events.append("reports")), \
             patch("sys.argv", ["validate_repository.py", "--write-reports", "--scope", "full"]), \
             patch("builtins.print"):
            self.assertEqual(self.module.main(), 0)
        self.assertEqual(events, ["manifest", "validate", "reports"])


class WorkflowPinningTests(unittest.TestCase):
    """CodeQL's init and analyze actions must always run the same release.

    Dependabot raises one pull request per action unless they are grouped, so
    each request bumped half of the pair and every CodeQL run on those branches
    died with "Loaded a configuration file for version '4.37.6', but running
    version '4.36.0'". Four pull requests sat blocked behind it.
    """

    WORKFLOWS = workflows_dir()

    def test_codeql_action_versions_are_pinned_together(self):
        if self.WORKFLOWS is None:
            self.skipTest("no workflows above this subtree")
        pinned = set()
        for workflow in self.WORKFLOWS.glob("*.yml"):
            for match in re.finditer(r"github/codeql-action/\w+@(\S+)", workflow.read_text(encoding="utf-8")):
                pinned.add(match.group(1))
        if not pinned:
            self.skipTest("no CodeQL workflow present")
        self.assertEqual(len(pinned), 1, f"codeql-action steps are pinned to different revisions: {sorted(pinned)}")

    def test_dependabot_groups_the_codeql_pair(self):
        if self.WORKFLOWS is None:
            self.skipTest("no workflows above this subtree")
        # A group for an action nothing uses is not a requirement, it is stale
        # config. The host repository deleted .github/workflows/codeql.yml on
        # 2026-08-27: code scanning DEFAULT SETUP owns CodeQL there, and
        # enabling default setup DISABLES the advanced workflow, so the file
        # had been inert for three days while Dependabot kept raising weekly
        # PRs to bump pins in a workflow that could not run. This test then
        # failed a repository that has no init/analyze pair to split. Guard on
        # the pair existing, the way the sibling test above already does.
        if not any("github/codeql-action" in workflow.read_text(encoding="utf-8")
                   for workflow in self.WORKFLOWS.glob("*.yml")):
            self.skipTest("no CodeQL workflow present")
        config = self.WORKFLOWS.parent / "dependabot.yml"
        if not config.exists():
            self.skipTest("no dependabot configuration present")
        self.assertIn("github/codeql-action", config.read_text(encoding="utf-8"),
                      "dependabot must group codeql-action so the pair cannot be split across pull requests")

    def test_release_tag_lookups_fail_closed_and_strict_preflight_runs(self):
        release = self.WORKFLOWS / "release.yml" if self.WORKFLOWS else None
        if release is None or not release.is_file():
            self.skipTest("no release workflow present")
        workflow = release.read_text(encoding="utf-8")
        self.assertNotIn('if [ -n "$(git ls-remote', workflow)
        self.assertNotIn('if [ -z "$(git ls-remote', workflow)
        self.assertEqual(workflow.count('tag_refs=$(git ls-remote --tags origin'), 2)
        self.assertEqual(workflow.count('|| {'), 2)
        self.assertIn("scripts/preflight.py --release", workflow)
        # The guarded form really aborts: command substitution in `if` does not.
        import shutil, subprocess
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash unavailable for the shell regression")
        # A shell function named git exercises the exact guarded form without
        # depending on PATH lookup, which differs between Git Bash and Linux.
        script = ('git() { return 128; }; set -e; '
                  'tag_refs=$(git ls-remote --tags origin x) || '
                  '{ echo cannot >&2; exit 1; }; echo continued')
        result = subprocess.run([bash, "-c", script], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("continued", result.stdout)

    def test_release_publish_is_idempotent(self):
        # Reruns must verify existing bytes before recovering missing uploads.
        # Never replace assets that downstream consumers may already have pinned.
        release = self.WORKFLOWS / "release.yml" if self.WORKFLOWS else None
        if release is None or not release.is_file():
            self.skipTest("no release workflow present")
        workflow = release.read_text(encoding="utf-8")
        self.assertIn('python scripts/publish_release.py "$TAG" dist', workflow)
        self.assertIn('GH_REPO: ${{ github.repository }}', workflow)
        self.assertNotIn('--clobber', workflow)
        # Self-publishing: only a green, untagged version on the exact main SHA releases,
        # and every downloaded asset must equal the build.
        for gate in ("workflow_run:", "workflows: [CI]", "event == 'push'",
                     "scripts/release_decision.py --ci-green", "git ls-remote --tags origin",
                     'r["name"] != "Publish release"', '-f sha="$SHA"',
                     "gh release download", "sha256sum -c SHA256SUMS.txt", "actions/attest-build-provenance@"):
            self.assertIn(gate, workflow)
        for forbidden in ("gh release delete", "git push --force", "git tag -f"):
            self.assertNotIn(forbidden, workflow)
        # A skipped run is filed under main's newest commit and fails its exact-SHA verdict.
        self.assertNotIn("\n    if: github.event.workflow_run", workflow)
        self.assertIn('if [ "$CI_GREEN" != "true" ]', workflow)


if __name__ == "__main__":
    unittest.main()
