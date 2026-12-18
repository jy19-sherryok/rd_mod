# modern data：2030六国数据与brainstorm

六国均已进入平台、武器、挂载与新机制数值初稿；购买分数暂缓。

**在用户明确说“注入游戏”前，禁止将方案推送到加载器或游戏。所有写入限于本目录；development、加载器与游戏只读。**

旧价格、移速、伤害、传感和武器方案文档及CSV已按用户要求删除；旧生成器也已移除，不作为新方案默认值。

## 使用

双击 [Brainstorm.cmd](Brainstorm.cmd)，打开独立本地工作台。默认地址：`http://127.0.0.1:18731`。

已内置Windows x64运行时。将整个文件夹压缩发送，接收方完整解压后双击即可；无需Python、游戏、联网或开发环境。端口冲突自动处理。分发操作见[使用说明.txt](使用说明.txt)和[便携分发说明](PORTABLE.md)。

| 内容 | 入口 |
|---|---|
| 本轮数据设计、锚点和阈值 | [DATA_DESIGN.md](DATA_DESIGN.md) |
| 桌面公式与游戏矩阵交叉核对 | [FORMULA_NOTES.md](FORMULA_NOTES.md) |
| 当前可编辑六国草案 | [data/brainstorm.json](data/brainstorm.json) |
| 编辑器操作与隔离边界 | [brainstorm/README.md](brainstorm/README.md) |
| 离线检查结果 | [VALIDATION.json](VALIDATION.json) |
| 六国装备名录 | [ROSTER_2030.md](ROSTER_2030.md) |
| 六国名录源 | [data/catalog_2030.json](data/catalog_2030.json) |
| 国别强弱、归栏与prototype约定 | [DESIGN_2030.md](DESIGN_2030.md) |
| 中美角色覆盖 | [BALANCE_CHI_US_2030.md](BALANCE_CHI_US_2030.md) |
| 中美步兵编成与六国地面运兵 | [INFANTRY_CHI_US.md](INFANTRY_CHI_US.md) |
| 名录事实来源与取舍 | [ROSTER_SOURCES.md](ROSTER_SOURCES.md) |
| 当前分类 | [TAXONOMY.md](TAXONOMY.md) |
| 决策记录 | [notes/decisions.md](notes/decisions.md) |

## 数据范围

1118个平台/编制条目、804条武器定义、1601套替代挂载、12类机制参考。全字段初稿包含按数值族继承的估值，并不代表逐型武器整合、口径、年代与性能都已经最终审订。

原版锚点来自131544 SQLite只读提取；桌面Red Dragon公式作辅助，有冲突以游戏内为准。新机制参数来自项目机制源码与配方，不采用纯数据改装作为原版基线。

编辑器不提供构建、发布、注入或控制器入口。只读参考和本地可编辑草案分开；平台兵牌、武器、库存及机制编辑不会修改现有游戏内容。

## 验证

```powershell
python -B "modern data/tools/validate_design.py"
```

已做离线结构、矩阵阈值、原版锚点与隔离回归，并通过浏览器检查基本编辑操作。没有进行本轮实战验证。

编辑器支持特种分类、⌖侦察图标、烟雾数量/电子战/攻顶/双向数据链标签，以及跨国最多4单位的Compare对比（替代挂载、全字段、只看差异）。详见[六国扩展说明](SIX_NATIONS.md)。

烟雾、燃烧、榴霰/空爆、集束/末敏与范围字段见[AREA_AMMO.md](AREA_AMMO.md)。迫击炮不配置烟幕弹；所有弹药的伤害、压制与特殊效果范围均可编辑及对比。
