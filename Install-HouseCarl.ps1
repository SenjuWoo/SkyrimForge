# Install the Forge-owned houseCARL payload; keep newer copies and user settings.
[CmdletBinding()]
param([string]$SourceZip, [switch]$SkipSetup, [switch]$CheckOnly)
$ErrorActionPreference='Stop'
# Shared MSIX AppData guard: a new %LOCALAPPDATA%\houseCARL or Skyrim-Forge folder must be visible to every app.
$ForgeAppDataHelper=Join-Path $PSScriptRoot 'scripts\Forge-AppData.ps1'
if (-not (Test-Path -LiteralPath $ForgeAppDataHelper -PathType Leaf)) { throw "Forge helper missing: $ForgeAppDataHelper. Re-extract the complete Forge release." }
. $ForgeAppDataHelper
$version=[version]'2.2.3'
$digest='9ccf4c68843c0c025ff930911247438ea849eef5e33e34bda9dc2b7f2c0ad9a6'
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
function Get-HouseCarlCandidateVersions([string[]]$Paths) {
    # Every discoverable copy with its file version, de-duplicated by full path. The newest copy
    # is the one installed into, but a session can resolve any copy first, so all of them matter.
    $seen=@{}; $result=@()
    foreach ($path in $Paths) {
        if (-not $path) { continue }
        $full=[IO.Path]::GetFullPath($path); $key=$full.ToLowerInvariant()
        if ($seen.ContainsKey($key)) { continue }
        $seen[$key]=$true
        $text=[Diagnostics.FileVersionInfo]::GetVersionInfo($full).FileVersion
        if ($text -notmatch '(\d+\.\d+\.\d+)') { throw "Cannot determine houseCARL version; preserve and inspect: $full" }
        $result += [pscustomobject]@{path=$full;version=[version]$Matches[1]}
    }
    return $result
}
function Get-StaleHouseCarlCopies($Candidates, $Chosen) {
    # Copies older than the chosen server, by path identity (the chosen copy itself is never stale).
    # A stale copy is not harmless: the 1.9.0 install advertises 45 tools the 2.2.x server renamed
    # or removed, so a session resolving it first calls tools the pinned skills cannot use.
    return @($Candidates | Where-Object { $_.path -ne $Chosen.path -and $_.version -lt $Chosen.version })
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
# Replaced houseCARL files are kept in Forge's state folder, never beside the server. houseCARL's root
# is often a provider skills folder (~\.claude\skills\housecarl), and until 6.19.6 every update left a
# full .housecarl-backup-* / .housecarl-plugin-backup-* copy there for the provider to index.
function Get-HouseCarlBackupStore { return (Join-Path $env:LOCALAPPDATA 'Skyrim-Forge\backups\housecarl') }
function Move-HouseCarlBackupsOut([string]$Root,[string]$Store) {
    # Swaps still rename inside the root (same volume, so they stay atomic); afterwards every backup
    # there moves to the store, stamped by the folder's own time so older content sorts older, and
    # abandoned stage folders go. Only exact names this installer writes are touched; links are left.
    $moved=@()
    if (-not $Root -or -not (Test-Path -LiteralPath $Root -PathType Container)) { return $moved }
    foreach ($dir in @(Get-ChildItem -LiteralPath $Root -Directory -Force -ErrorAction SilentlyContinue)) {
        if ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
        if ($dir.Name -cmatch '^\.housecarl-stage-[0-9a-f]{32}$') { Remove-Item -LiteralPath $dir.FullName -Recurse -Force; continue }
        if ($dir.Name -cmatch '^\.housecarl-backup-[0-9a-f]{32}$') { $kind='server' }
        elseif ($dir.Name -cmatch '^\.housecarl-plugin-backup-[0-9a-f]{32}$') { $kind='plugin' }
        else { continue }
        New-Item -ItemType Directory -Force -Path $Store | Out-Null
        $target=Join-Path $Store ($kind+'-'+$dir.LastWriteTimeUtc.ToString('yyyyMMddTHHmmss')+'-'+[guid]::NewGuid().ToString('N'))
        if ([IO.Path]::GetPathRoot($dir.FullName) -ieq [IO.Path]::GetPathRoot([IO.Path]::GetFullPath($Store))) {
            Move-Item -LiteralPath $dir.FullName -Destination $target
        } else {
            # Across volumes a folder cannot be renamed: copy, then delete the original.
            Copy-Item -LiteralPath $dir.FullName -Destination $target -Recurse
            Remove-Item -LiteralPath $dir.FullName -Recurse -Force
        }
        $moved+=$target
    }
    return $moved
}
function Remove-HouseCarlOldBackups([string]$Store,[int]$Retain=1) {
    # Keep the newest $Retain backups of each kind (server, plugin); one rollback, not one per update.
    $removed=@()
    if (-not $Store -or -not (Test-Path -LiteralPath $Store -PathType Container)) { return $removed }
    $groups=@{}
    foreach ($dir in @(Get-ChildItem -LiteralPath $Store -Directory -Force -ErrorAction SilentlyContinue)) {
        if ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
        if ($dir.Name -cnotmatch '^(server|plugin)-(\d{8}T\d{6})-[0-9a-f]{32}$') { continue }
        $kind=$Matches[1]
        if (-not $groups.ContainsKey($kind)) { $groups[$kind]=New-Object 'System.Collections.Generic.List[object]' }
        $groups[$kind].Add([pscustomobject]@{dir=$dir;stamp=$Matches[2]})
    }
    foreach ($kind in @($groups.Keys)) {
        foreach ($old in @($groups[$kind] | Sort-Object stamp -Descending | Select-Object -Skip $Retain)) {
            try { Remove-Item -LiteralPath $old.dir.FullName -Recurse -Force -ErrorAction Stop; $removed+=$old.dir.FullName }
            catch { Write-Warning "Old houseCARL backup left in place: $($old.dir.FullName): $($_.Exception.Message)" }
        }
    }
    return $removed
}
$candidatePaths=Get-HouseCarlCandidates -McpPaths @($env:HOUSECARL_MCP,[Environment]::GetEnvironmentVariable('HOUSECARL_MCP','User')) -Roots @($env:HOUSECARL_ROOT,[Environment]::GetEnvironmentVariable('HOUSECARL_ROOT','User'),(Join-Path $env:LOCALAPPDATA 'houseCARL'))
$found=@(Get-HouseCarlCandidateVersions $candidatePaths)
$existing=@($found | Sort-Object version -Descending) | Select-Object -First 1
# Older copies beside the chosen server are named, never silently ignored: -CheckOnly fails on
# them below, and a normal install warns, because provider registrations can resolve either first.
$stale=@(if($existing){ Get-StaleHouseCarlCopies $found $existing })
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
    if ($stale.Count) {
        $names=($stale | ForEach-Object { "$($_.path) ($($_.version))" }) -join '; '
        throw "Stale houseCARL copies beside the verified $($existing.version) server: $names. A session resolving one of those first calls tools this server does not expose. Remove or upgrade each stale copy, then rerun."
    }
    foreach ($dir in @(Get-ChildItem -LiteralPath $root -Directory -Force -ErrorAction SilentlyContinue | Where-Object { $_.Name -cmatch '^\.housecarl-(plugin-)?(backup|stage)-[0-9a-f]{32}$' })) {
        Write-Warning "houseCARL backup copy inside the houseCARL folder: $($dir.FullName). Rerun Install-HouseCarl.ps1 to move it to $(Get-HouseCarlBackupStore)."
    }
    if ($stalePlugin) { throw "houseCARL plugin files $pluginVersion are older than server $($existing.version); their skills can name tools the server refuses. Rerun Install-HouseCarl.ps1." }
    $pluginNote=if ($pluginVersion) { "; plugin $pluginVersion" } else { '' }
    Write-Host "houseCARL $($existing.version) verified: $mcp$pluginNote"; return
}
foreach ($copy in $stale) { Write-Warning "Stale houseCARL copy $($copy.path) ($($copy.version)) beside chosen $($existing.version) at $mcp. Sessions resolving the stale copy first will call tools the chosen server renamed or removed; remove or upgrade it." }
$work=Join-Path $env:LOCALAPPDATA ('Skyrim-Forge\housecarl-work\'+[guid]::NewGuid().ToString('N'))
try {
    if ($needServer -or $needPlugin) {
        if ([IO.Path]::GetFullPath($server).TrimEnd('\') -eq [IO.Path]::GetPathRoot([IO.Path]::GetFullPath($server)).TrimEnd('\')) { throw 'Refusing a drive-root tool installation.' }
        if (Test-Path -LiteralPath (Join-Path $root '.git')) { throw 'Update this houseCARL source checkout with Git; installer will not replace it.' }

        $null=Initialize-ForgeRealAppDataDir -Path $work
        if (-not $SourceZip) {
            $SourceZip=Join-Path $work 'houseCARL-2.2.3.zip'
            Invoke-WebRequest 'https://github.com/Avick3110/houseCARL/releases/download/v2.2.3/houseCARL-2.2.3.zip' -OutFile $SourceZip -UseBasicParsing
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
        Write-Host "houseCARL $version installed; the last good server moves to $(Get-HouseCarlBackupStore)"
    }
    if ($needPlugin) {
        $payloadRoot=Split-Path -Parent $payload[0].DirectoryName
        $pluginBackup=Join-Path $root ('.housecarl-plugin-backup-'+[guid]::NewGuid().ToString('N'))
        Update-HouseCarlPluginPayload -PayloadRoot $payloadRoot -Root $root -Backup $pluginBackup
        Write-Host "houseCARL $version plugin files installed; the previous files move to $(Get-HouseCarlBackupStore)"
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
    # Runs after success and after a rolled-back failure alike; retention never fails the install.
    try {
        $store=Get-HouseCarlBackupStore
        if (Test-Path -LiteralPath $root -PathType Container) { $null=Initialize-ForgeRealAppDataDir -Path $store }
        $movedOut=@(Move-HouseCarlBackupsOut -Root $root -Store $store)
        $prunedOld=@(Remove-HouseCarlOldBackups -Store $store -Retain 1)
        if ($movedOut.Count -or $prunedOld.Count) { Write-Host "houseCARL backups: $($movedOut.Count) moved out of $root to $store; $($prunedOld.Count) older removed (newest of each kind kept)." }
    } catch { Write-Warning "houseCARL backup retention skipped: $($_.Exception.Message)" }
    $workRoot=[IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'Skyrim-Forge\housecarl-work'))+'\'
    if ([IO.Path]::GetFullPath($work).StartsWith($workRoot,[StringComparison]::OrdinalIgnoreCase) -and (Test-Path -LiteralPath $work)) { Remove-Item -LiteralPath $work -Recurse -Force }
}
