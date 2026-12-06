# 战争游戏：红龙 · 单机 Mod 工作区

## 使用控制器 0.1.1

退出游戏，双击 [RDController.exe](release/RDController.exe)。窗口显示游戏位置和当前状态。点击 **启用 Mod** 后照常启动游戏。退出游戏后，在同一位置点击 **恢复原版**。如果有多个安装，可点 **选择目录** 指定包含 `WarGame3.exe` 的文件夹。分发时复制整个 `release/` 目录。

首版附带一组可替换的测试规则。原版库中 103 条满足中国、显示于菜单、具有兵种分类这三个条件的单位记录，部署价格 `ProductionPrice[0]` 增加 5 点。其中 102 个单位的名称末尾增加 ` [RD]`，同步军械库、购买菜单和地图标签。FOB 的地图标签由 23 国共用，本配置保留其名称。游戏内已确认中国 BM-24 显示为 **BM-24 [RD]**、**55 点**，部署扣除 55 点，战场标签同步显示新名，并完成一轮对地射击。测试使用本机英文界面和本地遭遇战。

本机游戏已在测试后恢复原版。重新启动后确认 BM-24 恢复原名和 50 点价格，两份目标资源包均与原版 SHA-256 一致。实际安装的验收记录见 [game-verification.json](development/logs/2026-12-05/game-verification.json)，逐次文件替换记录见 [controller-history.xmls](development/logs/2026-12-05/controller-history.xmls)。日志目录也保存了此次先后测试的两个发布清单及对应字段修改表。

## 目录

| 位置 | 内容和用途 |
|---|---|
| [development/baseline/131544](development/baseline/131544/) | 已核验的原版快照。SQLite 供关联查询，五张 CSV 供筛选，原始 ZIP 保存同一组文件。 |
| [development/references](development/references/) | 佩里级军械库面板的截图链接。对应单位 ID 为 20275，可用于核对界面显示。 |
| [development/tools/audit](development/tools/audit/) | 原版容器、NDF 和美式英语词典的读取工具，以及 SQLite 提取和工作包打包脚本。 |
| [development/mod/unit_changes.csv](development/mod/unit_changes.csv) | 可编辑的批量修改表。每行指定单位、字段、数组下标、原值和新值。 |
| [development/tools/controller](development/tools/controller/) | Windows 控制器源码、资源写回器、补丁生成和验收脚本。 |
| `development/build/audit-131544/` | 重新提取时自动生成的 SQLite 和工作 ZIP。可独立重建。 |
| [release](release/) | 独立运行的 Windows x64 控制器、两个差分补丁、哈希清单、逐单位修改表。玩家端无需安装 Python。 |

## 原版底稿

本机 Steam Build 为 `15652829`。资源包 `Data/WarGame/PC/131544/NDF_Win.dat` 的 SHA-256 为 `172e481d80b4e07c057b43b758191e389e5f79b34d0e566357f768a1e2be151b`。数据库中的对象 ID 以该版资源为准。

| 开发方向 | 已有资料 | 待验证的游戏环节 |
|---|---|---|
| 单位名称、数据 | `Units.csv` 收录 2,227 条有兵种分类的记录，含教学和变体。SQLite 的 `units` 保留全部 4,845 条单位描述。控制器已实现名称和数值写回，完成文件级回读及军械库、遭遇战验收。 | 其他语言的文字资源已逐项回读，实际字体显示仍需在对应语言客户端核对。 |
| 技能、战斗机制 | `modules` 可按单位查找现有的烟幕、补给、运输、侦察等模块。`Loadouts.csv` 有 4,986 条挂载，`Ammunition.csv` 有 2,092 条弹药定义，`Sensors.csv` 有 15,642 条侦察字段记录。 | 在具体单位上测试模块复用。改动共享对象前，查询引用同一对象的其他单位。 |
| 新模型 | `modules` 已记录单位的 `ApparenceModel`、`TurretSkeleton` 等引用，可定位参照单位。 | 仍需验证模型导入、材质和游戏内显示。 |
| UI | [基线报告](development/baseline/131544/RedDragon_Baseline.md)记录了佩里级面板三栏武器与四项实际挂载的对应关系。 | 仍需定位界面资源，并验证控件或布局能否修改。 |
| 地图区域和点位 | 现有工作包集中于单位与战斗数据，尚未提取地图区域。 | 先在一张图上定位区域和点位记录，验证编辑后可进入遭遇战，全程保留原地形文件。 |

