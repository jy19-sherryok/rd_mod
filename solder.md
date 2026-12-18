# 红龙原版步兵的关节、动作与班组分工

本次只读调查，基线为 PC 131544。范围为默认模块含 `GroupeCombat` 的全部 372 个地面单位描述符。包括隐藏模板，不把同一单位的载具组合再计一次。本文的“成员”指班内可分别播放动作的士兵。单位、成员、射击动作、发射特效和伤害结算分别计数。

## 为什么同班有人趴着，有人站着开火

**班组接收命令、分配目标并管理武器，每名成员保留自己的动作状态、姿态计时器和射击计数。** 玩家观察到的混合姿势有三条能同时成立的原因。

1. 班组分派普通射击动作时会挑选成员并错开时机。每位成员还能在自身的瞄准、射击、装填、受击等动作间切换。一次武器事件不要求所有人同步抬枪。
2. 原版给主外观和第二外观不同的动作权限。有指定射手的武器走单人路径。其中特殊武器可转到独立的举起、瞄准、射击、放下动作。同一时刻其余成员仍能使用受压低姿态。
3. 当前姿势还取决于实际播放的上下身片段。受压待机名里的 `stand` 可能对应贴地姿势，瞄准上身还可以复用普通站姿。贴近地面的模型也可能正在受击、眩晕或死亡。看一次静帧不能判定谁在结算火力。

**只剩一人时，普通减员路径保留最后一个成员槽。** 原版 370 个双外观班把指定武器组交给这个槽。它可以兼任多个角色，具体拿什么武器取决于该班配置。

