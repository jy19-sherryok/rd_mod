# 海峡战役的首次参战判断和战术地图

## 通路绑定点和增援箭头

S 代表 TacticalStartingPoint，使用 RenfortName 关联战略通路。增援入口使用单独的游戏物件。原版程序在 0xBC4CDC 按物件位置取控制区，地面、空中和海上入口的生成端计算都调用 0xBC8500。物件位置是区内的箭尖。以该点为起点，沿 Rotation 反方向移动 Scale.X 乘 DistanceRenfortProjete_Multi，得到导航投影前的箭尾。原版和当前单位包的常量均为 260150。游戏还会投影到导航图，不能把离线还原的箭尾当作实测落点。

编辑器在 spawns 中用 xy 保存箭尖，tail 保存箭尾。导入时保留其余两轴缩放 crossScale。按地图真实宽高在世界坐标中计算方向及长度，避免长方形底图失真。旧项目省略 tail 时保留原有位置、方向和默认长度。预览与实战共用导出坐标并回读两端。S、初始指挥车、FOB 和中央点仍按点处理。

地面箭头导出时由 entry_roads.py 读取实际加载的 R0AD 中心线。五张自制海岸图用制图项目的道路宽度和横向比例，原版无可用宽度或缺源文件时以 1280 个世界单位估算一条窄路。吸附阈值为 2.5 倍路宽。交叉口同距时优先同轴路段。路段端点的存储顺序不代表车辆行进方向，按原箭头正向投影。若投影后箭尖超差或离开原区，只吸附生成端。若会反向则放弃吸附。无路网、旧项目未重画的单点入口、海空入口均保持原位。

## 海岸地图与中央点

中央出生点按原版 CN_1 的 StartingPoints_Alamo 导出，方向起点仍用 StartingPoints_Renfort。预览与实战同步中央点优先值，预览给无方向区附上游戏呼号。参见[多中央点的分配调查](ALAMO.md)。

从五张自制图的原始地图包运行 `coastal_paths.build`，仅替换 mapinfo.win 的 PATH 1，保留原有路网和舰船通行图。重新导入地图会覆盖导航修改，需再次生成并运行 `test_battle_export.py`。测试覆盖海上指挥点、海陆入口连通和索引重建。实际部署、直升机进区、岸边下水及跨河快速移动仍需开局观察。

在战役项目副本上运行 `port_command.apply` 为缺两栖指挥车且已有猛士指挥车的解放军港口转船编制补一辆 ZSL-10 CMD。无指挥车编制保持原样。转换外观复用现有 726，编制有野牛时优先野牛。未修改游戏自动提供指挥舰的兜底规则。

战略地图设施用 `day0_board.inset_facilities` 从渲染边界向内留一个陆军底座直径，按图标中心计算。保留各自的岛屿，同岛两个图标之间也保留一个直径。厦门岛优先保持两图标分离。移动后需同步生成 day0_grid.inc 并重编战役插件，以更新棋子避让位置。

## 加载阶段

已观察到一次启动在约 33 秒内记录了 224 枚开局棋子落位。该时间从进程启动算起，不能代表从点选战役到出现警报的耗时。旧事件图的 20,096 个描述中有 17,810 个位置条件。轰‑6 与歼‑20 的两组首次参战判断涉及 16,989 种棋子与区块组合，其中 171 种同时用于其他事件。旧版位置条件收到移动消息后按名称遍历棋子，重复开销很大。

新版本沿用同区接敌或战损的近似判定。每个机型系列用首支机队和两个红方禁止进入的机场（关岛、夏威夷）作为专用标记。战役插件在原生移动消息更新条件时读取当前区位和阵营，使用编制表生成的资格矩阵，分别检测 6 支轰‑6、6 支歼‑20 机队。排除补给、勤务、加油，保留运输形态、动员区限制和移交后的敌我判断。单独的战损条件、增援去重及后续动作保留。新事件图共 2,752 个描述，位置条件 994 个。插件和脚本需一起安装。插件加载失败时，同区判定会失效，战损条件仍独立存在。

## 地图与区块

海峡 2C 首次测试中能打开战前面板，开战后未进入部署。检查发现 66 张新图都有 MapGUID 和两份 TMapLoadInfo，但在 globals.ndfbin 中都没有战役开战条目。导出时现从 TMultiPackManager 定位原版战役专用 MultiList，以王冠宝石的 Naval Sector Hotel 为样本添加 TModernWarfareMultiMapInfo 顶层对象，启用 CampagneDynamiqueMode。地图编号须与地块及两份加载表一致，NetworkName 与独立场景路径一致。校验会拒绝漏登、重复登记或误入遭遇战列表。离线核对通过，实际开战及进入部署仍待复测。

