# 红龙 Mod 开发方法：单位、武器、名称与立绘

本文按本项目 **0.3.0** 的实际实现整理。所有命令从 `D:\codex\rd_mod` 执行。开发配方放在 `development/`，玩家运行所需文件放在 `release/`；修改配方后需要重新构建发布包，直接修改 SQLite 或 CSV 导出快照不会改变游戏。

## 1. 文件入口和资源位置

| 文件 | 作用 |
|---|---|
| [mod/unit_changes.csv](mod/unit_changes.csv) | 单位描述对象上的价格、年份、速度和单位名称 |
| [mod/combat_changes.json](mod/combat_changes.json) | 武器参数、对象克隆、模块/特效引用、武器名称和立绘配方 |
| [mod/artillery.json](mod/artillery.json) | 实装地面曲射武器的射程、瞄准、精度、库存、伤害和弹速，见[锚点与离线构建](docs/ARTILLERY.md) |
| [mod/assets](mod/assets/) | 原始图片及 [来源记录](mod/assets/CREDITS.md) |
| [baseline/131544/RedDragon_131544.sqlite](baseline/131544/RedDragon_131544.sqlite) | 原版单位、武器、挂载和模块查询基线 |
| [tools/audit/reader.py](tools/audit/reader.py) | NDF 对象读取、类型解码和字段字节区间定位 |
| [tools/controller/formats.py](tools/controller/formats.py) | EDAT、NDF、TRAD 字典读写 |
| [tools/controller/scenario.py](tools/controller/scenario.py) | 对象克隆、字段/引用修改、BC1 编码和嵌套立绘包修改 |
| [tools/controller/build_release.py](tools/controller/build_release.py) | 配方执行、回读校验、差分生成和控制器编译 |
| [tools/controller/Controller.cs](tools/controller/Controller.cs) | 原版备份、差分应用、一键切换、校验和事务记录 |

当前实际游戏目录：`D:\SteamLibrary\steamapps\common\Wargame Red Dragon`。

| 游戏相对路径 | 内部成员 | 当前用途 |
|---|---|---|
| `Data/WarGame/PC/131544/NDF_Win.dat` | `pc\ndf\patchable\gfx\everything.ndfbin` | 单位、弹药、武器挂载、模块和名称/贴图引用 |
| `Data/WarGame/PC/130278/131544/ZZ_Win.dat` | 各语言目录中的 `localisation\unites.dic` | 单位与武器显示文字 |
| `Data/WarGame/PC/116084/130278/ZZ_4.dat` | `pc\texture\pack\commoninterface.ppk` | 单位卡图片所在的嵌套资源包 |

资源会分布在不同补丁目录中。修改数据前先确认实际生效的资源包；不能只根据目录编号最大或图片文件名猜测位置。本项目当前适配 Steam Build `15652829` / NDF `131544`，对象编号均属于这一基线。

## 2. 定位单位和武器

本次使用的单位对象：

| 对象 ID | 原版单位 | 当前名称 |
|---|---|---|
| `20067` | ZTZ-85-III | ZTZ-100 |
| `20061` | PHL-81 | DF-17 |
| `19399` | M270 ATACMS | 保留原版，用作弹药和特效来源 |

查询起点是 `TUniteAuSolDescriptor`。`AliasName`、`ClassNameForDebug` 可辅助查找；实际界面名称通过本地化 token 获取。

武器通常沿以下引用关系定位：

1. 单位的 `Modules` 中找到 `WeaponManager`。
2. 遇到 `TModuleSelector` 时读取 `Default`，并检查 `Selection` 中的其他有效变体。
3. 从 `TWeaponManagerModuleDescriptor.TurretDescriptorList` 找到炮塔。
4. 从炮塔的 `MountedWeaponDescriptorList` 找到武器挂载。
5. 从 `TMountedWeaponDescriptor.Ammunition` 找到 `TAmmunition`。

具体实例：

| 用途 | 引用链中的关键对象 |
|---|---|
| ZTZ 主炮 | WeaponManager 选择器 `29443` → 默认模块 `42405` → 炮塔 `54394` → 挂载 `72208` / `72209` → AP `88703` / HE `88704` |
| ZTZ 原重机枪 | 炮塔 `54395` → 挂载 `72210` → 弹药 `81911` |
| PHL 原武器 | 选择器 `29409` → 模块 `42371` → 炮塔 `54367` → 挂载 `72152` → 弹药 `86802` |
| 美军 ATACMS | 挂载 `66093` → M39 弹药 `85333` |

