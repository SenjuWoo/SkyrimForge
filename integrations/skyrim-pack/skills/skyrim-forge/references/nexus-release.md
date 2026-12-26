# Public and Nexus Mods releases

Treat any user request containing **shareable**, **public release**, **publish**, **Nexus**,
**upload**, **release page**, or equivalent intent as a publication workflow, not ordinary ZIP
creation.

Required sequence:

1. Run `forge nexus-policy-status` and review the current official Nexus Mods policy pages. Do not scrape Nexus Mods or infer permission settings from cached snippets.
2. Run `forge nexus-scaffold` when no publication plan exists.
3. Inventory every bundled file and replace catch-all ownership entries with accurate rights records.
4. Obtain evidence for third-party permissions. Credit is never permission. Never invent, paraphrase, or fabricate an author's consent.
5. Record dependencies that are required but not redistributed.
6. Verify game terms, project/asset licences, collaborator credits, Donation Points compatibility, executable/network behaviour, adult-content classification, claim evidence, and AI assistance.
7. The uploader must review and accept the attestation. An AI must never sign it or set `responsibility_accepted=true` without the user's explicit confirmation.
8. Load `skyrim-nexus-publishing` and `visual-verification`. Produce the final BBCode, crop-safe hero, proof-oriented gallery/video, captions, alt text and media-rights inventory from the exact release. Do not substitute concept/generated art for gameplay evidence.
9. For an SKSE plugin that links CommonLib, write its source archive with `forge nexus-source-pack` and publish it as `source_code_url`. Run `forge nexus-audit` and require `share_ready: true`. A normal ZIP, successful build, lint pass or xEdit pass is never sufficient for public sharing.
10. Run `forge nexus-build` for the final tree, public rights documents, private audit and ZIP.
11. Still require one real Vortex and MO2 installation test before publication.

A normal `release-build` is not sufficient when public sharing is intended. Use
`release-build --target nexus --publication-plan ...` or `nexus-build`.

Never call a mod Nexus-compliant merely because its files compile or lint. The rights gate,
content classification, truthful mod-page claims, uploader attestation and current policy review
are separate mandatory evidence.
