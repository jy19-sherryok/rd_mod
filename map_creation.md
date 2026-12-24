# 战斗地图制作

地图工程、工具和完整构建步骤见[地图工作区](map%20creation/README.md)。地表发蓝、原版建筑替换、道路和场景导入的排查过程见[普通战斗地图创作记录](development/docs/combat_map_creation.md)。

## 车辆沿桥下沉

**症状。** 桥梁正常显示，车辆也会沿桥轴线驶向对岸，但进入跨水段后车身消失在桥下。金门的原局回放中，桥面约为 9,660，水面为 8,525，两辆车在主跨的高度却降到了 1,010。桥边正常浮渡的单位要和车道内的车辆分开检查。

**原因。** 道路连通性和车辆所取的地面高度需要分别验证。转换后的桥面在 `OcclusionInfo_ObjectsOnly.kdt` 中，`TMultiLayeredWorldFloor.LayerGround` 却只引用 `TerrainOnly`。车辆沿正确的道路行驶时，地面查询仍可能返回河床或海底的高度。

### 导入规则

在每张图自己的 `mapconstante.ndfbin` 里，给 `LayerGround` 新建独立的 `TWorldFloorUnion`。用当前地图的对象引用，不能照搬另一张图的对象编号。

| 字段 | 取值 |
| --- | --- |
| `WorldFloors` | 原地形层和原物件层，依次引用 `TerrainOnly`、`ObjectsOnly` |
| `WorldFloorForBoundingBox`、`WorldFloorForGeometryClipping` | 仍指向原地形层 |
| `KernelSizeForMatrixTangent` | 沿用原地形层的值 |
| `LayerObject`、`LayerWater` | 保留原引用，水面独立计算 |

相机的合并层还包含水面和共享代理，不能直接复用。保留原有水位、道路图、海底地形、桥模型和单位数据。若桥面网格缺失，应先检查桥梁的烘焙与导入，单独改查询层无法补出桥面。

### 弯桥短跨仍然下沉

澎湖的长桥在合并地面层后可以正常行车。第二座桥两端也正常，车队驶到约 51 米长的弯道却会沉到水下。按桥轴线一段段核对 `ObjectsOnly` 的顶点，发现这里有低处的结构，但缺少与相邻路面等高的连续桥面。第三座桥起点的两跨也有相同缺口。只看整座桥有没有顶点、道路能否通车或桥梁中点的高度，都会漏掉这类问题。

[澎湖补面脚本](development/tools/maps/kinmen/decks.py)按当前 `source.json` 的三个短跨，各生成一块只用于高度查询的矩形网格。每块由两个朝上的三角形组成，半宽 1,075，两端各搭接 380，高度 9,531，均为引擎单位。三个 KDT 只追加到澎湖的地图包，并且只从该图的地面合并层引用。物件层的原始文件、视觉模型、道路和水面均不变。保留 EDAT 原目录树及共享前缀，避免地表变蓝。

不能用 `TWorldFloorFlat` 的 `Min`、`Max` 代替局部网格。实机测试中，离弯道很远的出生点车辆也被抬到了 9,540。该试验已撤销。脚本会检查物件层的 SHA-256 和三段补面的端点坐标。若重烘焙或重画道路后检查失败，应重新逐跨检查桥面，不能只替换摘要。若新桥面已经连续，应同时去掉对应补面和地图常量表里的引用。

### 更新与验证

[共用实现](development/tools/maps/taipei/deploy.py)用于台北单图构建及[三图合并发布](development/tools/maps/kinmen/release.py)。目前覆盖 Taipei Core、Penghu Inner Sea 和 Kinmen Crossing。重复执行会核对既有合并层，已正确配置的地图保持原样。新增地图需明确登记其地图包并核对导入表。

已安装三张图时，可以只更新桥面高度查询。从仓库根目录执行下列命令。

```powershell
$release = "development/tools/maps/kinmen/release.py"
python -B $release bridges
python -B development/tools/maps/kinmen/test_release.py
python -B development/tools/maps/kinmen/test_islands.py
python -B development/tools/maps/taipei/test_taipei.py
```

核对变化范围。首次应用时允许改变各图的地图常量表并给澎湖地图包新增三个 `output\occlusioninfo_deck*.kdt`，原有条目不变。重复执行应无变化。测试通过且游戏关闭后，执行安装和回读。若期间已有其他发布，重新从 `bridges` 生成候选包。

```powershell
python -B $release install
python -B $release verify
```

**离线检查。** 检查道路和两端引道连通，沿桥逐跨检查对应高度。对照导入前后的常量表，原有对象中只重定向多层地表的地面引用。每图新增一个地面合并对象，澎湖另有三对局部网格和加载器。回归测试检查补面的方向、宽度、高度及覆盖范围，并检查重复构建、水面混入、顶层对象和导入导出表。

**游戏内检查。** 先从 `patcher.log` 确认地图载入路径。日志中的 `mp-state` 只给状态摘要。可在离线回放或遭遇战中用 [shoreline_watch.py](development/tools/maps/shoreline_watch.py) 只读采样，按单位编号追踪从一岸进入、经过主跨再驶上另一岸的过程。用横向距离排除桥侧浮渡，用桥下地形低于水面的区段验证车辆确实停留在桥面。载具和乘员可能各有记录。修复改变模拟结果后，旧回放的结局也可能改变。

### 验证记录

2026 年 12 月 23 日在《战争游戏：红龙》离线遭遇战和回放中实测。下表使用引擎高度，水面为 8,525。台北和澎湖按同一局内的单位编号与三维坐标去重，采样数不代表车辆数。

| 地图 | 实测范围 | 桥内采样 | 低于水面 | 高度范围 |
| --- | --- | ---: | ---: | ---: |
| Taipei Core | 44 座中抽测 4 座 | 98 | 0 | 9,540–9,600 |
| Penghu Inner Sea | 新开遭遇战覆盖全部 3 座 | 2,116 | 0 | 9,530–9,540 |

澎湖第二座桥在只合并地面层时仍有 34 个去重采样低于水面。补面后重放同一局，同一辆车在同一坐标的高度从 8,240 回到 9,540。另开一局验证第三座桥，两个方向均有车辆沿桥通过。两段补面范围内的 49 个采样高度均为 9,540。台北其余 40 座桥只做了离线检查。两图均未实测舰船从桥下穿越。

金门大桥此前的原局回放按未去重口径统计，桥内低于水面的采样从 512 个降至 0 个。详见[金门回放记录](development/docs/combat_map_creation.md#金门大桥行驶高度)和[台北、澎湖的分桥记录](development/docs/combat_map_creation.md#台北和澎湖的桥面)。
