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

# Use actual redirected WinExe pipes and a path with spaces and Unicode. The
# helper refuses to run outside its fixture or touch any real profile.
$game=Join-Path $dir '临时 游戏'
$state=Join-Path $root 'controller-data\installs'
$mock=Join-Path $dir '测试 Controller.exe'
[void][IO.Directory]::CreateDirectory($game)
$common=@('--game',($game+'\'),'--state',$state)
Initialize-RDLog $state '0.56.3-integrated-test' 'RD0567' $root $game
Add-Type -OutputAssembly $mock -OutputType WindowsApplication -TypeDefinition @'
using System;
using System.IO;
using System.Text;
internal class UpdateChild {
    static int Reply(int code,string output,string error) {
        byte[] b=Encoding.UTF8.GetBytes(output);
        Console.OpenStandardOutput().Write(b,0,b.Length);
        b=Encoding.UTF8.GetBytes(error);
        Console.OpenStandardError().Write(b,0,b.Length);
        return code;
    }
    static int Main(string[] args) {
        string home=AppDomain.CurrentDomain.BaseDirectory, game=Path.Combine(home,"临时 游戏");
        if(args.Length!=5 || args[0]!="--game" || args[1]!=game+@"\" ||
                args[2]!="--state" || args[3]!=Path.Combine(home,@"RD0556\controller-data\installs"))
            return Reply(90,"","argument mismatch");
        string mode=File.ReadAllText(Path.Combine(game,"fixture"));
        string log=Path.Combine(game,"commands");
        bool initial=!File.Exists(log);
        File.AppendAllText(log,args[4]+" ");
        if(args[4]=="--update-check") {
            if(mode=="conflict")return Reply(17,"",@"档案冲突 D:\Users\Alice Example\Steam\userdata\12345678\251060 和 "+
                Path.Combine(game,@"RDMod-Profiles\12345678\profiles.xml"));
            if(mode=="pending")return Reply(18,"","上次切换尚未完成");
            if(mode=="unknown")return Reply(0,"unknown","");
            if(!initial && mode=="changed")return Reply(0,"mod","");
            return Reply(0,initial && mode!="vanilla"?"mod":"vanilla","");
        }
        if(args[4]!="--update-restore")return Reply(91,"","unknown command");
        if(mode=="locked")return Reply(23,"partial","文件被占用，回滚完成");
        if(mode=="empty")return Reply(0,"","");
        if(mode=="stderr")return Reply(0,"vanilla","错误输出");
        if(mode!="vanilla") File.WriteAllText(Path.Combine(game,"switched"),"mod to vanilla");
        return Reply(0,"vanilla","");
    }
}
'@
function Test-RDRecovery($mode,$want,$expected) {
    $fixture=Join-Path $game 'fixture'
    $commands=Join-Path $game 'commands'
    [IO.File]::WriteAllText($fixture,$mode)
    if (Test-Path -LiteralPath $commands) {
        [IO.File]::Move($commands,($commands+'.'+$mode))
    }
    $message=''
    try {Restore-RDOriginal $mock $common} catch {$message=$_.Exception.Message}
    if (($want -and $message -notmatch $want) -or (!$want -and $message)) {throw "Unexpected result for $mode $message"}
    if ([IO.File]::ReadAllText($commands).Trim() -ne $expected) {throw "Unexpected calls for $mode"}
    if ($message -match 'Alice|Example|12345678|临时 游戏') {throw 'Leaked identity in update failure'}
}
$pre='--update-check'
$restore="$pre --update-restore"
$checks="$restore $pre"
$script:simulatedRunning=$true
function Confirm-RDGameClosed {
    if ($script:simulatedRunning) {throw '请先退出游戏。'}
}
Expect-Rejection {Restore-RDOriginal $mock $common}
if ([IO.File]::Exists((Join-Path $game 'commands'))) {throw 'Called controller with game open'}
$script:simulatedRunning=$false
Test-RDRecovery vanilla '' $checks
if ([IO.File]::Exists((Join-Path $game 'switched'))) {throw 'Repeated the profile switch'}
Test-RDRecovery conflict '预检.*exit=17.*档案冲突' $pre
Test-RDRecovery pending '预检.*上次切换尚未完成' $pre
Test-RDRecovery unknown '预检.*unknown' $pre
Test-RDRecovery empty '恢复原版.*未返回结果' $restore
Test-RDRecovery locked '恢复原版.*exit=23.*partial.*文件被占用，回滚完成' $restore
Test-RDRecovery stderr '恢复原版.*错误输出' $restore
Test-RDRecovery changed '原版状态复核.*mod' $checks
Test-RDRecovery mod '' $checks
Confirm-RDOriginal $mock $common
if (!(Test-Path -LiteralPath (Join-Path $game 'switched'))) {throw 'Did not uninstall Mod'}

# A sharing violation after moving release/ must restore the old controller
# and keep the staged copy available. Failed launches roll back as well.
$live=Join-Path $root 'Update-RD.ps1'
$pending=Join-Path $dir 'retry'
$saved=Join-Path $root '.rd-test\backup'
Expand-RDPackage $zip $pending RD0560 '0.55.6-test'
[IO.File]::WriteAllText($live,'previous updater')
$marker=Join-Path $root 'release\old-marker'
[IO.File]::WriteAllText($marker,'previous controller')
$handle=[IO.File]::Open($live,'Open','Read','None')
try {
    $message=''
    try {Install-RDPackage $root $pending $saved} catch {$message=$_.Exception.Message}
    if ($message -notmatch '替换整合包.*已回滚') {throw "Expected replacement rollback, got $message"}
} finally {$handle.Dispose()}
$message=''
try {Install-RDPackage $root $pending $saved {throw '模拟启动错误'}} catch {$message=$_.Exception.Message}
if ($message -notmatch '启动新版控制器.*模拟启动错误.*已回滚') {throw "Expected launch rollback, got $message"}
if ([IO.File]::ReadAllText($live) -ne 'previous updater' -or !(Test-Path -LiteralPath $marker)) {throw 'Old package lost'}
$script:opened=$false
Install-RDPackage $root $pending $saved {$script:opened=$true}
if (!$script:opened -or !(Test-Path -LiteralPath (Join-Path $saved 'release\old-marker')) -or
    [IO.File]::ReadAllText((Join-Path $root 'controller-data\state')) -ne 'keep') {throw 'Retry failed'}
$diagnostic=[IO.File]::ReadAllText((Join-Path $state 'update.log'))
foreach ($pattern in @('T\d\d:\d\d:\d\d\.\d+Z','0.56.3-integrated-test','RD0567','档案冲突','exit=23','回滚完成','旧包已回滚','已启动')) {
    if ($diagnostic -notmatch $pattern) {throw "Missing diagnostic $pattern"}
}
if ($diagnostic -match 'Alice|Example|12345678|临时 游戏|rd-test-[0-9a-f]{32}') {throw 'Leaked identity in update log'}
Write-Output 'PASS: UTF-8 subprocess streams, clean backups, uninstall, profile conflict, interrupted switch, unknown files, empty response, verify failure, locks, rollback, launch retry and private UTC log'
