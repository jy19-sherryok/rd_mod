# 武器与挂载模型 v0.1 — 9 台试点

本轮把“档位”落成具体的武器和挂载：3 台顶级坦克、3 台顶级防空、3 架顶级战斗机。

## 1. 表结构

### weapons.csv（22 列）

| 列 | 含义 | 对应原版字段 |
|---|---|---|
| `weapon_id` / `name` | 设计编号 / 显示名 | `Name` |
| `type` | GUN / ATGM / SAM / AAM / HMG / MMG | 设计分类 |
| `family` | KE / HEAT / HE | `Arme`（KE=AP+4，HEAT=AP+34，HE=3） |
| `caliber` | 口径 mm | `Caliber` |
| `ap` | 穿甲档位 1–30 | `Arme` 推导 |
| `physical` | 单发伤害 | `PhysicalDamages` |
| `suppression` | 压制 | `SuppressDamages` |
| `range_min_m` / `range_max_m` | 射程 | `PorteeMinimale/Maximale`（raw = m×74.2857） |
| `accuracy_pct` / `moving_accuracy_pct` | 静止/行进命中 | `HitRollRule` |
| `aim_s` | 瞄准时间 | `TempsDeVisee` |
| `rof_per_min` | 折算射速 | `TempsEntreDeuxTirs/Salves` |
| `shots_per_salvo` / `shot_interval_s` / `salvo_interval_s` | 齐射结构 | `NbTirParSalves` 等 |
| `guidance` | RADAR / ARH / IIR / LASER / IR / 空 | `GuidedMissile` |
| `fire_and_forget` | 是否发射后不管 | `IsFireAndForget` |
| `ammo_per_unit` | 备弹 | `Salves` |
| `supply_cost` | 补给成本 | `SupplyCost` |
| `notes` | 备注 | — |

### loadouts.csv（10 列）

`country, unit, class, turret, mount, weapon_id, role, stock, fire_on_move, notes`

坦克沿用原版“一个弹种一个挂载”的做法：主炮穿甲、主炮高爆、炮射导弹、遥控机枪、同轴机枪各占一个 mount。

## 2. 试点清单

| 单位 | 武器 |
|---|---|
| ZTZ-100 | 125mm AP28 + HE5 + HJ-12E 32/1.5 + 12.7 + 7.62 |
| T-14 Armata | 125mm AP28 + HE5 + 9M119M2 32/1.5 + 12.7 + 7.62 |
| M1A2 SEPv4 | 120mm AP28 + HE4 + MRM 32/1.5（PPT）+ 12.7 + 7.62 |
| HQ-9B | HQ-9B SAM，HE20，6000 m，8 发 |
| S-400 | 40N6 SAM，HE20，6000 m，8 发 |
| Patriot PAC-3 MSE | PAC-3 MSE，HE20，6000 m，12 发 |
| J-20A | PL-15 ×4（BVR）+ PL-10 ×2（WVR），无机炮 |
| Su-57 | R-77M ×4 + R-74M ×2 + GSh-30-1 150 发 |
| F-22A | AIM-120D ×6 + AIM-9X ×2 + M61A2 480 发 |

## 3. 自洽验算

| 武器 | 目标 | 单发 | 击毁 |
|---|---|---:|---:|
| 坦克炮 AP28 | 顶级坦克正面 27 | 1.50 | 7 |
| 炮射 ATGM 32/1.5 | 顶级坦克正面 27 | 5.25 | **2** |
| SAM HE20 | 顶级机装甲 2 / HP10 | 8.00 | **2（一发剩 2）** |
| BVR AAM HE18 | 顶级机装甲 2 / HP10 | 7.20 | 2 |
| WVR AAM HE12 | 顶级机装甲 2 / HP10 | 4.80 | 3 |
| 机炮 HE2 | 顶级机装甲 2 / HP10 | 0.80 | 13 |
| 12.7mm HE0.75 | 装甲 0 / HP10 | 0.75 | 14 |
| 坦克 HE5 | 装甲 2 / HP10 | 2.00 | 5 |

和前面定的两条阈值一致：炮 7 发、ATGM 2 发、SAM 一发大残两发击毁。

## 4. 设计说明

- **坦克**：主炮穿甲/高爆分开挂载，ATGM 独立挂载；ATGM 发射后不管（HJ-12E、MRM）或激光驾束（9M119M2）。
- **防空**：单挂载远程弹，备弹 8–12，射速 6–10 秒/发。
- **战斗机**：BVR 4–6 发、WVR 2 发；J-20A 没有机炮，靠导弹。
- **射速/命中/瞄准是第一版估值**，后续按原版字段细化。

## 5. 未定

1. 射速、命中、瞄准、行进射击的逐项校准。
2. 备弹量与补给成本。
3. 制导方式与 ECM 的交互（95% ECM 下 BVR 命中率只剩 5%）。
4. APS、烟幕、反辐射、攻顶尚未进表。
5. 空战 TTK（BVR 2 发、WVR 3 发、机炮 13 发）需要单独一轮确认。
6. 9 台之外还有 369 台没有武器表。

## 6. 下一步

先扩到 30–50 台（三国各 10–15 台），覆盖每个装备类别，再谈 NDF 配方和注入。
