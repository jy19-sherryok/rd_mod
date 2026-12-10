# 红龙内部数据模型测绘（Build 15652829 / NDF 131544）

本文是**只读测绘**结果，用于后续技能、UI、模型改造。所有数字来自对 `everything.ndfbin` 的实际遍历，未改动任何游戏文件。
标注「待验证」的内容是读完数据仍无法确定的，需要游戏内实测或用户确认。

---

## 0. 一句话结构

一个单位 = 一个 `TUniteAuSolDescriptor` + 25–27 个**模块槽**；
模块槽里放的是行为（移动、侦察、伤害、武器、外观、订单权限……），不是数值表；
数值散在模块引用的对象里（弹药、命中规则、装甲、扫描器）。
**没有脚本/技能实体**——所谓"技能"都是"武器弹药的字段组合"或"模块是否存在"或"一个布尔开关"。

---

## 1. 容器与补丁层

引擎按目录编号递增取"最新补丁"。当前生效层：

| 游戏路径 | 大小 | 内容 |
|---|---:|---|
| `Data/WarGame/PC/131544/NDF_Win.dat` | 24 MB | `everything.ndfbin`：全部玩法数据（125 万→126,019 对象） |
| `Data/WarGame/PC/130278/131544/ZZ_Win.dat` | 14 MB | 24 个 `.dic`（12 语言 × `unites.dic` + `unitnames_isr.dic`）+ 2 个着色器 |
| `Data/WarGame/PC/116084/130278/ZZ_4.dat` | 166 MB | `commoninterface.ppk`（5,339 张 TGV）+ `commoncomponents.ppk`（361 张 TGV） |
| `Data/WarGame/PC/116084/130278/ZZ_1.dat` | 256 MB | 3D 资源：1,713 个 `texturegroup/*.ndfbin`、313 个音效、**6 个 `pc\mesh` 网格包**、3 个 textureproxy |
| `Data/WarGame/PC/116084/130278/ZZ_3a/3b.dat` | 18 MB / 394 MB | 纯 TGV 贴图 |
| `Data/WarGame/PC/116084/130278/DataMap.dat` | 720 KB | 地图网格（`boobspc`） |

历史补丁目录（48574…59638）全部是旧版，别读错。
`.ess`=音效、`.spk`=资源包、`.ShC`=着色器、`.Ase2NdfBin`=模型虚拟路径（在 spk 内解析）。

---

## 2. NDF 骨架

- 126,019 个对象、**375 个类**；节：`OBJE`（对象体）、`TOPO`、`CHNK`（对象数）、`CLAS`、`PROP`（**字段注册表**）、`STRG`（字符串池）、`TRAN`、`IMPR`（导入表）、`EXPR`。
- `PROP` 决定"这个类的这个字段叫什么、属于哪个类"——**字段不能凭空新增**，克隆对象必须沿用原类的字段集。
- 字段类型（读写器已支持）：`26`=16 字节标识、`29`=8 字节本地化 token、`7/28`=STRG 索引、`8`=内联 UTF-16、`9`=本地引用（带类校验）、`17`=列表、`18`=成对列表、`34`=二元组、`5/6`=float/double。
- 对象引用是"编号 + 类号"双重校验；跨文件引用走 `IMPR`。

### 类的规模分布（前 20）

