# RD0563 战役入口诊断

玩家看到《未竟之事》入口变灰时，保留现场，在下次启动游戏前运行。补丁器每次启动都会重写日志。把完整 ZIP 解压到 RD0563 控制器所在目录，双击 `Check-RD0563.cmd`。也可以在其他文件夹解压，仅核对游戏安装。多份游戏并存时，可把实际游戏目录拖到 CMD 上。只需发回一份 `RD0563-*.txt`。如果方便，另附灰色位置的截图，并说明《攀登纳罗达峰》是否能选。

工具只创建本地报告，优先写在脚本旁，失败时尝试桌面和临时目录。启动器的执行策略只对该次 PowerShell 进程生效。工具不切换版本，不启动游戏，不联网，仅读取 Steam 安装路径、游戏本地安装记录、文件和加载标记。不会导出 Steam 账号、完整路径、注册表内容、日志原文或玩家档案。

## 如何判读

- 先看 `RUNNING`、`LOG` 和时间。运行路径不符或日志早于已装文件时，加载记录不一定属于本次复现。
- `exe/core/mod/base` 核对 1 个游戏主程序、3 个核心改动、38 个安装文件和 10 个额外差分源。另核对本机系统 DLL 副本。若找到控制器目录，`package` 独立核对 65 个解压文件。优先看 `RD0562`、`VANILLA`、`MISMATCH`、`MISSING` 和 `UNREADABLE` 明细。开发目录中的本地 weapon_targets.json 与正式分发包的可移植副本通常不同，检查器始终以分发包为准。
- `extra` 及大小对照只描述构建机的其他资源。Steam 接口文件差异、清单中的数字编号以及游戏中能选择某国均不能确定授权情况。
- `ORDER` 检查两个 Mod 的顺序。战役使用物理目录 131547，日志中将 131544 升为虚拟 131545 属正常。重点看 `OWNER/TIER/REVISION`、`LOADER`、`UB_NDF`、`UB_LOC`、`UB_UI` 和 `PLUGIN_ub_camera`。REDIRECT 只表示请求重定向。尚未开战时可以没有战役地图请求。简体中文的 Data.dat 可指向 Briefing/SC.dat。
- 日志只核对启动部分的前 4 MiB。报告生成成功返回 0，具体差异见报告。无游戏路径返回 2，无法写报告返回 3。

## 构建与测试

使用本机已核对的参考安装以及 RD0562、RD0563 解压包。打包器固定校验两版文件清单。输出在 `development/build/campaign-check-563`，只发其中的 ZIP，不发送构建目录。仓库内的 PS1 是模板，须先构建。

```powershell
python -B development/tools/controller/build_campaign_check.py
powershell.exe -NoProfile -ExecutionPolicy Bypass -File development/tools/controller/tests/CampaignCheckRegression.ps1
```
