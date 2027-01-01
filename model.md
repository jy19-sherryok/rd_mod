# 红龙模型修改与注入工作流程

## 模型原件的收集与归档

每轮新素材先放在仓库根目录的 `model resources/`，可在这里整理和比较候选版本。构建前按脚本的文件名和目录规则选定原件，连同配套贴图放入本机 `development/build/model-sources/`。保留 `CHI/`、`US/` 下的相对路径和原文件名，机场与降落伞两个 ZIP 仍放在归档根目录。

归档时不要覆盖已有原件。对使用通配符选取单个文件的脚本，确认每个匹配规则只命中预期版本。清空收件目录前，核对归档文件的 SHA-256，另存仍需保留的候选版本。两个目录都不加入 Git。**清理 `development/build/` 时保留 `model-sources/`，并单独备份原件。**

导入脚本和构建校验共用 [model_sources.py](development/tools/model_probe/model_sources.py) 的路径。新增脚本也从这里取原件。运行 `python development/tools/model_probe/test_model_sources.py` 可用临时文件检查同名新素材不会替换归档输入。

## 所有模型的注入必检项

适用于全部模型、各个改型、部件换装和重新注入。逐个型号记录，沿用供体、复用骨架或只换贴图时同样执行。

1. **下载参考图。** 组装前按具体型号、批次和挂载状态查找并下载实物照片、尺寸图和多视图资料。记录出处、型号、视角及图片本地路径。图片放在已忽略的 `development/build/` 下，不随代码或玩家包发布。
2. **六面逐一比对。** 在同一比例尺下输出前、后、左、右、顶、底六张正交图，分别对照下载的资料检查轮廓、开口、接地、遮挡、左右差异、部件位置和朝向。左右两面独立检查。照片有透视时另配相近相机角度复核。找不到某一面的直接资料时，继续找能看到该部位的斜视图，明确记录缺失视角和推断部分。
3. **尽可能多地比对斜视图。** 覆盖左前、右前、左后、右后及不同高度的俯视、平视和仰视。按参考照片匹配机位，放大核对正交图中互相遮挡的部件。活动件还要在转动或展开后检查父节点、轴心、净空和穿插。例如履带前挡板应跟随车体，转动炮塔后仍要遮住履带前上段。
4. **核对比例尺。** 标明实物尺寸来源和测量端点，区分车体长与含炮管全长、原始高度与含天线高度、折叠与展开状态。地面车辆按[原版 M1A2](development/docs/armor-scale.md)、旋翼机按原版 Mi-8T、舰艇按本项目 071、固定翼按原版 Su-27PU 换算。参见[三类装备量尺与回读](development/docs/scale-049.md)。复用已经缩放的供体时只换算一次，桨径从轴心量到桨尖后取两倍，分开检查静止包围盒和旋转包络。核对长、宽、高及关键部件比例，记录目标值、回读值和偏差。同步核验网格、骨骼、挂点和接地位置。
5. **核对面朝向。** 开启背面剔除和面朝向显示，逐壳核对法线、三角形绕序及镜像后的负缩放。检查单面薄片、舱内、底部和开口边缘，保留确需双面显示的结构。
6. **核对面重叠。** 检查重复面、共面、近共面、相交薄壳和分层色块。优先将平面色块烘入专属贴图，实体覆盖件按实际接缝裁去被遮挡的下层或留出合理间距。多角度环绕并切换远近视距，检查闪烁、穿透和简化造成的破面。

从源模型、组装成品到 Toolkit 回读和成包后各级 LOD，重复核对比例尺、面朝向和面重叠。修正后重做受影响的六面和斜视对比。按型号保存参考来源、截图、测量值、缺陷及复检结果。分开记录离线、军械库和实战观察，未检查的项目标明待核实。

### 中国装备 0.48 的复检

- 本地 `development/build/chi48/models.html` 汇总 67 项模型和独立部件。对照页使用有 UV 插值的离线采样，`inspection.csv` 记录回读尺寸、面朝向、同向重复、反向贴合及近深度警告。071 舰体和独立尾门共用图集，其他模型使用独立材质。薄片双面和狭窄缝隙会触发深度警告，不能据此认定游戏画面闪烁或已经完全消除闪烁。
- 车辆按 ZBD-04A 的明暗与色块尺度校准，用组装后的整车坐标生成接续的迷彩和接缝。轮胎及轮毂按轴单独投影。PLZ-05 的包布跟随俯仰轴，炮塔尾部沿用原 UV。HQ-11、HQ-16 系列以低位后铰点转动，逐度检查行军到直立期间的最低点。
- AG600 和空警-600 先简化再展开座舱曲面。检查桥接 FBX 的逐角 UV 和Toolkit 保存的 FBX，避免沿离散三角形选择风挡。歼-35 两型在翼根接缝校正法线，保留原机独立起落架。Mi-171 运行时取原版芬兰 Mi-8T 的六个外观选择与旋翼，保留运输型的开火动作。旧自制机体文件留作历史资源。
- 815A、虎鲸取用户提供的 3MF。将打印零件恢复到设计坐标后，排除支架、销钉、铭牌。虎鲸舰载机用同包独立模型，四叶主旋翼、双叶尾桨、两枚导弹各有单独的节点。不得把导弹烘进直升机。舰艇水下、无人机底面及未公开内部结构仅按源模型推断。新资料保存在本地 `chi48/refs`，原有型号的资料仍在各批次 refs 目录。
- Toolkit 会丢弃未加权的自定义末端节点。071 的 SternGate、HeliSpot 以及虎鲸的 HeliSpot 分别绑定到邻近的少量原有舰体面，不增加覆盖片。库存用的 AA 挂点保持空节点。按 `batch46_roundtrip.py` 核对保存后的骨架，再用 `batch46_packed.py` 检查三档位置矩阵。游戏坐标 Y 与源模型相反，移植舷侧炮位时要同步检查射界和炮口。
- 重建时使用 `batch48_coast.py`、`prepare_071.py` 和 `batch46_export.py`，每个资源经 Toolkit 导入后执行 `strip_pilots.py`。对 `F35A F35N AGI815A ORCA LPD071` 调用 `batch46_import.effects(keys)` 写入导入模板的实际炮口通道。071 的 1、7、8、9、10 和 815A 的 1、2、4 不得改排成连续编号。重载 Mod 后再 Repack。载机、武器及电子战配方见[舰载机记录](development/docs/NAVAL_DECK.md)。模型回读不能取代放飞、回收、导弹发射和补给回挂实测。

### 中国装备 0.47 的组装与复核

[兵牌清单](development/mod/chi47.json)以 Brainstorm 挂载 ID 为键，记录序号、显示名、模型键。62 个平台对应 86 张兵牌，其中 4 张独立 FPV 只进军械库。另有 11 套独立起落架、CH-901 发射车和 DF-17 的挂载弹，共 75 个资源。序号 1192 至 1195 仅用于本地清单，不能写进卡组序列化表。复用型号的构型与用料逐件记录在装配脚本中。

