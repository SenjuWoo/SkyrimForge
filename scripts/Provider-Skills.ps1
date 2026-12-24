# Forge owns its provider paths, skill digests and recoverable swaps independently of the AI bundle.
$ForgeAppDataHelper = Join-Path $PSScriptRoot 'Forge-AppData.ps1'
if (-not (Test-Path -LiteralPath $ForgeAppDataHelper -PathType Leaf)) { throw "Forge helper missing: $ForgeAppDataHelper. Re-extract the complete Forge release." }
. $ForgeAppDataHelper

function Get-ForgeProviderSkillsRoot([string]$Provider) {
    $profileRoot = if ($env:USERPROFILE) { $env:USERPROFILE } else { [Environment]::GetFolderPath('UserProfile') }
    switch ($Provider) {
        'Codex' { return (Join-Path $profileRoot '.agents\skills') }
        'Claude' { $homeRoot = if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $profileRoot '.claude' } }
        'Grok' { $homeRoot = if ($env:GROK_HOME) { $env:GROK_HOME } else { Join-Path $profileRoot '.grok' } }
        'Kimi' { $homeRoot = if ($env:KIMI_CODE_HOME) { $env:KIMI_CODE_HOME } else { Join-Path $profileRoot '.kimi-code' } }
        'Antigravity' { $homeRoot = if ($env:ANTIGRAVITY_HOME) { $env:ANTIGRAVITY_HOME } elseif ($env:ANTIGRAVITY_CONFIG_DIR) { $env:ANTIGRAVITY_CONFIG_DIR } else { Join-Path $profileRoot '.gemini\config' } }
        'Hermes' {
            $homeRoot = if ($env:HERMES_HOME) { $env:HERMES_HOME } else { Join-Path $env:LOCALAPPDATA 'hermes' }
            $parent = Split-Path -Parent $homeRoot
            if ((Split-Path -Leaf $parent) -eq 'profiles') {
                $realRoot = Split-Path -Parent $parent
                if (Test-Path -LiteralPath (Join-Path $realRoot 'config.yaml') -PathType Leaf) { $homeRoot = $realRoot }
            }
        }
        default { throw "Unknown provider: $Provider" }
    }
    return (Join-Path $homeRoot 'skills')
}

# Refuse links before descending, so a source or target cannot escape into another owner's tree.
function Assert-ForgeSkillTree([string]$Path) {
    $pending = New-Object 'System.Collections.Generic.Stack[string]'
    $pending.Push($Path)
    while ($pending.Count) {
        $item = Get-Item -LiteralPath $pending.Pop() -Force -ErrorAction Stop
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Refusing reparse point: $($item.FullName)" }
        if ($item.PSIsContainer) { foreach ($child in @(Get-ChildItem -LiteralPath $item.FullName -Force)) { $pending.Push($child.FullName) } }
    }
}

# Keep the established bundle/Forge digest format so unchanged legacy copies can transfer safely.
function Get-ForgeSkillDigest([string]$Path) {
    $root = [IO.Path]::GetFullPath($Path).TrimEnd('\') + '\'
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $rows = @(Get-ChildItem -LiteralPath $Path -Recurse -File -Force | ForEach-Object {
            $stream = [IO.File]::OpenRead($_.FullName)
            try { $hash = [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '') } finally { $stream.Dispose() }
            $_.FullName.Substring($root.Length).Replace('\', '/') + '=' + $hash
        } | Sort-Object)
        return [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes(($rows -join "`n")))).Replace('-', '')
    } finally { $sha.Dispose() }
}

# Skills houseCARL ships itself. Forge carried copies of them until 6.15.0; they now come from the
# installed houseCARL release, so they always match the server that answers the tool calls.
$ForgeHouseCarlSkillNames = @('kid-authoring','mutagen-reference','open-animation-replacer','papyrus-reference',
    'skse-plugin-authoring','skypatcher-authoring','spid-authoring','texture-reference')
# Former pack names with no successor of the same name (oar-authoring is houseCARL's open-animation-replacer).
$ForgeRetiredSkillNames = @('oar-authoring')
# A former pack name the Starter Bundle uses for its own current skill. Only a copy in Forge's own ledger is Forge's to
# retire; any other folder of that name is somebody else's and is passed over without a word.
$ForgeReassignedSkillNames = @('ai-tooling-stack')
# The pack's own skills: a houseCARL folder of the same name never replaces one of these.
$ForgePackSkillsRoot = Join-Path (Split-Path -Parent $PSScriptRoot) 'integrations\skyrim-pack\skills'

