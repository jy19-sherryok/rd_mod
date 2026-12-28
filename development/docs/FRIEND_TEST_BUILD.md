# 整合包构建与卸载回归

玩家操作见 [安装说明](FRIEND_TEST_PACKAGE.md)。此处仅供本地维护。构建读取当前游戏安装，不启动游戏，也不修改安装目录。

## 构建前

- 核对 `development/tools/controller/build_bundle.py` 中的游戏目录、安装登记、版本号和输出目录。新版本使用新的包名。保留历史分发包及其文件清单。
- 准备原版对象缓存、根目录 `release` 差分、运行时部署报告、战役构建及安装记录。主包和战役必须同时启用且与登记一致。缺少早期归档时，运行 `python development/tools/controller/historic_sources.py`，它依赖本机早期修改清单、原版缓存和 0.2.0 差分。
- RD050 直接读取已部署且已核验的 0.50.0-chi。打包前执行 `python development/tools/runtime/weapon_targets/seal.py --check`。保留 RD049 发布清单作为升级参照，核对 0.50 的主表和战役覆盖均已更新，核对联机插件与安装登记相同。避免手动叠加旧插件。
- 使用 Windows 64 位、Python 3.11 以上版本和 .NET Framework 编译器。保留 Python 断言。提交源码后从仓库根目录运行。

```powershell
$env:TEMP = $env:TMP = (Resolve-Path development/build/friend-package).Path
python development/tools/controller/build_bundle.py
```

## 验收

RD0556 以 RD0542 为升级参照，使用最新部署记录及指挥占区修复后的主表摘要。超过 2 GiB 的 ZIP 按 300 MiB 分卷，发布所有分卷、完整 ZIP 的 SHA-256 和首装脚本。保留本地完整 ZIP 用于回归。

退出游戏。为每轮测试指定尚不存在的短路径，且位于 `development/build` 内。以下命令覆盖完整的旧包回归范围。

```powershell
python development/tools/controller/verify_bundle.py `
  --fixture development/build/v556 `
  --zip dist/RD0556.zip --historic `
  --upgrade-from development/build/friend-package/RD_Mod_0.11_EW_Test `
  --upgrade-from development/build/friend-package/RD_Mod_0.18_Integrated_Test `
  --upgrade-from development/build/friend-package/RD_Mod_0.22.3_Integrated_Test `
  --upgrade-from development/build/friend-package/RD044 `
  --upgrade-from development/build/friend-package/RD045 `
  --upgrade-from development/build/friend-package/RD049 `
  --upgrade-from development/build/friend-package/RD050 `
  --upgrade-from development/build/friend-package/RD0542
powershell.exe -NoProfile -ExecutionPolicy Bypass -File development/tools/controller/tests/UpdaterRegression.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File development/tools/controller/tests/CollectLogsRegression.ps1
```

核对测试目录下的 `result.json` 和 ZIP 校验值。验收覆盖包内文件、原版与 Mod 切换、旧备份不可用、旧资源残留和未知文件保护。游戏中的战役、联机和存档兼容性需另行验证。

另在隔离副本中准备 RD044 加独立 MP045 补丁的已安装文件，保留 RD044 的可移植说明。从空白控制器目录检查旧版识别、自动卸载和启用。把已保存的插件日志放到副本的 `mods/patcher.log`，运行包内的“收集联机日志.cmd”。核对 32 项资源匹配、原始日志字节一致、未包含转储或旧控制器详情，再用 `development/tools/audit/compare_steps.py` 对照日志。完整诊断另行运行 `Collect-Logs.ps1`，其中可能含转储及本机目录信息。

## 保留历史识别信息

验收通过后，向 `development/mod/controller_compatibility.json` 追加本版版本号及 `release/bundle.xml` 中新增的路径与 SHA-256 组合。如根目录差分有变化，同时登记 `release/manifest.xml` 的新记录并在本地保留对应原版和修改版对象。相同路径可能有多个历史哈希，必须全部保留。下次打包时将本版加入旧包回归列表。归档、游戏文件、测试目录及本机状态均不提交。
