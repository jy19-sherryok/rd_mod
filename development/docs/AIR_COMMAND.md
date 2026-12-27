# 航空指挥分组

## 购买后卡片消失与顶部标签

机场按四种原版 `TypeUnitHintToken` 枚举飞机。军械库小类曾把 201 个固定翼描述符的
402 个类型对象改用自定义文字，造成购买已扣点、机场已登记、面板却找不到卡片。
现在保留默认和各外观分支原有的机场键，小类仍写入 Filters，提示文字使用兵牌 Label。
重建时逐一检查带 `AttacheAeroport` 的单位。本次安装包回读了 486 个描述符，所有分支均与分类前一致。

Mud Fight 离线遭遇战部署时，购入 J-50 CAP 后在 Air 页可见，WZ-8 和 GJ-11 ATGM
可在 Special 页找到。顶部购买菜单保留 REC、AIRBORNE、VHC 的顺序。
原版按钮把右对齐锚点向左移动半个词宽，长词留白偏大。仅两个新增类别按按钮宽度
设置右边距。在 2560×1440 实测 ANTIAIR 和 AIRBORNE 均大写，右边距约 15 像素。

## 历史记录

统一版 0.51 移除组卡的 SPECIAL 类别，保留战斗中的 Special 按钮。
[`build_banks.py`](../tools/runtime/air_command/build_banks.py) 将侦察、支援中带机场模块的单位送到该页。
AntiAir 只负责地面防空。离线对比 0.50 和 0.51 生成的 GUID 分页表逐字节一致，
包括 Air 319、Naval 38、Special 30、Airborne 1 条描述符。计数包含隐藏的旧描述符。
本轮未实测战斗内购买。组卡分流与档案备份见 [组卡规则](DECK_AND_FACTIONS.md)。

统一版 0.35.0 增加第 4 个 `airborne` 分页，使用与其他分页相同的 9 架上限。
第 4 页仅随新组卡规则启用。详见 [AIRBORNE 与运-20](AIRBORNE.md)。

2026-12-09：已实现并安装独立的离线实验插件。在 4v4 两栖地图
**Strait to the point** 的 1v1 遭遇战中实际购入 AIR 9 架和 NAV 9 架，
两页分别显示完整九张卡片，各组第十架正常购买被拒绝。

## 行为

| 按钮 | 分类来源 | 容量 | 行为 |
| --- | --- | --- | --- |
| `air` | AIR 栏机场固定翼 | 9 架 | 默认页 |
| `naval` | NAV 栏机场固定翼 | 9 架 | 独立分页 |
| `special` | SPECIAL 栏机场固定翼 | 9 架 | 全局启用独立分页（AWACS 版本） |

AWACS 版本分类使用已安装 NDF 的 Factory=7/12/14、AttacheAeroport 模块以及描述符 GUID。
运行时按描述符 +0xC 的 16 字节 GUID 查表，不按国籍、名称、购买顺序或当前页分组。
运行时 +0xF8 的枚举值与 NDF Factory 并不相同，不能直接使用 7/12 比较。
当前生成表为 265 个 AIR、15 个 NAV 和 1 个 SPECIAL 描述符，这不是卡组库存数量。

切页只解绑并重建可见卡片，保留完整机场记录和原生模拟。按钮使用游戏原生
文本按钮、容器与回调；三排九宫格上方增加一行，按原生自动高度规则布局。
销毁面板时清除插件侧页码。

## 实机验证

创建并保存了混合 BLUFOR 装甲航空测试卡组，默认名仍为 New deck，8/81 AP：
LOG 一张 K111；AIR 三张 Lansen、Dragonfly、Skyhawk；NAV 四张 Intruder、
CF-18、Starfighter、F-16。与已有同名卡组并存，遭遇战下拉菜单最后一个同名项
是这套航空测试卡组。每组库存都超过九架。

测试地图为 4v4 两栖 Strait to the point，对局仍为一名玩家对一名 AI。
指挥车占领 JULIETT 后，游戏提示 Naval Corridor secured，NAV 购买入口开放。
纯陆战地图没有此入口，不能用于这项验证。

已通过的检查：