| 数量 | 类 | 用途 |
|---:|---|---|
| 15,909 | `TDepictionDescriptor` | 单个网格/LOD 外观 |
| 10,920 | `TModuleSelector` | 条件选择模块变体 |
| 10,871 | `TResourceMultiMaterialMesh` | 网格资源（指向 `Ase2NdfBin`） |
| 6,580 | `TAcknowUnitDescriptor` | 语音确认 |
| 5,175 | `TDepictionTemplate` | 一个单位的外观模板（含骨骼驱动） |
| 5,063 | `TUIResourceTexture` | 界面贴图资源 |
| 4,987 | `TMountedWeaponDescriptor` | 挂载 |
| 4,457 | `TTypeUnitModuleDescriptor` | 卡组/单位类型/筛选 |
| 3,881 | `TLimitationPerUnit` | 卡组内单位数量限制 |
| 2,968 | `TTimelyReceiverFactoryCarrier` | 延迟加载壳（外观入口） |
| 2,641 | `TUniteDescriptor` | 单位（另一基类） |
| 2,263 | `TApparenceModelModuleDescriptor` | 外观模块 |
| 2,227 | `TCompanyUnitModuleDescriptor` | 编成单位 |
| 2,204 | `TUniteAuSolDescriptor` | 地面/水面/空中单位主类 |
| 2,095 | `TAmmunition` | 弹药 |
| 2,008 | `TWeaponManagerModuleDescriptor` | 武器总管 |
| 1,874 | `TTurretTwoAxisDescriptor` | 双轴炮塔 |
| 936 | `TWargameNationDeck` | 国家/联盟卡组 |
| 744 | `TTurretInfanterieDescriptor` | 步兵"炮塔" |
| 807 | `TTurretUnitDescriptor` | 单轴/固定炮座 |
| 489 | `TMissileCarriageModuleDescriptor` | 导弹挂载（模型级） |
| 372 | `TGroupeCombatModuleDescriptor` | 战斗班组 |
| 284 | `TAirplanePhysicsConfiguration` | 飞行物理 |

---

## 3. 单位 = 52 种模块槽

4,845 个单位描述符，2,227 个带 `Factory`（可在军械库出现）。槽位全集与用途：

| 槽 | 类 | 单位数 | 作用 |
|---|---|---:|---|
| `IAStratModule` | TIAStratModuleDescriptor | 4,454 | AI 行为偏好 |
| `StateEngine` | TStateEngineModuleDescriptor | 4,454 | 状态机起点（UnitIdle / UnitAirplaneIdle / CompanyInit / GroupIdle） |
| `Selection` | TSelectionModuleDescriptor | 4,454 | 可选中/高亮 |
| `Position` | TPositionModuleDescriptor | 2,614 | **占地半径 780**、相机、扫描位置 |
| `TypeUnit` | TTypeUnitModuleDescriptor | 2,612 | 卡组筛选、提示文本、名称 token |
| `LinkTeam` / `Flags` / `Experience` | — | ~2,600 | 编队、初始标记、经验 |
| `MouvementHandler` | 4 个变体 | 2,564 | 陆/空/直升机/导弹移动 |
| `Damage` | TModernWarfareDamageModuleDescriptor | 2,259 | 耐久、装甲引用 |
| `ApparenceModel` | TApparenceModelModuleDescriptor | 2,239 | 外观 + `GameplayBBoxBoneName` |
| `Visibility` | TVisibilityModuleDescriptor | 2,229 | 隐蔽系数 |
| `ScannerConfiguration` | TScannerConfigurationDescriptor | 2,229 | 4 通道光学/探测距离 |
| `Scanner` | TModernWarfareScannerModuleDescriptor | 2,229 | 识别判定规则 |
| `Label` / `CompanyUnit` / `UnitListCompany` | — | 2,227 | 地图标签、编成 |
| `TargetCoordinatorModule` / `Inflammable` / `Halo` / `GhostManager` / `Cadavre` / `Debug` / `GroupableUnit` | — | 2,227 | 辅助 |
| `ModernWarfareOrderable` | TModernWarfareOrderableModuleDescriptor | 2,227 | **29 个订单布尔开关** |
| `CriticModule` | TCriticalEffectModuleDescriptor | 2,204 | 履带/炮塔/观瞄损伤表 |
| `TargetManager` | TTargetManagerModuleDescriptor | 2,204 | 目标管理 |
| `WeaponManager` | TWeaponManagerModuleDescriptor | 2,008 | 炮塔列表 + 29 格库存 |
| `Fuel` | TFuelModuleDescriptor | 1,730 | 油量/续航 |
| `Transportable` | TTransportableModuleDescriptor | 1,627 | 可被运输（`Categories:["barge"]`） |
| `MissileCarriage` | TMissileCarriageModuleDescriptor | 489 | 模型上的导弹挂架 |
| `GroupeCombat` | TGroupeCombatModuleDescriptor | 372 | 步兵班组 |
| `LinkToDistrict` | TLinkToDistrictModuleDescriptor | 372 | 绑定地形区 |
| `GuidedMissile` | TModuleGuidedMissileDescriptor | 360 | 制导 |
| `FlareModule` | TFlareModuleDescriptor_MW | 315 | 热焰弹（飞机） |
| `Transporter` | TTransporterModuleDescriptor | 287 | 运载（`Categories`） |
| `AttacheAeroport` | TAttacheAeroportModuleDescriptor | 279 | 飞机归场 |
| `Airplane` | TAirplaneModuleDescriptor | 279 | **`Company_*` 航空连实体**（非飞机本体） |
| `HeliApparence` | THeliApparenceModuleDescriptor | 262 | 直升机旋翼外观 |
| `CommandManager` | TCommandManagerModuleDescriptor | 163 | 指挥（HQ/指挥车） |
| `TurretSkeleton` | TTurretSkeletonModuleDescriptor | 130 | 可动炮塔骨架（导弹发射车） |
| `Supply` | TModuleModernWarfareSupplyDescriptor | 92 | 补给 |
| `Capturable` | TCapturableModuleDescriptor | 92 | 可占领 |
| `Building` | TBuildingModuleDescriptor | 23 | FOB 等建筑 |
| `FxModule` | TModuleFxLauncherDescriptor | 20 | 烟雾/火焰实体的特效驱动 |
| `SmokeModule` | TSmokeModuleDescriptor | 15 | **烟雾云实体**（半径/存活/高度） |
| `FireModule` | TFireModuleDescriptor | 10 | 火焰蔓延/燃烧弹 |
| `GroupModule` | TGroupModuleDescriptor | 1 | 战斗群 |

