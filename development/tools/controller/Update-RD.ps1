# Windows PowerShell 5.1. Online updates run only this installed script.
param([string]$Offline,[string]$Target,[string]$PatchHash,[string]$BaseHash)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
function Get-RDHash($file) {
    (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant()
}
function Get-RDParts($release) {
    $tag = [string]$release.tag_name
    if ($tag -cnotmatch '^RD[0-9]{3,10}$' -or $release.draft -or $release.prerelease) { throw '最新发布不是正式 RD 整合包。' }
    $list = @($release.assets | Where-Object { $_.name -cmatch "^$tag\.zip(\.\d{3})?$" } | Sort-Object name)
    if (!$list.Count) { throw '未找到游戏分发包。' }
    if ($list[0].name -cne "$tag.zip" -or $list.Count -gt 1) {
        for ($i=0; $i -lt $list.Count; $i++) {
            if ($list[$i].name -cne ('{0}.zip.{1:000}' -f $tag,($i+1))) { throw '分卷编号不连续。' }
        }
    }
    $list
}
function Receive-RDFile($client,$tag,$asset,$file) {
    $url = "https://github.com/jy19-sherryok/rd_mod/releases/download/$tag/" + $asset.name
    if ($asset.browser_download_url -cne $url -or $asset.size -le 0) {throw '下载地址或大小无效。'}
    $client.DownloadFile($url,$file)
    if ((Get-Item -LiteralPath $file).Length -ne $asset.size) {throw '下载不完整。'}
    if ($asset.digest -and $asset.digest -ne ('sha256:'+(Get-RDHash $file))) {throw 'GitHub 附件校验失败。'}
}
function Get-RDTag($version) {
    $v=[version]($version.Split('-')[0])
    'RD'+$v.Major+$v.Minor+$v.Build
}
function Get-RDPatch($release,$version) {
    $name=(Get-RDTag $version)+'-to-'+$release.tag_name+'.zip'
    $patches=@($release.assets | Where-Object name -CEQ $name)
    if ($patches.Count -eq 1 -and $patches[0].digest -match '^sha256:[0-9a-f]{64}$') {return $patches[0]}
}
function Expand-RDPatch($zip,$dest,$tag,$oldVersion,$root) {
    $archive=[IO.Compression.ZipFile]::OpenRead($zip)
    $file=$zip+'.patch'
    try {
        $payload=$archive.GetEntry('update.patch')
        if (!$payload) {throw '缺少增量内容。'}
        [IO.Compression.ZipFileExtensions]::ExtractToFile($payload,$file,$false)
    } finally {$archive.Dispose()}
    try {Expand-RDPackage $file $dest $tag $oldVersion $root}
    finally {[IO.File]::Delete($file)}
}
function Expand-RDPackage($zip,$dest,$tag,$oldVersion,$base=$null) {
    $archive=[IO.Compression.ZipFile]::OpenRead($zip)
    $seen=@{}
    try {
        foreach ($item in $archive.Entries) {
            $path=$item.FullName.Replace('\','/')
            if (!$path.StartsWith("$tag/",[StringComparison]::Ordinal) -or $path -match '[:\\]|(^|/)\.{1,2}(/|$)|[. ](/|$)|//') {throw '压缩包包含异常路径。'}
            $rel=$path.Substring($tag.Length+1)
            if ($rel -notmatch '^(release/([a-z0-9_.-]+/)*[a-z0-9_.-]+|[\w一-龥.-]+\.(cmd|ps1|json|txt|md))$' -or $seen.ContainsKey($rel)) {throw "不支持的包内文件 $rel"}
            $seen[$rel]=$true
            $file=Join-Path $dest $rel
            [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($file))
            [IO.Compression.ZipFileExtensions]::ExtractToFile($item,$file,$false)
        }
    } finally {$archive.Dispose()}
    $inventory=Get-Content -LiteralPath (Join-Path $dest 'files.sha256.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $seen.Remove('files.sha256.json')
    if ($base) {
        $previous=Get-Content -LiteralPath (Join-Path $base 'files.sha256.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    }
    foreach ($field in $inventory.PSObject.Properties) {
        $name=$field.Name
        if ($name -notmatch '^(release/([a-z0-9_.-]+/)*[a-z0-9_.-]+|[\w一-龥.-]+\.(cmd|ps1|json|txt|md))$' -or
            $name -match '[. ](/|$)' -or $field.Value -notmatch '^[a-f0-9]{64}$') {throw "无效的文件清单 $name"}
        if ($base -and !$seen.ContainsKey($name)) {
            if ($previous.PSObject.Properties[$name].Value -ne $field.Value) {throw "旧包不匹配，请下载完整包。$name"}
            $from=Join-Path $base $name
            $to=Join-Path $dest $name
            [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($to))
            [IO.File]::Copy($from,$to,$false)
            $seen[$name]=$true
        }
        if (!$seen.ContainsKey($field.Name) -or (Get-RDHash (Join-Path $dest $field.Name)) -ne $field.Value) {throw ('包内校验失败 '+$field.Name)}
        $seen.Remove($field.Name)
    }
    if ($seen.Count) {throw '压缩包包含未登记文件。'}
    foreach ($required in @('release/RDController.exe','release/bundle.xml','release/manifest.xml','Update-RD.ps1','打开Mod控制器.cmd')) {
        if (![IO.File]::Exists((Join-Path $dest $required))) {throw "缺少 $required"}
    }
    $newVersion=([xml](Get-Content -LiteralPath (Join-Path $dest 'release/manifest.xml') -Raw -Encoding UTF8)).release.version
    if ((Get-RDTag $newVersion) -cne $tag) {throw '版本与目标不符。'}
    if ([version]($newVersion.Split('-')[0]) -le [version]($oldVersion.Split('-')[0])) {throw '已阻止相同版本或降级安装。'}
}
function Install-RDPackage($root,$stage,$backup) {
    $items=@(Get-ChildItem -LiteralPath $stage -Force)
    $old=Get-Content -LiteralPath (Join-Path $root 'files.sha256.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($item in $items) {
        $live=Join-Path $root $item.Name
        if (Test-Path -LiteralPath $live) {
            if (([IO.File]::GetAttributes($live) -band [IO.FileAttributes]::ReparsePoint) -or
                ($item.Name -notin @('release','files.sha256.json') -and !$old.PSObject.Properties[$item.Name])) {throw "发现同名本地文件 $live"}
        }
    }
    [void][IO.Directory]::CreateDirectory($backup)
    $moved=@()
    $added=@()
    try {
        foreach ($item in $items) {
            $live=Join-Path $root $item.Name
            if (Test-Path -LiteralPath $live) {
                Move-Item -LiteralPath $live -Destination (Join-Path $backup $item.Name) -ErrorAction Stop
                $moved+=$item.Name
            }
            Move-Item -LiteralPath $item.FullName -Destination $live -ErrorAction Stop
            $added+=$item.Name
        }
    } catch {
        foreach ($name in $added) {Move-Item -LiteralPath (Join-Path $root $name) -Destination (Join-Path $stage $name)}
        foreach ($name in $moved) {Move-Item -LiteralPath (Join-Path $backup $name) -Destination (Join-Path $root $name)}
        throw
    }
}
function Restore-RDOriginal($controller,$common) {
    if (Get-Process WarGame3 -ErrorAction SilentlyContinue) {throw '请先退出游戏。'}
    $restored=(& $controller @common --restore | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $restored -ne 'vanilla') {throw '恢复原版未成功，保留当前包。'}
    $verified=(& $controller @common --status | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $verified -ne 'vanilla') {throw '原版状态复核失败，保留当前包。'}
}
function Invoke-RDOffline {
    $file=Join-Path $PSScriptRoot 'update.patch'
    if ($Target -cnotmatch '^RD[0-9]{3,10}$' -or $Offline -cnotmatch '^RD[0-9]{3,10}$' -or
        (Get-RDHash $file) -ne $PatchHash) {throw '增量包校验失败。请重新下载并完整解压。'}
    $dialog=New-Object Windows.Forms.OpenFileDialog
    $dialog.Title="选择 $Offline 原解压目录中的 打开Mod控制器.cmd"
    $dialog.Filter='打开Mod控制器.cmd|打开Mod控制器.cmd'
    if ($dialog.ShowDialog() -ne 'OK') {return}
    $root=Split-Path -LiteralPath $dialog.FileName
    $controller=Join-Path $root 'release\RDController.exe'
    $inventory=Join-Path $root 'files.sha256.json'
    if ((Get-RDHash $inventory) -ne $BaseHash) {throw "请选择原始 $Offline 分发包。"}
    $hashes=Get-Content -LiteralPath $inventory -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($name in @('release/RDController.exe','release/manifest.xml','release/bundle.xml','release/recovery.xml')) {
        if ((Get-RDHash (Join-Path $root $name)) -ne $hashes.PSObject.Properties[$name].Value) {throw "旧包文件不完整 $name"}
    }
    $current=([xml](Get-Content -LiteralPath (Join-Path $root 'release/manifest.xml') -Raw -Encoding UTF8)).release.version
    if ((Get-RDTag $current) -cne $Offline) {throw '旧版本不匹配。'}
    if (Get-Process WarGame3,RDController -ErrorAction SilentlyContinue) {throw '请先退出游戏和旧版控制器。'}
    if ([Windows.Forms.MessageBox]::Show("将 $root 更新到 $Target？校验后会先恢复原版，备份旧包，保留玩家数据。",'增量更新','YesNo','Question') -ne 'Yes') {return}
    $work=Join-Path $root ('.rd-'+[Guid]::NewGuid().ToString('N').Substring(0,12))
    $stage=Join-Path $work 'stage'
    $backup=Join-Path $work 'backup'
    Write-Host '正在合并并校验全部文件…'
    Expand-RDPackage $file $stage $Target $current $root
    Write-Host '正在备份玩家数据并恢复原版，请勿启动游戏…'
    Restore-RDOriginal $controller @()
    if (Get-Process WarGame3,RDController -ErrorAction SilentlyContinue) {throw '检测到游戏或控制器启动，已暂停更新。'}
    Install-RDPackage $root $stage $backup
    [void][Windows.Forms.MessageBox]::Show("已更新至 $Target，目录名不变。请重新启用 Mod。旧包备份位于 $backup",'更新完成')
    Start-Process -FilePath $controller -WorkingDirectory $root
}
function Invoke-RDUpdate {
    $root=$PSScriptRoot
    $game=$env:RD_UPDATE_GAME
    $state=$env:RD_UPDATE_STATE
    $parent=Get-Process -Id ([int]$env:RD_UPDATE_PID)
    $controller=Join-Path $root 'release\RDController.exe'
    if ($parent.Path -ne $controller) {throw '请通过控制器查找更新。'}
    $current=([xml](Get-Content -LiteralPath (Join-Path $root 'release/manifest.xml') -Raw -Encoding UTF8)).release.version
    $client=New-Object Net.WebClient
    $client.Headers['User-Agent']='RDModController'
    $client.Encoding=[Text.Encoding]::UTF8
    [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
    $release=$client.DownloadString('https://api.github.com/repos/jy19-sherryok/rd_mod/releases/latest') | ConvertFrom-Json
    $tag=$release.tag_name
    $parts=@(Get-RDParts $release)
    $version=[version]($current.Split('-')[0])
    if ($tag -eq ('RD'+$version.Major+$version.Minor+$version.Build)) {
        [void][Windows.Forms.MessageBox]::Show("已是最新版 $tag。",'红龙 Mod 控制器')
        return
    }
    $patch=Get-RDPatch $release $current
    if ($patch) {
        $size='增量包 '+[math]::Round($patch.size/1MB,2)+' MiB'
    } else {
        $sum=@($release.assets | Where-Object name -CEQ "$tag.zip.sha256")
        if ($sum.Count -ne 1) {throw '最新包未提供唯一的 SHA-256 校验文件。'}
        $size='完整包 '+[math]::Round(($parts | Measure-Object size -Sum).Sum/1GB,2)+' GiB'
    }
    if ([Windows.Forms.MessageBox]::Show("下载 $tag（$size）并更新？校验通过后将自动恢复原版，保留旧包和玩家备份。新版需重新启用。请先退出游戏。",'查找更新','YesNo','Question') -ne 'Yes') {return}
    $work=Join-Path $root ('.rd-'+[Guid]::NewGuid().ToString('N').Substring(0,12))
    [void][IO.Directory]::CreateDirectory($work)
    $zip=Join-Path $work "$tag.zip"
    $stage=Join-Path $work 'stage'
    $backup=Join-Path $work 'backup'
    if ($patch) {
        [Console]::WriteLine('正在下载并校验增量包 '+$patch.name)
        try {Receive-RDFile $client $tag $patch $zip} finally {$client.Dispose()}
        [Console]::WriteLine('正在复用旧包并逐项校验新版文件…')
        Expand-RDPatch $zip $stage $tag $current $root
    } else {
        Receive-RDFile $client $tag $sum[0] "$zip.sha256"
        $record=(Get-Content -LiteralPath "$zip.sha256" -Raw).Trim()
        if ($record -notmatch "^([a-f0-9]{64})\s+$tag\.zip$") {throw '校验记录格式无效。'}
        $expected=$Matches[1]
        $output=[IO.File]::Open($zip,'CreateNew','Write')
        try {
            foreach ($asset in $parts) {
                [Console]::WriteLine('正在下载并校验 '+$asset.name)
                $temp=Join-Path $work 'download.tmp'
                Receive-RDFile $client $tag $asset $temp
                $stream=[IO.File]::OpenRead($temp)
                try {$stream.CopyTo($output)} finally {$stream.Dispose()}
                [IO.File]::Delete($temp)
            }
        } finally {$output.Dispose();$client.Dispose()}
        if ((Get-RDHash $zip) -ne $expected) {throw '整包校验失败，已中止。'}
        [Console]::WriteLine('正在逐项校验新版文件…')
        Expand-RDPackage $zip $stage $tag $current
    }
    [IO.File]::Delete($zip)
    [Console]::WriteLine('正在备份玩家数据并恢复原版，请勿启动游戏…')
    $common=@('--game',$game,'--state',$state)
    Restore-RDOriginal $controller $common
    [Console]::WriteLine('RD_READY')
    if (!$parent.WaitForExit(30000)) {throw '旧控制器未退出，无法替换。'}
    if (Get-Process WarGame3 -ErrorAction SilentlyContinue) {throw '检测到游戏启动，已暂停替换。'}
    Install-RDPackage $root $stage $backup
    [void][Windows.Forms.MessageBox]::Show("已更新至 $tag，游戏保持原版。旧包备份位于 $backup",'更新完成')
    Start-Process -FilePath $controller -WorkingDirectory $root -ArgumentList ('--game "'+$game+'" --state "'+$state+'"')
}
if ($MyInvocation.InvocationName -ne '.') {
    Add-Type -AssemblyName System.Windows.Forms
    [Console]::OutputEncoding=New-Object Text.UTF8Encoding($false)
    try {if ($Offline) {Invoke-RDOffline} else {Invoke-RDUpdate}}
    catch {[void][Windows.Forms.MessageBox]::Show($_.Exception.Message,'更新未完成');exit 1}
}
