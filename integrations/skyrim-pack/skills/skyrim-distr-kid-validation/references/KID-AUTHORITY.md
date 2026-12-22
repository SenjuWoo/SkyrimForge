# KID parser authority

Pinned source commit: `16c4da40918d9353522b154e754ba205929d95ab` (KID 5.0.1, 2026-12-07). The row grammar and the
type table are the same as in 4.0.6 (`895df224d4964dc9723460038eb533bfff06d860`).

**Folder:** 5.0 and newer load `*_KID.ini` only from `Data\KeywordItemDistributor\`, without subfolders. 4.x loads
them only from `Data\`. The in-game box about files left in `Data\` appears only while the new folder holds no
config; otherwise those files are ignored without a message. A copy in both places works on both versions.
A skipped row is logged as `FAIL - missing type` or `FAIL - invalid type`.

Re-verified 2026-10-10 against KID 4.1.0 (`99adaaa1d8cefe320524802b57e91723f66b1c7c`):
the row grammar, type lookup, `|` sections, `,`/`+` filter separators and
chance parsing are unchanged (regex library and CommonLib refactor only).
Behaviour differences: chance rolls use a new RNG, so which items a percentage
row picks can differ from 4.0.x; the MGEF trait also reads a book's spell and
an armor/weapon enchantment. KID is GPL-3.0 from 4.1.0 (MIT before).

An ordinary row is split into:

```text
Keyword target | Type | Filters | Traits | Chance
```

The parser reads only present positions, but it returns without registering the
row when `Type` remains `kNone`. `GetType` performs an exact lookup against the
human-readable type array. Consequently:

```text
Weapon       valid
Magic Effect valid
WEAP         invalid ordinary type
MGEF         invalid ordinary type
blank field  invalid ordinary type
```

KID `ExclusiveGroup` is a separate key with `GroupName|KeywordFormFilters`; it
must not be forced through ordinary Keyword-row validation.
