# Release chain

For a release, prefer this order:

```text
framework lint
plugin/header and record inspection
xEdit fixed-script check when configured
Papyrus freshness verification
asset/release-tree validation
FOMOD plan validation, branch simulation, and generated-tree validation when applicable
semantic diff
package to a new version
report remaining in-game tests
```

`forge plan "release <mod>"` returns the matching commands for the installed version.
`forge check <mod folder>` reports the four evidence tiers; `runtime` stays `NOT RUN` until the
mod has been loaded in game.
