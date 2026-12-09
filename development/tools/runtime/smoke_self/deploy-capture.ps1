param(
    [ValidateSet('Install', 'Remove')][string]$Action = 'Install',
    [string]$GameDirectory = 'D:\SteamLibrary\steamapps\common\Wargame Red Dragon',
    [switch]$Proof,
    [switch]$UnitProof,
    [switch]$Ability
)
$ErrorActionPreference = 'Stop'
if (Get-Process -Name WarGame3 -ErrorAction SilentlyContinue) {
    throw 'Exit WarGame3 before changing runtime plugins.'
}
$project = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..\..')).Path
$game = (Resolve-Path -LiteralPath $GameDirectory).Path
$exe = Join-Path $game 'WarGame3.exe'
$expectedExe = '5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d'
if ((Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expectedExe) {
    throw 'Unsupported game executable; no changes made.'
}
if (([int][bool]$Proof + [int][bool]$UnitProof + [int][bool]$Ability) -gt 1) { throw 'Choose one build.' }
$build = if ($Ability) { 'ability' } elseif ($UnitProof) { 'capture-unit-proof' } elseif ($Proof) { 'capture-proof' } else { 'capture' }
$source = Join-Path $project "development\build\smoke-self\$build\smoke_capture.wrgp.dll"
$target = Join-Path $game 'mods\ztz85iia_model_probe\smoke_capture.wrgp.dll'
$logs = Join-Path $project 'development\logs\smoke-self-capture'
New-Item -Path $logs -ItemType Directory -Force | Out-Null
$stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')
$stateFile = Join-Path $logs 'installed.json'
if ($Action -eq 'Install') {
    if (Test-Path -LiteralPath $target) { throw 'Capture DLL already exists; remove it first.' }
    if (Test-Path -LiteralPath $stateFile) { throw 'Previous installation state still exists.' }
    $hash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
    $capture = Join-Path $game 'smoke-self-capture.bin'
    if (Test-Path -LiteralPath $capture) {
        Copy-Item -LiteralPath $capture -Destination (Join-Path $logs "$stamp.capture.bin")
        throw 'Existing capture archived. Move the original capture away before installing.'
    }
    $state = [ordered]@{utc=$stamp; target=$target; sha256=$hash; previous='absent'; action='Install'; gameExeSha256=$expectedExe; proof=[bool]$Proof; unitProof=[bool]$UnitProof; ability=[bool]$Ability}
    # Write recovery information BEFORE modifying the game directory.
    $state | ConvertTo-Json | Set-Content -LiteralPath $stateFile -Encoding utf8
    Copy-Item -LiteralPath $source -Destination $target
    if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ne $hash) { throw 'Installed DLL hash mismatch.' }
    $state | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $logs "$stamp.install.json") -Encoding utf8
    if ($Ability) {
        Write-Host 'Installed the offline Smoke Self development integration.'
    } elseif ($Proof -or $UnitProof) {
        Write-Host 'Installed the offline development proof. It may create one additional smoke entity.'
    } else {
        Write-Host 'Installed the observational development capture.'
    }
} else {
    $state = Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json
    if ($state.target -ne $target) { throw 'Installation path differs; no changes made.' }
    if (Test-Path -LiteralPath $target) {
        if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ne $state.sha256) {
            throw 'DLL was changed externally; refusing to remove it.'
        }
        # Preserve installed bytes rather than delete them.
        Move-Item -LiteralPath $target -Destination (Join-Path $logs "$stamp.disabled.dll")
    }
    $capture = Join-Path $game 'smoke-self-capture.bin'
    if (Test-Path -LiteralPath $capture) {
        Move-Item -LiteralPath $capture -Destination (Join-Path $logs "$stamp.capture.bin")
    }
    Move-Item -LiteralPath $stateFile -Destination (Join-Path $logs "$stamp.removed.json")
    Write-Host 'Development capture removed; original absence restored.'
}