移动、燃油、观瞄、防护也通过 `Modules` 查找。防护还需继续读取 `Damage → CommonDamageDescriptor → BlindageProperties → 各方向 ArmorDescriptor`。

## 3. 修改单位数值

`unit_changes.csv` 的列为：

```csv
unit_id,field,index,before,after
20067,ProductionPrice,0,140,220
20067,ProductionYear,,1995,2025
20067,VitesseCombat,,3120,2600
20067,NameInMenuToken,,cd344d46a2d6be07,ZTZ-100
```

- `unit_id` 是原版对象 ID。
- `field` 必须是该单位对象已存在的字段。
- 标量的 `index` 留空；一维数值列表使用从 `0` 开始的下标。
- `before` 填写**原版基线值**，不能填写上一版 Mod 的值。构建器按字段原始类型校验，原值不匹配就停止。
- `ProductionPrice[0]` 是本次修改使用的购买价格项；列表其他位置不会自动随它改变。

构建器通过 `DB.decode(..., spans)` 获取字段区间，按原来的整数或浮点类型写入，再解包回读比较。单位名称有专门处理流程，见第 6 节。

本项目当前要求 CSV 至少有一条规则。重复的“单位、字段、下标”组合会被拒绝。

## 4. 修改武器和模块数值

在 `combat_changes.json` 的 `objects` 中指定对象及字段，例如：

```json
{
  "unit_id": 20067,
  "object": 88703,
  "fields": {
    "TempsEntreDeuxTirs": {"before": 8.5, "after": 4.0},
    "TempsEntreDeuxFx": {"before": 8.5, "after": 4.0},
    "TempsEntreDeuxSalves": {"before": 8.5, "after": 4.0},
    "PorteeMaximale": {"before": 169000.0, "after": 195000.0}
  }
}
```

这里的 `unit_id` 用于变更日志归属，**不会自动限制该对象的影响范围**。真正的写入目标由 `object` 决定；如果它被其他单位共用，直接修改会影响所有引用者。

常用字段及本次换算：

| 目标 | 字段/对象 | 说明 |
|---|---|---|
| 射速 | 弹药 `TempsEntreDeuxTirs`、`TempsEntreDeuxSalves` | 同时考虑发射间隔、每轮数量和轮间隔 |
| 发射特效间隔 | `TempsEntreDeuxFx` | 随实际射击节奏检查，避免仅修改卡片或特效 |
| 瞄准时间 | `TempsDeVisee` | 本次使用秒值 |
| 地面/对舰射程 | `PorteeMaximale`、`PorteeMaximaleBateaux` | 本基线武器距离：显示米数 = 内部值 × `7/520`；2625 米对应 `195000` |
| 最小射程 | `PorteeMinimale` 及目标类别后缀 | 换装 ATACMS 后仍有原弹药的最小射程 |
| 穿甲等级 | `Arme` | 常规 KE 档位 `5…34` 对应 AP = `Arme - 4`；这是类型/等级编码，不能把它当通用伤害值 |
| HE 伤害 | `PhysicalDamages` | 需结合 `Arme` 所代表的弹头类型理解 |
| 爆炸/压制范围 | `RadiusSplashPhysicalDamages`、`RadiusSplashSuppressDamages` | 本次另将 `RayonPinned` 同比例调整 |
| 弹药初速参数 | `FX_vitesse_de_depart` | 本次用于 ATACMS 的 10 倍初速修改；不据字段名推断所有导弹制导/飞行阶段的速度 |
| 命中率/稳定器 | `HitRollRule` 引用的 `HitProbability`、`HitProbabilityWhileMoving` | 使用 `0…1` 比例；共享命中规则应独立克隆 |
| 发射/显示数量 | `NbTirParSalves`、`AffichageMunitionParSalve` | 两者含义不同，机枪常以少量游戏发射事件代表更多显示弹数 |
| 库存分组 | WeaponManager 的 `Salves`；挂载的 `SalvoStockIndex` | 新增武器时需要同时配置，不能只增加弹药对象 |
| 越野速度 | 移动模块 `Maxspeed`，以及单位 `VitesseCombat` | 当前履带车辆换算为内部速度 ÷ `52` km/h |
| 公路速度 | `SpeedBonusOnRoad` | 公路速度 = 基础速度 × `(1 + bonus)`；50 km/h 和 `0.6` 得到 80 km/h |
| 观瞄 | `OpticalStrength`、`PorteeVision` 等 | 强度和距离分别处理；提高强度不等于保证发现视距内所有目标 |
| 防护 | 各方向 `TArmorDescriptor.BaseBlindage` | 本次普通装甲等级使用显示值 = 内部值 − `4`；例如内部 `22` 显示为 `18` |
| 燃油 | `FuelCapacity`、`FuelMoveDuration` | 分别影响补给容量和移动续航；本项目未将原始字段直接等同于实车油箱/航程 |

