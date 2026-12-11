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
$hash = (Get-FileHash -LiteralPath (Join-Path $game 'WarGame3.exe') -Algorithm SHA256).Hash.ToLowerInvariant()
[IO.File]::WriteAllText((Join-Path $package 'release/manifest.xml'),'<release />')
[IO.File]::WriteAllText((Join-Path $package 'release/bundle.xml'),('<modelBundle version="test" executable="' + $hash + '" />'))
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
