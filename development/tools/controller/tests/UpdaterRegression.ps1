$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '..\Update-RD.ps1')
function Expect-Rejection([scriptblock]$action) {
    try {& $action} catch {return}
    throw 'Invalid package accepted'
}
$release=[pscustomobject]@{tag_name='RD0560';assets=@(@{name='RD0560.zip.002'},@{name='RD0560.zip.001'},@{name='extra.zip'})}
if (@(Get-RDParts $release).Count -ne 2) {throw 'Missing volumes'}
$release.assets[0].name='RD0560.zip.003'
Expect-Rejection {Get-RDParts $release}
$dir=Join-Path $env:TEMP ('rd-test-'+[guid]::NewGuid().ToString('N'))
$package=Join-Path $dir 'input\RD0560'
$root=Join-Path $dir 'RD0556'
$stage=Join-Path $dir 'stage'
$zip=Join-Path $dir 'package.zip'
[void][IO.Directory]::CreateDirectory((Join-Path $package 'release'))
[void][IO.Directory]::CreateDirectory((Join-Path $root 'controller-data'))
[void][IO.Directory]::CreateDirectory((Join-Path $root 'release'))
$items=@{}
foreach ($name in @('release/RDController.exe','release/bundle.xml','release/manifest.xml','Update-RD.ps1','打开Mod控制器.cmd')) {
    $file=Join-Path $package $name
    [IO.File]::WriteAllText($file,'<release version="0.56.0-integrated-test"/>')
    $items[$name]=Get-RDHash $file
}
[IO.File]::WriteAllText((Join-Path $package 'files.sha256.json'),($items | ConvertTo-Json))
[IO.File]::WriteAllText((Join-Path $root 'files.sha256.json'),'{}')
[IO.File]::WriteAllText((Join-Path $root 'controller-data\state'),'keep')
[IO.File]::WriteAllText((Join-Path $root 'release\old'),'old')
[IO.Compression.ZipFile]::CreateFromDirectory((Join-Path $dir 'input'),$zip)
Expand-RDPackage $zip $stage RD0560 '0.55.6-test'
Expect-Rejection {Expand-RDPackage $zip ($stage+'-old') RD0560 '0.56.0-test'}
Install-RDPackage $root $stage (Join-Path $dir 'backup')
if (!(Test-Path (Join-Path $dir 'backup\release\old')) -or
    !(Test-Path (Join-Path $root 'release\RDController.exe')) -or
    (Get-Content (Join-Path $root 'controller-data\state')) -ne 'keep') {throw 'Update failed'}
[IO.File]::WriteAllText((Join-Path $package 'release\bundle.xml'),'tampered')
[IO.Compression.ZipFile]::CreateFromDirectory((Join-Path $dir 'input'),($zip+'.bad'))
Expect-Rejection {Expand-RDPackage ($zip+'.bad') ($stage+'-bad') RD0560 '0.55.6-test'}
# Generate two mock volumes with a boundary in the middle of the first file.
$raw=New-Object IO.MemoryStream
$list=@()
foreach ($name in @($items.Keys)+@('files.sha256.json')) {
    $local=Join-Path $root $name
    $start=$raw.Position
    $data=[IO.File]::ReadAllBytes($local)
    $deflate=[IO.Compression.DeflateStream]::new($raw,[IO.Compression.CompressionMode]::Compress,$true)
    $deflate.Write($data,0,$data.Length)
    $deflate.Dispose()
    $list+=[pscustomobject]@{name=$name;length=$data.Length;offset=$start;packed=$raw.Position-$start;sha256=(Get-RDHash $local)}
}
$index=[pscustomobject]@{schema=1;tag='RD0560';bytes=$raw.Length;files=$list}
$prefix='https://github.com/jy19-sherryok/rd_mod/releases/download/RD0560/RD0560.zip.'
$parts=@(1,2 | ForEach-Object {
    [pscustomobject]@{name="RD0560.zip.00$_";size=$(if ($_ -eq 1) {2} else {$raw.Length-2});browser_download_url=$prefix+"00$_"}
})
$large=New-RDTransfer 3GB
$large.done=[long]2GB-1
$testStream=[IO.MemoryStream]::new([byte[]](5,4,3))
Copy-RDDownload $testStream ([IO.Stream]::Null) 3 $large
if ($large.done -ne 2147483650 -or $large.clock.IsRunning) {throw 'Transfer counter overflow'}
Expect-Rejection {Copy-RDDownload $testStream ([IO.Stream]::Null) 1 $large}
function Read-RDRange($url,$start,$count,$size,$output,$meter) {
    $offset=if ($url.EndsWith('001')) {0} else {2}
    $stream=[IO.MemoryStream]::new($raw.ToArray(),($start+$offset),$count)
    Copy-RDDownload $stream $output $count $meter
    $script:received+=$count
}
$script:received=0
$plan=Get-RDPlan $index $parts RD0560 $root
if ($plan.bytes) {throw 'No change should require a download'}
$broken=Join-Path $root $list[0].name
[IO.File]::WriteAllBytes($broken,(New-Object byte[] $list[0].length))
$plan=Get-RDPlan $index $parts RD0560 $root
if ($plan.bytes -ne $list[0].packed) {throw 'Wrong update size'}
Expand-RDPlan $plan $parts RD0560 $root ($stage+'-repair') '0.55.8-test'
if ($script:received -ne $plan.bytes) {throw 'Unchanged data downloaded'}
$index.files[0].name='release/../bad'
Expect-Rejection {Get-RDPlan $index $parts RD0560 $root}
$index.files[0].name='release/a'
$index.files[0].packed=$raw.Length+1
Expect-Rejection {Get-RDPlan $index $parts RD0560 $root}
Write-Output 'PASS: split order, gaps, hashes, downgrade, backup, install, persistent state, indexed reuse, split ranges, damaged source, invalid path and bounds'