1. 在项目工具环境设置 `RD_CHI_BATCH=chi47`。使用 [batch47_sources.py](development/tools/model_probe/batch47_sources.py) 选择原件和备选。模型库按编号、来源和文件后缀匹配，出现重名时停下检查。压缩包先在本机解出，打印板用 Python 读取，其他格式用禁用自动执行的 Blender 后台模式读取。用 `batch46_checks.py` 给各源件生成对照图。
2. [装甲和通用底盘](development/tools/model_probe/batch47_armor.py)、[火炮与防空](development/tools/model_probe/batch47_guns.py)、[无人系统与补给站](development/tools/model_probe/batch47_small.py)、[直升机](development/tools/model_probe/batch47_rotary.py)、[固定翼](development/tools/model_probe/batch47_air.py)均以米为单位，X 向前，Z 向上。地面车辆按原版 M1A2 标尺，固定翼按 Su-27PU 标尺。尺寸包含炮管、天线和旋翼，不能把全长当作车体长。三维打印板按零件单独定向和缩放。每个模型分别执行 `batch46_export.py`、`batch46_review.py`，固定翼另导出 LG 前缀的起落架。
3. 依次用 `batch47_import.py stage` 和 `effects` 准备临时载体和炮口事件，重载 Toolkit 后逐个用 `batch47_import.py <模型键>` 导入。导入器逐个执行 `strip_pilots.py`。重载后 Repack。成包前后均检查 `mods/load_order.txt`，临时载体不参与正式加载。启用战役时，安装器同时重建战役覆盖的单位表、名称表和界面资源。只核对基础包会漏掉战役覆盖。
4. 用 Blender 执行 `batch46_roundtrip.py` 并显式传入本批模型键。对 `batch47_import.KEYS` 逐个运行 `batch46_packed.readback`，再用同一批键执行 `batch46_packed.audit_lods`，分别检查 Toolkit 和正式包的模型、骨骼和跑道挂点。运行 [batch47_record.py](development/tools/model_probe/batch47_record.py) 后加 `index` 再跑一次，生成本地 `development/build/chi47/index.html`、`inspection.csv`、`provenance.json` 和 `references.json`。红色像素标出前两层深度很近的位置，须结合轮廓和重面方向判读。反向双面薄片及相交边界与同向重面分开统计。

这批装配中，EQ2102 货厢的法线和 UV 须按连通外壳一起翻转。锐爪、直-10 和苏-35 的个别重复面会跨过坐标舍入边界，须再按三个角点循环比对。空警-3000 继承的起落架内外支柱端盖共面，将内柱上端缩进套筒，保持轮胎接地位置。红旗-11 同时保留独立雷达和发射架俯仰。JARI 留用原供体第二个炮位，游戏通道、炮口事件、转台及俯仰轴均用 2。小型垂起无人机前四副桨绕竖轴旋转，第五副推进桨绕机身纵轴旋转。

照片没有覆盖的底面、发射架内部与部分细节按近似处理。无侦-7、CH-802、小型垂起无人机、JARI 和补给站含自建几何，BZK-005 用近似机翼和机身重做双尾梁，空警-3000 以运-20 为基础推定。离线摆姿不能验证停车竖筒、雷达转动、旋翼转轴、回挂、军械库远近切换或联机同步。实测时分别记录。


## 战役航空兵三种机体

[装配程序](development/tools/model_probe/campaign_air.py)用本地的 `b-21-raider_detailed.3mf`、`f472.3mf` 和 `mh-x-silent-hawk.zip`。资料保存在 `development/build/landing26/airrefs`，同名文本记录页面和图片地址。以下为游戏比例估计。机密机型缺少完整实测图，不能据此推断实机性能。

