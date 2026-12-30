# modern data：2030 战役名录与 Brainstorm

Brainstorm 默认打开 0.55.3 的独立可编辑副本。[台海战役名录](../campaign/story/README.md) 仍按原编号编排剧情。搜索 CHI047、US138、CHI155 或 AUX05 可查看有代表性的实装挂载、步兵防护和电磁参数。

**在用户明确说“注入游戏”前，禁止将方案推送到加载器或游戏。所有写入限于本目录；development、加载器与游戏只读。**

旧价格、移速、伤害、传感和武器方案文档及CSV已按用户要求删除；旧生成器也已移除，不作为新方案默认值。

## 使用

双击 [Brainstorm.cmd](Brainstorm.cmd)，打开独立本地工作台。默认地址：`http://127.0.0.1:18731`。

已内置Windows x64运行时。用便携打包脚本生成干净的发送包，接收方完整解压后双击即可。无需Python、游戏、联网或开发环境。端口冲突自动处理。分发操作见[使用说明.txt](使用说明.txt)和[便携分发说明](PORTABLE.md)。

| 内容 | 入口 |
|---|---|
| 本轮数据设计、锚点和阈值 | [DATA_DESIGN.md](DATA_DESIGN.md) |
| 桌面公式与游戏矩阵交叉核对 | [FORMULA_NOTES.md](FORMULA_NOTES.md) |
| 当前可编辑七方数据 | [data/brainstorm_0553.json](data/brainstorm_0553.json) |
| 编辑器操作与隔离边界 | [brainstorm/README.md](brainstorm/README.md) |
| 离线检查结果 | [VALIDATION.json](VALIDATION.json) |
| 七方装备名录 | [ROSTER_2030.md](ROSTER_2030.md) |
| 七方名录源 | [data/catalog_2030.json](data/catalog_2030.json) |
| 国别强弱、归栏与prototype约定 | [DESIGN_2030.md](DESIGN_2030.md) |
| 中美角色覆盖 | [BALANCE_CHI_US_2030.md](BALANCE_CHI_US_2030.md) |
| 中美步兵编成与六国地面运兵 | [INFANTRY_CHI_US.md](INFANTRY_CHI_US.md) |
| 名录事实来源与取舍 | [ROSTER_SOURCES.md](ROSTER_SOURCES.md) |
| 当前分类 | [TAXONOMY.md](TAXONOMY.md) |
| 决策记录 | [notes/decisions.md](notes/decisions.md) |

## 数据范围

七方名录共 1,227 项、896 条共享武器定义、1,708 套挂载和 14 类机制。399 个平台的 574 套实装挂载来自 0.55.3 英文版。未实装的 828 项保留原有方案。美军 4 项战役专用舰艇和 45 项备选仍为规划。TW 在剧本中独立，RD0563 起在游戏中挂靠挪威。

| 阵营 | 已同步平台 | 实装挂载 |
|---|---:|---:|
| 中国 | 169 | 264 |
| 美国 | 153 | 216 |
| 台军 | 77 | 94 |

实装栏显示英文兵牌名、指挥标记、单位号、价格、单仓库存与可购载具。14 项原独立记录 AUX01 至 AUX14 已转为可编辑条目，增列 CHI155 武警。平台通用值取第一套挂载，其他挂载的不同值记录在 `variant_fields`。命中、射程、弹仓及电磁通道按挂载覆盖共享库。没有可靠映射的设计字段（如部分口径、效果分类）继续沿用草案。实装库存是同步时的参考，修改编辑区的数量不会改变该参考。

编辑器只保存 [brainstorm_0553.json](data/brainstorm_0553.json)。`brainstorm.json` 与 `brainstorm_2030.json` 仍供原构建器读取。此版本从已核验的 NDF、英文词典和机制登记表生成，来源摘要在 `sync` 中。开发者运行 `python -B development/tools/audit/brainstorm_snapshot.py` 只生成 `modern data/.local/sync0553/brainstorm_0553.json`。再次同步前先比较并保留已有编辑。

同步保留游戏与旧方案的差异。625E 的对直升机射程为 2,800 米，旧方案要求至少达到直升机反坦克射程上限 3,150 米的 1.4 倍。验算会列出这个差异，也会提示部分反装甲弹正甲伤害与旧目标的差异。没有据此调整游戏数值。

原版锚点来自131544 SQLite只读提取；桌面Red Dragon公式作辅助，有冲突以游戏内为准。新机制参数来自项目机制源码与配方，不采用纯数据改装作为原版基线。

编辑器不提供构建、发布、注入或控制器入口。只读参考和本地可编辑草案分开；平台兵牌、武器、库存及机制编辑不会修改现有游戏内容。

## 0.55.3 数据和反馈

[本版空战与防空验算](MATCHUPS_0553.md)按轻型 10/0、中型 12/1、重型 13/1、六代与重轰 15/2 计算。两项数值分别为生命和护甲。现代防空分为 9 至 12 HE 四档。[上版公路速度调整](MATCHUPS_0552.md)继续生效。

[空空导弹与重轰验算](MATCHUPS_0551.md)更新了 [0.55.0 对抗复盘](MATCHUPS_0550.md)中的空战结论。实装数据包含 17 种地面平台的调整、两种 M1296 套装、M5 和 AbramsX。Type-100 SCV 退出运兵列表，ZTZ-100 携带一架打击 FPV。ZTD-05 保留 65 分、陆速 65 km/h，[独立水速](../development/docs/water-speed.md)设为 45 km/h，桥下保留原版限制。

可在平台和当前套装的每件武器上直接填写备注。点「导出全部备注」生成单独的反馈 JSON。正文与备注随草案一起本地保存，详情见[使用说明](brainstorm/README.md)。

## 验证

```powershell
python -B "modern data/tools/validate_design.py"
```

已做离线结构、矩阵阈值、原版锚点与隔离回归，并通过浏览器检查基本编辑操作。没有进行本轮实战验证。

编辑器支持特种分类、⌖侦察图标、烟雾数量/电子战/攻顶/双向数据链标签，以及跨国最多4单位的Compare对比（替代挂载、全字段、只看差异）。详见[六国扩展说明](SIX_NATIONS.md)。

烟雾、燃烧、榴霰/空爆、集束/末敏与范围字段见[AREA_AMMO.md](AREA_AMMO.md)。迫击炮不配置烟幕弹；所有弹药的伤害、压制与特殊效果范围均可编辑及对比。
