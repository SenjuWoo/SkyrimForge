# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 6.21.2
Commit: b5d8ca2f2d94
Date: 2026-12-30
Assessor: maintainer pass on 6.21.2 for what it changed (the two pins and two skill texts), no independent checker; 6.21.0 had a maintainer pass before release, then two rounds by an independent checker who tried to break the new commands with own inputs; every reproduced defect is fixed and has a test. The rest stands as assessed on 6.20.0 to 6.20.6; earlier evidence is in RELEASE-LOG.md
Verdict: usable-with-gaps
Bar: the fleet AI-first contract (bounded listings with --full, --json usage envelope on stdout with next, installed-skill drift by content hash, one release path ending at the live install) plus this repo's own RELEASING.md gate

| Dimension | Score | Evidence |
|---|---|---|
| Configured load order (6.21.1) | 4 | run: `load-order` without arguments resolves 182 full and 2,750 light plugins on a real install, where 6.21.0 stopped; cmd: `test_conflicts_seq` 11 OK. |
| Works as asked (every requested feature, end to end) | 4 | run: typed plans to a delivered ZIP through the command line (plugin, KID 5 config, BC7 and BC1 textures, FOMOD, archive bytes checked); `plan` routes read for 16 plain-language requests; `native-scaffold` and `native-build` on CommonLibSSE-NG v22.7.0 from source with PE audit and `release-validate` PASS; `bodyslide-oracle` with the real BodySlide 6.2.0 on installed outfits (identical files pass; a moved vertex, a swapped or cut-off mesh, a missing weight mesh and three kinds of damaged slider data each fail); `nexus-source-pack` and the Mantella check on real and damaged input; `records-show --fields` on Skyrim.esm for a weapon, spell, magic effect, NPC with scripts and the MQ101 quest; `runtime-logs` on a real log folder of 399 files |
| Output quality (look, feel, sound, craft against the bar) | 4 | run: BC7 textures at 49 to 55 dB PSNR against the source PNG, generated patterns tile without a seam, uncompressed DDS no longer swaps red and blue; listings stay under 8 KB (doctor, capabilities, runtime-logs 5.7 KB, a 170 KB quest summed up in 6 KB) |
| Robustness (errors, edge cases, bad input, other mods/apps) | 3 | run: a failed native build names the compiler's error lines and keeps the log; worker answers past 20,000 characters parse; wrong commands exit 2 with a suggestion; an unknown record field lists the real ones. Gap: no in-game runtime proof (PLAN G1) |
| Code and data health (structure, no dead or copied leftovers) | 4 | run: `scripts/bump_version.py --check` without drift, byte-identical packaged references checked by the gate, four copied provider files and ten copies of one adapter block removed from the skill pack, two stale docs removed |
| Install, docs and packaging (a stranger can use it) | 4 | run: `tests/test_release_inventory.py` builds ZIP, wheel and sdist and finds every named file; PowerShell installer tests on Windows PowerShell 5.1. 6.20.2 is installed live with `Update-Forge.ps1`, doctor PASS; `tests/test_skyrim_pack_ownership.py` (22 tests on real folders) passes on 6.20.2 |
| Evidence (what was really run or seen, not assumed) | 4 | run: for 6.21.2 a scaffolded plugin built from source on v22.7.0 (547 steps), the upgrade notes compile as static assertions against the new headers and fail against the old ones, the mirrored angle was recomputed for 360 directions (178 wrong before, none after), the three Community Shaders files Forge relies on are the same blobs in both releases, and the file functions named in the animation skill were read from the import table of a 1.6.1170 executable; its run-time part comes from the log of an earlier game session; the full gate passes locally (686 tests, 12 skipped), and `Update-Forge.ps1 -SkipSetup` took a scratch copy of the 6.21.1 install to 6.21.2 under Windows PowerShell 5.1. Earlier: full gate with reports PASS, preflight PASS, new tests shown to fail on the broken behaviour (KID folder, light flag, truncated worker answer, Grok profile folder). For 6.21.0: 52 tests for the new commands, preflight PASS, ten runs of the real BodySlide with nothing left behind; the full gate runs in CI. For 6.20.6: the 27 installer tests pass, one of them holds a file open for eight seconds during the rename back. For 6.20.5: 130 affected tests and preflight pass, the upgrade notes compile as static assertions against the v22.4.0 headers, the new slot test fails on the old table; the full gate runs in CI, not here |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- No in-game proof that a built DLL, plugin or framework config loads (PLAN G1); native proof is static PE inspection.
- KID 5, BOS 4, AOS 3 and CRD 5 folders come from upstream source and release notes, not from a game run.

## Not checked
- In-game runtime (SKSE load, FOMOD through MO2 or Vortex, dialogue audio): PLAN G1.

## Next to raise the score
- Runtime proof of a generated plugin in game (PLAN G1).