`Comparisons.csv` 收录 14 条现实数据对照；游戏字段、面板实测、公式换算和玩家观察的证据范围见基线报告。编辑 Mod 时，应使用对应资源包中的对象或词典作为写回目标。SQLite 和 CSV 用于查询、比较和验收。

## 重建原版数据

在项目根目录使用 PowerShell 和 Python 3.11 执行。脚本默认读取本机 Steam 安装路径，其他位置可设置环境变量 `WGRD_GAME_DIR` 指向游戏根目录。

```powershell
foreach ($stage in 'build', 'references', 'channels', 'package') {
    python "development/tools/audit/$stage.py"
    if ($LASTEXITCODE -ne 0) { throw "$stage failed" }
}
```

四步依次提取单位和模块、写入来源与参照、补齐侦察等字段、校验并导出工作包。`package.py` 取用已归档的报告文本，重新生成数据库对应的五张 CSV。本机从空输出目录重建后，ZIP 内七个文件分别与原始快照逐字节一致。

## 对游戏本体的修改与记录

| 游戏相对路径 | 启用时写入的内容 |
|---|---|
| `Data/WarGame/PC/131544/NDF_Win.dat` | 修改 103 个单位的价格、其中 102 个单位的菜单名称标识，同步 204 个 `TypeUnit` 默认或条件模块，以及 102 个编队 `Label.CompanyName`。共 409 个对象发生变化。其余 NDF 对象与原版逐字节相同。 |
| `Data/WarGame/PC/130278/131544/ZZ_Win.dat` | 在 12 份 `unites.dic` 中各加入 102 个独立名称，并补充字符表。覆盖安装包提供的 11 个语言目录（包括 `us`、繁体中文 `tc`）及开发目录 `dev`。 |

两个容器的成员索引、偏移和校验随内容更新。[manifest.xml](release/manifest.xml) 记录每份容器启用前后的完整 SHA-256、补丁校验值和目标 Build。[changes.csv](release/changes.csv) 记录单位 ID、字段、下标、语言、原值和新值。筛选 `field=display_name` 及 `language=tc` 可逐项查看繁体中文名称。

玩家点击切换后，控制器将备份、事务记录和当次使用的发布清单保存在 `%LOCALAPPDATA%\RDModController\installs\<安装标识>\`。界面的 **切换记录** 可以打开该目录。`history.xmls` 每行记录一个事件，包括 UTC 时间、事务号、实际游戏路径、清单识别码、文件相对路径及修改前后哈希。`releases/<清单识别码>/` 保存该次使用的字段对照表和版本清单。

控制器先校验所有目标和备份，再逐文件原子替换。普通写入错误会触发整批回滚。进程突然退出后，界面会显示中断状态，点击 **修复并恢复原版** 可恢复。控制器遇到不匹配的文件版本时停止写入。更新发布包前，先用当前控制器恢复原版。

## 开发和验证

在 [unit_changes.csv](development/mod/unit_changes.csv) 中，`NameInMenuToken` 的新值可以是完整名称或包含 `{name}` 的模板，模板引用对应词典的原名。数值规则支持单位对象中已有的整数、浮点字段和一维数值列表。标量的 `index` 留空，数组从 0 编号，`before` 填写预期原值。构建器在遇到共享的战场名称或地图编队标签、不同的条件名称或不匹配的原值时报告具体对象，便于单独处理。构建时需要原版资源，先在控制器中恢复原版。

在 Windows 项目根目录运行以下命令。构建器使用 Python 3.11、Windows 自带的 MSDelta 和 .NET Framework 编译器，从原版资源构建修改后的容器，回读验证后输出发布包。

```powershell
python development/tools/controller/build_release.py
python development/tools/controller/verify_release.py
```

验收脚本复制本机原版资源，在临时目录操作正式发布的 EXE，验证两个 GUI 按钮、重复切换、未知文件、写入失败回滚和中断恢复。启用后检查全部 NDF 对象和各语言的目标名称，恢复后比较两个完整文件的哈希。此次结果见 [verification.json](development/build/controller/verification.json)，逐文件事件见 [verification-history.xmls](development/build/controller/verification-history.xmls)。测试目录与 Steam 安装目录分别记录。

控制器按清单逐文件应用差分补丁。后续模型、UI、技能或地图区域的编辑工具可以把生成的资源包接入同一发布流程，共用现有的备份、校验、回滚和日志。
