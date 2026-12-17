# 弹药多标签

## 0.37.10 机枪与机炮分类

查询武器种类使用 `GUN_LMG`、`GUN_MMG`、`GUN_HMG`、`GUN_AUTOCANNON`。
伤害标签仍由原生 `Arme` 决定。例如 KPVT 的 KE 弹同时有 `GUN_HMG` 和 `KE`。
这四个分类用于运行时和数据查询，军械库保留双联、四联、转管、舰载机炮和 CIWS 的细分类名。

- 仅处理原生机枪、转管武器、机炮和 CIWS。狙击步枪、主炮、舰炮、榴弹发射器等沿用原有分类。
- 口径达到 20 mm 时统一归机炮。小于 20 mm 且使用 HMG、KE 或 HEAT 伤害时归重机枪。
  同炮塔、同弹仓、同口径的其他弹种也归重机枪。其他轻、中机枪保持原类，未穿甲的小口径转管机枪归中机枪。
- 用原生口径键判断，含雷达变体。新增口径须在 `gun_classes.py` 登记，避免按武器译名猜测。
- 三种机枪仍仅能拦截 FPV。没有原生 DEF 射程时，机枪按最大对空射程的 50% 计算，
  机炮按 100% 计算。雷达机炮、625E 的额外权限仍由各自规则决定。

可使用 `python development/tools/audit/query_ammo_tags.py --all GUN_HMG KE` 查询带动能弹的重机枪。

### 2026-12-17 离线验证

38 项 Python 测试通过，编译后的索引覆盖 4951 条弹药和 397 个目标配置。
其中轻机枪 25 条、中机枪 34 条、重机枪 25 条、机炮 874 条。相对 0.37.9，
17 条原生 MMG 改为 HMG，另有 Yak-B 拦截射程从 1225 米变为 612.5 米。
核对安装文件后，普通版与登陆版 ZTZ-100 的 GPMG 均为 MMG，QJC-89 均为 HMG。
尚未进行军械库或实战观察。

## 0.37.9 武器面板

按武器栏内的弹药 GUID 合并属性。原生标签之后依次追加数据链 `[LINK]` 和末端制导 `[TGS]`，
同栏多个挂载共享的属性只显示一次。标签、标题和说明由原生控件绘制，新增提示暂用英文。
名称词条保留原先的键，去掉显示文本中的属性后缀。

Su-27PU 的 Full Salvo 选点挂载与 R-77 共用库存。仅在面板计算标签和统计时按 GUID
排除选点挂载，随后恢复原始列表。实弹、选点与真正的烟雾弹均保留原有逻辑。
单独移除选点挂载后，军械库的 7700 米仍是橙色。原生对固定翼射程条按同类武器的尺度评分，
米数另行格式化。仅对 R-77 实弹的对固定翼射程行，在射程达到 7700 米时按满格绘制，
米数继续由游戏读取当前挂载，包括预警机加成。

### 2026-12-17 验证

- 离线回读 12 份语言字典。编译测试遍历 4951 条弹药记录，检查射程评分的作用范围、
  同栏去重、双标签顺序和对应提示。Full Salvo 策略与发射状态测试通过。
- 全屏英文军械库中，Su-27PU 的 R-77 显示 6 枚、蓝色 7700 米和
  `[AoE] [F&F] [DEF]`。Yak-141 的同型弹显示 2 枚和蓝色 7700 米。
  PLZ-83 仍有 `[SMK]`。625E 的两栏各有一个 `[LINK]`。
  GJ-11 的 CM-502KG 和 LGB 均显示两个独立扩展标签，分别核对了 TGS 和 LINK 的悬停说明。
- 用户已反馈此前的 Full Salvo 实战通过。本次面板改动未另开遭遇战。

## 0.31.3 的拦截限制

`FPV_ONLY` 限制机枪和步枪的拦截对象。对普通单位和 FPV 沿用游戏原有判定，
对其他弹药和巡飞弹禁止选中，并在伤害回调中检查已排队的射击。没有增加对空射程。

按 `TypeArme` 分类，覆盖突击步枪、战斗步枪、狙击步枪、冲锋枪、班用自动武器、
轻机枪、通用机枪和重机枪。转管类别再根据 `Caliber` 区分机枪和机炮。
本版编译测试遍历 469 条受限记录和 392 个目标配置，另测普通单位。实战仍待验证。

## 早期版本

