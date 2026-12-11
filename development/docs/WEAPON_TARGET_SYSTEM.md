# 弹药制导、目标分类与拦截体系调查

2026-12-11；原版 NDF 131544 / Steam Build 15652829 的只读数据与 EXE 调查。
本轮没有修改游戏、安装候选、启动对局或完成新的实战验证。

## 结论与证据边界

原版的武器交互主要由**同类对象的字段、模块组合、运行时标志和固定代码分支**
共同决定。没有一套每种导弹一个 C++ 子类的体系，也没有一张可以单独改完所有
交互的“武器种类 × 装备种类”总表。

本轮逐项回读 2,092 个 TAmmunition、360 个被弹药引用的导弹描述符：

- 360 个导弹实体都用 `TUniteDescriptor`；制导使用
  `TModuleGuidedMissileDescriptor`，运动使用
  `TMouvementHandler_GuidedMissileDescriptor`。
- 32 个导弹描述符同时具有 flag57、flag109、`Position.InGeoDb=True` 和 Damage
  模块；其余 328 个有 flag109，但缺 flag57、空间索引开关和 Damage 模块。
  这32个是原版反舰弹配置；这里统计的是描述符，不是现实武器型号数。
- 25 个弹药对象具有正数 `PorteeMaximaleProjectile`，包括近防炮、舰炮和舰空弹。
- 制导模块仅有三个配置对象：普通102891、雷达102868、反辐射106253；
  它们是同一个注册类的三个实例。全部360组弹药／导弹模块的 Guidance 配置一致。

上述是静态事实。把同样字段复制到任意新目标后，自动发现、交战、击毁、在途
弹头取消、AI与联机都正常，仍需制作隔离候选并实测。本文不把关联配置当作
已经通过游戏验证的完整配方。

## 从 DEF 拦截反舰导弹开始

### 发射方：DEF 是弹丸射程能力的显示，不是独立武器类

近防炮、舰炮、舰空导弹的弹药都注册为 `TAmmunition`。关键字段：

| 字段 | EXE对象偏移 | 作用 |
| --- | --- | --- |
| PorteeMaximaleProjectile | +84 | 对弹丸目标的最大射程；正值对应DEF能力 |
| PorteeMinimaleProjectile | +88 | 对弹丸目标的最小射程 |
| Guidance | +108 | 普通／雷达／反辐射选择，与DEF独立 |
| ProjectileType | +EC | 自身发射的弹道种类，与能否打弹丸独立 |
| TirReflexe / InterdireTirReflexe | +F2 / +F3 | 自动反应射击门控；不能替代目标配置 |

例：Phalanx弹药89614是普通直接射击弹药，Guidance=1，弹丸射程169000内部单位
（2275m）；SM2弹药89633是ProjectileType=5的导弹，Guidance=1、射后不理，弹丸
射程260000（3500m）。两者都能配置DEF，不需要同一种发射弹道。

所有25个DEF弹药都设了TirReflexe=True，但全库2092个弹药中2001个也设了此值。
所以“打开TirReflexe就能拦截所有导弹”不是本次证据支持的结论。
原生D79BB0路径同时读取+F2与+F3，完整触发状态仍需进一步追踪。

### 目标方：反舰弹拥有一套可被攻击的实体配置

| 配置 | 普通ATGM／空空／SEAD导弹 | 原版可拦截反舰弹 |
| --- | --- | --- |
| 实体类 | TUniteDescriptor | TUniteDescriptor |
| 制导模块类 | TModuleGuidedMissileDescriptor | 相同 |
| Flags对象 | 102865 | 103417 |
| InitialFlagSet | 102,24,103,67,109,78 | 102,24,103,67,109,10,57 |
| Position对象 | 102866 | 103418 |
| Position.InGeoDb | 未设 | True |
| Damage模块 | 无 | 有，通常经TModuleSelector选择 |

已经定位到的具体含义：

