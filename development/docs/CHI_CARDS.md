# 中国独立兵牌

## 当前配方

0.29.0-chi-ground-dev 按 152 个平台拆成 244 张正式卡，保留编号 1004–1247。240 张登记组卡序号，4 张 FPV 仅作军械库展示。11 个分类分别有 AIR 66、NAV 33、SUP 32、VHC 22、AA 18、INF 18、HEL 16、SPECIAL 14、LOG 13、TNK 10、REC 2。分类按游戏的卡组和增援规则分配，跨军种的飞机与直升机可能在 NAV 或 SPECIAL。

本机执行 `python -B development/tools/audit/chi_cards.py --progress development/build/weapon-targets/chi-progress.csv` 生成逐卡清单。每批保存当时的报告与快照，按卡组编号关联到采样 tick 和生命值。旧版生成通过仅代表实体曾出现在对应版本且注册信息仍一致。后续调整的外观、库存和玩法不会自动获得实测结论。

清单中的标签与计划槽位来自派生配方。供体模型、共用模型、替代外观和外部模型分列来源。部分型号仍需独立建模、修正标识及核对挂载。照片仅作本机测试，原图与游戏文件不入库。

## 0.29.0-chi-ground-dev

### FPV 与组卡

1200–1203 保留 EXPR、PlayableUnits 和 ShowInMenu，移除 PactUnitIds 映射，MaxPacks 和五档 MaxDeployableAmount 清零。编号留空，后续卡不前移。四个展示条目不提供独立购买或放飞入口。中国新卡只有 WU ZHEN、TE ZHAN 和 FPV ZU 进入操作员表。原有猎人、测试猎人、海豹和朝鲜侦察班保持原来的放飞模板与库存机制。展示条目尚未作为四种可选放飞载荷。核验位置见 china.py 的 verify 和生成的 fpv_variants_data.h。

### 地面外观第 1 批