射速计算可先用一轮周期检查：`周期 = (N - 1) × 发射间隔 + 轮间隔`。游戏发射事件数/分钟约为 `60 × N / 周期`；界面显示数则需结合 `AffichageMunitionParSalve`。本次主炮两种弹药均设为 4 秒间隔和 4 秒轮间隔，因此得到 15 发/分钟。

AP 和 HE 是两个弹药对象，修改主炮射程、射速、名称、口径和火控时必须检查两者。修改 `Puissance` 不能替代穿甲、HE 和命中规则的正确设置。

## 5. 隔离共用对象、换装弹药及新增武器

修改前检查引用者。基线 PHL-81 弹药 `86802` 被多个挂载共用；美军 ATACMS 弹药 `85333` 也必须保留原值。本次做法是克隆 ATACMS，再让 PHL-81 使用克隆对象。

在 `clones` 中声明独立对象：

```json
{"source": 85333, "key": "rd_mod/phl81/atacms/v1", "unit_id": 20061}
```

随后通过配方别名修改克隆对象，并重定向挂载：

```json
{
  "unit_id": 20061,
  "object": 72152,
  "fields": {
    "Ammunition": {
      "before": {"ref": 86802},
      "after": {"ref": "rd_mod/phl81/atacms/v1"}
    }
  }
}
```

构建器会在 `OBJE` 末尾追加对象。存在 `DescriptorId` 的对象会获得由 `key` 生成的独立 16 字节标识；没有该字段的模块保留原类结构。同步更新 `CHNK` 对象数量，并在源对象属于 `TOPO` 列表时追加对应条目。`TOPO` 在本实现中是对象编号列表，不能当成对象字节偏移表。

`key` 必须唯一。新增对象 ID 取决于基线对象数量和克隆顺序，后续配方应引用别名。本版 ATACMS 克隆恰好是 `126019`，不能把该数字当成其他版本的固定编号。

移动和观瞄的原模块也被其他单位共用，所以本次分别克隆“模块本体 + TModuleSelector”，修改克隆选择器的 `Default`，再把 ZTZ-100 的 `Modules` 引用改为克隆选择器，从而保留选择器原有的条件结构。

配方中的 `action_refs` 用于在指定字段内替换**唯一一次**本地引用。名称沿用最初的特效修改用途，目前也用于 `Modules`：

```json
{
  "unit_id": 20067,
  "object": 20067,
  "field": "Modules",
  "before": 21108,
  "after": "rd_mod/ztz100/movement-selector/v1"
}
```

ATACMS 换装还做了两项处理：炮塔 `54367.NbFX` 从 20 改为 1；外观模板 `54366.Actions` 中首个发射事件引用从 `60106` 改为原 ATACMS 的 `66092`。只换伤害数据而继续使用旧火箭特效，无法完整表现这次导弹换装。

新增同轴机枪时，本次克隆了原版 7.62 毫米弹药、命中规则和挂载，把挂载加入主炮塔 `MountedWeaponDescriptorList`，设置独立库存下标 `2`，并配置 `Salves[2]`。原模型没有新增炮口，特效标签复用已有机枪标签；这些修改不会生成新的三维模型。

### 用武器模拟新能力：烟幕发射器（0.4.0）

游戏没有脚本或技能实体，"放烟"本身就是弹药属性：`TAmmunition.SmokeDescriptor` 指向一个 `Smoke_Fumi*` 单位，该单位的 `SmokeModule` 决定半径与存活时间，`FxModule` 决定粒子。

给坦克加烟幕的完整套路（以 ZTZ-100 为例）：

1. 克隆一件**直射型**烟幕弹药（`S-5 Smoke` = 113096），压缩射程（0–1300 内部值 ≈ 17.5 米）、每轮 1 发、关闭 `TirReflexe`、把 `FireTriggeringProbability` 归零，`SmokeDescriptor` 换到小云（94363 = 52.5 米）。
2. 克隆一个挂载，`Ammunition` 指向新弹药，`SalvoStockIndex` 用一个**未被占用的库存组**（本次 3）。
3. 把挂载追加进炮塔的 `MountedWeaponDescriptorList`，并给 `Salves` 对应组写入该车的发射器数量（1–8）。
4. 给弹药 `Name` 一个新 token，在 `localisation` 里给出显示名。

