# 台北战斗地图工作区

双击 [Start Editor.cmd](Start%20Editor.cmd) 启动本机服务并在浏览器打开地图。保留启动窗口即可继续使用。当前工作区已有数据和前端依赖，日常编辑不联网。编辑器使用 WebGL 2。所有文件都在本工作区及仓库的开发工具目录中，启动和保存不会写入游戏安装目录。

## 编辑

- 滚轮围绕指针缩放，中键平移，右键旋转。选择模式也可用左键拖动。F 回全图，T 俯视，小地图点击定位。数字键 1 至 5 依次切换工具。
- **地形**可抬高、降低、平滑和整平。半径 60 至 1,200 米。Shift 加左键取样整平高度。侧栏倍率仅影响显示，默认四倍。笔刷不移动河流或重绘卫星底图。
- **公路**逐点画折线，Enter 完成。路宽 4 至 80 米。切回选择，点中公路可以改宽或删除。道路临时跨水不代表桥梁或通行能力。
- **房区**沿外沿点选，回到第一点或按 Enter 闭合。**分割**先选一个驻扎区，再点两次确定切线。延长线只切到该选区边界，能继续分割任一子区。选择房区可合并全部驻扎区。房屋体块只示意密度和位置，未按真实建筑逐栋建模。新画的跨河、跨路或覆盖旧区的方案需人工复核。
- Esc 取消，退格撤回最后一个顶点，Ctrl Z 撤销，Ctrl Y 重做。Ctrl S 或“导出 JSON”写入本地 [edits](edits/) 下的新文件。关闭前先保存。用“载入”打开之前的修改继续设计。导出只写差异，不修改底图，不写回游戏数据或烘焙。分割会检查子区自交、面积、重叠和缺口。
- [build/map.json](build/map.json) 记录底图版本、道路和初始房区。[build/Taipei](build/Taipei/) 保存游戏地图初稿的高度图、地表、预览图、Items.sav 和参数清单。网页读取这些数据的同源预览层。原始资料、运行依赖、输出和修改文件只保存在本机。

## 取景与数据

按提供的 842 × 610 截图，以河弯、机场和碧潭对照裁切。采用 TWD97 / TM2 zone 121（EPSG 3826），西北角投影坐标为 292293、2777717。东西 23,800 米，南北 17,240 米，图内 X 向东、Y 向南，原点为左上角。截图没有地理配准信息，边界和地名标注为近似定位。

- [Sentinel-2 L2A 真彩影像](https://registry.opendata.aws/sentinel-2-l2a-cogs/) 使用 2025-01-14 的 S2A_51RUH_20250114_0_L2A，裁切后每像素 10 米。Contains modified Copernicus Sentinel data 2025.
- [Copernicus DEM GLO-30](https://registry.opendata.aws/copernicus-dem/) 采用 N24E121 和 N25E121 两幅地表高程。城区使用形态学开运算压低屋顶尖峰，平整机场，河道按水面多边形处理。显示高程适用于地图设计，不用于测绘。Copernicus DEM. © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA. All rights reserved.
- [Geofabrik 台湾数据](https://download.geofabrik.de/asia/taiwan.html) 提供河道、机场、公路、公园和建成区轮廓。© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，ODbL 1.0。道路合并连续线段、压缩折点、筛掉部分短支路与隧道，宽度依等级估算。初始房区按平地、建成区和净空抽样，非实景建筑清单。
- [Three.js r180](https://github.com/mrdoob/three.js/tree/r180) 按 MIT 许可用于三维显示。许可文件位于 sources/LICENSE。
- 房区引用本机已安装 WARNO 的 _1x1_Urban 原有组合。每组包含两个 Dio_Pavilion_Urban 对象、Selection_Zone 轮廓和 tag_Mid_District 标记。无单独制作的地标或新模型。

## 数据约定与下一步

`rd.map-edits/1` 带有 `baseId` 和 `frame`。`roads` 和 `blocks` 各含删除 ID 列表 `remove` 与新增或替换对象 `upsert`。`points` 是按顺序排列的二维米坐标。房区的 `cells` 是驻扎区多边形数组，省略时整个房区为一个驻扎区。`strokes` 按笔触顺序记录模式、半径、强度、整平目标和采样点。复现以 editor.js 的 dab 函数为准。预览网格 terrain.f32 采用 477 × 346 个小端浮点顶点，从北到南逐行存放，编辑间隔约 50 米。导入要求底图版本相同。不要覆盖仍有未处理修改的旧底图。

原生草稿先采用 4 × 3 个地图分块。4096 × 3072 的 16 位高度源上下各留等效 305 米边带以保持横纵比例，编辑画布不包含边带。世界坐标为 X 乘 110.144537815，Y 加 305 后乘同一系数。水面 35 LBU，地面按每米 0.51 LBU 转换，河床最低为零。公路先映射为两档现有路面及配对的 Road 路径。桥面、交叉口拓扑和寻路均待处理。已回读 Items.sav 的活动对象和初始驻扎区。尚未创建官方 Map.ndf 工程、烘焙、转换红龙、接入战役或实战验证。

## 重建

从仓库根目录运行以下命令。普通编辑无需重建。首次需要已安装 WARNO 的原版城市源地图，可用 WARNO_DIR 指定安装路径。prepare 只补齐缺失的公开文件，Geofabrik 的 latest 会变化。重新获取 OSM 后先运行 extract.py 刷新缓存。重建前保留旧 build 和 edits 配对副本。

```powershell
$tool = 'development/tools/maps/taipei'
python -B -m pip install --only-binary :all: --target 'map creation/lib' numpy==2.1.3 pillow==11.1.0 opencv-python==4.11.0.86 shapely==2.2.0 rasterio==1.4.4 pyproj==3.7.2 osmium==4.4.0 zstandard==0.26.0
python -B "$tool/prepare.py"
python -B "$tool/extract.py"
python -B "$tool/build.py"
python -B "$tool/test_taipei.py"
python -B "$tool/editor.py" --open
```