### 关键单位字段（`TUniteAuSolDescriptor` 本体）

`DescriptorId`(16B) / `Modules` / `_ShortDatabaseName` / `ClassNameForDebug` / `StickToGround` /
`DeathExplosionAmmo` / `IconeType` / `PositionInMenu` / `NameInMenuToken` / `AliasName` /
`Category` / `AcknowUnitType` / `TypeForAcknow` / `Nationalite` / `MotherCountry` /
`ProductionYear` / `MaxPacks` / **`UpgradeRequire`** / `Factory` /
`ProductionPrice[5]` / `MaxDeployableAmount[5]` / `ShowInMenu[5]` / `ProductionTime` /
`CoutEtoile` / `TextureForInterface` / `TextureMotherCountryForInterface` / `IsPrototype` /
`UnitTypeTokens` / `UnitMovingType` / `VitesseCombat`

- **`Factory` 是军械库标签页**：3 后勤、6 步兵、7 空军、8 车辆、9 坦克、10 侦察、11 直升机、12 海军（含 15 架舰载机）、13 支援。
- **`UpgradeRequire` 是升级链**：787 个单位有；20067(ZTZ-100) ← 20066(Type 85-IIA)，20068 ← 20067。卡组里可"升级"到后继型号，这是现成的现代化叙事入口。
- `ProductionPrice[5]` = 5 个等级的价格；`MaxDeployableAmount[5]`、`ShowInMenu[5]` 同为 5 档。
- **`VitesseCombat` 与移动模块 `Maxspeed` 是两份数据**，必须同步改（0.3.0 两处都改了）。

---

## 4. 武器链

```
TWeaponManagerModuleDescriptor
 ├ TurretDescriptorList[2..3]  → TTurretTwoAxis / Infanterie / Unit / Bombardier
 │    ├ MountedWeaponDescriptorList → TMountedWeaponDescriptor
 │    │    ├ Ammunition → TAmmunition
 │    │    └ EffectTag  → 绑定外观骨骼的 FX 标签（"weapon_effet_tag1"…）
 │    ├ Tag/TagIndex     → 外观 operator 的 id（"tourelle1"）
 │    └ NbFX / VitesseRotation / 俯仰角
 └ Salves[29] / SalvoIsMainSalvo / HasMainSalvo   ← 库存分组
```