引擎容忍度依据：游戏内已有 `PorteeMaximale = 130`（显示 1.75 米）的弹药变体，说明近零射程合法；也已存在不带 `TirIndirect` 的直射烟幕弹。3 种 `Smoke_Fumi` 实体半径分别为 52.5、70、87.5、105、122.5、175 米，存活均为 70 秒。
配方与游戏内待确认项见 [0.4.0 记录](logs/2026-12-05/smoke-trial-0.4.0/NOTES.md)。

0.4.1 曾从发布包中移除这件挂载：用户实测发现该配置下 attack 命令后的自动停车—瞄准—开火失效；0.4.2 已按原样恢复，用于定位具体字段。与"迫击炮 + 机枪"类原版单位的字段级对比见 [0.4.2 记录](logs/2026-12-06/ztz100-smoke-restore/NOTES.md)，移除过程见 [0.4.1 记录](logs/2026-12-06/ztz100-smoke-removal/NOTES.md)。


## 6. 修改单位和武器名称

### 单位名称

在 CSV 中使用 `NameInMenuToken`，`after` 直接填写显示名称：

```csv
20061,NameInMenuToken,,93d408895afb1e00,DF-17
20067,NameInMenuToken,,cd344d46a2d6be07,ZTZ-100
```

构建器从 `SHA-256("rd_mod/unit/<单位ID>")` 的前 8 字节生成稳定 token，按小端整数保留低 60 位，然后同步替换：

1. 单位的 `NameInMenuToken`：菜单/单位卡名称。
2. `TypeUnit` 默认及其他有效变体中的 `NameInMenuToken`：战场名称。
3. `CompanyUnit → CompanyDescriptor → Label` 的 `CompanyName`：地图/编组标签。

对共用 TypeUnit 或 Company 标签，构建器会拒绝直接修改，要求先处理共享关系。本项目早期 FOB 就遇到过共享标签，不能只改一处或忽略报错。

`AliasName`、调试名、资源路径保留旧名称，不影响这套显示名称替换。CSV 的 `after` 也支持 `{name}` 模板，表示在各语言原名称基础上加工，例如 `{name} [RD]`。

### 武器名称

为武器生成独立 8 字节 token，在 `objects` 中把弹药 `Name` 改为该 token，在 `localisation` 中添加显示文字。本版主炮示例：

```json
{
  "unit_id": 20067,
  "token": "c171c26f62348801",
  "text": "105 mm HP"
}
```

`localisation` 项可带 `translations`，例如 `{"tc":"105毫米高壓炮","us":"105 mm HP"}`；未列出的语言使用 `text`。当前单位名称使用统一的 CSV 文本，武器名称才有这项逐语言覆盖接口。

修改口径时，还需要检查弹药 `Caliber` 和 `InterfaceWeaponTexture`。本次 AP/HE 的 `Caliber` 改为已有 105 毫米 token `b26c040200000000`，并换用原版 105 毫米武器图标，避免只改名称后仍显示 125 毫米。

### 字典格式

显示文字实际写入 `ZZ_Win.dat` 的 `unites.dic`。它使用 `TRAD` 格式，以 8 字节 token 索引 UTF-16LE 文本。写入器保留旧文本池，追加新条目，调整偏移，并按 token 的小端整数排序。

构建器处理安装中的全部匹配字典，当前共 12 份，包括 `dev`、`us` 和繁体中文 `tc`。缺少的新字符会补入字典字符清单 token `0000000000000080`；这不等于增加字体字形，字体本身仍需支持相应文字。已有 token 冲突会阻止追加。

## 7. 替换单位立绘

当前“立绘”指单位卡二维图片。单位的 `TextureForInterface` 指向 `TUIResourceTexture`，其 `FileName` 可用于定位贴图路径：

| 单位 | 纹理描述对象 | 原路径末尾 |
|---|---|---|
| PHL-81 / DF-17 | `29410` | `UnitsIcons/PACT/Type_81_CHI.png` |
| ZTZ-85-III / ZTZ-100 | `29446` | `UnitsIcons/PACT/Type_85_III_CHI.png` |

这两个 PNG 路径是资源引用。实际打包文件为 `commoninterface.ppk` 内的 TGV：

