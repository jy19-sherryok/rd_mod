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

## 0.28.1-chi-dev

累计 27 卡、26 张照片。1024–1030 尚未进游戏，凑足第二批 20 卡时一并验证。

- 工兵加入原生工具识别，实验卡保留并加 TEST。指挥组保留指挥模块。FPV 操作组沿用原第三槽和操作员映射。FOB 沿用建筑和单卡一座，不生成武器或烟雾。
- ZTZ-100、ZTZ-99A、ZTQ-15 沿用本项目外观。各自克隆装甲、移动、观察和装备数据。主炮两项共享库存，分别为 40、40、38。ZTQ-15 修正派生计划中同炮不同名称的问题。99A 沿用四发 APS，未给该卡另设同轴机枪槽。100 尚未另加 APS。
- 离线核验 27 张卡、前 20 个对象及编队编号稳定、12 项部署文件哈希无差异。封装由 RDController 回读确认。

## 0.28.2-chi-dev

累计 40 张卡，29 张照片。1031–1040 为 J-20、J-20A 各五套挂载，四张 LINK 卡接入数据链，1041–1043 为 J-15D 三套 Special 卡。J-20A 共用 J-20 模型，J-15D 暂时沿用项目供体外观。离线检查了独立起落架显示条件和飞行员绑定。未引入新模型。部分原版类别文字仍沿用供体，例如 LGB 显示 SALH missiles。

第二批单机实测使用同一进程的两局 Mud Fight。购买后卸载步兵、派出每一架飞机。按独立编号、坐标、正生命值和内部名称核验 20 个实体，未测战斗。

| 卡组 | 编号 | 实体 | tick |
| --- | --- | --- | --- |
| 4New deck | 1024–1035、1041–1043 | 7 个地面实体，8 架在飞 | 672、1155 |
| 5New deck | 1036–1040 | 5 架在飞 | 753 |

实机 NDF 指纹为 `a80d20f195503e1ae77ad92d0bb3b38e5af9bb977412dda312e3e59cdabd71d6`。本机执行 `python -B development/tools/audit/chi_cards.py --evidence development/build/chi-evidence2 --batch 2` 复核。

## 0.28.3-chi-dev

累计 59 卡、33 张照片。1044–1045 为 J-16D 的两张 Special 卡。1046–1050 为 J-11B，1051–1056 为 J-15，1057–1062 为 J-15T。后两组在草案编为 NAV，当前构建暂放 AIR。J-11B 使用原版 Su-27SK 独立外观副本，移除 Pilot。其余复用本项目供体外观，J-15 系列共享临时模型，仍需精修并区分型号。均检查起落架和飞行员。新卡各挂载沿用游戏设计，未验证实机性能。

离线检查通过 5034 个弹药对象、390 个目标配置、15 个数据链标签及 12 个部署文件指纹。前 40 张卡的单位、编队和卡组编号稳定。第三批尚未进游戏。派生计划修正 J-10C 和 J-16 集束数据链挂载错位，仅给四枚航弹加 LINK，仍待制作这两个机型。

运行 `python -B development/tools/audit/chi_cards.py --progress development/build/weapon-targets/chi-progress.csv` 汇总计划、构建登记、历史生成记录。历史记录要求配方、单位、编队、导出名和卡组编号匹配。标注 NDF 指纹以区分本版和旧版验证。

## 0.28.4-chi-dev

累计 60 张独立兵牌、34 张照片。1051–1062 改回 NAV，1063 为 AIR 的 J-16 CAP。J-16 系列沿用项目供体外观。封装、12 个安装文件指纹、31 项运行时和 5 项审计测试通过，RDController 回读版本一致。

第三批在同一次启动的四局单机遭遇战里逐一购买并派出，按场上编号、内部名、坐标和正生命值核对。J-15 与 J-15T 的 AT LINK、LGB LINK 在海军页有蓝色角标。未作专项战斗测试。

| 卡组 | 地图 | 实体 | tick |
| --- | --- | --- | --- |
| 6New deck | Strait to the point | J-16D 两架、J-11B 五架 | 742 |
| 6New deck | Wonsan harbor | J-15 五架，CAP 采样时剩 1 HP | 1008 |
| 6New deck | Wonsan harbor | J-15 ASHM 首次出场后被击落，另局补采 | 827 |
| 7New deck | Wonsan harbor | J-15T 六架、J-16 CAP 一架 | 614 |

红方在两栖版 Wonsan harbor 保留初始指挥车，另派一辆占领有虚线箭头的 FEDOR 或 ANNA。提示 Naval Corridor secured 后从 NAV 购买，再从机场 naval 页派出。测试后恢复 Mud Fight 和原显示设置。

本机执行 `python -B development/tools/audit/chi_cards.py --evidence development/build/chi-evidence3 --batch 3 --progress development/build/weapon-targets/chi-progress.csv` 复核。实机 NDF 为 `25833f61a633172dc2457d30141684375a9f537a4aba79212edafcb6f4bffdc7`。前 40 张沿用各自版本的实测记录。
