#requires -Version 5.1
# Run against the generated, standalone checker. Never target an installed copy of the game.
param(
    [Alias('Script','ScriptPath')]
    [string]$Checker = (Join-Path $PSScriptRoot '../../../build/campaign-check-563/Check-RD0563.ps1')
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$Checker = (Get-Item -LiteralPath $Checker -ErrorAction Stop).FullName
$powershell = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$build = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../../build'))
$fixture = Join-Path $build ('campaign-check-regression-' + [guid]::NewGuid().ToString('N'))
if (Test-Path -LiteralPath $fixture) { throw 'Fixture directory already exists' }
[void][IO.Directory]::CreateDirectory($fixture)
Write-Host "Synthetic fixtures and reports retained under $fixture"

function Get-FixtureState([string]$Root) {
    if (![IO.Directory]::Exists($Root)) { return 'absent' }
    $entries = foreach ($item in (Get-ChildItem -LiteralPath $Root -Recurse -Force | Sort-Object FullName)) {
        $item.FullName
        if (!$item.PSIsContainer) {
            $item.LastWriteTimeUtc.Ticks
            (Get-FileHash -Algorithm SHA256 -LiteralPath $item.FullName).Hash
        }
    }
    return ('present|' + ($entries -join '|'))
}

function Test-CampaignCheck([string]$Case, [string[]]$Expected, [string[]]$Forbidden = @()) {
    $dir = Join-Path $fixture $Case
    $common = Join-Path $dir 'steamapps/common'
    $game = Join-Path $common 'PrivateRootCanary Red Dragon'
    $out = Join-Path $dir 'report'
    [void][IO.Directory]::CreateDirectory($out)
    if ($Case -ne 'missing-root') {
        [void][IO.Directory]::CreateDirectory($game)
    }
    if ($Case -notin @('missing-root','wrong-root')) {
        [IO.File]::WriteAllText((Join-Path $game 'WarGame3.exe'), 'not a game executable')
    }
    if ($Case -eq 'no-mod') {
        $acf = Join-Path $dir 'steamapps/appmanifest_251060.acf'
        [IO.File]::WriteAllLines($acf, [string[]]@(
            '"appid" "251060"'
            '"buildid" "123456"'
            '"LastOwner" "79876543210987654"'
            '"installdir" "PrivateSteamCanary"'
            '"language" "schinese"'
        ))
    } elseif ($Case -notin @('missing-root','wrong-root')) {
        $mods = Join-Path $game 'mods'
        $campaign = Join-Path $mods 'unfinished_business'
        [void][IO.Directory]::CreateDirectory((Join-Path $campaign '131547'))
        [IO.File]::WriteAllText((Join-Path $game 'version.dll'), 'not a proxy')
        [IO.File]::WriteAllText((Join-Path $campaign 'ub_camera.wrgp.dll'), 'not a plugin')
        [IO.File]::WriteAllText((Join-Path $campaign '131547/NDF_Win.dat'), 'truncated pack')
        $order = @('ztz85iia_model_probe','unfinished_business')
        if ($Case -eq 'reversed') { [array]::Reverse($order) }
        # With CRLF and no BOM these two files match the published RD0563 hashes.
        [IO.File]::WriteAllLines((Join-Path $mods 'load_order.txt'), [string[]]$order)
        [IO.File]::WriteAllLines((Join-Path $mods 'patcher_version.txt'), [string[]]@('1ca4400-6f9dca58'))
        if ($Case -in @('loaded','stale','plugin-failed')) {
            $log = Join-Path $mods 'patcher.log'
            $path = 'C:\Users\PrivateNameCanary\Steam\mods\unfinished_business'
            $lines = @(
                'PLUGIN PrivateLineCanary account=PrivateAccountCanary password=PrivatePasswordCanary'
                "MISS $path\PrivatePathCanary.dat"
                'TIER-OWNER unfinished_business'
                "TIER-ADD $path\131547 -> unfinished_business over 131544 -> 131545"
            )
            if ($Case -eq 'loaded') {
                $lines += @(
                    "WRGPLUGIN $path\ub_camera.wrgp.dll -> result=0 name=Unfinished business camera version=1.4"
                    'LOADED mods -> ver=1ca4400-6f9dca58 mods=2 CFW=24 CFA=10 Close=39 patches=0'
                    "REDIRECT Data\WarGame\PC\131544\131545\NDF_Win.dat -> $path\131547\NDF_Win.dat"
                    'PLUGIN UB camera selected'
                )
            } else {
                $lines += "WRGPLUGIN-LOAD-FAIL $path\ub_camera.wrgp.dll -> LoadLibrary failed PrivateErrorCanary"
            }
            [IO.File]::WriteAllLines($log, [string[]]$lines, [Text.UTF8Encoding]::new($true))
            if ($Case -eq 'stale') { [IO.File]::SetLastWriteTimeUtc($log, [DateTime]::UtcNow.AddDays(-45)) }
        }
    }
    $steam = Join-Path $dir 'steamapps'
    $before = Get-FixtureState $steam
    & $powershell -NoProfile -ExecutionPolicy Bypass -File $Checker -Game $game -OutDir $out -NonInteractive | Out-Null
    $exitCode = $LASTEXITCODE
    if ((Get-FixtureState $steam) -cne $before) { throw "$Case changed the game directory or manifest" }
    $reports = @(Get-ChildItem -LiteralPath $out -Force)
    if ($Case -in @('missing-root','wrong-root')) {
        if ($exitCode -ne 2 -or $reports.Count) { throw "$Case expected exit 2 and no report" }
        Write-Host "PASS $Case"
        return
    }
    if ($exitCode -ne 0) { throw "$Case checker returned $exitCode" }
    if ($reports.Count -ne 1 -or $reports[0].PSIsContainer -or $reports[0].Name -notlike 'RD0563-*.txt') {
        throw "$Case expected exactly one RD0563 text report"
    }
    $text = [IO.File]::ReadAllText($reports[0].FullName)
    if ([string]::IsNullOrWhiteSpace($text)) { throw "$Case empty report" }
    if (($text + $reports[0].Name) -match 'Private\w*Canary|79876543210987654') { throw "$Case leaked synthetic private data" }
    foreach ($token in $Expected) {
        if ($text -cnotmatch ('(?<![\w-])(?:' + $token + ')(?![\w-])')) { throw "$Case missing $token" }
    }
    foreach ($token in $Forbidden) {
        if ($text -cmatch $token) { throw "$Case unexpected $token" }
    }
    Write-Host "PASS $Case"
}

Test-CampaignCheck 'missing-root' @()
Test-CampaignCheck 'wrong-root' @()
Test-CampaignCheck 'no-mod' @('MOD_MISSING=38','FILE_MISMATCH=1','SHA256 mod=0/38','ORDER=BAD','LOG=MISSING',
    'STEAM_BUILD=123456','STEAM_LANGUAGE=schinese')
# Five out of 38 Mod files are present. A missing file and a present-but-invalid file must be distinguished.
$counts = @('MOD_MISSING=33','FILE_MISMATCH=4','SHA256 mod=2/38')
Test-CampaignCheck 'missing-log' ($counts + @('ORDER=OK','LOG=MISSING')) @('ORDER=BAD','LOG=FOUND')
Test-CampaignCheck 'reversed' @('MOD_MISSING=33','FILE_MISMATCH=5','SHA256 mod=1/38','ORDER=BAD','LOG=MISSING') @('ORDER=OK')
Test-CampaignCheck 'loaded' ($counts + @('ORDER=OK','LOG=FOUND','OWNER=True','TIER=True','LOADER=True',
    'PLUGIN_ub_camera=True','UB_NDF=True','ENTERED_UB=True')) @('LOG=STALE','FAILURE=')
Test-CampaignCheck 'plugin-failed' ($counts + @('LOG=FOUND','FAILURE=WRGPLUGIN-LOAD-FAIL')) @('LOG=STALE')
Test-CampaignCheck 'stale' ($counts + @('LOG=STALE')) @('LOG=FOUND')
