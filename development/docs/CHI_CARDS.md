# 中国独立兵牌 0.28.0-chi-dev

## 输入和边界

- 在本机读取 `modern data/data/brainstorm.json` 和 `modern data/model_audit/platform_audit.json`。保留原草案。配方在 `development/mod/china_cards.json`，以平台 ID 和挂载 ID 双重校验。生成的 `development/build/weapon-targets/chi-plan.json` 含 152 个平台、244 个挂载。首批仅导入 20 个，余下条目只做了结构整理。
- 标签按具体挂载推导，不能从同平台另一套挂载继承 LINK。FIRE 表示灭火任务。REC 是侦察标记。计划标签不保证运行时已绑定能力。所有价格、库存和效果为游戏设计值。
- 照片来源页、原图地址和 SHA-256 见配方。本机缓存位于 `development/build/chi-source`。19 张原图用作个人本机测试，两套 625E 共用一张。未确认再分发授权，原图和归档不入库。缺少图片时可用 `python -B development/tools/audit/chi_cards.py --fetch` 按原地址补齐，哈希改变即拒绝。
- 保留原实验单位的对象、卡组编号和导出路径，在原名称后加 TEST。已标记的 11 个名称见 china.py 的 TEST，另有 625E TEST。M1 和 DF-17 已有测试后缀。正式卡使用独立单位、编队、词条、贴图、EXPR 和 PactUnitIds。只复用已有模型，无新增飞行器或第三方模型。
- 1004、1005 为 625E、625E AB。沿用共轴、APS、烟雾和 LINK，价格分别为 150、155。AB 是压制半径变体，未增加引信模拟。1006–1023 为步兵，1015、1016 复用现有 FPV 操作组模型和专用第三槽，1017 保留两槽预备役。其余装备沿用游戏机制并用私有副本调整名称、库存。不能据此判断已逐项校准全部性能。

## 实机购买记录

同一游戏进程内三局单机 Mud Fight，开局 1500 分。按顺序手工购买、开始、卸载，独立实体具有对应对象编号、内部名称、有效坐标和正生命值。未测试作战交互。

| 卡组 | 卡组编号 | 数量 | 卸载后 tick |
| --- | --- | ---: | ---: |
| 1New deck | 1004–1010、1015–1016、1018–1021 | 13 | 1135 |
| 2New deck | 1011–1014、1017 | 5 | 360 |
| 3New deck | 1022–1023 | 2 | 249 |

实机 NDF 指纹为 `77397afadbf68392a2ed8e95696d856b27df19778fc1a034e4f01d01a8c24d25`。本机执行 `python -B development/tools/audit/chi_cards.py --evidence development/build/chi-evidence` 复核。证据目录应使用当次 report.json 和 inspect_live.py 的 chi-live-*.json。后续按每批 20 个用 --batch 选择配方序号。去重检查不能代替屏幕购买操作。

## 后续离线修正

首次实机检查后更正火力组短名、供体装备名、突击队第二槽、空降及山地卡组分类、按每轮显示量换算库存、步兵角标高度、625E 基础版显示备弹。保持全部 20 个单位和编队对象编号、挂载 ID、卡组编号。修正版只做了回读、策略测试、部署和控制器核验，未重新启动游戏。构建、校验、封装和部署继续通过 weapon_targets 及 RDController。
