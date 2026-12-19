# 整合包构建与卸载回归

玩家操作见 [安装说明](FRIEND_TEST_PACKAGE.md)。此处仅供本地维护。构建读取当前游戏安装，不启动游戏，也不修改安装目录。

## 构建前

- 核对 `development/tools/controller/build_bundle.py` 中的游戏目录、安装登记、版本号和输出目录。新版本使用新的包名。保留历史分发包及其文件清单。
- 准备原版对象缓存、根目录 `release` 差分、运行时部署报告、战役构建及安装记录。主包和战役必须同时启用且与登记一致。缺少早期归档时，运行 `python development/tools/controller/historic_sources.py`，它依赖本机早期修改清单、原版缓存和 0.2.0 差分。
- 使用 Windows 64 位、Python 3.11 以上版本和 .NET Framework 编译器。保留 Python 断言。提交源码后从仓库根目录运行。

```powershell
$env:TEMP = $env:TMP = (Resolve-Path development/build/friend-package).Path
python development/tools/controller/build_bundle.py
```

## 验收

退出游戏。为每轮测试指定尚不存在的短路径，且位于 `development/build` 内。以下是 0.44.0 的回归范围。

```powershell
python development/tools/controller/verify_bundle.py `
  --fixture development/build/verify44a `
  --zip dist/RD_Mod_0.44.0_Integrated_Test.zip --historic `
  --upgrade-from development/build/friend-package/RD_Mod_0.11_EW_Test `
  --upgrade-from development/build/friend-package/RD_Mod_0.18_Integrated_Test `
  --upgrade-from development/build/friend-package/RD_Mod_0.22.3_Integrated_Test
```

核对测试目录下的 `result.json` 和 ZIP 校验值。验收覆盖包内文件、原版与 Mod 切换、旧备份不可用、旧资源残留和未知文件保护。游戏中的战役、联机和存档兼容性需另行验证。

## 保留历史识别信息

验收通过后，向 `development/mod/controller_compatibility.json` 追加本版版本号及 `release/bundle.xml` 中新增的路径与 SHA-256 组合。如根目录差分有变化，同时登记 `release/manifest.xml` 的新记录并在本地保留对应原版和修改版对象。相同路径可能有多个历史哈希，必须全部保留。下次打包时将本版加入旧包回归列表。归档、游戏文件、测试目录及本机状态均不提交。