- **flag109**：B9D2C0的分类函数将其归为内部目标类别6，随后读取弹丸射程。
  普通导弹也有此标志；它本身不是“可被拦截”的充分条件。
- **flag57**：DA2C70资格检查明确要求该位存在；普通导弹没有这一位。
- **InGeoDb**：反舰弹开启空间索引；普通导弹没有开启。原生自动搜寻不能只靠
  一个“逻辑上能打它”的返回值，还要能取得目标候选。
- **Damage**：导弹成为可受伤目标时所需的耐久和装甲配置。普通导弹默认没有。
- 10、78等其他标志的全部语义本轮尚未穷尽，不给它们擅自命名。

Harpoon实体100026与Penguin实体100671都带相同的可拦截配置，但前者制导模块
Guidance=1，后者为普通0。**因此反舰弹可被拦截不依赖它采用雷达制导。**

反舰弹Damage默认实例108789：MaxDamages=1、MaxHPForHUD=1；同类还有2与3的配置。
共同受伤描述符111318引用装甲59253，四向都为81311，内部BaseBlindage=4。
Damage选择器103421在ParamId11等于1或2时选择一个没有Descriptor的过滤项；
这说明受伤模块存在条件选择，不能把Default引用当作所有阶段都生效。
本轮未最终解释ParamId11的各阶段含义。

这里没有读到一个名为IsTargetableAsProjectile的原版受伤字段；实际入口是
上述标志、Position和Damage的组合。Toolkit界面的“Can be shot down”是编辑器
概念，不能据其名称假设NDF存在同名原生布尔。

## 三种不同的“类型”必须分开

### 1. 注册类：决定可装载的结构与原生实现

| 层 | 真实注册类 | 由类区分的内容 |
| --- | --- | --- |
| 弹药 | TAmmunition | 本轮全部弹药共用此类，炮弹／ATGM／SEAD没有各自子类 |
| 导弹实体描述 | TUniteDescriptor | 模块容器；烟、火等实体也能使用这一层，不能只看基类认定导弹 |
| 常规装备描述 | TUniteAuSolDescriptor | 陆地、水面、直升机、固定翼广泛共用 |
| 导弹制导 | TModuleGuidedMissileDescriptor | 模块类型与控制器实现 |
| 导弹运动 | TMouvementHandler_GuidedMissileDescriptor | 与陆车、直升机、飞机运动模块的类不同 |
| 武器瞄准 | TTurretUnitDescriptor / TTurretTwoAxisDescriptor / TTurretInfanterieDescriptor | 炮座／双轴／步兵挂载结构 |
| 耐久 | TModernWarfareDamageModuleDescriptor | 受伤与装甲接口；不是导弹专有子类 |
| 目标管理 | TTargetManagerModuleDescriptor / TTargetCoordinatorModuleDescriptor | 原生目标管理实现 |

EXE RTTI同时确认：TAmmunition的vtable是019B00AC，
TModuleGuidedMissileInstance是019B9E40，
TMouvementHandler_GuidedMissile是019B9DA4。
没有因为发射平台或弹头名称不同而切换到专用SEAD／反舰C++子类的证据。

### 2. 弹药与制导字段：决定同类实例如何工作

| 字段／模块参数 | 本机原版取值 | 已确认含义与边界 |
| --- | --- | --- |
| TAmmunition.Guidance | 默认0；1；2 | 0为普通通道，1为雷达，2为反辐射；0不等于没有制导 |
| GuidedMissile.Guidance | 同上 | 在途导弹模块的模式；应与弹药侧保持一致 |
| IsFireAndForget | 默认False / True | 独立控制射后不理；不能从Guidance推导 |
| 挂载TirEnMouvement | 布尔 | 发射平台是否可以边移动边使用武器；与持续制导配合形成GUID／SA的行为差别 |
| ProjectileType | 默认0，1～5 | 编译实现的弹道分支，不是目标分类，也不是寻的器型号 |
| TirIndirect | 布尔 | 间接射击／位置攻击相关行为 |
| MissileDescriptor | 对象引用 | 绑定具体导弹实体与模块图 |
| MissileTimeBetweenCorrections | 数值 | 制导修正相关输入；精确时序、重掷次数本轮未确认 |
| Arme | 原版行号0～64 | 伤害矩阵选择，不是制导类型 |
| PhysicalDamages / 范围等 | 数值 | 伤害强度、范围与压制 |
| IsSubAmmunition | 布尔 | 集束行为；包含顶甲选择等代码效果，不能只作显示标记 |
| FireDescriptor / SmokeDescriptor | 引用 | 火／烟实体效果的模块组合 |

