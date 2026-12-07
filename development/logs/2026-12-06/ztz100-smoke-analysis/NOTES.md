# ZTZ-100 主动烟幕与 VPM-120 的武器逻辑对比

2026-12-06。用户指出法国 VPM-120 是"迫击炮 + 机枪"车辆：迫击炮按普通手动选点曲射使用，但执行 attack 命令前往空地途中遇到可攻击目标时，仍会自动停车并用机枪开火；希望 ZTZ-100 复制这一逻辑。同时询问能否把主动烟幕改成"点按钮即在前方固定极短距离炸开"，以及能否新做一个按钮。

本轮只做数据核对，未改动游戏文件。

## 一、VPM-120（单位 20141）的实际结构

| 项 | 内容 |
|---|---|
| 炮塔 0 | 120 mm 迫击炮 HE（`84936`）+ 120 mm 烟幕弹（`84937`）；两者都是 `TirIndirect=True`、`WeaponCursorType=7`，**共用库存组 0**，`Salves[0]=18`；炮塔带 `AngleRotationBasePitch`（仰角 10°） |
| 炮塔 1 | 12.7 mm 机枪（`81464`）：`TirReflexe=True`、`WeaponCursorType=6`、库存组 1、`TirEnMouvement/TirContinu=True`；炮塔带 `TargetPositionPhysicalPropertyName` / `FlyingTimeAndHitPhysicalPropertyName` |
| 共同参数 | `FireTriggeringProbability` 0.3（HE）/ 0.05（烟幕）；迫击炮最小射程 770 m；烟幕弹带 `ProjectileType=1` 与 `DispersionAtMin/MaxRange` |

同类车辆（M106A1、LAV-M、ShM PRAM-S、VTT-323、GW-SFL、LARO）结构一致：**手动曲射武器单独占一个炮塔，自动交战的直射武器在另一个炮塔**。VTT-323 是镜像（机枪炮塔在前、迫击炮炮塔在后），结论相同。

## 二、ZTZ-100（20167 的 ZTZ-85-III）与 VPM-120 的差异

| 项 | VPM-120 | ZTZ-100（0.4.2） |
|---|---|---|
| 烟幕/迫击炮位置 | 单独炮塔 0 | **与主炮、同轴同处炮塔 0**（第 4 个挂载） |
| 射击方式 | `TirIndirect=True`，只能对地选点 | **无 `TirIndirect`**（直射），全库唯一被挂载的直射烟幕弹 |
| 命中/光标分类 | `WeaponCursorType=7`（Howitzer） | **`WeaponCursorType=1`（LAW）**，克隆自 S-5 航空火箭烟幕，从未被原版挂载 |
| 反射开火 | True | **False**（全库唯一一件直射武器取 False） |
| 开火概率 | 0.05 | **0.0**（全库唯一） |
| 最小射程 | 130（1.75 m）起 | **0.0**（全库唯一） |
| 库存组 | 与主炮共用 0 | 独立组 3（`Salves[3]=8`，界面组 3） |
| 抛射体 | `ProjectileType=1` + 散布字段 | 无 `ProjectileType`、无散布字段（保留 `FX_tir_tendu=True` 直飞） |
| 炮口标签 | 每件武器独立 | 同轴与烟幕同为 `weapon_effet_tag3`（全库唯一重复） |

补充统计：原版被挂载的烟幕弹 133 个，全部 `TirIndirect=True`、`TirReflexe=True`、概率 0.05；`WeaponCursorType` 取值分布为 1=LAW、2=ATGM、3=SAM、4=Main Gun、5=Autocannon、6=MG、7=Howitzer/曲射。原版把烟幕弹放进炮塔时，它总是**主炮的一个弹种**（与主炮同库存组、同为曲射），从未作为独立直射武器出现过。

## 三、结论

用户观察到的 VPM-120 行为，本质上是两条互不干扰的武器链：曲射迫击炮只响应选点命令，直射机枪参与自动交战。ZTZ-100 的问题在于把一件"手动烟幕"塞进了主炮所在的炮塔，并且它是一件**直射**武器（本该由 `TirIndirect` 明确划入选点类）却带着手动专用的反射/概率/极小射程参数，形成原版不存在的状态。

可行的三种改法（都需要游戏内验证）：

- **V1（最接近 VPM 的曲射逻辑）**：把烟幕改造成真正的曲射烟幕弹：补 `TirIndirect=True`、`ProjectileType=1`、`WeaponCursorType=7`、`TirReflexe=True`、概率 0.05、最小射程 130；保留 0–17.5 m 还是放大到可用距离待定。
- **V2（最小改动）**：保留直射，但改成普通直射武器的分类：`WeaponCursorType=6`、`TirReflexe=True`、概率 0.05、最小射程 130；观察主炮自动交战是否恢复。
- **V3（最贴近 VPM 的结构）**：给烟幕单独一个炮塔（第 3 个 `TTurretTwoAxisDescriptor`，`Tag=tourelle3`、库存组 3），主炮塔只留 AP/HE/同轴；烟幕炮塔作为手动点射武器。风险是模型没有 `tourelle3` 操作器，绑定行为需实测。

## 四、"点按钮就在车头前方炸开"的可行性

- 纯数据做不到。游戏里的烟雾命令就是"选点"命令：`TirIndirect` 的语义是"对地图位置开火"；原版烟雾按钮（B 键 + 左键）也只对曲射单位成立。14 个可开关的订单布尔里没有"原地放烟"或"无目标开火"这一类。
- 新按钮需要运行时扩展，属于 WRG-Patcher / Toolkit 的 NDF runtime 能力，不在本项目的 NDF 写入器范围内。已安装的扩展 1.4.0 二进制中可读出以下 schema：
  - `wgrd.hud-button-binding.v1`：`TToolkitHudButtonBindingDescriptor{ SourceHudOrder, ActionId }`，把一个已有 HUD 命令绑定到动作；
  - `wgrd.hud-panel-action.v1`：`TToolkitHudPanelActionDescriptor{ PanelId, ClickAction }`，本地面板动作，"no simulation commands emitted"（不发出模拟命令）；
  - `blacktearemos.unit-spawn-trigger.v2`：`TUnitSpawnTriggerDescriptor{ Ammunition, UnitDescriptor, PositionSource, Event }`，弹药事件生成一个单位（烟幕实体就是单位），带位置来源；
  - `towselect.weapon-runtime.v1`：武器运行时的 `SpawnUnit`、`GroundTargets` 等开关。
- 也就是说：**"开火即在某位置生成烟幕实体"在运行时层有对应字段，但没有"新增按钮"的公开 schema**；`hud-panel-action` 只做本地界面动作，`hud-button-binding` 绑定的是已有命令。要做出一个全新按钮，目前只能靠扩展作者提供规则格式（或在其 Discord 询问），或者退一步：沿用烟雾命令，把射程压到极限并在车头前点一下。
