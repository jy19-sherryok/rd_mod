# 分类体系 v0.2

## 1. 七个已展开的大类（另有两个未展开）

| 大类 | 代码 | 包含 | 原版 Factory 槽 |
|---|---|---|---|
| 坦克 | TNK | 主战坦克、轻型坦克/突击炮 | 9 |
| 车辆 | VHC | 步战、装输、无人地面车 | 8 |
| 支援 | SUP | 自行炮、火箭炮 | 13 |
| **防空** | **AA** | 远程/中程/近程防空、自行高炮 | **10（复用原侦察槽）** |
| 直升机 | HEL | 武装、运输 | 11 |
| 空军 | AIR | 制空、多用途、攻击、轰炸、无人机 | 7 |
| 海军 | NAV | 巡洋、驱逐、护卫、轻护、无人艇 | 12 |
| 步兵 | INF | 暂未展开 | 6 |
| 后勤 | LOG | 暂未展开 | 3 |

## 2. 取消"侦察"大类

原版把侦察单列成一栏（Factory 10），本体系不再保留：

- 侦察车/侦察型步战 → 归 **VHC**，用具体型号区分（如 M1127 RV、ZSL-92B）。
- 侦察直升机/武装侦察 → 归 **HEL**。
- 侦察机、无人侦察机 → 归 **AIR**（class 用 `UAV_ISR`）。
- 侦察兵 → 归 **INF**（本轮未展开）。

"能不能侦察"由观瞄、隐蔽、目标通道这些**数值**决定，不再由大类决定。

## 3. 防空独立

所有防空装备从 SUP 移出，单独成 **AA** 类：

| class | 内容 | 价格锚点 |
|---|---|---:|
| SAM_LR | 远程防空（HQ-9B、S-400、Patriot） | 120 |
| SAM_MR | 中程防空（HQ-16、Buk、NASAMS） | 85 |
| SHORAD | 野战近程（HQ-17AE、Tor、Pantsir） | 90 |
| SPAAG | 自行高炮（PGZ-09、Tunguska、Sgt Stout） | 70 |

## 4. 指挥单位

**所有护卫舰及以上舰艇都是指挥单位**（`command = 1`）：

- CRUISER（Kirov、Slava、Ticonderoga）
- DESTROYER（055、052D、伯克、Sovremenniy）
- FRIGATE（054A/B、Constellation、Gorshkov）

轻型护卫舰（CORVETTE）和无人艇（USV）不是指挥单位。

注入时需要给这些单位加 `CommandManager` 模块；价格 500/165 已经包含指挥溢价。

## 5. 大型无人装备

已亮相的大型无人系统按平台归入现有大类，不新开"无人"大类：

| class | 大类 | 例子 | 锚点 |
|---|---|---|---:|
| UCAV | AIR | GJ-11、S-70、MQ-9、XQ-58A | 150 |
| UAV_ISR | AIR | WZ-7、WZ-8、RQ-4、MQ-25 | 60 |
| USV | NAV | JARI-USV、Sea Hunter | 110 |
| UGV | VHC | Sharp Claw、Uran-9、M5 Ripsaw | 45 |

原版没有对应的有人平台，锚点按同类有人装备折算，已在 `price_anchors.csv` 标注。

## 6. 原版槽位复用说明

原版 9 个 Factory 槽是硬编码的，没有"防空"槽。要同时满足"取消侦察"和"防空独立"，
唯一可行方案是**把 Factory 10（原 REC）改名为防空**：

- 数据层：所有 AA 单位写 `Factory = 10`。
- 界面层：`unites.dic` 里把该栏的显示名从 RECON 改成 AIR DEFENSE / 防空。
- 侦察机制本身不受影响，因为观瞄与隐蔽都在单位模块里，不依赖 Factory 值。

这一步属于注入阶段，本轮只做分类设计，不动文件。