- 4 种炮塔：双轴 1,874、步兵 744、单轴 807、**轰击 94**（`FlyingAltitude`/`FlyingSpeed`，弹道类）。
- 挂载 7 个字段：`Ammunition`、`EffectTag`、`TirEnMouvement`（行进射击）、`TirContinu`（连发）、`SalvoStockIndex`（库存组）、`SalvoStockIndex_ForInterface`（界面显示组，可为 −1 表示隐藏）、`AnimateOnlyOneSoldier`。
- `Salves[29]` 是 29 个库存组的初始数量，−1 表示不使用；`SalvoStockIndex` 指向其中一组。**新增武器必须同时配 `Salves` 和 `SalvoStockIndex`**。

### 弹药 `TAmmunition`（62 个字段，2,095 个）

| 组 | 字段 | 说明 |
|---|---|---|
| 标识 | `Name`/`TypeName`/`TypeArme`/`Caliber` | 8 字节 token / 分类 token |
| 伤害 | `Arme`、`PhysicalDamages`、`SuppressDamages`、`Puissance`、`RadiusSplashPhysicalDamages`、`RadiusSplashSuppressDamages`、`RayonPinned` | `Arme` 是**弹种编码**：0 轻武器、1 重机枪、3 HE、5–34 KE(AP=code−4)、35–64 HEAT(AP=code−34) |
| 射程 | `PorteeMaximale[±Bateaux/HA/TBA/Projectile]`、`PorteeMinimale…` | 内部单位，显示米 = ×7/520 |
| 节奏 | `TempsEntreDeuxTirs`、`TempsEntreDeuxSalves`、`TempsDeVisee`、`TempsEntreDeuxFx`、`NbTirParSalves`、`AffichageMunitionParSalve`、`NbrProjectilesSimultanes`、`TirReflexe` | 周期 = (N−1)×射击间隔 + 轮间隔 |
| 弹道 | `TirIndirect`、`AngleDispersion`、`DispersionAtMin/MaxRange`、`EfficaciteSelonPortee`、`ProjectileType`、`Guidance`、`MissileDescriptor`、`IsFireAndForget` | 曲射/直射、散布、制导 |
| 命中 | `HitRollRule` → `TModernWarfareHitRollRule` | `HitProbability`、`HitProbabilityWhileMoving`、`MinimalHitProbability`、`MinimalCritProbability` |
| 表现 | `SmokeDescriptor`、`FireDescriptor`、`FireTriggeringProbability`、`InterfaceWeaponTexture`、`WeaponCursorType`、`FX_vitesse_de_depart`、`FX_tir_tendu`、`FX_frottement`、`FX_tir_sans_physic` | 烟雾/火焰/图标/初速/特效 |
| 经济 | `SupplyCost`、`AffichageMenu`、`Level`、`NoiseDissimulationMalus` | 补给成本、是否显示 |

---

## 5. 伤害模型

```
Damage 模块 (MaxDamages 10 / MaxHPForHUD 10)
 └ CommonDamageDescriptor
    ├ PaliersSuppressDamages [0,.25,.5,.75]   压制分级
    ├ PaliersPhysicalDamages [0,.5,.75]       毁伤分级
    ├ SuppressDamagesRegenRatio [[1,.2],[10,.5],[30,1],[40,2],[50,3]]  压制恢复曲线
    ├ MaxSuppressionDamages 800 / StunDamagesToGetStunned 300 / StunDamagesRegen 5
    ├ BlindageProperties → 四向 TArmorDescriptor(BaseBlindage)
    ├ SuppressDamagesEffects[4] / PhysicalDamagesEffects[3]  分级特效
    └ TestMoralRollRule
```

- **装甲显示值 = `BaseBlindage` − 4**（22 → 18），取值域 1–34；0–4 为特殊档，同显 0 但后台不同。
- **原生伤害记录会以 `Arme` 和目标内部装甲档查表，再与弹药伤害及其他修正相乘**：
  - `TGameplayArmeArmureContainer`：65行，多数30列（类别2原始列表仅25列）；弹种行 × 装甲列 → 倍率。
  - 另有 `TFloatArmeArmureContainer`（9行 × 25列），用途尚待完整确认，不能据其存在认定每次扣血均查两张表。
  - 行号5/14/15/44/45等是 Arme 编码，不是面板AP数字；同一行在不同装甲列有不同倍率。
