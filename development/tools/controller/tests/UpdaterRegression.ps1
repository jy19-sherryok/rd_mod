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
$release.assets+=@{name='RD0556-to-RD0560.zip';digest='sha256:'+('a'*64)}
if (!(Get-RDPatch $release '0.55.6-test') -or (Get-RDPatch $release '0.55.5-test')) {throw 'Unexpected patch selection'}
$base=Join-Path $dir 'source'
[void][IO.Directory]::CreateDirectory((Join-Path $base 'release'))
$shared=Join-Path $base 'release\bundle.xml'
Copy-Item -LiteralPath (Join-Path $root 'release\bundle.xml') -Destination $shared
[IO.File]::WriteAllText((Join-Path $base 'files.sha256.json'),($items | ConvertTo-Json))
$partial=Join-Path $dir 'partial\RD0560'
Copy-Item -LiteralPath $root -Destination $partial -Recurse
$outer=Join-Path $dir 'outer'
[void][IO.Directory]::CreateDirectory($outer)
$inner=Join-Path $outer 'update.patch'
$out=[IO.Compression.ZipFile]::Open($inner,'Create')
try {
    foreach ($name in @($items.Keys)+@('files.sha256.json')) {
        if ($name -ne 'release/bundle.xml') {
            [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($out,(Join-Path $partial $name),"RD0560/$name")
        }
    }
} finally {$out.Dispose()}
[IO.Compression.ZipFile]::CreateFromDirectory($outer,($zip+'.inc'))
Expand-RDPatch ($zip+'.inc') ($stage+'-patch') RD0560 '0.55.6-test' $base
if ((Get-RDHash (Join-Path ($stage+'-patch') 'release\bundle.xml')) -ne $items['release/bundle.xml']) {throw 'Shared content missing'}
[IO.File]::WriteAllText($shared,'changed')
Expect-Rejection {Expand-RDPatch ($zip+'.inc') ($stage+'-broken') RD0560 '0.55.6-test' $base}
Write-Output 'PASS: split order, gaps, hashes, downgrade, backup, install, persistent state, patch selection, reuse, damaged source'
