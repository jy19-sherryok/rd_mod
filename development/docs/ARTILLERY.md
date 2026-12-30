# 地面曲射武器校准

本次以 131544 原版和 RD0563 后已合入《炮舰外交》修复的单位表为基线。覆盖 55 张主表兵牌、空投 PLL-05 与战役 M777A2，共 57 张。69 条独立弹药记录包括 12 条烟幕和 2 条照明。纯迫击炮、直射炮、纯反舰岸防车、舰载与机载武器沿用现值。保留价格、补给单价、射击间隔、主动烟雾和拦截分类。

## 三个锚点

原版查询位置为 `development/baseline/131544/RedDragon_131544.sqlite`。查 `loadout` 确认单位、武器管理器和弹药的关联，再读 `raw_objects.properties`。距离和散布原值乘 7/520 得到游戏米，瞄准用秒。三个锚点的 `FX_vitesse_de_depart` 都是 55,000。

| 原版兵牌及主弹 | 单位 / 弹药 | 现实参考 | 游戏射程（米） | 瞄准 | 近 / 远散布（米） | 库存 × 每轮 | 单发伤害 / 压制 |
|---|---|---|---:|---:|---:|---:|---:|
| G6-45 RHINO，155 mm | 19054 / 83619 | 底排弹 39 km | 3,990–39,900 | 10 | 105 / 105 | 6 × 6 | HE7 / 357 |
| MARS，M26 | 19489 / 85348 | 32 km | 8,400–42,000 | 10 | 175 / 700 | 1 × 12 | AP6 / 450 |
| M270 ATACMS，M39 | 19399 / 85333 | 165 km | 8,400–105,000 | 10 | 35 / 35 | 1 × 2 | AP20 / 1,420 |

