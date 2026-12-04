# Install the Forge-owned houseCARL payload; keep newer copies and user settings.
[CmdletBinding()]
param([string]$SourceZip, [switch]$SkipSetup, [switch]$CheckOnly)
$ErrorActionPreference='Stop'
# Shared MSIX AppData guard: a new %LOCALAPPDATA%\houseCARL or Skyrim-Forge folder must be visible to every app.
$ForgeAppDataHelper=Join-Path $PSScriptRoot 'scripts\Forge-AppData.ps1'
if (-not (Test-Path -LiteralPath $ForgeAppDataHelper -PathType Leaf)) { throw "Forge helper missing: $ForgeAppDataHelper. Re-extract the complete Forge release." }
. $ForgeAppDataHelper
$version=[version]'2.2.1'
$digest='9f5cb81a9dd79ef7a61b64a98d583e61e586f0b0cabfeb6ea7302c114937b07f'
function Get-HouseCarlCandidates([string[]]$McpPaths,[string[]]$Roots) {
    $all=@($McpPaths)
    foreach ($hint in $Roots) {
        if (-not $hint) { continue }
        foreach ($relative in @('server\housecarl-mcp.exe','housecarl-mcp.exe','housecarl\server\housecarl-mcp.exe')) { $all+=Join-Path $hint $relative }
    }
    return @($all | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) } | Select-Object -Unique)
}
function Get-HouseCarlLocation([string]$Executable) {
    $directory=Split-Path -Parent $Executable
    $owner=if ((Split-Path -Leaf $directory) -ieq 'server') { Split-Path -Parent $directory } else { $directory }
    return [pscustomobject]@{root=$owner;server=$directory;mcp=$Executable}
}
function Get-HouseCarlPluginVersion([string]$Root) {
    $manifest=Join-Path $Root '.claude-plugin\plugin.json'
    if (-not (Test-Path -LiteralPath $manifest -PathType Leaf)) { return $null }
    # An unreadable manifest counts as stale (0.0.0) so the pinned plugin files replace it, with a backup.
    try { $text=[string](Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json).version } catch { $text='' }
    if ($text -notmatch '^(\d+\.\d+\.\d+)') { Write-Warning "Unreadable houseCARL plugin version in $manifest; treating it as stale."; return [version]'0.0.0' }
    return [version]$Matches[1]
}
# The upstream plugin files that sit beside server\. Before 6.14.0 only server\ was replaced, so a
# 2.2.0 server ran under 2.1.x skills that call a tool 2.2.0 refuses (housecarl_skypatcher_layer).
# Anything else in the root (user notes, .cbmignore) is never touched.
function Update-HouseCarlPluginPayload([string]$PayloadRoot,[string]$Root,[string]$Backup,
        [string[]]$Items=@('skills','.claude-plugin','.mcp.json','README.md','CHANGELOG.md','LICENSE','THIRD-PARTY-NOTICES.txt')) {
    New-Item -ItemType Directory -Force -Path $Backup | Out-Null
    $touched=New-Object System.Collections.Generic.List[string]
    try {
        foreach ($name in $Items) {
            $source=Join-Path $PayloadRoot $name
            if (-not (Test-Path -LiteralPath $source)) { continue }
            $target=Join-Path $Root $name
            $touched.Add($name)
            if (Test-Path -LiteralPath $target) { Move-Item -LiteralPath $target -Destination (Join-Path $Backup $name) }
            Copy-Item -LiteralPath $source -Destination $target -Recurse -Force
        }
    } catch {
        # Undo every item this run touched: restore what was moved aside, delete what was newly added.
        foreach ($name in $touched) {
            $target=Join-Path $Root $name; $saved=Join-Path $Backup $name
            if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Recurse -Force }
            if (Test-Path -LiteralPath $saved) { Move-Item -LiteralPath $saved -Destination $target }
        }
        throw
    }
}
$candidates=Get-HouseCarlCandidates -McpPaths @($env:HOUSECARL_MCP,[Environment]::GetEnvironmentVariable('HOUSECARL_MCP','User')) -Roots @($env:HOUSECARL_ROOT,[Environment]::GetEnvironmentVariable('HOUSECARL_ROOT','User'),(Join-Path $env:LOCALAPPDATA 'houseCARL'))
$existing=@($candidates | ForEach-Object {
    $text=[Diagnostics.FileVersionInfo]::GetVersionInfo($_).FileVersion
    if ($text -notmatch '(\d+\.\d+\.\d+)') { throw "Cannot determine houseCARL version; preserve and inspect: $_" }
    [pscustomobject]@{path=$_;version=[version]$Matches[1]}
} | Sort-Object version -Descending) | Select-Object -First 1
$location=if($existing) { Get-HouseCarlLocation $existing.path } else { Get-HouseCarlLocation (Join-Path $env:LOCALAPPDATA 'houseCARL\server\housecarl-mcp.exe') }
$root=$location.root; $server=$location.server; $mcp=$location.mcp
# A flat layout (exe directly in the root) has no plugin files to manage.
$layered=$root -ne $server
$pluginVersion=if ($layered) { Get-HouseCarlPluginVersion $root } else { $null }
$needServer=(-not $existing) -or ($existing.version -lt $version)
# Plugin files are refreshed only for the pinned server; a newer server keeps its own.
$stalePlugin=[bool]($layered -and $pluginVersion -and ($pluginVersion -lt $version) -and ((-not $existing) -or ($existing.version -le $version)))
$needPlugin=($layered -and -not $existing) -or $stalePlugin
if ($CheckOnly) {
    if ($needServer) { throw 'houseCARL install/update required.' }
    if ($stalePlugin) { throw "houseCARL plugin files $pluginVersion are older than server $($existing.version); their skills can name tools the server refuses. Rerun Install-HouseCarl.ps1." }
    $pluginNote=if ($pluginVersion) { "; plugin $pluginVersion" } else { '' }
    Write-Host "houseCARL $($existing.version) verified: $mcp$pluginNote"; return
}
$work=Join-Path $env:LOCALAPPDATA ('Skyrim-Forge\housecarl-work\'+[guid]::NewGuid().ToString('N'))
try {
    if ($needServer -or $needPlugin) {
        if ([IO.Path]::GetFullPath($server).TrimEnd('\') -eq [IO.Path]::GetPathRoot([IO.Path]::GetFullPath($server)).TrimEnd('\')) { throw 'Refusing a drive-root tool installation.' }
        if (Test-Path -LiteralPath (Join-Path $root '.git')) { throw 'Update this houseCARL source checkout with Git; installer will not replace it.' }

        $null=Initialize-ForgeRealAppDataDir -Path $work
        if (-not $SourceZip) {
            $SourceZip=Join-Path $work 'houseCARL-2.2.1.zip'
            Invoke-WebRequest 'https://github.com/Avick3110/houseCARL/releases/download/v2.2.1/houseCARL-2.2.1.zip' -OutFile $SourceZip -UseBasicParsing
        }
        if ((Get-FileHash -LiteralPath $SourceZip -Algorithm SHA256).Hash -ine $digest) { throw 'houseCARL archive checksum mismatch.' }
        $extract=Join-Path $work 'extract'
        Expand-Archive -LiteralPath $SourceZip -DestinationPath $extract
        $payload=@(Get-ChildItem -LiteralPath $extract -Filter housecarl-mcp.exe -File -Recurse)
        if ($payload.Count -ne 1) { throw 'houseCARL archive must contain one server.' }
        $null=Initialize-ForgeRealAppDataDir -Path $root
    }
    if ($needServer) {
        $stage=Join-Path (Split-Path -Parent $server) ('.housecarl-stage-'+[guid]::NewGuid().ToString('N'))
        if (Test-Path -LiteralPath $server) { Copy-Item -LiteralPath $server -Destination $stage -Recurse } else { New-Item -ItemType Directory -Path $stage | Out-Null }
        Copy-Item -Path (Join-Path $payload[0].DirectoryName '*') -Destination $stage -Recurse -Force
        # App settings are user-owned; payload updates never replace them.
        if (Test-Path -LiteralPath $server) {
            Get-ChildItem -LiteralPath $server -Filter 'appsettings*.json' -File | ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $stage -Force }
        }
        $backup=Join-Path (Split-Path -Parent $server) ('.housecarl-backup-'+[guid]::NewGuid().ToString('N'))
        $hadServer=Test-Path -LiteralPath $server
        try {
            if ($hadServer) { Move-Item -LiteralPath $server -Destination $backup }
            Move-Item -LiteralPath $stage -Destination $server
            if (-not (Test-Path -LiteralPath (Join-Path $server 'housecarl-mcp.exe'))) { throw 'Installed houseCARL server missing.' }
        } catch {
            if ($hadServer -and (Test-Path -LiteralPath $backup)) {
                if (Test-Path -LiteralPath $server) { Remove-Item -LiteralPath $server -Recurse -Force }
                Move-Item -LiteralPath $backup -Destination $server
            }
            throw
        }
        Write-Host "houseCARL $version installed; last good server retained at $backup"
    }
    if ($needPlugin) {
        $payloadRoot=Split-Path -Parent $payload[0].DirectoryName
        $pluginBackup=Join-Path $root ('.housecarl-plugin-backup-'+[guid]::NewGuid().ToString('N'))
        Update-HouseCarlPluginPayload -PayloadRoot $payloadRoot -Root $root -Backup $pluginBackup
        Write-Host "houseCARL $version plugin files installed; previous files retained at $pluginBackup"
    }
    if (-not ($needServer -or $needPlugin)) { Write-Host "houseCARL $($existing.version) kept: $root" }
    [Environment]::SetEnvironmentVariable('HOUSECARL_ROOT',$root,'User')
    [Environment]::SetEnvironmentVariable('HOUSECARL_MCP',$mcp,'User')
    $env:HOUSECARL_ROOT=$root; $env:HOUSECARL_MCP=$mcp
    # New skill files reach every provider Forge already installed into, so no provider keeps the previous release's.
    if ($needPlugin) {
        . (Join-Path $PSScriptRoot 'scripts\Provider-Skills.ps1')
        foreach ($target in @(Get-ForgeSkillLedgerTargets)) { $null = Sync-ForgeHouseCarlSkills -Provider $target.Provider -SkillsRoot $target.SkillsRoot }
    }
    if (-not $SkipSetup) {
        & (Join-Path $PSScriptRoot 'integrations\skyrim-pack\skills\housecarl\scripts\Setup-HouseCarl.ps1') -WireGrok:$false -WireCodex:$false -Quiet
    }
} catch {
    $failure=$_
    # The failure log is best effort: a log problem must not replace the real cause.
    try {
        $logs=Initialize-ForgeRealAppDataDir -Path (Join-Path $env:LOCALAPPDATA 'Skyrim-Forge\logs')
        Add-Content -LiteralPath (Join-Path $logs 'housecarl-install.log') -Value ("$(Get-Date -Format o) version=$version root=$root failure="+$failure.Exception.Message)
    } catch { Write-Warning "houseCARL failure log unavailable: $($_.Exception.Message)" }
    throw $failure
} finally {
    $workRoot=[IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'Skyrim-Forge\housecarl-work'))+'\'
    if ([IO.Path]::GetFullPath($work).StartsWith($workRoot,[StringComparison]::OrdinalIgnoreCase) -and (Test-Path -LiteralPath $work)) { Remove-Item -LiteralPath $work -Recurse -Force }
}
