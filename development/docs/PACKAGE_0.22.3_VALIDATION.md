# 0.22.3 整合分发包验证记录

2026-12-11（America/Edmonton）。产物：`dist/RD_Mod_0.22.3_Integrated_Test.zip`。

- 包版本：`0.22.3-integrated-test`；运行时：`0.22.3-loitering-dev`；完整19组件。
- ZIP 大小：159,611,495 字节（约 152.22 MiB）。
- ZIP SHA-256：`55fcebdb44618ea5deb3f7d1ab0261922b1b80b13cc8d92a2c213635a3b9dbac`。同目录提供 `.zip.sha256` 校验文件。
- 包内17个运行时资源目标；全部按安装中的实际SHA-256打包，含 `weapon_targets.json`。
- 游戏资源采用原版差分；不附原版完整归档、原始模型、开发工具、个人卡组、备份或 Windows `version_real.dll`。系统转发库从玩家本机取得。

## 防呆升级与恢复

在独立的真实零售资源副本中执行，游戏目录路径包含空格，不启动游戏。每次检查完整原版与 Mod 文件哈希，保留独立的无关文件作隔离核验。

| 场景 | 结果 |
|---|---|
| 干净原版首次安装 → 恢复原版 → 再次安装 | 通过 |
| 当前包备份路径不可用，换用全新状态目录独立恢复 | 通过 |
| 先安装0.11，让旧包和全部旧状态路径均不可用，再用新版安装 | 通过 |
| 0.11升级后再次丢失状态，用新版独立恢复原版 | 通过 |
| 先安装0.18，让旧包和全部旧状态路径均不可用，再用新版安装 | 通过 |
| 0.18升级后再次丢失状态，用新版独立恢复原版 | 通过 |
| 安装后读取运行时版本 | 返回 `mod runtime=0.22.3-loitering-dev` |
| 新旧资源清理顺序 | 两条升级日志均先出现 `cleanup-complete`，再出现新版 `begin-mod` |
| ZIP文件集合及文件哈希 | 全部匹配 `files.sha256.json` |

旧路径在隔离副本内改名移走，保证测试时新版拿不到旧包路径或旧状态路径；开发者保留的旧版本分发产物没有删除。核验脚本首次在读取日志时遇到编码名拼写错误，修正为 `utf-8-sig` 后从已完成的0.11升级状态接续，完成剩余日志、恢复与0.18流程。安装器各次操作本身均成功。

四类 C# 回归（Restore、Bundle、Recovery、RuntimeLayer）通过，覆盖未知原版文件、未知已登记资源、Mod目录内未登记残留、错误反向补丁、原版重建校验、旧版独有资源清理、无旧包/备份升级、独立恢复与运行时元数据保留。未知文件阻止清理与注入，不通过强制删除绕过保护；正常升级先恢复原版、移除已知非原版资源，再注入。

本次弹药全组合数据回读、HJ-8/HJ-9 ABI、Hellfire动作/姿态/伤害ABI、巡飞弹策略与目标体系策略测试也通过。本机真实游戏安装没有被构建或隔离安装测试改动。

## 验收边界

这是更新分发和离线安装验证，不是新的实战或联机验收。最新0.22.3的1秒开眼/爬升中转末段规则尚待实战，联机和回放未完整验证。各机制历史实测边界见 [分发包说明](FRIEND_TEST_PACKAGE.md) 与根目录 `missile.md`。

## 开发者重建

```powershell
python development/tools/controller/build_bundle.py
python development/tools/controller/verify_bundle.py --fixture development/build/b223-new --zip dist/RD_Mod_0.22.3_Integrated_Test.zip --upgrade-from development/build/friend-package/RD_Mod_0.11_EW_Test --upgrade-from development/build/friend-package/RD_Mod_0.18_Integrated_Test
```

测试目录必须不存在且位于 `development/build` 内，使用较短路径。原始核验回执在本机 `development/build/b223a/result.json`；不进入 Git。旧版本资源身份已追加到 `controller_compatibility.json`，供下一次升级继续识别。
