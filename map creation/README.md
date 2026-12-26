# 战斗地图工作区

双击对应的启动文件，在浏览器中打开本机 WebGL 2 编辑器。保留启动窗口即可继续使用。当前工作区已有数据和前端依赖，日常编辑不联网。启动和保存不会写入游戏安装目录。

| 启动编辑器 | 默认画面与覆盖范围 | 图上 1 km 约合实地 | 外海余量 ≥ 1 km |
| --- | --- | ---: | ---: |
| [Kinmen Crossing](Start%20Kinmen%20Editor.cmd) | 北朝上，金门本岛、烈屿、金门大桥及周边小岛 | 1.8 km | 284.6 km² |
| [Penghu Sound](Start%20Penghu%20Editor.cmd) | 北朝右，澎湖群岛从七美、望安到吉贝 | 3.6 km | 317.2 km² |
| [Penghu Inner Sea](Start%20Penghu%20Core%20Editor.cmd) | 北朝上，澎湖本岛、中屯、白沙、西屿，另存的陆战取景 | 1.7 km | 241.7 km² |
| [Taipei Core](Start%20Editor.cmd) | 北朝上，台北盆地 | 1 km | — |

## 4×3 海岸地图

五张地图仅用于 **Solo → Skirmish → Conquest** 的 3v3 海陆战。两方各有三组开局指挥车和补给基地，各一条陆、海、空增援通道。部署区为零分，三个中立区依次为 1、2、1 分。可在[本机预览](build/coast-release/atlas.html)切换目标与外海轮廓。

| 地图 | 菜单名 | 连通外海 | 全部水面 | 可驻扎分区 |
| --- | --- | ---: | ---: | ---: |
| 淡水河口 | Tamsui Estuary | 30.55% | 43.11% | 223 |
| 基隆港 | Keelung Harbor | 30.37% | 43.10% | 260 |
| 台南港 | Tainan Harbor | 30.42% | 40.19% | 772 |
| 高雄港 | Kaohsiung Harbor | 30.19% | 41.93% | 943 |
| 冲绳西海岸 | Okinawa West Coast | 29.88% | 41.38% | 263 |

比例按烘焙输入高度场回采至 2,380 × 1,724 的设计栅格计算，距岸至少 100 个栅格且与左上海域四向连通的水面计入外海。每格在编辑器中为 10 米，在放大后的世界坐标中约 14.49 × 15 米。这是深水区的布局指标。港池、河道与近岸浅水都计入全部水面，船舶实际通行以游戏为准。

