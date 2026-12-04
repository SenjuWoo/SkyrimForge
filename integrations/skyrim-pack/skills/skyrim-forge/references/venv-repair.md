# Venv health (Windows): the provider-runtime trap

Forge's MCP server runs from `<root>/.venv/Scripts/python.exe -m skyrim_forge mcp`.
If that venv was created from a **provider runtime cache** python (for example
`~/.cache/codex-runtimes/.../python.exe`), it dies the moment the runtime cache is
deleted or that provider is uninstalled. Symptom: MCP clients (Grok, Claude Code,
Codex) hang at startup waiting on a server that cannot boot; the venv python
prints `No Python at '<runtime cache path>'`. `forge doctor` reports it as
`VENV_EPHEMERAL_BASE_PYTHON` or `VENV_BASE_MISSING`.

Check: read `<root>/.venv/pyvenv.cfg`. If `home =` points into a cache folder, repair:

```text
powershell.exe -NoProfile -File "<root>/Install-AI-Bridge.ps1" -Provider <selected-provider> -BootstrapPython -Yes
```

The owner installer reuses the selected shared base Python and repairs its app
venv; do not download a second base interpreter or borrow a provider cache.
Verify the MCP server answers (it must return JSON, not hang):

```text
printf '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"probe","version":"1"}}}\n' | "<root>/.venv/Scripts/python.exe" -m skyrim_forge mcp
```

Then restart the MCP client. Never build the venv from a provider runtime
python: use a stable interpreter (system Python, `py -3.x`, or `uv`).
