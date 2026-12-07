# 运行时加载器探针（自建 fork）

2026-12-06。目标：验证"不依赖 Toolkit、自己扩展运行时"这条路可行，为 Smoke Self 按钮做准备。

## 许可结论

- WGRD Mod Toolkit（`wgrd-gui.exe`）：自定义许可。Mod 归作者、可分发可出售；**工具本身保留一切权利**，只允许下载和使用官方二进制，禁止再分发、反编译、反汇编、逆向。因此不能打包进我们的发布包，也不能继续对其做二进制分析。
- Toolkit 生成的 Mod：归我们，保留 `Created with WGRD Mod Toolkit by BlackTeaRemos` 署名即可分发。
- WRG-Patcher：**Apache-2.0**，可读源码、可修改、可重新编译、可再分发（保留 LICENSE/NOTICE，标注修改）。
- `blacktearemos_extensions.dll`：作者签名扩展，正式加载器只信任其固定公钥与固定文件名，我们无权修改或伪造。
- `version_real.dll`：Windows 系统库副本，**不能随包分发**，安装时从本机复制。

## 做了什么

1. 克隆 WRG-Patcher 源码（Apache-2.0），用本机 MSVC x86 成功构建官方同等 release 配置（`version-release.dll`，512,000 B）。
2. 增加插件加载（3 个文件的小改动，见 [plugin-load.patch](../../../tools/runtime/plugin-load.patch)）：
   - 新增 `src/plugin_load.cpp`：遍历启用 Mod 目录，加载 `*.wrgp.dll`，调用 `WrgPluginInit`，写 `patcher.log` 的 `WRGPLUGIN` 日志；
   - `src/patcher.cpp` 在签名扩展加载后调用 `wrg_plugins_load()`。
3. 构建 `version-probe.dll`（514,048 B，SHA-256 `160a1e4b63cc16ce61a25668fe547d708f8c5970761d6f25792e6f6f0c7fffd1`）。
4. 写探针插件 `smoke_self_probe.wrgp.dll`（导出 `WrgPluginInit`，订阅 `WRG_EV_GAME_LOADED`，日志输出游戏模块基址），并写离线宿主 `host_test.exe` 验证插件契约：
   `init result=0 name=smoke_self_probe version=0.1 api=65536`，收到 1 次事件。
5. 把探针版本装入游戏：备份官方 `version.dll` 到 `development/build/wrg-patcher/official-version.dll`，覆盖为探针版本，插件放进 `mods/ztz85iia_model_probe/`，同步更新 `controller-data/installs/870c…/model-loader.xml` 中 `version.dll` 的哈希。

## 验证

- 构建与离线契约测试通过（如上）。
- **游戏内验证通过（2026-12-06 23:52 用户启动游戏）**：`mods/patcher.log` 出现
  `WRGPLUGIN ... result=0 name=smoke_self_probe version=0.1`，
  随后 `PLUGIN smoke_self_probe: game loaded, WarGame3 base=0x400000`；
  同一份日志里 `LOADED ... mods=1 CFW=21 CFA=10 Close=36 patches=0`，
  模型包的 5 个归档重定向（REDIRECT）与签名扩展加载都正常。
  说明自建加载器与自写插件在真实游戏里可用，且未影响现有模型 Mod。

## 回滚

把 `official-version.dll` 复制回游戏根目录改名为 `version.dll`（SHA-256 `836af52a…`），并把 `model-loader.xml` 的哈希改回该值；删除 `mods/ztz85iia_model_probe/smoke_self_probe.wrgp.dll`。

## 下一步

- 游戏内确认插件被加载（已确认，见上）。
- 烟幕链路逆向与探针 0.2：
  - RTTI 解析出 `TNetworkActionLaunchFumigene` 的 vtable `0x19A01CC`，构造/派发函数 `0xB2ED60`、`0xB36490`，调用点 `0xB23268`、`0x1309167`；
  - 探针 0.2 在两个调用点安装调用重定向，记录 `ecx` 与栈上 4 个参数后尾跳回原目标；
  - 已装入游戏（`smoke_self_probe.wrgp.dll`，SHA-256 `29ca03a7…`），等待玩家点一次烟幕（B + 选点）以采集参数。
- 采集到参数后实现"固定 20 m"：在动作创建前把目标位置替换为炮塔前向 20 m，再逐步改成无需选点的按钮。