0.24.0 在原有主分类上增加可组合的静态属性。开发者可以查询游戏数据和扩展配方。玩家兵牌、按钮、伤害和选敌规则保持原样。

## 只读查询

在仓库根目录运行。默认读取最新的本机构建报告。要检查实际部署，可追加 `--file "游戏目录\mods\ztz85iia_model_probe\weapon_targets.json"` 并替换游戏目录。

```powershell
python development/tools/audit/query_ammo_tags.py --list
python development/tools/audit/query_ammo_tags.py --all DATALINK HE --exclude INVENTORY
python development/tools/audit/query_ammo_tags.py --kind GUIDED_BOMB --any OWN_VISION AUTO_ACQUIRE
python development/tools/audit/query_ammo_tags.py --targets --all FPV PLAYER_CONTROL
python development/tools/audit/query_ammo_tags.py --id 133437
```

`--all` 要求全部命中，`--any` 要求至少命中一个，`--exclude` 排除任意命中项。默认显示前 20 条，`--limit 0` 只显示匹配总数。数字 ID 只用于本版回读，跨版本关联使用 GUID。

## 两层数据

- `ammo_tags.ammo` 每个 TAmmunition 一条，包括未划入 11 类的 OTHER、库存、特效和复制变体。每条都有唯一的伤害族标签。未写明 Arme 的记录保留 UNSPECIFIED。0.24.0 中有 459 条，不能据此推定为无伤害。
- `ammo_tags.targets` 按实体描述符登记，包括两种 FPV。多个弹药共用实体时，只保留共同标签。不同伤害分支以 VARIABLE_PAYLOAD 表示。查询具体载荷应读对应弹药，不能由共享实体反推。
- TARGETABLE 代表已有可选目标实体。具体组合仍由现有权限和游戏资格判定。PROTECTED 标记专用 APS 弹体，普通供体保持原分类。库存和特效记录与真实游戏载荷分开。
- 标签描述能力。命中、已拦截、当前使用哪个伤害分支等状态随对局变化，不能写成静态属性。TOP_ATTACK 表示支持该机制，TOP_VARIANT 单独标记专用结算变体。

| 示例 | 标签组合节选 |
| --- | --- |
| LINK | HE、BOMB、DATALINK、OWN_VISION、AUTO_ACQUIRE |
| 照明指令与效果 | ILLUMINATION、EFFECT_ONLY、NO_DIRECT_DAMAGE，排除模板残留的 HEAT 和烟幕 |
| FPV 库存 | INVENTORY、NO_DIRECT_DAMAGE |
| 两种可控 FPV | FPV、PLAYER_CONTROL、VARIABLE_PAYLOAD |
| 巡飞弹 | 实体共用 LOITERING、OWN_VISION 和 VARIABLE_PAYLOAD，两个弹药分支分别为 HE 与 HEAT |

## 添加属性

1. 在[配方](../mod/weapon_targets.json)的 `ammo_tags.groups` 内添加大写名称和未占用的位编号。现有 0 至 36 已用，37 至 63 可用。保留既有编号。超出 64 位需要升级 schema 和读写器。
2. 仅对特定游戏记录追加属性时，在 `bindings` 中按 DescriptorId 的 32 位小写十六进制 GUID 添加对应名称和标签。已有同 GUID 的绑定直接扩展 tags 数组。复制变体若有独立 GUID，应分别确认是否继承。未知绑定、重复位和重复 GUID 均会中断构建。
3. 需要从游戏字段自动派生时，在[生成器](../tools/runtime/weapon_targets/ammo_tags.py)添加规则和测试。已有行为标签由[运行时](../tools/runtime/weapon_targets/native.h)消费，新增描述标签本身不会自动改变玩法。
4. 使用[统一构建](../tools/runtime/weapon_targets/build.cmd)和[部署事务](../tools/runtime/weapon_targets/deploy.py)。构建前按原流程退出游戏并恢复上层。构建会对照打包数据重新生成目录，运行 C++ 查询测试，再编译并封存。不要直接编辑游戏目录的 JSON，运行时查询使用编入 DLL 的同源索引，手改还会破坏控制器校验。
5. 运行时按 GUID 查找，`tags::has` 检查单个标签，`tags::matches` 组合必需与排除条件。使用[测试](../tools/runtime/weapon_targets/test_tag_index.cpp)核对实际编译表。若只扩展元数据，比较新旧 NDF、字典和原权限表，确认没有玩法漂移。