`Guidance`原版分布：未设1977、雷达1共100、反辐射2共15；雷达炮也在100个之内。
通古斯卡Twin 2A38M弹药81233：Guidance=1但不是导弹；9M311M弹药81234：
ProjectileType=5但Guidance为普通0。这两个例子直接证明这些维度不能合并。

`ProjectileType`本轮读值如下；未设字段与显式写0在序列化记录里不同，表中保留
“未设”数量，解释默认分支时按原生0处理：

| 值 | 对象数 | 数据用途 |
| --- | --- | --- |
| 未设／默认0 | 1339 | 普通直接射击等；不等于实体导弹 |
| 1 | 228 | 火炮／迫击炮等弧线弹道 |
| 2 | 17 | 手榴弹等抛射 |
| 3 | 43 | 旧有／废弃的抛射配置；不作为可直接复用的新类型结论 |
| 4 | 105 | 飞机炸弹 |
| 5 | 360 | 带MissileDescriptor的导弹 |

C2BBB0在+EC读取该值，明确判断0～5并走固定跳转表。新增数值6并不会产生
第七种新弹道算法，而是落入现有默认分支；“字段容得下整数”不等于有新行为。

### 3. 运行时目标通道：决定读取哪组交战射程

目标类别不是从MBT／侦察车／运输车等角色名称直接映射。B9D2C0读取目标Flags，
B54EA0更新Position+E4，DA5B90返回分类，目标快照再把它保存在+64。
C2BA70按照下表选择弹药的最大射程；最小射程由C2BB60对应选择。

| 原生战斗目标值 | 分类条件，按函数判定先后 | 最大射程字段 |
| --- | --- | --- |
| 5 | flag101 | PorteeMaximaleHA，+7C，飞机 |
| 4 | flag98 | PorteeMaximaleTBA，+74 |
| 3 | flag99 | PorteeMaximaleTBA，+74，直升机相关状态 |
| 6 | flag109 | PorteeMaximaleProjectile，+84，弹丸 |
| 1 | flag110 | PorteeMaximaleBateaux，+8C，舰船 |
| 2 | 以上均不满足 | PorteeMaximale，+6C，普通地面 |

flag98／99的完整状态迁移尚未逐项跟踪；本轮确认两者都进入TBA射程，不能
据此宣称落地／悬停／升降各阶段都已实测。
DA5B90还会对船类检查受伤描述符的可作为船目标条件，部分情况回落类别2。
对应NDF字段为Damage.IsTargetableAsBoat；两栖车辆移动能力与反舰弹资格不能画等号。

特别注意：ScannerConfiguration.UnitType及SpecializedDetections键使用的编号
语境与此表不同。例如Scanner的6用于舰船，战斗目标6用于弹丸。不能把所有名为
UnitType或整数类型的字段放进同一个枚举。

## 原生交战链中的不同关口

下面是职责分层，不表示所有武器都严格按单一函数顺序执行：

```mermaid
flowchart LR
    A[实体存在与空间候选] --> B[阵营与探测可见性]
    B --> C[原生目标通道]
    C --> D[弹药资格与特殊条件]
    D --> E[射程 视线 炮座 库存 状态]
    E --> F[发射与在途制导]
    F --> G[命中 碰撞 拦截销毁]
    G --> H[伤害矩阵 装甲与效果]
```

