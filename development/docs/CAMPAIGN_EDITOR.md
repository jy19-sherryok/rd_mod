# 战役编辑器

在仓库根目录双击 [RDCampaignEditor.cmd](../../RDCampaignEditor.cmd)。浏览器会打开本机编辑器，使用时保留控制台窗口。关闭前先保存，然后在控制台按 Ctrl+C。它只监听 127.0.0.1。依赖和地图数据见[战役构建说明](UNFINISHED_BUSINESS.md)。单位目录只读本地 131544 基线数据库，缺失时可手填。

首次进入会载入 unfinished business 的四倍地图。再次启动会优先打开保存在 `development/build/campaign-editor/unfinished-business.json` 的项目。保留上一版 `unfinished-business.bak.json`。此目录不进 Git，清理 build 前请用「导出 JSON」另存到持久位置。导入会替换当前画布，按保存才覆盖本地项目。多窗口保存遇到磁盘版本变化时，请先导出副本。

## 编辑地图

1. 滚轮围绕指针缩放，拖动平移，「全图」复位。「图层」可隐藏通路等标记，方便点到小区。点击区块或用右侧列表选择。区块分数默认按 0 起草，与初始政治点分别保存。
2. 选中要切的区块，点「切割」，依次点至少两个位置，按 Enter 确认。端点在区内时自动延伸首尾段。复杂海岸可将端点放在区外。切割按折线两侧分成两区，较大区保留原编号、分数、编制、目标和事件，较小区获得新编号、继承归属，分数为 0。设施和通路按位置迁移。切线不要穿过设施中心。
3. 「合并」后点击同地形相邻区。保留先选区的名称和阵营，分数相加，内部通路移除。编制、设施、目标、事件和购买区块引用随之迁移。合并后检查双方编制是否仍符合剧情。
4. 「通路」后在相邻区靠近交界的位置点一下。自动吸附公共边界并取切线角度，区分陆路、海路、海陆通路。改变位置可先移除再重放。「机场」「港口」落在陆区，港口请自行选近岸位置。在右栏可移动或移除设施。
5. Ctrl+Z 撤销，Ctrl+Y 重做，Esc 取消绘制，Ctrl+S 保存。未确认的切线不会写入项目。

## 编制和购买菜单

- 地图工具栏的「编制」在点击区新建编制。右侧的「编制」管理双方清单。可选开局或预备，编辑所属区、模板 ID、单位名称或编号、数量、经验和备注。模板 152 与 95 代表当前两枚测试棋子。单位清单空白时保留模板，填写后按整份替换理解。完全新建的编制注入前需要补齐清单或指定模板。
- 「购买」对应游戏左上角菜单。输入双方初始政治点，添加条目并选关联编制。分类、编组、国家、顺序控制菜单设计，价格使用政治点。份数、生产槽位、最早回合、到达区块和初始状态分别保存。建议先建预备编制，避免开局同时出现。
- 临时开放一项商品时，把条目设成「等待事件解锁」。点「开放事件」，选条件和回合。回到购买项点「关闭事件」，填写撤下条件。商店按编制确定阵营，修改编制后复核关联事件的阵营。菜单只预览设计列表，不模拟消费。

## 目标、支线和时间线

- 「目标」可指定主线、支线和前置目标。前置完成后才检查后续条件。可以给分、设置变量、记录完成或结束战役。胜负均从玩家角度描述。
- 「事件」按最早回合、同回合顺序、列表顺序排列。每条设计为满足条件后执行一次。出场时选择预备编制和目的地，事件的目标区与出场区可不同。可将多个事件设为同一触发条件并依次执行。
- 用「设置变量」和「变量已设置」连接剧情。项目备注和每条说明可记录复杂互斥条件、对白、条件优先级以及失败后处理。参考[第二次朝鲜战争事件实录](2nd-korean-war/README.md)。
- 「项目」可检查引用、重载初始模板或写设计备注。保存后告诉 Codex 使用本地项目，或交付导出的 JSON。可在修改后重新导入同一格式。菜单、剧情和改图区划都需单独转换并构建游戏包，原构建脚本不会自动应用项目，也不会实时修改游戏。

## 数据约定

`rd.campaign/1` 为 UTF-8 JSON。world 为 7864320，bounds 顺序为西、南、东、北。左上为原点，X 向右、Y 向下，几何沿用 GeoJSON Polygon 或 MultiPolygon 的结构，坐标为游戏世界单位。对象间用 id 引用，重命名显示文字不改变关联。

| 数组 | 主要字段 |
|---|---|
| zones | geometry、center、terrain、side、score、source |
| links | a、b、xy、angle（弧度）、kind |
| sites | zone、xy、kind |
| groups | zone、side、arrival、template、units |
| shop | group、price、slot、turn、stock、zone、state、order |
| objectives | kind、parent、turn、when、requires、result、reward |
| events | turn、order、when、zone、watch、action、group、target、offer |

检查命令为 `python -X utf8 development/tools/campaign/campaign_editor.py --check development/build/campaign-editor/unfinished-business.json`。回归测试为 `python development/tools/campaign/test_project.py`，在临时目录运行。校验覆盖地图完整性、相邻通路、设施位置、数值和引用等，不判断战役是否一定可赢，也不验证每个自定义单位名是否已在游戏注册。

## 禁入区和编制状态

通行限制有双方可进入、红方禁入、蓝方禁入、双方禁入四档。斜纹颜色表示被限制的一方，双方均禁为灰色。切割时两侧继承，合并保留最先选择区的设置。限制和开局归属相互独立。原版字段为 PactInterdiction 与 OtanInterdiction。第二次朝鲜战争的 Shenyang、Vladivostok、Jinan 有蓝方禁入，Fukuoka 有红方禁入。ClimbNarodnaia 的 Naval Sector India 同时设置了两者。设计检查允许写入特殊剧情例外，不会自行阻止禁入区内的开局编制或脚本出场。

编制页可设置大类、开局和上限两列数值、移动和休整消耗。空白代表继承，明确填 0 会写成零。士气对应 MoralInitial / MoralMax，凝聚力对应 BaseCohesion / CohesionMax，行动力对应 InitialActionPoints / MaxActionPoints，生命值对应 InitialHealthPoints / MaxHealthPoints。两枚占位编制的初始属性按模板记录填入。红方 152 的开局行动力和基础凝聚力在源记录中省略，保持空白。

运输机、运输船、两栖旅和空降编制会预选转换方式和出场形态，仍可单独修改。每个编制的 transport 子对象保存方式、初始形态、装卸消耗、保留行动力选项、运输模板、清单来源及卸载结果。卸载结果留空表示原编制，有例外时选择另一个同阵营编制。默认共用单位列表，选择独立清单时请提供运输模板，或在备注写明差异。参考[原版运输分析](2nd-korean-war/README.md#运输形态与装卸)。
