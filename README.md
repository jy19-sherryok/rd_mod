# 战争游戏：红龙 Mod 控制器

## 最新分发包 RD0567 直接下载

校正舰载近防炮口和射界、052D 等舰主炮，给 056A 补入红旗-10。重整现代步兵远近射击和机枪弹链，调整 LINK 目标保持、导弹重选、战机超距齐射和制导航弹外观。详见[本版更新](development/docs/FRIEND_TEST_PACKAGE.md#rd0567-更新)。

**从 RD0560 至 RD0566 升级**　退出游戏，保留原目录和 `controller-data`，在旧控制器中点击“查找更新”。更新完成后请重新启用 Mod。联机各方与观战者请使用同一版本。

**旧版卡在恢复原版时**　退出游戏和控制器，下载[独立升级修复工具](https://github.com/jy19-sherryok/rd_mod/releases/download/RD0567/RD0567-UpgradeRepair.zip)与[工具校验文件](https://github.com/jy19-sherryok/rd_mod/releases/download/RD0567/RD0567-UpgradeRepair.zip.sha256)。单独解压，运行 `升级修复.cmd`，按提示选择旧包和游戏目录。工具在旧包旁建立新版目录。请保留旧包、`controller-data` 和 `RDMod-Profiles`。详见[使用说明](development/tools/controller/UpgradeRepair.md)。

| 当前版本 | 可复用文件 | 预计下载量 | 节省流量 |
| --- | ---: | ---: | ---: |
| RD0566 | 46 / 65 | 376.10 MiB | 83.22% |
| RD0565 | 45 / 65 | 376.58 MiB | 83.20% |
| RD0564 | 44 / 65 | 392.17 MiB | 82.51% |
| RD0563 | 43 / 65 | 392.18 MiB | 82.51% |
| RD0562 | 42 / 65 | 392.24 MiB | 82.50% |
| RD0561 | 42 / 65 | 392.24 MiB | 82.50% |
| RD0560 | 41 / 65 | 392.25 MiB | 82.50% |

以上为旧版文件完整时的分段下载量，另需约 12 KB 索引。七条升级路径均用对应版本的更新脚本核过文件复用和分卷重建。文件缺失或损坏时会补下对应内容。若网络不支持分段下载，请用下方完整包安装。尚未进行局内实战与多人同步复测。

**首次安装请下载全部八个分卷**，保留原文件名，放在同一个空文件夹中。

[分卷 001](https://github.com/jy19-sherryok/rd_mod/releases/download/RD0567/RD0567.zip.001) · [分卷 002](https://github.com/jy19-sherryok/rd_mod/releases/download/RD0567/RD0567.zip.002) · [分卷 003](https://github.com/jy19-sherryok/rd_mod/releases/download/RD0567/RD0567.zip.003) · [分卷 004](https://github.com/jy19-sherryok/rd_mod/releases/download/RD0567/RD0567.zip.004)

[分卷 005](https://github.com/jy19-sherryok/rd_mod/releases/download/RD0567/RD0567.zip.005) · [分卷 006](https://github.com/jy19-sherryok/rd_mod/releases/download/RD0567/RD0567.zip.006) · [分卷 007](https://github.com/jy19-sherryok/rd_mod/releases/download/RD0567/RD0567.zip.007) · [分卷 008](https://github.com/jy19-sherryok/rd_mod/releases/download/RD0567/RD0567.zip.008)

[下载首装脚本 RD0567-Install.cmd](https://github.com/jy19-sherryok/rd_mod/releases/download/RD0567/RD0567-Install.cmd) · [完整 ZIP 的 SHA-256](https://github.com/jy19-sherryok/rd_mod/releases/download/RD0567/RD0567.zip.sha256) · [发布说明](https://github.com/jy19-sherryok/rd_mod/releases/tag/RD0567)

将首装脚本放在分卷旁双击运行，自动合并、校验并解压。也可以用 7-Zip 打开 `.001` 解压。进入 `RD0567` 文件夹，双击 `打开Mod控制器.cmd`。请勿混用不同版本的分卷。

无需保留旧 ZIP，也无需手动下载 `.index.json` 或 GitHub 的源码包。参见[安装、玩家档案和更新说明](development/docs/FRIEND_TEST_PACKAGE.md)。

- [上一版独立编辑器 Brainstorm0542.zip](https://github.com/jy19-sherryok/rd_mod/releases/download/RD0542/Brainstorm0542.zip) 可独立运行，包含 397 个实装平台、570 套挂载及电磁环境和步兵防护预览。详见 [Brainstorm 操作说明](modern%20data/brainstorm/README.md)。

## 许可

本项目的原创代码、配方与文档采用 [MIT + NO CLAUDE License（MITNC-1.0）](LICENSE)，标识为 `LicenseRef-MITNC-1.0`。再分发时请保留版权声明和许可全文，并遵守第 2 条的排除条件。[上游版本原文](https://github.com/the-shop/mitnc/blob/ae1b101db4b537710ae8634c95a265a903932d22/versions/MITNC-1.0/LICENSE)。

游戏本体与原始资源、第三方模型、图片、工具和其他另有声明的内容归各自权利人所有，按各自许可使用。

## 历史版本

历史开发基线 [v1.1.0](development/versioning/v1.1.0/RELEASE.md) 对应本机运行时 0.30.0-test-only。

### 原版启动异常时使用

[下载独立强制恢复工具 RD0558-Clean.zip（约 9 MiB）](https://github.com/jy19-sherryok/rd_mod/releases/download/RD0558/RD0558-Clean.zip)。**正常安装和升级无需下载此工具。** 退出游戏和控制器，等待 Steam 云同步结束，在游戏目录外解压并运行 `RD-Clean.exe`。

工具先备份本机 Steam 红龙档案、控制器历史和当前 Windows 用户的录像及存档。只重置选定账号的卡组和本地进度，保留登录设置和“记住密码”。**共享存档、录像和整个 mods 目录都会移出游戏，包括第三方 Mod。** 备份位于 `%LOCALAPPDATA%\RD-Clean`，可能包含登录信息，请勿外传。 [查看适用范围及恢复说明](development/tools/controller/RetailReset.md)

## 鸣谢

感谢 **北京战锤俱乐部** 的支持。

## 战役开发

[战役工作目录](campaign/README.md) 包含战役编辑器、战略地图、事件与运输研究、构建和回滚说明。

当前阶段只开发英文版。简中本地化留到最后与战役剧本一起制作，详见[本地化调查与词表](localization/README.md)。

## 历史阶段记录

以下分发和安装状态仅代表对应历史时间，以以上当前状态及分发包说明为准。

**历史开发整合检查点 v1.1.0-dev.1（2026-12-09）** 新增装甲九槽与 SAHOL 联盟、AIR/NAV 各九架独立分页、SPECIAL 第十类及 Shoreline Lab 地图流程。开发状态、自动检查、未验收项和本机部署差异见 [本轮整合记录](development/versioning/v1.1.0-dev.1/RELEASE.md)。下方 v1.0.0 稳定归档及其清单保留原样。

**重大阶段版本 v1.0.0：统一 master 稳定归档基线（2026-12-09）。** 合并控制器、编辑器、主动烟雾、FPV、模型工具及 HJ-9/HJ-8 候选源码，纳入现代单位数据设计和历史调查。功能验收范围、已知限制、分支关系与本机外部部署见 [阶段版本说明](development/versioning/v1.0.0/RELEASE.md)；文件分类见 [模型工具索引](development/tools/model_probe/README.md) 和 [逐文件清单](development/versioning/v1.0.0/file-catalog.json)。稳定标记用于这一已保存的开发基线，不表示尚待游戏验收的候选机制已经全部通过。

下文保留旧控制器玩家包和各功能的历史记录；当前磁盘安装状态以 [外部状态审计](development/versioning/v1.0.0/external-state.json) 为准。

当前开发里程碑为 **FPV v1**：猎人两发无人机、原生兵牌与控制、锁定爬升、三维俯冲、HE/HEAT 顶甲结算、猎人训练/经验反馈、续航及玩家色连线。用户已将本轮作为功能跑通的版本保存；实现、重建步骤、失败方案和实测边界见 [fpv.md](fpv.md)，机制规格见 [new schema.md](new%20schema.md)。主动烟雾运行时是 FPV 的共同基础，源码见 [runtime](development/tools/runtime/README.md)。模型与游戏资产仍按仓库约定在本机重建，不上传游戏归档、加载器二进制或本机安装状态。后续保留连线端点插值，撤回引起俯冲回抽的混合连续显示事件，改用单一位置发布；巡航恢复原生地形跟随，猎人移动时自然减速悬停，关闭 FPV 武器会禁用 drone。已实测坡地、普通飞行暂停/恢复、武器开关和平地 T 攻击；山坡 T 攻击仍有未提交载荷的失败记录，具体显示帧率未量化。

以下 **0.4.2** 为旧控制器玩家包记录，不代表 FPV 开发里程碑的版本。

导弹开发：WZ-550 红箭 9 为 2.5 秒至 250 米，保留 500 米直射豁免和 300 米俯冲门槛；Z-9A 红箭 8 为 4 秒至当地 450 米 AGL，水平距离不足当前离地高度时俯冲。两者仅完整爬升后强制顶甲。0.9.0 增加每枚一次的丢失目标重选：同编组优先、排除步兵；候选须在原目标最后可见位置 700 米内、导弹当前位置 1050 米内、前向投影至少 300 米且夹角不超过 30°。候选曾安装并通过离线检查，后续 FPV 安装已覆盖本机导弹候选；源码保留，重选 / 失控回退与新弹道待游戏内实测。详见 [missile.md](missile.md) 与阶段外部状态审计。

编辑器 0.2 支持兵牌武器数值双击编辑、弹药重新绑定、自定义武器 / 弹药另存与搜索、目标通道及 AP / HEAT / HE 类型设置，详见 [武器和弹药操作说明](development/tools/editor/ARSENAL.md)。

数据编辑器第一版入口：[RDDataEditor.cmd](RDDataEditor.cmd)。按游戏分类搜索单位，在资料卡上双击基础数值编辑；通过武器搜索窗口复制原版具体挂载，或移除已有挂载。资料卡支持横向和纵向滚动，显示额外武器。保存开发配方后可构建发布包，再由控制器注入。详见 [编辑器说明](development/tools/editor/README.md)。

建模软件入口、版本、安装记录和模型适配路线见 [建模工具说明](development/tools/modeling/README.md)。

Git 仓库只保存源码、配方和文档，游戏资源、工具安装包和生成的发布文件保留在本机。从仓库重新准备环境见 [SETUP.md](development/docs/SETUP.md)，开发与提交约定见 [CONTRIBUTING.md](CONTRIBUTING.md)，玩家分发与依赖预算见 [分发设计](development/docs/DISTRIBUTION.md)。

当前发布版 **0.4.2** 已通过控制器注入本机游戏，保持 Mod 启用。0.3.0 的两台车已由用户在游戏内实测，名称、数值、立绘、新增机枪全部生效。ZTZ-100 的烟幕发射器在 0.4.1 移除后，用户确认自动交战随之恢复；0.4.2 已按原样放回，载荷与 0.4.0 逐字节一致，用于定位具体字段。

双击 [RDModController.cmd](RDModController.cmd)，点击 **恢复原版** 或 **启用 Mod** 切换。切换前退出游戏。此入口固定打开 `release/RDController.exe`；玩家包仍保留完整 `release/`，直接启动其中的控制器。

| 单位 | 当前修改 |
|---|---|
| ZTZ-85-III | 名称 ZTZ-100，价格 220；105 毫米主炮，15 发/分钟、2625 米；12.7 毫米遥控机枪与 7.62 毫米同轴机枪；公路/越野 80/50 km/h；单位卡为 ZTZ-100 |
| PHL-81 | 名称 DF-17，价格 300；独立复制的 ATACMS/M39 弹药，每轮一枚；瞄准 2 秒，初速 10 倍，伤害、压制及 pinned 半径 3 倍；单位卡图片为东风-17 |
| ZTZ-100 烟幕 | 主炮塔独立武器组：直射烟幕弹，0–17.5 米，备弹 8 发，2 秒冷却，命中生成 52.5 米、70 秒烟幕；武器图标为 60 毫米迫击炮烟幕弹；0.4.1 曾移除，0.4.2 已恢复 |

PHL-81 接入原版 ATACMS 导弹特效，其他弹药参数沿用原 ATACMS，包括 8400 米最小射程和 240 秒齐射间隔。两辆车名称已在各语言单位卡、战场标签和地图标签同步修改，三维模型沿用原底盘。ZTZ-100 的防护、穿甲及火控为游戏估算值，详细来源与参数见本次记录。0.1.1 的中国单位加价、名称后缀示例已移至 `development/mod/samples/`，当前包不启用这些示例。

ZTZ-100 的烟幕发射器（0–17.5 米，备弹 8 发，2 秒冷却）会让主炮在 attack 命令下不再自动停车—瞄准—开火，右键手动开火不受影响；0.4.1 移除后恢复，0.4.2 按原样放回。与原版"迫击炮 + 机枪"单位的字段级对比、候选原因和单变量验证顺序见 [0.4.2 记录](development/logs/2026-12-06/ztz100-smoke-restore/NOTES.md)，与 VPM-120 的武器链对比及三种改法见 [VPM-120 对比](development/logs/2026-12-06/ztz100-smoke-analysis/NOTES.md)，移除与复原过程见 [0.4.1 记录](development/logs/2026-12-06/ztz100-smoke-removal/NOTES.md)。

## 文件结构

单位与武器数值、名称、立绘的具体修改方法、配方示例、二进制格式处理和构建流程见 [开发方法 README](development/README.md)。

| 位置 | 用途 |
|---|---|
| [development/mod/unit_changes.csv](development/mod/unit_changes.csv) | 两车名称、价格及 ZTZ-100 年份和战斗速度 |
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

基线为 Steam Build `15652829` / NDF `131544`。本次发布涉及三份文件：

| 游戏相对路径 | 修改内容 |
|---|---|
| `Data/WarGame/PC/131544/NDF_Win.dat` | `everything.ndfbin`：名称引用、主炮参数、价格、机动、观瞄、防护、独立弹药、武器挂载与烟幕发射器 |
| `Data/WarGame/PC/130278/131544/ZZ_Win.dat` | 12 份 `unites.dic` 的两车名称、三个武器名称与烟幕弹名称 |
| `Data/WarGame/PC/116084/130278/ZZ_4.dat` | `commoninterface.ppk` 内 PHL-81、ZTZ-85-III 两张单位卡 |

[manifest.xml](release/manifest.xml) 记录原版/Mod/差分的完整哈希；[changes.csv](release/changes.csv) 记录 199 项修改（0.4.1 的移除版为 164 项）。实际注入、字段和备份详情见 [0.4.2 记录](development/logs/2026-12-06/ztz100-smoke-restore/NOTES.md)、[0.4.1 记录](development/logs/2026-12-06/ztz100-smoke-removal/NOTES.md)、[0.4.0 记录](development/logs/2026-12-05/smoke-trial-0.4.0/NOTES.md) 与 [0.3.0 记录](development/logs/2026-12-05/modern-spec-0.3.0/NOTES.md)。

控制器在项目下 `controller-data/installs/` 按安装目录保存原版与 Mod 副本、发布清单及事务日志；目录位于 `release/` 外且不提交 Git。双击与后台启动共用该绝对路径。切换先校验临时文件，再替换游戏文件；写入失败回滚，未知版本停止写入。

窗口显示实际备份目录与校验状态。原版备份缺失时，从开发原版源或旧 AppData 备份中寻找 SHA-256 完全匹配的文件；“修复原版备份”不改游戏。“启动诊断”记录程序、工作目录、AppData、备份路径及文件状态。见 [修复记录](development/logs/2026-12-06/launcher-controller-repair/NOTES.md)。

0.3.0 的两台车已由用户在游戏内实测通过（名称、价格、射速、射程、装甲、观瞄、两挺机枪、单位卡）。0.1.1 的完整启动与战斗验证保存在 [0.1.1 历史说明](development/logs/2026-12-05/README_v0.1.1.md)；0.4.2 恢复的烟幕仍会让主炮自动交战失效，字段定位进行中。
