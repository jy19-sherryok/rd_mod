param(
    [Parameter(Mandatory=$true)][string]$Fixture,
    [Parameter(Mandatory=$true)][string]$Dist,
    [Parameter(Mandatory=$true)][string]$Tag,
    [Parameter(Mandatory=$true)][ValidateSet('indexed','offline','bad-archive','reject','identity')][string]$Case
)
$ErrorActionPreference='Stop'
# The distributed cmd clears a possible PowerShell Core module path before
# invoking Windows PowerShell. Use the same built-in modules under Python.
$env:PSModulePath=Join-Path $PSHOME 'Modules'
$temp=[IO.Path]::GetTempPath().TrimEnd('\')+'\rd-repair-test-'
if (![IO.Path]::GetFullPath($Fixture).StartsWith($temp,[StringComparison]::OrdinalIgnoreCase)) {throw 'Isolated fixture required'}
$tool=Join-Path $Fixture "$Tag-UpgradeRepair"
$old=Join-Path $Fixture 'RD0560'
$game=Join-Path $Fixture 'Steam Library\Game'
. (Join-Path $tool 'Repair-RD.ps1')
$config=Read-RepairConfig
. (Join-Path $tool 'Update-RD.ps1')
if ($Case -eq 'identity') {
    Write-Output (Get-RepairVersion $config $old)
    return
}
# Exercise the real indexed download, using the exact ranges of the release
# volumes in the local mirror instead of fetching several GiB from GitHub.
function Read-RDRange($url,[long]$start,[long]$count,[long]$size,$output,$meter) {
    $prefix="https://github.com/jy19-sherryok/rd_mod/releases/download/$Tag/"
    if (!$url.StartsWith($prefix) -or $url.Substring($prefix.Length) -cnotmatch "^$Tag\.zip\.\d{3}$") {throw 'Unexpected URL'}
    $file=Join-Path $Dist $url.Substring($prefix.Length)
    $source=[IO.File]::OpenRead($file)
    try {
        if ($source.Length -ne $size -or $start+$count -gt $size) {throw 'Invalid range'}
        $source.Position=$start
        while ($count -gt 0) {
            $n=$source.Read($meter.buffer,0,[int][Math]::Min([long]$meter.buffer.Length,$count))
            if (!$n) {throw 'Short volume'}
            $output.Write($meter.buffer,0,$n)
            $meter.done+=$n
            $count-=$n
        }
    } finally {$source.Dispose()}
}
# Let the ordinary startup path verify the window message loop. Only the
# controller that this isolated test just created can be closed in finally.
function Start-Process($FilePath,$WorkingDirectory,$ArgumentList,[switch]$PassThru) {
    $expected=Join-Path $Fixture "$Tag\release\RDController.exe"
    if ($FilePath -ne $expected -or $ArgumentList -ne ('--game "'+$game+'"')) {throw 'Unexpected startup path'}
    $script:window=Microsoft.PowerShell.Management\Start-Process -FilePath $FilePath -WorkingDirectory $WorkingDirectory -ArgumentList $ArgumentList -PassThru -WindowStyle Hidden
    return [Diagnostics.Process]::GetProcessById($script:window.Id)
}
$archive=switch ($Case) {
    'offline' {Join-Path $Dist "$Tag.zip"}
    'bad-archive' {Join-Path $Fixture 'bad.zip'}
    'reject' {Join-Path $Fixture 'not-reached.zip'}
    'indexed' {$null}
}
$script:window=$null
try {
    Invoke-RDRepair $config $old $game $archive $false
    if (!$script:window -or $script:window.HasExited) {throw 'No new controller'}
    Write-Output 'PASS standalone repair and controller startup'
} catch {
    Write-RDLog $script:rdPhase $_.Exception.Message
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
} finally {
    if ($script:window) {
        if (!$script:window.HasExited) {
            [void]$script:window.CloseMainWindow()
            if (!$script:window.WaitForExit(3000)) {$script:window.Kill();$script:window.WaitForExit()}
        }
        $script:window.Dispose()
    }
}
