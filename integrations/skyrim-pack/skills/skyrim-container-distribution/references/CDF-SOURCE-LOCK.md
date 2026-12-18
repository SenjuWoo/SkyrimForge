
# CDF parser authority

Repository:

```text
SeaSparrowOG/DynamicContainerInventoryFramework
```

Pinned commit:

```text
ebed02e8d5b8068033e2823b3fed8fbd38078ef1
```

Locked claims:

- JSON files are enumerated beneath
  `Data/SKSE/Plugins/ContainerDistributionFramework`.
- `conditions.plugins` is an array of exact plugin names.
- `changes` is an array.
- `add` is an array of exact form strings.
- an unresolved `add` element marks that change for skipping;
- `remove` is one exact form string;
- `removeByKeywords` is an array of exact keyword form strings;
- `count` is an unsigned integer;
- wildcard-like category strings are not expanded by the parser shown in this
  source lock.

Recheck the installed framework and upstream source when the version changes.