地形取自 [Copernicus DEM GLO-30](https://registry.opendata.aws/copernicus-dem/)，道路和用地参考 © [OpenStreetMap 贡献者](https://www.openstreetmap.org/copyright)，提取数据来自 [Geofabrik](https://download.geofabrik.de/asia.html)。地图旋转和取景以海岸线从左下走向右上为准。基隆、淡水山地做了平滑和高度压缩。淡水河设置一条通行桥。道路、驻扎区、港区铺装和地表配色按游戏需要简化。

## 岛图与游戏版本

三份岛图以同一张 23.80 × 17.24 公里画布为基准，横纵等比压缩，保留岛间相对位置。岛屿采用 UTM 50N（EPSG 32650）。左上角为原点，X 向右、Y 向下，`toUTM` 记录从画布米到投影米的仿射变换。比例尺显示图上距离。点击指南针将北方转到上方。全群岛版水面约占 97.5%，另存的主岛群版将同一段地形的图上长度放大到约 2.12 倍，省去七美、望安和吉贝等外围岛屿。

打开“外海余量 ≥ 1 km”，青色标出和左上角外海连通、离岸线与桥面至少约 1 公里的水面。面积按 10 米栅格、四邻接计算，包含可编辑边缘，轮廓为简化显示。它衡量初始底图的空旷水域，不随编辑笔触改变。舰队出生、转弯和通行范围需另做游戏验证。金门图略去大陆岸线，卫星参考层保留原始取景。所有岛图仅保留闭合海岸，省略图上面积不超过 3,500 平方米的小礁石，对狭窄岸线和桥头作了平滑及加宽处理。

金门大桥按双向道路取中心线，图上桥面长约 2.79 公里，五塔外观只用于编辑器示意，参考[金门观光旅游网](https://www.kinmen.travel/zh-tw/discover/kinmen-bridge)。澎湖两版各有三条跨海桥。桥面通过原生 `Multiline_BridgeAsphaltRoad` 路径写入场景，普通公路在桥头接入。三个项目分别位于 [build/kinmen](build/kinmen/)、[build/penghu](build/penghu/) 和 [build/penghu-core](build/penghu-core/)。地图名、版本号和投影分别校验，修改文件保存为 `Kinmen_*.json`、`Penghu_*.json`、`PenghuCore_*.json`。

单人遭遇战的 **Solo → Skirmish → Conquest** 列表另有 Taipei Core、Kinmen Crossing 和 Penghu Inner Sea。两张岛图均为 3v3 海陆图。Penghu Sound 全群岛版只供编辑器参考。台北和两张岛图共用原版灰白平顶办公楼为主的建筑组合，网页预览仍使用简化体块。

| 岛图 | 双方部署区 | 中立占领区与分值 | 可驻扎分区 |
| --- | --- | --- | ---: |
| Kinmen Crossing | 烈屿、金门东部 | 金城 1、尚义 2、太武山 1 | 52 |
| Penghu Inner Sea | 西屿、湖西 | 马公 1、中屯 2、白沙 1 | 116 |

每方各有一个零分部署区、三组指挥车和补给基地，以及陆、海、空各一条增援通道。区域地名用于设计定位，游戏显示原生战术代号。[实机观察与离线检查](../development/docs/combat_map_creation.md)分开记录。

### 地图文件与构建

自制编辑器读取 `map.json`、`terrain.f32`、地表及卫星影像，输出独立的 JSON 修改记录。构建程序可生成 16 位 `HeightMap.png`、地表图、预览图和二进制场景对象表 `Items.sav`。保存修改记录后仍须把修改应用到源数据并重新构建。

以[台北构建脚本](../development/tools/maps/taipei/bake.py)为例，程序从官方工程模板设置 `Map.ndf` 的分块数、水位等参数，配合官方生成、烘焙及打包工具生成导航、地形和水面等运行时数据，包括 `Navigation.iff`、`HeightFieldWithDisplacement.tgv` 和 `WaterMeshes_v2.ndfbin`。再经[红龙兼容处理](../development/tools/maps/taipei/compat.py)和 WGRD Mod Toolkit 导入发布。编辑界面独立运行，完整发布流程仍依赖本机官方工具。

### 重建岛图

使用下文“重建台北”中的本机 Python 依赖、Three.js 及 WARNO 城市场景模板。先备份配套的 build 和 edits。若已缓存投影后的 `utm.json`、高程和卫星影像，可跳过第一条命令。测试会回读三份地图的地理变换、外海、房区、桥路连通性、场景二进制和编辑记录。

```powershell
python -B development/tools/maps/kinmen/prepare.py
python -B development/tools/maps/kinmen/kinmen.py kinmen
python -B development/tools/maps/kinmen/kinmen.py penghu
python -B development/tools/maps/kinmen/kinmen.py penghu-core
python -B development/tools/maps/kinmen/test_islands.py
```

### 发布岛图与更新三图建筑

以下命令从仓库根目录运行。**三张图已同时安装时**，用下列步骤更新建筑引用、岛图归档目录、预置开局位置和[三张地图的桥面行驶高度](../map_creation.md#车辆沿桥下沉)。第一步以当前安装清单为基准生成独立候选包。测试通过后，关闭游戏再单独执行安装和回读。若期间其他人发布了单位数据，重新从 `restyle` 开始。此操作不导入新的地形和道路。如果只需更新桥面高度查询，将第一步的 `restyle` 换成 `bridges`。

```powershell
$release = "development/tools/maps/kinmen/release.py"
python -B $release restyle
python -B development/tools/maps/kinmen/test_release.py
python -B development/tools/maps/taipei/test_taipei.py
```

```powershell
python -B $release install
python -B $release verify
```

**首次从已安装台北的战役包加入两张岛图**时，先构建两个官方工程。保留 `build/kinmen` 和 `build/penghu-core` 的配套源文件。

```powershell
$tool = "development/tools/maps/taipei"
$release = "development/tools/maps/kinmen/release.py"
try {
    foreach ($area in "kinmen", "penghu-core") {
        $env:RD_LEVEL_PROJECT = $area
        python -B "$tool/bake.py" all
        python -B "$tool/road_audit.py"
        python -B "$tool/compat.py"
        python -B "$tool/core_scenario.py"
    }
} finally {
    Remove-Item Env:RD_LEVEL_PROJECT -ErrorAction SilentlyContinue
}
```

从本地 Toolkit 的 `imports/kinmen_crossing` 和 `imports/penghu_inner_sea` 分别取 `compat` 和 `scenario`。在独立工作区 `%LOCALAPPDATA%/rdmod-island-maps/workspace`（可用 `RD_ISLAND_WORKSPACE` 指定）导入 `rd_islands`，将各场景绑定到对应地图。关闭游戏，在 Repack 前运行 `python -B $release guard`，等它隔离独立 Append 包。保留工作区的 `.dist`。

依次执行 `python -B $release prepare` 和 `python -B $release merge`，检查候选包后再执行上述安装和回读命令。快照、候选包和各次安装备份位于 [build/island-release](build/island-release/)。所有发布步骤均保留游戏和 Toolkit 原始资源在本机。

[Sentinel-2 L2A](https://registry.opendata.aws/sentinel-2-l2a-cogs/) 真彩影像使用 2026-09-19 的 50RPN 和 2026-10-01 的 50QQM、50QQL。Contains modified Copernicus Sentinel data 2026. [Copernicus DEM GLO-30](https://registry.opendata.aws/copernicus-dem/) 高程使用 N24E118 和 N23E119，版权说明同下。海岸线、路网和用地来自 [Geofabrik 台湾提取](https://download.geofabrik.de/asia/taiwan.html)，© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，ODbL 1.0。原始资料、工具依赖及生成文件均留在本机。

## 编辑

- 滚轮围绕指针缩放，中键平移，右键旋转。选择模式也可用左键拖动。F 回全图，T 俯视，小地图点击定位。数字键 1 至 5 依次切换工具。
- **地形**可抬高、降低、平滑和整平。半径 60 至 1,200 米。Shift 加左键取样整平高度。侧栏倍率仅影响显示，默认四倍。笔刷不移动河流或重绘卫星底图。
- **公路**逐点画折线，Enter 完成。路宽 4 至 80 米。切回选择，点中公路可以改宽或删除。道路临时跨水不代表桥梁或通行能力。
- **房区**沿外沿点选，回到第一点或按 Enter 闭合。**分割**先选一个驻扎区，再点两次确定切线。延长线只切到该选区边界，能继续分割任一子区。选择房区可合并全部驻扎区。房屋体块只示意密度和位置，未按真实建筑逐栋建模。新画的跨河、跨路或覆盖旧区的方案需人工复核。
- Esc 取消，退格撤回最后一个顶点，Ctrl Z 撤销，Ctrl Y 重做。Ctrl S 或“导出 JSON”写入本地 [edits](edits/) 下的新文件。关闭前先保存。用“载入”打开之前的修改继续设计。导出只写差异，不修改底图，不写回游戏数据或烘焙。分割会检查子区自交、面积、重叠和缺口。
- [build/map.json](build/map.json) 记录底图版本、道路和初始房区。[build/Taipei](build/Taipei/) 保存游戏地图初稿的高度图、地表、预览图、Items.sav 和参数清单。网页读取这些数据的同源预览层。原始资料、运行依赖、输出和修改文件只保存在本机。

## 台北取景与数据

按提供的 842 × 610 截图，以河弯、机场和碧潭对照裁切。采用 TWD97 / TM2 zone 121（EPSG 3826），西北角投影坐标为 292293、2777717。东西 23,800 米，南北 17,240 米，图内 X 向东、Y 向南，原点为左上角。截图没有地理配准信息，边界和地名标注为近似定位。

- [Sentinel-2 L2A 真彩影像](https://registry.opendata.aws/sentinel-2-l2a-cogs/) 使用 2025-01-14 的 S2A_51RUH_20250114_0_L2A，裁切后每像素 10 米。Contains modified Copernicus Sentinel data 2025.
- [Copernicus DEM GLO-30](https://registry.opendata.aws/copernicus-dem/) 采用 N24E121 和 N25E121 两幅地表高程。城区使用形态学开运算压低屋顶尖峰，平整机场，河道按水面多边形处理。显示高程适用于地图设计，不用于测绘。Copernicus DEM. © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA. All rights reserved.
- [Geofabrik 台湾数据](https://download.geofabrik.de/asia/taiwan.html) 提供河道、机场、公路、公园和建成区轮廓。© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，ODbL 1.0。道路合并连续线段、压缩折点、筛掉部分短支路与隧道，宽度依等级估算。初始房区按平地、建成区和净空抽样，非实景建筑清单。
- [Three.js r180](https://github.com/mrdoob/three.js/tree/r180) 按 MIT 许可用于三维显示。许可文件位于 sources/LICENSE。
- 根据公路中心线和路宽推算路缘，沿闭合街区切分 784 个驻扎区，分属 135 个街区。房区附近的街道优先保留，其他地方合并平行车道、删减短支路，设计中心线由 1,758 条减至 877 条。在建成区不足、坡度过大或包含水面与机场处保留空地。原有房区首稿保存在 sources/first-draft。网页中的房屋仍用简化体块示意。
- 场景有 3,851 栋建筑、524 片森林和 44 座桥。桥头两侧的原生阻挡线延伸约 2,300 游戏单位，引道先沿桥轴线延伸，其他车道在桥侧避让。网页公路保留 877 条设计中心线。构建时合并重复车道、切除水下普通路段、圆滑弯道并在交叉口分段。导航和铺装共用最终的 1,637 段，桥面本身由桥梁提供。
- 当前底图版本为 `taipei-62938df642000586`。本机上一次底图 `taipei-c557ecbded9a2e4a` 的副本在 `build/before-junctions/`。编辑器检查版本后才会载入修改文件。

## 数据约定与下一步

`rd.map-edits/1` 带有 `baseId` 和 `frame`。`roads` 和 `blocks` 各含删除 ID 列表 `remove` 与新增或替换对象 `upsert`。`points` 是按顺序排列的二维米坐标。房区的 `cells` 是驻扎区多边形数组，省略时整个房区为一个驻扎区。`strokes` 按笔触顺序记录模式、半径、强度、整平目标和采样点。复现以 editor.js 的 dab 函数为准。预览网格 terrain.f32 采用 477 × 346 个小端浮点顶点，从北到南逐行存放，编辑间隔约 50 米。导入要求底图版本相同。不要覆盖仍有未处理修改的旧底图。

原生工程使用 3 × 2 个地图分块。3072 × 2048 的 16 位高度源左右各留等效 1,300 米，上下各留 180 米以保持横纵比例，编辑画布不包含边带。世界坐标为 X 加 1,300、Y 加 180 后同乘 1,310,720 / 17,600。水面 35 LBU，地面按每米 0.51 LBU 转换，河床最低为零。公路使用通行路径和两种宽度的柏油路面，复合桥梁自带通行路径。

在单人遭遇战中选择 Conquest，地图列表末尾的 Taipei Core 为 3v3。东西两侧各一处开局部署区，各一条陆军和一条空军增援线。松山机场为独立的两分占领区，游戏显示 CENTER。地图和战役入口分开维护。

[游戏地表预览](build/terrain-colour.png) 反映安装版远近景的配色。主城区平整后再铺设道路，两岸引道共享桥面标高。游戏内以原版办公楼为主，搭配工业建筑、亚洲住宅、竹林、柚木和茂密林。路面使用台北专用深色沥青和原版城市道路法线。网页采用简化体块、彩色轮廓和公路线条。安装版的材质、批次和检查数据见[战斗地图记录](../development/docs/combat_map_creation.md)。

河岸整平版的编辑底图为 `taipei-c557ecbded9a2e4a`。上一个版本保存在本机 `build/before-grading` 中。重新打开编辑器后再画新笔触，避免把旧地形的高度编辑直接套到新图上。

## 重建台北

从仓库根目录运行以下命令。普通编辑无需重建。首次需要已安装 WARNO 的原版城市源地图，可用 WARNO_DIR 指定安装路径。prepare 只补齐缺失的公开文件，Geofabrik 的 latest 会变化。重新获取 OSM 后先运行 extract.py 刷新缓存。重建前保留旧 build 和 edits 配对副本。

```powershell
$tool = 'development/tools/maps/taipei'
python -B -m pip install --only-binary :all: --target 'map creation/lib' numpy==2.1.3 pillow==11.1.0 opencv-python==4.11.0.86 shapely==2.2.0 networkx==3.4.2 rasterio==1.4.4 pyproj==3.7.2 osmium==4.4.0 zstandard==0.26.0
python -B "$tool/prepare.py"
python -B "$tool/extract.py"
python -B "$tool/build.py"
python -B "$tool/test_taipei.py" SourceTests
python -B "$tool/editor.py" --open
```

## 构建台北遭遇战

在本机的官方地图编辑器中先建立名为 `TaipeiCore` 的独立工程。保留 `sources/official` 中首次同步的工程配置。以下操作会同步这个工程并调用 WARNO 自带的生成、烘焙、打包程序。运行前退出 WARNO 地图编辑器。

```powershell
python -B "$tool/bake.py" all
python -B "$tool/road_audit.py"
python -B "$tool/compat.py"
python -B "$tool/core_scenario.py"
```

在 WGRD Mod Toolkit 的独立 `taipei_core` 模组中导入 `imports/taipei_core/compat`。更新时先在 Map 列表打开原有 Taipei Core，选 Import map → WARNO editor map → Replace Taipei Core。选择目录后再填回显示名 Taipei Core，检查 Replace 仍选中，以保留原图标识。首次制作或改动区域时将 `imports/taipei_core/scenario` 绑定到该图并发布。仅使用 Append。

**Repack 会自动启用独立地图，和当前战役叠加会导致游戏启动崩溃。** 先关闭游戏，运行 `python -B "$tool/deploy.py" guard-repack`，保持该窗口开启，再在 Toolkit 点 Repack。此命令等待一次打包，最长 15 分钟。识别到本工程的独立输出后，它恢复加载顺序并将独立包和当时的列表移入 `build/isolated-map-*/`。如果打包已结束且出现重复加载，也可以直接运行该命令。确认显示 `Standalone map isolated`，保留工作区的 `.dist`。该检查不常驻，直接用 Toolkit 重打包仍可能启用重复层。

**以下流程仅适用于台北单图包。已安装金门和澎湖时请使用上方的三图更新流程。** 在《红龙》关闭时运行 `python -B "$tool/deploy.py" assemble`。这一步读取 `compaign/build/unfinished-business` 的战役构建结果、地图打包结果和地图源清单，生成 `build/combined`。本机加载器无法同时启用两层 Append，因此地图与战役共用 `unfinished_business` 这一层。用 `python -B "$tool/deploy.py" enable` 备份并启用，`python -B "$tool/deploy.py" verify` 复核安装。`build/audit.json` 和 `build/bridges-converted.json` 为离线回读。安装前的归档及哈希清单位于 `build/install-*/`，原始战役构建结果保持独立。

在 assemble 后、enable 前运行 `python -B "$tool/test_taipei.py"` 做全套检查。它会将当前源文件和转换前后的地图包互相比对。如果重新生成了底图，还没转换新包，先单独运行 SourceTests。改动河湾、西侧河滩或南部山谷附近的道路时，核对 `streets.py` 中 `finish_approaches` 的四处引道路口。锚点偏移超出容差时，构建会提示对应的坐标。