| 机体 | 六面与斜向比对 | 尺寸与装配 |
|---|---|---|
| B-21 | 参考[俯视与前方](https://theaviationist.com/2026/04/15/usaf-b-21-aar-photos/)、[首飞仰视](https://theaviationist.com/2023/11/11/the-first-flight-of-the-b-21-revealed-some-interesting-details-of-the-new-bomber/)、[侧面](https://theaviationist.com/2024/05/22/u-s-air-force-releases-first-photo-of-b-21-raider-bomber-in-flight/)和[后方](https://theaviationist.com/2025/09/19/b-21-raider-engine-exhaust/)。检查前缘、左右机翼、中央尾缘和腹部三点支撑。左右视图按对称外形，机腹保留打印件简化轮廓。 | 去掉打印底板、文字并减薄外翼。翼展暂取 40 m，机长 16.44 m，高 3.23 m。独立起落架按 B-2 改配，平面缩至 68%。 |
| F-47 | 参考[空军概念图](https://www.af.mil/News/Article-Display/Article/4131345/air-force-awards-contract-for-next-generation-air-dominance-ngad-platform-f-47/)与[另一个角度](https://theaviationist.com/2025/09/22/first-boeing-f-47-in-production/)。前视和斜前方核对机头、风挡和机翼方向。后、左、右、顶、底依用户提供的无尾构型，没有实机正交照片可核。 | 移除离散打印碎片，翼展暂取 25 m，机长 16.36 m，高 3.37 m。独立前支柱按机腹高度加长，主轮仍与前轮共面。 |
| MH-X | 参考[尾段照片](https://theaviationist.com/2011/05/03/mysterious-helicopter/)和[侧视推测图](https://theaviationist.com/2019/11/29/the-story-of-the-famous-renderings-of-the-secretive-stealth-black-hawk-revealed-by-the-osama-bin-laden-raid/)。后视核对尾桨斜轴，左右核对舱门、尾梁和轮位，前、顶、底检查桨毂、旋翼和遮挡。完整外形仍属推测。 | FBX 以厘米换算，静态全长 18.15 m、宽 15.70 m、高 5.63 m。主、尾桨均为五叶，旋转直径约 16.4 和 2.65 m。去掉重复的运动模糊扇片，尾轴倾斜约 16°。保留外壳、内部和玻璃的源 UV，以重复铺贴分区合图。 |

固定翼每米 217.3985，机身、翼面静止。两个打印模型分别绘制上下表面纹理。机身与起落架各用独立材质，沿用 `InShowRoom` 显示及空隐藏分支。MH-X 的换算取原版 Mi-8T 标尺。三张兵牌保留原选定挂载方案，没有额外烘焙弹体或飞行员。F-15SE 另借 F-15E 外形。

复核时设 `RD_CHI_BATCH=landing26`，对每个文件执行导出、Toolkit 导入、`strip_pilots.py` 和 `batch46_roundtrip.py`，重新载入 Mod 后打包。使用 `campaign_air.py review <ZZ_1.dat>` 生成来源、成品、导出、回读的多视图检查与各级 LOD 报告。FBX 回读依次为 B-21 8403 面、起落架 6234 面，F-47 26135 面、起落架 6397 面，MH-X 30186 面。机身和起落架尺寸偏差小于 0.005 m，均未检出同向重复面或退化面。MH-X 个别斜角有零星近深度像素。转动净空、远近切换和实战闪烁仍需游戏内观察。

军械库观察到 F-47 CAP 的无尾机体和放下的起落架，武器栏显示 6 枚 AIM-120D 和 2 枚 AIM-9X。F-15SE STRIKE 以 F-15E 外观显示。B-21 RAIDER 已出现在列表，本次未观察其三维展示及 MH-X 展示。F-47 和 B-21 的列表缩略图仍沿用供体。尚未在战斗中验证起落架隐藏、旋翼转动、挂载消耗和补给。

## 新模型的独立贴图与表面重叠

自 CN001 直-20 起，每个模型单独制作贴图。旧版国家图集保留给既有资产重建。机号、标识、
接缝尽量直接画入机体 UV。没有可用贴图的源模型也要区分玻璃、蒙皮、轮胎与金属。
源 FBX 外链，只有导入用的桥接 FBX 嵌入图像。成包后核对各模型材质隔离和本模型的 LOD 去重。

旋转视角时色块闪烁可能来自共面、薄壳交叉或简化后丢失材质边界。排查时按源网格组定位，
分别检查同向重面、异材质贴合面、活动件轴心。薄片正反面需区分绕序，不能按顶点集合一律删除。
CN001 保留机舱与舷窗相接的原始边界，移除贴在机身上的独立框壳，将平尾根部端面收进尾梁。
若机身像透明、舷号从近侧看反写，先在 Blender 打开背面剔除，按连通壳检查绕序。
CN001 的外壳与主桨原始绕序相反。按壳计算有向体积并修正负值，保留零体积双面薄片，
再检查窗面和蒙皮两侧法线是否朝外。将贴图采样点从图集边缘内移，避免缩小后串入桨尖颜色。
详见[直-20 记录](development/docs/CHI_CARDS.md)。历史记录中的共享图集配方仍用于复现旧构建。

## 内置弹舱的军械库地面陈列

攻击-11 闭舱时，军械库在左右翼旁的地面各摆一枚样弹，供玩家识别舱内武备。斜视时远侧样弹可能被机体挡住。检查这种外观时，先核对陈列用途和显隐条件，保留有意设置的地面位置。只凭一帧画面或 `AA_` 挂点名无法判定武器脱架。

| 卡片 | 左右各一枚的陈列模型 | 实战初始库存 |
|---|---|---|
| 1005 GJ-11 ATGM | CM-502KG（ZCM502） | 4 发 |
| 1006 GJ-11 LGB | LGB（GBU10 外观） | 2 枚 |

1. [建模](development/tools/model_probe/gj11_finish.py)时把 `AA_1_1`、`AA_1_2` 设在机体根骨 `Chassis` 下，按各自弹体最低点对齐轮胎接地面。起落架和样弹是并列的独立子外观，显隐同步靠同一个选择器。
2. [组装外观](development/tools/runtime/weapon_targets/china.py)时复用该卡发射弹体的网格，沿用起落架的 `InShowRoom` 选择器。`high` 显示网格，`none` 分支为空。陈列件不接库存、发射事件或挂载控制器。实战发射由武器管理器和弹药描述符处理。实际翼下外挂仍需逐枚关联库存，检查发射、空架和补给回挂。
3. [成包回读](development/tools/runtime/weapon_targets/wz8.py)时逐卡对照起落架和两个样弹的选择器引用、可见网格、空分支，再单独核对库存。2026-12-18 回读已安装的 `0.43.1-showroom`，两卡合计六个子外观共用选择器 100743 和空分支 100742。对象号仅用于本版追溯。按配置，飞行时起落架与陈列弹一起隐藏。实战目视验收应在满载未开火时观察机腹和两翼旁，再区分发射后出现的真实弹体。本轮未进行对局观察。

## GJ-11 军械库崩溃与修复（2026-12-15）

0.31.0 中，在军械库双击中国国旗再点 AIR 会自动选中首张 GJ-11 ATGM，
随即退出。用户两次报告和本机复现的 Windows 转储均为 0xc0000374（堆损坏）。
这个错误码本身不能定位损坏源，也不能据此推定引擎的通用顶点上限。

机体从修复后的网格经 `from_pydata` 重建时丢失了平滑面与锐边设置。
18,000 个三角面在打包后产生 54,000 个顶点，顶点数据块为 567,720 字节。
0.31.1 在 [导出脚本](development/tools/model_probe/gj11_finish.py) 中为两个版本
恢复平滑面与原来的 0.55 弧度锐边阈值。三角面数量不变，顶点降至 17,635 个，
数据块降至 215,636 字节。两套机体仍使用独立材质。

**离线回归**　重新导入、清理飞行员绑定、重载 Mod、Repack 后，对比
`mesh_all.spk` 的 5,937 份索引流和 7,367 份顶点流，仅机体的索引流 934 和
顶点流 1094 改变。NDF、词典、图标、骨架、起落架与地面陈列均未变。
后续由 [check_airframe_buffer](development/tools/runtime/weapon_targets/wz8.py)
按机体资源名查找实际打包数据，检查 GJ-11 每个分块不超过 24,000 个顶点、
256 KiB。这是本模型的回归检查，不能推广为其他机型的硬限制。

**实机验收**　0.31.1 已能打开中国 AIR 的 17 张兵牌，选中首张并旋转视角时
可见机体、起落架与两侧陈列，用户确认通过。本次仅验收军械库。

## 新模型默认规则

按用户约定，新注入模型一律默认不保留供体飞行员。删除 `Pilot` / `Pilote`
子外观及其独立人体模型绑定，不能只移动 `Pilot` 挂点。导入 FBX 后执行
`python development/tools/model_probe/strip_pilots.py <单位.unit.wsd>`，重载该 Toolkit
Mod 后再 Repack；`refine_import.py` 会自动清理本次导入单位并重载。若另有 NDF
数据配方，还须回读最终外观，确认没有飞行员子模型，且未改动其他单位的共享外观。

固定翼无需控制翼面动画。涡桨仅分离螺旋桨并匀速旋转，参考原版直升机旋翼转速。
固定翼机体和独立起落架各用专属材质。优先保留原始 UV 和贴图，程序建模时按资源键生成独立贴图。
同一资源的 LOD 可去重。固定翼不引用国家共享材质。具体例子见 [WZ-8](development/docs/CHI_CARDS.md)。
起落架保持原版独立子外观与 `InShowRoom` 条件：军械库显示、实战飞行隐藏。
清理飞行员时必须保留这条起落架绑定，不能将起落架合并到静态机体中。

## 1. 当前结果与适用范围

本流程记录本项目实际完成的 **WARNO 官方 M1 样例 → 红龙中国 ZTZ-85-IIA 兵牌** 换模试验。轴向修正版已部署，用户实测确认 852A 的 M1 新模型表现正常，本轮报告的模型问题全部结项。

这次保留原兵牌和单位身份，替换其三维外观。单位名称、国家、武器和战斗数值不会因为导入 M1 模型自动变成美国 M1 的配置。

| 项目 | 本次使用值 |
|---|---|
| 项目根目录 | `D:\codex\rd_mod` |
| 红龙目录 | `D:\SteamLibrary\steamapps\common\Wargame Red Dragon` |
| 模型来源 | WARNO 官方 `Mods/ExampleAssets/Meshes/M1_Abrams/M1_Abrams.blend` |
| 目标兵牌 | 中国 ZTZ-85-IIA |
| 单位对象 ID | `20066` |
| 内部单位名 | `Unit_Type_85_IIA_CHI` |
| Toolkit 单位键 | `Type_85_IIA_CHI` |
| 独立模型 Mod | `ztz85iia_model_probe` |
| Blender | 4.5.17 LTS |
| WGRD Mod Toolkit | 0.13.6 |
| 运行时加载器 | WRG-Patcher 3.0.0，配套 Toolkit 扩展 |

以下尺寸和导出参数来自这个 M1 样例。其他模型需要重新对照原版模型测量，不能直接套用缩放倍率。

## 2. 开发文件与安装文件分开

开发工作区：

```text
development/build/modeling/toolkit-workspace/
```

| 相对工作区的路径 | 用途 |
|---|---|
| `imports/ztz85iia-probe/m1_rigid_probe.blend` | 转换后的 Blender 场景 |
| `imports/ztz85iia-probe/m1_rigid_probe.fbx` | 交给 Toolkit 导入的 FBX |
| `imports/ztz85iia-probe/probe_asset.json` | 转换参数和源资产记录 |
| `mods/ztz85iia_model_probe/source/units/Type_85_IIA_CHI.unit.wsd` | Toolkit 单位外观源定义 |
| `mods/ztz85iia_model_probe/assets/meshes/type_85_iia_chi.fbx` | Toolkit 保存的模型 |
| `mods/ztz85iia_model_probe/.dist/` | Repack 生成的安装包 |

脚本保存在 [development/tools/model_probe](development/tools/model_probe/)。安装前快照、备份、失败版本和校验结果保存在 `development/build/modeling/m1-injection/`。原始游戏资产、转换资产、下载工具和完整构建包不进入 Git；Git 保存脚本和工作说明。

## 3. 确认原版单位的外观绑定

先定位目标单位，再沿 `ApparenceModel` 查找 Depiction、Mesh 和炮塔操作器。不要只凭显示名称选择单位，也不要直接修改多个单位共用的外观对象。

本次原始绑定如下，数字 ID 仅用于这次构建的定位记录：

| 内容 | 原始绑定 |
|---|---|
| ApparenceModel | `29435` |
| Depiction 链 | `42397 → 54387` |
| 高模 | `GameData:/Assets/3D/Units/CHI/Type_85_IIM/Type_85_IIM.Ase2NdfBin` |
| 中模 | `GameData:/Assets/3D/Units/CHI/Type_85_IIM_MID/Type_85_IIM_MID.Ase2NdfBin` |
| 主炮塔水平节点 | `Tourelle_01` |
| 主炮俯仰节点 | `Axe_Canon_01` |
| 副炮塔节点 | `Tourelle_02` / `Axe_Canon_02` |
| 主炮发射挂点 | `Fx_Tourelle1_Tir_01` |
| 主炮俯仰范围 | −10°～+25° |

同时导出一份原版模型 FBX，作为尺寸、朝向、节点位置和局部坐标轴的参照。模型节点、外观操作器、玩法中的炮塔与武器绑定需要分别核对。

## 4. 将 WARNO 样例整理为可导入 FBX

本次直接使用官方可编辑 `.blend`，没有通过工坊提取模型。源文件位于：

```text
D:\SteamLibrary\steamapps\common\WARNO\Mods\ExampleAssets\Meshes\M1_Abrams\M1_Abrams.blend
```

转换脚本：[prepare_tank.py](development/tools/model_probe/prepare_tank.py)。主要处理顺序：

1. 修复源文件中失效的 `E:/Meshes/...` 贴图路径，指向本机样例目录。
2. 为车体、履带、机枪建立三套简单贴图材质，使用 `M1_Abrams.png`、`M1_Abrams_tracks.png`、`M240_tank.png`。
3. 为车体、炮塔、炮管建立明确的枢轴空对象；对应网格名追加 `_geometry`，避免网格名与节点角色混淆。改父子关系时保留世界变换。
4. 将求值后的网格固化，清除原修改器、顶点组和履带骨架。本次履带、车轮保持静止；额外机枪作为静态外观。
5. 删除第 3～5 炮塔的多余发射挂点，避免与原版单位现有的两套炮塔绑定冲突。
6. 保留 `Chassis`、`Tourelle_01`、`Axe_Canon_01`、`Canon_01`、`Tourelle_02`、`Axe_Canon_02` 等节点，以及主炮发射挂点。
7. 统一处理网格尺寸和节点位移，再导出带嵌入贴图的 FBX。

在项目根目录使用 PowerShell 执行转换：

```powershell
& '.\development\tools\modeling\blender-4.5.17-windows-x64\blender.exe' `
  --background `
  'D:\SteamLibrary\steamapps\common\WARNO\Mods\ExampleAssets\Meshes\M1_Abrams\M1_Abrams.blend' `
  --python '.\development\tools\model_probe\prepare_tank.py'
```

脚本内的源目录和输出目录目前针对本机固定配置。换机器或换模型时，先调整脚本中的 `SOURCE` 和输出路径。此步骤只写开发工作区。

### 已成功加载版本的导出参数

| 参数 | V2 使用值 |
|---|---|
| 网格顶点缩放 | `model_scale = 2.0`，烘焙进网格数据 |
| 节点世界坐标位移 | 同步乘 `2.0`，按父对象到子对象的顺序恢复变换 |
| 场景单位 | `METRIC`，`scale_length = 0.01` |
| FBX 轴向 | `axis_forward='-Z'`、`axis_up='Y'` |
| 单位换算 | `apply_unit_scale=True` |
| 输出对象 | `MESH`、`EMPTY` |
| 贴图 | `path_mode='COPY'`、`embed_textures=True` |
| 动画 | `bake_anim=False` |

网格和节点必须使用一致的尺度。仅缩放外观网格，或仅修改 FBX 单位元数据，都可能使模型与炮塔、挂点脱离。

## 5. 在 Toolkit 中导入并绑定

1. 用 `development/tools/modeling/WGRD-Toolkit.cmd` 打开工具，加载上述独立工作区。
2. 选择 Mod `ztz85iia_model_probe`，确认目标为 `Type_85_IIA_CHI`。
3. 导入 `imports/ztz85iia-probe/m1_rigid_probe.fbx`，本次采用整车替换 `whole_unit`。
4. 保存单位源定义与模型资源，确认源定义引用 `@mesh "type_85_iia_chi.fbx"`。
5. 检查预览中的车体、炮塔、炮管、贴图和 LOD，并确认编辑属于当前 Mod，状态为 `Active mod ztz85iia_model_probe`。
6. 检查报告是否有 `edits skipped` 或绑定冲突。本次成功导入显示 41 个预览部件；该数量仅用于本样例核对。

本次还通过 Toolkit 的本地 MCP 接口执行过单位选择和模型导入：`gui_units_list`、`gui_unit_select`、`gui_model_import_fbx`。调用需要使用当前 revision，避免使用旧状态。会话配置和令牌属于本机临时文件，不写入文档或 Git。

准备阶段如出现 `Mod source identity changed during preparation`，重新选择当前 Mod 后检查状态。本次曾出现过跳过编辑的问题，不能把预览出现模型当作已保存成功。

## 6. 回读模型，先排查尺度与坐标

使用 [compare_space.py](development/tools/model_probe/compare_space.py) 在 Blender 中分别导入原版 FBX 和 **Toolkit 保存后的 FBX**，测量所有网格的世界坐标包围盒，并记录关键骨骼矩阵。检查最终转换产物，不能只检查导入前的源 FBX。

本次记录：

| 模型 | 回读后的包围盒尺寸 X / Y / Z |
|---|---|
| 原版 Type_85_IIM | `0.179880 / 0.071675 / 0.100975` |
| 加载失败的 V1 M1 | `9.801448 / 3.533626 / 3.847878` |
| 加载成功的 V2 M1 | `0.196029 / 0.076958 / 0.070673` |

这些数值是该回读流程中的坐标值，不直接代表米；它们用于比较量级与坐标一致性。

V1 的主要异常是模型整体约大了 50 倍，且网格发生米到厘米的 100 倍转换，刚性节点位移却保留了原来的数值。V2 同时统一网格和节点缩放，并调整单位元数据、导出轴向；重新打包后用户确认模型可见。本次没有逐项隔离这些参数，因此不将某一个参数认定为唯一原因。

对应记录位于 `development/build/modeling/ztz85iia-probe/space-comparison.json` 和 `space-v2.json`。失败 V1 的 FBX、单位源定义、加载器配置和完整安装包保留在 `development/build/modeling/m1-injection/failed-v1-*`。

## 7. 构建资源包并注入

安装前关闭游戏，记录当前游戏文件清单及哈希，并备份当前数据 Mod 使用的基础归档。本次基础为已有的 Mod 0.4.0；这些备份不能混称为原版备份。

2026-12-06 先在 0.4.1 中移除 ZTZ-100 烟幕挂载并同步补丁模型包内 NDF；用户随后确认自动交战恢复，0.4.2 又按原样恢复该挂载。现在模型包内 NDF 直接还原为 0.4.0 的备份副本（`b338715d…`，`development/build/modeling/m1-injection/packs-0.4.0/`），与 0.4.2 数据包语义一致，加载器登记中的哈希也改回该值。

本次使用 Toolkit 的 **Repack** 构建资源包。该工具的构建与安装操作相连，确认游戏目录、清理范围及备份后再执行。构建输出位于 Mod 的 `.dist/`，然后安装到游戏的 `mods/ztz85iia_model_probe/`。

本机通过 MCP 执行 Repack 时遇到“GUI game field differs from loaded workspace”路径校验错误；检查实际目录后，改用 GUI 完成构建安装。没有通过更改游戏路径绕过校验。

### 本次安装到游戏目录的文件

| 相对游戏目录的路径 | 作用 |
|---|---|
| `version.dll` | WRG-Patcher 代理加载器 |
| `version_real.dll` | 本机 Windows `SysWOW64/version.dll` 的副本，供代理转发 |
| `mods/load_order.txt` | 启用 `ztz85iia_model_probe` |
| `mods/ztz85iia_model_probe/mod.json` | 模型包元数据 |
| `mods/ztz85iia_model_probe/blacktearemos_extensions.dll` | Toolkit 配套运行时扩展 |
| `mods/ztz85iia_model_probe/131544/NDF_Win.dat` | 包含新外观绑定的单位数据 |
| `mods/ztz85iia_model_probe/130278/131544/ZZ_3b.dat` | Toolkit 构建的资源归档 |
| `mods/ztz85iia_model_probe/48574/ZZ_1.dat` | Toolkit 构建的资源归档 |
| `mods/ztz85iia_model_probe/116084/130278/ZZ_1.dat` | Toolkit 构建的资源归档 |
| `mods/ztz85iia_model_probe/130278/131544/ZZ_1.dat` | Toolkit 构建的资源归档 |

共 10 个部署文件。加载器运行时还会生成 `mods/patcher.log`、`mods/patcher_version.txt` 等文件，它们与部署清单分开记录。

加载器将游戏的资源读取重定向到 Mod 包，模型注入未覆盖下列现有数据归档，也未修改 `WarGame3.exe`：

| 现有归档 | 注入前后保持一致的 SHA-256 |
|---|---|
| `Data/WarGame/PC/131544/NDF_Win.dat` | `7bcce13dd531b578e5231b2d9a2bf50e6fa852e02fbe1cd49c03672b8ad32dc0` |
| `Data/WarGame/PC/130278/131544/ZZ_Win.dat` | `5d0ee5e5fd7d4e3acf249c0cd24421468b895b21e358c494ecce3c7af8ebd603` |
| `Data/WarGame/PC/116084/130278/ZZ_4.dat` | `6757317d0d60d91c4143cde2de6cb9057ee23590ec0085b3eed768e3f59a7ffb` |

[install_probe.py](development/tools/model_probe/install_probe.py) 记录了首次部署时的文件预检、复制、哈希校验和控制器登记逻辑。它要求已有安装前快照与编译后的控制器，遇到现有登记或未知文件会停止；它并非通用的一键更新脚本。V2 更新通过 Toolkit GUI 安装，并同步更新了控制器配置中的包哈希。

## 8. 接入原版 / Mod 切换控制器

只恢复三个基础数据归档会留下模型加载器，仍可能读入模型包中的 NDF。因此，本次给控制器增加了模型加载器登记和切换逻辑，源码为 [Controller.cs](development/tools/controller/Controller.cs)。

本机登记文件：

```text
controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml
```

登记内容包括游戏绝对路径、配置版本、启用状态、模型包校验项，以及两个代理 DLL 的哈希。XML 声明使用 `encoding="utf-8"`。

- 启用 Mod：验证模型包与 DLL 缓存，从控制器对象缓存恢复两个代理 DLL。
- 恢复原版：将两个代理 DLL 移入控制器的 `loader-disabled/<事务号>/` 目录，保留可恢复副本；模型包可以留在 `mods/` 中，但不再通过该代理加载。
- 真正切换基础归档前先停用代理，基础切换成功后按目标状态恢复代理。
- 已处于目标数据状态时，也同步代理状态。
- 每次重新 Repack 后更新登记中的包哈希，避免把正常更新识别为损坏。

控制器入口为项目根目录的 `RDModController.cmd`。新增逻辑已通过临时目录中的回归检查，包括恢复时停用代理、启用时从缓存恢复，以及遇到未知 DLL 时停止；本轮没有为验证该逻辑反复切换真实游戏。

模型包包含完整的外观 NDF。以后更新单位数据时，需要同时检查模型包内 NDF 是否仍与数据 Mod 一致，避免运行时重定向覆盖后续数值修改。

## 9. 校验与游戏确认

[verify_injection.py](development/tools/model_probe/verify_injection.py) 执行只读检查：

1. 比较已安装文件、控制器和 DLL 缓存的 SHA-256。
2. 比较安装前记录的基础归档，确认模型安装没有改写它们。
3. 解包模型包 NDF，确认 `Unit_Type_85_IIA_CHI` 唯一存在。
4. 沿目标单位的外观引用检查高、中、低三个 Mesh 路径。

本次 V2 回读得到新的 ApparenceModel 对象 `126258`，三个路径分别为：

```text
GameData:/Assets/3D/Units/ZZ_Type_85_IIA_CHI/ZZ_Type_85_IIA_CHI.Ase2NdfBin
GameData:/Assets/3D/Units/ZZ_Type_85_IIA_CHI_mid/ZZ_Type_85_IIA_CHI_mid.Ase2NdfBin
GameData:/Assets/3D/Units/CHI/LODS/ZZ_Type_85_IIA_CHI_low.Ase2NdfBin
```

安装审计目录中的 `before.json`、`install-events.jsonl`、`installed.json`、`installed-v2.json`、`verification.json` 保存了本机详细清单和哈希。安装阶段记录中的 `game_launched=false` 是当时的状态，校验脚本本身也不启动游戏；该字段不代表后续没有启动。

验证应分开记录：

| 层次 | 本次结果 |
|---|---|
| 部署文件与基础归档校验 | 通过 |
| 单位外观引用回读 | 通过 |
| 加载器资源重定向 | 日志有对应记录 |
| 游戏军械库显示 M1 | 用户已确认加载成功 |
| 炮塔、炮管和炮栓动作、弹道、车轮 | 轴向修正版已通过用户游戏内复测 |

加载器日志成功只能证明加载和重定向链路生效。模型是否可见，需要游戏画面确认。后续修改优先做文件校验和模型回读，必要时再启动游戏。

## 10. 已知问题与后续记录

### ZTZ-100 主炮无法自动瞄准和开火，后续处理

用户实战反馈：调整后的 ZTZ-100 坦克主炮不会自动瞄准敌人并开火，用户报告复现率为 100%。原因未知，尚未开展定位。本项单独记录，不与 ZTZ-85-IIA 换模后的外观动作问题合并归因。

### ZTZ-85-IIA 炮塔不转、炮管横摆（已解决）

用户观察到，军械库中原版坦克会让炮塔左右约 20° 往复摆动；已安装的 V2 M1 炮塔不动，炮管左右摆动。

用户补充的实战表现：

- 换模后的 ZTZ-85-IIA（用户称“852A”）可以正常自动开火。
- 攻击侧面大角度的敌人时，炮塔不转，炮管向侧面最多转动约 20°。
- 炮弹仍从正确的炮口位置飞出，沿偏离炮管朝向的斜向弹道命中敌人。
- 攻击正后方约 180° 的目标时，整座炮塔竖直翻转约 180°，嵌入车体。该次游戏的加载器日志只读到了原来的 `ztz85iia_model_probe`，当时的轴向候选版仍只保存在 Toolkit 工作区。

原版数据包和已安装的 V2 模型包使用相同的主炮外观操作器。`ZAxisNode = Tourelle_01`，`YAxisNode = Axe_Canon_01`。两个包的玩法炮塔都设为 `360°` 水平旋转和 `−10°～+25°` 俯仰，主炮特效都引用 `Fx_Tourelle1_Tir_01`。回读 V2 FBX 确认炮塔外壳的蒙皮在 `Tourelle_01_geometry`，炮管蒙皮在 `Canon_01_geometry`，两者沿各自父节点接入 `Tourelle_01 → Axe_Canon_01 → Canon_01` 层级。炮口挂点仍是 `Canon_01` 的子节点。

对照原版 85-IIM 和红龙原版 M1 的原始 FBX 变换，两个原版的 `Chassis` 静止姿态都接近零旋转。V2 从 Blender 导出时在 `Chassis` 带入绕 X 轴 `−90°` 的旋转，Toolkit 保存的 FBX 仍保留该旋转。以原版 FBX 的 Y 轴为车体竖直方向、Z 轴为车体横向，V2 继承根节点后将这两个轴互换。后向目标造成炮塔竖翻约 180°，符合完整的水平瞄准角被用于错误轴的表现，也超过了外观操作器的 `+25°` 俯仰上限。

### ZTZ-85-IIA 负重轮绕竖直轴转动（已解决）

用户实战反馈：换模后的 ZTZ-85-IIA（“852A”）负重轮位置和初始摆放正常，但行进时绕竖直轴在水平方向旋转，没有绕车轮轴滚动。用户观察到旋转速度似乎正常。

V2 的 18 个车轮网格分别刚性蒙皮到 `Roue_D1…D9`、`Roue_G1…G9`，各自挂在同名轮位的 `Roue_Elev_*` 下。原版和 V2 高模启用相同的 `Chassis` 和 `Tracks` 外观操作器，中模、低模及损毁档都禁用这两项。因此，冻结源 Blender 动画后，红龙高模仍能驱动车轮。V2 轮轴继承的根旋转把原版横向轴转到竖直方向，与实战现象一致。两种症状可先用同一项坐标修正隔离验证，再分别检查炮塔和轮组。

### 统一轴向的修正版

在第 4 节的 Blender 命令末尾加 `-- --axis-probe`，输出到 `toolkit-workspace/imports/ztz85iia-axis-probe/`。候选版将 FBX 坐标转换写入网格顶点及各枢轴的局部基底，继续使用 V2 的导出比例、坐标元数据和节点层级。Blender 回读逐点比较了 85 个网格和空节点对象，最大坐标差约 `1.35×10⁻⁸`，包括轮心和炮口挂点。候选 FBX 的 `Chassis` 恢复至近零旋转，炮塔和轮组的轴向与原版参照一致。

Toolkit 将候选版保存到独立工作区 Mod `ztz85iia_axis_probe`。保存后回读确认 `Chassis` 旋转约为 `0°`，41 个网格的蒙皮归属、关键节点的父子层级和模型尺寸与 V2 一致。导入时沿用 V2 的面朝向。

收到正后方目标触发竖翻的实战报告后，已构建候选包，逐成员比较游戏当前使用的归档。部署将两个更新后的 `ZZ_1.dat` 装入现有的 `ztz85iia_model_probe`，其中变化的是一份模型 SPK 和四份骨架 SPK。单位 NDF、其他资源包、运行时 DLL 和加载顺序的哈希与部署前相同。控制器登记已更新这两个归档的哈希，原部署和比对结果保存在 `development/build/modeling/m1-injection/axis-probe-deploy/20261207-192610/`。重启游戏后，加载器日志确认两个归档已重定向到新文件。游戏内验收分别看军械库炮塔水平摆动、实战正后方约 180° 跟踪和炮口特效、近景直行时的车轮滚动。

用户在游戏内复测后确认表现全部正常。炮栓和炮管横摆、炮弹斜射、炮塔不转、瞄准正后方时炮塔竖翻嵌入车体、车轮绕竖直轴转动均标记为已解决。军械库背景与大角度镜头的轻微异常随本轮报告一并结项。

本地审计结果保存在 `development/build/modeling/ztz85iia-probe/` 的 `installed-appearance-audit.json`、`fbx-rig-audit.json`、`fbx-axis-candidate.json`、`rest-axis-candidate.json` 和 `fbx-axis-toolkit-readback.json`。

### 资产完善项

- 完整履带材质适配可单独评估。V2 左右履带分别绑定 `chenille_d`、`chenille_g`，原版 85-IIM 和红龙原版 M1 使用 `chenille_droite_01`、`chenille_gauche_01`。当前 FBX 使用普通颜色贴图，额外机枪主要作为外观。[Toolkit 材质和动画参数](https://blacktearemos.github.io/WGRD-Mod-Toolkit/parameters/visuals/)
- 材质采用三套简单贴图，未完成 WARNO 材质效果的完整转换。
- Toolkit 曾报告 11,914 个三角面中有 5 个绕序相关警告，本次保留原面朝向，没有全模型翻面。
- LOD 优化、阴影和独立损毁模型仍可继续完善。

## 11. 将同一流程用于中国 ZTZ-99A

使用 Xdhsqj 的 [ZTZ-99A Main Battle Tank](https://www.thingiverse.com/thing:4324227)，原件许可为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。作者公开了车体、炮塔、炮管、附加装甲、裙板和履带分件。打印用的一体履带含有轮毂，因此按原件轮组分布重建了左右履带与 16 个独立轮轴，并制作了游戏用迷彩纹理。

[prepare_ztz99a.py](development/tools/model_probe/prepare_ztz99a.py) 接受解压后的 STL 目录和输出目录，生成 Blender 场景、内嵌材质的 FBX 和立绘 PNG。高模共 12,974 个三角面。Toolkit 保存后的 FBX 已回读核对 `Chassis` 近零旋转、主副炮父子层级、炮口挂点及各轮轴蒙皮。与 852A 的过程一样，必须检查 Toolkit 保存后的产物和游戏资源包。

新单位内名 `Unit_XJU9_ZTZ_99A_CHI`，国别 `CHI`。价格 170、出产年 1995、可用量、武器及车辆参数沿用朝鲜 T-90S。升级前置改为中国 ZTZ-85-IIA，移除了继承自朝鲜的预设 AI 卡组引用。新版沿用现有 `ztz85iia_model_probe` 的加载入口，合并 852A 已验证的外观、ZTZ-100 的 Smoke Self 数据和 23 个国家通用卡组的 100 点配置。独立游戏立绘由同一 ZTZ-99A 模型渲染，朝鲜 T-90S 继续使用原有立绘。

构建工作区 Mod 为 `ztz99a_chi`，导入和渲染文件位于 `toolkit-workspace/imports/ztz99a/`。本地部署前备份、回读与校验位于 `development/build/modeling/ztz99a/deploy/`。

### ZTZ-100 的三维模型（2026-12-07）

中国 ZTZ-100（单位 `20067`，内名 `Unit_Type_85_III_CHI`）使用 MakerWorld 上 wannawow 的沙漠迷彩打印套件制作新模型，比例参数、节点层级和导出方式沿用本节。源为 6 个打印盘 GLB，零件需要重新装配；车体下壳、上甲板、后甲板和无人炮塔/主炮按 28 页装配说明落位，轮组与履带按套件轮廓重建。高模 10,074 三角面，Toolkit 回读包围盒 `0.2005 / 0.0820 / 0.0655`，三档模型路径与主副炮操作器正确。

构建时 unit-clone 回放因三个武器共用 `weapon_effet_tag3` 而拒绝构建，给两个额外挂载分配 `weapon_effet_tag4/5` 并别名原事件后通过。本机 MCP 的 Repack 仍受 `GUI game field differs from the loaded workspace's game directory` 限制，最终用 Toolkit GUI 的 Repack 按钮完成。构建产物替换进 `mods/ztz85iia_model_probe/`，保留 `ZZ_4.dat` 立绘包并更新控制器哈希。详细记录见 [ZTZ-100 换模记录](development/build/modeling/ztz100/README.md)。


## 12. ZTQ-15 与歼-20 复测问题（2026-12-08）

852A 的 M1 绑定问题仍保持用户已验证解决。本节是另外两个新单位的未关闭问题。

| 问题 | 本轮修改 | 状态 |
| --- | --- | --- |
| ZTQ-15 炮塔黑色 | 清除未使用材质槽，车体与炮塔合成独立单材质图集，重新加载新图片后内嵌打包 | 用户已确认颜色正常 |
| ZTQ-15 车轮偏心 | 拟合轮缘圆心，重置轮子局部变换和父逆矩阵 | 用户已确认转轴正确；另发现上方小组件随转，已分离待复测 |
| ZTQ-15 机枪不转、无枪口火焰 | 拆出机枪，绑定第二炮塔及俯仰轴，增加对应枪口挂点和射击效果绑定 | 已安装，独立蒙皮回读通过，待跟踪与开火复测 |
| 歼-20 点击崩溃 | 退回原版已注册 AIM 弹药，恢复挂载模块的原版场景选择器，同步 TypeUnit 名称 | 已安装，数据回读通过，点击与实射尚未通过游戏验收 |

本轮没有将这些问题标为 resolved。导弹面板暂保留 AIM-9M / AIM-120 名称。备份、失败候选和修正经过见 development/logs/2026-12-08-model-refinement.md。最新检查结果位于 development/build/modeling/refinement/feedback-install-check.json。


### 歼-20 最新验收状态

用户已确认军械库注册和对局内调用通过。飞行员附加外观已移除，导弹已独立命名 PL-10 / PL-15，外观与名称仍待单独确认。

| 问题 | 复现与当前状态 |
| --- | --- |
| 主预览不在中心 | 单机编队候选后，用户确认展示中心恢复正常；已解决 |
| 两侧额外机体持续存在 | 编队生成数/上限从 4 恢复原生飞机的 1 后，用户确认切换单位不再残留；已解决 |
| 机体贴地、起落架穿模 | 主机体及所有骨骼/挂点上移 0.025 导出单位，独立原生起落架保持不动。三档模型包已安装，待游戏验收 |

主预览与背景残留已分别获得用户通过反馈。剩余起落架高度问题独立处理。详细经过见 development/logs/2026-12-08-model-refinement.md 第四轮记录。

### 原生飞机代码与注册对照

新增只读脚本 `development/tools/model_probe/audit_j20_native.py`，以原生歼-7C 和 F-16C 为参照，递归比较引用对象及属性原始类型，同时检查 TOPO、EXPR 导出路径和 DescriptorId。歼-7C 对照共检查 223 对对象，没有发现位置模块、相机跟随参数、主外观控制器、场景选择条件或引用对象顶层状态的异常差异；没有重复导出路径或 DescriptorId。武器、双发动机效果、飞行员移除等有意差异单独保留。

真正发现的异常位于 `CompanyUnit → CompanyDescriptor → UnitListCompany`。原生歼-7C/F-16 的 `NbUniteInCompagnieToSpawn=1`、`NbUniteInCompagnieMax=1`，歼-20 构建源和安装资源却均为 4。已改回 1；完整外观保留，模型及坐标不变。候选快照 `12-j20-native-company`，相对上一完整候选仅对象 126364 的这两个字段改变。此前只保留机体的诊断版未经用户验收即被本候选替代，不能当作排除附加外观问题的证据。用户实测已确认单机编队修正同时解决主预览异常和切换后残留。

## ZTZ-100、Type-100 SCV 与 CN093（2026-12-15）

这两张新卡的存档编号为 1008、1009。1007 仍留给海军组合。1010 至 1013 对应重、中、轻合成旅步兵和海军陆战队，运输选择首位为 SCV，保留其余原版选择。原来的 20067 从本机未修改的 131544 基线恢复 ZTZ-85-III，包括关联对象、名称和兵牌。不要从已安装的测试层复制它。

### 美术构建

- 本机输入为用户提供的 `development/build/model-sources/CHI` 下两份 3MF、CN093 GLB、阅兵涂装照片与展台参考图。3MF 使用打印色分区，配色和块形按照片重绘，车体和炮塔用各自的沙漠数码图集，履带保留深色。CN093 整机和桨叶使用 SCV 图集。项目标记库提供星徽和字符。参考了[模型说明](https://3dgo.app/models/makerworld/1775345)和[阅兵图片](https://img1.xinmin.cn/xmwb/2025-09-03/6-70903.pdf)。外部素材与生成文件都留在本机。
- 先在 Python 运行 `collect_type100.py`，再用 Blender 的 `prepare_type100.py` 分别导出 Z100、Z100FS。用 `prepare_hj10_art.py` 和 `prepare_scv_fpv.py` 生成独立游戏模型，最后用 `preview_type100.py` 检查三个场景。源文件保留外链，Toolkit 导入副本可嵌入贴图。GLB 导入时要防止继承的旧图片覆盖新图集。
- 在 `wz8_chi` 的四份独立单位定义里替换供体资源和旧的网格引用，重新导入整个单位。保存后逐一执行 `strip_pilots.py`，重新载入 Mod，再 Repack。最终导入器对两车分别提示 7/58807、1/42580 个可能内翻的三角面。已重算法线，保留局部几何，未整体翻面。
- ZTZ-100 顶部模型使用独立的 `Tourelle_02`，跟随 HMG 的 `tourelle2` 属性。SCV 两侧各两个外观挂点由同一个游戏库存控制，预览脚本单独放置四个展示模型，车体网格不包含这些模型。

### 重装检查

以两份 3MF 内的成品照、ZTZ 装配图第 27–28 页、SCV 装配图第 20–21 页为主，检查正面、侧面、俯视和后上方。保留原件的斜面车底，移除通用底盘的外露方块和 SCV 重叠的圆柱占位体，补回 ZTZ 的首尾面板。侧裙和车号分层，星徽与编号放在最外面。两款车保留项目的动态履带和轮组。车体外板、细部和标志是游戏化重建，未逐件复制打印套件。

直接把 Blender 导出的 FBX 盖到 Toolkit 的 assets 目录会跳过刚性骨架转换，导致 Repack 的 file/mesh identity 检查失败。重新导入时从这两个工作副本暂时解除旧的 @mesh 并移开对应缓存，重载后分别走 whole_unit。确认转换后的 FBX 含 Deformer、车身根节点 Chassis 和正确的嵌入图集。去掉自动追加给这两份临时定义的 effect binding，保留原有项。正式安装前只撤销本次 Repack 追加的 wz8_chi，复核原有加载项和战役清单。

### 离线回读与实战检查

`weapon_targets/type100.py` 检查原车基线、价格与编号、四个运输组合、炮塔属性、库存、外观、网格缓冲区和材质。检查 CN093 时同时比较源 PNG、导入 FBX 的内嵌图片，以及最终归档中地面和空中两组 TGV 的内容哈希交集。只看 Blender 预览无法排除旧归档。

实战仍需分别观察 HMG 独立转向、两种目标的伤害和共用库存、挂载逐枚消失与补给回挂、两架 CN093 同时在场以及步兵装卸。离线验证不代替这些观察。

### 2026-12-16 组装、兵牌与车载 FPV

ZTZ-100 依照套件装配图第 13–15 页和源零件的水平偏移重排。原来的长内板错放在两侧，导致正面两端前凸。改为中心件 4、内板 2/29、侧板 6/8 和最外层 41，屋顶及后段沿用同一基准。正俯视相机沿世界 Z 轴投影，避免观察角度引入横向偏差。SCV 前盖板、紧固件和观察窗一起沿前斜面调整。

SCV 原先只有单独的小模型跟随第二炮塔。现在将套件的 18、42、53、70、164 一并绑定到车顶的 Tourelle_02，404 绑定到它的俯仰子节点。榴弹发射器沿用 tourelle2 和原有特效，水平旋转范围为整圈。Blender 预览脚本在内存中旋转该节点，检查上部模型和特效一起转动，机炮与四个外露挂点不动，随后恢复预览姿态。

原版小槲树的 85487 以每组 4 发、组间 20 秒记账。SCV 保留原有短间隔，两组共 8 发。小槲树的外观模板没有独立挂载生成器，SCV 继续用独立生成器控制四个外露模型。实战需要检查首组打空、第二组回挂和补给。机炮为主栏，榴弹发射器第二栏，红箭-10 两种弹种共用第三栏。FPV 保留第四库存和原有 INVENTORY 标识，挂点的界面索引设为 -1。

第一次军械库复测看到 ZTZ-100 新炮塔和 SCV 的四枚挂载，SCV 显示 8 发及 20 秒，FPV 已隐藏。只调整库存索引和界面索引，兵牌仍按炮塔遍历顺序显示为机炮、红箭-10、榴弹发射器。因此将第三栏拆到独立逻辑分组，外观选择器一并改为 tourelle3，实体挂点仍跟随主炮塔。回读同时检查遍历顺序和界面索引。

CN093 使用独立伤害配置，四面游戏护甲从 1 升至 2，生命仍为 5。车载 FPV 按带 FPV 标签的车辆清单放行移动中的放飞和飞行控制。步兵保留移动锁定，恐慌和既有半径规则不变。策略测试覆盖车辆移动、步兵移动及恐慌，不能替代实战复测。

### 军械库切换时崩溃

第一版在中国 TNK 栏从 ZTQ-15 切换至 ZTZ-100 时发生读取地址 0x10 的访问异常，转储为 `131545_Wargame Final_6df1.dmp`。画面已刷新价格与 AP，场景仍显示上一张卡。外观查询缺少对应条目。组装脚本先把剩余外板绑定到了 Deck_Trim，再调用 finish_chassis，导致 Chassis 根节点绑定时顶点和面已经清空。两辆车共用这个流程。

修订版将最后一组外板直接交给 finish_chassis。导出时检查 Chassis 直接拥有非空网格，打包阶段复查外链主文件和 Toolkit 骨架。两车面数、材质与游戏数据均不变。对比两版安装归档，仅 116084/130278 和 130278/131544 下的 ZZ_1.dat 改变。

军械库复测已看到完整的沙色 ZTZ-100 正面和侧面，兵牌显示 220 分、AP 23，ZTZ-85-III 独立保留。切换到 INF 的 LU ZHANDUI + Type-100 SCV 组合，显示 25 + 80 分、LZ162 编号和独立外露挂载。上述画面由用户切换时观察，未进入战斗。

## 美台战术外观二次检查

[战术名单](campaign/story/tactical_cards.csv) 标出 228 个实战单位的来源。仅战役对象不进入这条导入流程。主体 74 套，其中 25 套以提供的素材为基础，49 套在 [strait_shapes.py](development/tools/model_probe/strait_shapes.py) 中按族分开制作。另有 23 套独立起落架、12 个士兵网格和 16 个挂载。多个改型可以共用一套主体，F-35B 仍和 A 型共用机身。保留近似原型的型号须从名单中单独核对。不能把同系列替代说成每个子型号都有专模。

1. 在 D 盘工作区用 `RD_CHI_BATCH=ustw`，沿用模型工具与 runtime、audit、tools 的 Python 路径。资料由 `strait_refs.py` 和 `strait_photos.py` 缓存，出处在 `development/build/ustw/refs/<代号>/sources.json`。机体草图与尺寸表见 [strait_catalog.py](development/tools/runtime/weapon_targets/strait_catalog.py)。参考图质量差异很大，同型照片不足的部位按近似处理，尤其是舰底、轮舱内侧与弹翼。六面及斜视图是本机生成的核对图，不能当成已经取得了每个角度的实拍证据。
2. `strait_mesh.py` 处理机体和装备，`strait_soldiers.py` 以 S02191 和陆战队 90 的关节顺序校准。台军先删旧头具的独立连通域，再收净与面部焊接的头顶和帽沿。新盔帽跟随头骨。美军四套外观沿用各自躯干与腿部衣料。六类外观的 A、B 两版都切除旧袖，用与 S02191 相同的双臂顶点和蒙皮权重接回肩部，袖子分开配色。按顶点逐点比对，最大偏差须小于 0.00001 骨架单位。保留原版 41 骨顺序。
3. F-35 机轮要分前轮、左主轮和右主轮核对。前轮和主轮的收放轴不同。检查每个轮组最低点、横向分离、轴距和机腹间距。机体的 UV、玻璃、座舱内饰保留，原飞行员和头盔单独排除。机身、起落架的独立 FBX 由 `batch46_export.py` 输出。逐件调用 `strait_revise.py import`，检查 `strip_pilots.py` 记录与 `batch46_roundtrip.py`，重新加载生产 Mod 后重打包。打包会临时增加 wz8_chi，恢复先前加载顺序后再构建和部署。
4. 立绘用 `strait_portraits.py donors` 读取上轮已验证的单位和模型关系。在 Blender 中运行 `strait_card_sources.py` 读取原型形状。再运行 `strait_portraits.py`，使用各机体、士兵、车辆和舰艇的本地材质独立绘制兵牌。打包后按实际字典路径读取每一张的 TGV，并验证游戏引用、解码及哈希。
5. [挂载关联](development/tools/runtime/weapon_targets/strait_stores.py) 限于确认过锚点的机型。按库存编号、实物挂点和挂载索引回读可见与空分支。内置弹舱、超过当前物理挂点数的备弹不额外悬空显示。实战发射、再装填、模型切换与远近景仍须分别观察。
6. 最后运行 `strait_check.py` 和 `strait_register.py`。本地留档 `inspection.csv`、`wheel_clearance.csv`、`final_lods.json` 和每个部件的 `check.jpg`、`saved.jpg`。士兵用骨骼和网格回读代替载具的 saved 视图。近面和有向体积数据只作候选定位，开口薄壳的有向体积不能直接判为反面。

### 美台兵牌和回归检查

- `card_rows.py` 分国别和兵种处理。只让后勤同类指挥车、指挥直升机、补给车和补给直升机与原版合排。防空机炮按主武器，防空导弹按能否打直升机分排，排内红外在前，之后按价格。步兵购买选项保留各班指定载具。
- RD0563 起台军自制兵牌归属 NOR。立绘不画旗，统一包通过 `taipei.textures(replace_nor=True)` 替换 NOR 的普通与长条旗，南非恢复原旗。原版挪威单位也会显示这两张新旗。单独构建战役资源时不默认改 NOR。不要替换北约通用旗。原版对 Factory 12 在兵牌及详情里强制显示阵营旗。统一包在三个界面入口用 `showroom_purchases.h` 的美台海军单位标识表选择原有国别分支。未入表的原版军舰保留阵营旗，不改变国家归属与组卡规则。
- `strait_icons.py` 和 `weapon_art.py` 负责剪影，同一武器的弹种可共用图。新增武器名缺图应中断构建。资料包括 [T65K2、T91](https://www.mnd.gov.tw/en/File/20524#page=5)、[T75、T93](https://www.mnd.gov.tw/en/File/54781#page=32)、[Mk 45](https://www.navy.mil/Resources/Photo-Gallery/igphoto/2002445030/)、[M197](https://www.gd-ots.com/wp-content/uploads/2024/05/400003096-20mm-M-197-Gatling-Gun.pdf#page=1)。货车轮廓补充参照 [M1083](https://www.generalstaff.org/CDA/Veh/FMTV/FMTV_M1083.pdf#page=1)、[M1075A1](https://oshkoshdefense.com/wp-content/uploads/2018/12/17392_PLS-M1075A1_LowRes_4.29.2015.pdf#page=2)。
- 回读四类目标的上下限和两种旗帜。萨德 US192 为临时游戏平衡设置，8 发、仅对固定翼 7000 米。此项没有增加战略反导机制。MIM-72 等红外导弹不再继承爱国者的雷达制导属性。检查 `Caliber` 时须同时检查 ECM 标签，原版的 SALH 和半主动雷达分类会读取该字段。按 Brainstorm 分开制导属性，不能靠只改本地化词条重命名供体。[雷霆 2000](https://www.ncsist.org.tw/csistdup/products/product.aspx?catalog=8&product_Id=282) 的 MK15、MK30、MK45 分别是 117、180、230 毫米火箭弹。[Mk 22](https://www.army.mil/article/244821/) 暂按 .338 Norma Magnum 配置，游戏显示 8.6 毫米。美台剪影和弹药说明回读结果位于 `development/build/ustw/armory`。
- 原版音频输出停滞时，混音队列会阻塞退出。保留主线程清理顺序和原版等待逻辑，仅当输出缓冲已满且读指针连续 50 次不动时，沿用原版无输出时丢弃一帧的处理。复测需观察主菜单退出后进程、锁文件和崩溃转储，不能只看窗口消失。

### 0.52 本机复核记录

- 离线回读覆盖美军 151、台军 77 项平台与班组，展开任务后为 212 加 94 张兵牌，分为 159 组。306 份立绘哈希各异。583 条武器记录对应 127 个显示名、89 张剪影。55 张载机兵牌共登记 314 个外露挂点。按独立模型及部件检查 125 项，F-35 与 F-35C 保存后三轮最低点最大高差为 4.6 毫米。
- 本机离线军械库抽查了萨德射程、AC-130J 的 105 毫米炮、M249 和 T75 的 5.56 毫米弹、M72A7 的 66 毫米弹、台军标枪组白盔和轻装步兵军帽。空中突击班及台军步兵行内先列车辆再列直升机。伯克 III、成功级、F-35B 的列表和详情均显示对应国旗，立绘没有第二面旗。F-35B 起落架可见。成功级、伯克 III 切入时是近景，舰艏和舰尾未同时入画。
- 音频修改后，本机三轮均经主菜单正常退出，最后一轮连续进出两次军械库。退出后游戏进程、锁文件消失，未新增崩溃转储。此记录限本机输出设备。步兵行军、卧射、换武器、挂载离架与补给，以及联机同步均未在本轮实战验证。
