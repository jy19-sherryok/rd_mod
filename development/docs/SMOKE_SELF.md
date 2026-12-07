# Smoke Self：主动自放烟幕按钮设计

2026-12-06。目标：给地面载具一个专门按钮，一次点击即把烟幕打在自己脚下前方，不选点、不选目标；直升机以后再做。

本文件是设计稿与实现路线，不是已实现功能。当前游戏内状态仍是 0.4.2（主炮塔第 4 件直射烟幕，需要 B + 点选位置）。

## 1. 交互规格

| 项目 | 规格 |
|---|---|
| 按钮名 | `Smoke Self`（本地化：自放烟幕） |
| 适用 | 地面车辆（直升机后续） |
| 落点 | 炮塔朝向正前方 20 m 处（内部值 1486；20 × 520 ÷ 7 ≈ 1485.7） |
| 行为 | 点击后立即生成烟幕，不需要选点、不进入瞄准轮次 |
| 烟幕 | 沿用现有实体 94363：半径 52.5 m、存活 70 s（与 0.4.x 的烟幕一致） |
| 次数 | 每车 1–4 发，按车型取值；受补给车回补；与现有"烟幕"武器不可叠加使用 |
| 冷却 | 2 s（防连点），冷却期间按钮置灰 |
| 方向 | 炮塔当前朝向（不是车体朝向）；炮塔静止时等于车头方向 |

## 2. 为什么数据层做不出"零点击"

- 游戏的指令模型是固定的：单位订单表里只有 13 项命令，`TModernWarfareOrderableModuleDescriptor` 只有 14 个布尔（CanMove/CanAttack/CanStop/CanShoot/CanMoveAndAttack 等），没有任何"自位置生成"或"无目标开火"的开关。
- 烟雾命令本质是"选点"命令：`TirIndirect` 的语义就是 *fire at map positions*（Toolkit 参数手册原文）。原版烟雾按钮（B + 左键）也只对曲射单位提供。
- NDF 里与烟幕有关的字段只有 `SmokeDescriptor`（弹药 → 烟幕实体）、`TSmokeModuleDescriptor`（实体自身半径/存活/高度）、`GfxFumigene` / `GfxFumigeneEtiquette`（表现）。没有任何"在自身位置生成烟幕"的字段。
- 因此"点击即放"必须落在运行时层（WRG-Patcher / Toolkit 的 NDF runtime），或者接受一次点击。

## 3. 三条路线

### A. 数据近似（现在就能做，保留一次点击）

把现有烟幕弹药改成真正的曲射烟幕：`TirIndirect=true`、`WeaponCursorType=7`、`ProjectileType=1`、`TirReflexe=true`、`FireTriggeringProbability=0.05`、`PorteeMinimale=130`、`PorteeMaximale=1486`（20 m），并单独库存组。

- 玩家按 B，点在车头前 20 m 内即可；点击点仍由玩家决定，但范围被限制在 20 m，等于"点在脸上"。
- 附带好处：这件烟幕变成和 VPM-120 同一类"手动曲射烟幕弹"，很可能同时恢复主炮的自动交战（见 `ztz100-smoke-analysis`）。
- 局限：不是零点击；20 m 的曲射弹道是否会被弹道解算拒绝需要实测。

### B. 运行时规则 + 复用已有 HUD 命令（推荐优先验证）

已安装的 `blacktearemos_extensions.dll` 1.4.0 注册了以下 NDF 运行时 schema（从二进制中读出的原文）：

| schema | 字段 |
|---|---|
| `wgrd.unit-order-action.v1` | `TToolkitUnitOrderActionDescriptor{ ActionId, NativeOrder }` |
| `wgrd.hud-order-action.v1` | `TToolkitHudOrderActionDescriptor{ ActionId, NativeHudOrder }` |
| `wgrd.hud-button-binding.v1` | `TToolkitHudButtonBindingDescriptor{ SourceHudOrder, ActionId }` |
| `blacktearemos.unit-spawn-trigger.v2` | `TUnitSpawnTriggerDescriptor{ Ammunition, UnitDescriptor, PositionSource, Event }` |
| `towselect.weapon-runtime.v1` | `TWeaponRuntimeExtensionDescriptor{ Ammunition, MissileDescriptor, SpawnUnit, Selectable, UnitTargets, GroundTargets, … }` |
| `wgrd.hud-panel-action.v1` | `TToolkitHudPanelActionDescriptor{ PanelId, ClickAction }`（仅本地面板动作，"no simulation commands emitted"） |

可行组合：用 `hud-button-binding` 把某个已有 HUD 命令接到一个新 `ActionId`，`unit-order-action` 再把该 `ActionId` 接到一个原生命令；`unit-spawn-trigger` 负责在弹药事件上生成烟幕实体。关键未知：