- CLU常用的HEAT行对步兵内部装甲档2倍率为零，单加伤害或显示词条不能补齐反步兵效果。原生入口、可选方案与未实测边界见 [CLU伤害调查](CLU_DAMAGE_RESEARCH.md)。
- 因此 **AP 数字不是穿透力**，是档位；HE 的 `PhysicalDamages` 与 `Arme` 弹头类型共同决定结果。
- 装甲只分四向，车体与炮塔合并；没有倾斜角、没有复合/反应装甲区分。

---

## 6. 侦察与隐蔽（4 条独立通道）

| 字段 | 通道 | 换算 |
|---|---|---|
| `OpticalStrength` | 地面 | 无单位（面板分档：Very good 等） |
| `OpticalStrengthAltitude` | 空中 | 同上 |
| `SpecializedOpticalStrengths [[6,x]]` | 对海 | 同上 |
| `PorteeVision` / `DetectionTBA` | 通用/低空 | 内部值 ×7/520 = 名义米 |
| `SpecializedDetections [[4,x],[6,x]]` | 对飞机/对舰 | 同上（键 4=飞机，6=舰） |
| `VisibilityRollRule` | 判定 | `IdentifyBaseProbability` 0.2667、每 8 秒一次、`DistanceMultiplierRule` |
| `UnitStealthBonus` | 隐蔽 | 乘数，1.0=无加成 |
| `HitRollECMModifier`（单位级） | 电子战 | −0.30 = 面板 30% |

强度与距离是两类量，不能相加；面板"Very good"是强度分档。

---

## 7. 移动

| 类型 | 类 | 换算 |
|---|---|---|
| 陆上车辆 | `TMouvementHandlerLandVehicleDescriptor` | 显示 km/h = `Maxspeed` ÷ 52；公路 = ×(1+`SpeedBonusOnRoad`) |
| 步兵 | 同上（`UnitMovingType`=1） | ÷ 78 |
| 舰船 | 同上（`UnitMovingType`=9） | 节 = round(`Maxspeed` ÷ 520 ÷ 1.852) |
| 直升机 | `TMouvementHandlerHelicopterDescriptor` | 另有一套 |
| 固定翼 | `TMouvementHandlerAirplaneDescriptor` | `Maxspeed` 52000、`FlyingAltitude` 78000、`MinimalAltitude` 15600、`PhysicsConfiguration`、起落架骨骼 `Train_Avant/Train_Arriere` |
| 导弹 | `TMouvementHandler_GuidedMissileDescriptor` | 360 个单位 |

悬挂：`TGfxDescriptorChassis`（弹簧/阻尼/噪声网格，纯表现）+ `TCosmeticChassisPortingDesc`。

---

## 8. "能力"是怎么实现的（重要）

游戏**没有**技能/脚本实体。所有"特殊能力"落在五种落点：

1. **武器带来的行为**——烟雾、燃烧、烟幕弹、火箭、反坦克导弹都是"弹药字段 + 特效"。
   例：烟雾 = 弹药带 `SmokeDescriptor` → 指向一个 `Smoke_Fumi*` 单位（该单位自带 `SmokeModule` 半径/存活 + `FxModule` 特效）。
   现有烟雾实体：60mm 52.5 m、81mm 70 m、105/107mm 87.5 m、120/122mm 105 m、152/155mm 122.5 m、203mm 175 m，存活 70 秒。
2. **模块是否存在**——`FlareModule`(315)、`SmokeModule`(15)、`FireModule`(10)、`MissileCarriage`(489)、`Transporter`(287)、`Supply`(92)、`CommandManager`(163)。
3. **`ModernWarfareOrderable` 的 29 个布尔**——决定命令按钮出现：`CanMove/CanAttack/CanShoot/CanMoveAndAttack/CanReverse/CanSpread/CanMerge/CanSplitCompany/CanLoadUnit/CanUnloadFromTransport/CanSupplyUnit/CanLand/CanGoUp/CanGoDown/CanEnterDistrict`，以及**8 个航空开关** `CanAirplanePatrol/Attack/TakeOff/Evacuate/Refuel/Repair/Rearm/Shoot`。
   全身只有 24 种组合；**带航空开关的只有 1 种（91303），它通过选择器 77123 挂在 279 个 `Company_*` 航空连实体上**——这就是"航空指挥"的真实落点。
