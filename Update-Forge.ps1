# Update only this owner's installed release; logs and recoverable backups stay outside the payload.
[CmdletBinding()]
param(
    [string]$Root,
    [switch]$CheckOnly,
    [string]$Archive,
    [string]$SourceDir,
    [string]$Sha256,
    [string]$ReleaseVersion,
    [switch]$SkipSetup
)
$ErrorActionPreference='Stop'
# Shared MSIX AppData guard: logs under a new %LOCALAPPDATA%\Skyrim-Forge must be visible to every app.
$ForgeAppDataHelper=Join-Path $PSScriptRoot 'scripts\Forge-AppData.ps1'
if (-not (Test-Path -LiteralPath $ForgeAppDataHelper -PathType Leaf)) { throw "Forge helper missing: $ForgeAppDataHelper. Re-extract the complete Forge release." }
. $ForgeAppDataHelper
if (-not $Root) { $Root=if($env:SKYRIM_FORGE_ROOT) {$env:SKYRIM_FORGE_ROOT} else {$PSScriptRoot} }
$Root=[IO.Path]::GetFullPath($Root).TrimEnd('\')
if ($Root -eq [IO.Path]::GetPathRoot($Root).TrimEnd('\')) { throw 'Refusing drive-root update.' }
# A process whose working directory is inside the install folder holds it open, and the swap below
# then fails with a raw 'item is in use' after the whole download. This process leaves the folder
# itself; another process holding it is found before any download by Assert-ForgeRootMovable.
function Test-ForgePathInside([string]$Path,[string]$Folder) {
    if (-not $Path) { return $false }
    try { $full=[IO.Path]::GetFullPath($Path).TrimEnd('\') } catch { return $false }
    return ($full -ieq $Folder) -or $full.StartsWith($Folder+'\',[StringComparison]::OrdinalIgnoreCase)
}
function Get-ForgeRootInUseMessage([string]$Root) {
    $holders=@()
    try {
        $holders=@(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Id -ne $PID -and $_.Path -and (Test-ForgePathInside $_.Path $Root) } |
            ForEach-Object { "$($_.ProcessName) (pid $($_.Id))" } | Select-Object -First 8)
    } catch { $holders=@() }
    $running=if ($holders.Count) { ' Programs running from it: '+($holders -join ', ')+'.' } else { '' }
    return "The Forge install folder is in use by another process, so the update cannot swap it: $Root. The usual cause is a shell or terminal whose working directory is inside that folder.$running Fix: change directory to a folder outside it (for example: cd `"$env:TEMP`"), close Explorer windows and programs started from it (a running forge MCP server included), then rerun Update-Forge.ps1. Nothing was changed."
}
function Move-ForgeFolderBack([string]$From,[string]$To,[int]$Seconds=60) {
    # Without this rename there is no install at all, so outwait a virus scanner or an indexer that
    # opened a file in the folder right after it was renamed.
    $clock=[Diagnostics.Stopwatch]::StartNew(); $told=$false
    while ($true) {
        try { [IO.Directory]::Move($From,$To); return }
        catch {
            if ($clock.Elapsed.TotalSeconds -ge $Seconds) { throw "The Forge folder could not be renamed back in $Seconds seconds: rename $From to $To by hand. $($_.Exception.Message)" }
            if (-not $told -and $clock.Elapsed.TotalSeconds -ge 3) { $told=$true; Write-Host "Another program is reading the install folder; waiting up to $Seconds seconds to put it back." }
            Start-Sleep -Milliseconds 250
        }
    }
}
function Assert-ForgeRootMovable([string]$Root) {
    # The swap is a directory rename; a rename there and back proves it can happen now, in milliseconds.
    $probe=$Root+'.forge-probe-'+[guid]::NewGuid().ToString('N')
    try { [IO.Directory]::Move($Root,$probe) }
    catch [IO.IOException] { throw (Get-ForgeRootInUseMessage $Root) }
    catch [UnauthorizedAccessException] { throw (Get-ForgeRootInUseMessage $Root) }
    Move-ForgeFolderBack $probe $Root
}
$rootParent=Split-Path -Parent $Root
if (Test-ForgePathInside ([Environment]::CurrentDirectory) $Root) { [Environment]::CurrentDirectory=$rootParent }
$location=Get-Location
if ($location.Provider.Name -eq 'FileSystem' -and (Test-ForgePathInside $location.ProviderPath $Root)) {
    Set-Location -LiteralPath $rootParent
    Write-Host "Working directory moved out of the install folder to $rootParent for the update."
}
# Reject linked/game paths before even creating the sibling lock.
$ancestor=Get-Item -LiteralPath $Root
while($ancestor) {
    if ($ancestor.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Refusing linked update path: $($ancestor.FullName)" }
    if (Test-Path -LiteralPath (Join-Path $ancestor.FullName 'SkyrimSE.exe')) { throw 'Forge updates cannot target a game installation.' }
    $ancestor=$ancestor.Parent
}
# Keep one stable sibling lock through validation, private moves, setup and rollback.
$lockPath=Join-Path (Split-Path -Parent $Root) ('.'+(Split-Path -Leaf $Root)+'.forge-update.lock')
try { $ownerLock=[IO.File]::Open($lockPath,[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None) }
catch { throw "Forge owner update lock is unavailable (another update may be running): $lockPath" }
try {
    if (Test-Path -LiteralPath (Join-Path $Root '.git')) { Write-Host 'Git development checkout preserved; update this source with Git.'; return }
    foreach($required in @('VERSION.txt','MANIFEST.json','Install-AI-Bridge.ps1')) {
        if (-not (Test-Path -LiteralPath (Join-Path $Root $required) -PathType Leaf)) { throw "Not an installed Forge owner root: $Root" }
    }
    $installedText=[IO.File]::ReadAllText((Join-Path $Root 'VERSION.txt')).Trim()
    if ($installedText -notmatch '^Skyrim Forge (\d+\.\d+\.\d+)$') { throw 'Installed Forge version is unknown; preserve and inspect.' }
    $current=[version]$Matches[1]
    if ($SourceDir) {
        if ($Archive) { throw 'Choose an archive or a local source payload, not both.' }
        $SourceDir=[IO.Path]::GetFullPath($SourceDir).TrimEnd('\')
        if ($SourceDir -eq $Root -or $SourceDir.StartsWith($Root+'\',[StringComparison]::OrdinalIgnoreCase) -or $Root.StartsWith($SourceDir+'\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Source payload and installed owner root must be separate.' }
        $sourceVersion=[IO.File]::ReadAllText((Join-Path $SourceDir 'VERSION.txt')).Trim()
        if ($sourceVersion -notmatch '^Skyrim Forge (\d+\.\d+\.\d+)$') { throw 'Local source version is unknown.' }
        $ReleaseVersion=$Matches[1]
    }
    $logs=Join-Path $env:LOCALAPPDATA 'Skyrim-Forge\logs'
    $work=Join-Path ([IO.Path]::GetTempPath()) ('forge-update-'+[guid]::NewGuid().ToString('N'))
    $stage=Join-Path (Split-Path -Parent $Root) ('.forge-stage-'+[guid]::NewGuid().ToString('N'))
    $backup=Join-Path (Split-Path -Parent $Root) ('.forge-backup-'+[guid]::NewGuid().ToString('N'))
    $swapped=$false; $originalMoved=$false
    $preserved=New-Object 'System.Collections.Generic.List[string]'
    # Owner manifests delimit traversal; unknown directories are private and move intact.
    function Add-OwnerPaths($Manifest,$Files,$Directories) {
        foreach($file in @($Manifest.files)) {
            $relative=([string]$file.path).Replace('\','/')
            if (-not $relative -or $relative -match '(^|/)\.\.?(/|$)|:|^/|//' -or $Files.ContainsKey($relative)) { throw 'Unsafe or duplicate owner manifest path.' }
            if ($file.sha256 -notmatch '^[a-fA-F0-9]{64}$') { throw 'Owner manifest has an invalid file digest.' }
            $Files[$relative]=[string]$file.sha256
            $index=$relative.LastIndexOf('/')
            while($index -gt 0) { $Directories[$relative.Substring(0,$index)]=$true; $index=$relative.LastIndexOf('/',$index-1) }
        }
    }
    $priorEnv=@{}
    foreach($name in @('SKYRIM_FORGE_ROOT','SKYRIM_FORGE_PYTHON','UABS_PYTHON','HOUSECARL_ROOT','HOUSECARL_MCP')) {
        $priorEnv[$name]=[Environment]::GetEnvironmentVariable($name,'User')
    }
    try {
        if (-not $Archive -and -not $SourceDir) {
            $release=Invoke-RestMethod 'https://api.github.com/repos/SenjuWoo/SkyrimForge/releases/latest' -Headers @{ 'User-Agent'='SkyrimForge-owner-update'; Accept='application/vnd.github+json' }
            if ($release.draft -or $release.prerelease -or $release.tag_name -notmatch '^v(\d+\.\d+\.\d+)$') { throw 'Latest owner release is not a stable semantic version.' }
            $ReleaseVersion=$Matches[1]
            $name="Skyrim-Forge-$ReleaseVersion.zip"
            $assets=@($release.assets | Where-Object name -eq $name)
            if ($assets.Count -ne 1 -or $assets[0].digest -notmatch '^sha256:([a-fA-F0-9]{64})$') { throw 'Owner release needs exactly one archive with a GitHub SHA-256 digest.' }
            $Sha256=$Matches[1]
            $url=[string]$assets[0].browser_download_url
            if ($url -cne "https://github.com/SenjuWoo/SkyrimForge/releases/download/v$ReleaseVersion/$name") { throw 'Unexpected owner release archive URL.' }
        }
        if ($ReleaseVersion -notmatch '^\d+\.\d+\.\d+$' -or (-not $SourceDir -and $Sha256 -notmatch '^[a-fA-F0-9]{64}$')) { throw 'Release version and SHA-256 are required.' }
        if ([version]$ReleaseVersion -lt $current) { Write-Host "Installed Forge $current kept; selected owner release is $ReleaseVersion."; return }
        if ($CheckOnly) {
            if ([version]$ReleaseVersion -eq $current) { Write-Host "Installed Forge $current kept; selected owner release has the same version." }
            else { Write-Host "Forge update available: $current -> $ReleaseVersion" }
            return
        }
        # Same version from the release lookup: a published tag never changes, so do not download and
        # hash the whole release. Prove the install against its own manifest instead (an edited or
        # damaged file still stops here), age out old backups and failed stages, and return.
        # An explicit -Archive or -SourceDir keeps the full comparison below.
        if ([version]$ReleaseVersion -eq $current -and -not $Archive -and -not $SourceDir) {
            $installedManifest=[IO.File]::ReadAllText((Join-Path $Root 'MANIFEST.json')) | ConvertFrom-Json
            if ($installedManifest.product -ne 'Skyrim Forge' -or [string]$installedManifest.version -ne [string]$current) { throw 'Same-version owner payload differs; preserve it and use a newer verified release or inspect the installation.' }
            $hasher=[Security.Cryptography.SHA256]::Create()
            try {
                foreach($file in @($installedManifest.files)) {
                    $relative=([string]$file.path).Replace('\','/')
                    if (-not $relative -or $relative -match '(^|/)\.\.?(/|$)|:|^/|//' -or $file.sha256 -notmatch '^[a-fA-F0-9]{64}$') { throw 'Unsafe or invalid installed manifest entry.' }
                    $target=Join-Path $Root $relative
                    if (-not (Test-Path -LiteralPath $target -PathType Leaf)) { throw "Same-version owner payload differs (missing $relative); preserve it and use a newer verified release or inspect the installation." }
                    $stream=[IO.File]::OpenRead($target)
                    try { $digest=[BitConverter]::ToString($hasher.ComputeHash($stream)).Replace('-','') } finally { $stream.Dispose() }
                    if ($digest -ine $file.sha256) { throw "Same-version owner payload differs ($relative); preserve it and use a newer verified release or inspect the installation." }
                }
            } finally { $hasher.Dispose() }
            $retention=Join-Path $PSScriptRoot 'scripts\Prune-ForgeBackups.ps1'
            if (Test-Path -LiteralPath $retention -PathType Leaf) {
                try { $null=@(& $retention -Parent (Split-Path -Parent $Root) -Retain 1 -StageDays 1 -Confirm:$false) }
                catch { Write-Warning "Backup retention skipped: $($_.Exception.Message)" }
            }
            Write-Host "Forge $current already matches the verified owner payload."
            return
        }
        # Before any download: a folder held open fails here in milliseconds with the fix, not at the swap.
        Assert-ForgeRootMovable $Root
        New-Item -ItemType Directory -Force -Path $work | Out-Null
        $null=Initialize-ForgeRealAppDataDir -Path $logs
        if ($SourceDir) { $payload=$SourceDir } else {
            if (-not $Archive) { $Archive=Join-Path $work 'release.zip'; Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $Archive }
            if ((Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash -ine $Sha256) { throw 'Forge release archive SHA-256 mismatch.' }
            # Reject traversal and links before extraction, including Windows path separators.
            Add-Type -AssemblyName System.IO.Compression.FileSystem
            $zip=[IO.Compression.ZipFile]::OpenRead($Archive)
            try {
                if ($zip.Entries.Count -gt 20000) { throw 'Forge release archive contains too many entries.' }
                $total=0L
                foreach($entry in $zip.Entries) {
                    $name=$entry.FullName.Replace('\','/')
                    if ($name -notlike "Skyrim-Forge-$ReleaseVersion/*" -or $name -match '(^|/)\.\.(/|$)|:|^/' -or (($entry.ExternalAttributes -shr 16) -band 0xF000) -eq 0xA000) { throw "Unsafe release member: $name" }
                    $total+=$entry.Length
                    if ($total -gt 2GB) { throw 'Forge release archive exceeds size limit.' }
                }
            } finally { $zip.Dispose() }
            $extract=Join-Path $work 'extract'; Expand-Archive -LiteralPath $Archive -DestinationPath $extract
            $payload=Join-Path $extract "Skyrim-Forge-$ReleaseVersion"
        }
        if ([IO.File]::ReadAllText((Join-Path $payload 'VERSION.txt')).Trim() -cne "Skyrim Forge $ReleaseVersion") { throw 'Release archive version does not match its owner tag.' }
        $ancestor=Get-Item -LiteralPath (Join-Path $payload 'MANIFEST.json')
        while($ancestor) {
            if ($ancestor.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Release manifest path is linked.' }
            $ancestor=$ancestor.Parent
        }
        $manifest=[IO.File]::ReadAllText((Join-Path $payload 'MANIFEST.json')) | ConvertFrom-Json
        if ($manifest.product -ne 'Skyrim Forge' -or $manifest.version -ne $ReleaseVersion) { throw 'Release manifest identity mismatch.' }
        $oldManifest=[IO.File]::ReadAllText((Join-Path $Root 'MANIFEST.json')) | ConvertFrom-Json
        if ($oldManifest.product -ne 'Skyrim Forge' -or [string]$oldManifest.version -notmatch '^\d+\.\d+\.\d+$') { throw 'Installed owner manifest identity mismatch.' }
        $oldFiles=@{}; $oldDirs=@{}; $newFiles=@{}; $newDirs=@{}
        Add-OwnerPaths $oldManifest $oldFiles $oldDirs
        Add-OwnerPaths $manifest $newFiles $newDirs
        foreach($file in @($manifest.files)) {
            $path=([string]$file.path).Replace('\','/')
            if ($file.sha256 -notmatch '^[a-fA-F0-9]{64}$') { throw 'Unsafe release manifest digest.' }
            $target=Join-Path $payload $path
            if (-not (Test-Path -LiteralPath $target -PathType Leaf)) { throw "Release manifest file is missing: $path" }
            $ancestor=Get-Item -LiteralPath $target
            while($ancestor) {
                if ($ancestor.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Release payload contains a linked path: $path" }
                $ancestor=$ancestor.Parent
            }
            if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ine $file.sha256) { throw "Release manifest verification failed: $path" }
        }
        foreach($required in @('VERSION.txt','Install-AI-Bridge.ps1')) { if (-not $newFiles.ContainsKey($required)) { throw "Release manifest is missing $required" } }
        foreach($name in @('MANIFEST.json','BUILD-RECEIPT.json','SBOM.spdx.json','VALIDATION.json','CHECKSUMS-SHA256.txt')) { $oldFiles[$name]=$true; $newFiles[$name]=$true }
        $private=New-Object 'System.Collections.Generic.List[string]'
        $pending=New-Object 'System.Collections.Generic.Stack[string]'; $pending.Push('')
        while($pending.Count) {
            $directory=$pending.Pop()
            foreach($item in @(Get-ChildItem -LiteralPath (Join-Path $Root $directory) -Force)) {
                $relative=if($directory) { $directory+'/'+$item.Name } else { $item.Name }
                if ($oldFiles.ContainsKey($relative) -or $oldDirs.ContainsKey($relative)) {
                    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $item.PSIsContainer -ne $oldDirs.ContainsKey($relative)) { throw "Owned release path is a link or changed type: $relative" }
                    if ($item.PSIsContainer) { $pending.Push($relative) }
                    elseif ($relative -ne 'VERSION.txt' -and [string]$oldFiles[$relative] -match '^[a-fA-F0-9]{64}$' -and (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash -ine $oldFiles[$relative]) {
                        throw "Edited owner file preserved; inspect before updating: $relative"
                    }
                } else {
                    # Old timestamp-based bytecode can shadow equal-size new source; keep it in the rollback tree.
                    if ($item.PSIsContainer -and $item.Name -eq '__pycache__') { continue }
                    if ($newFiles.ContainsKey($relative) -or $newDirs.ContainsKey($relative)) { throw "Private path conflicts with the new release: $relative" }
                    $private.Add($relative)
                }
            }
        }
        if ([version]$ReleaseVersion -eq $current) {
            $samePayload=$oldFiles.Count -eq $newFiles.Count
            foreach($file in @($manifest.files)) {
                $path=([string]$file.path).Replace('\','/')
                $target=Join-Path $Root $path
                if (-not $oldFiles.ContainsKey($path) -or $oldFiles[$path] -ine $file.sha256 -or -not (Test-Path -LiteralPath $target -PathType Leaf) -or (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ine $file.sha256) { $samePayload=$false; break }
            }
            if (-not $samePayload) { throw 'Same-version owner payload differs; preserve it and use a newer verified release or inspect the installation.' }
            Write-Host "Forge $current already matches the verified owner payload."
            return
        }
        # Copy only the verified release, then rename private trees without reading their contents.
        New-Item -ItemType Directory -Path $stage | Out-Null
        foreach($relative in $newFiles.Keys) {
            $source=Join-Path $payload $relative
            if (Test-Path -LiteralPath $source -PathType Leaf) {
                if ((Get-Item -LiteralPath $source).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Release report path is linked: $relative" }
                $destination=Join-Path $stage $relative
                New-Item -ItemType Directory -Path (Split-Path -Parent $destination) -Force | Out-Null
                Copy-Item -LiteralPath $source -Destination $destination
            }
        }
        foreach($file in @($manifest.files)) {
            if ((Get-FileHash -LiteralPath (Join-Path $stage $file.path) -Algorithm SHA256).Hash -ine $file.sha256) { throw "Staged release verification failed: $($file.path)" }
        }
        try { Move-Item -LiteralPath $Root -Destination $backup }
        catch { if ((Test-Path -LiteralPath $Root) -and ($_.Exception -is [IO.IOException] -or $_.Exception -is [UnauthorizedAccessException])) { throw (Get-ForgeRootInUseMessage $Root) }; throw }
        $originalMoved=$true
        Move-Item -LiteralPath $stage -Destination $Root; $swapped=$true
        foreach($relative in $private) {
            $destination=Join-Path $Root $relative
            New-Item -ItemType Directory -Path (Split-Path -Parent $destination) -Force | Out-Null
            Move-Item -LiteralPath (Join-Path $backup $relative) -Destination $destination
            $preserved.Add($relative)
        }
        if (-not $SkipSetup) {
            $LASTEXITCODE=0
            & (Join-Path $Root 'Install-AI-Bridge.ps1') -Provider All -BootstrapPython -Yes
            if ($LASTEXITCODE -ne 0) { throw "Forge setup failed with exit code $LASTEXITCODE" }
        }
        $pruned=@()
        $retention=Join-Path $PSScriptRoot 'scripts\Prune-ForgeBackups.ps1'
        if (Test-Path -LiteralPath $retention -PathType Leaf) {
            # Keep one rollback (the backup just made); older backups and failed stages
            # from earlier days are Forge-owned and prunable.
            try { $pruned=@(& $retention -Parent (Split-Path -Parent $Root) -Retain 1 -StageDays 1 -Confirm:$false) }
            catch { Write-Warning "Backup retention skipped: $($_.Exception.Message)" }
        }
        Add-Content -LiteralPath (Join-Path $logs 'owner-update.log') -Value ("$(Get-Date -Format o) version=$ReleaseVersion root=$Root backup=$backup pruned=$($pruned.Count) result=PASS")
        Write-Host "Forge $ReleaseVersion installed. Last good release: $backup"
    } catch {
        $cause=$_.Exception.Message
        if ($originalMoved) {
            try {
                # Return every moved private entry before restoring the prior owner payload.
                foreach($relative in $preserved) {
                    $destination=Join-Path $backup $relative
                    New-Item -ItemType Directory -Path (Split-Path -Parent $destination) -Force | Out-Null
                    Move-Item -LiteralPath (Join-Path $Root $relative) -Destination $destination
                }
                if ($swapped -and (Test-Path -LiteralPath $Root)) { Move-Item -LiteralPath $Root -Destination ($stage+'-failed') }
                Move-ForgeFolderBack $backup $Root
                foreach($name in $priorEnv.Keys) {
                    if ([Environment]::GetEnvironmentVariable($name,'User') -cne $priorEnv[$name]) { [Environment]::SetEnvironmentVariable($name,$priorEnv[$name],'User') }
                }
            } catch { $cause+="; rollback failed: $($_.Exception.Message); recover $backup" }
        }
        # The failure log is best effort: a log problem must not replace the real cause.
        try {
            $null=Initialize-ForgeRealAppDataDir -Path $logs
            Add-Content -LiteralPath (Join-Path $logs 'owner-update.log') -Value ("$(Get-Date -Format o) root=$Root failure=$cause")
        } catch { $cause+="; failure log unavailable: $($_.Exception.Message)" }
        throw $cause
    } finally {
        if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
        if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
    }
} finally {
    # Retain the lock file so another caller cannot acquire a different file during cleanup.
    $ownerLock.Dispose()
}
