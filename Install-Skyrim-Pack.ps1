# Install or check the Forge-owned Skyrim pack while preserving personal and independently managed skills.
[CmdletBinding()]
param(
    [ValidateSet('All','Codex','Claude','Grok','Kimi','Hermes','Antigravity')][string]$Provider='All',
    [string[]]$Skills,
    [switch]$WithHouseCarl,
    [switch]$Check,
    # Replace a skill of a name Forge ships even when its copy was edited or came from elsewhere (a backup is kept).
    [switch]$ReplaceEdited
)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'scripts\Provider-Skills.ps1')
$source=Join-Path $PSScriptRoot 'integrations\skyrim-pack\skills'
$descriptor=Join-Path $PSScriptRoot 'INSTALLATION.json'
$selected=if($Provider -eq 'All') { @('Codex','Claude','Grok','Kimi','Hermes','Antigravity') } else { @($Provider) }
# houseCARL goes first: its release carries the skills for its own tools, installed below.
if($WithHouseCarl -and -not $Check) {
    & (Join-Path $PSScriptRoot 'Install-HouseCarl.ps1')
}
# A single-skill install (Install-Forge-Skill.ps1) leaves every other skill alone.
$whole=-not $Skills
$houseCarlSkills=if($whole) { Get-ForgeHouseCarlSkillsSource } else { $null }
# Copies Forge shipped before 6.15.0 are retired where houseCARL has no current one to replace them.
$retire=if($whole) { @($ForgeRetiredSkillNames) + @($ForgeHouseCarlSkillNames | Where-Object { -not $houseCarlSkills -or -not (Test-Path -LiteralPath (Join-Path $houseCarlSkills "$_\SKILL.md") -PathType Leaf) }) } else { @() }
foreach($name in $selected) {
    $roots=@('')
    if ($name -eq 'Hermes') {
        $homeRoot = Split-Path -Parent (Get-ForgeProviderSkillsRoot 'Hermes')
        $profileSkills = Join-Path $homeRoot 'profiles\skyrim\skills'
        if (Test-Path -LiteralPath $profileSkills -PathType Container) { $roots+=$profileSkills }
    }
    foreach($skillsRoot in $roots) {
        # Claude already lists houseCARL's plugin skills as housecarl:<name>; never add a second copy.
        $plugin=if($whole) { @(Get-ForgeHouseCarlPluginSkillNames -Provider $name -SkillsRoot $skillsRoot) } else { @() }
        Sync-ForgeProviderSkills -Provider $name -Source $source -Descriptor $descriptor -Skills $Skills -SkillsRoot $skillsRoot -Retire (@($retire) + $plugin) -Duplicate $plugin -Check:$Check -ReplaceEdited:$ReplaceEdited
        if ($whole) { $null = Sync-ForgeHouseCarlSkills -Provider $name -SkillsRoot $skillsRoot -Check:$Check -ReplaceEdited:$ReplaceEdited -Exclude $plugin }
    }
}