4. **升级链** `UpgradeRequire`（787 个单位）。
5. **运输装载**：`Transportable.Categories` ↔ `Transporter.Categories`（现值只有 `barge` 一类）。

模块变体由 `TModuleSelector` + `TModuleSelectorFilter{ Condition, Descriptor }` 选择，条件类有 `_OR`/`_And`/`_Compare`/`_Phase`/`_Wait`——可按阶段/等级切换模块（现有 10,920 个选择器）。

---

## 9. 海军与航空（确认：游戏本体没有航母）

- 舰船 36 艘（`Factory`=12，`UnitMovingType`=9），最大到巡洋舰/驱逐舰；**没有航母/两栖攻击舰，也没有任何"舰载机起降"模块**。
- 只有 4 艘船带 `Transporter`，类别是 `barge`（驳船/登陆艇），装的是车辆。
- 固定翼 279 架：264 架 `Factory`=7（陆基）、15 架 `Factory`=12（舰载标签）；全部靠 `AttacheAeroport` 归场，**从地图外起飞/返场**，不占用地图机场。
- 航空命令（巡逻/攻击/撤离/加油/维修/挂弹）挂在 `Company_*` 航空连的 orderable 上，不是飞机本体。
- 结论：**"给航母加航空指挥栏"在数据层没有对应机制可挂**。

---

## 10. 表现层：模型 / 骨骼 / 动画

```
单位.ApparenceModel.Depiction (TTimelyReceiverFactoryCarrier)
 └ TDepictionTemplate
    ├ DepictionAlternatives[6]   LOD/变体 → TDepictionDescriptor
    │    └ MeshDescriptor → TResourceMultiMaterialMesh
    │         └ FileName = "GameData:/Assets/3D/Units/CHI/Type_85_III/Type_85_III.Ase2NdfBin"
    ├ Operators[]                骨骼驱动（见下）
    ├ Actions[[bone,tag,...], FX] 骨骼点上的特效（炮口焰、尾焰、损伤烟）
    ├ SubDepictions[]            附加件（导弹、挂架、乘员）
    ├ SubDepictionGenerators[]   程序化生成件
    └ Selector                   外观变体条件
```

- **模型文件**打包在 `ZZ_1.dat` 的 `pc\mesh\pack\gfxdescriptor\mesh_all.spk`（150 MB）与 `skeleton_all.spk`（21 MB），魔数 **`MESHPCPC` v7**——自定义包格式，**尚未解析**。
- **动画 operator**（数据侧可配，这正是"自我动画"的地方）：
  - `TCosmeticSkeletalAnimationOperatorDesc`（27）：步兵骨架剪辑 `DefaultAnimationKey "STAND"` + `AnimationFastAccessor` + `Torso`；
  - `TCosmeticHingeOperatorDesc`（10）：`OperatedBone "Tourelle_01"`、`"Axe_Canon_01"`，由 `Tag` 驱动炮塔/火炮俯仰；
  - `TCosmeticRotorPortingDesc`（5）+ `TGfxDescriptorRotor`（10）：叶片数、转轴、转速（−242 / 968 rpm）、模糊 FX、`BladesBoneName "Helice_LS_1"`；
  - `TCosmeticChassisPortingDesc`（4）+ `TGfxDescriptorChassis`（4）：弹簧/阻尼悬挂；
  - `TCosmeticDegatFXOperatorDesc`（3）：损伤冒烟；
  - `TCosmeticLaunchActionDesc`（3）：发射动作。
- **骨骼命名是硬约束**：`Chassis`、`Tourelle_01`、`Axe_Canon_01`、`Helice_LS_1`、`Train_Avant`、`Stress_1/2`——新模型必须沿用这些名字，否则动画与 FX 不生效。
- 步兵另有程序化行为参数：`TUniteBehaviourDescriptor`（372）——散布、开火概率、倒地、跳车；`TResourceAnimationMapHolder`（1,149）以键值挂载 `t_course/b_course/...` 剪辑。

