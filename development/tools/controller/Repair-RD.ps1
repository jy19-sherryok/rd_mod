# Generated ZIP pins the hashes of all trusted inputs. Never run the player’s
# old controller or updater. Stage a separate package beside the old one.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)

function Assert-RepairFile($file,$expected) {
    if (![IO.File]::Exists($file) -or ([IO.File]::GetAttributes($file) -band [IO.FileAttributes]::ReparsePoint) -or
        (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $expected) {
        throw ('文件缺失或校验不符，请核对下载内容。'+[IO.Path]::GetFileName($file))
    }
}
function Assert-RepairDirectory($dir) {
    if (![IO.Directory]::Exists($dir) -or ([IO.File]::GetAttributes($dir) -band [IO.FileAttributes]::ReparsePoint)) {
        throw '所选目录不存在或是目录链接，请选择实际目录。'
    }
}
function Read-RepairConfig {
    $file = Join-Path $PSScriptRoot 'repair.json'
    Assert-RepairFile $file '@@HASH@@'
    $config = Get-Content -LiteralPath $file -Raw -Encoding UTF8 | ConvertFrom-Json
    Assert-RepairFile (Join-Path $PSScriptRoot 'Update-RD.ps1') $config.updater
    Assert-RepairFile (Join-Path $PSScriptRoot ($config.tag+'.zip.index.json')) $config.index
    $probe = Join-Path $PSScriptRoot 'check'
    Assert-RepairDirectory $probe
    foreach ($entry in $config.check.PSObject.Properties) {
        Assert-RepairFile (Join-Path $probe $entry.Name) $entry.Value
    }
    return $config
}
function Select-RepairDirectory($description,$start) {
    $dialog = [Windows.Forms.FolderBrowserDialog]::new()
    try {
        $dialog.Description = $description
        $dialog.ShowNewFolderButton = $false
        if ($start) {$dialog.SelectedPath=$start}
        if ($dialog.ShowDialog() -eq 'OK') {return $dialog.SelectedPath}
    } finally {$dialog.Dispose()}
}
function Get-RepairVersion($config,$root) {
    Assert-RepairDirectory $root
    Assert-RepairDirectory (Join-Path $root 'release')
    foreach ($name in @('controller-data','controller-data\installs')) {
        $dir=Join-Path $root $name
        if (Test-Path -LiteralPath $dir) {Assert-RepairDirectory $dir}
    }
    $identity=Get-RDHash (Join-Path $root 'files.sha256.json')
    $match=@($config.old | Where-Object { $_.hashes.'files.sha256.json' -eq $identity })
    if ($match.Count -ne 1) {throw '旧包版本不在支持范围或文件清单已损坏，请选择旧控制器所在整合包的顶层目录。'}
    foreach ($entry in $match[0].hashes.PSObject.Properties) {
        Assert-RepairFile (Join-Path $root $entry.Name) $entry.Value
    }
    $version=([xml](Get-Content -LiteralPath (Join-Path $root 'release\manifest.xml') -Raw -Encoding UTF8)).release.version
    if ((Get-RDTag $version) -cne $match[0].tag) {throw '旧包版本与清单不一致。'}
    return $version
}
function Assert-RepairIdle {
    if (Get-Process -Name WarGame3,RDController -ErrorAction SilentlyContinue) {
        throw '请先完全关闭游戏和所有 Mod 控制器。'
    }
    foreach ($name in @('Local\RDModController.Main.v1','Local\RDModController.Update.v1')) {
        $idle=$false
        $check=[Threading.Mutex]::new($false,$name,[ref]$idle)
        $check.Dispose()
        if (!$idle) {throw '控制器正在运行或更新，请稍后再试。'}
    }
}
function Start-RepairedController($root,$game) {
    $exe=Join-Path $root 'release\RDController.exe'
    $process=Start-Process -FilePath $exe -WorkingDirectory $root -ArgumentList ('--game "'+$game+'"') -PassThru
    try {
        if (!$process.WaitForInputIdle(30000) -or $process.HasExited) {throw '新版控制器未能正常打开。'}
    } finally {$process.Dispose()}
}
function Invoke-RDRepair($config,$root,$game,$archive,[bool]$interactive) {
    $root=[IO.Path]::GetFullPath($root).TrimEnd('\')
    $game=[IO.Path]::GetFullPath($game).TrimEnd('\')
    $tag=$config.tag
    $parent=[IO.Path]::GetDirectoryName($root)
    $target=Join-Path $parent $tag
    Initialize-RDLog $PSScriptRoot '待核对' $tag $root $game
    $script:rdPrivatePaths+=@($parent)
    $script:rdPhase='旧包检查'
    Assert-RepairIdle
    Assert-RepairDirectory $game
    if (![IO.File]::Exists((Join-Path $game 'WarGame3.exe'))) {throw '请选择含 WarGame3.exe 的游戏目录。'}
    if (($root+'\').StartsWith($game+'\',[StringComparison]::OrdinalIgnoreCase) -or
        ($game+'\').StartsWith($root+'\',[StringComparison]::OrdinalIgnoreCase) -or
        ($game+'\').StartsWith($target+'\',[StringComparison]::OrdinalIgnoreCase)) {throw '整合包和游戏请放在各自的独立目录。'}
    $current=Get-RepairVersion $config $root
    Write-RDLog '版本核对' "当前版本 $current，目标版本 $tag"
    if (Test-Path -LiteralPath $target) {throw "同级目录已存在 $tag，请核对已有版本。工具不会覆盖已有目录。"}
    $oldArgs=@('--game',$game,'--state',(Join-Path $root 'controller-data\installs'))
    $probe=Join-Path $PSScriptRoot 'check\RDController.exe'
    $mode=Invoke-RDController $probe $oldArgs '--update-check' '只读预检' @('vanilla','mod')
    $script:rdPhase='下载与校验'
    $index=Get-Content -LiteralPath (Join-Path $PSScriptRoot "$tag.zip.index.json") -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($archive) {
        $label="使用本地 $tag.zip"
    } else {
        $parts=@(for ($n=0;$n -lt $config.parts.Count;$n++) {
            $name='{0}.zip.{1:000}' -f $tag,($n+1)
            [pscustomobject]@{name=$name;size=$config.parts[$n];browser_download_url="https://github.com/jy19-sherryok/rd_mod/releases/download/$tag/$name"}
        })
        [Console]::WriteLine('正在核对旧包，计算需要下载的文件…')
        $plan=Get-RDPlan $index $parts $tag $root
        $label='从 GitHub 下载 '+[math]::Round($plan.bytes/1MB,2)+' MiB'
    }
    if ($interactive) {
        $detail=if ($mode -eq 'vanilla') {'游戏已是原版，保留现有档案。'} else {'校验新版后将备份并恢复原版。'}
        $prompt="当前版本 $current。$label。"+[Environment]::NewLine+$detail+[Environment]::NewLine+
            "旧包保留，另建 $target。继续升级？"
        if ([Windows.Forms.MessageBox]::Show($prompt,'整合包升级修复','YesNo','Question') -ne 'Yes') {return}
    }
    $stage=Join-Path $parent ('.rd-repair-'+[Guid]::NewGuid().ToString('N').Substring(0,12))
    Write-RDLog $script:rdPhase "$label。临时目录 $stage"
    if (Test-Path -LiteralPath $stage) {throw '临时目录已被占用。'}
    if ($archive) {
        Assert-RepairFile $archive $config.archive
        Expand-RDPackage $archive $stage $tag $current
    } else {
        [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
        Expand-RDPlan $plan $parts $tag $root $stage $current
    }
    Assert-RepairIdle
    if ((Get-RepairVersion $config $root) -ne $current -or (Test-Path -LiteralPath $target)) {
        throw '下载期间目录发生变化，已停止升级。'
    }
    $controller=Join-Path $stage 'release\RDController.exe'
    Assert-RepairFile $controller $config.check.'RDController.exe'
    [Console]::WriteLine('新版文件校验通过。正在核对备份和游戏状态，请勿启动游戏…')
    Restore-RDOriginal $controller $oldArgs
    # Keep the existing state tree in place. Create fresh, checked originals
    # in the new controller's default state so future double-clicks use it.
    $newHome=Join-Path $stage 'controller-data'
    $argsNew=@('--game',$game,'--state',(Join-Path $newHome 'installs'))
    Confirm-RDOriginal $controller $argsNew
    [void](Invoke-RDController $controller $argsNew '--update-restore' '新版备份核验' @('vanilla'))
    [IO.File]::WriteAllText((Join-Path $newHome 'game.txt'),$game)
    Confirm-RDOriginal $controller $oldArgs
    Assert-RepairIdle
    $script:rdPhase='建立新版目录'
    [IO.Directory]::Move($stage,$target)
    Write-RDLog $script:rdPhase '完成，保留旧包和原状态目录。'
    $script:rdPhase='打开新版控制器'
    try {
        Start-RepairedController $target $game
    } catch {
        throw "已生成并校验 $tag，请手动双击该目录内的打开Mod控制器.cmd。$($_.Exception.Message)"
    }
    Write-RDLog $script:rdPhase '已启动。游戏保持原版。'
    if ($interactive) {
        [void][Windows.Forms.MessageBox]::Show("升级成功。今后请使用 $target 中的控制器，点击启用 Mod。旧包已保留。",'升级完成')
    }
}

if ($MyInvocation.InvocationName -ne '.') {
    Add-Type -AssemblyName System.Windows.Forms
    $fresh=$false
    $guard=[Threading.Mutex]::new($false,'Local\RDModController.UpgradeRepair.v1',[ref]$fresh)
    $ready=$false
    try {
        if (!$fresh) {throw '已有升级修复工具正在运行。'}
        $config=Read-RepairConfig
        . (Join-Path $PSScriptRoot 'Update-RD.ps1')
        $ready=$true
        $root=Select-RepairDirectory '选择旧整合包目录，里面有打开Mod控制器.cmd 和 release 文件夹。' ([IO.Path]::GetDirectoryName($PSScriptRoot))
        if (!$root) {return}
        $game=Select-RepairDirectory '选择含 WarGame3.exe 的游戏目录。' ''
        if (!$game) {return}
        $archive=Join-Path $PSScriptRoot ($config.tag+'.zip')
        if (![IO.File]::Exists($archive)) {$archive=$null}
        Invoke-RDRepair $config $root $game $archive $true
    } catch {
        $message=$_.Exception.Message
        if ($ready) {
            $message=Get-RDSafeMessage $message
            Write-RDLog $script:rdPhase "失败 $message"
            if (!$message.StartsWith($script:rdPhase)) {$message="$script:rdPhase 失败。$message"}
            $message+=" 请保留旧包。如工具目录有 update.log，也请保留。"
        }
        [Console]::Error.WriteLine($message)
        [void][Windows.Forms.MessageBox]::Show($message,'升级修复未完成','OK','Error')
        exit 1
    } finally {$guard.Dispose()}
}
