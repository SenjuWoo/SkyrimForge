# Nexus Mods publication gate

Forge 4.2 treats “shareable”, “public release”, and “ready for Nexus” as a different operation from private packaging.

A Nexus publication requires a typed `skyrim-forge-nexus-publication-plan/1` document and a complete release-tree audit. Forge does not infer permission from credit, popularity, or the presence of a file on Nexus Mods.

## Workflow

```text
forge nexus-policy-status
forge nexus-scaffold <release-root> NEXUS-PUBLICATION-PLAN.json --mod-name "My Mod" --mod-version 1.0.0 --uploader "Author" --approve
# Fill every rights, permission, content, policy-review and attestation field.
forge nexus-plan-validate NEXUS-PUBLICATION-PLAN.json
forge nexus-audit NEXUS-PUBLICATION-PLAN.json <release-root>
forge nexus-build NEXUS-PUBLICATION-PLAN.json <release-root> <workspace-output> --approve
```

For the "Add changelog" box on the mod page, run `forge nexus-changelog <CHANGELOG file> --mod-version <x.y.z>` and paste its `entry`. Nexus and Vortex draw a bullet for every line of that box, so the entry is one whole change per line with its group in front (`Fixed: ...`), with no blank lines, bullet marks or heading lines.

For an SKSE plugin that links CommonLibSSE-NG, `nexus-audit` wants the DLL declared GPL-3.0-or-later with a `source_code_url`. `forge nexus-source-pack <project> <workspace>\source.zip --binary <shipped DLL> --approve` writes the archive to publish there: the project's source, the exact CommonLibSSE-NG commit, the DLL's hash and build steps. Build output stays out, and the report lists what was left out. A key file, or a file that names a Windows user folder, stops the command: take it out of the project first. The command takes projects made with `forge native-scaffold`; for another layout, pack the same three things yourself: source, exact CommonLib commit, build steps.

`nexus-build` creates:

- a final release tree;
- deterministic ZIP archive;
- Nexus BBCode page;
- credits;
- third-party notices;
- public rights manifest;
- permissions and AI disclosure documents;
- a private compliance audit that is not put in the release ZIP.

## Hard blockers

Forge blocks share-ready status when any bundled file lacks a rights record, redistribution permission is absent, required credit is missing, explicit permission lacks local evidence, Donation Points conflict with asset permissions, original game files are present, public claims lack evidence, adult classifications are incomplete, internet-connected binaries lack the required disclosure and Nexus contact evidence, or the policy review is older than 90 days.

## Human boundary

Forge validates declarations and evidence files. It cannot authenticate authorship, interpret every licence in every jurisdiction, or provide legal advice. The uploader must sign the attestation and remains responsible for the upload.

## Current official-policy evidence

The source lock is reviewed against official Nexus Mods Terms of Service, File Submission Guidelines, Adult Content Guidelines, Donation Points rules, Best Practices and, when selected, event-specific rules. Forge does not scrape Nexus Mods. A review older than 90 days blocks share-ready status.

The Nexus Terms require the uploader to possess all necessary rights and permissions, comply with the original game's terms, understand the licence granted to Nexus and its partners, and avoid prohibited scraping/text-data-mining. File Submission Guidelines require permission as well as credit, truthful claims, accurate categorisation, functional files and more-than-repackaging value for compilations.

## Runtime archive boundary

The generated Nexus page, rights audit and publication checklist live in sibling publication-docs. The release-tree and mod ZIP retain only the staged runtime mod and required original legal files. Changelogs, README/progress/ownership files, tests and backups are refused. Return metadata includes publication_docs.
