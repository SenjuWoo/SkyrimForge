"""The compiled records worker against a plugin Forge wrote, through the command line.

Needs the .NET SDK and a NuGet restore, so it runs where FORGE_RECORDS_WORKER=1 (one Windows CI job).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COUNT = 1500


@unittest.skipUnless(os.environ.get("FORGE_RECORDS_WORKER") == "1", "set FORGE_RECORDS_WORKER=1 to build and run the .NET worker")
class RecordsWorker(unittest.TestCase):
    def forge(self, *arguments: str) -> dict:
        env = {key: value for key, value in os.environ.items() if not key.startswith("SKYRIM_FORGE")}
        done = subprocess.run([sys.executable, "-m", "skyrim_forge", "--config", str(self.config), *arguments, "--json"],
                              cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=900)
        self.assertEqual(done.returncode, 0, f"{arguments}\n{done.stdout}\n{done.stderr}")
        return json.loads(done.stdout)

    def test_it_builds_and_reads_back_what_plugin_build_wrote(self) -> None:
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        work = Path(folder.name).resolve() / "ws"
        work.mkdir()
        self.config = work.parent / "config.toml"
        self.config.write_text(f"[paths]\nworkspace_root = {json.dumps(str(work))}\n[safety]\nallow_external_processes = true\n", encoding="utf-8")
        names = [f"ForgeWorkerKeyword{index:04}" for index in range(COUNT)]
        plan = work / "plan.json"
        plan.write_text(json.dumps({"schema": "skyrim-forge-plugin-plan/1", "output": "Worker.esp", "plugin_type": "esp", "masters": [],
                                    "operations": [*({"record": "KYWD", "editor_id": name} for name in names),
                                                   {"record": "FLST", "editor_id": "ForgeWorkerList", "forms": ["@" + name for name in names]},
                                                   {"record": "FLST", "editor_id": "ForgeWorkerPair", "forms": ["@" + names[0]] * 2}]}), encoding="utf-8")
        data = work / "Data"
        data.mkdir()
        self.forge("plugin-build", str(plan), str(data), "--approve")
        plugins = work / "plugins.txt"
        plugins.write_text("*Worker.esp\n", encoding="utf-8")
        order = ("--plugins-file", str(plugins), "--root", str(data))

        self.forge("worker-build", "--approve")
        found = self.forge("records-find", *order, "--editor-id", "ForgeWorkerList", "--exact")
        self.assertEqual([item["type"] for item in found["results"]], ["FLST"])
        key = found["results"][0]["formkey"]
        pair = self.forge("records-find", *order, "--editor-id", "ForgeWorkerPair", "--exact")["results"][0]["formkey"]
        self.assertEqual(len(self.forge("records-show", *order, pair)["links"]), 1, "a repeated link is listed once")
        overview = self.forge("records-show", *order, key, "--fields")
        self.assertIn(f"{COUNT} entries", overview["fields"]["Items"])
        # The whole list, far past the size at which ordinary tool output is cut, each link with its EditorID.
        items = self.forge("records-show", *order, key, "--fields", "Items")["fields"]["Items"]
        self.assertEqual([item.split()[-1] for item in items], names)


if __name__ == "__main__":
    unittest.main()
