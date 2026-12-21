# modern data：2030 战役名录与 Brainstorm

[台海战役名录](../compaign/story/README.md) 对齐中国 154 个实装平台、美军 155 项主选和 47 项备选、台军 77 项主选。先按单位编号编排剧情，数值可独立调整。

**在用户明确说“注入游戏”前，禁止将方案推送到加载器或游戏。所有写入限于本目录；development、加载器与游戏只读。**

旧价格、移速、伤害、传感和武器方案文档及CSV已按用户要求删除；旧生成器也已移除，不作为新方案默认值。

## 使用

双击 [Brainstorm.cmd](Brainstorm.cmd)，打开独立本地工作台。默认地址：`http://127.0.0.1:18731`。

已内置Windows x64运行时。将整个文件夹压缩发送，接收方完整解压后双击即可；无需Python、游戏、联网或开发环境。端口冲突自动处理。分发操作见[使用说明.txt](使用说明.txt)和[便携分发说明](PORTABLE.md)。

| 内容 | 入口 |
|---|---|
| 本轮数据设计、锚点和阈值 | [DATA_DESIGN.md](DATA_DESIGN.md) |
| 桌面公式与游戏矩阵交叉核对 | [FORMULA_NOTES.md](FORMULA_NOTES.md) |
| 当前可编辑七方草案 | [data/brainstorm_2030.json](data/brainstorm_2030.json) |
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

共有 1,212 个条目、862 条武器定义、1,692 套挂载与 12 类机制参考。美军 202 项及台军 77 项都已完成首轮参数设计。无武装任务保留空套装。校对依据、强度对照和推演限制见 [美台装备校对](US_TW_2030.md)。TW 在剧本中独立，游戏中暂挂南非。美军主表保留 4 项战役专用舰艇。兵牌与模型的对应关系见[战术索引](../compaign/story/tactical_cards.csv)。

中国条目按 0.51.2 回读兵牌名称、价格、栏位、部署、机动、防护、观瞄、库存、烟雾与能识别的武器字段。平台字段取首个实装挂载，其他型号差异记在 variant_fields。游戏内的武器名与单仓库存另存于 equipment，未能逐项对应的武器参数和机制仍沿用草案。额外 14 条独立机制记录见 scenario_cards。汇总以首次同步为准，手动编辑不会改写编制表。

编辑器读写 [brainstorm_2030.json](data/brainstorm_2030.json)。[brainstorm.json](data/brainstorm.json) 保持旧构建器要求的 150 平台和 242 套挂载，内容未改。旧版另存于本机 .local/strait512/before。旧六方生成器和历史模型审计以旧输入为准，不能用于重建七方名录。

原版锚点来自131544 SQLite只读提取；桌面Red Dragon公式作辅助，有冲突以游戏内为准。新机制参数来自项目机制源码与配方，不采用纯数据改装作为原版基线。

编辑器不提供构建、发布、注入或控制器入口。只读参考和本地可编辑草案分开；平台兵牌、武器、库存及机制编辑不会修改现有游戏内容。

## 验证

```powershell
python -B "modern data/tools/validate_design.py"
```

已做离线结构、矩阵阈值、原版锚点与隔离回归，并通过浏览器检查基本编辑操作。没有进行本轮实战验证。

编辑器支持特种分类、⌖侦察图标、烟雾数量/电子战/攻顶/双向数据链标签，以及跨国最多4单位的Compare对比（替代挂载、全字段、只看差异）。详见[六国扩展说明](SIX_NATIONS.md)。

烟雾、燃烧、榴霰/空爆、集束/末敏与范围字段见[AREA_AMMO.md](AREA_AMMO.md)。迫击炮不配置烟幕弹；所有弹药的伤害、压制与特殊效果范围均可编辑及对比。
