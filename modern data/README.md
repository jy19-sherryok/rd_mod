# modern data — 21 世纪单位数据设计区

状态：草案 0.2 · 2026-12-07
范围：中国、美国、俄罗斯（俄沿用原版 `URSS` 标记）
本轮：**分类体系 + 价格 + 移速 + 装甲/AP + 血量/传感**；命中、装填、压制下一轮。
边界：只读 `development/` 与游戏目录；不启动数据编辑器；只写本目录。

## 目录

| 位置 | 内容 |
|---|---|
| [TAXONOMY.md](TAXONOMY.md) | 七大类、取消侦察、防空独立、指挥单位、无人装备 |
| [PRICE_MODEL.md](PRICE_MODEL.md) | 24 个类别锚点、八档阶梯、378 台定价 |
| [SPEED_MODEL.md](SPEED_MODEL.md) | 公路 110/150 保留、越野现实化 |
| [COMBAT_MODEL.md](COMBAT_MODEL.md) | 伤害矩阵、装甲/AP 八档、两条硬阈值、飞机血量 |
| [SENSOR_MODEL.md](SENSOR_MODEL.md) | 光学 / 隐蔽 / ECM 刻度，顶级 ECM 95% |
| [WEAPON_MODEL.md](WEAPON_MODEL.md) | 武器/挂载 schema 与 9 台试点 |
| [data/price_anchors.csv](data/price_anchors.csv) | 每个类别的原版锚点及证据 |
| [data/price_ladder.csv](data/price_ladder.csv) | 八档价格 |
| [data/roster.csv](data/roster.csv) | 中美俄 378 台单位 |
| [data/combat_targets.csv](data/combat_targets.csv) | 33 个锚点单位的装甲/AP/伤害/血量目标 |
| [data/sensor_targets.csv](data/sensor_targets.csv) | 24 个锚点单位的光学/隐蔽/ECM |
| [data/weapons.csv](data/weapons.csv) | 26 条武器/弹药设计值（9 台试点） |
| [data/loadouts.csv](data/loadouts.csv) | 26 条挂载（9 台试点） |
| [tools/build_roster.py](tools/build_roster.py) | 单位数据的生成脚本（可复现） |
| [tools/combat_math.py](tools/combat_math.py) | 用原版矩阵验算 TTK 与两条阈值 |
| [tools/weapon_check.py](tools/weapon_check.py) | 试点武器表的 TTK 校验 |
| [notes/decisions.md](notes/decisions.md) | 决策记录与未决项 |

## 本轮结论

1. **没有侦察大类**。侦察车归车辆、侦察直升机归直升机、侦察机/无人机归空军。
2. **防空独立**。SAM 与高炮从支援移出，单独成 AA；原版 Factory 10（REC）槽位改名为防空。
3. **护卫舰及以上全部指挥**。巡洋/驱逐/护卫都带 `CommandManager`，轻护和无人艇不带。
4. **378 台**：中国 130、美国 110、俄罗斯 138；含 9 台 UCAV、7 台 UAV_ISR、2 台 USV、4 台 UGV。
5. **价格天花板对齐**：ZTZ-100 180、J-20A 200、HQ-17AE 90、AH-64E 150、Type 055 500。
   0.4.2 的 ZTZ-100（220）与 DF-17（300）分别降为 180 / 150。
6. **IFV 例外**：步战天花板按用户要求抬到 60（原版约 40），八档拉成 60/50/40/30/25/20/15/10。
7. **公路 110/150 不动**，只把越野速度改成现实值；履带 110、轮式 150。
8. **两条硬阈值通过**：顶级 ATGM（32/1.5）两发击毁顶级坦克正面（装甲 27）；
   顶级防空（20）对顶级固定翼（装甲 2）单发 8.0，一发大残（剩 2 点）、两发击毁。
9. **固定翼血量分档**：新重战 10、老重战/新中战 8、轻战 6、大飞机 12–15；
   顶级防空对 HP 8 及以下一发，对 HP 10/15 两发。
10. **顶级隐身机 ECM 95%、隐蔽 4.0**；LO 80%/3.0，抑制 60%/2.0，正常 40%/1.0。
    原版最高 60%/3.0，新值只给新单位。
11. **武器/挂载试点 9 台**：3 坦克 + 3 防空 + 3 战机，26 条武器、26 条挂载；
    炮 7 发、ATGM 2 发、SAM 2 发（一发剩 2）、BVR 2 发、WVR 3 发，与既有阈值一致。

## 数量对照

原版三国可编成单位（含步兵、后勤、侦察）：

| 国家 | 原版 | 本方案 | 说明 |
|---|---:|---:|---|
| 中国 | 103 | 130 | 原版树较浅，本方案补足现代化型号 |
| 美国 | 174 | 110 | 原版含 16 步兵 + 15 后勤 + 20 侦察，本方案未做步兵/后勤 |
| 俄罗斯 | 206 | 138 | 原版含 21 步兵 + 17 后勤 + 17 侦察 |

## 下一步

- 命中率/稳定、装填与齐射、压制与暴击（另开 `WEAPON_MODEL.md`）。
- 步兵与后勤两类。
- 每卡数量与可用量（`MaxDeployableAmount`）。
- 注入映射：单位对应哪个原版槽位、克隆还是替换、名称 token。