- **候选与可见性**：可被查询的空间对象、敌我、扫描器强度／专用探测、隐蔽等。
  SEAD还需要平台ScannerConfiguration.OpticalStrengthAntiradar；只有反辐射弹
  没有反雷达发现能力，并不自动获得同样的未知目标搜寻表现。
- **资格**：D87CF0遍历武器并调用DA2C70；后者先检查对应射程为正和目标flag57，
  再走特殊资格与伤害／装甲有效性检查。伤害矩阵零倍率可以影响能否被选作目标。
- **反辐射**：DA2D44检查弹药Guidance=2；DA2DD9要求目标至少有一门未关闭的
  Guidance=1武器。不是依据目标的“防空”名称或组卡分类。
- **在途**：CEF6B0对制导模块模式2调用DB0610检查目标雷达状态；因此首次开火
  判定与弹出管后的追踪是两条都要改的链，不能只修改一次锁定。
- **毁伤**：Arme与命中方向装甲档查TGameplayArmeArmureContainer；HP、范围、
  压制、集束顶甲等另行参与。详见[CLU调查](CLU_DAMAGE_RESEARCH.md)。
- **自动开火与玩家命令**：TirReflexe、开火状态、目标协调、位置攻击、炮座可用性
  是不同入口；改一个资格钩子不自动解决所有入口的一致性。

## 装备本身的类型是否能扩展

用户所指的主战坦克、装甲侦察车、火力支援车、武直等，主要落在
`TTypeUnitModuleDescriptor.TypeUnitValue`及`TypeUnitHintToken`，不是Factory。

| 字段／机制 | 用途 | 扩展边界 |
| --- | --- | --- |
| TypeUnitValue | 原生角色枚举；RTTI类型TTypeUnit::Type | 编号的原生消费逻辑已编译；加整数不等于注册新玩法 |
| TypeUnitHintToken | 装备类型说明文字 | 可新增本地化文字和引用；显示扩展较容易 |
| NameInMenuToken / 图标资源 | 名称和表现 | 可配置新名称和资源，需相应UI绑定 |
| UnitMovingType | 移动介质／通行规则 | 编译规则与具体运动模块配合；不是任意新角色库 |
| Flags / Scanner.UnitType / Damage | 战斗目标能力与感知 | 组合可调，但既有编号语义与分支固定 |
| 自定义GUID→角色／标签表 | Mod自有分类 | 可扩展；需要运行时代码让交战、AI与UI消费它 |

例：TypeUnitValue=2是主战坦克、11是防空炮、19是侦察班、27是武装直升机、
32是侦察直升机。原版中SEAD飞机与部分舰船的TypeUnitValue未设置，但类型说明
文字不同，进一步说明“角色整数”“说明文字”“战斗目标通道”互不等同。
原版还存在Smoke=36、Fire=37等角色；观察到的空号不代表安全可用的新类型槽。
`TEnumUnitTypeForPool`是另一个用于Pool语境的列表，不能当成上述角色枚举注册表。

因此：可以新增“无人机／巡飞弹／主动防护车”等装备，并用既有实体类、模块、
新外观与自有角色表实现；不能只在CLAS或TypeUnitValue里添一个名字就期待引擎
自动认识新的原生类别。新增真正C++注册类还涉及构造、反射、控制器、序列化与
生命周期；当前项目更适合保持原生类并在运行时扩展语义。

## 导弹类型是否能扩展

- **新增型号与配置：可以。** 克隆弹药、导弹、制导／运动、受伤及外观描述符，
  隔离GUID和共享引用，仍使用已存在的类。
- **重新组合已有行为：可以制作候选。** 射后不理、反辐射、弹道、HP、可拦截性
  不必绑定一个现实弹种名称。但不是任意组合都已获原生代码或实战支持。
- **新增原生Guidance枚举行为：不能只靠填3、4。** 现有代码明确比较1／2，
  没有“读一个自定义寻的器脚本”的通用接口。