# The skills folder of the installed houseCARL, or $null (not installed, or a flat layout without skills).
# With several installs the one with the newest server wins, the same choice Install-HouseCarl.ps1 makes.
# SKYRIM_FORGE_HOUSECARL_ROOT names one install and stops the search.
function Get-ForgeHouseCarlSkillsSource {
    $roots = if ($env:SKYRIM_FORGE_HOUSECARL_ROOT) { @($env:SKYRIM_FORGE_HOUSECARL_ROOT) } else {
        @($env:HOUSECARL_ROOT, [Environment]::GetEnvironmentVariable('HOUSECARL_ROOT','User'), $(if ($env:LOCALAPPDATA) { Join-Path $env:LOCALAPPDATA 'houseCARL' }))
    }
    $best = $null; $bestVersion = $null
    foreach ($root in @($roots | Where-Object { $_ } | Select-Object -Unique)) {
        $skills = Join-Path $root 'skills'
        if (-not (Test-Path -LiteralPath $skills -PathType Container)) { continue }
        if (-not @(Get-ChildItem -LiteralPath $skills -Directory | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'SKILL.md') -PathType Leaf }).Count) { continue }
        $version = [version]'0.0.0'
        $server = Join-Path $root 'server\housecarl-mcp.exe'
        if ((Test-Path -LiteralPath $server -PathType Leaf) -and ([Diagnostics.FileVersionInfo]::GetVersionInfo($server).FileVersion -match '(\d+\.\d+\.\d+)')) { $version = [version]$Matches[1] }
        if (-not $best -or $version -gt $bestVersion) { $best = [IO.Path]::GetFullPath($skills); $bestVersion = $version }
    }
    return $best
}

# SKILL.md digests of every copy Forge shipped of a skill it no longer ships (6.0.1-6.14.x).
$ForgeFormerSkillDigestsPath = Join-Path (Split-Path -Parent $PSScriptRoot) 'integrations\skyrim-pack\former-skill-digests.json'

# True when the folder's SKILL.md is byte-for-byte one Forge shipped under that name: the copy is
# Forge-installed even if files beside it were edited later.
function Test-ForgeFormerSkillCopy {
    param([string]$Name, [string]$Folder)
    $skill = Join-Path $Folder 'SKILL.md'
    if (-not (Test-Path -LiteralPath $ForgeFormerSkillDigestsPath -PathType Leaf) -or -not (Test-Path -LiteralPath $skill -PathType Leaf)) { return $false }
    $doc = [IO.File]::ReadAllText($ForgeFormerSkillDigestsPath) | ConvertFrom-Json
    if (-not $doc.skills.PSObject.Properties[$Name]) { return $false }
    # .NET, not Get-FileHash: that is a module script in Windows PowerShell 5.1 and is missing when
    # PSModulePath is cleared (CI and the release installer check run that way).
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $hash = [BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($skill))).Replace('-', '').ToLowerInvariant() } finally { $sha.Dispose() }
    return @($doc.skills.$Name) -contains $hash
}

# Every provider skills folder Forge has installed into, read from its own ledgers.
function Get-ForgeSkillLedgerTargets {
    $stateDir = Join-Path $env:LOCALAPPDATA 'Skyrim-Forge\managed-skills'
    if (-not (Test-Path -LiteralPath $stateDir -PathType Container)) { return @() }
    $targets = @()
    foreach ($file in @(Get-ChildItem -LiteralPath $stateDir -Filter '*.json' -File)) {
        try { $doc = [IO.File]::ReadAllText($file.FullName) | ConvertFrom-Json } catch { Write-Warning "Unreadable Forge skill ledger skipped: $($file.FullName)"; continue }
        if ($doc.schema -ne 1 -or -not $doc.provider -or -not $doc.skills_dir) { continue }
        if (Test-Path -LiteralPath ([string]$doc.skills_dir) -PathType Container) { $targets += [pscustomobject]@{ Provider=[string]$doc.provider; SkillsRoot=[string]$doc.skills_dir } }
    }
    return $targets
}