```text
pc\texture\assets\2d\interface\common\unitsicons\pact\type_81_chi.tgv
pc\texture\assets\2d\interface\common\unitsicons\pact\type_85_iii_chi.tgv
```

`commoninterface.ppk` 自身也是 EDAT，因此需要修改两层包：先读取外层 `ZZ_4.dat`，取出 PPK；再读取 PPK，替换两张 TGV；重建 PPK 后将其放回外层资源包。本次保留原资源路径和 `TextureForInterface` 引用，通过替换原位置的内容让单位显示新图。

配方位于 `portraits`，每组包含 `archive`、原版 `original_sha256`、内层 `member` 和 `items`。每个 item 包含 `unit_id`、`image`、`texture`，例如：

```json
{
  "unit_id": 20067,
  "image": "ztz100.jpg",
  "texture": "pc\\texture\\assets\\2d\\interface\\common\\unitsicons\\pact\\type_85_iii_chi.tgv"
}
```

`image` 相对于 `development/mod/assets/`。更换图片时使用实际下载的图像文件，并更新 `CREDITS.md` 中的来源、作者和处理记录。

本次转换流程：

1. Pillow 读取原图并转换为 RGB。
2. `ImageOps.fit` 使用 Lanczos 裁切缩放，中心参数为 `(0.5, 0.56)`，保留原卡片 **164×84** 尺寸。
3. 自行编码 BC1/DXT1：每个 4×4 块使用 RGB565 端点和 2 位颜色索引；本编码器输出不透明纹理。
4. 保留 TGV v2、单层 mip 和 DXT1 标识，更新图片来源 MD5、数据偏移和长度。
5. 将 BC1 数据以 `ZIPO + 解压长度 + zlib 数据` 封装，并补齐 4 字节边界。
6. 生成处理前/BC1 解码后的卡片预览，回读内外层资源包，核对其他成员内容。

当前 Pillow 版本的 DDS 保存接口没有提供所需的 DXT1 输出，因此项目使用自带 `encode_bc1()`，Pillow 用于图片处理和生成纹理的解码核对。此路径尚未支持透明卡片、多层 mip、其他 TGV 像素格式或任意新增贴图文件。

## 8. 二进制写入中已确认的细节

- NDF 的 `OBJE` 保存对象数据，`CLAS`/`PROP`/`STRG` 分别提供类、字段和字符串表。新建对象或列表变长后，要重建节偏移、TOC 和文件长度，再压缩；不能继续使用变更前的绝对偏移。
- 本基线 NDF 压缩写入保留 40 字节头，使用 zlib 和 `Z_SYNC_FLUSH`；读取时检查解压后的长度。
- 类型 `9` 的本地引用包含对象编号与类编号，二者需一起写入。导入引用使用另一种标记，当前配方写入器不将其当成本地引用处理。
- 类型 `26` 是 16 字节标识，类型 `29` 是 8 字节本地化 token。纹理 `FileName` 使用的类型 `28` 是 **4 字节 STRG 索引**，不能按 8 字节 token 读取。
- EDAT 重建会更新每个成员的偏移、长度和 MD5，按包头给出的边界对齐，并更新索引 MD5 与数据区长度。成员内容未改时仍需允许其位置随包重建而变化。
- 当前 EDAT 写入器支持替换已有成员，尚不支持增加或删除目录项。

当前 JSON 字段写入器支持已有布尔/数值、标识/token、本地引用、STRG 中已有的普通字符串及本次用到的同类型列表。读取器能读取的类型多于写入器能改写的类型，不能把它视为通用 NDF 编辑器。

一个对象的字段按原字节位置从后往前改写，以支持列表长度变化。`action_refs` 随后仍使用本阶段输入对象的字段区间；同一对象若先发生会移动目标字段位置的变长修改，再通过 `action_refs` 修改该字段，需要扩展代码重新计算区间。当前两车配方没有这种组合。

## 9. 构建与发布

环境为 Windows x64、Python 3.11、Pillow，使用系统 MSDelta 和 `.NET Framework` 的 C# 编译器。执行前关闭正在运行的发布目录控制器，避免 EXE 被占用；编辑和构建过程无需启动游戏。

本机已有原版资源镜像 `development/build/source-game/`，可在实际游戏保持 Mod 状态时构建：

```powershell
$previousGameDir = $env:WGRD_GAME_DIR
try {
    $env:WGRD_GAME_DIR = 'D:\codex\rd_mod\development\build\source-game'
    python development/tools/controller/build_release.py
    if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
} finally {
    $env:WGRD_GAME_DIR = $previousGameDir
}
```

