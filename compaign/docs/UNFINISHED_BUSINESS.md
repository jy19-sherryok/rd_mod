# unfinished business 战略地图预览

本机游戏的 Solo 列表保留五个原有条目，新条目在 Climb Mount Narodnaya 下方。双击 unfinished business，再点 Launch。第 0 回合可选中棋子查看编制。等待一次或两次 End Turn 恢复行动点后，左键选中棋子，右键点击可达的相邻陆区。

## 复现和回滚

使用项目现有 Windows 环境、Python 3.11、NumPy、Pillow、SciPy、Arial 字体和带 wmv2 与 libvpx 的 FFmpeg。依赖本机的原版数据、追加包加载器和已启用的 ztz85iia_model_probe。路径和输入 SHA-256 见 `compaign/tools/business.py` 和 `terrain.py`。如果基线改变，先核对对象标号、字段及脚本版本。

地形使用 Natural Earth 的 [1:10m 陆地](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-land/) 和 [1:10m 一级行政区](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-1-states-provinces/)。本机缓存放在忽略目录中。

```powershell
$cache = 'compaign/build/campaign-map-research'
New-Item -ItemType Directory -Force -Path $cache
Invoke-WebRequest https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_land.zip -OutFile "$cache/ne_10m_land.zip"
Invoke-WebRequest https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_admin_1_states_provinces.zip -OutFile "$cache/admin1.zip"
Invoke-WebRequest https://geo.datav.aliyun.com/areas_v3/bound/350000_full.json -OutFile "$cache/350000_full.json"
python -m pip install --target "$cache/deps" --no-deps pyshp==3.1.14 shapely==2.2.0
python compaign/tools/business.py terrain
python compaign/tools/business.py build
python compaign/tools/test_business.py
```

输出在 `compaign/build/unfinished-business`。其中 board.png 为规划图，A 表示机场，P 表示港口，短线为通路，layout.json 记录分区和游戏内位置。`opening.strategic_plan()` 编译 `project.template()` 的 53 区模板。若只修改模板内战区和通路，重新 build 即可。海岸线或地形改变时先执行 terrain。市界数据与模板预览见[工作目录](../README.md)。简报 WebM 每次封装的标识可能不同，复核可比较解码帧。

关闭游戏后单独运行 `python compaign/tools/business.py install`。它回读部署文件并把 unfinished_business 追加到 mods/load_order.txt。首次启用前的顺序保存在 order.original，需与 installed.json 一起保留。手动启动游戏进行离线测试。关闭游戏后运行 `python compaign/tools/business.py restore` 可恢复原加载顺序，测试包保留在 mods 下并停用。加载顺序出现其他改动时脚本拒绝覆盖。不得分发或提交本机生成的游戏资产。

## 结构与限制

- 菜单在 globals.ndfbin 的战略地图包中追加条目。使用独立 GUID、CampDyn_UB 路径、两份 mapinfo 的完整加载记录、语言词典、VideoMapPack 及自制简报。依照 ClimbNarodnaia 的本机数据结构创建独立分支，复用通用材质和游戏编制。
- 底图在 CampDyn_UB_v11.dat 中，重建两套 TMST 贴图块、缩略图、简化高度场和材质分布。经纬范围为东经 116.05 至 127.87、北纬 19.95 至 28.55。沿用原比例，战役地图向东扩至冲绳本岛西南部。保留模板地形网格，底图预着色。陆海分区使用两档简化高度，尚未逐顶点贴合地形。斜视时沿海略有错位，北部部分县市标签会相叠。
- DataMap 的 LevelDesign.scenario 第四组 AREA 供 TAreaManager 分别绘制内部和边界。保留图外的编号 0。内部采用约束三角剖分，独立边带使用 0 和 1 两种顶点权重，宽度参考原版约 2150。分区归属、设施和路径来自场景内的 GameDesignItemList。
- CampagneDynamiqueZone/LevelDesign.kdt 用于区域查找。沿用旧文件会使新区域漏色或错误归属，清空文件会黑屏。spatial.py 用填充三角形生成单独的拾取网格，以区域编号乘 1000 编码 Z，坐标量化为 15 位。以原始 CNDF 字段布局编写主树、短叶子树、各自的压缩缓冲区和偏移表。此实现只覆盖该战役的平面区域。
- 广东、江西、浙江与福建九市共 12 个陆区为玩家红方，其余 26 个陆区和 15 个海区为电脑蓝方。海峡由北至南三排，每排四格，另设北、东、南海区。西表与石垣共用跨海战区，宫古岛、金门、澎湖各自独立，巴丹北岛和南岛分别为第 53 和第 22 区，中间水面归第 41 区。未新增海路、海陆转换、专用战术地图或胜负目标。
- 54 条陆路从公共边界确定方向。新建市际通路还要检查两端各 12000 单位的线段在各自陆区，必要时沿边界移位或调整角度。红蓝分别有一个机场和一个港口。每方使用一个原版占位编制，保留内部键 Osaka 和 Iyo，对应新地图三明和花莲。编制旗帜及名称仍来自原版，未制作定制部队或 AI 行动计划。
- 两个 EffetMap 分支按本机版本重组，保留手动加载完成设置并显式执行 DescriptorLoadingDone，随后循环两次等待当前阵营结束回合。四个自动结束开关关闭。仅使用自动完成加载的试验曾停在电脑回合。

## 53 区宽图部署

地图可玩范围约 2799888 × 1966080。原版高低两档地形网格使用单一格长，底层以 2799888 为边长，在相机南界以外填充海面。原可玩区域的地理坐标比例不变。区域图形、拾取树、地形贴图、材质、高度场与镜头范围分别更新。15 位坐标量化后剔除零面积拾取三角形。

原场景提供 42 个战区槽。新增 11 个陆区分别使用独立的区域标识和 GUID，沿用第二次朝鲜战争中已有的本地化键及战术地图引用，显示文字写入独立战役词典。原战役未修改。主 Mod 的 NDF 输入版本变化后，核对旧战役菜单和原分支重建结果一致，再更新源哈希。

安装前的工作目录、战役包、加载顺序和两版编辑器项目保存在本机 `compaign/backups/before-batanes-53/`。需要回到旧战役时，关闭游戏，核对当前安装清单与文件一致，再将备份 `work/` 内的构建包和 build.json 恢复到工作目录，保留**当前** installed.json 和 order.original，运行 install 并复核。restore 仅停用战役包。

23 项离线测试与 Chrome 编辑器操作测试通过。安装后直接针对已部署的文件复跑 8 项战役检查，核对包哈希、区数、标识、地形、点选网格、开局、通路及本地化。巴丹北岛、岛间海面与南岛分别命中 53、41、22 区。

## 53 区宽图实机验证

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
