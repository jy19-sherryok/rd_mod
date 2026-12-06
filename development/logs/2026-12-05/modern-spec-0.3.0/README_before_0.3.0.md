# 战争游戏：红龙 Mod 控制器

当前发布版 **0.2.0** 已通过控制器注入本机游戏，保持 Mod 启用。本轮只完成文件校验，未启动游戏，游戏内效果等待用户检查。

双击 [RDController.exe](release/RDController.exe)，点击 **恢复原版** 或 **启用 Mod** 切换。切换前退出游戏。分发时保留完整 `release/` 文件夹，玩家无需安装 Python。

| 单位 | 当前修改 |
|---|---|
| ZTZ-85-III | 主炮穿甲弹、榴弹均为 15 发/分钟，地面及对舰射程 2625 米；单位卡图片为 ZTZ-100 |
| PHL-81 | 价格 300；独立复制的 ATACMS/M39 弹药，每轮一枚；瞄准 2 秒，初速 10 倍，伤害、压制及 pinned 半径 3 倍；单位卡图片为东风-17 |

PHL-81 接入原版 ATACMS 导弹特效，其他弹药参数沿用原 ATACMS，包括 8400 米最小射程和 240 秒齐射间隔。两辆车保留原名称和三维模型。0.1.1 的中国单位加价、名称后缀示例已移至 `development/mod/samples/`，当前包不启用这些示例。

## 文件结构

| 位置 | 用途 |
|---|---|
| [development/mod/unit_changes.csv](development/mod/unit_changes.csv) | 单位级数值和名称修改；当前为 PHL-81 价格 |
| [development/mod/combat_changes.json](development/mod/combat_changes.json) | 武器参数、独立弹药、特效引用及贴图修改 |
| [development/mod/assets](development/mod/assets/) | 下载原图及来源说明 |
| [development/tools/controller](development/tools/controller/) | 控制器源码、NDF/EDAT 写入、BC1 贴图编码、差分打包 |
| [development/baseline/131544](development/baseline/131544/) | 原版 SQLite、CSV、报告及工作 ZIP |
| [development/tools/audit](development/tools/audit/) | 原版数据提取和引用查询 |
| `development/build/controller/` | 可重建的资源包、贴图预览和中间文件 |
| [release](release/) | 控制器、差分、哈希清单、修改清单及图片来源 |

重建需要 Python 3.11、Pillow、Windows MSDelta、系统 .NET Framework 编译器，以及原版状态的游戏资源。默认自动定位 Steam 游戏，可用 `WGRD_GAME_DIR` 指定目录。

```powershell
python development/tools/controller/build_release.py
```

构建时自动回读 NDF 和贴图、核对其他对象及归档成员。大于 32 MiB 的资源使用 `RDSPLT1` 差分，其余使用 MSDelta；控制器负责两种格式，并在替换前后检查完整资源 SHA-256。

旧 `verify_release.py` 包含反复切换、故障恢复和旧名称样例专项检查，本轮未运行，其样例验证逻辑尚未扩展到当前武器和图片配方。

## 游戏本体修改记录

基线为 Steam Build `15652829` / NDF `131544`。本次替换两份文件：

| 游戏相对路径 | 修改内容 |
|---|---|
| `Data/WarGame/PC/131544/NDF_Win.dat` | `everything.ndfbin`：主炮参数、价格、独立弹药及 PHL-81 武器/特效引用 |
| `Data/WarGame/PC/116084/130278/ZZ_4.dat` | `commoninterface.ppk` 内 PHL-81、ZTZ-85-III 两张单位卡 |

[manifest.xml](release/manifest.xml) 记录原版/Mod/差分的完整哈希；[changes.csv](release/changes.csv) 记录 24 项修改。实际注入、字段和备份详情见 [本次记录](development/logs/2026-12-05/two-unit-trial-0.2.0/NOTES.md)。

控制器在 `%LOCALAPPDATA%/RDModController/installs/` 按安装隔离保存原版与 Mod 副本、发布清单及事务日志。切换先校验临时文件，再替换游戏文件；写入失败回滚，未知版本停止写入。后续模型、UI、地图资源可继续接入同一发布清单。

先前游戏启动、名称修改及战斗验证保存在 [0.1.1 历史说明](development/logs/2026-12-05/README_v0.1.1.md)，不代表本次版本已通过游戏运行验证。