# houseCARL's own Claude install keeps its skills in <skills>\housecarl\skills, which Claude lists as
# housecarl:<name>. A top-level copy of the same skill gives the model a second name for it, so those
# names are not copied for Claude and unedited Forge-owned top-level copies are retired.
function Get-ForgeHouseCarlPluginSkillNames {
    param([string]$Provider, [string]$SkillsRoot)
    if ($Provider -ne 'Claude') { return @() }
    $root = if ($SkillsRoot) { $SkillsRoot } else { Get-ForgeProviderSkillsRoot $Provider }
    $nested = Join-Path $root 'housecarl\skills'
    if (-not (Test-Path -LiteralPath $nested -PathType Container)) { return @() }
    return @(Get-ChildItem -LiteralPath $nested -Directory | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'SKILL.md') -PathType Leaf } | ForEach-Object { $_.Name })
}

# Install houseCARL's own skills into one provider folder, or retire Forge's former copies when
# houseCARL has none to give. Returns the source used, or $null.
function Sync-ForgeHouseCarlSkills {
    param([string]$Provider, [string]$SkillsRoot, [switch]$Check, [switch]$ReplaceEdited, [string[]]$Exclude)
    $source = Get-ForgeHouseCarlSkillsSource
    if (-not $source) { Write-Host "${Provider}: houseCARL skills not installed (run Install-HouseCarl.ps1); Forge skills cover the same work without them."; return $null }
    $own = if (Test-Path -LiteralPath $ForgePackSkillsRoot -PathType Container) { @(Get-ChildItem -LiteralPath $ForgePackSkillsRoot -Directory | ForEach-Object { $_.Name }) } else { @() }
    $names = @(Get-ChildItem -LiteralPath $source -Directory | Where-Object { ($own -notcontains $_.Name) -and ($Exclude -notcontains $_.Name) -and (Test-Path -LiteralPath (Join-Path $_.FullName 'SKILL.md') -PathType Leaf) } | ForEach-Object { $_.Name })
    if ($Exclude) { Write-Host "${Provider}: houseCARL's own plugin provides $(@($Exclude).Count) skill(s) as housecarl:<name>; no top-level copies." }
    if (-not $names.Count) { return $null }
    Sync-ForgeProviderSkills -Provider $Provider -Source $source -Skills $names -SkillsRoot $SkillsRoot -Check:$Check -Label 'houseCARL' -ReplaceEdited:$ReplaceEdited
    return $source
}