---

## 11. UI 到底哪一层可改

| 层 | 载体 | 可改性 |
|---|---|---|
| 文本 | `unites.dic`（12 语言 `TRAD` 字典） | ✅ 可加/改 token；字形表 token = `0x8000000000000000`，但字体文件不在此列 |
| 图标/立绘/光标 | 5,339 + 361 张 TGV（`commoninterface/commoncomponents.ppk`） | ✅ 可替换（现工具支持 164×84 BC1） |
| 样式 | `TTextStyle`(18)、`TParagraphStyle`(6)、字体 import | ⚠️ 数据在，字体资源未定位 |
| **3D 浮动标签** | `TGfxDescriptorInfoPanelEtiquette3D`(25)、`TFeedbackLabelDescriptor`(5)、`TRuseChronoLabelDescriptor`(4)、`TModernWarfareLabelTransformation`(4) | ✅ **数据驱动**，含烟雾云文字标签 `GfxDescriptorFumigeneText3D`、暴击/压制浮字、计时器 |
| HUD 面板布局/新增栏位 | — | ❌ 安装目录中**没有任何 xml/lua/json/ini/cfg**；interface 包 100% 是 TGV 贴图 → 面板布局在引擎代码里 |

---

## 12. 现实 ↔ 数据 映射

| 现实量 | 字段 | 换算/口径 | 陷阱 |
|---|---|---|---|
| 射程 | `PorteeMaximale` | ×7/520 → 米 | 84.7% 是 175 m 整数倍；不同武器压缩比不同（榴弹炮≈0.96，机枪≈0.57）；**步兵轻武器存在 `130` 哨兵变体（显示 1.75 m），不是真实交战距离** |
| 最高速度 | `Maxspeed` | ÷52（车）/÷78（步） | 公路统一被压到 110/150 两档（99.92%） |
| 航速 | `Maxspeed` | ÷520÷1.852 → 节 | 仅两个样例验证 |
| 装甲 | `BaseBlindage` | −4 | 四向合并、无倾角 |
| 穿深 | `Arme` | KE: −4；HEAT: −34 | 是档位，不是毫米 |
| 单发伤害 | `PhysicalDamages` + 伤害矩阵 | 无现实单位 | 与装甲等级交叉查表 |
| 压制 | `SuppressDamages`/`MaxSuppressionDamages` | 点数 | 与"伤亡"无关 |
| 命中率 | `HitProbability` | ×100 = 面板 % | 与"实际命中"不是同一概念 |
| 瞄准 | `TempsDeVisee` | 秒 | 与装填/循环分开 |
| 射速 | `(N−1)·dt+delay` | 60×显示弹数/周期 | 机枪显示弹数常是模拟事件的 10 倍 |
| 观瞄 | `OpticalStrength` | 无单位 | 面板是分档词 |
| 视距 | `PorteeVision` | ×7/520 → 米 | 名义值，非保证发现距离 |
| 隐蔽 | `UnitStealthBonus` | 乘数 | 不是"缩短发现距离的百分比" |
| 耐久 | `MaxDamages`/`MaxHPForHUD` | 点数（常用 10） | 与车组人数/吨位无关 |
| 油量 | `FuelCapacity`/`FuelMoveDuration` | 升/秒 | 部分型号恰好等于实车油箱 |
| 价格 | `ProductionPrice[0]` | 点 | 5 档价格分别独立 |
| 年代 | `ProductionYear` | 年 | 决定卡组可用性 |
| 可部署量 | `MaxDeployableAmount[5]` | 每激活等级 | 与 `Availability` 规则表交叉 |

---

## 13. 明确的游戏性妥协（有全库证据）

