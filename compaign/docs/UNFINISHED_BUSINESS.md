# unfinished business 战略地图预览

本机游戏的 Solo 列表保留五个原有条目，新条目在 Climb Mount Narodnaya 下方。双击 unfinished business，再点 Launch。第 0 回合可选中棋子查看编制。等待一次或两次 End Turn 恢复行动点后，左键选中棋子，右键点击可达的相邻陆区。

## 太平洋方向与海上设施

当前地图由 53 区地理底图和 `pacific.json` 中的分区编辑记录重建。新边界复用原始顶点，新增交点单独存放。西南海域消除切割产生的细长碎片，五组近邻交点合一，保留 125 条通路及 32 处原有设施。场景现在使用 42 个攀登纳罗达峰战区和 22 个第二次朝鲜战争战区的独立战术图引用。三明、花莲保留原开局键。旧存档未验证，请新开战役。

- 夏威夷沿太平洋最右侧内边界划出陆区，底图仍为海面。没有相邻通路。使用 Nagasaki 的机场与第 132 号美军航空编制。
- 关岛方向以 Naval Sector Bravo 为内部键，保留蓝方归属、红方禁入与原来的海路。北部机场的生产列表指向空运形态 734，开局引用 150，卸载返回 840。两种形态在本战役内共用美军步兵的编制说明和单位清单。预览版未开放购买表。
- 海陆通路写入战术入口和空中移动标记。二次朝战中青岛至 Bravo 的链接有战术入口标记，大田至 Delta 的链接有空中标记。两种标记的作用需分别测，不能据此推定允许舰艇开上陆地或无港重新装船。参见[原版装卸记录](2nd-korean-war/README.md#运输形态与装卸)。
- 海军修复点用原版 CN_REFIT_KYTAKYUSHU 中立描述。只在临时项目中放置并回读过，默认地图未指定修复点。实机观察到第 0 回合战略地图，未逐项实测海外驻军、装卸、修复和海陆移动。

## 四倍战略地图

当前包使用 53 区宽图，东西和南北距离各放大 4 倍，地理范围不变。可玩范围约为 11,199,552 × 7,864,320。正方形地形边长 13,119,552，东、南两侧补海，供倾斜视角显示。补海不增加战区。放大前的安装包、清单和项目备份在本机 `compaign/backups/before-wide-4x/`。

- 镜头保留 800 米近景，另两档改为 12,000 和 14,000 米。高空俯角逐步加深到 56° 和 59°，防止远端被裁成黑屏。平移速度上限从 251,000 提到 1,004,000，滚轮系数和单步上限同步放大 4 倍，保留最远端的减速限制。
- 在 basecamera 末尾追加独立曲线。原有对象保持不变。游戏的战役管理器仍会选用共享镜头，故通过 WRG-Patcher 加载 `ub_camera.wrgp.dll`。仅当地图尺寸与专属镜头标记同时匹配时切换曲线，退出时恢复。用屏幕四角在海平面的投影约束镜头，保留边缘岛屿的操作空间。构建和安装均核对游戏程序哈希，更新游戏后需要重新核对版本。
- 参考第二次朝鲜战争底图，用灰褐色山地、灰蓝色海面和海岸阴影表现地形。阵营色、边界和地名交给游戏绘制。海平面为 6,450，战区顶点、地名锚点、通路和设施采样同一份 L16 高度场。两档 TMS 及地形遮挡树调整水平尺寸，仍保留模板的三维起伏，沿岸斜视可能有偏差。
- `camera.cmd` 在编译插件前运行四角投影测试，覆盖三种画幅和 800 到 14,000 米。离线游戏以 2560 × 1440 检查过近景、滚轮上限、四边平移和反向返回。最高处部分地名和棋子会淡出。平移实测用鼠标贴边，WASD 仅回读参数。未验证旧存档。

## 复现和回滚

使用项目现有 Windows 环境、Python 3.11、NumPy、Pillow、SciPy、Arial 字体和带 wmv2 与 libvpx 的 FFmpeg。依赖本机的原版数据、追加包加载器和已启用的 ztz85iia_model_probe。路径和输入 SHA-256 见 `compaign/tools/business.py` 和 `terrain.py`。如果基线改变，先核对对象标号、字段及脚本版本。

战役镜头需要 Visual Studio 2022 Build Tools 的 x86 C++ 工具链和 `development/build/wrg-patcher/include/wrg_patcher.h`。地形使用 Natural Earth 的 [1:10m 陆地](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-land/) 和 [1:10m 一级行政区](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-1-states-provinces/)。高程与海深来自 [Mapzen Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) 的 Terrarium 第 8 级，含 SRTM、ETOPO1 等数据，见[来源和署名说明](https://github.com/tilezen/joerd/blob/master/docs/attribution.md)。本机缓存放在忽略目录中。

```powershell
$cache = 'compaign/build/campaign-map-research'
New-Item -ItemType Directory -Force -Path $cache
Invoke-WebRequest https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_land.zip -OutFile "$cache/ne_10m_land.zip"
Invoke-WebRequest https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_admin_1_states_provinces.zip -OutFile "$cache/admin1.zip"
Invoke-WebRequest https://geo.datav.aliyun.com/areas_v3/bound/350000_full.json -OutFile "$cache/350000_full.json"
$tiles = "$cache/terrarium-8"
New-Item -ItemType Directory -Force -Path $tiles
foreach ($x in 210..218) {
    foreach ($y in 106..113) {
        Invoke-WebRequest "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/8/$x/$y.png" -OutFile "$tiles/$x-$y.png"
    }
}
python -m pip install --target "$cache/deps" --no-deps pyshp==3.1.14 shapely==2.2.0
python compaign/tools/business.py terrain
python compaign/tools/business.py build
python compaign/tools/test_business.py
```

输出在 `compaign/build/unfinished-business`。其中 board.png 为规划图，A 表示机场，P 表示港口，短线为通路，layout.json 记录分区和游戏内位置。`opening.strategic_plan()` 编译 `project.template()` 的 53 区模板。若只修改模板内战区和通路，重新 build 即可。海岸线或地形改变时先执行 terrain。市界数据与模板预览见[工作目录](../README.md)。简报 WebM 每次封装的标识可能不同，复核可比较解码帧。

关闭游戏后单独运行 `python compaign/tools/business.py install`。它回读部署文件并把 unfinished_business 追加到 mods/load_order.txt。首次启用前的顺序保存在 order.original，需与 installed.json 一起保留。手动启动游戏进行离线测试。关闭游戏后运行 `python compaign/tools/business.py restore` 可恢复原加载顺序，测试包保留在 mods 下并停用。加载顺序出现其他改动时脚本拒绝覆盖。不得分发或提交本机生成的游戏资产。

**更新主 Mod 前先停用战役包，或在更新后重新构建并安装战役包。** 战役包最后加载，含主 Mod 的 Everything.ndfbin、components.ndfbin、commoncomponents.ppk 和单位词典副本。旧战役包会遮住主 Mod 对这些文件的后续改动。构建和安装都核对输入哈希，主 Mod 更新后须重新核对对象和词典再调整哈希。本次更改前的包和构建清单保存在本机 `compaign/backups/before-taipei-reserve/`。回滚时保留当前 installed.json 与 order.original。

## 台北空中突击测试

以下为历史记录。当前包已删除台北预备役旅和直-20 空中突击旅的战役编制、开局部署和旅名，恢复双方各一枚模板棋子。保留地图通路和未编入任何旅的隐藏单位、旗帜资源。旧存档可能保留旧部署。

从 Solo 新开 unfinished business。第 0 回合选中福州的 Z-20 AIR ASSAULT BDE.，右键宜兰以东的 EAST 海区。行动点从 5 变为 1。结束回合，第 1 回合右键台北，选择 PLANNED ATTACK，再点 Launch Battle。

| 驻地 | 旅 | 开局编制 |
| --- | --- | --- |
| 台北（Karatsu） | TAIPEI RESERVE BDE. | 1 个 TACOM 指挥班乘 M998 悍马，30 个 RIFLEMEN '90 班各乘 1 辆 M113A1 |
| 福州（Thaechon） | Z-20 AIR ASSAULT BDE. | 2 个旅指挥班、6 个轻型合成旅班、10 个海军陆战班、12 个空降班，每班 1 架运输型直‑20 |

空中突击旅的数量为本次测试暂定。[opening.py](../tools/opening.py) 在构建时添加福州 → 北海区 → 东海区 → 新北三条仅限空中的连接，新北至台北沿用已有通路。可在 layout.json 的 air 数组查看前三段。编辑器设计稿和原 54 条陆路未因此增加跨海陆路。

### 战役专用单位

[taipei.py](../tools/taipei.py) 复制美军 20109、19487、20107、19352，保留供体战斗数据和模型。美军步兵购买列表中的 19352 在英文界面显示 M113A1，调试名含 M113A2。两班各自只绑定指定的载具副本。仅在本战役内重定向两个编制引用，分别使用 Deck_UB_Taipei 和 Deck_UB_AirAssault。预备役旅的歼灭点数下限暂设为 1。

- 四个副本有独立标识，TypeUnit 的默认和条件分支均用 SA。最外层单位和旅的 MotherCountry 用 ROC。实测若外层仍为 SA，仅改 TextureMotherCountryForInterface，战前单位详情仍显示南非旗。
- 参照[国旗图案](https://www.president.gov.tw/Page/96)生成两种尺寸的旗帜，新增 ROC 的 Normal、Long 和三处文字图标映射，保留 SA。未新增可选国家。MainCountryByAllegiance 按阵营统一设旗，目前本战役所有蓝方战区显示中华民国旗，后续多国战区需另行处理。
- 四个副本的 ShowInMenu 全关，MaxPacks 为 0，不加入 PlayableUnits 和双方卡组编码表。战役编制直接引用副本。

### 离线回读

25 项战役和编辑器测试通过。另将 test_business 的读取目录指向已安装包，10 项通过。覆盖 11 个文件的散列、原有 Everything 对象逐项不变、四个副本的隐藏与国别、编制与运输绑定、UI 映射、两张旗帜的尺寸和像素、棋子驻地及通路类型。

### 实机检查

| 界面 | 观察 |
| --- | --- |
| 大军械库 | 所有国家及类别搜索 ROC，2331 项中只命中以色列 ROCHEV |
| 南非 | 无专精卡组中逐项检查 LOG 与 INF，没有预备役旅的班组或载具 |
| 南非与荷兰联合 | 新建无年代限制、无专精的组合卡组，筛选南非，LOG 与 INF 均未见副本 |
| 北约 | 新建 BLUFOR ALL 全年代无专精卡组，筛选南非，LOG 与 INF 均未见副本 |

三处组卡的 KOMMANDANT 均有 10 个选项，步兵列表从 PARABAT '90 直接到 SAPPER。检查时未保存改动。四处界面检查在最后调整单位外层国别前完成。调整后复核了安装包的隐藏字段和目录，未重复操作四处菜单。

最终版本实测可从福州跨海进入台北战斗。战略棋子、战前预备役旅及四张单位详情均显示中华民国旗。战前蓝方显示 LOG 1、INF 30，双方兵力点数为红方 1590、蓝方 710。战术部署初始 1200 点，指挥班乘直‑20 后剩 1075 点，再部署一班直‑20 陆战队后剩 1025 点。开战后正常计时和增加收入，观察到蓝方车辆和中心区易手。

第一场在战场选中电脑的 ROC M113A1，通过底部名称旁的放大镜打开详情，左上方 5 点价格旁显示中华民国旗。对方用 M2 击毁直‑20 和最后一个已部署的指挥班，1 分 57 秒时判负。结算页预备役旅旁及两条击毁记录中的 ROC M113A1 旁均为中华民国旗。可返回战略地图，空突旅退至新北，第 2 回合能再次进攻台北。

第二场在 1 分 19 秒时再次因指挥班损失结算，战报同样显示 ROC M113A1 和中华民国旗。两场用自动化工具按 I 时，游戏激活了小地图下的文字标记框。已通过放大镜验证战场详情的旗帜，未验证实体键盘的 I 快捷键，也未在战场上逐一识别其余三种副本。

**已知问题**　台北预览为带 To Oita、To Marugame 等入口的林地，实际载入为带 ANNA、BORIS、DMITRI 等区的港口。暂未调整战术地图。第一场战报记录损失 175 点，但第 2 回合空突旅仍显示 30 个班、2 个指挥班，尚未查明战损如何结转。敌方车组名显示 John Doe。旧存档兼容性未验证。

## 四倍地图的结构与限制

- 菜单在 globals.ndfbin 的战略地图包中追加条目。使用独立 GUID、CampDyn_UB 路径、两份 mapinfo 的完整加载记录、语言词典、VideoMapPack 及自制简报。依照 ClimbNarodnaia 的本机数据结构创建独立分支，复用通用材质和游戏编制。
- 底图在 CampDyn_UB_v11.dat 中，重建两套 TMST 贴图块、缩略图、高度场和材质分布。经纬范围为东经 116.05 至 127.87、北纬 19.95 至 28.55，东界经过冲绳本岛西南部。最高视角东北角仍稍暗，冲绳在右侧面板下方，拉近并向东平移可看到岛形和地名。南界以外的海面在最远视角约占画面高度的 4%。
- DataMap 的 LevelDesign.scenario 第四组 AREA 供 TAreaManager 分别绘制内部和边界。保留图外的编号 0。放大后过大的三角形会导致分区漏色，故切为边长不超过 230,400 的小块再做约束三角剖分。独立边带使用 0 和 1 两种顶点权重，宽度取 3,225，兼顾近景线宽与远景辨识度。分区归属、设施和路径来自场景内的 GameDesignItemList。
- CampagneDynamiqueZone/LevelDesign.kdt 用于区域查找。沿用旧文件会使新区域漏色或错误归属，清空文件会黑屏。spatial.py 用填充三角形生成单独的拾取网格，以区域编号乘 1000 编码 Z，坐标量化为 15 位。以原始 CNDF 字段布局编写主树、短叶子树、各自的压缩缓冲区和偏移表。此实现只覆盖该战役的平面区域。
- 广东、江西、浙江与福建九市共 12 个陆区为玩家红方，其余 26 个陆区和 15 个海区为电脑蓝方。海峡沿用三排四列的旧分区，另设北、东、南海区。巴丹北岛和南岛之间的水面归南海区。未新增海路、海陆转换、专用战术地图或胜负目标。
- 51 条陆路从公共边界确定方向，另外有 3 条空路。红蓝分别有一个机场和一个港口。三明和花莲保留原版占位编制，内部键为 Osaka 和 Iyo。未编写专用 AI 行动计划。
- 两个 EffetMap 分支按本机版本重组，保留手动加载完成设置并显式执行 DescriptorLoadingDone，随后循环两次等待当前阵营结束回合。四个自动结束开关关闭。仅使用自动完成加载的试验曾停在电脑回合。

## 绿岛和兰屿独立分区

绿岛（z54，Green Island）和兰屿（z55，Lanyu）分别使用原始主岛海岸线，复用巴丹北岛的 `envelope()` 外扩 0.018° 并平滑战区轮廓。对应海面仍绘制为海，点选归岛屿。台东保留本岛，东部、南部海域扣除相应战区。沿用 51 条陆路、3 条空路和 4 处设施。两岛未添加守军或跨海通路。

原有战区标识及战术地图引用不变。两岛暂用第二次朝鲜战争的 Daejon、Sokcho 引用。已核对地图点选网格、地名、原始海岸与外扩战区，并在编辑器测试中从台东分别选中两岛和重新加载。旧项目与安装包备份在本机 `compaign/backups/before-green-lanyu/`。

## 51 区县市合并模板（历史记录）

保留新竹、嘉义原县区编号，移除两条县市内路和一条重复的新竹至苗栗通路。按原区号选取战术图和词典供体，跳过 z05、z26，避免后续区块错配。共用原场景 40 个槽和新增 11 个槽。已核对本机主 Mod 的 NDF、单位词典和旗帜资源输入，更新哈希后构建并安装四倍版。32 项离线测试通过，针对安装目录重跑的 12 项战役检查通过。

## 53 区宽图部署（历史记录）

地图可玩范围约 2799888 × 1966080。原版高低两档地形网格使用单一格长，底层以 2799888 为边长，在相机南界以外填充海面。原可玩区域的地理坐标比例不变。区域图形、拾取树、地形贴图、材质、高度场与镜头范围分别更新。15 位坐标量化后剔除零面积拾取三角形。

原场景提供 42 个战区槽。新增 11 个陆区分别使用独立的区域标识和 GUID，沿用第二次朝鲜战争中已有的本地化键及战术地图引用，显示文字写入独立战役词典。原战役未修改。主 Mod 的 NDF 输入版本变化后，核对旧战役菜单和原分支重建结果一致，再更新源哈希。

安装前的工作目录、战役包、加载顺序和两版编辑器项目保存在本机 `compaign/backups/before-batanes-53/`。需要回到旧战役时，关闭游戏，核对当前安装清单与文件一致，再将备份 `work/` 内的构建包和 build.json 恢复到工作目录，保留**当前** installed.json 和 order.original，运行 install 并复核。restore 仅停用战役包。

23 项离线测试与 Chrome 编辑器操作测试通过。安装后直接针对已部署的文件复跑 8 项战役检查，核对包哈希、区数、标识、地形、点选网格、开局、通路及本地化。巴丹北岛、岛间海面与南岛分别命中 53、41、22 区。

## 53 区宽图实机验证（历史记录）

在 2560 × 1440 下从 Solo 新开战役，第 0 回合显示 40 点，红方 9TH GDS. RIFLES RGT. 在三明。连续推进到第 17 回合，未见崩溃或回合卡死。

- 福建九市用同一支部队每回合右键移动一次，按棋子落位和行动点从 3 降至 1 确认移动。路线为三明 → 泉州 → 龙岩 → 三明 → 南平 → 宁德 → 福州 → 南平 → 福州 → 三明 → 龙岩 → 漳州 → 厦门 → 泉州 → 福州 → 莆田 → 泉州 → 漳州。与 layout.json 的省内通路去重比对，覆盖 15/15 条，其中福州与南平、三明与龙岩双向均走过。未逐条验证省外通路。
- 巴丹两岛有独立轮廓。依次点击北岛内部、南岛内部和岛间空白水面，指针所在区域分别对应 BATAN NORTH、BATAN SOUTH 和 SOUTH 的标签变化。未见串选。两岛在 Intel → Show Map 下均无白色可选边框，点击后返回命令界面，未打开战术地图。相同操作在屏东可打开 SECTOR OF Pingtung。当时仍选中从三明出发的默认非两栖陆军棋子。两岛未设陆路，本次只验证指针反馈与该棋子下的情报预览，无法据此判断两栖部队的登陆、驻军或交战功能。
- 向东北持续推到镜头停止，OKINAWA 标签可进入屏幕中部，点击岛内有标签反馈。近景和最远视距下，东缘黑色渐变均遮暗冲绳本岛的大部分轮廓，东北角出现大块黑色区域。同一远景下宫古岛轮廓清晰。镜头可正常移回海峡。另在南端可看到海区边线外一大片浅蓝色填充和明显的水平接缝。

本轮未进入战术战斗，也未测试旧存档兼容性。

## 历史验证记录

离线通过基线检查、12 项编辑器回归与 6 项战役测试。检查范围包括归档哈希、地理采样、双方初始编制、场景几何和归属、空间索引的顶点回读及两份开局脚本。

实机从 Solo 看到六条战役，点击进入第 0 回合，显示 40 点、分区、设施和双方棋子。连续两次 End Turn 都返回玩家，第 2 回合用右键将红方棋子从福建移动到浙江，行动点由三格减为一格。其余路线、设施功能、电脑主动行动、战斗、存读档及长期回合均未逐项验证。

## 早期方形地图尺寸测试

东扩前的底图、分区和编辑器已恢复到原尺寸，世界坐标边长为 1,966,080。两档地形、空间索引、分区和相机范围已通过离线检查。恢复尺寸后未重新实机测试。

此前曾将世界坐标边长从 1,966,080 调至 7,864,320，两轴各 4 倍，面积为原来的 16 倍。经纬范围、纹理分辨率、棋子和格距保持原设定。同步调整两档地形块的水平尺寸、边界盒、地图信息、空间树、相机地图范围与场景分区。heightfield 和贴图仍按归一化坐标采样。不能从面积推断每区能放置的实际棋子数。

四倍版通过 7 项战役离线检查，已安装并从 Solo 进入第 0 回合，开局可见台湾中北部、分区名称和道路。原来的最远缩放无法同时看到整张新地图，部分海区底色在当前视野下有明暗分界。上面的第 2 回合移动记录属于原尺寸，尚未在新尺寸下重复验证移动、全图边缘、战斗或容量上限。

使用 [离线战役编辑器](CAMPAIGN_EDITOR.md) 设计区划、禁入、编制、运输、购买菜单和事件。原版结构另见 [第二次朝鲜战争事件与支线](2nd-korean-war/README.md)。
