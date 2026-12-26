# 未竟事业 Day 0

## 开局

本机编辑器项目已完成开局迁移。共有 66 个战区、150 条通路、55 处设施。右上角沿用编辑器中的日本海及日本方向区划。

| 对象 | 开局 | 增援 |
| --- | ---: | ---: |
| 解放军 | 47 | 52 项立即开放、4 项随山东舰解锁 |
| 台军 | 146 | 0 |
| 美军 | 23 | 0 |

- 开局发出简短警报，政治点为 40。增援每项库存 1，暂按 10、15、20、30 点定价，分为 13 组。先按上级编制归组，计入锁定项目后超过 7 项的再按职能拆分。71 军为 6、6、7，72 军为 5、5。
- 江西部署第 77 团。解放军陆战三师暂缓，马祖为红方海区，取消马祖守军。保留手工金门守备大队，夏威夷、关岛采用新编制。台军按游戏分区近似配置，乌丘归入金门。驻区是虚构剧本的安排。
- 71 军 15 支地面增援用运‑20 从浙江入场，初始行动力为 0。陆战一师后续触发时机待定，尚未接入满行动力切换。
- 花莲两支美军重装及保障编制按剧本完全揭露。无侦‑8 和含预警机的航空编制从 4 格改为 3 格，包含开局 6 支及增援 3 支。6 个独立运输机模板均为 1 格。作为入场形态的运‑20 继承所载部队的视野，71 军师属补给团为 0 格。
- 267 枚棋子按军械库兵牌选择外形，5 艘战略母舰借用原版专用舰体。辽宁、山东借用库兹涅佐夫，福建、美军第 5 航母群借用尼米兹，075 借用贝劳伍德。舰船支架放大至 1.55 倍，舰体作反向缩放。已有公开引用的网格沿用原名称，构建时拒绝同一 GFX 对象二次导出。未导入新模型。
- 仅对开局台军棋子的显示位置和朝向作确定性微调，保留逻辑驻区和格位。插件根据当前项目为每枚棋子生成识别码。

## 战略移动

普通陆军的移动类型为 `[1]`。海岸线也可能带地面标志，故仅看通路标志会让普通陆军进入海区。战役插件在预览及下达移动命令时检查终点和途经区。普通陆军经港口装船后按 `[2]` 移动，专用两栖车棋子仍按 `[1,2]` 移动。厦门和金门都是陆区，直接通路不经过中间海区。

原版《攀登纳罗达峰》的 `LevelDesign.scenario` 中，跨海缩放记录在外层地图对象的 `Scale`，通行类型在内层 `SectorLink`。以下端点根据原图 AREA 网格、位置、旋转和缩放推算，内部战区名沿用原文件。

| 通路 | 局部 Y 缩放 | 通行类型 | 推算两端 |
| --- | ---: | --- | --- |
| Link_23 | 8 | 地面、空中 | Tsuyama / Marugame |
| Link_27 | 20 | 空中 | Gobo / Marugame |
| Link_3 | 14.30 | 地面、空中 | Kumamoto / Nagasaki |
| Link_10 | 11.16 | 地面、空中 | Yamaguchi / Kytakyushu |
| Link_9 | 25 | 地面、空中 | Iyo / Oita |

厦金通路保留原始区界，起止点分别从两地内缩 15000 的多边形取最近点。通路中心在海峡 1C，写入 `Scale=[1,14,1]`，费用 100，允许地面与空中，关闭海军。沿局部 Y 轴双向抽检 3000 至 4000 倍缩放值对应的线段，避免误连泉州。抽检距离是离线验证范围，未测定引擎内部精确取点常数。

### 母舰及机队

单设 `ProductiblePawnList` 只能建立生产关系。以原版 `CN_URSS_AVIA38` 的 `Assignment` 和 `DynamicCampaignAppointment` 为基础，使用出生自动配属和移动驻地。各母舰保留通用舰种标签，并在战役覆盖层追加唯一的 `TTypeUnitTag`。机队的 `PawnAssignmentType` 只匹配本舰，避免在东沙误认海上机场或另外一艘航母。直升机保留自身移动和战斗模块。船团不强制跟随。

| 母舰 | 配属机队数 |
| --- | ---: |
| 辽宁舰 | 4 |
| 山东舰 | 4 |
| 福建舰 | 5 |
| 075 | 3 |
| 美军第 5 航母打击群 | 5 |

## 地图依据

57 个战区的目的地向质心移动，保留堆叠空间。花莲已落在几何质心。禁入斜线只修正颜色，没有修改通行权。机场参考 [OurAirports 数据](https://ourairports.com/data/)。港口参考 [花莲港](https://www.twport.com.tw/zh-tw/business/PortInfo?a=518)、[基隆港](https://www.twport.com.tw/zh-tw/business/PortInfo?a=311)、[高雄港](https://www.twport.com.tw/business/PortInfo?a=512)、[台北港](https://www.twport.com.tw/business/PortInfo?a=521)、[台中港](https://www.twport.com.tw/zh-tw/business/PortInfo?a=317)、[苏澳港](https://kl.twport.com.tw/en/port/Articles?a=667)、[安平港](https://www.twport.com.tw/zh-tw/business/PortInfo?a=527)、[马公港](https://www.twport.com.tw/zh-tw/business/PortInfo?a=535)、[马尾港](https://www.seabaycargo.com/seaport/detail/Mawei-Port_China_CNMAW.html)、[泉州港](https://www.findaport.com/port-of-quanzhou)和[那霸港](https://www.geonames.org/9853024/naha-port.html)。

17 个港口和 23 个机场中，27 处直接投影，13 处为保留 6500 地图单位的区界余量向内调整。4 个图外入口保留示意位置，11 处海军维修点未移动。

## 构建和验证

已迁移的项目直接使用以下命令。关闭游戏后再安装，启动游戏需另行操作。

```powershell
python -B -X utf8 compaign/tools/sync_strategy.py build
python -B -X utf8 compaign/tools/sync_strategy.py install
python -B -X utf8 compaign/tools/sync_strategy.py verify
python -B -X utf8 -m unittest discover -s compaign/tools -p "test_*.py"
```

仅在从最初的三支手工编制、空商店、无事件项目重建时运行 `day0.py`。默认只导出报告，加 `--save` 备份并写回。输入需有原始编制库和地图，外形取自本机已安装的军械库。报告位于本机 `compaign/build/day0/`，包括 deployment.csv、counters.csv、facilities.csv、centers.csv。

- 离线核对项目重建、原版模型引用、编制与运输清单、移动类型、设施生产关系、购买分组、事件及母舰专属标记。构建同时运行插件策略测试。
- 游戏实测已进入新战役并确认开局警报。用户单独移动福建舰后确认机队跟随，普通陆军无法直接下海。其余母舰、购入后配属、战斗返航、母舰损失及旧存档兼容性尚未逐项实测。