1. 公路速度只剩 110/150 两档（1,255 条中 772+482 条，99.92%）——车辆间的速度次序在公路上大量消失。
2. 射程 175 m 档距（1,878 条中 1,590 条）。
3. 1,559/2,227 个单位耐久都是 10 点。
4. 装甲四向、无倾角、无复合/反应装甲区分。
5. 显示器把 `Arme` 档位画成"AP"，HEAT 弹也能显示 AP 数值（`Arme`×`PhysicalDamages` 的乘积在某些弹上等于面板 AP）。
6. 没有航母、没有地图内机场；飞机从地图外进出场。
7. 没有车辆自放烟幕；烟雾只来自带 `SmokeDescriptor` 的炮弹/火箭弹。
8. 机枪"显示弹数"是模拟事件的 10 倍（一组 10 次射击、间隔 0.8 s、组间 2 s、显示 100 发 → 面板 652 发/分，但模拟只有 65.2 次/分）。
9. 步兵开火是概率抽象（`NbBullet 7`、`FiringUnitRatio 0.6`、`OnHitProbaNormalWeapon 0.06`）。
10. 伤害走 65×30 的弹种×装甲矩阵，不是物理模型；`PhysicalDamages` 只是矩阵的输入之一。
11. 侦察有 4 条独立通道，面板只显示其中一部分；强度与距离不可相加。
12. 卡组的"可用"是筛选 token + 每个国家卡组 0–65 条 `TLimitationPerUnit` 覆盖，而不是白名单。

---

## 14. 三个既定方向的可行性（基于以上证据）

### A. 坦克主动烟雾（0.4.0 已实现原型）

- 先例证据：① 游戏内存在 `PorteeMaximale = 130`（显示 1.75 m）的弹药变体（FAMAS/MAT-49/AK-74/M60 各有 130 与 39000 两套），说明近零射程合法；② 存在不带 `TirIndirect` 的直射烟幕弹（`S-5 Smoke` 113096、`M70 Smoke` 113088），说明直射也能起烟。
- 实现：克隆 113096 → 射程 0–1300（0–17.5 m）、每轮 1 发、关 `TirReflexe`、引燃概率归零、烟幕实体换 94363（52.5 m / 70 s）；克隆挂载 → 库存组 3；追加进主炮塔；`Salves[3] = 8`；新增 `Smoke`/`烟幕弹` 字典项。
- 未验证：17.5 m 内点击能否开火、烟幕落点是否在车头前、备弹与补给表现。配方见 [0.4.0 记录](../logs/2026-12-05/smoke-trial-0.4.0/NOTES.md)。

### B. 航母"航空指挥栏"

- 纯数据**做不到**：没有航母单位、没有舰载起降模块、航空命令只挂在 `Company_*` 航空连上。
- 数据层的近似：给舰船加 `Transporter` + 让直升机可载（需改 `Transportable.Categories` 与运输判定），或用 `Supply/CommandManager` 给"舰载航空支援"的观感——但不会出现"单独航空指挥栏"。
- 真要新栏位 = 改引擎 UI（二进制/注入），超出当前 NDF 工具链。

### C. 新单位模型 + 模型自我动画

- **动画可行**：operator + 骨骼名 + `Actions` 都在 NDF 里；沿用原模型骨骼即可获得炮塔、悬挂、旋翼、炮口焰。
- **模型导入是硬骨头**：网格在 `MESHPCPC v7` 的 spk 包里，格式未解析；当前 EDAT 写入器只能**替换**成员、不能新增。
  - 近期可行路径：**同名替换**一个现有单位的 `Ase2NdfBin`（或整个 `mesh_all.spk` 成员），让新模型顶替旧模型；
  - 中期需要：逆向 `MESHPCPC` 包结构 + 扩展 EDAT 写入器支持新增成员。

---

## 15. 待验证 / 需用户确认

1. **0.3.0 从未启动过游戏**——所有 0.3.0 效果仍是文件级验证。
2. 用户说的"航空母舰"：游戏本体没有航母，是要"新增一艘能起降飞机的舰"（需引擎），还是"给现有舰加航空管制面板"（无对应模块）？
3. 烟雾：接受"直瞄烟雾弹"（车头前落点）还是必须"原地 pop"？使用次数/冷却想要吗？
4. 曲射武器能否对 0 距离/自身位置开火——需要一次游戏内试验。
5. 模组范围：只中国，还是全阵营？新增单位是否保留原单位？
6. 模型来源（自制/社区/提取）与骨骼命名能否对齐？
7. 是否允许启动游戏做只读观察（我可以起进程，但看不到画面，需要你描述现象）。
