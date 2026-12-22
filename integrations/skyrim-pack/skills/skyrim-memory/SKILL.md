---
name: skyrim-memory
description: Consult the Skyrim evidence registry before substantial mod work so failures already seen in real mods are not repeated.
when_to_use: Before substantial Skyrim creation, repair, debugging, packaging, publishing, plugin, Papyrus, runtime-patching,
  follower, OStim, or DLL work
metadata:
  version: 5.0.0
  updated: '2026-12-22'
  architecture: self-contained-skill-references
  provider_pack_version: 1.0.0
  base_library: Skyrim-Agent-Skills-v6
  error_registry_revision: 4.3.0
---

# Skyrim evidence registry

The error registry and technical lessons are bundled inside this skill:

```text
skyrim-memory\references\
```

There is no separate memory directory to install.

## Start

1. Read `references/GLOBAL-LESSONS.md`.
   Then the settled-results ledgers: `references/SETTLED-RESULTS.md` (authoring, crashes, conflicts,
   FOMOD, assets) and `references/RELEASE-RESULTS.md` (Nexus pages, releases, permissions).
2. Search `references/ERROR-REGISTRY.json` by task tags and symptoms.
3. Read only matching entries and the relevant validation sections.
4. Check the active project's `CURRENT.txt`, `CHANGELOG`, `STATE.md`, and known-good records.
5. Apply the evidence ladder.

## Evidence ladder

1. `user-confirmed-runtime`
2. `runtime-evidenced`
3. `tool-validated`
4. `assistant-claimed`
5. `contradicted`

Conversation text alone is not validation. Promote technical lessons only when
supported by actual artifacts, user feedback, build output, parser results, or
runtime behavior.

## Registry scope

Every entry applies to every model and app. `applies_to` records where a failure was seen, not who can repeat it.

## Project-local learning

Write proposed lessons that hold for one mod project only to:

```text
<Project>\MEMORY\CANDIDATES.md
```

Anything that holds beyond that project goes to the owner of the tool, forge
or skill it is about, through the bundle's `lesson.py drop <owner>`
(`skyrim-forge` for this registry, the pack and Forge). Owners read their
`lesson-inbox/`, not a project's candidates file.

Do not rewrite the bundled registry automatically. Promotion requires
`references/MEMORY-PROMOTION-PROTOCOL.md`.
