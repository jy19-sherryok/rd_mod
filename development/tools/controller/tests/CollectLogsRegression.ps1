param([string]$Fixture = '')
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression
if (!$Fixture) { $Fixture = Join-Path $PSScriptRoot ('../../../build/collector-test-' + [guid]::NewGuid().ToString('N')) }
$Fixture = [IO.Path]::GetFullPath($Fixture)
if (Test-Path -LiteralPath $Fixture) { throw 'Use a new fixture directory' }
$package = Join-Path $Fixture 'package'
$game = Join-Path $Fixture 'game'
$tempRoot = Join-Path $Fixture 'temp'
foreach ($dir in @($package,(Join-Path $package 'release'),$game,$tempRoot)) { [void][IO.Directory]::CreateDirectory($dir) }
$script = Join-Path $package 'Collect-Logs.ps1'
Copy-Item -LiteralPath (Join-Path $PSScriptRoot '../Collect-Logs.ps1') -Destination $script
[IO.File]::WriteAllText((Join-Path $game 'WarGame3.exe'),'not an executable')
$hash = '110a2dfc6452c9ca98122f9eb2ff9db94b51b127f537432baf82f2744fbb90d6'
[IO.File]::WriteAllText((Join-Path $package 'release/manifest.xml'),'<release />')
[IO.File]::WriteAllText((Join-Path $package 'release/bundle.xml'),('<modelBundle version="test" runtimeVersion="test" executable="' + $hash + '" />'))
[IO.File]::WriteAllText((Join-Path $game 'wargame3_test_crash_1.mdmp'),'game dump')
[IO.File]::WriteAllText((Join-Path $tempRoot '131544_Wargame Final_123.dmp'),'temp dump')
[IO.File]::WriteAllText((Join-Path $tempRoot 'other.dmp'),'unrelated')
$old = Join-Path $tempRoot '131545_Wargame Final_old.dmp'
[IO.File]::WriteAllText($old,'old dump');(Get-Item -LiteralPath $old).LastWriteTime=(Get-Date).AddDays(-2)
$beforeTemp=$env:TEMP;$beforeTmp=$env:TMP
try {
    $env:TEMP=$tempRoot;$env:TMP=$tempRoot
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script -Game $game -StateBase (Join-Path $Fixture 'state')
    if ($LASTEXITCODE -ne 0) { throw 'Collector failed' }
} finally { $env:TEMP=$beforeTemp;$env:TMP=$beforeTmp }
$output = @(Get-ChildItem -LiteralPath $package -Filter 'Multiplayer-Logs-*.zip')
if ($output.Count -ne 1) { throw 'Expected one diagnostic ZIP' }
$inputStream=[IO.File]::OpenRead($output[0].FullName)
$zip=[IO.Compression.ZipArchive]::new($inputStream,[IO.Compression.ZipArchiveMode]::Read)
try {
    $names=@($zip.Entries | ForEach-Object {$_.FullName})
    foreach ($name in @('crashes/game/wargame3_test_crash_1.mdmp','crashes/temp/131544_Wargame Final_123.dmp','resource-checks.json')) {
        if ($names -notcontains $name) { throw ('Missing ' + $name) }
    }
    if (@($names | Where-Object {$_ -like '*other.dmp' -or $_ -like '*Final_old.dmp'}).Count) { throw 'Collected unrelated/expired dump' }
    $reader=[IO.StreamReader]::new($zip.GetEntry('resource-checks.json').Open())
    try { $report=$reader.ReadToEnd() | ConvertFrom-Json } finally { $reader.Dispose() }
    if (@($report.errors).Count -or @($report.files | Where-Object {!$_.matchesMod}).Count) { throw 'Resource checks failed' }
} finally { $zip.Dispose();$inputStream.Dispose() }
Write-Host 'PASS: Windows PowerShell collector includes game/temp dumps and excludes unrelated/expired dumps'

[void][IO.Directory]::CreateDirectory((Join-Path $game 'mods'))
[IO.File]::WriteAllText((Join-Path $game 'mods/patcher.log'),'PLUGIN mp-state: tick=1 count=1')
[IO.File]::WriteAllText((Join-Path $package 'build-info.json'),'{"runtime_version":"test"}')
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script -Game $game -MultiplayerOnly
if ($LASTEXITCODE -ne 0) { throw 'Multiplayer collector failed' }
$next = @(Get-ChildItem -LiteralPath $package -Filter 'Multiplayer-Logs-*.zip' | Where-Object { $_.Name -ne $output[0].Name })
if ($next.Count -ne 1) { throw 'Expected one new multiplayer ZIP' }
$inputStream=[IO.File]::OpenRead($next[0].FullName)
$zip=[IO.Compression.ZipArchive]::new($inputStream,[IO.Compression.ZipArchiveMode]::Read)
try {
    $names=@($zip.Entries | ForEach-Object {$_.FullName})
    $expected=@('game/mods/patcher.log','resource-checks.json','Test-Notes.txt','build-info.json')
    if (Compare-Object $names $expected) { throw 'Unexpected multiplayer ZIP contents' }
    $reader=[IO.StreamReader]::new($zip.GetEntry('resource-checks.json').Open())
    try { $report=$reader.ReadToEnd() | ConvertFrom-Json } finally { $reader.Dispose() }
    if ($report.PSObject.Properties['game'] -or !$report.files[0].matchesMod) { throw 'Bad multiplayer report' }
} finally { $zip.Dispose();$inputStream.Dispose() }
Write-Host 'PASS: Multiplayer logs exclude dumps, game directory metadata and controller files'
