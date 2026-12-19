param(
    [ValidateSet('install','restore','collect')][string]$Mode,
    [string]$Game = ''
)
$ErrorActionPreference = 'Stop'
$relative = 'mods\ztz85iia_model_probe\smoke_capture.wrgp.dll'
$old = '@BASE@'
$new = '@BUILD@'
$exe = '@GAME@'

function Get-FileDigest([string]$File) {
    $stream = [IO.File]::OpenRead($File)
    try {
        $sha = [Security.Cryptography.SHA256]::Create()
        try { return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','') }
        finally { $sha.Dispose() }
    } finally { $stream.Dispose() }
}
if (!$Game) {
    $roots = @('D:\SteamLibrary','D:\Steam','E:\SteamLibrary','E:\Steam')
    $steam = (Get-ItemProperty -LiteralPath 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    if ($steam) {
        $roots += $steam
        $libraries = Join-Path $steam 'steamapps\libraryfolders.vdf'
        if (Test-Path -LiteralPath $libraries) {
            foreach ($line in Get-Content -LiteralPath $libraries -Encoding UTF8) {
                if ($line -match '^\s*"path"\s*"([^"]+)"') { $roots += $Matches[1].Replace('\\','\') }
            }
        }
    }
    $folders = @(foreach ($dir in $roots) {
        if (![IO.Directory]::Exists($dir)) { continue }
        $folder = [IO.Path]::GetFullPath((Join-Path $dir 'steamapps\common\Wargame Red Dragon'))
        if (Test-Path -LiteralPath (Join-Path $folder $relative) -PathType Leaf) { $folder }
    })
    $folders = @($folders | Sort-Object -Unique)
    if ($folders.Count -eq 1) { $Game = $folders[0] }
    else { $Game = (Read-Host 'Paste your Wargame Red Dragon game folder').Trim().Trim('"') }
}
if (!$Game) { throw 'Missing game path.' }
$Game = (Get-Item -LiteralPath $Game).FullName
$live = Join-Path $Game $relative
Write-Host "Game folder    $Game"
$before = Get-FileDigest $live
if ($Mode -eq 'collect') {
    $log = Join-Path $Game 'mods\patcher.log'
    if (!(Test-Path -LiteralPath $log -PathType Leaf)) { throw 'No patcher.log found.' }
    if (!(Select-String -LiteralPath $log -Pattern 'mp: MP045 wire=1' -SimpleMatch -Quiet)) {
        Write-Warning 'MP045 tag missing. Check the log before starting the game again.'
    }
    Add-Type -AssemblyName System.IO.Compression
    $out = Join-Path $PSScriptRoot ('Trace-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.zip')
    $file = [IO.File]::Open($out,'CreateNew','Write')
    try {
        $zip = [IO.Compression.ZipArchive]::new($file,'Create',$true)
        try {
            $entry = $zip.CreateEntry('game/mods/patcher.log').Open()
            try {
                $source = [IO.File]::Open($log,'Open','Read','ReadWrite')
                try { $source.CopyTo($entry) } finally { $source.Dispose() }
            } finally { $entry.Dispose() }
            $writer = [IO.StreamWriter]::new($zip.CreateEntry('plugin.sha256').Open())
            try { $writer.WriteLine($before) } finally { $writer.Dispose() }
        } finally { $zip.Dispose() }
    } finally { $file.Dispose() }
    Write-Host "Saved locally    $out"
    return
}
if (Get-Process -Name WarGame3 -ErrorAction SilentlyContinue) { throw 'Close Wargame first.' }
if ((Get-FileDigest (Join-Path $Game 'WarGame3.exe')) -ne $exe) { throw 'Unexpected game executable. No changes.' }
if ($before -notin @($old,$new)) { throw 'Expected the 0.44.0 or matching MP045 plugin. No changes.' }
if ($Mode -eq 'install') { $src = 'new.bin'; $wanted = $new }
else { $src = 'old.bin'; $wanted = $old }
$payload = Join-Path $PSScriptRoot $src
if ((Get-FileDigest $payload) -ne $wanted) { throw 'Damaged archive. No changes.' }
if ($before -ne $wanted) {
    $temp = $live + '.' + [guid]::NewGuid().ToString('N') + '.tmp'
    try {
        [IO.File]::Copy($payload,$temp,$false)
        if ((Get-FileDigest $temp) -ne $wanted -or (Get-FileDigest $live) -ne $before) { throw 'File changed. Stopping.' }
        $previous = $temp + '.bak'
        [IO.File]::Replace($temp,$live,$previous)
        if ((Get-FileDigest $live) -ne $wanted -or (Get-FileDigest $previous) -ne $before) {
            throw "File changed during swap. Keep this backup    $previous"
        }
        Remove-Item -LiteralPath $previous
    } finally {
        if (Test-Path -LiteralPath $temp -PathType Leaf) { Remove-Item -LiteralPath $temp }
    }
}
if ((Get-FileDigest $live) -ne $wanted) { throw 'Verification failed.' }
Write-Host "OK    $Mode    $wanted"
