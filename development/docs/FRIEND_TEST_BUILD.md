# 整合包构建与卸载回归

玩家操作见 [安装说明](FRIEND_TEST_PACKAGE.md)。此处仅供本地维护。构建读取当前游戏安装，不启动游戏，也不修改安装目录。

## RD0567 升级修复与回归

**已随 RD0567 发布。** RD0563 玩家在下载和新版文件校验完成后看到“恢复原版未成功，保留当前包”。用控制器和清单的 SHA-256 确认实际版本，原地升级会保留更早的目录名。玩家报告中的时间均为 UTC。

- 2026-12-31 14:07，恢复到 `ZZ_Win.dat` 的替换意图后回滚。没有记录具体系统错误。14:08 重试，三份原版文件替换并提交成功，14:09 完成 37 项已登记资源的清理。
- 2027-01-02 03:36，启动诊断为 `vanilla`，三份原版备份校验通过，控制器仍是 RD0563。所附切换记录止于上述清理完成事件。不能把此前的回滚当成这次更新的根因。诊断不验证 Steam 档案槽位，切换记录不包含本次异常。

RD0567 已完成以下项目。

- [x] 在 [更新脚本](../tools/controller/Update-RD.ps1) 的 `Restore-RDOriginal` 和 [控制器](../tools/controller/Controller.cs) 的 `CheckUpdate` 中区分恢复、状态复核与替换失败。分别读取退出码、标准输出和标准错误，保留原始错误和阶段，避免第二个笼统的网络提示。记录实际版本、UTC、关键步骤和回滚结果，诊断默认隐去账号和个人目录。
- [x] 已是原版时先只读检查游戏状态、残留、未完成事务和档案一致性。确认安全后避免重复切换或重建玩家档案，保留备份和替换前复核。档案冲突、未完成切换、未知文件或校验失败时保留现场并说明原因，不能只凭 `vanilla` 跳过保护。
- [x] 在隔离副本中补齐 [更新回归](../tools/controller/tests/UpdaterRegression.ps1) 和 [档案回归](../tools/controller/tests/ProfileRegression.cs)。覆盖已是原版、正常卸载、文件占用后回滚重试、档案冲突、子进程报错或输出为空、状态复核失败。验证失败时旧包保留、档案未被误换、原因可查，成功时再替换并启动新版。
- [x] 用 RD0563 和 RD0566 的原始更新器分别验证升级路径。首次升级执行的是旧包脚本，新版脚本尚未生效。随 Release 提供旧版卡在恢复阶段时的手动升级与诊断说明，保留 `controller-data` 和 `RDMod-Profiles`。另测新版自身的更新流程。
- [x] [独立升级修复工具](../tools/controller/UpgradeRepair.md)。提供单独下载的工具、SHA-256 和中文使用说明，在发布页标明适用于旧控制器卡在恢复阶段的用户。无需经旧版“查找更新”启动，也不依赖已安装的新版控制器。与重置游戏的独立恢复工具分开，保留旧包、`controller-data`、`RDMod-Profiles`、卡组、存档及录像。
- [x] 在隔离副本中用该工具验证 RD0563 和 RD0566 升至当次发布版，覆盖游戏已是原版、Mod 仍启用、旧恢复未完成、档案冲突及校验失败。检查能诊断、能安全中止或回滚、成功后能打开新版控制器。草稿核对附件摘要，发布后从公开下载地址复核工具与校验文件。

### RD0567 验证记录

实包版本为 0.56.7-integrated-test，保留 0.55.6-cn-lift 运行扩展标识。完整 ZIP 的 SHA-256 为 `35405d3edc67db4d1e05bab7c2815c30dce20e2ec067b2c14bf4795d45172a92`。独立升级工具的 SHA-256 为 `fb71f0a6ce8590519f437a0ea52ff277abe7bd7e75c3b1b13beab1a50a6efedb`。