该镜像包含按游戏相对路径排列的三份原版资源，并不是另一套完整游戏。构建器不会向它注入 Mod。镜像不存在时，应从已核对哈希的原版/控制器备份准备；不能把当前 Mod 文件复制进去充当原版。

也可从原版状态的真实游戏目录构建，默认路径由 `tools/audit/paths.py` 定义。`reader.py` 在导入时校验 NDF 原版哈希，因此直接指向已启用 Mod 的真实目录会停止。

构建顺序是：原版资源 → CSV 单位修改 → JSON 对象/引用修改 → 名称字典和图片修改 → 资源回读 → 差分、清单和控制器 → `release/`。

| 发布文件 | 内容 |
|---|---|
| `RDController.exe` | Windows 控制器，玩家无需 Python |
| `NDF_Win.delta` | 单位、武器和模块修改差分 |
| `ZZ_Win.delta` | 名称和武器文字差分 |
| `ZZ_4.delta` | 两张立绘差分 |
| `manifest.xml` | 版本、游戏相对路径、原版/Mod/差分 SHA-256、修改表哈希 |
| `changes.csv` | 对象和字段、原值、新值、语言、图片哈希等变更记录 |
| `CREDITS.md` | 图片来源 |

版本号取自 `combat_changes.json.version`。构建会覆盖同名发布文件，当前不会自动清理废弃差分，也不会在失败时事务化回滚整个发布目录。因此更新前应保留旧发布包，成功后再交付完整 `release/`。当前构建中间文件按归档文件名命名；以后同时处理不同目录下的同名归档时，需要先扩展命名规则。

小资源使用 MSDelta；较大的资源使用自定义 `RDSPLT1` 差分，避开当前 MSDelta 路径遇到的大文件限制。其结构为 8 字节 magic、目标长度、记录数，再依次存储偏移、长度和修改块。当前比较块大小为 4096 字节；恢复时先复制原版，再写入这些块，最后核对完整文件 SHA-256。

## 10. 注入、回退和验证边界

控制器恢复修复：GUI 每次点击切换都会重新读取发布清单，不再复用打开窗口时的清单实例；若读取后清单再次变化，会在写入前停止。校验错误会显示文件路径和预期/实际 SHA-256。检查及回归结果见 [控制器恢复记录](logs/2026-12-05/controller-restore-repair/NOTES.md)。

在游戏关闭时，通过控制器点击“启用 Mod”或“恢复原版”。控制器根据发布清单校验原版、补丁、生成文件，保存备份后进行替换；写入失败可回滚，遇到未知文件版本会停止。

当前版本更新方式是：保留旧控制器和旧清单，用旧包恢复原版，再用新包启用 Mod。新包不会把任意旧版 Mod 文件自动当成原版继续覆盖。0.2.0 → 0.3.0 就使用了一次旧包恢复和一次新包启用。

真实运行备份位于 `%LOCALAPPDATA%\RDModController\installs\<安装标识>\`：

- `objects/<SHA-256>`：原版和 Mod 文件副本。
- `releases/<清单哈希>/`：当次发布清单和字段变更表。
- `history.xmls`：包含时间、事务、版本清单、游戏路径及替换前后哈希的累计记录。

日常小改动以构建回读、非目标资源内容比较及注入后文件哈希为基础，按用户要求减少反复启动与恢复。名称类修改检查菜单、战场和地图标签三个引用层；换弹药检查挂载、库存、发射点轮换和特效。

`tools/controller/verify_release.py` 保留早期完整回归用途，其中有反复切换及旧样例专用断言，尚未适配当前全部配方，不能把它的旧结果当作新版本游戏内验证。助手在 0.2.0、0.3.0 的构建与注入过程中没有启动游戏，运行效果由用户检查。

当前技术记录：

- [0.2.0 弹药和立绘记录](logs/2026-12-05/two-unit-trial-0.2.0/NOTES.md)
- [0.3.0 名称、现代化数值及资料依据](logs/2026-12-05/modern-spec-0.3.0/NOTES.md)
- [0.4.0 坦克烟幕发射器](logs/2026-12-05/smoke-trial-0.4.0/NOTES.md)
- [内部数据模型测绘](docs/DATA_MODEL.md)
- [0.3.0 文件回读结果](logs/2026-12-05/modern-spec-0.3.0/content-readback.json)
- [0.3.0 实际注入文件与备份哈希](logs/2026-12-05/modern-spec-0.3.0/injection.json)