1098–1102 的 MENGSHI LOG、EQ2102、MV3、SX2190 和 SX2300 使用独立自建网格。照片索引见 china_cards.json，EQ2102 换用[卡车之家](https://www.360che.com/tech/200407/145402.html)的货车照片。车形另参考[东风商用车目录](https://tara-dongfeng.co.uk/wp-content/uploads/2021/02/New-Catalogue-Dongfeng-Commercial-Vehicles-2.pdf#page=27)。车厢、设备与涂装按游戏美术设计。没有打包第三方网格。

1. 用 Blender 4.5 在后台执行 `-P development/tools/model_probe/prepare_cargo.py -- <key> --bridge`。依次使用 MSLOG、EQ2102、MV3、SX2190、SX2300。保存外链源文件和两张预览，只有 bridge 目录供导入。
2. 在 Toolkit 的 ztz99a_chi 中以 SX250_cargo 建立 XJU9_<key>_CHI，使用 refine_import.py 整体导入。对每个 unit.wsd 运行 strip_pilots.py，再独立检查并移除 Driver 子外观。核对原有效果挂点，清理未使用的克隆效果条目，重新加载 Mod 后 Repack。
3. 用 Blender 运行 `-b --factory-startup --python-exit-code 1 -P development/tools/audit/chi_cargo_rigs.py`。逐个比对源文件与 Toolkit 回读三角面、共享纹理、轮轴层级及顶点权重。五个模型依次为 30908、30204、33162、32654、40172 三角面，依次有 6、6、6、6、8 个独立轮组。
4. 只用总控制器部署合并包。运行时保留补给车的动作图，替换全部三档距离和三个残骸选择器的网格。离线核验 244 张卡的注册标识与上版一致。地面换模累计 5/20，尚未进行本批军械库、购买生成及行驶观察。旧版实测不能证明此次外观或 FPV 菜单行为。

### 待单独处理

J-10 的机体替换仍继承 126387 的子外观，和 J-20 共用起落架。两者需按各自机体制作独立部件并保留 InShowRoom，J-20 机体需更换或重做。旧版生成记录不代表外观合格。

## 0.28.0-chi-dev

### 输入和边界

- 在本机读取 `modern data/data/brainstorm.json` 和 `modern data/model_audit/platform_audit.json`。保留原草案。配方在 `development/mod/china_cards.json`，以平台 ID 和挂载 ID 双重校验。生成的 `development/build/weapon-targets/chi-plan.json` 含 152 个平台、244 个挂载。首批仅导入 20 个，余下条目只做了结构整理。
- 标签按具体挂载推导，不能从同平台另一套挂载继承 LINK。FIRE 表示灭火任务。REC 是侦察标记。计划标签不保证运行时已绑定能力。所有价格、库存和效果为游戏设计值。
- 照片来源页、原图地址和 SHA-256 见配方。本机缓存位于 `development/build/chi-source`。19 张原图用作个人本机测试，两套 625E 共用一张。未确认再分发授权，原图和归档不入库。缺少图片时可用 `python -B development/tools/audit/chi_cards.py --fetch` 按原地址补齐，哈希改变即拒绝。
- 保留原实验单位的对象、卡组编号和导出路径，在原名称后加 TEST。已标记的 11 个名称见 china.py 的 TEST，另有 625E TEST。M1 和 DF-17 已有测试后缀。正式卡使用独立单位、编队、词条、贴图、EXPR 和 PactUnitIds。只复用已有模型，无新增飞行器或第三方模型。
- 1004、1005 为 625E、625E AB。沿用共轴、APS、烟雾和 LINK，价格分别为 150、155。AB 是压制半径变体，未增加引信模拟。1006–1023 为步兵，1015、1016 复用现有 FPV 操作组模型和专用第三槽，1017 保留两槽预备役。其余装备沿用游戏机制并用私有副本调整名称、库存。不能据此判断已逐项校准全部性能。

### 实机购买记录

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

## 0.28.5-chi-dev

第四组 1064–1083 共 20 张。AIR 新增 J-16 四张、Su-35 五张、J-35A 五张，NAV 新增 J-35 六张。保留独立挂载和 LINK。Su-35 沿用游戏 Su-27SK 的两种空战弹药数据，其他挂载按草案作为玩法变体。J-35 两型共用一套外观，J-15、J-15T、J-15D 共用一套。J-16 仍沿用临时供体。J-10 模型先备入资源包，兵牌待后续批次。J-16 的两个集束挂载也待后续批次。

### 模型来源与工程步骤

以下文件由 [Motion Mistry](https://motionmistry.pk/3d-models/) 提供下载，随包授权为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本项目对网格进行了清理、静态合并、重设 UV、比例和骨架调整，较大网格作了简化。源模型、贴图和打包文件均不进 Git。

* hrd4588 的 [Shenyang J-35](https://sketchfab.com/3d-models/37085f458d7943cd8314372af76e0f67)
* 42manako 的 [PLA Navy Shenyang J-15](https://sketchfab.com/3d-models/f2bf5c1e2e654ee6819b696b6095a552)
* andertan 的 [Su-35 Flanker-E](https://sketchfab.com/3d-models/c98cf9b3b3e04017a04732798a31888a) 和 [J-10](https://sketchfab.com/3d-models/3a1a1863e9ba44e88d35da0d5f23caeb)

1. 解压 GLB 到 development/build/chi-models 下各自的模型 ID 目录。运行 shared_liveries.py 后用 Blender 4.5 后台执行 prepare_chi_jets.py，校验每个 GLB 的 SHA-256。四种飞机共用 coastal 图集。Blend 外链，桥接 FBX 嵌入。
2. 在 Toolkit 的 ztz99a_chi 里复制 J-20 的 WSD 为 XJU9_J35_CHI、XJU9_SU35_CHI、XJU9_J15_CHI、XJU9_J10_CHI。更新大小写名称和名称令牌，移除新文件中的 @mesh 行。不要预先将 FBX 放入 assets/meshes，否则 Toolkit 跳过刚性骨架转换，Repack 出现 file/mesh identity 错误。
3. 对每份新定义运行 strip_pilots.py，切换 Mod 重载。用 refine_import.py 逐个 whole_unit 导入 imports/chi-jets 下的 FBX。必须检查原生弹窗，导入脚本可能在面朝向提示未关闭时返回。苏-35、歼-15、歼-10 有局部向内面的提示，本次保留原始朝向。导入后复查缓存含 Deformer 并再次运行 strip_pilots.py。去掉这四个外观自动生成的独立 effect binding 项，保留原有条目。运行时只取三种 LOD 的网格路径和对应残骸，沿用项目 J-20 的外观事件与独立起落架。再切换 Mod 重载，Repack 后核对并恢复 load_order.txt。
4. Toolkit 将机体按名称排序，原 J-20、空警贴图换了编号。保留新索引和新代理，按摘要核对原图集仍在。12 个新贴图路径写入同一份纹理数据。FPV 仍保护原代理。总控制器对配方、源 FBX、WSD、图集和打包资产做指纹检查。

离线检查通过 80 张兵牌、37 张照片、5078 个弹药对象、390 个目标、23 个 LINK 标签。C++ 检查改为逐个核验编译出的数据链配置，加上 625E 的四条权限，避免每批手改标签总数。

实机一次启动两局。Mud Fight! 的 J 快照在 tick 117 记录四架 J-16 和五架 Su-35。元山港 K 快照在 tick 576 记录五架 J-35A，取得 Fedor 舰载增援走廊后，L 快照在 tick 795 同时记录上述五架和六架 J-35。核对身份、位置与生命值，20 张均通过购买及生成检查。记录和部署报告在 development/build/chi-evidence4。本批未作详细作战测试。军械库远观 Su-35 前起落架略显分离，保留为外观复核项。

## 0.28.6-chi-dev

第五组 1084–1103。歼-10C 七张复用 J10，歼-16 两张沿用 128060。普通集束挂载用原生四枚航空集束库存及其受控外观，LINK 版使用 133466 的独立副本与集束载荷字段，两者均移除草案的地面火箭炮攻顶标签。确认 4 枚库存、分类与 LINK 配置，未通过本轮检查验证子弹药的实际散布和结算。

ZTZ-96、96A、96B 沿用 20067 的游戏车体。ZTZ-99 与 99B 沿用项目 99A，仅 99B 保留 APS。补给卡使用中国 SX250 的补给逻辑，分别引用游戏内六种近似车辆的显示、移动与生命模块，不携带供体武装。容量按游戏分档为 600、1200、1500、1800、2400、1200。装甲、速度、年代、价格、挂载均为平衡设定，未作现实性能核定。具体来源见 chi-progress.csv 新加的外观与照片来源列，部分照片为同族或近似素材。

离线通过 100 张兵牌、49 张照片、5111 条弹药、390 条目标记录。修正标签测试，分别校验 LINK 高爆航弹与 LINK 集束航弹。

实机同一次启动下 Mud Fight! 两局。10New deck 在 tick 887 确认 4 架歼-10C、5 辆坦克和 4 辆补给车，11New deck 在 tick 214 确认另外三架歼-10C、两架歼-16、SX2300 与 ZSD-89 LOG。快照 M、N 和本版 report 在本机 development/build/chi-evidence5，跨版本共覆盖 100 张。军械库中 96 系列和部分航弹仍显示供体弹药文字，留作下版修正。

## 0.28.7-chi-dev

第六组 1104–1123。轻型突击车两张，侦察两张，反坦克车五张，步兵两张，指挥三张，防空五张，APC 一张。沿用游戏内近似外观及其配套炮塔和挂架。配方中的 frame 为外观供体，donor 决定中国组卡分类。登记在派生计划中的 omitted_slots 是当前外观容纳不下的副武器，未虚报装载。照片按平台或同族挑选，来源、原图地址及哈希见 china_cards.json。

- HJ-12 和 HJ-12 LINK 的首选运输车为 ZSL-10。运输列表在分配全体单位编号后独立复制，保留原有选项，原版班组不变。猛士和 HJ-12 的 LINK 套装使用独立数据链项。HJ-12 的 TOP 留在 pending_tags，未挂接旧实验单位的专用运行时。
- 修正 96 系列的原型车标记和两种弹药的 125 mm 文字。普通制导航弹与 LINK 版沿用原生 500 kg 词条，集束版沿用 450 kg 词条。核对了私有对象与供体的文本字段。本次没复测旧卡。
- 离线回读 120 张、67 张照片、5141 条弹药、390 条目标，前 100 张编号稳定。
- 实机单次启动，12New deck，Mud Fight 单局，购买后余 470 点。双选两辆 ZSL-10 卸载，在同一份 chi-live-O.json 中记录 21 个实体、20 种编号，两个班组各 2 HP。对应归档 chi-evidence6。五张防空照片有 R，详情和战场图标待修正。ZTL-11 副武器名与供体文字不符。未做作战验证。

## 0.28.8-chi-dev

第七组 1124–1143。十张运输车在现有班组运输列表中前置，保留原车。增加九张防空和一张 ZSL-92 FSV，均沿用游戏内同类外观。ZBD-04 两型通过 supplement 补齐供体的独立 HE 槽，主副弹共用库存。PGZ-09 两型按炮车处理，AB 版本在基础版上增加 25% 游戏压制半径，未设置新引信逻辑。各车实际挂载见 report.json 的 equipment，保留草案中的未采用项供后续核对。ZTL-11 的副武器改名 GPMG。五张已有 HQ 卡和新增雷达卡分别采用 19077 和 19618 的 TypeUnit、IconeType、Category 与编队 Label。照片为同型或同族参考图，未主张图像再分发权。

- 离线回读 140 张卡、85 份照片、5181 条弹药、390 条目标。前 120 项的单位、编队、序列化 ID 保持不变。总控制器版本及 12 项安装指纹正确，31+5 项 Python 测试及 C++ 目录测试通过。
- 实机在同一次启动的两局 Mud Fight 中验证。13New deck 记录 P 第 1282 tick，14New deck 记录 Q 第 704 tick，各有 5 台运输车和 5 台独立单位。20 个新对象的位置、生命值与编号通过 chi-evidence7 校验。军械库见 HQ-16A 和 HQ-9 的 R，部署菜单中 PGZ-09 AB 与普通型分开显示。PGZ-09 的猎豹模型仍有供体十字标，S-300 与 S-400 借用 Patriot。未测试战斗。

## 0.28.9-chi-dev

第八组 1144–1163。Z-10、Z-19、Z-10A 与概念 Z-21 分混挂和 AT 两张卡，沿用游戏 Tigre HAD 的旋翼、炮塔和挂载体系。按游戏挂架容量调整，混挂 4 发与两组火箭，AT 版 8 发并去除火箭槽，重排挂架索引。运输型沿用 UH-60、Super Puma 和 Mi-8P，步兵选项分别为 TUJI DUI 搭 Z-20，FANG KONG 搭 Z-8G，TE ZHAN 搭 Z-8L，LIUDAN ZU 搭 Mi-171。补给型移除武器，草案的零容量修正为 1500 和 3200。海军两型用 SH-60F 和 Super Puma 外观，仅保留供体可用的海上挂载槽。未添加反潜机制。全部为运行时复用原版游戏机体，没有导入新 WSD。
另有 HQ-11、HQ-12、ZTZ-100 FSV 和 VN20，分别使用游戏近似外观。支援车保留 BMPT 的额外 HE 槽，VN20 通过 ZHONG ZHUANG 选取。概念型号与年份是游戏设定，照片包括同族参考。
- 离线回读通过 160 个独立对象，5224 条弹药、390 个目标配置。检查直升机外观没有 Pilot/Pilote，保留供体旋翼模块、模板和两种挂架索引，补给单位无武器且容量正确。
- 实机：单次启动，15New deck 在 Mud Fight 购买并生成 14 个新单位，16New deck 在 Wonsan harbor 混合图部署 4 张直升机卡，占领 FEDOR 开通海军增援后另购 Z-18F、Z-20F。开战记录 R、S 共核对 20 个单位，NDF 67599bfe824ea670206f6697f15cea28e8973b5ef5d9217f97ac59d78a58efc2。未做战斗机制验证。
- 已知问题：两张补给卡游戏均显示 1000 L。Z-8 系列部分外观有明显救援涂装，Mi-171 有供体国徽，直升机 AT 型仍有机体自带的火箭巢外观。

## 0.28.10-chi-dev

第九组 1164–1183。PLZ、PLL、PCL 共九对独立兵牌，普通型 48，SMK 型 36 加 12。PPZ-10 和 PCP-001 复用照明命令，登记新 GUID。仍沿用原版近似外观。
- 离线核对 180 个单位、112 张来源图。弹道特效校验保留原 129 项并另查 29 个新增副本来源。移除补给直升机供体 Fuel 冲突，Z-8G、Z-8L 改用 Puma。
- 单次启动，Mud Fight 第 17–19 号卡组，记录 T/U/V 分别在 tick 508、640、311 读到 7、8、5 个新实体，生命值均为 10。对应 NDF 5558338030903f4a096d8079c04ce6920909885dc65e76fbeefff9a666c2ee81。只测购买生成。军械库已见补给直升机 1500 和 3200，Z-8L 仍有供体徽记，迫击炮面板还显示命令槽附带的标签。

## 0.28.11-chi-dev

第十组 1184–1203。12 张支援卡、ZBD-05A 搭 LU ZHANDUI、SHARP CLAW、CH-901、DUIKANG 及 4 张独立 FPV。重型支援卡用游戏地面弹种，保留 TEST 单位。两张 LINK 标记登记在弹药表，未实现曲射代理改点。CH-901 沿用原有巡飞弹，FPV 用项目小机体，FO 与 RF 的区别包括速度及价格，未增加专门抗干扰逻辑，独立购买不等于步兵控制器出动。
- 离线检查 200 张卡、125 张来源图、5278 条弹药、394 个目标。总控制器安装指纹一致。
- 实机同一次启动下 Mud Fight 的 20New deck 与 21New deck，W 第 1059 tick 读到 9 个，X 第 688 tick 读到 11 个，20 项通过 chi-evidence10。NDF 1387f5bbdb09905e3c73d880a2dc40ccbd6bff6d9e473d433db1187de14c2fb0。仅确认购买及生成。
- 代用模型包括重型支援车和比例偏大的 SHARP CLAW，PHL-03 与 PHL-16 普通版显示供体 227 mm，CLU 显示 300 mm。DUIKANG 的雷达开关显示供体口径。

## 0.28.12-chi-dev

第十一组 1204–1223。两种概念机分别借用 J-20、J-35，各五张。两种无人机各四张，使用单个内部挂载，WZ-7、WZ-8 仅保留无伤害的雷达命令槽，不登记为预警机。无人机分用原版 20613 和 20708 的临时外观，未新增机体。特别是 GJ-2 尚未呈现螺旋桨。
- 离线检查最初发现 20708 外观会在第 3 武器位额外调用 FAB500 特效。移除任务机独立外观内该位的释放事件，复查 8 个新挂载额外特效调用为零。全部 220 张的兵牌、131 份图片、5294 个弹药和 394 个目标通过回读。新机无 Pilot/Pilote 子项，独立起落架保留 InShowRoom。NDF 442ffc0820d1f634c45827ad453eb1f7e54a9649a7a48c2d63966543c5eaa542。
- 实机 Mud Fight，22New deck、23New deck、24New deck 分别在 tick 117、579、487 记录 8、7、5 个不同的存活实体。chi-evidence11 核对通过，累计 220 张。仅检查购买及实际生成。WZ-8 与 GJ-11 外观仍有美国机徽，WZ-7/8 的开关显示 23mm，制导航弹沿用 missiles 后缀。

## 0.28.13-chi-dev

第十二组 1224–1243。轰-6K、轰-6J 各有三张。普通高爆沿用游戏内的 Mk 82 Snakeye 24 枚，两种制导方案各 8 枚。空警三个型号登记为预警机，运-9 EW 接电子战开关，运-9 REC 和空潜-200 保留侦察角色。舰艇用游戏内三种外观，六艘暂用同一舰体，JARI 仅有炮位。海军专精卡组和混合卡组分别编入舰艇和海航。
- 离线回读共 240 张、5298 个弹药、394 个目标。前 220 张注册编号未变，控制器和安装哈希核对通过。NDF 5cf993b53f16aa12588329d45a9723220768722da740ba193a37a6ae4a15a093。
- 军械库观察轰-6 代用机体仍带美军标识，预警机共用项目空警-2000 外观。侦察开关沿用 23mm 字样。舰艇沿用原版槽位与弹药机制，暂无分型号专属舰模和完整挂载。
- 实机一次启动，26New deck 在 Out of the blue 的 AB 快照 tick 556 记录八艘。25New deck 在元山港 AC 快照 tick 545 记录七架，另局 AD 快照 tick 751 记录五架海航。早先丢失增援走廊只在机场购买的记录不计。chi-evidence12 复查全部 20 个不同实体，未验证作战机制。

## 0.28.14-chi-dev

第十三组 1244–1247。BZK-005、CH-802 和 VTOL ISR 在 AIR 下标记 REC，AG600 FIRE 在 SPECIAL。保留 IL-102 FIRE TEST。三架侦察机仍借用 20708，未制作专用机体、旋翼或垂直起降动画。AG600 暂用 133418，沿用项目灭火事件识别的 133427，草案库存 8，配方显示库存 14，游戏仍显示 FAB 500 和供体标识。
- 离线核验 244 张兵牌、151 份立绘输入、5298 个弹药、394 个目标。前 240 张卡的挂载、单位、编队及卡组编号稳定。总控制器版本与 12 份部署文件指纹一致。NDF 0b224253bd51d4a97f5f7ef8fc75200210085b3762329375d351d5f5c03c6855。
- 实机 27New deck 在 Mud Fight 的两局。AE 第 840 tick 读到 BZK-005 与 AG600 FIRE，AF 第 186 tick 读到 CH-802 和 VTOL ISR。chi-evidence13 核对四个场上实体。合计 13 批 34 份不同文件名的快照，跨版本共 244 张。没有重测前 240 张的最新版本，也没有逐卡作战测试。已恢复 2560×1440 窗口全屏。
- 逐卡清单同时列出导出时的原草案、当版派生计划、当版 NDF 与英文词典回读。原草案按平台和挂载双键查询。当前归档的槽位以 # 标注库存池编号，竖线分隔共享库存的显示项，不可重复相加。数量为库存轮数乘每轮界面显示量，负界面索引另列。原生隐藏项、空白槽和共用槽不能单凭数量判断缺失。生成记录不证明实际开火或机制生效。
- 外观来源中 140 张明确标为代用，另有 26 张沿用供体，其他也有同族共享。未完成全套独立模型、国别标识、全部挂载及逐项现实资料核定。已核对的 38 张 LINK 由 34 张空中挂载、两张 625E、两张间接射击卡组成，最后两张仍仅登记标签。
