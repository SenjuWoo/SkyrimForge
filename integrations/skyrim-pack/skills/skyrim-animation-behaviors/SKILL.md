---
name: skyrim-animation-behaviors
description: Create or diagnose Skyrim animation and behavior integrations involving OAR, BFCO, Nemesis, Pandora, animation
  events, conditions, generated behavior output, and combat compatibility.
compatibility: Windows 10/11; Skyrim Special Edition or Anniversary Edition; PowerShell and Python 3 when bundled scripts
  are used
metadata:
  version: 4.3.0
  updated: '2026-12-30'
  library: overseer-skyrim-agent-skills
  error_registry_revision: 4.3.0
---

# Animation and behavior integration

## Classify the layer

- OAR condition and folder selection;
- animation file and annotation/event data;
- behavior graph source patch;
- Nemesis or Pandora generator input/output;
- BFCO or other combat-framework contract;
- native event hook or Papyrus listener;
- missing animation asset referenced by a behavior graph.

## Missing HKX law

A missing `.hkx` and a missing/generated behavior entry are different failures.

For every missing animation path:

1. normalize the relative path beneath `meshes`;
2. identify the actor/creature behavior graph that references it;
3. locate the owning mod through loose-file conflict data, archive inventories,
   and source manifests;
4. check exact case and path;
5. determine whether the file is:
   - a shipped source asset;
   - a generated behavior output;
   - an optional patch asset;
   - a stale reference to a removed animation;
6. fix the owning source or dependency, then regenerate only when the generator
   actually owns the missing output.

An A-pose suppressor reports or mitigates the symptom. It cannot create a missing
animation.

Custom creature paths such as `Actors\<Creature>\Animations\...` normally
require the creature mod's own movement set or a compatible creature behavior
patch. Nemesis/Pandora should not be prescribed as a universal cure because
they cannot invent absent custom assets.

## Editing clip annotations

Forge has no `.hkx` annotation writer. serde-hkx `hkxc` (3.0.0 verified) reads
and writes Skyrim SE clips: `hkxc convert -i <clip.hkx> -o <clip.xml> -v xml`,
edit the annotation track, then `-v amd64` back. Its round trip is not
byte-identical (class signatures, float last bits, packing), so copy every
clip whose annotations do not change byte for byte and send only edited clips
through it; re-read each written clip and compare its annotations with the
intended set. A same-length text change can be a byte patch instead. Shipped
event annotations are not time-sorted; keep the `animmotion`/`animrotation`
block last.

## Serving behavior files from an SKSE plugin

Nemesis and Pandora write their output into `Data`. A native plugin can instead
hand the game another file when it opens one, without any game address:

- `SkyrimSE.exe` 1.6.1170 opens loose character project and behavior `.hkx`
  files, and `meshes\animationdatasinglefile.txt` and
  `animationsetdatasinglefile.txt`, through its own `KERNEL32.dll` imports.
  Replace the entries in the executable's import table from `SKSEPlugin_Load`,
  before the first behavior file is opened.
- Hook both `CreateFileW` and `CreateFileA`: in a logged run the projects came
  through `W` before the main menu and through `A` at cell load, and the two
  animation data files through `A`.
- To answer "does it exist" as well, hook `GetFileAttributesA`,
  `GetFileAttributesExA` and `FindFirstFileA`; the executable imports no `W`
  form of these. `forge skse-audit-imports <SkyrimSE.exe>` lists them for
  another game version.
- Call the pointer that was in the table before, not `KERNEL32` directly: other
  plugins (disk cache mods) hook the same two functions.

Limits: a file inside a BSA is read from the archive; only the game's try for a
loose copy goes through these calls. Open Animation Replacer lists its folders
itself, so its files must really be in `Data`. In the run every served file also
existed loose in `Data`: a file that exists only in the plugin's own folder is
not proven in game, and neither is Mod Organizer 2.

## Workflow

1. Record exact framework and generator versions.
2. Inspect source behavior/mod files, not only generated output.
3. Resolve animation event names from source or known working files.
4. Map conflicts by graph, node, annotation, condition priority, and output owner.
5. Make one source-level change, regenerate, and compare outputs.
6. Keep generated outputs in their own versioned mod.
7. Test first/third person, sex variants, weapon classes, NPC/player paths,
   creatures, interruptions, paired animations, and relevant transitions.
8. Route crashes to `skyrim-crash-diagnostics`.

## Validation

Run:

```text
scripts\audit_missing_animations.py --log <APoseFix-log> --root <deployed-mod-root>
```

The script checks loose files and optional supplied archive-inventory text. It
does not parse BSA archives and must label archive coverage accordingly.
