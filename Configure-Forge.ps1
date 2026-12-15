[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$Python = Join-Path $Root '.venv\Scripts\python.exe'
# -P keeps the caller's folder off sys.path; this root goes first (no empty entry, which would mean the working directory).
$env:PYTHONPATH = (@($Root) + @($env:PYTHONPATH -split ';' | Where-Object { $_ })) -join ';'
if (-not (Test-Path -LiteralPath $Python)) { throw 'Install Forge first.' }

Write-Host 'Skyrim Forge core configuration' -ForegroundColor Cyan
$Workspace = Read-Host 'Workspace root (blank keeps current)'
if ($Workspace) { & $Python -P -m skyrim_forge config-set workspace_root $Workspace; if ($LASTEXITCODE) { throw 'Workspace update failed.' } }
$Data = Read-Host 'Skyrim Data directory (blank keeps current)'
if ($Data) { & $Python -P -m skyrim_forge config-set skyrim_data $Data; if ($LASTEXITCODE) { throw 'Skyrim Data update failed.' } }
$Plugins = Read-Host 'plugins.txt path (blank keeps current)'
if ($Plugins) { & $Python -P -m skyrim_forge config-set plugins_file $Plugins; if ($LASTEXITCODE) { throw 'plugins.txt update failed.' } }
$External = Read-Host 'Enable external process execution? [y/N]'
if ($External -match '^(?i:y|yes)$') { & $Python -P -m skyrim_forge config-set allow_external_processes true }
& $Python -P -m skyrim_forge doctor