- `SourceHudOrder` 是否只能复用已有按钮，还是可以指向一个未被默认显示的 HUD 命令槽；
- `PositionSource` / `Event` 的取值（二进制里的校验信息显示 `Event` 至少包含 `Ground-impact`，且对制导/公司单位有额外约束）；
- 能否表达"源单位位置 + 前方 20 m"这种带偏移的位置；如果只能取单位位置，落点就是"脚下"而不是"车头前 20 m"。

### C. 复用扩展的新按钮（受签名限制）

正式加载器只信任 BlackTeaRemos 固定公钥签名的 `blacktearemos_extensions.dll`，我们也无权反编译/修改该工具（Toolkit 许可禁止）。因此"给扩展新增一个按钮"只能由作者在其扩展里加，或使用他提供的未公开规则格式。提案：

- `ActionId 1001 = SmokeSelf`；
- HUD 槽位放在单位指令条（与 Stop / Reverse 同组），图标用 60 mm 迫击炮烟幕弹或新 TGV；
- 可用性：该车 `Salves[组] > 0` 时显示，否则置灰；
- 本地化 token 走现有 `unites.dic` 写入流程。

### D. 自建加载器 + 自己的插件（不依赖 Toolkit，当前主攻）

WRG-Patcher 是 **Apache-2.0 开源**（源码含 `hook_import` / `read_mem` / `write_mem` / 事件订阅），官方 release 构建只是把"加载 Mod 插件"编译掉了。我们可以：

1. 用其源码构建带插件加载的 `version.dll`（改 3 个文件；保留官方签名扩展的信任公钥，现有模型 Mod 不受影响）；
2. 写自己的插件 DLL（`*.wrgp.dll`），在游戏进程里挂钩订单/界面逻辑，实现"按钮 → 在炮塔前 20 m 生成烟幕实体"；
3. 发布只需"我们的加载器 + 我们的插件 + 数据包"，不需要再分发 Toolkit 的任何二进制。

构建、安装、回滚与许可边界见 [运行时扩展说明](../tools/runtime/README.md)。2026-12-06 已跑通：loader 与插件均用 MSVC x86 编译成功，离线契约测试通过，探针插件已装入游戏等待启动确认。

## 4. 数据侧设计（A/B/C/D 共用）

| 对象 | 设计 |
|---|---|
| 烟幕实体 | 94363（52.5 m / 70 s），沿用 |
| 弹药 | 独立 "Smoke Self" 弹药：`SmokeDescriptor → 94363`、`SupplyCost` 300、`Level 3`、`TempsDeVisee` 0.2、每轮 1 发 |
| 射程 | 20 m → `PorteeMinimale/PorteeMaximale` = 130 / 1486（曲射路线）或 0 / 1486（直射路线） |
| 挂载 | 独立库存组（每车 1–4 发），挂主炮塔；`EffectTag` 独占（不再与同轴共用 `weapon_effet_tag3`） |
| 名称 | 独立 token，"Smoke Self" / "自放烟幕" |
| 图标 | 94362（现用）或新 TGV |
| 库存 | `Salves[组] = 该车发射次数`，`SalvoStockIndex` / `_ForInterface` 指向该组 |

## 5. 分阶段

| 阶段 | 内容 | 依赖 |
|---|---|---|
| M1 | 数据近似：20 m 曲射烟幕（A），验证主炮自动交战是否恢复、20 m 能否起烟 | 现有工具链 |
| M2 | 自建加载器 + 探针插件跑通（D），游戏内确认 `WRGPLUGIN` 日志 | VS 2022 BuildTools（已具备） |
| M3 | 插件实现按钮与生成逻辑：挂钩订单/界面，在炮塔前 20 m 生成 94363 | 需要逆向/调试 WarGame3.exe |
| M4 | 新按钮的图标、本地化、可用性、每车次数 | M3 之后 |
| M5 | 直升机自放烟幕（悬停/前飞时的前向与高度） | M4 之后 |

## 6. 仍需确认的四件事（可问扩展作者，也可在自建插件里自行决定）

1. `PositionSource` / `Event` 的完整取值，特别是能否取"载具炮塔前向 + 偏移"。
2. `hud-button-binding` 能否新增一个按钮，还是只能重映射已有命令。
3. `.runtime.wsd` 的写法与 Toolkit 编辑器入口。
4. 新按钮的图标、排序、可用性条件是否可由数据控制。

## 7. 风险

- 若走 A 路线而位置来源只有"单位位置"，只能做到脚下起烟，做不到车头前 20 m。
- 自建插件需要逆向 WarGame3.exe 的订单/界面函数，工作量与版本敏感性都较高。
- 新按钮与接口层第 4 件武器的显示补丁可能冲突。
- 每车多发烟幕会造成烟幕叠加，需限制同车同时只存在一团。
- 曲射 20 m 可能被弹道解算拒绝；直射路线则可能重新触发自动交战问题。
