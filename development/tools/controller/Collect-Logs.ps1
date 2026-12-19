param([string]$Game = '', [string]$StateBase = '', [switch]$MultiplayerOnly)
$ErrorActionPreference = 'Stop'
# Runs with stock Windows PowerShell 5.1. Only reads game/state files and writes
# one diagnostic ZIP beside this script; no installation or game launch.
Add-Type -AssemblyName System.IO.Compression
$packageRoot = $PSScriptRoot
if (!$StateBase) { $StateBase = Join-Path $packageRoot 'controller-data/installs' }
$profiles = @()
if (Test-Path -LiteralPath $StateBase) {
    $profiles = @(Get-ChildItem -LiteralPath $StateBase -Filter model-loader.xml -Recurse -File | Sort-Object LastWriteTime -Descending)
}
if (!$Game) {
    $saved = Join-Path $packageRoot 'controller-data/game.txt'
    if (Test-Path -LiteralPath $saved) { $Game = [IO.File]::ReadAllText($saved).Trim() }
    elseif ($profiles.Count) {
        $reader = [IO.StreamReader]::new($profiles[0].FullName, [Text.Encoding]::UTF8, $true)
        try { $xml = [xml]$reader.ReadToEnd(); $Game = $xml.modelLoader.game } finally { $reader.Dispose() }
    }
}
if (!$Game -or !(Test-Path -LiteralPath (Join-Path $Game 'WarGame3.exe'))) {
    throw 'Please enable the Mod with the controller first, then collect logs.'
}
$Game = [IO.Path]::GetFullPath($Game).TrimEnd('\','/')
if ($MultiplayerOnly -and !(Test-Path -LiteralPath (Join-Path $Game 'mods/patcher.log') -PathType Leaf)) {
    throw 'Missing mods/patcher.log. Check the game folder and Mod installation.'
}
$output = Join-Path $packageRoot ('Multiplayer-Logs-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0,6) + '.zip')
$stream = [IO.File]::Open($output, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
$zip = [IO.Compression.ZipArchive]::new($stream, [IO.Compression.ZipArchiveMode]::Create, $false)
$errors = [Collections.Generic.List[string]]::new()
function Add-LogFile([string]$source, [string]$entryName) {
    if (!(Test-Path -LiteralPath $source -PathType Leaf)) { return }
    try {
        $inputStream = [IO.File]::Open($source, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::ReadWrite)
        try {
            $entry = $zip.CreateEntry($entryName)
            $entryStream = $entry.Open()
            try { $inputStream.CopyTo($entryStream) } finally { $entryStream.Dispose() }
        } finally { $inputStream.Dispose() }
    } catch {
        if ($MultiplayerOnly) { throw }
        $errors.Add($source + ': ' + $_.Exception.Message)
    }
}
function Add-Text([string]$entryName, [string]$content) {
    $entry = $zip.CreateEntry($entryName)
    $writer = [IO.StreamWriter]::new($entry.Open(), [Text.UTF8Encoding]::new($false))
    try { $writer.Write($content) } finally { $writer.Dispose() }
}
function Get-ResourceDigest([string]$File) {
    # A launcher can pass a newer PSModulePath to Windows PowerShell 5.1.
    # Use the framework directly so hashing never relies on module loading.
    $source = [IO.File]::Open($File, 'Open', 'Read', 'ReadWrite')
    try {
        $sha = [Security.Cryptography.SHA256]::Create()
        try { return [BitConverter]::ToString($sha.ComputeHash($source)).Replace('-', '').ToLowerInvariant() }
        finally { $sha.Dispose() }
    } finally { $source.Dispose() }
}
try {
    foreach ($name in @('patcher.log','load_order.txt','patcher_version.txt')) {
        Add-LogFile (Join-Path $Game ('mods/' + $name)) ('game/mods/' + $name)
    }
    if (!$MultiplayerOnly) {
        # Retail also writes 131544_Wargame Final_*.dmp into the user's temporary
        # directory. Absence from the game root must not hide those crash reports.
        $crashLocations = @(
            @{Root=$Game; Filter='wargame3_*_crash_*.mdmp'; Origin='game'},
            @{Root=[IO.Path]::GetTempPath(); Filter='*_Wargame Final_*.dmp'; Origin='temp'}
        )
        $candidates = @(foreach ($location in $crashLocations) {
            try {
                Get-ChildItem -LiteralPath $location.Root -Filter $location.Filter -File |
                    Where-Object { $_.LastWriteTime -gt (Get-Date).AddDays(-1) } |
                    ForEach-Object { [pscustomobject]@{File=$_; Origin=$location.Origin} }
            } catch { $errors.Add('Crash search ' + $location.Origin + ': ' + $_.Exception.Message) }
        })
        $dumps = @($candidates | Sort-Object {$_.File.LastWriteTime} -Descending | Select-Object -First 5)
        foreach ($dump in $dumps) { Add-LogFile $dump.File.FullName ('crashes/' + $dump.Origin + '/' + $dump.File.Name) }
        foreach ($profile in $profiles) {
            $reader = [IO.StreamReader]::new($profile.FullName, [Text.Encoding]::UTF8, $true)
            try { $xml = [xml]$reader.ReadToEnd() } finally { $reader.Dispose() }
            if (![IO.Path]::GetFullPath([string]$xml.modelLoader.game).TrimEnd('\','/').Equals($Game,[StringComparison]::OrdinalIgnoreCase)) { continue }
            foreach ($name in @('model-loader.xml','history.xmls','pending.xml')) {
                Add-LogFile (Join-Path $profile.DirectoryName $name) ('controller/' + $profile.Directory.Name + '/' + $name)
            }
        }
        foreach ($name in @('manifest.xml','bundle.xml','changes.csv')) {
            Add-LogFile (Join-Path $packageRoot ('release/' + $name)) ('release/' + $name)
        }
        Add-LogFile (Join-Path $packageRoot 'files.sha256.json') 'package-files.sha256.json'
        Add-LogFile (Join-Path $packageRoot 'controller-data/startup-diagnostics.xml') 'controller/startup-diagnostics.xml'
    }
    Add-LogFile (Join-Path $packageRoot 'build-info.json') 'build-info.json'
    $checks = [Collections.Generic.List[object]]::new()
    $wanted = @{}
    $manifest = [xml]([IO.File]::ReadAllText((Join-Path $packageRoot 'release/manifest.xml')))
    foreach ($entry in $manifest.release.file) { $wanted[[string]$entry.path] = [string]$entry.modified }
    $bundle = [xml]([IO.File]::ReadAllText((Join-Path $packageRoot 'release/bundle.xml')))
    foreach ($entry in $bundle.modelBundle.file) { $wanted[[string]$entry.path] = [string]$entry.sha256 }
    $wanted['WarGame3.exe'] = [string]$bundle.modelBundle.executable
    foreach ($rel in @($wanted.Keys | Sort-Object)) {
        $path = Join-Path $Game $rel; $actual = 'missing'
        try { if (Test-Path -LiteralPath $path -PathType Leaf) { $actual = Get-ResourceDigest $path } }
        catch { $actual = 'unreadable'; $errors.Add($rel + ': unreadable') }
        $checks.Add([pscustomobject]@{path=$rel;expected=$wanted[$rel];actual=$actual;matchesMod=($actual -eq $wanted[$rel])})
    }
    $windows = Get-ItemProperty 'HKLM:/SOFTWARE/Microsoft/Windows NT/CurrentVersion'
    $report = [ordered]@{collectedUtc=[DateTime]::UtcNow.ToString('o');version=[string]$bundle.modelBundle.version;
        runtime=[string]$bundle.modelBundle.runtimeVersion;
        windowsBuild=([string]$windows.CurrentBuildNumber + '.' + [string]$windows.UBR);
        gameRunning=(@(Get-Process WarGame3 -ErrorAction SilentlyContinue).Count -gt 0);files=$checks;errors=$errors}
    if (!$MultiplayerOnly) { $report['game'] = $Game }
    Add-Text 'resource-checks.json' ($report | ConvertTo-Json -Depth 6)
    Add-Text 'Test-Notes.txt' "Please send this ZIP and the replay. Also report: host/player side, replay time, last action, which player failed first, and whether it was a crash/disconnect/desync.`r`npatcher.log is overwritten at every game startup. Collect immediately after the test, before restarting.`r`n"
} finally { $zip.Dispose(); $stream.Dispose() }
Write-Host ('Created: ' + $output)
if ($MultiplayerOnly) {
    $mismatches = @($checks | Where-Object { !$_.matchesMod })
    if ($mismatches.Count) { Write-Warning ('File mismatches: ' + $mismatches.Count + '. See resource-checks.json.') }
    else { Write-Host ('Installed files match ' + $report.runtime) }
}
