# 中国步兵和东风猛士

本轮实际安装覆盖 21 种编制、22 张兵牌。普通和 LINK 两张 HJ-12 共用同一组模型。分栏和武器以 [riflemen.py](../tools/runtime/weapon_targets/riflemen.py) 和最终数据回读为准。这里使用 18881 的原版动作、行为和关节命名。原版陆战队 ’90 与两个原版利剑的外观不变。

| 来源 | 班组 | 普通射手 | 专业射手手持及背负 |
|---|---|---|---|
| S22 | 重型合成旅 | QBZ-191 | QJB-201、PF-89 |
| S14 | 中型合成旅、机械化 | QBZ-191 | QJY-201，分别背 PF-89、PF-89A |
| S02 | 轻型合成旅 | QBZ-192 | QBU-191 |
| S02 | 摩托化 | QBZ-95 | QJB-201、PF-89 |
| S02 | 指挥班 | QBZ-191 | QJY-201 |
| S02 | 飞手 | QBZ-192 | QBZ-192，FPV 用独立库存 |
| S08 | 海军陆战队 | QBZ-191 | QJB-201、PF-98A |
| S17 | 空降步兵 | QBZ-192 | QJB-201、PF-89A |
| S03 | 预备役 | QBZ-95 | QBZ-95、69 式 |
| S12 | 轻型反坦克 | QBZ-191 | QBZ-191、带支架的 PF-98A |
| S12 | 攻顶反坦克两版、便携防空 | QBZ-192 | QBZ-192，分别背 HJ-12、HN-6 |
| S25 | 综合火力支援 | QBZ-191 | QLU-11、QJZ-89 |
| S25 | 榴弹发射器、重机枪 | QBZ-191 | 分别持 QLZ-04、QJZ-89 |
| S32 | 山地狙击 | QBZ-192 | QBU-202 |
| S15 | lijian 20 | QCQ-171 | QJB-201、QLZ-87B，深灰迷彩 |
| S31 | 武装侦察 | QBZ-191 | QJB-201、PF-89 |
| S06 | 蛙人 | QBZ-192 | QJB-201、PF-89，黑色潜水服，去背包、头盔和弹挂 |
| S01 | 战斗工兵 | QBZ-191 | QBZ-191、工兵锹 |

所有班在 INF 购买，增加 1133 MENGSHI APC，已有明确指定的搭乘选项保留。战场换乘类别仍是 infanterie、barge。运输车 10 分，车顶一挺 QJC-89。1134 MENGSHI LOG 15 分、1200 补给，保留顶盖，拆除武器和支架。两车保留主动烟雾。单独的步兵 HJ-9 编制已从名录和草案移除。综合火力支援班只替换二号位，QLU-11 使用局部覆盖，1975 米，5 HE，单发，齐射间隔 1.5 秒，保留原 72 发库存。

## 本地素材及复现

- 工作目录为 development/build/modeling/people/local。用已拆分的 CHI/soldier/Open3D 士兵、W08、out source weapons 中的 ZIP 与 3MF 和 CN008 GLB。原始文件、照片、FBX、贴图、打包产物不入库。Suffuse-GunSmoke-Pack1.0.7 的 QLU-11、PF-98A 读取模型几何，包内有 CC BY-NC-ND 标注，本次仅本地使用。对外分发前需另核授权。
- 在根目录将 development/tools、development/tools/model_probe 和 development/tools/runtime 加入 PYTHONPATH。用 Blender 4.5 后台运行 squad_sources.py 读取源文件，导出原版陆战队绑定为 Toolkit 工作区 imports/Marine90.fbx，用 squad_fbx.py -- --base 提取参考姿势。Python 依次运行 squad_prints.py、squad_props.py、squad_body.py、squad_mengshi.py。需要 Pillow、NumPy、SciPy、Numba 与 fast-simplification。
- 用 squad_units.py 新建缺少的 WSD，Blender 分别用 squad_fbx.py 和 squad_stage.py 在 -- 后逐个传入 MESHES 的键。外链正式材质，临时 FBX 内嵌。WZ8 模板只用于生成 Toolkit 资源路径。步兵保留 41 骨、原版手臂和手腕权重，消除 FBX 侧向反射，枪口仍走步兵骨架。不要为枪口生成车辆炮塔绑定。
- 两辆猛士用 prepare_road.py -- --mengshi 导出，通过 Toolkit whole_unit 导入。只保留车辆自身的枪塔层级，去掉临时 WSD 自动生成的多余效果绑定。每个 WSD 运行 strip_pilots.py，重载 Mod 后 Repack。主包构建、校验、部署和战役覆盖包分别执行。

## 核对范围

本地保留 196 张检索参考图、ref*.json 来源、grid*.jpg 联系表。按 [猛士长轴车参考](https://www.dongfengmengshi.com/products/pdf-csk141) 取 5.80 米车长，使用原版 M1A2 的 219.557 游戏单位每米。CN008 确切子型待确认。两车回读长度 1273.45，宽度含突出件 609.93，最高点分别 552.44、479.10，轮胎底部接地。原车拆分四轮与枪塔，按材质重做 UV 和独立涂装。

squad_views.py 按六个正交视角和八个斜角生成 views*.jpg。武器按外形参照做游戏尺度简化。QJY-201 由 QJB-201 修改，QLZ-04 由 QLZ-87 修改，PF-89A 使用色带区分。HJ-12、HN-6 和工兵锹为自建近似外形。枪械包内名称与文件名有差异，短步枪按 QBZ-192 处理。缺少部分实物底视图，光学附件、衣物背面及支架细节未完全核实。

源模型和组合体检查重复面、法线、关节位置。实装包回读了 36 套步兵的三档骨架，每档 41 关节的父链和三套变换矩阵对比原版，逐元素误差小于 0.001。两车与步兵均检查三档网格边界和顶点缓冲。按原版步兵逻辑，运行时三种选择器复用同一套角色网格。绑定姿势已修正蛙人肩部、腰侧及背挂机枪离地高度。尚未在实战逐个检查卧姿、换枪、袖口穿插、枪焰、车辆转塔及远景闪烁。
