"""`forge runtime-logs`: what the last game launch says, from log lines in the shape SKSE and plugins write."""
from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path

from skyrim_forge.errors import ValidationError
from skyrim_forge.runtime_logs import analyze

SKSE = """SKSE64 runtime: initialize (version = 2.2.8 01064920 01DD8F466D06EFB1, os = 6.2 (9200))
checking plugin Good.dll
checking plugin Old Hook.dll
plugin Old Hook.dll (00000001 Old Hook 01000000) disabled, incompatible with current version of the game 0 (handle 0)
checking plugin NeedsHelper.dll
plugin NeedsHelper.dll (00000001 NeedsHelper 01000000) couldn't load plugin 126 (handle 0)
checking plugin msdia140.dll
plugin msdia140.dll (00000000  00000000) no version data 0 (handle 0)
plugin Good.dll (00000001 Good (by A) 01000000) loaded correctly (handle 1)
"""


class RuntimeLogTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def write(self, name: str, text: str, age_hours: float = 0) -> None:
        path = self.folder / name
        path.write_text(text, encoding="utf-8")
        stamp = time.time() - age_hours * 3600
        os.utime(path, (stamp, stamp))

    def test_a_refused_dll_is_named_with_its_cause_and_a_helper_dll_is_not_a_failure(self) -> None:
        self.write("skse64.log", SKSE)
        report = analyze(self.folder)
        self.assertEqual(report["result"], "FAIL")
        self.assertEqual(report["last_launch"]["game"], "1.6.1170")
        self.assertEqual((report["last_launch"]["dlls_checked"], report["last_launch"]["loaded"]), (4, 1))
        self.assertEqual([row["dll"] for row in report["not_loaded"]], ["Old Hook.dll", "NeedsHelper.dll"])
        self.assertIn("other game versions", report["not_loaded"][0]["meaning"])
        self.assertEqual(report["not_loaded"][1]["windows_error"], 126)
        self.assertIn("missing", report["not_loaded"][1]["meaning"])
        self.assertEqual(report["no_skse_export"], ["msdia140.dll"])

        self.write("skse64.log", "".join(line for line in SKSE.splitlines(True) if "disabled" not in line and " 126 " not in line))
        self.assertEqual(analyze(self.folder)["result"], "PASS")

    def test_repeats_collapse_and_only_real_levels_count(self) -> None:
        self.write("skse64.log", SKSE)
        self.write("SkyPatcher.log", "".join(f"[19:26:50:551][critical] leveled Lists {index:08X} Form not found: Item{index}\n"
                                             for index in range(300)))
        self.write("Good.log", "[10:00:00.000] [1] [I] fine\n[10:00:00.001] [1] [E] could not open 0x12\n"
                               "[10:00:00.002] [1] [info] removed '[E] Dark Belt'\n[ C]     plugin.esm\n")
        self.write("Native.log", "[10:00:00.000] [critical] Failed to find the id within the address library: 123\n")
        rows = {row["log"]: row for row in analyze(self.folder)["logs_with_errors"]}
        self.assertEqual((rows["SkyPatcher.log"]["lines"], rows["SkyPatcher.log"]["kinds"]), (300, 1))
        self.assertEqual(rows["Good.log"]["lines"], 1)
        self.assertIn("does not support this game version", rows["Native.log"]["top"][0]["meaning"])

    def test_logs_of_earlier_launches_stay_out_and_a_crash_is_put_first(self) -> None:
        self.write("skse64.log", SKSE)
        self.write("Removed Mod.log", "[error] old\n", age_hours=72)
        self.write("Good.1.log", "[error] rotated\n")
        self.write("crash-2026-12-18-19-27-38.log", "Unhandled exception\n")
        report = analyze(self.folder)
        self.assertEqual(report["logs_with_errors"], [])
        self.assertEqual(report["scanned"]["from_earlier_launches"], 1)
        self.assertEqual(report["crash_logs"], ["crash-2026-12-18-19-27-38.log"])

    def test_one_plugin_gets_its_verdict_and_the_end_of_its_log(self) -> None:
        self.write("skse64.log", SKSE)
        self.write("Good.log", "\n".join(f"[info] step {index}" for index in range(100)))
        report = analyze(self.folder, plugin="good.dll")
        self.assertEqual((report["result"], report["plugin"]["skse"]), ("PASS", {"good.dll": "loaded correctly"}))
        self.assertEqual(report["plugin"]["tail"]["lines"][-1], "[info] step 99")
        self.assertEqual(analyze(self.folder, plugin="Old Hook")["result"], "FAIL")
        self.assertIn("not deployed", analyze(self.folder, plugin="Nowhere")["plugin"]["skse"])

    def test_a_folder_without_an_skse_log_says_what_to_do(self) -> None:
        with self.assertRaisesRegex(ValidationError, "skse64_loader"):
            analyze(self.folder)


if __name__ == "__main__":
    unittest.main()