# After a committed sync, keep only the newest backup-<skill>-<32 hex> per skill in this provider's
# skill-work folder: one rollback copy each, instead of one more per install forever. Only names this
# installer writes are touched, links are left alone, and a failed delete is a warning, never a
# failed install.
function Remove-ForgeOldSkillBackups {
    param([string]$Work)
    if (-not $Work -or -not (Test-Path -LiteralPath $Work -PathType Container)) { return }
    if ((Get-Item -LiteralPath $Work -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { return }
    $groups = @{}
    foreach ($dir in @(Get-ChildItem -LiteralPath $Work -Directory -Force -ErrorAction SilentlyContinue)) {
        if ($dir.Name -cnotmatch '^backup-([a-z0-9][a-z0-9-]*)-[0-9a-f]{32}$') { continue }
        if ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
        $name = $Matches[1]
        if (-not $groups.ContainsKey($name)) { $groups[$name] = New-Object 'System.Collections.Generic.List[object]' }
        $groups[$name].Add($dir)
    }
    foreach ($name in $groups.Keys) {
        foreach ($old in @($groups[$name] | Sort-Object LastWriteTimeUtc -Descending | Select-Object -Skip 1)) {
            try { Remove-Item -LiteralPath $old.FullName -Recurse -Force -ErrorAction Stop }
            catch { Write-Warning "Old skill backup left in place: $($old.FullName): $($_.Exception.Message)" }
        }
    }
}

function Sync-ForgeProviderSkills {
    param([string]$Provider, [string]$Source, [string]$Descriptor, [string[]]$Skills, [switch]$Check, [string]$SkillsRoot,
        [string[]]$Retire, [string]$Label='Skyrim', [switch]$ReplaceEdited,
        # Names another owner already provides on this provider (houseCARL's plugin on Claude lists
        # them as housecarl:<name>). A Forge-shipped top-level copy of one is retired even if edited,
        # into a retired-<name>-<guid> folder beside the skills root that no prune touches.
        [string[]]$Duplicate)
    $skillsRoot = if ($SkillsRoot) { [IO.Path]::GetFullPath($SkillsRoot) } else { [IO.Path]::GetFullPath((Get-ForgeProviderSkillsRoot $Provider)) }
    $stateRoot = Join-Path $env:LOCALAPPDATA 'Skyrim-Forge'
    $stateDir = Join-Path $stateRoot 'managed-skills'
    $logDir = Join-Path $stateRoot 'logs'
    # Often the first creator of %LOCALAPPDATA%\Skyrim-Forge; the guard keeps it out of an MSIX redirect.
    $null = Initialize-ForgeRealAppDataDir -Path $stateDir
    $null = Initialize-ForgeRealAppDataDir -Path $logDir
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $key = [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($skillsRoot.ToLowerInvariant()))).Replace('-', '').Substring(0, 16) } finally { $sha.Dispose() }
    $ledgerPath = Join-Path $stateDir ($Provider.ToLowerInvariant() + '-' + $key + '.json')
    $lock = [IO.File]::Open($ledgerPath + '.lock', [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
    $work = Join-Path (Split-Path -Parent $skillsRoot) '.skyrim-forge-skill-work'
    $changes = New-Object 'System.Collections.Generic.List[object]'
    $stages = New-Object 'System.Collections.Generic.List[string]'
    $owned = @{}; $preserved = @{}; $legacy = @{}
    $committed = $false
    $oldBytes = $null; $tempLedger = $ledgerPath + '.' + [guid]::NewGuid().ToString('N') + '.tmp'
    try {
        if (Test-Path -LiteralPath $ledgerPath -PathType Leaf) {
            if ((Get-Item -LiteralPath $ledgerPath -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Refusing linked ownership ledger.' }
            $oldBytes = [IO.File]::ReadAllBytes($ledgerPath)
            $previous = [Text.Encoding]::UTF8.GetString($oldBytes) | ConvertFrom-Json
            if ($previous.schema -ne 1 -or $previous.skills_dir -ne $skillsRoot) { throw "Invalid Forge ownership ledger: $ledgerPath" }
            foreach ($entry in @($previous.skills)) { if ($entry.name -notmatch '^[a-z0-9][a-z0-9-]*$' -or $entry.digest -notmatch '^[A-Fa-f0-9]{64}$') { throw 'Invalid owned skill digest.' }; $owned[[string]$entry.name] = [string]$entry.digest }
            foreach ($entry in @($previous.preserved)) { $preserved[[string]$entry.name] = [string]$entry.digest }
        }
        # Legacy UABS proof is read-only. Forge never rewrites another product's ledger.
        foreach ($folder in @('managed-skills', 'external-skills')) {
            $path = Join-Path $env:LOCALAPPDATA ('Ultimate-AI-Starter-Bundle\' + $folder + '\' + $Provider.ToLowerInvariant() + '.json')
            if (Test-Path -LiteralPath $path -PathType Leaf) {
                $doc = [IO.File]::ReadAllText($path) | ConvertFrom-Json
                if ($doc.PSObject.Properties['path'] -and $doc.path -and [IO.Path]::GetFullPath([string]$doc.path) -ne $skillsRoot) { continue }
                foreach ($entry in @($doc.skills)) { $legacy[[string]$entry.name] = [string]$entry.digest }
            }
        }
        $dirs = @(Get-ChildItem -LiteralPath $Source -Directory | Where-Object { -not $Skills -or $Skills -contains $_.Name })
        if (-not $dirs.Count -or ($Skills -and @($Skills | Where-Object { $dirs.Name -notcontains $_ }).Count)) { throw "Requested $Label skill source is missing: $Source" }
        if (Test-Path -LiteralPath $skillsRoot) {
            if ((Get-Item -LiteralPath $skillsRoot -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Refusing skills root reparse point: $skillsRoot" }
        } elseif ($Check) { throw "Provider skills root missing: $skillsRoot" }
        else { $null = Initialize-ForgeRealAppDataDir -Path $skillsRoot }
        New-Item -ItemType Directory -Force -Path $work | Out-Null
        $updated = 0; $kept = 0
        foreach ($dir in $dirs) {
            Assert-ForgeSkillTree $dir.FullName
            if (-not (Test-Path -LiteralPath (Join-Path $dir.FullName 'SKILL.md') -PathType Leaf)) { throw "Skill source has no SKILL.md: $($dir.Name)" }
            $target = Join-Path $skillsRoot $dir.Name
            $current = $null
            if (Test-Path -LiteralPath $target) { Assert-ForgeSkillTree $target; $current = Get-ForgeSkillDigest $target }
            if ($Check) {
                if (-not $current -or ($current -cne $owned[$dir.Name] -and $current -cne $preserved[$dir.Name])) { throw "Skill missing or changed since install: $target" }
                if ($preserved.ContainsKey($dir.Name)) { Write-Warning "Personal skill preserved; source equality not claimed: $target" }
                continue
            }
            $stage = Join-Path $work ('stage-' + $dir.Name + '-' + [guid]::NewGuid().ToString('N'))
            $stages.Add($stage)
            Copy-Item -LiteralPath $dir.FullName -Destination $stage -Recurse
            if ((Get-ForgeSkillDigest $stage) -cne (Get-ForgeSkillDigest $dir.FullName)) { throw "Staged skill verification failed: $($dir.Name)" }
            if ($dir.Name -eq 'skyrim-forge' -and (Test-Path -LiteralPath $Descriptor -PathType Leaf)) { Copy-Item -LiteralPath $Descriptor -Destination (Join-Path $stage 'INSTALLATION.json') -Force }
            $wanted = Get-ForgeSkillDigest $stage
            if ($current -ceq $wanted) { $owned[$dir.Name] = $wanted; [void]$preserved.Remove($dir.Name); continue }
            $proof = if ($owned.ContainsKey($dir.Name)) { $owned[$dir.Name] } else { $legacy[$dir.Name] }
            if ($current -and $current -cne $proof -and -not $ReplaceEdited) {
                $preserved[$dir.Name] = $current; $kept++
                Write-Warning "Personal or unowned skill preserved (it may be out of date; -ReplaceEdited replaces it and keeps a backup): $target"
                continue
            }
            $backup = Join-Path $work ('backup-' + $dir.Name + '-' + [guid]::NewGuid().ToString('N'))
            $change = [pscustomobject]@{ Target=$target; Backup=$backup; HadOriginal=[bool]$current; Swapped=$false }
            if ($current) { Move-Item -LiteralPath $target -Destination $backup }
            $changes.Add($change)
            Move-Item -LiteralPath $stage -Destination $target
            $change.Swapped = $true
            if ((Get-ForgeSkillDigest $target) -cne $wanted) { throw "Installed skill verification failed: $target" }
            $owned[$dir.Name] = $wanted; [void]$preserved.Remove($dir.Name); $updated++
        }
        # Retire a name Forge no longer ships only with this owner's previous digest proof.
        $retiring = @($Retire | Where-Object { $_ -and $dirs.Name -notcontains $_ })
        if ($dirs.Name -contains 'skyrim-tooling-stack') { $retiring += $ForgeReassignedSkillNames }
        foreach ($oldName in $retiring) {
            $oldTarget = Join-Path $skillsRoot $oldName
            if ($ForgeReassignedSkillNames -contains $oldName -and -not $owned.ContainsKey($oldName)) {
                if (-not $Check) { [void]$preserved.Remove($oldName) }
                continue
            }
            if (Test-Path -LiteralPath $oldTarget) {
                # A link the user put at a retired name is theirs: leave it, do not stop the install.
                if ((Get-Item -LiteralPath $oldTarget -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
                    if (-not $Check) { [void]$owned.Remove($oldName) }
                    Write-Warning "Linked skill folder left in place: $oldTarget"; continue
                }
                Assert-ForgeSkillTree $oldTarget
                $oldDigest = Get-ForgeSkillDigest $oldTarget
                if ($owned.ContainsKey($oldName) -and $oldDigest -ceq $owned[$oldName]) {
                    if ($Check) { throw "Legacy Forge skill needs migration: $oldTarget" }
                    $backup = Join-Path $work ('backup-' + $oldName + '-' + [guid]::NewGuid().ToString('N'))
                    $change = [pscustomobject]@{ Target=$oldTarget; Backup=$backup; HadOriginal=$true; Swapped=$false }
                    Move-Item -LiteralPath $oldTarget -Destination $backup
                    $changes.Add($change)
                    [void]$owned.Remove($oldName); [void]$preserved.Remove($oldName)
                    Write-Host "Retired Forge skill $oldName moved to $backup."
                } elseif ($Duplicate -contains $oldName -and (Test-ForgeFormerSkillCopy -Name $oldName -Folder $oldTarget)) {
                    if ($Check) { throw "Forge-installed duplicate of housecarl:${oldName} needs retirement: $oldTarget" }
                    $retired = Join-Path $work ('retired-' + $oldName + '-' + [guid]::NewGuid().ToString('N'))
                    $change = [pscustomobject]@{ Target=$oldTarget; Backup=$retired; HadOriginal=$true; Swapped=$false }
                    Move-Item -LiteralPath $oldTarget -Destination $retired
                    $changes.Add($change)
                    [void]$owned.Remove($oldName); [void]$preserved.Remove($oldName)
                    Write-Host "Retired duplicate $oldName (an older Forge copy; houseCARL's plugin provides housecarl:$oldName). Its files, edits included, are kept at $retired."
                } elseif (-not $Check) {
                    [void]$owned.Remove($oldName)
                    $preserved[$oldName] = $oldDigest
                    Write-Warning "Edited or unowned legacy skill preserved: $oldTarget"
                }
            } elseif (-not $Check) { [void]$owned.Remove($oldName); [void]$preserved.Remove($oldName) }
        }
        if (-not $Check) {
            $ledger = [ordered]@{ schema=1; owner='SkyrimForge'; provider=$Provider; skills_dir=$skillsRoot;
                skills=@($owned.Keys | Sort-Object | ForEach-Object { @{ name=$_; digest=$owned[$_] } });
                preserved=@($preserved.Keys | Sort-Object | ForEach-Object { @{ name=$_; digest=$preserved[$_] } }) }
            [IO.File]::WriteAllText($tempLedger, (($ledger | ConvertTo-Json -Depth 6) + "`n"), (New-Object Text.UTF8Encoding $false))
            if ($oldBytes) {
                # Replace can lose a transient race with a scanner holding the ledger.
                $replaced = $false
                for ($attempt = 0; $attempt -lt 5 -and -not $replaced; $attempt++) {
                    try { [IO.File]::Replace($tempLedger, $ledgerPath, [NullString]::Value); $replaced = $true }
                    catch { if ($attempt -eq 4) { throw }; Start-Sleep -Milliseconds 100 }
                }
            } else { [IO.File]::Move($tempLedger, $ledgerPath) }
        }
        $committed = $true
        if (-not $Check) { Remove-ForgeOldSkillBackups -Work $work }
        if ($env:SKYRIM_FORGE_DEBUG -eq '1') { Add-Content -LiteralPath (Join-Path $logDir 'skill-install.log') -Value ("$(Get-Date -Format o) provider=$Provider root=$skillsRoot check=$Check updated=$updated preserved=$kept") }
        Write-Host ("${Provider}: $Label skills checked={0} updated={1} personal-preserved={2}; ledger={3}" -f $dirs.Count,$updated,$kept,$ledgerPath)
    } catch {
        $cause = $_.Exception.Message
        for ($i=$changes.Count-1; -not $committed -and $i -ge 0; $i--) {
            $change = $changes[$i]
            try {
                if ($change.Swapped -and (Test-Path -LiteralPath $change.Target)) { Remove-Item -LiteralPath $change.Target -Recurse -Force }
                if ($change.HadOriginal -and (Test-Path -LiteralPath $change.Backup)) { Move-Item -LiteralPath $change.Backup -Destination $change.Target }
            } catch { $cause += "; rollback failed; recover backup $($change.Backup): $($_.Exception.Message)" }
        }
        Add-Content -LiteralPath (Join-Path $logDir 'skill-install.log') -Value ("$(Get-Date -Format o) failure=$cause")
        throw $cause
    } finally {
        # Backups stay outside the indexed root, including when rollback itself fails.
        foreach ($stage in $stages) { if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force } }
        if (Test-Path -LiteralPath $tempLedger) { Remove-Item -LiteralPath $tempLedger -Force }
        $lock.Dispose()
    }
}