- AIR 3 Lansen + 3 Dragonfly + 3 Skyhawk，共九架；第十架拒绝。
- AIR 九架保留时继续购买 NAV 九架；NAV 第十架拒绝。
- 第一轮 NAV 为 2 Intruder + 2 CF-18 + 4 Starfighter + 1 F-16。
- 第二轮 NAV 为 2 Intruder + 2 CF-18 + 3 Starfighter + 2 F-16。
- 两页九张卡片分类正确，切页不丢失另一组；按钮行与第一排卡片不重叠。
- 原版分组实验仅启用 air/naval；后续 AWACS 版本已开启 special，实际购买 KJ-2000 后显示于第三页。
- 第一轮机场面板只读回读：完整记录计数 +0x124 & 0x7FFFFFF = 18，
  当前可见计数为 9、已构建卡片计数为 9。
- AIR Dragonfly 实际出动，切到 naval 后继续飞行并执行原生 EVAC；
  切回 air 显示整备沙漏，随后同一卡片恢复待命。
- NAV CF-18 从 naval 实际出动，切回 air 后仍在战场飞行并消耗燃料。
  该机随后被敌军防空击落，完整 NAV 返航整备未验证。
- 多次正常退出、回滚测试层、重新安装、重新加载战场成功。

这是离线开发版本：未验证联机、同队转交、战损补位、退款、十八架同时在空中、
长时间维修补弹或战斗存读档。每组九架约束在正常客户端购买路径实施；
模拟登记路径在 AWACS 版本设总量二十七架，不能宣称服务器端已独立强制每组九架。
原生空军走廊丢失会收起机场 UI，此规则尚未修改。

## 原生入口

适用 EXE SHA256：
`5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d`。
基址 0x400000，x86，时间戳 1725971169，SizeOfImage 0x1E68000。

| 地址 | 当前用途 |
| --- | --- |
| 0xCC638C | 模拟机场登记比较 9 改为 18；EXE 磁盘文件保持原样 |
| 0x11DB5FC | 包装购买容量检查，按待购描述符建立线程内分组上下文 |
| 0x11D733D | 对待部署队列中的机场飞机按组计数 |
| 0x11D73B1 | 对已有机场 ID 按完整记录的描述符过滤后计数 |
| 0x11D7435 | 原生浮点九架比较保留，未修改共享浮点常量 |
| 0x11C8E3E / 0x11C8EF0 | 调用原生卡片构建器前按当前页过滤 |
| 0x11C86D0 / 0x11C8D20 | 切页时原生解绑与重建 |
| 0x19FFCD8 / 0x19FFCD0 | 面板绘制／销毁虚表包装 |
| 0xCC1340 | 原生机场 ID 动态容器追加 |
| 0xCC3430 / 0xCC34E0 | 动态机场容器序列化，未实测十八架存档 |

面板完整记录步长 0x30，首字段 ID、+8 描述符。原生卡片构建器只接受当前页
索引 0–8，先筛选再调用即可保留三行三列。机场模拟模块两组动态 ID 指针／数量
在 +0x1C/+0x20 与 +0x2C/+0x30。

## 构建、部署、回滚

源码在 development/tools/runtime/air_command/。构建、安装和启动各自独立：

```powershell
.\development\tools\runtime\air_command\build.cmd
python development/tools/runtime/air_command/test_deploy.py
python development/tools/runtime/test_deck_deployment.py
# 退出游戏后安装；此命令不会启动游戏
python development/tools/runtime/air_command/deploy.py install
```

候选及分类表保存在忽略目录 development/build/air-command/runtime/。
构建清单绑定 NDF 和候选 DLL 的 SHA256，单位归档变动后必须重新构建。
运行时先验证 PE 版本和全部八处原始字节，再写入；写入失败撤销已有写入。

插件安装在现有 Mod 的 air_command.wrgp.dll，不覆盖 FPV DLL 或 NDF。
安装事务同时更新加载器配置和 FPV、卡组、国家联盟三层嵌套账本；检查点保存
原文件，按层回滚。下层安装器会拒绝跨过仍启用的航空层。

```powershell
# 退出游戏后撤销航空层；保留原来的 FPV、装甲和联盟层
python development/tools/runtime/air_command/deploy.py restore
```

临时文件回归覆盖嵌套账本一致性、精确还原、旧分类表拒绝和外部 DLL 改动保护；
原有事务测试另覆盖失败时恢复既有文件及移除新增文件。
只读静态审计仍可运行 python development/tools/runtime/air_command_probe.py。