- **新增寻的／攻顶／再捕获／拦截细分：可用运行时扩展。** 项目已有HJ-8／HJ-9
  轨迹与再捕获源码，以及EW对反辐射入口的拦截；这些是可复用接口的证据，
  不代表本轮新导弹交互已完成实战验证。
- **让炮弹、炸弹都成为可拦截目标：工作量更大。** 它们默认不一定是带Position、
  Damage与世界ID的导弹实体，不能只给所有TAmmunition加一个统一标志。

## 重建方案：在原生通道之上增加独立的交互规则

建议原生五组射程通道先作为底层适配层，Mod另建以下彼此独立的维度。
以下是设计建议，尚未写入正式配方或安装：

| 维度 | 示例 |
| --- | --- |
| 平台角色 | 坦克、舰船、有人机、直升机、无人机、巡飞弹 |
| 目标载体与状态 | 地面、空中、水面；飞行／落地；是否持续辐射 |
| 感知方式 | 光学、雷达、红外、被动射频、外部照射／数据链 |
| 导引依赖 | 发射平台持续跟踪、外部照射、自主寻的、指令更新 |
| 弹道 | 直射、抛射、巡航、攻顶、俯冲 |
| 毁伤 | HE、KE、HEAT、集束、火、烟，以及自有扩展 |
| 拦截目标属性 | 可发现／可拦截、耐久、大小、速度、威胁类别 |
| 拦截器能力 | 近防炮、点防空、主动防护、反巡航／反弹道能力及允许目标集合 |

交战规则应返回允许／拒绝与原因，再由原生处理距离、瞄准和具体射击；在途
另外处理失锁、诱骗、再捕获与被摧毁后的载荷取消。允许目标集合与伤害表分离，
避免通过“把某行伤害改零”同时承担禁止锁定、无法命中与无法造成伤害三种语义。

第一轮适合做一个能覆盖关键入口的隔离试验：地面拦截器对一枚改为可拦截的
普通ATGM开火，并保留原版Harpoon、Penguin与SEAD作为对照。先验证“可拦截性
能独立于反舰用途”，再加入不同拦截器对不同弹种的权限矩阵。

需要分别验证：自动搜敌、指定攻击、最小／最大射程、遮挡和未探测目标、
目标空中／落地状态、拦截成功后原弹不再造成迟到伤害、发射者死亡、目标死亡、
SEAD关雷达、伤害与经验、友军共享视野、AI，以及双端相同配置的联机同步。
本轮这些新候选实测均未执行。

## 重现、产物与后续未决点

```powershell
python development/tools/runtime/weapon_target_probe.py
```

工具验证原版NDF与EXE哈希，生成本机忽略目录
`development/build/weapon-target-research/report.json`与限定函数范围反汇编。
报告包含原始对象、字段注册偏移、运行时RTTI、角色清单、导弹模块图、11项精确
指令校验与全量弹药／模块Guidance一致性检查。仅读文件，不连接运行中进程。

原版NDF SHA256：
`172e481d80b4e07c057b43b758191e389e5f79b34d0e566357f768a1e2be151b`。
EXE SHA256：
`5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d`。

尚未穷尽：自动拦截的全部候选优先级、flag10／78等标志的独立作用、所有角色
枚举的AI／UI消费者、flag98／99的全部状态迁移、制导修正计时、ECM／命中重掷
细节、TypeArme等本地化token是否在个别特殊代码路径中被硬编码读取。
不能把本次分类测绘表述成这些细节已经全部逆向完毕。

外部交叉核对：
[社区内部机制手册](https://github.com/ResidentMario/wargame/blob/master/Wargame_Internal_Values_Manual.tex)
记录DEF与弹丸射程的关系；其“Guidance=0没有制导”等说法不适合直接用于新体系。
[Toolkit武器参数](https://blacktearemos.github.io/WGRD-Mod-Toolkit/parameters/weapons/)
与[导弹参数](https://blacktearemos.github.io/WGRD-Mod-Toolkit/parameters/missiles/)
提供界面字段说明。本文的具体ID、标志和地址以本机原版回读与EXE校验为准。
