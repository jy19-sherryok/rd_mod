# 0.49 地面、旋翼与舰艇尺寸复核

军械库重复配车的原因、筛选位置和回归用例见[兵牌与购车表](CHI_ROSTER_049.md)。本轮不改兵牌、弹药、射程、装载规则或战场运动参数。

## 量尺和范围

读主包与战役覆盖表生效后的单位，解出主外观全部选择器，按网格路径归并。量取模型 SPK 中未取整的最大、最小坐标之差。固定翼、步兵和使用建筑描述符的 23 个原版基地不在这三类中。自建前沿基地仍列在地面。舰载机的购买代理按所指飞机归类，登陆坦克按地面归类。单买、搭车、空降、舰载和登陆副本分别留记录。

| 基准 | 包内量距 | 采用的分母 | 每米游戏单位 |
|---|---|---|---|
| 地面 M1A2，19391 | 炮向前长 2160.3、宽 802.3 | [GDLS 的 387 与 144 英寸](https://international.gdls.com/english/products/ABRAMS/M1A2.pdf)，两轴比值取平均 | 219.557 |
| 旋翼 Mi-8T，20462 | 纵向 5133.5 | [捷克民航局 Mi-8 适航资料](https://www.caa.cz/wp-content/uploads/2024/03/ZSLZ-Mi-8_Vydani-6.pdf#page=6) 的全长 25.24 米 | 203.387 |
| 舰艇 071 | 舰艏至舰艉 43651.6，排除独立尾门 | [Janes 对 071 的估计](https://www.janes.com/defence-intelligence-insights/defence-and-national-security-analysis/china-evolves-amphibious-capabilities-with-regional-implications) 为 210 米 | 207.865 |

米-8T 的静态五叶桨横向投影只有约 20.12 米，不能当作直径。对旋翼使用绑定姿态的轴心到最远桨尖的平面距离乘二，并核验导出与成品的三轴尺寸。区分静止全长、旋翼扫掠范围和去除桨叶的机身长度。车长可能含炮管，车宽可能含后视镜或折叠支腿，车高可能含天线。舰高含水下部分。

0.49 共测量 1695 个描述符的 5033 条网格引用，其中模组涉及 144 个描述符，按外观合并为 81 套地面、19 套旋翼、12 套舰艇。旋翼包含两套微型 FPV，舰艇含复用的现代级。原版全表是尺寸清单。模组主表区分公开参考、既定建模值、装配尺寸及只量外包的项目。仅装配一致不代表真实装备尺寸已得到确认。

## 修正记录

- 直-8G 使用的供体已带军械库缩放，旧版再乘 0.666 和地面换算系数，同时将桨盘横向压扁。移除重复变换，仅收窄 G 型机舱，主尾桨绕原轴校准。按[垂直飞行协会直-8 数据](https://vertipedia.vtol.org/aircraft/getAircraft?aircraftid=438)取家族外廓 23.05 米和主桨 18.90 米，尾桨按[直-8 系列研究](https://www.mnd.gov.tw/en/File/33999#page=7)取 4 米。G、L 和 L 补给版的静止全长均约 23.00 米。G、L 子型的精确尺寸尚无单独测绘依据。
- CN002 的开放壳面以相反绕序提供背面。以往在装配和整理两次无向去重，给右舱门留下贯通孔。现在只合并相同绕序的循环排列，保留反向面及相应 UV。直-8G 成品回读 30506 个三角面，含 13943 对反向薄片，未检出同向重复。机侧附件移至机身，射击点随俯仰轴。右侧舱门局部使用开启背面剔除的逐像素覆盖检查。
- 直-20 五款共享同一套机身与桨轴标尺，保留各自涂装、舱门枪、挂架和舰载附件。[公开估计](https://www.globalsecurity.org/military/world/china/z-20-specs.htm)主旋翼在 16.2 到 16.5 米之间，本项目取 16.36 米，模型桨尖量得约 16.38 米。静止总长由陆用 15.21 米、舰用 22.64 米统一到约 20.10 米。
- 直-10、直-10A、直-18F、直-19、直-21、虎鲸舰载无人机及两套 FPV 从地面换算调整到米-8 换算。地面接触点固定，所有关节、桨轴、武器和挂点一起变换。[Shephard 的旋翼机资料](https://mags.shephardmedia.com/legacy-handbooks/MA2022.pdf#page=77)与[直-19 资料](https://mags.shephardmedia.com/DH/DH0117webmagkb-plus/pubData/source/DH-01-17-webmag.pdf#page=40)用于量级复核。直-21、舰载无人机和 FPV 沿用模型设计尺寸。保留复用原版米-8T 的米-171、直-9、卡-27。
- 早期 ZBL-09 和指挥型使用 [8.00 × 3.01 米基准](https://www.forecastinternational.com/archive/disp_pdf.cfm?DACH_RECNO=1188#page=2)。CN003 后续五款只按车长缩放，轮胎外沿已有 3.146 米，底盘总宽达到 3.292 米。ZSL-10、ZSL-10 CMD、ZBL-09 REC、PLL-09、DUIKANG 的底盘、固定扩展件、车轮及轮轴统一到前批宽度。轮胎外沿约 2.877 米，保留炮塔与炮管原尺寸。猛士系列沿用[长轴车 5.8 米](https://dongfengmengshi.com/models/pdf-csk141)和指挥、侦察、反坦克 5.35 米两套方案，短车型号和轴距仍待确认。
- 071 以外的自建舰艇相对项目长度目标偏差在 1% 内。[Naval News 的舰长及加长甲板资料](https://www.navalnews.com/naval-news/2020/08/shipyard-in-china-launched-the-25th-type-052d-and-8th-type-055-destroyers-for-plan/)用于核对 055、052D 和 052DL。保留舰体、原版现代级及甲板挂点。

## 重建与证据

1. 缓存和参考图留在本机。参考路径为 `development/build/chi49/photos`、`photos2` 的来源索引，另有 `chi47/refs`、`china-next/refs`、`chi48/refs`。按图片本身识别型号，剔除搜索结果中的异型。源模型、装配和回读成品分别做六正交及六斜视检查。底面、机腹和部分改型缺少可量取的真实正投影，只对照可见斜照、原始模型和同族尺寸。
2. Blender 后台执行 `prepare_z20.py` 后执行 `rotary_capture.py`。使用 `RD_CHI_BATCH=chi47` 的 `batch47_sources.py` 重新扫描 Z8BASE 与 Z20BASE，再运行 `batch47_rotary.py Z8G Z20F`。切勿使用上一次缩放前的供体缓存。直-19、直-21 与 ORCAVT 使用 `china-next` 缓存，其余本轮模型使用 `chi47`。
3. 批次模型由 `batch46_export.py` 导出。整车或整机从 bridge 的独立 FBX 逐件导入。直-8L 运输和直-20 运输额外执行 `batch46_import.effects(["Z8LTR", "Z20TR"])`。两者的第二组发射点需在导入模板中也有相应通道，否则 Toolkit 会拒绝整批输出。正式武器由各自单位配方生成。执行 `strip_pilots.py` 后运行 `batch46_roundtrip.py` 回读。重载 Toolkit Mod 再 Repack。导入前后均检查接地、桨盘、法线和层叠面。反向双面开口件单独计数。深度接近的轮廓交点需看多角度图，不能仅凭像素总数认定整件无闪烁。
4. 执行 `development/tools/audit/chi_scale_checks.py`，分别带 `--sources`、`--geometry` 和 `--pack <ZZ_1.dat>`。检查压缩顶点与索引缓冲、三级网格、骨架矩阵和挂点。执行 `chi_scale.py --mods <游戏的mods目录> --before <旧audit.json> --strict` 回读战役在后的生效 NDF 和主包网格。若无前次数据可省略 `--before`。输出默认在 `development/build/chi49/scale`。精简生成物不进 Git。

## 验证边界

本轮重新导入 14 套直升机、2 套四旋翼和 5 套轮式车。21 套独立贴图均已核验，成品回读没有同向重面。打包和安装后两次检查合计覆盖同一批 63 个 LOD，检查网格、索引、骨架、轴心、挂点和无飞行员绑定。FPV 有三档资源，兵牌运行时选择器只引用一档。用包内轴心离线转动关节，图中标出的深度近邻和局部朝向异常仍是筛查信号，不能据此保证任意视角无闪烁。直-8G 的三个轴向异常比例均降至零，舱门局部无遮挡缺口。

正式主包和战役覆盖包均保留 249 张中国正式兵牌的编号。21 个主班和 4 个空降班的 95 种购买组合无重复，其中 8 个班各有一个 ZSL-10。此次启动后确认可进入军械库。修正后直-8G 的游戏材质、旋转细节及五款车的游戏画面由用户自行查看。未执行本轮战场起降、交叉换乘或联机验证。