[只剩一人为何仍能使用多种武器](#只剩一人的全武器现象) · [41 个骨架节点](#3-原版骨架的-41-个节点) · [动作键索引](#全部动作键与剪辑索引) · [程序依据](#按程序复查)

**用十人中国陆战队 ’90 举例。** 满编时初始化九个主外观和一个第二外观。一般群射路径的名义目标是六人。若优先成员符合条件，他计入这六人，其余名额从当前武器分配到的候选者中抽取。若当前武器指定单人，就只通知绑定成员。这个班的第二组武器中，两个条目都指定单人，但只有一个要求切换特殊武器动作。单人动作与其他人的低姿态可以并存。六人是一次群射分派的目标值，不能据此预测画面上正好六个枪口同时冒火。

证据分三层。下文的字段、引用、网格和关键帧来自原版文件。成员分派、状态号与计时来自同版本程序的只读静态分析。混合姿势来自玩家的局内观察，本轮没有录制战斗或跟踪该帧的实际武器和状态，所以无法把那一帧唯一归因给某个分支。

## 1. 两人、五人、十人、十五人班

| 满编 N | 描述符总数 | ShowInMenu 首项为真 | 满编主外观 + 第二外观 | 普通群射目标 | 名义末位延迟 | 损失一人占满编 |
|---:|---:|---:|---|---:|---:|---:|
| 2 | 79 | 78 | 1 + 1 | 1 | 0 | 50% |
| 5 | 85 | 81 | 4 + 1 | 3 | 0.50 | 20% |
| 10 | 172 | 164 | 9 + 1，另有两个单外观模板 | 6 | 1.25 | 10% |
| 15 | 36 | 36 | 14 + 1 | 9 | 2.00 | 约 6.67% |

- 372 项的 `NbSoldatInGroupeCombat`、`Damage.MaxDamages` 和 `MaxHPForHUD` 全部同值。表中损失比例是算术值。部分损伤如何取整和停用哪些成员槽，见第 6 节。枪械威力是否线性衰减还需另查结算逻辑。
- 每个班有自己的行为对象。剔除人数及动画访问器引用，其余字段逐项相同。372 份行为访问器展开后，键和动画描述对象也逐项相同。没有按人数拆成四套走跑、蹲卧或射击动画。
- `ShowInMenu` 有五项。359 个单位为全真，13 个仅首项为假。此列仅用于区分统计口径，未按国家、年份、模式或卡组进一步过滤。
- 370 个单位提供第二外观，均恰好有一个武器组含指定单人的条目。余下两项为 19862、19866 的德、美轻步兵 `SOLO` 模板，虽然名称有 SOLO，数据仍为十人，只有主外观且无指定单人条目。
- 370 个双外观单位中，364 个主副模型路径不同。19027、19691、19752、19861、19865、19867 两路指向相同网格。即使衣服、装备一样，成员仍可处于不同动作。
- 速度也独立配置。四档 `Maxspeed` 原值 1170、1560、1950、2340 在四种人数中均有实例。两人班有 70/79 是 1170，十五人班有 17/36 是 2340。人数不决定移动速度。

### 四个同国样本

| 对象与内部名 | 人数 | 主模型 | 第二模型 | 武器组和事件编号 | 有效 Salves 槽 |
|---|---:|---|---|---|---|
| 18884 CHI_HN5A | 2 | Hong_Ying_5A | Hong_Ying_5A_bazooka | 1、3 / 2★ | 0=4，1=6 |
| 18883 CHI_CMD_squad | 5 | Zhanshi_75 | Command_Squad | 1、3 / 4☆ | 0=10，2=5 |
| 18881 CHI_90_Marines | 10 | Lu_Zhandui_75 | Lu_Zhandui_90_bazooka | 1、3 / 2★、4☆ | 0=20，1=6，2=24 |
| 18890 CHI_Reserve | 15 | Yubeiyi | Yubeiyi_bazooka | 1、3 / 2★ | 0=30，1=6 |

斜线分隔 `TTurretInfanterieDescriptor`，数字取自 `weapon_effet_tagN`。☆ 表示 `AnimateOnlyOneSoldier`，★ 表示还开了弹药的 `NeedModelChange`。表内库存为齐射槽原值，不能当作弹丸总数。原版 18881 是十人，项目中沿用其外观的十五人班需另看自己的编制数据。

### 哪些差异跟武器有关

| 人数 | 挂载条目数为 1 / 3 / 4 的单位数 | 含 0 / 1 / 2 个单人条目的单位数 | 含 0 / 1 / 2 个切换模型条目的单位数 |
|---:|---:|---:|---:|
| 2 | 0 / 71 / 8 | 0 / 71 / 8 | 5 / 67 / 7 |
| 5 | 0 / 54 / 31 | 0 / 54 / 31 | 27 / 42 / 16 |
| 10 | 2 / 26 / 144 | 2 / 26 / 144 | 2 / 162 / 8 |
| 15 | 0 / 5 / 31 | 0 / 5 / 31 | 0 / 36 / 0 |

两人班也可有四个武器条目，十五人班也可只有三个。原版没有“一个挂载条目就分配一名士兵”的关系。五人指挥班的第二外观和单人开火也不必携带发射筒。

## 2. 从单位到每名士兵

以 18881 的默认分支为索引，引用号只在此基线有效。

```text
18881  Unit_CHI_90_Marines
  GroupeCombat 22503 → Default 35978
    BehaviourDescriptor 48550 → AnimationFastAccessor 61454 → 82695
    GfxPorteur 47437 / GfxPorteurGhost 18532
    GfxWeaponModels 48551
      GfxWeaponModel          61455 → 82696 → biped 94255
      GfxSecondaryWeaponModel 61456 → 82697 → biped 94263
      GroupDepiction          59219 → 81340 → 移动声音 94264
  WeaponManager → 武器组 48548、48549 → 挂载 61450 至 61453
  Damage → CommonDamageDescriptor 47434
  Cadavre 21003 → 条件分支 34549 → 47439
```

- 步兵从 `GroupeCombat` 进入。18881 的模块列表没有普通车辆常用的 `ApparenceModel`。班组模块明确引用 Position、WeaponManager、Cadavre、Damage。它的 `Selection` 还含 34407，条件 47302 为参数 11 等于 1，没有指定替代描述符。不要把这一过滤分支当成默认对象。
- 372 个班共用班组声音外观 59219。两路士兵模板分别挂 `biped`，默认键 `STAND`。两路都引用 103130 的躯干扭转算子，作用于 `Bip01 Spine`。躯干朝向可以叠加在行走动作上。
- 742 个主副模板入口均用 94256。LOD 阈值原值为 20000、125000、250000。每个入口的 high、mid、low 三个描述符指向同一路径，none 无可见网格且有 `RequireOthersSkeleton` 标志。视距、骨骼是否复用和士兵是否阵亡要分开看。

### 创建顺序与角色

原版程序先取 N 和整数半数 H。按创建次序 i 从 0 到 N−1，写入成员槽 j 的规律为 `i < H 时 j=i，否则 j=N−1+H−i`。当 j 等于 N−1 且第二外观可用时取第二外观。其他位置先检查自定义逐槽模型列表，再回落到主外观。此次 372 个持有对象都未填写逐槽列表。

| N | 按创建先后写入的槽号，方括号标出第二外观槽 |
|---:|---|
| 2 | 0、[1] |
| 5 | 0、1、[4]、3、2 |
| 10 | 0、1、2、3、4、[9]、8、7、6、5 |
| 15 | 0、1、2、3、4、5、6、[14]、13、12、11、10、9、8、7 |

成员槽号和屏幕上的左右位置不是同一个概念。组装结束后程序另存末槽成员作为优先对象。遍历武器组时，遇到组内首个指定单人的条目，就把该组映射给从末槽向前取出的一个成员，然后转到下一组。因此 18881 的 2 和 4 都在 48549，映射到同一成员。不能据两条标志推断同时存在两名特种武器手。减员时按逻辑槽而非创建次序更新，见第 6 节。

## 3. 原版骨架的 41 个节点

按 742 个模板入口的实际网格路径去重得到 583 个模型。逐个解析 `skeleton_all.spk`，每个都有 41 个节点。下表按陆战队 ’90 主模型 553、副模型 554 的记录顺序。左右并列时，父索引同序配对。表中的“父”指包内父索引。骨骼名按资源大小写展示，SPK 索引中存为小写。权重是动作遮罩，不是顶点蒙皮权重。

| 索引 | 名称 | 父 | 作用 | TOP / BOTTOM |
|---|---|---|---|---|
| 0 | Bip01 | −1 | 动画根，携带高度和位移 | 0 / 1 |
| 1 | Bip01 Footsteps | 0 | 脚步辅助节点 | — / 1 |
| 2 | Bip01 Pelvis | 0 | 骨盆 | 1 / 0 |
| 3 | Bip01 Spine | 2 | 下脊柱，torso 扭转轴 | 1 / 0 |
| 4 | Bip01 Spine1 | 3 | 上脊柱 | 1 / 0 |
| 5 | Bip01 Neck | 4 | 颈部，分出头与左右锁骨 | 1 / — |
| 6 | Bip01 Head | 5 | 头 | 1 / — |
| 7、17 | Bip01 L/R Clavicle | 5、5 | 锁骨 | 1 / — |
| 8、18 | Bip01 L/R UpperArm | 7、17 | 上臂 | 1 / — |
| 9、19 | Bip01 L/R Forearm | 8、18 | 前臂 | 1 / — |
| 10、20 | Bip01 L/R Hand | 9、19 | 左手可挂投掷事件，右手分出两条武器链 | 1 / — |
| 11、25 | Bip01 L/R Finger0 | 10、20 | 第 0 指近节 | 1 / — |
| 12、26 | Bip01 L/R Finger01 | 11、25 | 第 0 指末节 | 1 / — |
| 13、27 | Bip01 L/R Finger1 | 10、20 | 第 1 指近节 | 1 / — |
| 14、28 | Bip01 L/R Finger11 | 13、27 | 第 1 指末节 | 1 / — |
| 15、29 | Bip01 L/R Finger2 | 10、20 | 第 2 指近节 | 1 / — |
| 16、30 | Bip01 L/R Finger21 | 15、29 | 第 2 指末节 | 1 / — |
| 21、23 | Arme_1、Arme_2 | 20、20 | 两条武器骨 | 1 / — |
| 22、24 | FX_Tir_01、FX_Tir_02 | 21、23 | 各自的射击特效锚点 | 1 / — |
| 31 | Bip01 Xtra01 | 2，部分为 0 | 上下层都参与的辅助骨 | 0.5 / 0.5 |
| 32、36 | Bip01 L/R Calf | −1 | 小腿 | — / 1 |
| 33、37 | Bip01 L/R Foot | −1 | 脚 | — / 1 |
| 34、38 | Bip01 L/R Thigh | −1 | 大腿 | — / 1 |
| 35、39 | Bip01 L/R Toe0 | −1 | 脚趾 | — / 1 |
| 40 | Soldat | −1 | 同名模型节点，未见独立动作遮罩项 | — / — |

`L/R` 在文件里各自展开为 L 或 R。破折号表示该遮罩未明列此节点。腿部八个节点在这些编译骨架里父索引均为 −1，动画包同样如此。不要按解剖顺序强行补出骨盆→大腿→小腿的父链，或凭 −1 断定腿部没有动画。手指只有三条双节链，未找到单独眼、下颌或每根五指的完整链。41 个节点中包含辅助点和武器特效点。

**同为 41 节点仍有四种布局。** 按名称、父索引和顺序表归类，513 份与上表一致，60 份把 Xtra01 接在根节点并调整顺序表，另有 6 份把第 22 号写成 `fx_tourelle1_tir_01`，4 份在第二种布局上将第 21 号写成 `arme_1_`。前一组包括 Specialni_90、Vysadkaru_90 两者的主副模型，以及 Padobranci_90、Spetsnaz_GRU。后一组为四份 SASF 模型。名字异常不能证明引擎必然漏特效，需要分别观察。

### 上下身混合

`t_` 对应快速键 TOP，遮罩 108520，合并码 0xFF00，动画槽 1。`b_` 对应 BOTTOM，遮罩 108522，合并码 0x00FF。两份遮罩在根、骨盆、脊柱和 Xtra01 上明确写了不同权重。其余全身遮罩也存在于资源库，但这批班组的 188 条绑定只用这两份。

- `ACCROUPI_VISE` 及其三档受压变体，上身都用 `stand_vise`，下身用 `accroupi`。根高度由下层决定，能得到低重心瞄准。
- `COURSE_VISE_SPECIAL` 上身用 `bazooka_vise`，下身用 `course_vise`。也就是边走跑边维持肩射姿势。
- 94 对绑定中这五对取自不同文件，其他配对上下身来自同一文件。即使两层同源，班内不同人仍可进入不同状态。分层解决一个人上下身的组合，独立状态解决多个人的不同步。

## 4. 哪些动作实际播放

班组持有者 82695 内有四个位置，首位是空引用，后三位依次为 95234、95235、95236，含 62、110、16 条绑定。372 个班最终都指向同样的 188 条动画描述。按上下身合并为 94 对，再把跑步、溃退、投掷的额外变体归并，得到 **88 个逻辑动作键**。再按文件去重只剩 **43 个 Fusilier 剪辑**。主外观算子 94255 有 172 条，第二外观算子 94263 有全部 188 条。相差的 16 条正是特殊武器的 8 对。

### 成员状态表

原版 `TSoldierGroupeCombat` 的状态构造分派表有 16 项。状态号、动作键号和武器事件号各有自己的编号空间。

| 成员状态号 | 程序状态 | 主要表现 |
|---|---|---|
| 0、1、2 | Idle、Flee、Look | 待机与行进、溃退、看向目标 |
| 3 | Fire | 常规射击，含方向瞄准、姿态计时及装填 |
| 4 | SecondaryFire | 进入特殊武器，使用 SPECIAL 瞄准和射击 |
| 5 | TernaryFire | 单人普通瞄准及 TIR 路径 |
| 6、7 | Die、DieEx | 两个死亡分支，涉及方向和暴烈死亡条件 |
| 8 | Ghost | 幽灵显示分支，不能当成卧倒或死亡 |
| 9、10、11 | FireSuppressed、FirePinned、FireCowering | 三档受压射击 |
| 12、13、14 | IdleSuppressed、IdlePinned、IdleCowering | 三档受压待机与移动 |
| 15 | Flee 模板的 Stunned 变体 | 眩晕专用分支，另有受击与倒地剪辑 |

### 读文件验证高低姿势

下表取 BAF 第一条根平移轨的 Z 极值，保留一位小数。单位为动画内部坐标，不能直接换成人体高度。单独剪辑的范围也不等于叠加过渡、上下层混合和地形贴合后的最终高度。

| 原始片段 | 根 Z 范围 | 原时长与采样数 | 解读 |
|---|---|---|---|
| stand / stand_vise | 202.4–204.0 | 2.00 秒，61 | 直立待机或瞄准 |
| accroupi | 106.4 | 3.00 秒，91 | 蹲姿 |
| stand_pinned | 50.1 | 3.00 秒，91 | 受压贴地，名称虽有 stand 但重心极低 |
| stand_cowering | 47.2 | 3.00 秒，91 | 另一种贴地姿态 |
| tir | 200.3 | 0.93 秒，29 | 站射 |
| tir_accroupi | 106.4 | 0.93 秒，29 | 蹲射 |
| tir_allonge | 30.3–33.8 | 1.00 秒，31 | 卧射 |
| bazooka_tir | 167.1–198.1 | 2.00 秒，61 | 肩射，根节点明显高于卧射 |
| stunned | 18.3–244.6 | 4.00 秒，121 | 大幅起伏，结束约 106.4 |

这也给出了一个可复核的解释。受压成员可以停在 `stand_pinned` 或 `stand_cowering`，同伴在 `stand_vise`、`tir` 或 `bazooka_tir` 时会明显高出一截。普通受压、被压制两档的常规开火映射到蹲射，Cowering 的常规开火才明确指向卧射。看到队友趴下，不代表其余人一定在用同一条射击剪辑。

### 全部动作键与剪辑索引

省略文件名前缀 `Fusilier_`。斜线两边依次是 TOP、BOTTOM，单个名字表示两层同源。时长取 BAF 头，单位秒。方括号是 `Variant` 值。循环指 `PlayInLoop` 为真，单次指没有设置循环，实际可被状态变化打断。

#### 基础和特殊武器

| 键 | 片段 | 时长 | 播放 |
|---|---|---:|---|
| COURSE | course | 0.8 | 循环 |
| COURSE [1] | course2 | 0.8 | 循环 |
| COURSE [2] | course3 | 0.8 | 循环 |
| COURSE_DROITE | course_droite | 0.8 | 循环 |
| COURSE_GAUCHE | course_gauche | 0.8 | 循环 |
| COURSE_ARRIERE | course_arriere | 0.8 | 循环 |
| DEROUTE | deroute | 0.8 | 循环 |
| DEROUTE [1] | deroute2 | 0.8 | 循环 |
| DEROUTE [2] | deroute3 | 0.8 | 循环 |
| MORT_BALLE | mort_balle | 5.033 | 单次 |
| MORT_BALLE_VIOLENTE | mort_balle_violente | 2.5 | 单次 |
| MORT_EXPLOSION | mort_explosion | 2.5 | 单次 |
| MORT_BALLE_DOS | mort_balle_dos | 5.033 | 单次 |
| MORT_EXPLOSION_DOS | mort_explosion_dos | 2.5 | 单次 |
| STAND_VISE | stand_vise | 2 | 循环 |
| ACCROUPI_VISE | stand_vise / accroupi | 2 / 3 | 循环 |
| COURSE_VISE | course_vise | 0.8 | 循环 |
| COURSE_DROITE_VISE | course_droite_vise | 0.8 | 循环 |
| COURSE_GAUCHE_VISE | course_gauche_vise | 0.8 | 循环 |
| COURSE_ARRIERE_VISE | course_arriere_vise | 0.8 | 循环 |
| STAND | stand | 2 | 循环 |
| ACCROUPI | accroupi | 3 | 循环 |
| TIR | tir | 0.933 | 单次 |
| TIR_SECONDAIRE | grenade | 2.933 | 单次 |
| TIR_SECONDAIRE [1] | grenade2 | 2.933 | 单次 |
| TIR_SECONDAIRE [2] | grenade3 | 2.933 | 单次 |
| RECHARGE | recharge | 2.333 | 单次 |
| HIT | hit | 2 | 单次 |
| HIT_DOS | hit_dos | 2 | 单次 |
| HIT_EXPLOSION | hit_explosion | 2 | 单次 |
| LOOK_AROUND | look_around | 4 | 单次 |
| STAND_VISE_SPECIAL | bazooka_vise | 2 | 循环 |
| COURSE_VISE_SPECIAL | bazooka_vise / course_vise | 2 / 0.8 | 循环 |
| COURSE_DROITE_VISE_SPECIAL | bazooka_course_droite_vise | 0.8 | 循环 |
| COURSE_GAUCHE_VISE_SPECIAL | bazooka_course_gauche_vise | 0.8 | 循环 |
| COURSE_ARRIERE_VISE_SPECIAL | bazooka_course_arriere_vise | 0.8 | 循环 |
| TIR_SPECIAL | bazooka_tir | 2 | 单次 |
| TRANSITION_TO_SPECIAL | bazooka_transition1 | 2.1 | 单次，强制 1 秒 |
| TRANSITION_FROM_SPECIAL | bazooka_transition2 | 2.1 | 单次，强制 1 秒 |

#### 眩晕分支

| 键 | 片段 | 时长 | 播放 |
|---|---|---:|---|
| ACCROUPI_STUNNED | accroupi | 3 | 循环 |
| STAND_STUNNED | stand_pinned | 3 | 循环 |
| DEROUTE_STUNNED | deroute | 0.8 | 循环 |
| HIT_STUNNED | hit | 2 | 单次 |
| HIT_DOS_STUNNED | hit_dos | 2 | 单次 |
| HIT_EXPLOSION_STUNNED | stunned | 4 | 单次 |
| TIR_SECONDAIRE_STUNNED | grenade | 2.933 | 单次 |

#### 三档受压的 48 个逻辑键

行名分别追加列头后缀得到完整键。例如 `TIR_COWERING` 对应 `tir_allonge`。时长见上表或括号。三列仅有部分实际片段改变。

| 键前段 | _SUPPRESSED | _PINNED | _COWERING | 播放 |
|---|---|---|---|---|
| ACCROUPI_VISE | stand_vise / accroupi | stand_vise / accroupi | stand_vise / accroupi | 循环 |
| STAND_VISE | stand_vise | stand_vise | stand_vise | 循环 |
| COURSE_VISE | course_vise | course_vise | course_vise | 循环 |
| COURSE_DROITE_VISE | course_droite_vise | course_droite_vise | course_droite_vise | 循环 |
| COURSE_GAUCHE_VISE | course_gauche_vise | course_gauche_vise | course_gauche_vise | 循环 |
| COURSE_ARRIERE_VISE | course_arriere_vise | course_arriere_vise | course_arriere_vise | 循环 |
| RECHARGE | recharge | recharge | recharge | 单次 |
| TIR | tir_accroupi (0.933) | tir_accroupi (0.933) | tir_allonge (1) | 单次 |
| HIT | hit | hit | hit | 单次 |
| HIT_DOS | hit_dos | hit_dos | hit_dos | 单次 |
| HIT_EXPLOSION | hit_explosion | hit_explosion | hit_explosion | 单次 |
| TIR_SECONDAIRE | grenade | grenade | grenade | 单次 |
| ACCROUPI | accroupi | accroupi | accroupi | 循环 |
| STAND | stand_pinned | stand_pinned | stand_cowering (3) | 循环 |
| COURSE | marche (1.067) | marche (1.067) | deroute | 循环 |
| LOOK_AROUND | look_around | look_around | look_around | 单次 |

## 5. 一次开火如何分到个人

### 两次分配的职责

第一步分配要做什么。班组把有目标的武器组分成指定单人、普通射击和其他目标动作三路。指定单人组先取预先绑定的成员并从余下候选中移出。读取当前弹药的 `NeedModelChange`，为真进入 4，为假进入 5。普通路径再在余下成员和目标之间分配。普通分支中可见对 `Arme`、`TempsEntreDeuxTirs` 等条件的判断。没有目标时，按班组档位进入 0、12、13、14 等待机状态。目标变化、减员和压制档变化都可能引起重新分配。

第二步处理具体开火事件。单人武器只给该组绑定的成员派发。群射路径先算目标人数，再从该组候选里抽取。简化为下面的伪代码，省略目标参数、方向偏移和事件优先级。

```text
若当前挂载指定单人
    通知该武器组映射的成员，结束
K = 截去小数部分(NbSoldatInGroupeCombat × FiringUnitRatio)
已选 = 0
若末槽优先成员属于该组且可用
    通知该成员，已选 = 1
候选 = 属于该组且可用的其余成员
当 已选 < K 且候选非空
    在候选中随机取一名
    传入延迟参数 已选 × DecalageSeFire
    通知该成员，从候选移除，已选加一
```

这里取描述符满编人数 N，乘 0.6 后截断。并未先乘当前存活比例。可用人数、目标分配、指定武器手和当前事件优先级会限制实际表现。首位有优先分支，其他人无放回抽选。对两人组，若一人正在操作特殊武器，只剩另一人进入这次普通射击的候选也很正常。对十五人班，末位参数可能到 2.00。它表示送给成员事件的延迟参数，不能当作枪口画面精确间隔。

### 成员自己的姿态时钟

- `TSoldierGroupeCombat` 保存自己的请求状态与当前状态、待处理事件和延迟、姿态位、剩余时间、射击计数。普通 Fire 与三档受压 Fire 都读取该成员的数据。成员共用行为参数，计时结果分别保存。
- 初始化时姿态位为 0。取一次随机数和 `UpProba=0.4` 作比较。若取值小于 0.4，计时初值在 0 到 6 之间。另一分支按 `(6 + 6×U) × (1−0.4)/0.4` 得到约 9 到 18。这里 U 是新抽取的单位随机数。初始计时已能让成员错开。
- 静止瞄准且满足切换条件时，按时间步递减。普通取样为 `UpTimeMin + U × (UpTimeMax − UpTimeMin)`，范围 6 到 12。切到低姿态的分支再乘 1.5，范围 9 到 18。姿态位 0 在普通瞄准选 STAND_VISE，1 选 ACCROUPI_VISE。移动、动作播放占用、离开射击状态等可改写或推迟计时。`UpProba` 不能解释为固定四成人数始终站着。
- 普通和受压的开火更新均有动作占用和状态检查。达到移动判据时先查 `ProbaTireDeplacement=0.1`。另有姿态切换标志和姿态位判断，低姿态查 `ProbaTirDown=0.2`，高姿态查 `ProbaTirUp=0.7`。三个值用于不同的条件比较，不能相加、套到命中率或直接乘人数。移动分支未中还可能继续走后面的判断。
- 符合动作触发条件时，成员计数小于 `NbBullet=7` 就请求对应 TIR、计数加一，并用 `TirEmptyFrames=4` 作循环取余。达到门槛走 RECHARGE 并清零。普通 TIR 还可与具体武器事件触发的动作并存。不能把 7 解释为实弹弹匣容量，也不能把 4 理解成强制间隔四帧。
- 开火动作有独立的事件入口。常规事件可落在 TIR_SECONDAIRE 的投掷、HIT、HIT_DOS、HIT_EXPLOSION 等动作。特殊武器状态另有进入和退出过渡，以及 TIR_SPECIAL。单人但不换武器的状态用普通 TIR。程序里的 `SecondaryFire` 和动画键 `TIR_SECONDAIRE` 很容易混淆，前者有特殊武器过渡，后者的原版片段是 grenade 系列。

### 特效、外观和结算的边界

744 个步兵武器组均设 `NbFX=1`。全量 1326 个挂载条目中，584 个明确指定单人，369 个同时需要切换模型。没有发现需要切换模型却没指定单人的条目。下表的锚点按主模板上实际存在的对应动作汇总。不是每个单位都会定义每个编号。

| weapon_effet_tag 后缀 | 挂载条目数 | 指定单人 | 需要切换 | 主模板对应 Actions 的特效锚点 |
|---:|---:|---:|---:|---|
| 1 | 372 | 0 | 0 | Fx_Tir_01 |
| 2 | 344 | 344 | 337 | Fx_Tir_02 |
| 3 | 370 | 3 | 2 | Bip01 L Hand |
| 4 | 239 | 236 | 30 | Fx_Tir_01 |
| 5 | 1 | 1 | 0 | Fx_Tir_02 |

例外要逐卡看。19788、19789、19790 的 3 指定单人、4 没指定。19846 Senke 使用 5。19752 的主副模板没有这组 Actions。不能只按编号认定弹种、武器角色或特效一定能播放。

18881 的 61450 和 61451 共用库存槽 0，但指向不同弹药 82691、82692 和不同事件 1、3。两者 `NbTirParSalves=6`、`AffichageMunitionParSalve=60`，与行为对象的 7、4 分属不同计数。61452 与 61453 则分别取 82693、82694，使用库存槽 1、2。即使由同一成员演示也不会把这两个库存合并。单帧枪口数量无法用于计算弹耗、命中或伤害。

## 6. 受压、受击、伤亡和恢复

所有样本共用 `CommonDamageDescriptor 47434`。压制分档点为 0、0.25、0.5、0.75，上限 800。眩晕有独立门槛 300、恢复字段 5。不能把眩晕当成简单的第四级压制动画。程序读取班组档位再为各成员选状态。下面并列的是数据中的档序及程序对应的常规状态，未复测 UI 翻译、经验加成和切档精确时刻。

| 档 | 常规射击 / 待机状态号 | 步兵速度倍率 | 散布倍率 | 步兵射速倍率 | HitModifier |
|---|---|---:|---:|---:|---|
| 0 | 3 / 0 | 1 | 1 | 1 | 未填写 |
| 1 | 9 / 12 | 1 | 1.5 | 0.83 | −0.05 |
| 2 | 10 / 13 | 0.5 | 2 | 0.625 | −0.15 |
| 3 | 11 / 14 | 0.5 | 2.5 | 0.33 | −0.30 |

四档的 `InfDamagesMultiplier` 都是 1。压力会改变动作和多个战斗参数，两条路径要分开验证。没有证据能由某一个人趴下直接推出该成员获得了独立减伤。

**受击。** 在有剩余成员的分支，普通命中反应使用 `OnHitProbaNormalWeapon=0.06`，其他武器为 `OnHitProbaOtherWeapon=0.01`，两者都还乘调用方传入的量。通过比较后，普通分支选一名成员，另一分支遍历成员发送事件。此处是动作反应，不能用 6% 或 1% 推算杀伤概率。

**减员与恢复。** 两处人数更新代码读取同一对运行时数值，按最大生命 M、累计损伤 D 解释，正数区间的有效成员目标为 `max(1, floor((M−D) × (N/M) + 0.5))`。该解释由满编参数、差值、减员与恢复两向分支交叉支持。程序再取 N 减去目标数，得到需停用的槽数。这个分支针对仍存在的班组，整班销毁另走处理。不要由下限 1 推出最后一人不会死亡。

- 停用数增加，从旧停用数开始，按槽号升序标记至新停用数前一位。成员置失效标志，按条件触发死亡或隐藏。人数恢复时对相应区间清除标志并恢复，再更新动作分派。
- 依这条路径，十人班从 10 减到 7 会停用 0、1、2，恢复到 9 则恢复 1、2。末槽 9 的第二外观保留到最后。两人班减到 1 时同理保留槽 1。这个结果只描述逻辑槽，不能把槽 0 认定为屏幕左边、最靠前或最接近弹着点的人。未观察驻楼、运输载具被毁和整班死亡是否都走同一路径。
- 死亡剪辑区分子弹、暴烈死亡、爆炸和背向变体。需结合方向与分支条件再看 `ProbaViolentDeath=0.65`。`DeathOnExplosionDuration=0.5` 是行为字段，原始爆炸死亡片长 2.5 秒。尸体分支 47439 另设 `KillAsInfanterie`、`CadavreDuration=10`、`FadingDuration=1`，接管列表含 GroupeCombat、MouvementHandler 和 Transporter。三组时间不能互换。

### 只剩一人的全武器现象

玩家实战观察到班组仅剩一人时仍可使用全套武器。原版数据与分派代码给出了两层解释。

**成员层保留末槽。** 以 18881 为例，普通逐次减员路径先停用 0 至 8，最后留下 9。末槽用第二外观，既是 48549 的指定射手，也在参与普通武器分配时有优先分支。PF-89 与 Type 81 机枪共用这一个指定射手，二者的动作还不相同。这个例子里的“机枪手和二号武器手最后倒下”可以更精确地说成“两个角色由同一个末槽成员演示，普通减员最后才轮到他”。

**武器层仍属于班组。** 372 个 WeaponManager 的序列化字段都是班组控制器、武器组和库存等信息。上述减员循环更新成员失效标志、表现和目标分配，未见按已倒下成员逐件删除武器或清空库存的步骤。剩一人能继续使用可用的各类武器，与同一人能否同时把全部发射动作演完是两个问题。观察不证明同时射击、各武器射速不变、伤害不衰减或无视弹药、目标类型和装填条件。

| 样本 | 普通条目对应名称 | 末槽指定组对应名称 | 只剩一人时应怎样理解 |
|---|---|---|---|
| 18884 两人防空组 | TQBZ-56 | HN-5A | 留下的指定射手可演示防空武器，没有另一个机枪手槽 |
| 18883 五人指挥班 | TQBZ-56 | Type 67 | 第二外观为 Command_Squad，也承接机枪条目 |
| 18881 十人陆战队 ’90 | QBZ-81 | PF-89、Type 81 | 两种武器共用末槽，武器库存各自保留 |
| 18890 十五人预备役 | TQBZ-56 | Type 56 | 末槽对应第二武器，未另设机枪条目 |
| 19788 SAS | M16 | AT4、FIM-92A Stinger | 末槽可承担反坦克、防空两种角色，不能统称为机枪手 |

按原版 `unites.dic` 的武器名称去重，有 186 个班的指定组含两种名称，184 个班只有一种，另两个 SOLO 模板无指定组。例如 18894 的两个指定条目都叫 Type 78 RR。优先保留的是成员槽和对应的任务，角色由该班武器组决定。即便只有一个存活模型，也不能从他手里当前显示的枪判断全班还能用什么。

## 7. 其他行为字段与适用范围

以下补齐行为描述中的移动、观察和特殊表现字段。除明确验证的分支外，数值仅按原始字段记录，不把内部距离换算成米、概率换算成每秒次数，也不据此断言每种动作在零售版都能触发。

| 用途 | 共同字段与原值 | 读法 |
|---|---|---|
| 位置扰动 | NoiseMin 35，NoiseMax 45，NoiseTimeMin 2.5，NoiseTimeMax 5 | 位置变化与时间参数，未测实际路径分布 |
| 阵形与归位 | Dispersion 150，DispersionMax 187.5，SoldatsDistanceMin 500，CoeffRepositionement 0.02，RegroupSpeed 400 | 四种人数共用，不能直接把 500 当成员间实测间距 |
| 移动和动画切换 | MargeAnimation 0.05，MinDistance 10，DeltaDistance 90 | 待机、瞄准等判断可见 MinDistance 与负 DeltaDistance 的比较，未还原完整导航算法 |
| 观察与威胁 | IdleLookProba 0.03，ViseMenaceTimeMin 1，ViseMenaceTimeMax 7，ProbaViseMenace 0.015 | 待机存在随机 LOOK_AROUND，威胁注视时机仍需局内确认 |
| 投掷 | GrenadeFXDelay 1.8 | 与三段约 2.93 秒的 grenade 剪辑分开记录 |
| 出现与淡入 | FadeInTime 0.5，MarginApparitionDistance 26 | 不等同于尸体淡出 |
| 下落相关 | FallingSpeed 3000，DropingSpeed 9000，DropingDistance 10000，TimeToLeaveWorldAfterDroping 2，OnGroundWaitingTime 2 | 保留原拼写。字段存在不足以证明普通步兵拥有空降命令 |
| 下落扰动 | FreeFallRatio 0.02，FreeFallSpeedRatio 4，NoiseMinOscillations 0.5，NoiseMaxOscillations 1.5，HorizontalNoiseAmplitude 2000，OrientationNoiseAmplitude 1.5 | 未核实全部调用场景 |

## 8. 资料来源与复核办法

只读 PC 131544，未修改 EXE、归档、配方、卡组、存档或运行中的游戏。NDF 使用项目校验过的零售基线。游戏目录下同名 NDF 本机哈希不同，已排除。以下为本机可复核位置，不随文档提交商业资源。

| 内容 | 文件与核对点 |
|---|---|
| 原版数据 | `development/build/source-game/Data/WarGame/PC/131544/NDF_Win.dat` 内 `pc\ndf\patchable\gfx\everything.ndfbin`，126019 个对象。[reader.py](development/tools/audit/reader.py) 核对基线 |
| 名称 | 同一基线的 `130278/131544/ZZ_Win.dat` 内 `pc\localisation\us\localisation\unites.dic`，用弹药 Name 令牌解析 |
| 骨架 | 游戏 `Data/WarGame/PC/130278/131544/ZZ_1.dat` 内 `pc\mesh\pack\gfxdescriptor\skeleton_all.spk`，按完整网格路径找记录 |
| 动画 | 游戏 `Data/WarGame/PC/48574/ZZ_1.dat` 内 `pc\animation\pack\gfxdescriptor_common.apk`，内层 EDAT 的 46 个 BAF 中有 43 个 Fusilier，另外三份不属于这条步兵动作链 |
| 程序 | 同版本 WarGame3.exe，32 位。下表地址是本版静态虚拟地址，镜像基址 0x400000，仅用于定位阅读，不能跨版本沿用 |

```text
SHA-256
基线 NDF_Win.dat         172e481d80b4e07c057b43b758191e389e5f79b34d0e566357f768a1e2be151b
everything.ndfbin 成员   6b829a65c485346a03117f9074b1772198acc3fc28195abe923513b8799dc2c8
skeleton_all.spk         d3158d18ab327e20c8ea3c212c63212ed647e13e48ba2ade86890b42e74a3392
gfxdescriptor_common.apk 7f2ff3ca7eb0c809e62d21062de833bc5e3c21aba3e8f5389e0002564c7e741f
WarGame3.exe             5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d
```

### 按对象复查

1. 枚举 `TUniteAuSolDescriptor`，仅保留 Modules 有 GroupeCombat 的对象。沿模块选择器取 Default，逐个读取 BehaviourDescriptor、GfxWeaponModels、WeaponManager、Damage。对比行为字段时先去掉人数和访问器引用，再单独展开访问器比较。
2. `TMultipleResourceAnimationMapHolder` 的首项为对象号与类号均为 0xffffffff 的空引用。按空值保留槽位，不能当作真实对象或直接丢掉整表。把 ResourceAnimations 逐项与 FastAccesKey 的 Key、Mask、Variant 和文件名匹配。另有 39 个 TDepictionAnimationTreeNode，未用于推导这条班组访问链。
3. 骨架容器头为 MESHPCPC v7。字节 52 处给出目录区信息，176 处起为骨架索引与数据区。逐路径取骨架记录，按节点数、名字长度、父索引和顺序表逐一比较。按 742 个入口的三个可见 LOD 检查，均可解析到 583 个唯一路径中的一个。
4. BAF 头按小端 `<IfHH4I` 读取版本、片长、采样数、节点数、轨道区与骨架区位置和长度。43 份步兵片段均为版本 15、41 节点，满足 `采样数 = 片长 × 30 + 1` 的浮点容差。各自附带的骨架末段与 553 的父索引、顺序和名称一致。取首轨平移键的第三分量对照高低，未对四元数插值或最终蒙皮逐帧重演。

### 按程序复查

| 位置 | 静态读到的依据 |
|---|---|
| 0xB9F044–0xB9F26D，0xC6CF77–0xC6D03E，0xCE4FF2 | 字段注册，确认人数、计时、射击比例、模型和单人标志的字段位置 |
| 0xC62690–0xC629B3，0xC629E0–0xC62C5D | 生成和重建成员，计算槽号、选择外观、保存末槽 |
| 0xC7325A–0xC734CA | 按组检查单人标志，从末槽向前分配，命中后跳到下一武器组 |
| 0xC708F0–0xC71577，0xCDF3B0，0xC2FBDF | 目标与成员分派、单人标志读取、NeedModelChange 字段注册 |
| 0xC6AAF0–0xC6B04D，0x1806610 | 单人或群射，读 N 和 0.6、截断、优先成员、无放回抽样与延迟 |
| 0xD032E0–0xD03520，0xD0D140，0xD0D770 | 成员初始化、随机初相、状态构造与 16 项跳转表 |
| 0xD4B130，0xD07F80，0xD08420，0xD088C0 | 普通、Cowering、Pinned、Suppressed 四种射击更新，比较成员姿态、时间与随机量 |
| 0xD4B6E0，0xD08DD0–0xD08F33，0xD42B10 | 常规与受压待机、移动条件、低姿态回切 |
| 0xBA2575 起，0xD0E930，0xD4DC20–0xD4DD75 | 动作键顺序、变体与上下层选择、特殊射击和受击事件 |
| 0xC6A9E0，0xC706F8，0xC72B19，0xC71BE0 | 受击表现、人数取整、停用和恢复成员后重新分派 |
| 0xD09B40，0xD0B150，0xD3D6B0，0xD3D840 | 成员失效、恢复以及两种死亡状态 |

## 9. 后续实战复核与建模注意

- 保留原版骨架、上下身遮罩、躯干算子、双外观和武器锚点。自制班先明确哪一组武器交给末槽，逐组核对动作和库存。避免把每种枪焊到所有人的默认手姿，或把全班做成一次播放的整体。此处仅记录经验，未实施换模。
- 对 18884、18883、18881、18890 分别观察满编、剩两人及剩一人。先固定镜头和距离，分开记录普通待机、移动、持续射击、受压、眩晕及恢复。用目标类型和武器开关分离步枪、机枪、防空和反坦克事件。同时核对班组库存变化、目标受击与成员动画，避免只凭特效判定开火。
- 重点观察最后一人的外观和武器切换、补员顺序、驻楼显隐、进出运输车与毁车幸存、尸体消退。已有玩家观察支持混合姿势及一人保留多类火力，本轮没有另开对局验证全部班型、并发射击或特殊状态。读取资源可以确认动作存在，不能替代逐帧运行结果。
