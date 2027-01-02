# Windows PowerShell 5.1. Online updates run only this installed script.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$script:rdLogPath=$null
$script:rdPrivatePaths=@()
$script:rdHandoff=$false
$script:rdPhase='启动更新器'
function Get-RDSafeMessage([string]$message) {
    foreach ($dir in $script:rdPrivatePaths) {
        $message=$message -replace [Regex]::Escape($dir),'<目录>'
    }
    $message=$message -replace '((?:^|[\\/])(?:Users|Documents and Settings|userdata|RDMod-Profiles)[\\/])[^\\/\r\n"''，。\]]+','$1<用户>'
    $message=$message -replace '\b7656119[0-9]{10}\b','<SteamID>'
    return ($message -replace '[\r\n\t]+',' ').Trim()
}
function Write-RDLog($phase,$message) {
    if (!$script:rdLogPath) {return}
    # Diagnostics must not interrupt a rollback even if the disk is full.
    try {
        $entry=[DateTime]::UtcNow.ToString('o')+' ['+$phase+'] '+(Get-RDSafeMessage $message)+[Environment]::NewLine
        [IO.File]::AppendAllText($script:rdLogPath,$entry,[Text.Encoding]::UTF8)
    } catch {}
}
function Initialize-RDLog($state,$current,$tag,$root,$game) {
    $script:rdLogPath=$null
    $script:rdPrivatePaths=@(@($root,$state,$game,$env:USERPROFILE,$env:TEMP) |
        Where-Object {$_} | Sort-Object Length -Descending)
    $path=Join-Path $state 'update.log'
    [void][IO.Directory]::CreateDirectory($state)
    if (Test-Path -LiteralPath $path) {
        if ([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint) {throw '更新日志指向外部位置。'}
        if ((Get-Item -LiteralPath $path).Length -gt 2MB) {
            [IO.File]::Move($path,($path+'.'+[DateTime]::UtcNow.ToString('yyyyMMddHHmmssfffffff')))
        }
    }
    $script:rdLogPath=$path
    Write-RDLog '更新' "当前版本 $current，目标版本 $tag"
}
function Invoke-RDController($controller,$common,$command,$phase,$expected) {
    $script:rdPhase=$phase
    Write-RDLog $phase $command
    try {
        $argsList=foreach ($arg in @($common)+@($command)) {
            if (!$arg -or $arg -match '["\r\n]') {throw '控制器参数无效。'}
            '"'+($arg -replace '(\\+)$','$1$1')+'"'
        }
        $info=[Diagnostics.ProcessStartInfo]::new($controller,($argsList -join ' '))
        $info.UseShellExecute=$false
        $info.CreateNoWindow=$true
        $info.RedirectStandardOutput=$info.RedirectStandardError=$true
        $info.StandardOutputEncoding=$info.StandardErrorEncoding=[Text.Encoding]::UTF8
        $child=[Diagnostics.Process]::Start($info)
        try {
            # Capture both streams concurrently. Windows PowerShell's native
            # pipeline turns stderr into terminating errors with Stop enabled.
            $outTask=$child.StandardOutput.ReadToEndAsync()
            $errTask=$child.StandardError.ReadToEndAsync()
            $child.WaitForExit()
            $code=$child.ExitCode
            $result=$outTask.GetAwaiter().GetResult().Trim()
            $reason=$errTask.GetAwaiter().GetResult().Trim()
        } finally {$child.Dispose()}
        $detail="exit=$code stdout=[$result] stderr=[$reason]"
        if ($code -ne 0 -or $result -cnotin $expected -or $reason) {
            if (!$result -and !$reason) {$detail+=' 控制器未返回结果。'}
            throw $detail
        }
        Write-RDLog $phase $detail
        return $result
    } catch {
        $detail=Get-RDSafeMessage $_.Exception.Message
        Write-RDLog $phase "失败 $detail"
        throw "$phase 失败。$detail"
    }
}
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
# The clock runs only for network requests, never for local copies, hashing or restoration.
function New-RDTransfer([long]$total) {
    if ($total -lt 0) {throw '下载总量无效。'}
    $meter=@{total=$total;done=[long]0;clock=[Diagnostics.Stopwatch]::new();last=[long]0;buffer=(New-Object byte[] 131072)}
    [Console]::WriteLine("RD_BYTES 0 $total 0")
    return $meter
}
function Copy-RDDownload($stream,$output,[long]$expected,$meter) {
    [long]$count=0
    $meter.clock.Start()
    try {
        while (($n=$stream.Read($meter.buffer,0,$meter.buffer.Length)) -gt 0) {
            $count+=$n
            if ($count -gt $expected -or $meter.done+$n -gt $meter.total) {throw '下载量超出预期。'}
            $output.Write($meter.buffer,0,$n)
            $meter.done+=$n
            $now=$meter.clock.ElapsedMilliseconds
            if ($now-$meter.last -ge 250 -and $count -lt $expected) {
                [Console]::WriteLine("RD_BYTES $($meter.done) $($meter.total) $now")
                $meter.last=$now
            }
        }
        if ($count -ne $expected) {throw '下载不完整。'}
        $meter.last=$meter.clock.ElapsedMilliseconds
        [Console]::WriteLine("RD_BYTES $($meter.done) $($meter.total) $($meter.last)")
    } finally {$meter.clock.Stop()}
}
function Receive-RDFile($client,$tag,$asset,$file,$meter=$null) {
    $url = "https://github.com/jy19-sherryok/rd_mod/releases/download/$tag/" + $asset.name
    if ($asset.browser_download_url -cne $url -or $asset.size -le 0) {throw '下载地址或大小无效。'}
    if ($null -eq $meter) {
        # Index and checksum metadata are outside the confirmed download size.
        $client.DownloadFile($url,$file)
    } else {
        $meter.clock.Start()
        $source=$client.OpenRead($url)
        try {
            $target=[IO.File]::Open($file,'CreateNew','Write')
            try {Copy-RDDownload $source $target $asset.size $meter} finally {$target.Dispose()}
        } finally {$source.Dispose()}
        [Console]::WriteLine("正在校验并合并 $($asset.name)")
    }
    if ((Get-Item -LiteralPath $file).Length -ne $asset.size) {throw '下载不完整。'}
    if ($asset.digest -and $asset.digest -ne ('sha256:'+(Get-RDHash $file))) {throw 'GitHub 附件校验失败。'}
}
function Get-RDTag($version) {
    $v=[version]($version.Split('-')[0])
    'RD'+$v.Major+$v.Minor+$v.Build
}
function Test-RDMember($name) {
    if ($name -notmatch '^(release/([a-z0-9_.-]+/)*[a-z0-9_.-]+|[\w一-龥.-]+\.(cmd|ps1|json|txt|md))\z' -or
        $name -match '[. ](/|$)|(^|/)(con|prn|aux|nul|com\d|lpt\d)(\.|/|$)') {throw "无效的包内路径 $name"}
}
function Get-RDPlan($index,$parts,$tag,$root) {
    [long]$total=0
    foreach ($part in $parts) {
        if ($part.size -le 0) {throw '无效分卷。'}
        $total+=$part.size
    }
    if ($index.schema -ne 1 -or $index.tag -cne $tag -or $total -ne $index.bytes) {throw '更新索引与分卷不符。'}
    $seen=@{}
    [long]$bytes=0
    [long]$end=0
    foreach ($item in $index.files) {
        $name=[string]$item.name
        Test-RDMember $name
        if ($seen.ContainsKey($name) -or $item.sha256 -cnotmatch '^[a-f0-9]{64}$' -or
            [long]$item.offset -lt $end -or [long]$item.packed -le 0 -or [long]$item.length -lt 0) {throw "索引异常 $name"}
        $end=[long]$item.offset+[long]$item.packed
        if ($end -gt $total) {throw '下载范围越界。'}
        $seen[$name]=$true
        $local=Join-Path $root $name
        $reuse=[IO.File]::Exists($local) -and (Get-Item -LiteralPath $local).Length -eq $item.length -and
            (Get-RDHash $local) -eq $item.sha256
        Add-Member -InputObject $item -NotePropertyName reuse -NotePropertyValue $reuse -Force
        if (!$reuse) {$bytes+=$item.packed}
    }
    if (!$seen.ContainsKey('files.sha256.json')) {throw '缺少文件清单。'}
    [pscustomobject]@{files=$index.files;bytes=$bytes}
}
function Read-RDRange($url,[long]$start,[long]$count,[long]$size,$output,$meter=$null) {
    $request=[Net.HttpWebRequest]::Create($url)
    $request.UserAgent='RDModController'
    $last=$start+$count-1
    $request.AddRange($start,$last)
    if ($meter) {$meter.clock.Start()}
    $response=$request.GetResponse()
    try {
        if ([int]$response.StatusCode -ne 206 -or $response.Headers['Content-Range'] -ne "bytes $start-$last/$size") {
            throw '下载服务器未返回指定区间，已停止。请检查代理或手动下载完整包。'
        }
        $before=$output.Position
        if ($meter) {Copy-RDDownload $response.GetResponseStream() $output $count $meter}
        else {$response.GetResponseStream().CopyTo($output)}
        if ($output.Position-$before -ne $count) {throw '区间下载不完整。'}
    } finally {$response.Dispose()}
}
function Receive-RDMember($item,$parts,$tag,$file,$meter) {
    [long]$pos=$item.offset
    [long]$left=$item.packed
    $temp=$file+'.download'
    $packed=[IO.File]::Open($temp,'CreateNew','ReadWrite')
    try {
        foreach ($part in $parts) {
            if ($pos -ge $part.size) {$pos-=$part.size;continue}
            $n=[Math]::Min($left,([long]$part.size-$pos))
            $url="https://github.com/jy19-sherryok/rd_mod/releases/download/$tag/"+$part.name
            if ($part.browser_download_url -cne $url) {throw '异常分卷地址。'}
            Read-RDRange $url $pos $n $part.size $packed $meter
            $left-=$n
            if (!$left) {break}
            $pos=0
        }
        if ($left -or $packed.Length -ne $item.packed) {throw '文件下载不完整。'}
        [Console]::WriteLine('正在解压并校验更新文件…')
        $packed.Position=0
        $data=New-Object IO.Compression.DeflateStream($packed,[IO.Compression.CompressionMode]::Decompress)
        try {
            $output=[IO.File]::Open($file,'CreateNew','Write')
            try {$data.CopyTo($output)} finally {$output.Dispose()}
        } finally {$data.Dispose()}
    } finally {$packed.Dispose();[IO.File]::Delete($temp)}
}
function Expand-RDPlan($plan,$parts,$tag,$root,$dest,$oldVersion) {
    $meter=New-RDTransfer $plan.bytes
    $copying=$false
    $seen=@{}
    foreach ($item in $plan.files) {
        $name=$item.name
        $file=Join-Path $dest $name
        [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($file))
        if ($item.reuse) {
            if (!$copying) {[Console]::WriteLine('正在复用并校验本地文件…')}
            $copying=$true
            [IO.File]::Copy((Join-Path $root $name),$file,$false)
        } else {
            [Console]::WriteLine("正在下载 $name")
            $copying=$false
            Receive-RDMember $item $parts $tag $file $meter
        }
        if ((Get-Item -LiteralPath $file).Length -ne $item.length -or (Get-RDHash $file) -ne $item.sha256) {throw "文件校验失败 $name"}
        $seen[$name]=$item.sha256
    }
    if ($meter.done -ne $meter.total) {throw '更新文件下载总量不符。'}
    Confirm-RDPackage $dest $seen $tag $oldVersion
}
function Expand-RDPackage($zip,$dest,$tag,$oldVersion) {
    $archive=[IO.Compression.ZipFile]::OpenRead($zip)
    $seen=@{}
    try {
        foreach ($item in $archive.Entries) {
            $path=$item.FullName.Replace('\','/')
            if (!$path.StartsWith("$tag/",[StringComparison]::Ordinal) -or $path -match '[:\\]|(^|/)\.{1,2}(/|$)|[. ](/|$)|//') {throw '压缩包包含异常路径。'}
            $rel=$path.Substring($tag.Length+1)
            Test-RDMember $rel
            if ($seen.ContainsKey($rel)) {throw "重复的文件 $rel"}
            $file=Join-Path $dest $rel
            [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($file))
            [IO.Compression.ZipFileExtensions]::ExtractToFile($item,$file,$false)
            $seen[$rel]=Get-RDHash $file
        }
    } finally {$archive.Dispose()}
    Confirm-RDPackage $dest $seen $tag $oldVersion
}
function Confirm-RDPackage($dest,$seen,$tag,$oldVersion) {
    $inventory=Get-Content -LiteralPath (Join-Path $dest 'files.sha256.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $seen.Remove('files.sha256.json')
    foreach ($field in $inventory.PSObject.Properties) {
        if (!$seen.ContainsKey($field.Name) -or $seen[$field.Name] -ne $field.Value) {throw ('包内校验失败 '+$field.Name)}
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
function Install-RDPackage($root,$stage,$backup,[scriptblock]$launch=$null) {
    $script:rdPhase='替换前检查'
    $moved=@()
    $added=@()
    try {
        $items=@(Get-ChildItem -LiteralPath $stage -Force)
        $old=Get-Content -LiteralPath (Join-Path $root 'files.sha256.json') -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($item in $items) {
            $live=Join-Path $root $item.Name
            if ($item.PSIsContainer -ne ($item.Name -eq 'release') -or
                ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {throw "待安装项目异常 $($item.Name)"}
            if (Test-Path -LiteralPath $live) {
                if (([IO.File]::GetAttributes($live) -band [IO.FileAttributes]::ReparsePoint) -or
                    ($item.Name -notin @('release','files.sha256.json') -and !$old.PSObject.Properties[$item.Name])) {throw "发现同名本地文件 $live"}
            }
        }
        if ((Test-Path -LiteralPath $backup) -and (Get-ChildItem -LiteralPath $backup -Force)) {throw '旧包备份位置已被占用。'}
        [void][IO.Directory]::CreateDirectory($backup)
        $script:rdPhase='替换整合包'
        Write-RDLog $script:rdPhase "备份位置 $backup"
        foreach ($item in $items) {
            $live=Join-Path $root $item.Name
            if (Test-Path -LiteralPath $live) {
                Move-Item -LiteralPath $live -Destination (Join-Path $backup $item.Name) -ErrorAction Stop
                $moved+=$item.Name
            }
            Move-Item -LiteralPath $item.FullName -Destination $live -ErrorAction Stop
            $added+=$item.Name
        }
        Write-RDLog $script:rdPhase "完成 $($added.Count) 项"
        if ($launch) {
            $script:rdPhase='启动新版控制器'
            & $launch
            Write-RDLog $script:rdPhase '已启动'
        }
    } catch {
        $detail=Get-RDSafeMessage $_.Exception.Message
        Write-RDLog $script:rdPhase "失败 $detail"
        $rollback='旧包未改动。'
        if ($added.Count -or $moved.Count) {
            $errors=@()
            foreach ($name in $added) {
                try {Move-Item -LiteralPath (Join-Path $root $name) -Destination (Join-Path $stage $name) -ErrorAction Stop}
                catch {$errors+=$_.Exception.Message}
            }
            foreach ($name in $moved) {
                try {
                    $live=Join-Path $root $name
                    if (Test-Path -LiteralPath $live) {throw "文件仍被占用 $name"}
                    Move-Item -LiteralPath (Join-Path $backup $name) -Destination $live -ErrorAction Stop
                } catch {$errors+=$_.Exception.Message}
            }
            $rollback=if ($errors.Count) {
                '旧包回滚未完成，请保留备份。'+(Get-RDSafeMessage ($errors -join ' / '))
            } else {'旧包已回滚。'}
        }
        Write-RDLog '回滚' $rollback
        throw "$script:rdPhase 失败。$detail $rollback"
    }
}
function Confirm-RDGameClosed {
    if (Get-Process WarGame3 -ErrorAction SilentlyContinue) {throw '请先退出游戏。'}
}
function Confirm-RDOriginal($controller,$common) {
    Confirm-RDGameClosed
    [void](Invoke-RDController $controller $common '--update-check' '原版状态复核' @('vanilla'))
}
function Restore-RDOriginal($controller,$common) {
    Confirm-RDGameClosed
    $mode=Invoke-RDController $controller $common '--update-check' '原版与档案预检' @('vanilla','mod')
    $step=if ($mode -ceq 'vanilla') {'原版备份核验'} else {'恢复原版'}
    # The controller checks again under the switch lock. Clean installations
    # still need backups, but no game or Steam profile switch.
    [void](Invoke-RDController $controller $common '--update-restore' $step @('vanilla'))
    Confirm-RDOriginal $controller $common
}
function Invoke-RDUpdate {
    $root=$PSScriptRoot
    $game=$env:RD_UPDATE_GAME
    $state=$env:RD_UPDATE_STATE
    $parent=Get-Process -Id ([int]$env:RD_UPDATE_PID)
    $controller=Join-Path $root 'release\RDController.exe'
    if ($parent.Path -ne $controller) {throw '请通过控制器查找更新。'}
    $current=([xml](Get-Content -LiteralPath (Join-Path $root 'release/manifest.xml') -Raw -Encoding UTF8)).release.version
    Initialize-RDLog $state $current 'GitHub latest' $root $game
    $script:rdPhase='查询发布版本'
    $client=New-Object Net.WebClient
    $client.Headers['User-Agent']='RDModController'
    $client.Encoding=[Text.Encoding]::UTF8
    [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
    $release=$client.DownloadString('https://api.github.com/repos/jy19-sherryok/rd_mod/releases/latest') | ConvertFrom-Json
    $tag=$release.tag_name
    $parts=@(Get-RDParts $release)
    Write-RDLog $script:rdPhase "目标版本 $tag"
    $version=[version]($current.Split('-')[0])
    if ($tag -eq ('RD'+$version.Major+$version.Minor+$version.Build)) {
        [void][Windows.Forms.MessageBox]::Show("已是最新版 $tag。",'红龙 Mod 控制器')
        return
    }
    $script:rdPhase='校验更新索引'
    $indices=@($release.assets | Where-Object name -CEQ "$tag.zip.index.json")
    $plan=$null
    if ($indices.Count) {
        if ($indices.Count -ne 1 -or $indices[0].digest -cnotmatch '^sha256:[a-f0-9]{64}$' -or $indices[0].size -gt 4MB) {throw '更新索引校验信息无效。'}
        $indexFile=[IO.Path]::GetTempFileName()
        try {
            Receive-RDFile $client $tag $indices[0] $indexFile
            [Console]::WriteLine('正在检查本地文件，计算下载量…')
            $index=Get-Content -LiteralPath $indexFile -Raw -Encoding UTF8 | ConvertFrom-Json
            $plan=Get-RDPlan $index $parts $tag $root
        } finally {[IO.File]::Delete($indexFile)}
        $size='按需下载 '+[math]::Round($plan.bytes/1MB,2)+' MiB'
    } else {
        $sum=@($release.assets | Where-Object name -CEQ "$tag.zip.sha256")
        if ($sum.Count -ne 1) {throw '最新包未提供唯一的 SHA-256 校验文件。'}
        $size='完整包 '+[math]::Round(($parts | Measure-Object size -Sum).Sum/1GB,2)+' GiB'
    }
    if ([Windows.Forms.MessageBox]::Show("下载 $tag（$size）并更新？校验通过后将自动恢复原版，保留旧包和玩家备份。新版需重新启用。请先退出游戏。",'查找更新','YesNo','Question') -ne 'Yes') {return}
    $script:rdPhase='下载与校验'
    Write-RDLog $script:rdPhase "$tag $size"
    $work=Join-Path $root ('.rd-'+[Guid]::NewGuid().ToString('N').Substring(0,12))
    [void][IO.Directory]::CreateDirectory($work)
    $zip=Join-Path $work "$tag.zip"
    $stage=Join-Path $work 'stage'
    $backup=Join-Path $work 'backup'
    if ($plan) {
        $client.Dispose()
        Expand-RDPlan $plan $parts $tag $root $stage $current
    } else {
        Receive-RDFile $client $tag $sum[0] "$zip.sha256"
        $record=(Get-Content -LiteralPath "$zip.sha256" -Raw).Trim()
        if ($record -notmatch "^([a-f0-9]{64})\s+$tag\.zip$") {throw '校验记录格式无效。'}
        $expected=$Matches[1]
        $meter=New-RDTransfer ($parts | Measure-Object size -Sum).Sum
        $output=[IO.File]::Open($zip,'CreateNew','Write')
        try {
            foreach ($asset in $parts) {
                [Console]::WriteLine('正在下载 '+$asset.name)
                $temp=Join-Path $work 'download.tmp'
                Receive-RDFile $client $tag $asset $temp $meter
                $stream=[IO.File]::OpenRead($temp)
                try {$stream.CopyTo($output)} finally {$stream.Dispose()}
                [IO.File]::Delete($temp)
            }
        } finally {$output.Dispose();$client.Dispose()}
        if ($meter.done -ne $meter.total) {throw '分卷下载总量不符。'}
        [Console]::WriteLine('正在校验完整压缩包…')
        if ((Get-RDHash $zip) -ne $expected) {throw '整包校验失败，已中止。'}
        [Console]::WriteLine('正在逐项校验新版文件…')
        Expand-RDPackage $zip $stage $tag $current
    }
    [IO.File]::Delete($zip)
    Write-RDLog $script:rdPhase '新版整合包校验通过'
    [Console]::WriteLine('正在备份玩家数据并恢复原版，请勿启动游戏…')
    $common=@('--game',$game,'--state',$state)
    Restore-RDOriginal $controller $common
    $script:rdPhase='等待旧控制器退出'
    $script:rdHandoff=$true
    [Console]::WriteLine('RD_READY')
    if (!$parent.WaitForExit(30000)) {throw '旧控制器未退出，无法替换。'}
    Confirm-RDOriginal $controller $common
    Install-RDPackage $root $stage $backup {
        $gate.Dispose()
        $child=Start-Process -FilePath $controller -WorkingDirectory $root -ArgumentList ('--game "'+$game+'" --state "'+$state+'"') -PassThru -ErrorAction Stop
        try {
            if ($child.WaitForExit(1000) -and $child.ExitCode) {throw "控制器启动失败，退出码 $($child.ExitCode)"}
        } finally {$child.Dispose()}
    }
    [void][Windows.Forms.MessageBox]::Show("已更新至 $tag，游戏保持原版。旧包备份位于 $backup",'更新完成')
}
if ($MyInvocation.InvocationName -ne '.') {
    Add-Type -AssemblyName System.Windows.Forms
    [Console]::OutputEncoding=New-Object Text.UTF8Encoding($false)
    $fresh=$false
    $gate=[Threading.Mutex]::new($false,'Local\RDModController.Update.v1',[ref]$fresh)
    try {
        if (!$fresh) {throw '已有更新正在进行。'}
        Invoke-RDUpdate
    }
    catch {
        $detail=Get-RDSafeMessage $_.Exception.Message
        if (!$detail.StartsWith($script:rdPhase)) {$detail="$script:rdPhase 失败。$detail"}
        Write-RDLog '更新未完成' $detail
        if ($script:rdHandoff) {[void][Windows.Forms.MessageBox]::Show($detail,'更新未完成')}
        else {[Console]::Error.WriteLine($detail)}
        exit 1
    }
    finally {$gate.Dispose()}
}
