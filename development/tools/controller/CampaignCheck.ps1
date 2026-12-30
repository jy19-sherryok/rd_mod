# Windows PowerShell 5.1. The builder fills the release inventory at packaging time.
[CmdletBinding()]
param(
    [Parameter(Position=0)][AllowEmptyString()][string]$Game='',
    [string]$OutDir='',
    [string]$Package='',
    [switch]$NonInteractive
)
$ErrorActionPreference='Stop'
$ref=ConvertFrom-Json -InputObject '#REFERENCE#'
$report=New-Object 'System.Collections.Generic.List[string]'
$files=New-Object 'System.Collections.Generic.List[string]'
$notes=New-Object 'System.Collections.Generic.List[string]'
function Test-LocalGame([string]$dir) {
    return ($dir -match '^[A-Za-z]:[\\/]' -and [IO.File]::Exists([IO.Path]::Combine($dir,'WarGame3.exe')))
}
function Get-DirectoryNameSafe([string]$name) {
    $name=$name.Trim().Trim('"')
    if ($name -match '^[A-Za-z]:[\\/]') {
        try {
            if ($name -match '\\WarGame3\.exe$') { $name=[IO.Path]::GetDirectoryName($name) }
            return [IO.Path]::GetFullPath($name).TrimEnd('\')
        } catch {}
    }
    return ''
}
function Get-GameCandidates {
    foreach ($path in $running) { [IO.Path]::GetDirectoryName($path) }
    foreach ($dir in @($PSScriptRoot,$parent,$Package)) {
        if (!$dir) { continue }
        $dir
        $saved=[IO.Path]::Combine($dir,'controller-data\game.txt')
        if ([IO.File]::Exists($saved)) {
            try { Get-DirectoryNameSafe ([IO.File]::ReadAllText($saved)) } catch {}
        }
    }
    if ($env:WGRD_GAME_DIR) { Get-DirectoryNameSafe $env:WGRD_GAME_DIR }
    try {
        $steam=Get-DirectoryNameSafe ([string][Microsoft.Win32.Registry]::GetValue('HKEY_CURRENT_USER\Software\Valve\Steam','SteamPath',''))
        if ($steam) {
            [IO.Path]::Combine($steam,'steamapps\common\Wargame Red Dragon')
            $lib=[IO.Path]::Combine($steam,'steamapps\libraryfolders.vdf')
            if ([IO.File]::Exists($lib)) {
                foreach ($m in [regex]::Matches([IO.File]::ReadAllText($lib),'"path"\s+"([^"]+)"')) {
                    $root=Get-DirectoryNameSafe ($m.Groups[1].Value.Replace('\\','\'))
                    if ($root) { [IO.Path]::Combine($root,'steamapps\common\Wargame Red Dragon') }
                }
            }
        }
    } catch {}
}
function Get-FileDigest([string]$file) {
    $handle=$null
    $algo=$null
    try {
        $handle=[IO.FileStream]::new($file,[IO.FileMode]::Open,[IO.FileAccess]::Read,
            [IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete,1048576,[IO.FileOptions]::SequentialScan)
        $algo=[Security.Cryptography.SHA256]::Create()
        return [BitConverter]::ToString($algo.ComputeHash($handle)).Replace('-','').ToLowerInvariant()
    } catch [IO.FileNotFoundException] {return 'MISSING'}
      catch [IO.DirectoryNotFoundException] {return 'MISSING'}
      catch {return 'UNREADABLE'}
    finally {
        if ($null -ne $algo) { $algo.Dispose() }
        if ($null -ne $handle) { $handle.Dispose() }
    }
}
function Get-LogFacts([string]$path) {
    # Read at most the first 4 MiB, where the loader writes its startup record.
    $stream=$null
    try {
        $stream=[IO.File]::Open($path,'Open','Read',([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
        $buf=[byte[]]::new([int][Math]::Min([long]4194304,$stream.Length))
        $pos=0
        while ($pos -lt $buf.Length) {
            $n=$stream.Read($buf,$pos,$buf.Length-$pos)
            if (!$n) { break }
            $pos+=$n
        }
        if ($stream.Length -gt $pos) { $report.Add('LOG_PREFIX_ONLY=4MiB') }
        return [Text.Encoding]::UTF8.GetString($buf,0,$pos).Replace('\','/').TrimStart([char]0xfeff)
    } finally { if ($stream) {$stream.Dispose()} }
}
function Test-Redirect([string]$suffix) {
    return $log -match ('(?im)^REDIRECT(?:\(A\))? [^\r\n]* -> [^\r\n]*?/mods/'+[regex]::Escape($suffix)+'[ \t]*\r?$')
}
function Get-SteamFacts {
    $acf=[IO.Path]::GetFullPath([IO.Path]::Combine($Game,'..\..\appmanifest_251060.acf'))
    if (![IO.File]::Exists($acf)) { $report.Add('STEAM_MANIFEST=NOT_FOUND'); return }
    try {
        # Only emit numeric build/depot IDs and a fixed language label, never owner or other fields.
        $data=[IO.File]::ReadAllText($acf)
        if ($data -notmatch '"appid"\s+"251060"') { $report.Add('STEAM_MANIFEST=UNEXPECTED'); return }
        if ($data -match '"buildid"\s+"(\d{1,12})"') {
            $build=$Matches[1]
            $report.Add("STEAM_BUILD=$build EXPECTED=$($ref.build)")
            if ($build -ne $ref.build) { $notes.Add('Steam 本地构建号与分发包参考版本不一致。') }
        }
        if ($data -match '"language"\s+"(english|schinese|tchinese|french|german|spanish|italian|russian|polish|koreana|japanese|brazilian)"') {
            $report.Add('STEAM_LANGUAGE='+$Matches[1])
        }
        $ids=@([regex]::Matches($data,'"dlcappid"\s+"([0-9]{1,10})"') | ForEach-Object {$_.Groups[1].Value} | Sort-Object -Unique)
        $report.Add('STEAM_LOCAL_DLC_IDS='+($ids -join ',')+'  仅本地安装清单，不能证明授权或未授权。')
    } catch { $report.Add('STEAM_MANIFEST=UNREADABLE') }
}

Write-Host '《未竟之事》 RD0563 只读检查' -ForegroundColor Cyan
Write-Host '只生成本地 TXT。不会启动游戏、切换版本、上传资料或读取玩家档案。'
$parent=[IO.Path]::GetDirectoryName($PSScriptRoot)
$running=@(Get-Process -Name WarGame3 -ErrorAction SilentlyContinue | ForEach-Object {try {if ($_.Path) {$_.Path}} catch {}})
if ($Package) { $Package=Get-DirectoryNameSafe $Package }
else {
    foreach ($dir in @($PSScriptRoot,$parent)) {
        if ($dir -and [IO.File]::Exists([IO.Path]::Combine($dir,'release\bundle.xml'))) {
            $Package=$dir; break
        }
    }
}
if ($Game) {
    $Game=Get-DirectoryNameSafe $Game
} else {
    $roots=@(Get-GameCandidates | Where-Object { Test-LocalGame $_ } | Select-Object -Unique)
    if ($roots.Count -eq 1) { $Game=$roots[0] }
    elseif ($roots.Count -gt 1 -and !$NonInteractive) {
        Write-Host '找到多个安装目录，请选择出现问题的那一份。'
        for ($i=0;$i -lt $roots.Count;$i++) {Write-Host "[$($i+1)] $($roots[$i])"}
        $answer=Read-Host '输入序号，或直接粘贴游戏目录'
        if ($answer -match '^\d{1,3}$' -and [int]$answer -in (1..$roots.Count)) { $Game=$roots[[int]$answer-1] }
        else { $Game=Get-DirectoryNameSafe $answer }
    }
}
if (!(Test-LocalGame $Game) -and !$NonInteractive) {
    $Game=Get-DirectoryNameSafe (Read-Host '请粘贴含 WarGame3.exe 的本机游戏目录，或把该 exe 拖进窗口后按回车')
}
if (!(Test-LocalGame $Game)) {
    Write-Host '找不到 WarGame3.exe。请把实际游戏文件夹拖到 Check-RD0563.cmd 上重试。' -ForegroundColor Yellow
    exit 2
}
Write-Host "检查目录（仅在此显示） $Game"
if ($Package) { Write-Host "同时校验分发包 $Package" }
$report.Add('《未竟之事》RD0563 目录诊断 v1 | '+[DateTime]::Now.ToString('yyyy-MM-dd HH:mm:ss'))
$report.Add('报告不含游戏绝对路径、账号、原始日志或存档。可把本 TXT 发给维护者。')
$report.Add('PS='+$PSVersionTable.PSVersion.ToString()+' WINDOWS64='+[Environment]::Is64BitOperatingSystem)
if ($running.Count) {
    if ($running -contains [IO.Path]::Combine($Game,'WarGame3.exe')) { $report.Add('RUNNING=MATCH') }
    else { $report.Add('RUNNING=OTHER');$notes.Add('运行中的红龙与所选目录不同，请核对实际启动路径。') }
} else { $report.Add('RUNNING=NOT_DETECTED') }
Get-SteamFacts
$stats=@{}
$issues=0; $old=0; $coreOriginal=0; $modMissing=0; $changed=0
$latest=[DateTime]::MinValue
foreach ($row in $ref.targets) {
    $type=$row[0];$name=$row[1];$sha=$row[2]
    if ($type -eq 'package' -and !$Package) {continue}
    $baseDir=if ($type -eq 'package') {$Package} else {$Game}
    if (!$stats.ContainsKey($type)) { $stats[$type]=@{total=0;ok=0} }
    $stats[$type].total++
    $path=[IO.Path]::Combine($baseDir,$name)
    if ($stats[$type].total % 8 -eq 1) { Write-Host "  SHA-256  $name" }
    $actual=Get-FileDigest $path
    if ($type -in @('core','mod') -and $actual.Length -eq 64) {
        try {
            $date=[IO.File]::GetLastWriteTimeUtc($path)
            if ($date -gt $latest) { $latest=$date }
        } catch {}
    }
    if ($name -eq 'steam_api.dll') {
        $apiState=if ($actual -eq $sha) {'MATCH'} elseif ($actual.Length -eq 64) {'DIFFERENT'} else {$actual}
        $report.Add("STEAM_API_REFERENCE=$apiState  仅表示与参考文件的比较结果。")
    }
    if ($actual -eq $sha) {
        $stats[$type].ok++
        if ($type -ne 'extra') { $files.Add("OK  $type  $name  "+$sha.Substring(0,16)) }
        continue
    }
    if ($actual -eq 'MISSING') {
        $code='MISSING'
        if ($type -eq 'mod') { $modMissing++ }
    } elseif ($actual -eq 'UNREADABLE') { $code='UNREADABLE' }
    elseif ($row.Count -gt 3 -and $actual -eq $row[3]) {
        if ($type -eq 'core') { $code='VANILLA';$coreOriginal++ }
        else { $code='RD0562'; if ($type -eq 'mod') { $old++ } }
    } else { $code='MISMATCH' }
    if ($type -notin @('extra','package')) {
        $issues++
        if ($code -notin @('MISSING','UNREADABLE')) { $changed++ }
    }
    $files.Add("$code  $type  $name  expected=$sha actual=$actual")
}
foreach ($group in @('exe','core','mod','base','extra','package')) {
    if ($stats.ContainsKey($group)) {
        $report.Add("SHA256 $group=$($stats[$group].ok)/$($stats[$group].total)")
    }
}
$report.Add("MOD_MISSING=$modMissing FILE_MISMATCH=$changed GAME_ISSUES=$issues RD0562_FILES=$old CORE_VANILLA=$coreOriginal")
if (!$issues) { $notes.Add('主程序、3 个核心文件、38 个 Mod 文件和 10 个差分源文件符合正式 RD0563。') }
if (!$Package) { $report.Add('PACKAGE=NOT_CHECKED  可把工具解压到控制器目录再运行以核对分发包。') }
elseif ($stats.package.ok -ne $stats.package.total) { $notes.Add('分发包与 RD0563 不一致。安装目录与分发包已分别核对。') }
if ($old) { $notes.Add("游戏目录中有 $old 个文件仍匹配 RD0562。") }
if ($coreOriginal -eq 3 -and $modMissing -eq 38) { $notes.Add('检测到原版目录，可能尚未启用 Mod 或检查了另一份游戏。') }
elseif ($issues) { $notes.Add("发现 $issues 项游戏主程序、核心文件、Mod 或差分源文件异常，详见末尾清单。") }
$real=Get-FileDigest ([IO.Path]::Combine($Game,'version_real.dll'))
$lib=if ([Environment]::Is64BitOperatingSystem) {'SysWOW64'} else {'System32'}
$sys=Get-FileDigest ([IO.Path]::Combine($env:SystemRoot,$lib,'version.dll'))
if ($sys.Length -ne 64) {$report.Add('VERSION_REAL=SYSTEM_UNREADABLE')}
elseif ($real -ne $sys) {
    $report.Add('VERSION_REAL=DIFFERENT_OR_MISSING')
    $notes.Add('version_real.dll 缺失、不可读或与本机 32 位系统副本不同。系统更新也可能造成差异。')
} else {$report.Add('VERSION_REAL=OK')}

$order='BAD'
try {
    $names=@([IO.File]::ReadAllLines([IO.Path]::Combine($Game,'mods/load_order.txt')) |
        ForEach-Object {$_.Trim().ToLowerInvariant()} | Where-Object {$_ -and !$_.StartsWith('#')} | Select-Object -Unique)
    if (($names -join ',') -eq 'ztz85iia_model_probe,unfinished_business') {$order='OK'}
    $report.Add("ORDER=$order COUNT=$($names.Count) MAIN_INDEX=$([Array]::IndexOf($names,'ztz85iia_model_probe')) UB_INDEX=$([Array]::IndexOf($names,'unfinished_business'))")
} catch { $report.Add('ORDER=BAD UNREADABLE') }
if ($order -ne 'OK') { $notes.Add('加载顺序不符或缺少 load_order.txt。期望先加载单位包，再加载战役包。') }
$extras=0
foreach ($module in 'unfinished_business','ztz85iia_model_probe') {
    $dir=[IO.Path]::Combine($Game,'mods',$module)
    try {
        if (![IO.Directory]::Exists($dir)) { continue }
        foreach ($plugin in [IO.Directory]::GetFiles($dir,'*.wrgp.dll')) {
            $relative='mods/'+$module+'/'+[IO.Path]::GetFileName($plugin)
            if (!($ref.targets | Where-Object {$_[0] -eq 'mod' -and $_[1] -eq $relative})) { $extras++ }
        }
    } catch { $report.Add("PLUGIN_LIST_UNREADABLE=$module") }
}
$report.Add("ADDITIONAL_PLUGINS=$extras")
if ($extras) { $notes.Add('在启用目录内发现清单外的插件，请核对是否混装。') }
foreach ($rel in 'Maps/WarGame/PC/CampDyn_UB_v11.dat','Data/WarGame/PC/131544/131545','Data/WarGame/PC/131545','Data/WarGame/PC/131547') {
    $test=[IO.Path]::Combine($Game,$rel)
    if ([IO.Directory]::Exists($test) -or [IO.File]::Exists($test)) { $report.Add("CHECK_OVERLAY=$rel") }
}
$diff=0
foreach ($row in $ref.layout) {
    $item=[IO.FileInfo]::new([IO.Path]::Combine($Game,$row[0]))
    if (!$item.Exists -or $item.Length -ne $row[1]) {
        $diff++
        if ($diff -le 40) { $files.Add("LAYOUT  $($row[0])  expected_bytes=$($row[1]) exists=$($item.Exists)") }
    }
}
$report.Add("REFERENCE_SIZE_DIFF=$diff/$($ref.layout.Count)  仅列前 40 项。extra 和目录大小差异仅供参考，语言和安装内容可能不同。")
if ($diff -or $stats.extra.ok -ne $stats.extra.total) {
    $notes.Add('附加参考文件有差异。请核对游戏版本、地图及本地安装内容，不能据此判断 DLC 授权。')
}
$lp=[IO.Path]::Combine($Game,'mods/patcher.log')
$log='';$state='MISSING'
if ([IO.File]::Exists($lp)) {
    try {
        $stamp=[IO.File]::GetLastWriteTimeUtc($lp)
        $log=Get-LogFacts $lp
        $state=if ($stamp.AddSeconds(2) -lt $latest) {'STALE'} elseif (!$log) {'EMPTY'} else {'FOUND'}
        $report.Add('LOG_TIME_UTC='+$stamp.ToString('s')+' LAST_MOD_WRITE_UTC='+$latest.ToString('s'))
    } catch { $state='UNREADABLE' }
}
$report.Add("LOG=$state")
if ($state -ne 'FOUND') { $notes.Add('日志缺失、为空、不可读或早于安装。请在复现后、下次启动前重新检查。') }
if ($log) {
    $facts=[ordered]@{
        OWNER=($log -match '(?im)^TIER-OWNER unfinished_business\s*$')
        TIER=($log -match '(?im)^TIER-ADD .*/unfinished_business/131547 -> unfinished_business over 131544 -> 131545\b')
        REVISION=($log -match '(?im)^REVISION-BUMP .*base=131544 tiers=1 -> 131545\b')
        LOADER=($log -match '(?im)^LOADED .*ver=1ca4400-6f9dca58 mods=2\b')
        UNIT_NDF=(Test-Redirect 'ztz85iia_model_probe/131544/NDF_Win.dat')
        UB_NDF=(Test-Redirect 'unfinished_business/131547/NDF_Win.dat')
        UB_LOC=(Test-Redirect 'unfinished_business/131547/ZZ_Win.dat')
        UB_UI=(Test-Redirect 'unfinished_business/131547/ZZ_4.dat')
        UB_DATA=((Test-Redirect 'unfinished_business/131547/Data.dat') -or (Test-Redirect 'unfinished_business/Briefing/SC.dat'))
        UB_CAMERA=($log -match '(?im)^PLUGIN UB camera adapter loaded\b')
    }
    foreach ($id in 'air_command','smoke_capture','special_category','ub_camera') {
        $facts["PLUGIN_$id"]=$log -match ('(?im)^WRGPLUGIN .*/'+$id+'\.wrgp\.dll -> result=0\b')
    }
    foreach ($key in $facts.Keys) { $report.Add("$key=$($facts[$key])") }
    $report.Add('以下仅作进度线索。停留在菜单时未请求地图属正常现象。REDIRECT 只表示请求重定向。')
    $report.Add('DATAMAP_REQUEST='+(Test-Redirect 'unfinished_business/131547/DataMap.dat'))
    $report.Add('CAMPAIGN_MAP_REQUEST='+(Test-Redirect 'unfinished_business/Maps/WarGame/PC/CampDyn_UB_v11.dat'))
    $report.Add('ENTERED_UB='+($log -match '(?im)^PLUGIN UB (camera selected|start \d+ placed \d+)\b'))
    $fail=0
    foreach ($key in 'BYPASS','TIER-NO-PACKS','REVISION-NO-STAMP','REVISION-TOO-WIDE','REVISION-FAIL','VERSION-ANCHOR-FAIL','NATIONS-FAIL','EXTENSION-REFUSED','WRGPLUGIN-LOAD-FAIL','WRGPLUGIN-NO-INIT') {
        if ($log -match ('(?im)^'+$key+'(?:\s|$)')) { $report.Add("FAILURE=$key");$fail++ }
    }
    if ($log -match '(?im)^WRGPLUGIN .*?\b(?:result|install)=-?[1-9]\d*\b') { $report.Add('FAILURE=PLUGIN_RESULT');$fail++ }
    if ($state -eq 'FOUND') {
        if ($fail) { $notes.Add('最近的启动日志有加载失败标记，请查看 FAILURE。') }
        if ($facts.Values -contains $false) { $notes.Add('日志未显示全部预期加载步骤。请结合复现时所在页面和下方缺少的标记判断。') }
        elseif (!$issues -and !$fail) { $notes.Add('主文件和菜单加载标记符合预期。仍灰时，请附上灰色位置截图，并说明《攀登纳罗达峰》是否也灰。') }
    }
}
$report.Add('')
$report.Add('核对明细    OK 仅列 SHA-256 前 16 位，差异项列完整值。')
$report.AddRange($files)
$report.InsertRange(2,$notes)
$report.Insert(2,'【检查结果】')
$report.Insert(3+$notes.Count,'')
$filename='RD0563-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'-'+[guid]::NewGuid().ToString('N').Substring(0,6)+'.txt'
$folders=if ($OutDir) { @($OutDir) } else { @($PSScriptRoot,[Environment]::GetFolderPath('DesktopDirectory'),[IO.Path]::GetTempPath()) }
$written=$false
foreach ($dir in $folders) {
    if (!$dir -or ![IO.Directory]::Exists($dir)) { continue }
    $file=[IO.Path]::Combine($dir,$filename)
    try {
        $dest=[IO.File]::Open($file,'CreateNew','Write','None')
        try {
            $enc=[Text.UTF8Encoding]::new($true)
            [byte[]]$buffer=$enc.GetPreamble()+$enc.GetBytes(($report -join [Environment]::NewLine))
            $dest.Write($buffer,0,$buffer.Length)
        } finally { $dest.Dispose() }
        $written=$true
        break
    } catch {}
}
if (!$written) {Write-Host '不能写入报告。请解压到有写入权限的文件夹。';exit 3}
foreach ($line in $notes) { Write-Host $line }
Write-Host '检查完成，请将以下 TXT 文件发回。' -ForegroundColor Green
Write-Host $file
exit 0
