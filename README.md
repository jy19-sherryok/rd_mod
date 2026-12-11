# 战争游戏：红龙 Mod 控制器

当前本机开发基线为 **0.22.0-loitering-dev**：以工作区0.18整合包的完整
内容为下层，合入HJ-9/HJ-8攻顶、射后不理和重选，保留FPV五架HUD修复、弹药
目标体系及680米99A APS，新增MT-LB VASILEK巡飞弹（3HP、500米AGL、前向视野、
全程地形碰撞）及全局对弹丸射程规则。固定翼尾焰因首发渲染崩溃已移除；
巡飞弹仍在实战验证中。构建入口为
`weapon_targets/build.cmd`，安装与启动另行
执行；逐项核对、实际安装和验证边界见[missile.md](missile.md)。以下各阶段记录
及独立导弹安装命令保留作历史，不代表应在当前上层直接覆盖旧NDF或DLL。
已核对的最新分发快照为`dist/RD_Mod_0.18_Integrated_Test.zip`；本轮仅更新本机
开发安装，没有改写该ZIP。下方0.11等朋友包状态均为早期阶段记录。

本地新增 **0.15.0-datalink-dev**：中国 SPECIAL `IL-102 DATALINK`，14枚小FPV外观
制导弹药、每枚10 HE、独立原生侦察及共享8/4/2目标登记。逐枚间隔0.2秒，
后出舱弹药读取在飞登记；机制与验证边界见 [弹药数据链](development/docs/DATALINK.md)。
朋友分发包仍为下述0.11快照。

本地开发新增 **0.14.0-illumination-dev**：YW-381 烟雾位接入闪光照明弹，
750米、15秒内所有阵营隐蔽减半，以半透明红色圆面标记。
构建、单机已测结果和待验收项见 [照明弹](development/docs/ILLUMINATION.md)。
控制器整体恢复原版／重新启用已校验；下述朋友包仍是0.11快照。

本地已接入 **0.13.0-firefighter-dev**：中国 SPECIAL IL-102 FIRE，炸弹伤害／
压制1，命中灭火并逐火生成十秒60mm真烟幕。实现与单机实测见
[消防飞机](development/docs/FIREFIGHTER.md)。此前的中国 SPECIAL J-16D／J-15D、
同型四机上限与双方净压制已完成单机验证，见
[空中电子战](development/docs/AIRBORNE_EW.md)。下述朋友包仍是0.11快照。

当前朋友测试包为 **0.11.0-ew-test**：整合空警-2000 团队光环、SX250 EW
2000米电磁压制与 NAVY SEALS FPV 测试技能，支持无开发环境的控制器首次安装。
完整内容和操作见 [朋友测试包](development/docs/FRIEND_TEST_PACKAGE.md)，
实现及待实战验证项见 [电磁压制](development/docs/ELECTRONIC_WARFARE.md)。
Shoreline Lab 已从本机活动资源与分发内容撤下，只保留说明和测试工具。
后文阶段归档中的地图与旧包状态是历史记录，不代表当前安装。

**当前开发整合检查点：v1.1.0-dev.1（2026-12-09）。** master 新增装甲九槽与 SAHOL 联盟、AIR/NAV 各九架独立分页、SPECIAL 第十类及 Shoreline Lab 地图流程。开发状态、自动检查、未验收项和本机部署差异见 [本轮整合记录](development/versioning/v1.1.0-dev.1/RELEASE.md)。该检查点是开发版本；下方 v1.0.0 稳定归档及其清单保留原样。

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
