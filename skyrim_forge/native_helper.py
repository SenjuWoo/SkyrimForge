"""The version the bundled Go helper reports: `SkyrimForge.Native <NATIVE_VERSION> go`.

It is independent of the product version (skyrim_forge/version.py). Bump it only when
writer/native-go or the Go pin changes, set the same value in writer/native-go/main.go and rebuild
both helpers twice byte-identical in that commit (scripts/rebuild_native_helpers.py). A docs-only or
Python-only release leaves the helpers, and this value, untouched.
"""
NATIVE_VERSION = "6.18.0"
