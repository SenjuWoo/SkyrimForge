# Create AppData folders for real when an MSIX-packaged desktop app started this shell.
#
# A process started by a packaged app (the Claude or Codex desktop app) gets every NEW
# top-level entry under %LOCALAPPDATA% or %APPDATA% silently redirected into
# %LOCALAPPDATA%\Packages\<package>\LocalCache\(Local|Roaming), visible only to that app.
# A write inside a top-level folder that already exists in real AppData stays real, and a
# process created through WMI runs outside the container. GetCurrentPackageFullName can
# report "no package" in a child shell that is still redirected, so a probe write decides.
#
# Test hook: SKYRIM_FORGE_TEST_MSIX_REDIRECT (any value) forces "redirected". A folder path as
# the value also names this shell's own package cache. It can only
# make the guard stricter (out-of-container create, shadow refusal); it never skips it.

$script:ForgeMsixRedirected = $null
# The package cache this shell is redirected into, when the probe could tell.
$script:ForgeMsixPackage = ''
$script:ForgeAppDataLastRoute = ''

# Local or Roaming side, the base and the top-level folder name of a path under AppData.
function Get-ForgeAppDataLocation([string]$Path) {
    $full = [IO.Path]::GetFullPath($Path).TrimEnd('\')
    foreach ($pair in @(@('Roaming', $env:APPDATA), @('Local', $env:LOCALAPPDATA))) {
        if (-not $pair[1]) { continue }
        $base = [IO.Path]::GetFullPath([string]$pair[1]).TrimEnd('\')
        if (-not $full.StartsWith($base + '\', [StringComparison]::OrdinalIgnoreCase)) { continue }
        $top = $full.Substring($base.Length + 1).Split('\')[0]
        # The package caches themselves are never a redirect target.
        if (-not $top -or ($pair[0] -eq 'Local' -and $top -ieq 'Packages')) { return $null }
        return [pscustomobject]@{ Side = $pair[0]; Base = $base; Top = $top; TopPath = (Join-Path $base $top) }
    }
    return $null
}

# A redirected copy of the top-level folder, or $null. With -OnlyPackage only that package's cache
# counts: a copy another packaged app left in its own cache is invisible to this shell.
function Find-ForgeMsixShadow($Location, [string]$OnlyPackage) {
    if (-not $env:LOCALAPPDATA) { return $null }
    $packages = Join-Path $env:LOCALAPPDATA 'Packages'
    if (-not [IO.Directory]::Exists($packages)) { return $null }
    foreach ($package in @(Get-ChildItem -LiteralPath $packages -Directory -Force -ErrorAction SilentlyContinue)) {
        if ($OnlyPackage -and $package.FullName -ine $OnlyPackage) { continue }
        $copy = Join-Path $package.FullName ('LocalCache\' + $Location.Side + '\' + $Location.Top)
        if (Test-Path -LiteralPath $copy) { return $copy }
    }
    return $null
}

# Probe once per process: create a uniquely named top-level folder and look for its copy.
function Test-ForgeMsixRedirected {
    if ($null -ne $script:ForgeMsixRedirected) { return [bool]$script:ForgeMsixRedirected }
    $redirected = $false
    if ($env:SKYRIM_FORGE_TEST_MSIX_REDIRECT) {
        $redirected = $true
        # A folder path names the package cache the simulated shell is redirected into.
        if ([IO.Directory]::Exists($env:SKYRIM_FORGE_TEST_MSIX_REDIRECT)) { $script:ForgeMsixPackage = [IO.Path]::GetFullPath($env:SKYRIM_FORGE_TEST_MSIX_REDIRECT).TrimEnd('\') }
    } elseif ($env:LOCALAPPDATA -and [IO.Directory]::Exists((Join-Path $env:LOCALAPPDATA 'Packages'))) {
        $name = 'skyrim-forge-msix-probe-' + [guid]::NewGuid().ToString('N')
        $probe = Join-Path $env:LOCALAPPDATA $name
        try {
            [void][IO.Directory]::CreateDirectory($probe)
            foreach ($package in @(Get-ChildItem -LiteralPath (Join-Path $env:LOCALAPPDATA 'Packages') -Directory -Force -ErrorAction SilentlyContinue)) {
                $copy = Join-Path $package.FullName ('LocalCache\Local\' + $name)
                if ([IO.Directory]::Exists($copy)) {
                    $redirected = $true
                    $script:ForgeMsixPackage = $package.FullName
                    try { [IO.Directory]::Delete($copy) } catch { }
                }
            }
        } catch {
            # A probe that cannot even create a folder proves nothing; callers fail on the real write.
        } finally {
            try { if ([IO.Directory]::Exists($probe)) { [IO.Directory]::Delete($probe) } } catch { }
        }
    }
    $script:ForgeMsixRedirected = $redirected
    return $redirected
}

# Create the top-level folder from a WMI-started process, which runs outside the container.
function New-ForgeRealTopFolder([string]$TopPath) {
    $command = 'cmd.exe /d /c mkdir "' + $TopPath + '"'
    try {
        $created = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $command } -ErrorAction Stop
    } catch {
        throw ('MSIX redirect: could not start an out-of-container process to create {0}: {1}' -f $TopPath, $_.Exception.Message)
    }
    if ([int]$created.ReturnValue -ne 0) {
        throw ('MSIX redirect: Win32_Process.Create returned {0} while creating {1}' -f $created.ReturnValue, $TopPath)
    }
    $deadline = [DateTime]::UtcNow.AddSeconds(15)
    while (-not [IO.Directory]::Exists($TopPath) -and [DateTime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 100 }
}

# Return $Path after creating it where every app sees it. Idempotent; a folder that is not
# under AppData, or whose top-level folder already exists for real, is a plain create.
function Initialize-ForgeRealAppDataDir {
    [CmdletBinding()]
    param([Parameter(Mandatory = $true)][string]$Path)
    $full = [IO.Path]::GetFullPath($Path)
    $location = Get-ForgeAppDataLocation $full
    if ($null -eq $location) {
        $script:ForgeAppDataLastRoute = 'plain'
        [void][IO.Directory]::CreateDirectory($full)
        return $full
    }
    $shadow = Find-ForgeMsixShadow $location
    if ([IO.Directory]::Exists($location.TopPath) -and -not $shadow) {
        # No copy anywhere, so the merged view is the real folder and writes inside stay real.
        $script:ForgeAppDataLastRoute = 'existing'
        [void][IO.Directory]::CreateDirectory($full)
        return $full
    }
    if (-not (Test-ForgeMsixRedirected)) {
        # A stale copy left by an earlier packaged shell does not affect this one.
        $script:ForgeAppDataLastRoute = 'plain'
        [void][IO.Directory]::CreateDirectory($full)
        return $full
    }
    # Only this shell's own package cache can shadow the real folder for it.
    $shadow = Find-ForgeMsixShadow $location $script:ForgeMsixPackage
    if ($shadow) {
        throw ('MSIX redirect: {0} shadows {1} for this packaged-app shell; rerun from a Start-menu terminal or move that copy into the real folder.' -f $shadow, $location.TopPath)
    }
    if ([IO.Directory]::Exists($location.TopPath)) {
        # Real folder, and nothing in this shell's package hides it: writes inside stay real.
        $script:ForgeAppDataLastRoute = 'existing'
        [void][IO.Directory]::CreateDirectory($full)
        return $full
    }
    New-ForgeRealTopFolder $location.TopPath
    $shadow = Find-ForgeMsixShadow $location $script:ForgeMsixPackage
    if ($shadow -or -not [IO.Directory]::Exists($location.TopPath)) {
        $detail = if ($shadow) { 'a redirected copy appeared at ' + $shadow } else { 'the folder did not appear' }
        throw ('MSIX redirect: could not create {0} outside the package container ({1}).' -f $location.TopPath, $detail)
    }
    $script:ForgeAppDataLastRoute = 'wmi'
    [void][IO.Directory]::CreateDirectory($full)
    return $full
}