- [G6 L/45 规格](https://man.fas.org/dod-101/sys/land/row/g6.htm)列常规弹 30 km、底排 39 km、车内 45 发。[南非分舱资料](https://defenceweb.co.za/resources/fact-files/fact-file-g6-l45-self-propelled-towed-gun-howitzer/)合计 47 发。原版车内共 36 发，83620 烟幕与高爆共仓。新车有可核对的携弹数时直接用该数，按整轮分仓。
- MARS 使用[旧式 M26](https://www.army.mil/article/274300/fy_23_mission_command_training_in_large_scale_combat_operation_key_observations)。配方用 32 km，现代制导火箭另列。原版 M39 参照 [ATACMS Block I](https://missilethreat.csis.org/missile/atacms/)。两者均为集束弹，物理伤害字段为 1，穿深由 `Arme` 40、54 分别换算为 AP6、AP20。M39 的 10 秒弹间隔和单发压制可供重弹比较，原版自身每轮仍有两发。

## 换算和取舍

[配方](../mod/artillery.json)以兵牌序列号分组。火炮按现实参考千米 × 39,900 / 39，最小射程取游戏上限的十分之一。火箭在 32 km 以内用 MARS 比例，之后在 M26 与 M39 之间线性插值。最大射程取最接近的 175 米档。远程火箭与战略打击统一以 105,000 米封顶，避免把现实跨区射程直接搬进战术地图。最小射程、瞄准、散布、命中、弹速及缺少可靠规格的数据均为游戏平衡选择。现实展开时间和 CEP 与游戏字段的含义不同。

下表为主弹。散布列从近到远，单值表示两端相同。百分数为制导弹静止基础命中率，仍受电子干扰等规则影响。± 表示插件在发射时对指定坐标施加的水平偏差上限。速度列是内部参数，不能直接当成米每秒。

| 火炮 | 最大射程（米） | 瞄准（秒） | 散布（米） | 总弹 / 每轮 | HE / 压制 | 速度 |
|---|---:|---:|---:|---:|---:|---:|
| PCL-161、LINK | 22,575 | 10 | 122.5–140 | 40 / 4 | 6 / 281 | 46,000 |
| PCL-171 | 22,575 | 9 | 105–140 | 30 / 6 | 6 / 281 | 46,000 |
| PCL-181 | 40,950 | 9 | 105 | 30 / 6 | 7 / 357 | 58,000 |
| PLL-05、空投版 | 13,125 | 7 | 105–140 | 36 / 3 | 5 / 265 | 43,000 |
| PLL-09 | 22,575 | 12 | 140–175 | 30 / 6 | 6 / 281 | 45,000 |
| PLZ-05 | 39,900 | 9 | 105 | 30 / 6 | 7 / 357 | 58,000 |
| PLZ-05B | 39,900 | 8 | 87.5–105 | 48 / 6 | 7 / 357 | 58,000 |
| PLZ-07 | 22,575 | 11 | 140–175 | 40 / 5 | 6 / 281 | 45,000 |
| PLZ-89 | 18,375 | 20 | 210–245 | 40 / 5 | 6 / 281 | 43,000 |
| M109A7 | 30,625 | 9 | 105–122.5 | 42 / 3 | 7 / 357 | 55,000 |
| M109A6、M777A2 | 30,625 | 10 | 140 | 39 / 3 | 7 / 357 | 55,000 |
| M109A2 | 23,975 | 30 | 245 | 36 / 3 | 7 / 357 | 52,000 |
| M109A5 | 30,625 | 15 | 140–175 | 36 / 3 | 7 / 357 | 55,000 |
| M110A2 | 29,750 | 35 | 140 | 2 / 1 | 10 / 467 | 55,000 |

- PCL-161 改回 122 mm，照明与高爆共享 40 发。SMK 版从同车总量划出 6–12 发，沿用独立库存槽。烟幕瞄准减半，射程和速度随主炮，物理伤害和压制为零。主动烟雾槽 28 独立。
- 车载炮参考[三型 PCL 弹架分布](https://www.mnd.gov.tw/File/50901#page=6)、[PCL-181 的 40 km 底排弹](https://www.tkww.hk/epaper/view/newsDetail/1346691880762609664.html)、[PLL-05](https://weaponsystems.net/system/146-PLL05)、[PLL-09 弹量及 PHL-11](https://www.mnd.gov.tw/File/45137#page=7)。同系 122 mm 多取 22 km 增程档，PLL-09 的 27 km 火箭助推弹另有更远射程。履带炮参照[澳军装备表](https://date.army.gov.au/sites/default/files/2024-02/DATE%20Battlebook%20-Part%202%20ORBATS%20and%20Equip.pdf#page=62)、[PLZ-05 备弹](https://www.globalsecurity.org/military/world/china/plz-05.htm)及 [PLZ-89](https://www.armyrecognition.com/military-products/army/artillery-vehicles-and-weapons/self-propelled-howitzers/plz-89-type-89-122mm-howitzer)。PLZ-05B 暂按同系弹道，保留游戏原有的 48 发。
- 美制火炮参考[美军 M109A2/A3 资料](https://asc.army.mil/docs/wsh2/1989-wsh.pdf#page=73)、[M109A5/A6](https://man.fas.org/dod-101/sys/land/m109.htm)、[美陆军 M109A6/A7 库存表](https://api.army.mil/e2/c/downloads/558424.pdf#page=107)、[M777A2](https://jpeoaa.army.mil/Portals/94/Documents/JPEOAAPortfolioBook_2025.pdf#page=115)与 [M110A2](https://weaponsystems.net/system/737-M110)。M777A2 与 M109A6 HE 原来就共用武器管理器，39 发代表炮组配属弹药。M110A2 仅计车内两发，与原版相同，未计随行弹药车。

| 火箭炮 | 最大射程（米） | 瞄准（秒） | 散布（米） | 总弹 / 每轮 | 伤害 / 压制 | 速度 |
|---|---:|---:|---:|---:|---:|---:|
| PHZ-89 | 26,250 | 25 | 210–770 | 80 / 40 | HE7 / 285 | 49,500 |
| PHL-11 | 45,850 | 12 | 175–630 | 40 / 40 | HE7 / 285 | 55,000 |
| PHL-03、CLU | 88,375 | 10 | 175–700 | 12 / 12 | HE13 或 AP8 / 680 | 71,500 |
| PHL-16、CLU | 105,000 | 9 | 70–140 | 8 / 8 | HE15 或 AP8 / 800 | 82,500 |
| M26 | 42,000 | 8 | 175–700 | 12 / 12 或 6 / 6 | AP6 / 450 | 55,000 |
| M31A2 | 60,025 | 8 | 35–70 | 12 / 12 或 6 / 6 | HE11 / 450 | 66,000 |
| 雷霆 MK15 | 19,600 | 10 | 175–525 | 60 / 20 | HE5 / 235 | 46,000 |
| 雷霆 MK30 | 39,375 | 10 | 175–630 | 27 / 9 | HE9 / 365 | 52,000 |
| 雷霆 MK45 | 48,125 | 10 | 175–700 | 12 / 6 | HE11 / 450 | 55,000 |

[PHZ-89](https://weaponsystems.net/system/530-PHZ89)取标准弹 20 km，车内待装 40 发计第二轮。[PHL-03](https://date.army.gov.au/sites/default/files/2026-01/FORCOMD%20REDBOOK%20COMP_21.pdf#page=12)按 300 mm、130 km，[PHL-16](https://www.janes.com/defence-intelligence-insights/defence-news/weapons/china-fires-airburst-munitions-from-phl-16-missile-launcher)按 370 mm、280 km 八发配置，CLU 暂沿用同平台射程。美制火箭取 [M270 双箱和 M142 单箱](https://api.army.mil/e2/c/downloads/558424.pdf#page=104)，M31A2 用 70 km。台美同弹同值。[雷霆 2000](https://www.ncsist.org.tw/csistdup/products/product.aspx?catalog=8&product_Id=282)按 3×20、3×9、2×6 分箱，游戏每轮一箱。

| 单发武器 | 射程（米） | 瞄准（秒） | 精度 | 总弹 | HE / 压制 | 速度 |
|---|---:|---:|---:|---:|---:|---:|
| M57 ATACMS | 8,400–105,000 | 10 | 85% | M270 两发、M142 一发 | 22 / 1,200 | 82,500 |
| PrSM | 8,400–105,000 | 9 | 90% | M270 四发、M142 两发 | 18 / 1,000 | 99,000 |
| PHL-16 P、LINK | 8,400–105,000 | 10 | ±35 m | 2 | 22 / 1,200 | 78,000 |
| CJ-100、LINK | 5,250–105,000 | 12 | ±35 m | 2 | 26 / 1,420 | 78,000 |
| CJ-1000 | 5,250–105,000 | 14 | ±35 m | 2 | 30 / 1,420 | 104,000 |
| MRC TYPHON STRIKE、CM LINK | 5,250–105,000 | 12 | 85% | 4 | 26 / 1,420 | 52,000 |
| DF-17 | 10,500–105,000 | 15 | 35 m | 1 | 30 / 1,420 | 137,500 |
| LRHW | 10,500–105,000 | 15 | 90% | 2 | 30 / 1,420 | 137,500 |

- M57 参考[单体高爆 ATACMS](https://www.dote.osd.mil/Portals/97/pub/reports/FY2018/army/2018atacms.pdf)，PrSM 参考[厂商资料](https://www.lockheedmartin.com/en-us/products/precision-strike-missile.html/)，战斧参考[美陆军 MRC 载弹规格](https://www.asafm.army.mil/Portals/72/Documents/BudgetMaterial/2026/Discretionary%20Budget/Procurement/Missile%20Procurement%20Army.pdf#page=97)。[DF-17](https://missilethreat.csis.org/missile/df-17/) 与 [LRHW](https://comptroller.war.gov/Portals/45/Documents/defbudget/FY2026/FY2026_Weapons.pdf#page=114)按高速重弹处理。CJ-1000 的型号参数没有可靠公开依据，沿用项目设定。长剑及 PHL-16 P 的两发库存和发射间隔沿用现有机制。
- 普通曲射修改初速字段，保留原生阻力。八条原生制导弹各自修改命中规则，按来源与速度分成五组独立弹体及运动模块，保留项目的 GUIDED_BOMB 拦截分类。Typhon LINK 取消继承载机速度及空投下坠，保留原搜索和选敌。五条由插件控制的地面巡航弹同步海陆点射、NDF 初速和插件速度，插件内部用速度 × 7/520 得游戏米每秒。发射误差沿等距圆按弦长限制，空射仍为原来的 ±5°。

## 离线复核

在项目根目录执行。首个目录应为与输入整合包配套的头文件目录，第二个目录应是尚未创建的本地构建目录。构建读取当前单位与战役包，保留其他成员，生成配套的两份 NDF、两份词典、弹药登记、头文件、插件和逐弹对照表。该步骤独立于安装和发布。

```powershell
development/tools/runtime/weapon_targets/build-artillery.cmd development/build/weapon-targets/kinmen-1229-022759 development/build/weapon-targets/artillery-check
Set-Location development/tools/runtime
python -B -m unittest weapon_targets.test_artillery weapon_targets.test_cruise_ranges weapon_targets.test_lift_link weapon_targets.test_gun_balance
```

`comparison.csv` 每行对应一次兵牌挂载。按 `card + slot` 去重后计算车内总备弹，尤其注意 PCL-161 的照明弹。旧值中 `old_rounds` 为界面库存，`old_shots` 为库存槽数乘每轮发射数，两者都是数据回读。对齐后逐条校验相等。

离线检查覆盖原版 SQLite、全部挂载归属、私有命中规则、主动烟雾和副武器隔离、重复应用、战役覆盖层、插件编译与巡航弹平地模拟。实战尚需检查远距离点射与弹道、海面预瞄、LINK 选敌、拦截、齐射后补给扣费和联机同步。尤其应核对 M270 双箱与 M142 单箱的单发补给成本、Typhon LINK 的实际航程及 PCL-161 照明扣弹。
