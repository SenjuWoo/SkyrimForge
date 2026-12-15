# Remove what Forge's installers own, proven by evidence. Dry run (JSON plan) unless -Apply.
#
# Owned and removed: the files MANIFEST.json lists in the install root (unchanged digests) plus
# what the installer generated there (.venv, INSTALLATION.json, bytecode, the provider report);
# the skyrim-forge MCP entry whose command is this root's venv Python; provider skills whose
# Forge ledger digest still matches; SKYRIM_FORGE_ROOT when it names this root; the scheduled
# maintenance task when Forge reports it owns it. Everything else is kept and reported:
# Workspaces, config, tool vault, logs, backups, houseCARL, unowned or edited skills, foreign
# MCP entries and any private file in the root. Never prompts.
[CmdletBinding()]
param(
    [string]$Root,
    [switch]$Apply,
    # Accepted for symmetry with the other installers; -Apply alone is the consent.
    [switch]$Yes,
    [switch]$Purge,
    [switch]$RemoveWorkspaces,
    [switch]$RemoveToolVault
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$RunId = [guid]::NewGuid().ToString('N')
$Started = [DateTime]::UtcNow
$script:Step = 'startup'
$script:Removed = New-Object System.Collections.Generic.List[object]
$script:Kept = New-Object System.Collections.Generic.List[object]
$script:Warnings = New-Object System.Collections.Generic.List[string]
$script:Actions = New-Object System.Collections.Generic.List[object]
$script:Purges = New-Object System.Collections.Generic.List[object]
$script:Undo = New-Object System.Collections.Generic.List[object]
$script:RootItems = New-Object System.Collections.Generic.List[object]
$script:OwnedDirs = New-Object System.Collections.Generic.List[string]
$script:RemovedFiles = New-Object System.Collections.Generic.List[string]
$script:Deferred = New-Object System.Collections.Generic.List[string]
$script:Lock = $null
$script:FailedLine = 0
$McpArguments = '-P -m skyrim_forge mcp'
# Registrations written before 6.19.0 have no -P; they are still this install's entries.
$McpArgumentForms = @($McpArguments, '-m skyrim_forge mcp')
$ServerName = 'skyrim-forge'
$TaskName = 'SkyrimForge-Maintain'
$TaskMarker = 'Skyrim Forge check-only maintenance'
$ReportNames = @('MANIFEST.json', 'BUILD-RECEIPT.json', 'SBOM.spdx.json', 'VALIDATION.json', 'CHECKSUMS-SHA256.txt')

function Add-Removed([string]$Kind, [string]$Path, [string]$Reason) {
    $script:Removed.Add([ordered]@{ kind = $Kind; path = $Path; reason = $Reason })
}
function Add-Kept([string]$Kind, [string]$Path, [string]$Reason) {
    $script:Kept.Add([ordered]@{ kind = $Kind; path = $Path; reason = $Reason })
}

function Get-ForgeFullPath([string]$Path) {
    if (-not $Path) { return $null }
    try { return [IO.Path]::GetFullPath($Path.Trim().Trim([char]34)).TrimEnd('\') } catch { return $null }
}
function Test-ForgeSamePath([string]$Left, [string]$Right) {
    $a = Get-ForgeFullPath $Left; $b = Get-ForgeFullPath $Right
    return [bool]($a -and $b -and [string]::Equals($a, $b, [StringComparison]::OrdinalIgnoreCase))
}
function Test-ForgeInside([string]$Path, [string]$Parent) {
    $a = Get-ForgeFullPath $Path; $b = Get-ForgeFullPath $Parent
    return [bool]($a -and $b -and ($a.Equals($b, [StringComparison]::OrdinalIgnoreCase) -or $a.StartsWith($b + '\', [StringComparison]::OrdinalIgnoreCase)))
}
function Get-ForgeProperty($Object, [string]$Name) {
    if ($null -eq $Object) { return $null }
    $property = $Object.PSObject.Properties[$Name]
    if ($property) { return $property.Value }
    return $null
}
# A REGISTER-<provider>.json in the root is Forge's only when Register-MCP.ps1 wrote it for this root.
function Test-ForgeRegisterReport([string]$Path) {
    try { $report = [IO.File]::ReadAllText($Path) | ConvertFrom-Json } catch { return $false }
    return [bool]((Get-ForgeProperty $report 'product') -eq 'Skyrim Forge' -and (Test-ForgeSamePath ([string](Get-ForgeProperty $report 'root')) $Root))
}

# Text with its BOM state, so a rewrite keeps the file's encoding.
function Read-ForgeText([string]$Path) {
    $bytes = [IO.File]::ReadAllBytes($Path)
    $bom = ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF)
    $offset = if ($bom) { 3 } else { 0 }
    return [pscustomobject]@{ Bytes = $bytes; Bom = $bom; Text = [Text.Encoding]::UTF8.GetString($bytes, $offset, $bytes.Length - $offset) }
}
function ConvertTo-ForgeBytes([string]$Text, [bool]$Bom) {
    $stream = New-Object IO.MemoryStream
    if ($Bom) { $stream.Write([byte[]](0xEF, 0xBB, 0xBF), 0, 3) }
    $body = $Utf8NoBom.GetBytes($Text)
    $stream.Write($body, 0, $body.Length)
    return $stream.ToArray()
}

# User-scope environment. SKYRIM_FORGE_TEST_USER_ENV points tests at a JSON file instead of HKCU.
function Get-ForgeUserEnv([string]$Name) {
    $store = $env:SKYRIM_FORGE_TEST_USER_ENV
    if ($store) {
        if (-not (Test-Path -LiteralPath $store -PathType Leaf)) { return $null }
        return [string](Get-ForgeProperty ([IO.File]::ReadAllText($store) | ConvertFrom-Json) $Name)
    }
    return [Environment]::GetEnvironmentVariable($Name, 'User')
}
function Set-ForgeUserEnv([string]$Name, [string]$Value) {
    $store = $env:SKYRIM_FORGE_TEST_USER_ENV
    if ($store) {
        $doc = if (Test-Path -LiteralPath $store -PathType Leaf) { [IO.File]::ReadAllText($store) | ConvertFrom-Json } else { [pscustomobject]@{} }
        $doc | Add-Member -MemberType NoteProperty -Name $Name -Value $(if ($Value) { $Value } else { $null }) -Force
        [IO.File]::WriteAllText($store, ($doc | ConvertTo-Json -Depth 4), $Utf8NoBom)
        return
    }
    if ($Value) { [Environment]::SetEnvironmentVariable($Name, $Value, 'User') } else { [Environment]::SetEnvironmentVariable($Name, $null, 'User') }
}

# Delete a tree without following junctions or symlinks: a link is unlinked, never entered.
function Remove-ForgeTree([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    if ($null -eq $item) { return }
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        if ($item.PSIsContainer) { [IO.Directory]::Delete($item.FullName) } else { [IO.File]::Delete($item.FullName) }
        return
    }
    if (-not $item.PSIsContainer) {
        [IO.File]::SetAttributes($item.FullName, [IO.FileAttributes]::Normal)
        [IO.File]::Delete($item.FullName)
        return
    }
    foreach ($child in @(Get-ChildItem -LiteralPath $item.FullName -Force)) { Remove-ForgeTree $child.FullName }
    [IO.File]::SetAttributes($item.FullName, [IO.FileAttributes]::Directory)
    [IO.Directory]::Delete($item.FullName)
}

# ---- JSON: a token scanner, so a rewrite touches only the Forge member. ConvertFrom-Json in
# Windows PowerShell 5.1 rejects real provider files (keys that differ only by case).
$JsonTokenPattern = '"[^"\\]*(?:\\.[^"\\]*)*"|[{}\[\],:]|[^\s{}\[\],:"]+'
function Skip-ForgeJsonValue($Tokens, [int]$Index) {
    $first = $Tokens[$Index].Value
    if ($first -ne '{' -and $first -ne '[') { return $Index }
    $depth = 0
    for ($i = $Index; $i -lt $Tokens.Count; $i++) {
        $value = $Tokens[$i].Value
        if ($value -eq '{' -or $value -eq '[') { $depth++ }
        elseif ($value -eq '}' -or $value -eq ']') { $depth--; if ($depth -eq 0) { return $i } }
    }
    throw 'unbalanced JSON'
}
function Get-ForgeJsonMembers($Tokens, [int]$Open) {
    if ($Tokens[$Open].Value -ne '{') { throw 'JSON object expected' }
    $members = New-Object System.Collections.Generic.List[object]
    $i = $Open + 1
    if ($Tokens[$i].Value -eq '}') { return [pscustomobject]@{ Members = $members; Close = $i } }
    while ($true) {
        $key = $Tokens[$i].Value
        if (-not $key.StartsWith('"')) { throw 'JSON key expected' }
        if ($Tokens[$i + 1].Value -ne ':') { throw 'JSON colon expected' }
        $end = Skip-ForgeJsonValue $Tokens ($i + 2)
        $inner = $key.Substring(1, $key.Length - 2)
        if ($inner.Contains('\')) { $inner = [regex]::Unescape($inner) }
        $members.Add([pscustomobject]@{ Key = $inner; KeyIndex = $i; ValueIndex = $i + 2; ValueEnd = $end; SepIndex = $end + 1 })
        $separator = $Tokens[$end + 1].Value
        if ($separator -eq ',') { $i = $end + 2; continue }
        if ($separator -eq '}') { return [pscustomobject]@{ Members = $members; Close = $end + 1 } }
        throw 'JSON comma or closing brace expected'
    }
}
function Find-ForgeJsonServer([string]$Text) {
    $tokens = [regex]::Matches($Text, $JsonTokenPattern)
    if ($tokens.Count -eq 0 -or $tokens[0].Value -ne '{') { throw 'top level is not a JSON object' }
    $top = Get-ForgeJsonMembers $tokens 0
    if ($top.Close -ne $tokens.Count - 1) { throw 'content after the top-level JSON object' }
    $servers = @($top.Members | Where-Object { $_.Key -ceq 'mcpServers' })
    if ($servers.Count -eq 0) { return $null }
    if ($servers.Count -gt 1) { throw 'duplicate mcpServers' }
    $open = $servers[0].ValueIndex
    if ($tokens[$open].Value -ne '{') { throw 'mcpServers is not an object' }
    $inner = Get-ForgeJsonMembers $tokens $open
    $hits = @($inner.Members | Where-Object { $_.Key -ceq $ServerName })
    if ($hits.Count -eq 0) { return $null }
    if ($hits.Count -gt 1) { throw 'duplicate skyrim-forge entries' }
    $member = $hits[0]
    $valueStart = $tokens[$member.ValueIndex].Index
    $valueStop = $tokens[$member.ValueEnd].Index + $tokens[$member.ValueEnd].Length
    if ($tokens[$member.SepIndex].Value -eq ',') {
        $cut = $tokens[$member.KeyIndex].Index; $cutEnd = $tokens[$member.SepIndex + 1].Index
    } elseif ($tokens[$member.KeyIndex - 1].Value -eq ',') {
        $cut = $tokens[$member.KeyIndex - 1].Index; $cutEnd = $valueStop
    } else {
        $cut = $tokens[$open].Index + 1; $cutEnd = $tokens[$inner.Close].Index
    }
    $entry = $Text.Substring($valueStart, $valueStop - $valueStart) | ConvertFrom-Json
    return [pscustomobject]@{
        Command = [string](Get-ForgeProperty $entry 'command')
        Arguments = @(Get-ForgeProperty $entry 'args')
        NewText = $Text.Remove($cut, $cutEnd - $cut)
    }
}

# ---- TOML (Codex, Grok): remove the [mcp_servers.skyrim-forge] table and its subtables.
function ConvertFrom-ForgeQuoted([string]$Raw) {
    $Raw = $Raw.Trim()
    if ($Raw.Length -ge 2 -and $Raw[0] -eq [char]34 -and $Raw[$Raw.Length - 1] -eq [char]34) {
        return [regex]::Replace($Raw.Substring(1, $Raw.Length - 2), '\\(.)', [Text.RegularExpressions.MatchEvaluator] { param($m) $m.Groups[1].Value })
    }
    if ($Raw.Length -ge 2 -and $Raw[0] -eq [char]39 -and $Raw[$Raw.Length - 1] -eq [char]39) {
        return $Raw.Substring(1, $Raw.Length - 2).Replace("''", "'")
    }
    return $Raw
}
function Get-ForgeQuotedList([string]$Text) {
    $items = @()
    foreach ($match in [regex]::Matches($Text, '"(?:[^"\\]|\\.)*"|''[^'']*''')) { $items += (ConvertFrom-ForgeQuoted $match.Value) }
    return $items
}
function Find-ForgeTomlServer([string]$Text) {
    $newline = if ($Text.Contains("`r`n")) { "`r`n" } else { "`n" }
    $lines = $Text -split "`r?`n"
    $header = '^\s*\[\s*mcp_servers\s*\.\s*(?:"skyrim-forge"|''skyrim-forge''|skyrim-forge)\s*(\.[^\]]*)?\]\s*(#.*)?$'
    $inOurs = $false; $isMain = $false; $found = $false
    $drop = New-Object 'bool[]' $lines.Count
    $commandRaw = $null; $argsText = $null; $collectArgs = $false
    for ($i = 0; $i -lt $lines.Count; $i++) {
        $line = $lines[$i]
        if ($line -match '^\s*\[') {
            $match = [regex]::Match($line, $header)
            $inOurs = $match.Success
            $isMain = $inOurs -and -not $match.Groups[1].Success
            if ($isMain) { $found = $true }
            $collectArgs = $false
        }
        if (-not $inOurs) { continue }
        $drop[$i] = $true
        if (-not $isMain) { continue }
        if ($collectArgs) { $argsText += ' ' + $line; if ($line.Contains(']')) { $collectArgs = $false }; continue }
        if ($line -match '^\s*command\s*=\s*(.+?)\s*$') { $commandRaw = $Matches[1] }
        elseif ($line -match '^\s*args\s*=\s*(.*)$') { $argsText = $Matches[1]; if (-not $argsText.Contains(']')) { $collectArgs = $true } }
    }
    if (-not $found) {
        if ([regex]::IsMatch($Text, '(?m)^\s*(?:mcp_servers\s*\.\s*)?["'']?skyrim-forge["'']?\s*=')) { throw 'skyrim-forge entry in an unrecognised TOML layout' }
        return $null
    }
    $command = $null
    if ($commandRaw) {
        $value = [regex]::Match($commandRaw, '^("(?:[^"\\]|\\.)*"|''[^'']*'')').Value
        $command = ConvertFrom-ForgeQuoted $value
    }
    $kept = New-Object System.Collections.Generic.List[string]
    for ($i = 0; $i -lt $lines.Count; $i++) { if (-not $drop[$i]) { $kept.Add($lines[$i]) } }
    return [pscustomobject]@{ Command = $command; Arguments = @(Get-ForgeQuotedList ([string]$argsText)); NewText = ($kept -join $newline) }
}

# ---- YAML (Hermes): remove the skyrim-forge block under the top-level mcp_servers map.
function Get-ForgeIndent([string]$Line) { return $Line.Length - $Line.TrimStart(' ').Length }
function Find-ForgeYamlServer([string]$Text) {
    $newline = if ($Text.Contains("`r`n")) { "`r`n" } else { "`n" }
    $lines = $Text -split "`r?`n"
    $start = -1
    for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match '^mcp_servers:\s*(#.*)?$') { $start = $i; break } }
    if ($start -lt 0) {
        if ($Text.Contains('skyrim-forge')) { throw 'skyrim-forge entry in an unrecognised YAML layout' }
        return $null
    }
    $end = $start + 1
    while ($end -lt $lines.Count -and ($lines[$end].Trim() -eq '' -or $lines[$end].StartsWith(' ') -or $lines[$end].StartsWith('#'))) { $end++ }
    $childIndent = -1
    for ($i = $start + 1; $i -lt $end; $i++) {
        if ($lines[$i].Trim() -ne '' -and -not $lines[$i].TrimStart().StartsWith('#')) { $childIndent = Get-ForgeIndent $lines[$i]; break }
    }
    if ($childIndent -le 0) { return $null }
    $key = -1
    $keyPattern = '^' + (' ' * $childIndent) + '(?:skyrim-forge|"skyrim-forge"|''skyrim-forge''):\s*(#.*)?$'
    for ($i = $start + 1; $i -lt $end; $i++) { if ($lines[$i] -match $keyPattern) { $key = $i; break } }
    if ($key -lt 0) {
        if ([regex]::IsMatch(($lines[($start + 1)..($end - 1)] -join "`n"), '(?m)^\s+["'']?skyrim-forge["'']?\s*:')) { throw 'skyrim-forge entry in an unrecognised YAML layout' }
        return $null
    }
    $last = $key
    for ($i = $key + 1; $i -lt $end; $i++) {
        if ($lines[$i].Trim() -eq '') { continue }
        if ((Get-ForgeIndent $lines[$i]) -gt $childIndent) { $last = $i } else { break }
    }
    $command = $null; $arguments = @()
    for ($i = $key + 1; $i -le $last; $i++) {
        if ($lines[$i] -match '^\s+command:\s*(.+?)\s*$') { $command = ConvertFrom-ForgeQuoted $Matches[1] }
        elseif ($lines[$i] -match '^(\s+)args:\s*(.*?)\s*$') {
            $rest = $Matches[2]; $argIndent = $Matches[1].Length
            if ($rest.StartsWith('[')) {
                $arguments = @($rest.Trim('[', ']').Split(',') | ForEach-Object { ConvertFrom-ForgeQuoted $_ } | Where-Object { $_ -ne '' })
            } else {
                for ($j = $i + 1; $j -le $last -and $lines[$j] -match '^(\s*)-\s+(.*?)\s*$' -and $Matches[1].Length -ge $argIndent; $j++) {
                    $arguments += (ConvertFrom-ForgeQuoted $Matches[2])
                }
            }
        }
    }
    $kept = New-Object System.Collections.Generic.List[string]
    for ($i = 0; $i -lt $lines.Count; $i++) { if ($i -lt $key -or $i -gt $last) { $kept.Add($lines[$i]) } }
    # An emptied map must stay a map: Hermes reads mcp_servers with .get().
    $hasChild = $false
    for ($i = $start + 1; $i -lt $end; $i++) {
        if (($i -lt $key -or $i -gt $last) -and $lines[$i].Trim() -ne '' -and -not $lines[$i].TrimStart().StartsWith('#')) { $hasChild = $true; break }
    }
    if (-not $hasChild) { $kept[$start] = 'mcp_servers: {}' }
    return [pscustomobject]@{ Command = $command; Arguments = $arguments; NewText = ($kept -join $newline) }
}

function Get-ForgeProviderConfigs {
    $userHome = if ($env:USERPROFILE) { $env:USERPROFILE } else { [Environment]::GetFolderPath('UserProfile') }
    $rows = New-Object System.Collections.Generic.List[object]
    $codexHome = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $userHome '.codex' }
    $grokHome = if ($env:GROK_HOME) { $env:GROK_HOME } else { Join-Path $userHome '.grok' }
    $kimiHome = if ($env:KIMI_CODE_HOME) { $env:KIMI_CODE_HOME } else { Join-Path $userHome '.kimi-code' }
    $rows.Add(@{ Provider = 'Codex'; Path = (Join-Path $codexHome 'config.toml'); Kind = 'toml' })
    $rows.Add(@{ Provider = 'Grok'; Path = (Join-Path $grokHome 'config.toml'); Kind = 'toml' })
    $rows.Add(@{ Provider = 'Claude'; Path = (Join-Path $userHome '.claude.json'); Kind = 'json' })
    if ($env:CLAUDE_CONFIG_DIR) { $rows.Add(@{ Provider = 'Claude'; Path = (Join-Path $env:CLAUDE_CONFIG_DIR '.claude.json'); Kind = 'json' }) }
    if ($env:APPDATA) { $rows.Add(@{ Provider = 'Claude Desktop'; Path = (Join-Path $env:APPDATA 'Claude\claude_desktop_config.json'); Kind = 'json' }) }
    if ($env:LOCALAPPDATA) {
        foreach ($package in @(Get-ChildItem -LiteralPath (Join-Path $env:LOCALAPPDATA 'Packages') -Directory -Filter 'Claude_*' -Force -ErrorAction SilentlyContinue)) {
            $rows.Add(@{ Provider = 'Claude Desktop'; Path = (Join-Path $package.FullName 'LocalCache\Roaming\Claude\claude_desktop_config.json'); Kind = 'json' })
        }
    }
    $rows.Add(@{ Provider = 'Kimi'; Path = (Join-Path $kimiHome 'mcp.json'); Kind = 'json' })
    $hermesHome = if ($env:HERMES_HOME) { $env:HERMES_HOME } elseif ($env:LOCALAPPDATA) { Join-Path $env:LOCALAPPDATA 'hermes' } else { $null }
    if ($hermesHome) { $rows.Add(@{ Provider = 'Hermes'; Path = (Join-Path $hermesHome 'config.yaml'); Kind = 'yaml' }) }
    $seen = @{}
    foreach ($row in $rows) {
        $key = (Get-ForgeFullPath $row.Path)
        if (-not $key -or $seen.ContainsKey($key.ToLowerInvariant())) { continue }
        $seen[$key.ToLowerInvariant()] = $true
        if (Test-Path -LiteralPath $row.Path -PathType Leaf) { $row }
    }
}

# Find a prior PASS receipt for this root: proof that an earlier run already removed it.
function Get-ForgePriorReceipt([string]$TargetRoot) {
    if (-not $env:LOCALAPPDATA) { return $null }
    $logs = Join-Path $env:LOCALAPPDATA 'Skyrim-Forge\logs'
    foreach ($file in @(Get-ChildItem -LiteralPath $logs -Filter 'uninstall-*.json' -File -ErrorAction SilentlyContinue | Sort-Object Name -Descending)) {
        try {
            $doc = [IO.File]::ReadAllText($file.FullName) | ConvertFrom-Json
            if ((Get-ForgeProperty $doc 'result') -eq 'PASS' -and (Test-ForgeSamePath (Get-ForgeProperty $doc 'root') $TargetRoot)) { return $file.FullName }
        } catch { }
    }
    return $null
}

function Get-ForgeConfiguredPath([string]$ConfigText, [string]$Key) {
    $match = [regex]::Match($ConfigText, '(?m)^\s*' + [regex]::Escape($Key) + '\s*=\s*("(?:[^"\\]|\\.)*"|''[^'']*'')')
    if (-not $match.Success) { return $null }
    $value = ConvertFrom-ForgeQuoted $match.Groups[1].Value
    if (-not $value) { return $null }
    return (Get-ForgeFullPath ([Environment]::ExpandEnvironmentVariables($value)))
}

# Stdout JSON is ASCII (other characters as JSON escapes), so it parses the same under any console code page.
function ConvertTo-ForgeStdoutJson($Value, [switch]$Compress) {
    $json = if ($Compress) { $Value | ConvertTo-Json -Depth 6 -Compress } else { $Value | ConvertTo-Json -Depth 6 }
    return [regex]::Replace($json, '[^\x00-\x7F]', [Text.RegularExpressions.MatchEvaluator] { param($m) ('\u{0:x4}' -f [int][char]$m.Value) })
}

function Write-ForgeFailure([string]$Message, [bool]$Restored) {
    $line = [ordered]@{ result = 'FAIL'; step = $script:Step; error = $Message; restored = $Restored; root = $script:TargetRoot; line = $script:FailedLine }
    Write-Output (ConvertTo-ForgeStdoutJson $line -Compress)
}

$script:TargetRoot = $Root
$phaseApplied = $false
try {
    if (($RemoveWorkspaces -or $RemoveToolVault) -and -not $Purge) { throw '-RemoveWorkspaces and -RemoveToolVault only widen -Purge; add -Purge.' }
    $script:Step = 'helpers'
    $helpers = Join-Path $PSScriptRoot 'scripts'
    foreach ($name in @('Forge-AppData.ps1', 'Provider-Skills.ps1')) {
        if (-not (Test-Path -LiteralPath (Join-Path $helpers $name) -PathType Leaf)) { throw ('Forge helper missing: {0}. Re-extract the complete Forge release.' -f (Join-Path $helpers $name)) }
    }
    . (Join-Path $helpers 'Provider-Skills.ps1')

    $script:Step = 'root'
    if (-not $Root) { $Root = $PSScriptRoot }
    $Root = Get-ForgeFullPath $Root
    $script:TargetRoot = $Root
    if (-not $Root -or $Root -eq ([IO.Path]::GetPathRoot($Root)).TrimEnd('\')) { throw 'Refusing a drive-root or empty uninstall target.' }
    $VenvPython = Join-Path $Root '.venv\Scripts\python.exe'
    $mode = 'installed'
    $version = $null
    if (Test-Path -LiteralPath $Root -PathType Container) {
        if (Test-Path -LiteralPath (Join-Path $Root '.git')) { throw ('Git checkout refused: {0} is a source tree; remove it with Git, not the uninstaller.' -f $Root) }
        $ancestor = Get-Item -LiteralPath $Root -Force
        while ($ancestor) {
            if ($ancestor.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw ('Refusing a linked uninstall path: {0}' -f $ancestor.FullName) }
            if (Test-Path -LiteralPath (Join-Path $ancestor.FullName 'SkyrimSE.exe')) { throw 'Refusing an uninstall target inside a game installation.' }
            $ancestor = $ancestor.Parent
        }
    }
    $hasEvidence = (Test-Path -LiteralPath (Join-Path $Root 'forge.cmd') -PathType Leaf) -and (Test-Path -LiteralPath (Join-Path $Root 'skyrim_forge\version.py') -PathType Leaf)
    if (-not $hasEvidence) {
        $prior = Get-ForgePriorReceipt $Root
        if (-not $prior) { throw ('Not a Forge install root (forge.cmd and skyrim_forge\version.py are missing): {0}' -f $Root) }
        $mode = 'already-uninstalled'
        Add-Kept 'install-root' $Root ('already uninstalled; receipt ' + $prior)
    } else {
        $versionText = [IO.File]::ReadAllText((Join-Path $Root 'skyrim_forge\version.py'))
        $versionMatch = [regex]::Match($versionText, '(?m)^VERSION\s*=\s*"([^"]+)"')
        if ($versionMatch.Success) { $version = $versionMatch.Groups[1].Value }
        $descriptorPath = Join-Path $Root 'INSTALLATION.json'
        $descriptor = $null
        if (Test-Path -LiteralPath $descriptorPath -PathType Leaf) {
            try { $descriptor = [IO.File]::ReadAllText($descriptorPath) | ConvertFrom-Json } catch { throw ('INSTALLATION.json is unreadable; preserve and inspect: {0}' -f $descriptorPath) }
            if ((Get-ForgeProperty $descriptor 'product') -ne 'Skyrim Forge') { throw ('INSTALLATION.json does not describe Skyrim Forge: {0}' -f $descriptorPath) }
        }
    }

    # ---- install root: manifest-owned files and installer-generated items; private paths stay.
    $script:Step = 'classify-root'
    $manifestPath = Join-Path $Root 'MANIFEST.json'
    if ($mode -eq 'installed' -and -not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) {
        Add-Kept 'install-root' $Root 'no MANIFEST.json, so no per-file ownership proof; nothing in the root is removed'
    } elseif ($mode -eq 'installed') {
        $manifest = [IO.File]::ReadAllText($manifestPath) | ConvertFrom-Json
        if ((Get-ForgeProperty $manifest 'product') -ne 'Skyrim Forge') { throw 'MANIFEST.json does not describe Skyrim Forge.' }
        $manifestFiles = @{}; $manifestDirs = @{}
        foreach ($file in @(Get-ForgeProperty $manifest 'files')) {
            $relative = ([string](Get-ForgeProperty $file 'path')).Replace('\', '/')
            if (-not $relative -or $relative -match '(^|/)\.\.?(/|$)|:|^/|//') { throw ('Unsafe manifest path: {0}' -f $relative) }
            $manifestFiles[$relative.ToLowerInvariant()] = [string](Get-ForgeProperty $file 'sha256')
            $index = $relative.LastIndexOf('/')
            while ($index -gt 0) { $manifestDirs[$relative.Substring(0, $index).ToLowerInvariant()] = $true; $index = $relative.LastIndexOf('/', $index - 1) }
        }
        foreach ($name in $ReportNames) { if (-not $manifestFiles.ContainsKey($name.ToLowerInvariant())) { $manifestFiles[$name.ToLowerInvariant()] = '' } }
        $fileCount = 0; $bytecode = 0
        $pending = New-Object 'System.Collections.Generic.Stack[string]'; $pending.Push('')
        while ($pending.Count) {
            $directory = $pending.Pop()
            foreach ($item in @(Get-ChildItem -LiteralPath (Join-Path $Root $directory) -Force)) {
                $relative = if ($directory) { $directory + '/' + $item.Name } else { $item.Name }
                $key = $relative.ToLowerInvariant()
                $linked = [bool]($item.Attributes -band [IO.FileAttributes]::ReparsePoint)
                $native = Join-Path $Root $relative
                if ($manifestFiles.ContainsKey($key)) {
                    $digest = $manifestFiles[$key]
                    if ($item.PSIsContainer -or $linked) { Add-Kept 'changed-type' $native 'listed as a file in MANIFEST.json but is a folder or link'; continue }
                    if ($digest -and $key -ne 'version.txt' -and (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash -ine $digest) {
                        Add-Kept 'edited-file' $native 'changed since install (digest differs from MANIFEST.json)'; continue
                    }
                    $script:RootItems.Add([pscustomobject]@{ Relative = $relative; Directory = $false }); $fileCount++
                } elseif ($manifestDirs.ContainsKey($key)) {
                    if ($linked -or -not $item.PSIsContainer) { Add-Kept 'changed-type' $native 'listed as a folder in MANIFEST.json but is a file or link'; continue }
                    $script:OwnedDirs.Add($relative)
                    $pending.Push($relative)
                } elseif (-not $directory -and $key -eq '.venv' -and $item.PSIsContainer -and -not $linked -and (Test-Path -LiteralPath (Join-Path $item.FullName 'pyvenv.cfg') -PathType Leaf)) {
                    $script:RootItems.Insert(0, [pscustomobject]@{ Relative = $relative; Directory = $true })
                    Add-Removed 'venv' $native 'virtual environment created by Install-or-Update.ps1'
                } elseif (-not $directory -and $key -eq 'installation.json' -and -not $item.PSIsContainer) {
                    $script:RootItems.Add([pscustomobject]@{ Relative = $relative; Directory = $false })
                    Add-Removed 'descriptor' $native 'install descriptor written by Install-or-Update.ps1'
                } elseif (-not $directory -and $key -eq 'reports' -and $item.PSIsContainer -and -not $linked) {
                    $report = Join-Path $item.FullName 'ai-integration.json'
                    if (Test-Path -LiteralPath $report -PathType Leaf) {
                        $script:RootItems.Add([pscustomobject]@{ Relative = 'REPORTS/ai-integration.json'; Directory = $false })
                        Add-Removed 'report' $report 'provider report written by Register-MCP.ps1'
                    }
                    foreach ($other in @(Get-ChildItem -LiteralPath $item.FullName -Force | Where-Object { $_.Name -ine 'ai-integration.json' })) { Add-Kept 'private' $other.FullName 'not written by a Forge installer' }
                    $script:OwnedDirs.Add($relative)
                } elseif (-not $directory -and $key -match '^register-[a-z0-9]+\.json$' -and -not $item.PSIsContainer -and -not $linked -and (Test-ForgeRegisterReport $item.FullName)) {
                    # The bundle's Install-SkyrimForge.ps1 runs Register-MCP.ps1 -ReportPath <root>\REGISTER-<provider>.json.
                    $script:RootItems.Add([pscustomobject]@{ Relative = $relative; Directory = $false })
                    Add-Removed 'report' $native 'provider report written by Register-MCP.ps1 for this root'
                } elseif ($item.Name -ieq '__pycache__' -and $item.PSIsContainer -and -not $linked) {
                    $script:RootItems.Add([pscustomobject]@{ Relative = $relative; Directory = $true }); $bytecode++
                } elseif (-not $directory -and $key -eq 'workspaces') {
                    if ($RemoveWorkspaces) {
                        $script:RootItems.Add([pscustomobject]@{ Relative = $relative; Directory = $true })
                        Add-Removed 'workspaces' $native '-RemoveWorkspaces'
                    } else { Add-Kept 'workspaces' $native 'user mods; removed only with -Purge -RemoveWorkspaces' }
                } else {
                    Add-Kept 'private' $native 'not listed in MANIFEST.json and not generated by a Forge installer'
                }
            }
        }
        Add-Removed 'install-files' $Root ('{0} file(s) listed in MANIFEST.json with matching digests' -f $fileCount)
        if ($bytecode) { Add-Removed 'bytecode' $Root ('{0} __pycache__ folder(s)' -f $bytecode) }
        Add-Removed 'install-root' $Root 'the folder itself, only if nothing private is left in it'
        if (Test-ForgeInside $PSScriptRoot $Root) { $script:Warnings.Add('This script runs from the install root; it is removed with it and the run continues from memory.') }
        # Uninstall Forge.bat names itself here: cmd reads it again after PowerShell returns, so its
        # deletion waits for this process to end (a verified owned file, deferred, not skipped).
        $launcher = $env:SKYRIM_FORGE_UNINSTALL_LAUNCHER
        if ($launcher) {
            foreach ($item in $script:RootItems.ToArray()) {
                if (-not $item.Directory -and (Test-ForgeSamePath (Join-Path $Root $item.Relative) $launcher)) {
                    [void]$script:RootItems.Remove($item)
                    $script:Deferred.Add((Join-Path $Root $item.Relative))
                    $script:RemovedFiles.Add($item.Relative)
                }
            }
        }
    }

    # ---- MCP registrations: only the skyrim-forge entry whose command is this root's venv Python.
    $script:Step = 'classify-providers'
    foreach ($config in @(Get-ForgeProviderConfigs)) {
        $read = $null; $found = $null
        try {
            $read = Read-ForgeText $config.Path
            $found = switch ($config.Kind) {
                'json' { Find-ForgeJsonServer $read.Text }
                'toml' { Find-ForgeTomlServer $read.Text }
                'yaml' { Find-ForgeYamlServer $read.Text }
            }
        } catch {
            if ($read -and $read.Text.Contains($ServerName)) { Add-Kept 'mcp-entry' $config.Path ('could not be read safely, left untouched: ' + $_.Exception.Message) }
            continue
        }
        if ($null -eq $found) { continue }
        $foundArguments = (@($found.Arguments) -join ' ')
        $owned = (Test-ForgeSamePath $found.Command $VenvPython) -and ($McpArgumentForms -ccontains $foundArguments)
        if ($owned) {
            $script:Actions.Add([pscustomobject]@{ Type = 'provider'; Path = $config.Path; Provider = $config.Provider; Kind = $config.Kind; Original = $read.Bytes; New = (ConvertTo-ForgeBytes $found.NewText $read.Bom) })
            Add-Removed 'mcp-entry' $config.Path ('{0}: skyrim-forge runs {1} {2}' -f $config.Provider, $VenvPython, $foundArguments)
        } else {
            Add-Kept 'mcp-entry' $config.Path ('{0}: skyrim-forge runs {1}, not this install' -f $config.Provider, $found.Command)
        }
    }

    # ---- provider skills: Forge's ownership ledgers record every skill it installed with its digest.
    $script:Step = 'classify-skills'
    $stateRoot = if ($env:LOCALAPPDATA) { Join-Path $env:LOCALAPPDATA 'Skyrim-Forge' } else { $null }
    if ($mode -eq 'installed' -and $stateRoot) {
        foreach ($ledgerFile in @(Get-ChildItem -LiteralPath (Join-Path $stateRoot 'managed-skills') -Filter '*.json' -File -Force -ErrorAction SilentlyContinue)) {
            try { $ledger = [IO.File]::ReadAllText($ledgerFile.FullName) | ConvertFrom-Json } catch { Add-Kept 'skill-ledger' $ledgerFile.FullName 'unreadable ledger'; continue }
            if ((Get-ForgeProperty $ledger 'schema') -ne 1 -or (Get-ForgeProperty $ledger 'owner') -ne 'SkyrimForge') { Add-Kept 'skill-ledger' $ledgerFile.FullName 'not a Forge ownership ledger'; continue }
            $skillsDir = [string](Get-ForgeProperty $ledger 'skills_dir')
            $stillPreserved = New-Object System.Collections.Generic.List[object]
            foreach ($entry in @(Get-ForgeProperty $ledger 'preserved')) {
                $stillPreserved.Add([ordered]@{ name = [string](Get-ForgeProperty $entry 'name'); digest = [string](Get-ForgeProperty $entry 'digest') })
                Add-Kept 'skill' (Join-Path $skillsDir ([string](Get-ForgeProperty $entry 'name'))) 'personal or unowned skill that Forge preserved at install'
            }
            foreach ($entry in @(Get-ForgeProperty $ledger 'skills')) {
                $name = [string](Get-ForgeProperty $entry 'name')
                if ($name -notmatch '^[a-z0-9][a-z0-9-]*$') { continue }
                $target = Join-Path $skillsDir $name
                if (-not (Test-Path -LiteralPath $target)) { continue }
                $item = Get-Item -LiteralPath $target -Force
                $current = $null
                if (-not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -and $item.PSIsContainer) {
                    try { Assert-ForgeSkillTree $target; $current = Get-ForgeSkillDigest $target } catch { $current = $null }
                }
                if ($current -and $current -ceq [string](Get-ForgeProperty $entry 'digest')) {
                    $script:Actions.Add([pscustomobject]@{ Type = 'skill'; Path = $target; Stage = (Join-Path (Split-Path -Parent $skillsDir) ('.skyrim-forge-skill-work\uninstall-' + $RunId.Substring(0, 8) + '\' + $name)) })
                    Add-Removed 'skill' $target ('installed by Forge; digest matches ledger ' + $ledgerFile.Name)
                } else {
                    $stillPreserved.Add([ordered]@{ name = $name; digest = [string]$current })
                    Add-Kept 'skill' $target 'edited since Forge installed it (digest differs from the ledger)'
                }
            }
            $newLedger = $null
            if (-not $stillPreserved.Count) { Add-Removed 'skill-ledger' $ledgerFile.FullName 'no skill left for Forge to track' }
            if ($stillPreserved.Count) {
                $doc = [ordered]@{ schema = 1; owner = 'SkyrimForge'; provider = [string](Get-ForgeProperty $ledger 'provider'); skills_dir = $skillsDir; skills = @(); preserved = $stillPreserved.ToArray() }
                $newLedger = $Utf8NoBom.GetBytes(($doc | ConvertTo-Json -Depth 6) + "`n")
            }
            $script:Actions.Add([pscustomobject]@{ Type = 'ledger'; Path = $ledgerFile.FullName; Original = [IO.File]::ReadAllBytes($ledgerFile.FullName); New = $newLedger })
        }
    }

    # ---- SKYRIM_FORGE_ROOT, only when it names this root.
    $script:Step = 'classify-environment'
    $registered = Get-ForgeUserEnv 'SKYRIM_FORGE_ROOT'
    if ($registered) {
        if (Test-ForgeSamePath $registered $Root) {
            $script:Actions.Add([pscustomobject]@{ Type = 'env'; Name = 'SKYRIM_FORGE_ROOT'; Old = $registered })
            Add-Removed 'user-env' 'SKYRIM_FORGE_ROOT' ('names this root: ' + $registered)
        } else { Add-Kept 'user-env' 'SKYRIM_FORGE_ROOT' ('names another install: ' + $registered) }
    }
    foreach ($name in @('HOUSECARL_ROOT', 'HOUSECARL_MCP')) {
        if (Get-ForgeUserEnv $name) { Add-Kept 'user-env' $name 'houseCARL is a separate product' }
    }

    # ---- scheduled maintenance: read-only look here; forge maintain --unschedule decides at apply.
    $script:Step = 'classify-task'
    if ($mode -eq 'installed') {
        try {
            $task = @(Get-ScheduledTask -TaskPath '\' -ErrorAction Stop | Where-Object { $_.TaskName -eq $TaskName }) | Select-Object -First 1
            if ($task) {
                $taskActions = @($task.Actions)
                $launcher = '"' + (Join-Path $Root 'forge.cmd') + '" maintain --no-self-test'
                $predicted = $taskActions.Count -eq 1 -and ([string]$task.Description).Contains($TaskMarker) -and [string]$taskActions[0].Execute -ieq 'cmd.exe' -and ([string]$taskActions[0].Arguments).IndexOf($launcher, [StringComparison]::OrdinalIgnoreCase) -ge 0
                if ($predicted) {
                    $script:Actions.Add([pscustomobject]@{ Type = 'task'; Path = $TaskName })
                    Add-Removed 'scheduled-task' $TaskName 'check-only maintenance task for this root; removed through forge maintain --unschedule'
                } else { Add-Kept 'scheduled-task' $TaskName 'not the check-only task Forge registered for this root' }
            }
        } catch { Add-Kept 'scheduled-task' $TaskName ('Task Scheduler query failed; nothing removed: ' + $_.Exception.Message) }
    }

    # ---- user state: kept unless -Purge; workspaces and third-party tools need their own switch.
    $script:Step = 'classify-state'
    $userHome = if ($env:USERPROFILE) { $env:USERPROFILE } else { [Environment]::GetFolderPath('UserProfile') }
    $stateHome = Join-Path $userHome '.skyrim-forge'
    $configText = ''
    if (Test-Path -LiteralPath (Join-Path $stateHome 'config.toml') -PathType Leaf) { $configText = [IO.File]::ReadAllText((Join-Path $stateHome 'config.toml')) }
    $defaultWorkspaces = @((Join-Path $Root 'Workspaces'), (Join-Path $stateHome 'Workspaces'))
    $configuredWorkspace = Get-ForgeConfiguredPath $configText 'workspace_root'
    $configuredVault = Get-ForgeConfiguredPath $configText 'tool_vault_root'
    if ($configuredWorkspace -and -not (@($defaultWorkspaces | Where-Object { Test-ForgeSamePath $_ $configuredWorkspace }).Count)) {
        Add-Kept 'workspaces' $configuredWorkspace 'configured workspace outside Forge default locations; never removed'
    }
    if ($configuredVault -and -not (Test-ForgeSamePath $configuredVault (Join-Path $stateHome 'tool-vault'))) {
        Add-Kept 'tool-vault' $configuredVault 'configured tool vault outside Forge default locations; never removed'
    }
    if ($env:SKYRIM_FORGE_CONFIG) { Add-Kept 'config' $env:SKYRIM_FORGE_CONFIG 'isolated configuration named by SKYRIM_FORGE_CONFIG; never removed' }
    if (Test-Path -LiteralPath $stateHome -PathType Container) {
        $purgeNames = @('config.reverse-bindings.json', 'audit.jsonl', 'logs', 'ck-runs', 'index', 'worker')
        foreach ($item in @(Get-ChildItem -LiteralPath $stateHome -Force)) {
            $name = $item.Name.ToLowerInvariant()
            if ($name -eq 'config.toml' -or $name.StartsWith('config.toml.') -or $purgeNames -contains $name) {
                if ($Purge) { $script:Purges.Add($item.FullName); Add-Removed 'state' $item.FullName '-Purge' } else { Add-Kept 'state' $item.FullName 'Forge configuration and logs; removed only with -Purge' }
            } elseif (@('tool-vault', 'sdk-vault', 'tools') -contains $name) {
                if ($RemoveToolVault) { $script:Purges.Add($item.FullName); Add-Removed 'tool-vault' $item.FullName '-Purge -RemoveToolVault' } else { Add-Kept 'tool-vault' $item.FullName 'third-party tools; removed only with -Purge -RemoveToolVault' }
            } elseif ($name -eq 'workspaces') {
                if ($RemoveWorkspaces) { $script:Purges.Add($item.FullName); Add-Removed 'workspaces' $item.FullName '-Purge -RemoveWorkspaces' } else { Add-Kept 'workspaces' $item.FullName 'user mods; removed only with -Purge -RemoveWorkspaces' }
            } elseif ($name -eq 'deploy') {
                Add-Kept 'state' $item.FullName 'deployment records are needed to undo files Forge deployed into the game'
            } else { Add-Kept 'private' $item.FullName 'not created by Forge' }
        }
    }
    if ($Purge) {
        foreach ($workspace in @($defaultWorkspaces + @($configuredWorkspace)) | Where-Object { $_ }) {
            if ($RemoveWorkspaces -and (@($defaultWorkspaces | Where-Object { Test-ForgeSamePath $_ $workspace }).Count)) { continue }
            foreach ($leaf in @('.forge\spills', '.forge\vfs-sandbox')) {
                $path = Join-Path $workspace $leaf
                if (Test-Path -LiteralPath $path -PathType Container) { $script:Purges.Add($path); Add-Removed 'state' $path '-Purge (Forge spill and sandbox runs)' }
            }
        }
    }
    if ($stateRoot -and (Test-Path -LiteralPath $stateRoot -PathType Container)) {
        foreach ($item in @(Get-ChildItem -LiteralPath $stateRoot -Force)) {
            if ($item.Name -ieq 'managed-skills') {
                if ($Purge) { $script:Purges.Add($item.FullName); Add-Removed 'state' $item.FullName '-Purge' } else { Add-Kept 'state' $item.FullName 'Forge skill ledgers (updated above); removed only with -Purge' }
                continue
            }
            if (@('logs', 'housecarl-work') -contains $item.Name.ToLowerInvariant()) {
                if ($Purge) { $script:Purges.Add($item.FullName); Add-Removed 'state' $item.FullName '-Purge' } else { Add-Kept 'state' $item.FullName 'Forge logs; removed only with -Purge' }
            } else { Add-Kept 'private' $item.FullName 'not created by Forge' }
        }
    }
    if ($mode -eq 'installed') {
        $parent = Split-Path -Parent $Root
        foreach ($backup in @(Get-ChildItem -LiteralPath $parent -Directory -Force -Filter '.forge-backup-*' -ErrorAction SilentlyContinue)) {
            Add-Kept 'backup' $backup.FullName 'last-good release kept by Update-Forge.ps1; delete by hand when no longer wanted'
        }
    }
    $housecarl = Get-ForgeUserEnv 'HOUSECARL_ROOT'
    if (-not $housecarl -and $env:LOCALAPPDATA -and (Test-Path -LiteralPath (Join-Path $env:LOCALAPPDATA 'houseCARL'))) { $housecarl = Join-Path $env:LOCALAPPDATA 'houseCARL' }
    if ($housecarl) { Add-Kept 'housecarl' $housecarl 'separate product; Forge never removes it' }
    if ($env:LOCALAPPDATA) {
        $shim = Join-Path $env:LOCALAPPDATA 'Ultimate-AI-Starter-Bundle\bin\skyrim-forge.cmd'
        if (Test-Path -LiteralPath $shim -PathType Leaf) { Add-Kept 'path-shim' $shim 'written by the Ultimate AI Starter Bundle (TOOLS/app_paths.py), not by Forge; the bundle owns it' }
    }

    $plan = [ordered]@{
        product = 'Skyrim Forge'; action = $(if ($Apply) { 'apply' } else { 'dry-run' }); mode = $mode; root = $Root; version = $version
        options = [ordered]@{ purge = [bool]$Purge; remove_workspaces = [bool]$RemoveWorkspaces; remove_tool_vault = [bool]$RemoveToolVault }
        remove = $script:Removed.ToArray(); keep = $script:Kept.ToArray(); warnings = $script:Warnings.ToArray()
    }
    if (-not $Apply) {
        $plan['result'] = 'PLAN'
        Write-Output (ConvertTo-ForgeStdoutJson $plan)
        exit 0
    }

    # ================= apply: every change below is undone on failure =================
    $script:Step = 'lock'
    Set-Location -LiteralPath ([IO.Path]::GetTempPath())
    [Environment]::CurrentDirectory = [IO.Path]::GetTempPath()
    $logs = Initialize-ForgeRealAppDataDir -Path (Join-Path $env:LOCALAPPDATA 'Skyrim-Forge\logs')
    $rootExists = Test-Path -LiteralPath $Root -PathType Container
    $lockPath = Join-Path (Split-Path -Parent $Root) ('.' + (Split-Path -Leaf $Root) + '.forge-update.lock')
    if ($mode -eq 'installed') {
        try { $script:Lock = [IO.File]::Open($lockPath, [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None) }
        catch { throw ('Forge owner update lock is unavailable (an update may be running): {0}' -f $lockPath) }
    }
    $phaseApplied = $true

    foreach ($action in @($script:Actions | Where-Object { $_.Type -eq 'task' })) {
        $script:Step = 'scheduled-task'
        $forgeCmd = Join-Path $Root 'forge.cmd'
        $global:LASTEXITCODE = 0
        # Native stderr must not become a terminating error before the exit code is read.
        $ErrorActionPreference = 'Continue'
        $output = (& $forgeCmd maintain --unschedule --approve 2>&1 | Out-String)
        $ErrorActionPreference = 'Stop'
        if ($global:LASTEXITCODE -ne 0) { throw ('forge maintain --unschedule failed: ' + $output.Trim()) }
    }
    # Provider configs are backed up before the edit; the copies stay after success.
    $backupDir = Join-Path (Split-Path -Parent $logs) ('backups\uninstall-' + $Started.ToString('yyyyMMddTHHmmss') + '-' + $RunId.Substring(0, 6))
    foreach ($action in @($script:Actions | Where-Object { $_.Type -eq 'provider' })) {
        $script:Step = 'mcp-entry ' + $action.Path
        $null = [IO.Directory]::CreateDirectory($backupDir)
        [IO.File]::WriteAllBytes((Join-Path $backupDir ($action.Provider.Replace(' ', '-') + '-' + [IO.Path]::GetFileName($action.Path) + '.bak')), $action.Original)
        $target = $action
        $script:Undo.Add([pscustomobject]@{ Type = 'bytes'; Path = $target.Path; Bytes = $target.Original })
        [IO.File]::WriteAllBytes($action.Path, $action.New)
        $check = Read-ForgeText $action.Path
        $left = switch ($action.Kind) { 'json' { Find-ForgeJsonServer $check.Text } 'toml' { Find-ForgeTomlServer $check.Text } 'yaml' { Find-ForgeYamlServer $check.Text } }
        if ($null -ne $left) { throw ('skyrim-forge entry still present after removal in ' + $action.Path) }
    }
    foreach ($action in @($script:Actions | Where-Object { $_.Type -eq 'skill' })) {
        $script:Step = 'skill ' + $action.Path
        $null = [IO.Directory]::CreateDirectory((Split-Path -Parent $action.Stage))
        [IO.Directory]::Move($action.Path, $action.Stage)
        $script:Undo.Add([pscustomobject]@{ Type = 'move'; From = $action.Stage; To = $action.Path })
    }
    foreach ($action in @($script:Actions | Where-Object { $_.Type -eq 'ledger' })) {
        $script:Step = 'skill-ledger ' + $action.Path
        $script:Undo.Add([pscustomobject]@{ Type = 'bytes'; Path = $action.Path; Bytes = $action.Original })
        if ($null -eq $action.New) {
            [IO.File]::Delete($action.Path)
            try { [IO.File]::Delete($action.Path + '.lock') } catch { }
        } else { [IO.File]::WriteAllBytes($action.Path, $action.New) }
    }
    foreach ($action in @($script:Actions | Where-Object { $_.Type -eq 'env' })) {
        $script:Step = 'user-env ' + $action.Name
        $script:Undo.Add([pscustomobject]@{ Type = 'env'; Name = $action.Name; Value = $action.Old })
        Set-ForgeUserEnv $action.Name $null
    }
    $stage = $null
    if ($script:RootItems.Count) {
        $script:Step = 'install-root'
        $stage = Join-Path (Split-Path -Parent $Root) ('.forge-rm-' + $RunId.Substring(0, 8))
        $null = [IO.Directory]::CreateDirectory($stage)
        foreach ($item in $script:RootItems) {
            $script:Step = 'install-root ' + $item.Relative
            $from = Join-Path $Root $item.Relative
            $to = Join-Path $stage $item.Relative
            $null = [IO.Directory]::CreateDirectory((Split-Path -Parent $to))
            try {
                if ($item.Directory) { [IO.Directory]::Move($from, $to) } else { [IO.File]::Move($from, $to) }
            } catch {
                throw ('{0} could not be moved (in use? close every app running Forge MCP or the Forge GUI): {1}' -f $from, $_.Exception.Message)
            }
            $script:Undo.Add([pscustomobject]@{ Type = 'move'; From = $to; To = $from })
            if (-not $item.Directory) { $script:RemovedFiles.Add($item.Relative) }
        }
    }

    # ================= commit: nothing above can fail any more =================
    $script:Undo.Clear()
    $script:Step = 'commit'
    if ($stage) { try { Remove-ForgeTree $stage } catch { $script:Warnings.Add(('Staged files were not fully deleted; remove {0} by hand: {1}' -f $stage, $_.Exception.Message)) } }
    foreach ($action in @($script:Actions | Where-Object { $_.Type -eq 'skill' })) {
        try {
            Remove-ForgeTree $action.Stage
            $work = Split-Path -Parent $action.Stage
            if ((Test-Path -LiteralPath $work) -and -not @(Get-ChildItem -LiteralPath $work -Force).Count) { [IO.Directory]::Delete($work) }
        } catch { $script:Warnings.Add(('Removed skill staging left at {0}: {1}' -f $action.Stage, $_.Exception.Message)) }
    }
    if ($mode -eq 'installed' -and $rootExists) {
        foreach ($relative in @($script:OwnedDirs | Sort-Object { $_.Split('/').Count } -Descending)) {
            $path = Join-Path $Root $relative
            if ((Test-Path -LiteralPath $path -PathType Container) -and -not @(Get-ChildItem -LiteralPath $path -Force).Count) { [IO.Directory]::Delete($path) }
        }
        $left = @(Get-ChildItem -LiteralPath $Root -Force | Where-Object { $name = $_.FullName; -not @($script:Deferred | Where-Object { Test-ForgeSamePath $_ $name }).Count })
        $cleanRoot = $false
        if ($left.Count) {
            Add-Kept 'install-root' $Root 'private files remain (listed above)'
        } elseif ($script:Deferred.Count) {
            $cleanRoot = $true
        } else {
            # A launching console can still hold the folder as its working directory.
            try { [IO.Directory]::Delete($Root) } catch { $cleanRoot = $true }
        }
        if ($script:Deferred.Count -or $cleanRoot) {
            # A detached cleaner waits for this process to end, then deletes the launcher that cmd is
            # still reading and the root only while it is empty. Paths travel in the environment.
            $env:SKYRIM_FORGE_CLEANUP = ([ordered]@{ pid = $PID; files = $script:Deferred.ToArray(); root = $(if ($cleanRoot) { $Root } else { '' }) } | ConvertTo-Json -Compress)
            $cleaner = @'
$c = $env:SKYRIM_FORGE_CLEANUP | ConvertFrom-Json
try { Wait-Process -Id ([int]$c.pid) -Timeout 900 -ErrorAction SilentlyContinue } catch { }
Start-Sleep -Seconds 2
foreach ($f in @($c.files)) { for ($i = 0; $i -lt 30; $i++) { try { if (Test-Path -LiteralPath $f) { [IO.File]::Delete($f) }; break } catch { Start-Sleep -Seconds 1 } } }
if ($c.root) { for ($i = 0; $i -lt 120; $i++) { if (-not (Test-Path -LiteralPath $c.root)) { break }; if (@(Get-ChildItem -LiteralPath $c.root -Force).Count) { break }; try { [IO.Directory]::Delete($c.root); break } catch { Start-Sleep -Seconds 1 } } }
'@
            $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($cleaner))
            Start-Process -FilePath (Get-Process -Id $PID).Path -ArgumentList @('-NoLogo', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', $encoded) -WorkingDirectory ([IO.Path]::GetTempPath()) -WindowStyle Hidden
            Remove-Item Env:SKYRIM_FORGE_CLEANUP -ErrorAction SilentlyContinue
            $script:Warnings.Add('The launcher and the empty install folder are removed by a background step a few seconds after this window closes.')
        }
    }
    foreach ($path in $script:Purges) {
        try { Remove-ForgeTree $path } catch { $script:Warnings.Add(('Could not remove {0}: {1}' -f $path, $_.Exception.Message)) }
    }
    foreach ($folder in @($stateHome, $stateRoot) | Where-Object { $_ }) {
        if ($Purge -and (Test-Path -LiteralPath $folder -PathType Container) -and -not @(Get-ChildItem -LiteralPath $folder -Force).Count) { try { [IO.Directory]::Delete($folder) } catch { } }
    }
    if ($script:Lock) { $script:Lock.Dispose(); $script:Lock = $null; try { [IO.File]::Delete($lockPath) } catch { } }
    if (Test-Path -LiteralPath $backupDir) { $plan['backups'] = $backupDir }

    $script:Step = 'receipt'
    $plan['result'] = 'PASS'
    $plan['keep'] = $script:Kept.ToArray()
    $plan['warnings'] = $script:Warnings.ToArray()
    $plan['started'] = $Started.ToString('o')
    $plan['finished'] = [DateTime]::UtcNow.ToString('o')
    $receiptPath = $null
    try {
        $logs = Initialize-ForgeRealAppDataDir -Path (Join-Path $env:LOCALAPPDATA 'Skyrim-Forge\logs')
        $receiptPath = Join-Path $logs ('uninstall-' + $Started.ToString('yyyyMMddTHHmmssfff') + '-' + $RunId.Substring(0, 6) + '.json')
        $receipt = [ordered]@{}
        foreach ($key in $plan.Keys) { $receipt[$key] = $plan[$key] }
        $receipt['removed_files'] = $script:RemovedFiles.ToArray()
        [IO.File]::WriteAllText($receiptPath, ($receipt | ConvertTo-Json -Depth 6) + "`n", $Utf8NoBom)
    } catch {
        $receiptPath = $null
        $plan['warnings'] = $script:Warnings.ToArray() + @('Receipt not written: ' + $_.Exception.Message)
    }
    $plan['receipt'] = $receiptPath
    Write-Output (ConvertTo-ForgeStdoutJson $plan)
    exit 0
} catch {
    $message = $_.Exception.Message
    # The script line that failed, for a bug report; the message stays the user-facing cause.
    $script:FailedLine = if ($_.InvocationInfo) { $_.InvocationInfo.ScriptLineNumber } else { 0 }
    $restored = $true
    for ($i = $script:Undo.Count - 1; $i -ge 0; $i--) {
        $undoItem = $script:Undo[$i]
        try {
            switch ($undoItem.Type) {
                'bytes' { [IO.File]::WriteAllBytes($undoItem.Path, $undoItem.Bytes) }
                'move' {
                    $null = [IO.Directory]::CreateDirectory((Split-Path -Parent $undoItem.To))
                    if ([IO.Directory]::Exists($undoItem.From)) { [IO.Directory]::Move($undoItem.From, $undoItem.To) } else { [IO.File]::Move($undoItem.From, $undoItem.To) }
                }
                'env' { Set-ForgeUserEnv $undoItem.Name $undoItem.Value }
            }
        } catch { $restored = $false; $message += ('; restore failed for {0}: {1}' -f $(if ($undoItem.PSObject.Properties['Path']) { $undoItem.Path } elseif ($undoItem.PSObject.Properties['To']) { $undoItem.To } else { $undoItem.Name }), $_.Exception.Message) }
    }
    if ($script:Lock) { $script:Lock.Dispose() }
    if ($phaseApplied -and $env:LOCALAPPDATA) {
        try {
            $logs = Join-Path $env:LOCALAPPDATA 'Skyrim-Forge\logs'
            if (Test-Path -LiteralPath $logs -PathType Container) {
                $failed = [ordered]@{ product = 'Skyrim Forge'; result = 'FAIL'; root = $script:TargetRoot; step = $script:Step; error = $message; restored = $restored; started = $Started.ToString('o'); finished = [DateTime]::UtcNow.ToString('o') }
                [IO.File]::WriteAllText((Join-Path $logs ('uninstall-' + $Started.ToString('yyyyMMddTHHmmssfff') + '-' + $RunId.Substring(0, 6) + '-failed.json')), ($failed | ConvertTo-Json -Depth 4) + "`n", $Utf8NoBom)
            }
        } catch { }
    }
    Write-ForgeFailure $message $restored
    exit 1
}
