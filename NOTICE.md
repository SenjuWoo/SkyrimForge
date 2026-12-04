# Notices

Skyrim Forge does not bundle Bethesda game files, Creation Kit files, xEdit binaries, LOOT binaries, Wrye Bash files, Mod Organizer 2, Vortex, SKSE, CKPE, or third-party mod assets.

The bundled xEdit Pascal scripts are original Forge integration scripts written against the public xEdit scripting API. External applications retain their own licenses and distribution terms.

## SPDX schema

`references/spdx-2.3.schema.json` is the unmodified SPDX 2.3 JSON schema from the SPDX specification (CC-BY-3.0). See `references/SPDX-SCHEMA-PROVENANCE.md`. It is used only by tests to validate the generated SBOM.

## houseCARL

Forge does not ship houseCARL or its skills. `Install-HouseCarl.ps1` downloads the pinned houseCARL release by Avick3110 (<https://github.com/Avick3110/houseCARL>, GPL-3.0-only), verifies its SHA-256, and installs the server and the skills that release carries. They stay under houseCARL's licence.

The pack's `housecarl` skill (setup helper, Vortex load-order shim and notes) started from houseCARL's files and remains under GPL-3.0-only; the full text is `integrations/skyrim-pack/skills/housecarl/LICENSE`. The MIT licence of the rest of Forge does not apply to that directory.