地图和区块保存在编辑器项目的 zones[].battle 中。首次分配使用 battle_export.py prepare，已有布局优先保留。日后可用 sync_strategy.py build 重新导出。安装使用 sync_strategy.py install，离线回读使用 battle_export.py verify。三个步骤分开执行。导出按地块复制地图加载记录和场景，不覆盖原版场景或遭遇战入口。区块使用持久的战略通路 ID，生成时再翻译成原生 Link 编号。每个地块设有 Alamo 孤立防区。纯空中通路不创建地面增援。

42 个陆区均使用五张自制海陆地图之一，24 个海区保留纯海战。原先有 15 个陆区虽有海面，但近海目标没有海军增援入口，另有 6 个陆区使用纯陆图。现在全部陆区的战役开战条目均启用 `IsPlayableWithNavalUnitsAndTerrestrialUnits`，同时保留 `CampagneDynamiqueMode`。遭遇战与原版战役的注册项保持不变。

表中海上入口只列战略相邻地块。没有海上通路的 21 个陆区在“近海目标”另设本地 `MaritimeCorridor`，战前预览同步标记。区块横跨岸线，给指挥车留出陆地，给舰船留出与主海面相连的深水。该入口不新增战略通路、驻军或出生点。海军增援仍取决于参战编制、库存与战术区控制权。地图登记、地形采样、预览和通路已离线核对，NAVAL 实际显示及购买仍待实战验证。

