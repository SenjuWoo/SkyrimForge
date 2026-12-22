---
name: skyrim-base-object-swapper
description: Author current Skyrim Base Object Swapper sectioned pipe syntax and validate version-sensitive swaps.
compatibility: Windows 10/11; Skyrim Special Edition or Anniversary Edition; exact installed framework version must be verified
metadata:
  version: 4.4.0
  updated: '2026-12-22'
  library: overseer-skyrim-agent-skills
  error_registry_revision: 4.3.0
---

# Base Object Swapper

This skill owns the sectioned pipe grammar of Skyrim BOS, verified in source from 3.4.1 to 4.0.0
(`references/BOS-AUTHORITY.md`).

## Where the file goes

BOS 4.0 and newer load `*_SWAP.ini` only from `Data\BaseObjectSwapper\` (no subfolders); BOS 3.x loads them only
from `Data\`. BOS 4 warns about files left in `Data\` only while its own folder is empty, so one other mod in that
folder hides the problem. Ship for the version the user has, or put a copy in both places. `forge lint <folder>`
reports files a current BOS will not load, and `framework-build` with profile `bos-4.0` writes the new folder.

## Sections and entries

```ini
[Forms]
OriginalBase|SwapBase|PropertyOverrides|Chance

[References]
OriginalReference|SwapBase|PropertyOverrides|Chance

[Transforms]
OriginalBaseOrReference|PropertyOverrides|Chance

[Properties]
OriginalBaseOrReference|PropertyOverrides|Chance
```

`[Forms|<conditions>]` limits a section. In both versions a comma means any entry may match and `-` excludes. BOS 4.0
adds `A+B+C` (all must match), `*Part` (part of a keyword EditorID) and FormLists (any entry). When exact and
`*` entries share one header, one of each kind must match. There is no `Base = Swap` dialect.

## Transform grammar

`pos`, `rot` (absolute), `posR`, `rotR` (relative) take three numbers or `min/max` ranges; `scale`, `scaleA` take one;
`flags`, `flagsC` take hexadecimal values. Spaces after the commas are fine. A value that is not a number throws in
the parser.

The log lines `failed to process rotR(147.9`, `355.9`, `82.7)` mean the property sits in field 2 of `[Forms]` or
`[References]`. That field is the swap base and splits on every comma:

```ini
[References]
0x123~A.esp|rotR(0,0,90)            ; wrong: field 2 is the swap base
[Transforms]
0x123~A.esp|rotR(0,0,90)            ; right
```

## Conflict law

The last config alphabetically wins. That identifies priority, not semantic
correctness. Resolve the actual reference, cell/worldspace, qualifiers, patch
intent, and expected transform before renaming or deleting a config.

## Mandatory validation

Run both tools:

```text
python ..\skyrim-distr-kid-validation\scripts\lint_framework_configs.py <directory>
python scripts\audit_bos_configs.py <directory>
```

`audit_bos_configs.py` reports duplicate targets and properties written in the swap field.