- Windows 控制器六组回归、更新器和日志收集测试通过。正式控制器在隔离安装中完成启用、恢复、无备份恢复及 RD0566 的旧包不可用升级。验证安装副本里的战术与战役单位表、四份骨架、武器事件和运行插件目标表。
- 用 RD0560 至 RD0566 原始更新脚本的分卷、增量和替换函数测试，保留旧程序备份、模拟存档和控制器状态。首装脚本在空目录合并、解压并逐项校验。
- 独立工具用 RD0563、RD0566 各自的原始清单和控制器准备副本，覆盖已是原版、旧 Mod 已启用、未完成事务、无法确认档案归属和坏包。已核对两版升级后的旧目录、新目录、原版备份及新窗口启动。Steam 档案槽冲突使用模拟档案验证。没有操作真实 Steam 账号。
- 旧版第一次升级仍执行旧脚本。游戏已是原版时，旧脚本仍可能在恢复阶段停止，遇到这种情况可改用发布附件内的独立工具。
- 公开发布后核对 [RD0567](https://github.com/jy19-sherryok/rd_mod/releases/tag/RD0567) 全部 13 项附件的大小和 SHA-256。完整下载首装脚本、索引、独立工具和两份校验文件，逐卷检查八个分卷的首段与长度。用 RD0566 原始更新脚本的下载和解包函数从公开地址获取 394,372,784 字节，复用 46 个文件，重建后 65 个文件逐项校验通过。
- 本次验证使用隔离副本，尚未进行局内画面、旧档或多人同步复测。

在基线未更新前，完成整包后可用以下命令重新构建并测试独立工具。运行时请退出游戏和控制器，避开其他整包回归使用的单实例锁。

```powershell
python development/tools/controller/build_upgrade_repair.py --tag RD0567
python development/tools/controller/tests/verify_upgrade_repair.py --tag RD0567
```

## 构建前

- 核对 `development/tools/controller/build_bundle.py` 中的游戏目录、安装登记、版本号和输出目录。新版本使用新的包名。保留历史分发包及其文件清单。
- 准备原版对象缓存、根目录 `release` 差分、运行时部署报告、战役构建及安装记录。主包和战役必须同时启用且与登记一致。缺少早期归档时，运行 `python development/tools/controller/historic_sources.py`，它依赖本机早期修改清单、原版缓存和 0.2.0 差分。
- RD0567 以 RD0566 的已核验安装为底，叠加 small-arms 阶段固定摘要的十项输入。下一版请先核对基线、部署登记和覆盖表，单独读取安装目录会遗漏 RD0567 修复。打包前按[立绘回读说明](SPECIAL_PORTRAITS.md)核对主包和战役图集，分别核对主包和战役的单位表、图集、海空入口、两份骨架资源及两个运行插件。使用含签名扩展的加载环境复核高级命令栏兼容性，详见[舰艇航行避让](NAVAL_DEFENCE.md#舰艇航行避让)。核对战役插件中的纯空中通路箭头过滤，并确认战役 DataMap.dat 与 RD0565 一致。旧的基础构建目录不含后续全部覆盖。
- 常规升级测试从 RD0560 起。更早的完整包与解压副本可以离线归档。保留历史文件身份、原版对象、恢复差分和 historic 目录。独立恢复工具仍使用 RD0558/release 的 bundle.xml、recovery.xml 和 recovery.xml 引用的反向差分。
- 使用 Windows 64 位、Python 3.11 以上版本和 .NET Framework 编译器。保留 Python 断言。提交源码后从仓库根目录运行。

```powershell
$env:TEMP = $env:TMP = (Resolve-Path development/build/friend-package).Path
python development/tools/controller/build_bundle.py --name RD0568 --version 0.56.8-integrated-test
```

## 验收

以 RD0567 为后续升级回归基准。示例使用下一个本地构建号 RD0568。保留 RD0567 目录和完整 ZIP，固定核对 bundle.xml、files.sha256.json、更新脚本、游戏版本和资源路径。沿用已有插件和兵牌表时核对实际文件哈希。更早的历史文件身份和原版恢复数据仍保留。超过 2 GiB 的 ZIP 按 300 MiB 分卷，发布所有分卷、完整 ZIP 的 SHA-256、首装脚本和 .zip.index.json 索引。本地保留完整 ZIP 用于回归。

退出游戏。为每轮测试指定尚不存在的短路径，且位于 `development/build` 内。使用 RD0567 自带的更新脚本验证索引、分段下载、文件复用及全部文件哈希。正式控制器在独立副本中验证升级和恢复。测试新版本时省略 --upgrade-from 默认使用 RD0567，后续可再指定上一版。首装另行验证合卷和解压。

```powershell
python development/tools/controller/verify_bundle.py `
  --fixture development/build/v568 `
  --zip dist/RD0568.zip `
  --upgrade-from development/build/friend-package/RD0567
powershell.exe -NoProfile -ExecutionPolicy Bypass -File development/tools/controller/tests/UpdaterRegression.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File development/tools/controller/tests/CollectLogsRegression.ps1
```

核对测试目录下的 `result.json` 和 ZIP 校验值。验收覆盖包内文件、原版与 Mod 切换、旧备份不可用、旧资源残留和未知文件保护。游戏中的战役、联机和存档兼容性需另行验证。

排查早期版本问题时，可另在隔离副本中准备 RD044 加独立 MP045 补丁的已安装文件，保留 RD044 的可移植说明。从空白控制器目录检查旧版识别、自动卸载和启用。把已保存的插件日志放到副本的 `mods/patcher.log`，运行包内的“收集联机日志.cmd”。核对 32 项资源匹配、原始日志字节一致、未包含转储或旧控制器详情，再用 `development/tools/audit/compare_steps.py` 对照日志。完整诊断另行运行 `Collect-Logs.ps1`，其中可能含转储及本机目录信息。

## 保留历史识别信息

验收通过后，向 `development/mod/controller_compatibility.json` 追加本版版本号及 `release/bundle.xml` 中新增的路径与 SHA-256 组合。如根目录差分有变化，同时登记 `release/manifest.xml` 的新记录并在本地保留对应原版和修改版对象。相同路径可能有多个历史哈希，必须全部保留。常规验证以 RD0567 为基准。归档、游戏文件、测试目录及本机状态均不提交。