| 战略地块 | 战术地形 | 区块数 | 地面入口通往 | 海上入口通往 |
|---|---|---:|---|---|
| 广东 | 台南港 | 4 | 龙岩、漳州 | 东沙群岛 |
| 三明 | 淡水河口 | 7 | 江西、福州、泉州、南平、龙岩 | — |
| 桃园 | 淡水河口 | 4 | 新北西、新竹 | STRAIT 2A |
| 新竹 | 淡水河口 | 4 | 苗栗、桃园 | — |
| 苗栗 | 淡水河口 | 4 | 新竹、台中 | — |
| 台中 | 台南港 | 5 | 彰化、南投、苗栗 | STRAIT 2B |
| 彰化 | 台南港 | 5 | 台中、云林、南投 | — |
| 云林 | 台南港 | 5 | 彰化、嘉义、南投 | — |
| 嘉义 | 台南港 | 6 | 云林、高雄、南投、台南 | — |
| 台南 | 台南港 | 4 | 高雄、嘉义 | STRAIT 2D |
| 高雄 | 高雄港 | 5 | 嘉义、台南、屏东 | TAIWAN SOUTHWEST |
| 屏东 | 高雄港 | 4 | 高雄 | — |
| 台东 | 冲绳西海岸 | 4 | 花莲 | — |
| 花莲 | 冲绳西海岸 | 5 | 宜兰、台东、南投 | TAIWAN EAST |
| 宜兰 | 基隆港 | 5 | 新北东、花莲、新北西 | TAIWAN NORTH |
| 基隆 | 基隆港 | 5 | 台北、淡水河口、新北东 | TAIWAN NORTH |
| 浙江 | 基隆港 | 6 | 江西、南平、宁德 | 马祖列岛、温州海域 |
| 冲绳 | 冲绳西海岸 | 4 | — | 日本方向、宫古北、太平洋方向 |
| 金门 | 高雄港 | 4 | 厦门 | STRAIT 1C、STRAIT 1B |
| 巴丹南岛 | 冲绳西海岸 | 3 | — | TAIWAN SOUTH |
| 澎湖 | 冲绳西海岸 | 4 | — | STRAIT 2D、STRAIT 2C |
| 南投 | 台南港 | 7 | 彰化、嘉义、台中、云林、花莲 | — |
| 台北 | 淡水河口 | 6 | 淡水河口、基隆、新北东、新北西 | — |
| 江西 | 基隆港 | 6 | 浙江、三明、龙岩、南平 | — |
| TAIWAN NORTH 2 | _4x4_Marine_4 | 6 | — | 东海、宫古北、西表·石垣、TAIWAN NORTH、TAIWAN EAST 2 |
| 福州 | 淡水河口 | 7 | 三明、莆田、泉州、南平、宁德 | STRAIT 1A |
| 厦门 | 高雄港 | 5 | 泉州、漳州、金门 | STRAIT 1C |
| 莆田 | 台南港 | 4 | 福州、泉州 | — |
| 泉州 | 高雄港 | 8 | 三明、福州、厦门、莆田、龙岩、漳州 | STRAIT 1B |
| 漳州 | 台南港 | 6 | 广东、厦门、龙岩、泉州 | — |
| 南平 | 基隆港 | 7 | 三明、浙江、福州、宁德、江西 | — |
| 龙岩 | 高雄港 | 7 | 广东、三明、江西、泉州、漳州 | — |
| 宁德 | 基隆港 | 5 | 福州、南平、浙江 | — |
| 西表·石垣 | 冲绳西海岸 | 5 | — | TAIWAN NORTH 2、TAIWAN EAST 2、宫古北、宫古南 |
| 宫古岛 | 冲绳西海岸 | 4 | — | 宫古南、宫古北、太平洋方向 |
| 巴丹北岛 | 冲绳西海岸 | 3 | — | — |
| 绿岛 | 冲绳西海岸 | 3 | — | TAIWAN EAST |
| 兰屿 | 冲绳西海岸 | 4 | — | TAIWAN SOUTH 2、TAIWAN EAST、TAIWAN SOUTH |
| 新北西 | 淡水河口 | 7 | 桃园、宜兰、新北东、台北、淡水河口 | — |
| 淡水河口 | 淡水河口 | 5 | 台北、新北西、基隆 | STRAIT 2A |
| 新北东 | 基隆港 | 6 | 宜兰、新北西、台北、基隆 | — |
| STRAIT 2C | _4x4_Marine_9 | 6 | — | STRAIT 1C、STRAIT 1B、澎湖、STRAIT 2D、STRAIT 2B |
| STRAIT 1C | _4x4_Marine_10 | 7 | — | 金门、STRAIT 1B、东沙群岛、STRAIT 2D、STRAIT 2C、厦门 |
| 马祖列岛 | _4x4_Marine_7 | 6 | — | STRAIT 1A、温州海域、浙江、东海、TAIWAN NORTH |
| STRAIT 2A | _4x4_Marine_4 | 6 | — | 淡水河口、桃园、STRAIT 1A、TAIWAN NORTH、STRAIT 2B |
| STRAIT 2D | _4x4_Marine_9 | 6 | — | 台南、STRAIT 1C、TAIWAN SOUTHWEST、澎湖、STRAIT 2C |
| STRAIT 2B | _4x4_Marine_10 | 6 | — | 台中、STRAIT 1B、STRAIT 1A、STRAIT 2C、STRAIT 2A |
| STRAIT 1A | _4x4_Marine_7 | 6 | — | STRAIT 1B、STRAIT 2B、STRAIT 2A、马祖列岛、福州 |
| STRAIT 1B | _4x4_Marine_4 | 7 | — | 金门、STRAIT 1C、STRAIT 1A、STRAIT 2C、STRAIT 2B、泉州 |
| TAIWAN SOUTH | _4x4_Marine_9 | 7 | — | TAIWAN SOUTHWEST、TAIWAN SOUTH 2、兰屿、巴丹南岛、TAIWAN EAST、东沙群岛 |
| 太平洋方向 | _4x4_Marine_10 | 6 | — | 宫古南、关岛方向、宫古北、冲绳、宫古岛 |
| TAIWAN EAST | _4x4_Marine_7 | 8 | — | TAIWAN NORTH、绿岛、兰屿、TAIWAN EAST 2、TAIWAN SOUTH 2、TAIWAN SOUTH、花莲 |
| TAIWAN SOUTH 2 | _4x4_Marine_4 | 6 | — | 兰屿、TAIWAN SOUTH、宫古南、TAIWAN EAST 2、TAIWAN EAST |
| 日本方向 | _4x4_Marine_9 | 5 | — | 宫古北、东海、冲绳、日本海 |
| 宫古北 | _4x4_Marine_10 | 9 | — | TAIWAN NORTH 2、太平洋方向、日本方向、东海、冲绳、宫古南、宫古岛、西表·石垣 |
| 温州海域 | _4x4_Marine_7 | 4 | — | 马祖列岛、东海、浙江 |
| 东海 | _4x4_Marine_4 | 6 | — | 温州海域、TAIWAN NORTH 2、日本方向、宫古北、马祖列岛 |
| TAIWAN NORTH | _4x4_Marine_9 | 7 | — | 基隆、STRAIT 2A、宜兰、TAIWAN EAST、TAIWAN NORTH 2、马祖列岛 |
| 宫古南 | _4x4_Marine_10 | 8 | — | TAIWAN SOUTH 2、太平洋方向、宫古北、宫古岛、西表·石垣、TAIWAN EAST 2、关岛方向 |
| TAIWAN EAST 2 | _4x4_Marine_7 | 6 | — | 西表·石垣、TAIWAN SOUTH 2、TAIWAN NORTH 2、TAIWAN EAST、宫古南 |
| TAIWAN SOUTHWEST | _4x4_Marine_4 | 5 | — | 高雄、TAIWAN SOUTH、STRAIT 2D、东沙群岛 |
| 东沙群岛 | _4x4_Marine_9 | 5 | — | STRAIT 1C、广东、TAIWAN SOUTHWEST、TAIWAN SOUTH |
| 关岛方向 | _4x4_Marine_10 | 4 | — | 太平洋方向、宫古南 |
| 夏威夷 | 冲绳西海岸 | 3 | — | — |
| 关岛 | 冲绳西海岸 | 3 | — | — |
| 日本海 | _4x4_Marine_9 | 3 | — | 日本方向 |
