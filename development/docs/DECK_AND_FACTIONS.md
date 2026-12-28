# 组卡规则与国家／联盟调查

本机实测：2026-12-09，131544、DirectX 11。游戏 EXE SHA256 为
`5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d`。
游戏资源、生成归档、个人卡组与检查点不入库。

航空指挥的 `air / naval / special` 分组、9+9 实机验证与实验插件部署见 [AIR_COMMAND.md](AIR_COMMAND.md)。

## 0.51.2 防空激活点与组卡界面

所有国家、联盟和阵营的 AntiAir 栏第 2、3 格基础费用各降 1 点，前五格依次为
1、1、1、2、3 点。第 6 至 12 格仍各为 1 点。支援栏费用、总激活点、专精修正和
单位价格保持原值。专精仍按游戏原有的费用下限结算。主包与战役包均使用同一张规则表。

[界面插件](../tools/runtime/special_category/runtime.cpp) 同时改动组卡总览和选卡行。
两处都要把建行参数从 9 调到 12，并让独立的刷新循环处理 12 条记录，每条占 16 字节。
只扩建行参数时，末三格有位置却没有卡牌和费用。列间距由 156 调到 133 个逻辑像素，
保持卡牌尺寸，右下角给退出按钮留出空间。战斗中的航空分页容量不变。

在 2560×1440 下离线实测中国无专精卡组，11 栏均能横排显示 12 格。
防空 4 张共 5 点，侦察 10 张共 15 点，两张相同的武装侦察班都可见。全卡组 100/100 点。
海军第 10 至 12 格逐张加卡，切栏、返回总览、保存后重新打开均保留 12 张，满栏后加卡按钮置灰。
未覆盖其他画面比例和联机对局。

测试时先备份档案，复制卡组后先给副本一个唯一名称。两副同名同点数卡组在列表中的先后顺序
无法区分原件和副本。本次回读发现试加的三张卡写到了原记录，已恢复测试前的完整档案并逐字节核对。

## 0.51.1 无专精每栏 12 格

无专精卡组的 11 栏统一扩到 12 格。每栏前 9 格费用与 0.51.0 相同，第 10 至 12 格沿用
本栏第 9 格费用，海军每格 0 点，其他栏每格 1 点。总激活点和单卡限额不变。
七种专精分别将有符号格数修正减 3，保留分栏后的 77 项专精实际格数。
战斗中的航空分页容量独立，仍为每页 9 架。

构建时 [airborne.py](../tools/runtime/special_category/airborne.py) 在增加空降栏的同时扩展费用表，
随后 [deck_tabs.py](../tools/runtime/weapon_targets/deck_tabs.py) 让防空继承支援规则。
与 0.51.0 的单位表相比，仅规则管理器和 7 个专精修正对象不同。
这里不改写玩家档案。卡组总点数需另行检查，满足栏位数量不保证激活点足够。

运行 `python -B development/tools/audit/deck_capacity.py --verify` 可核对主包现有宽度。
可在命令末尾加战役层的 `NDF_Win.dat` 路径。省略 `--verify` 则在内存模拟指定宽度，
例如 `--width 9`。离线检查涵盖 132 项费用、专精格数与卡组代码边界。
界面是否完整显示第 10 至 12 格以及点击、保存、重开需要单独实测。

## 0.51.0 防空分栏与档案切换

统一版在支援之后显示 **AntiAir**。组卡、军械库与购买面板沿用 11 栏。
防空使用 Factory 14、购买类别 11、支援的地面出场队列。空降仍为 Factory 15。
无专精每栏 9 格。逐项复制支援的费用、格数、可用数量和经验修正，包括各专精里没有指定修正的情况。
各栏单独计费和占格。支援栏中可见武器对固定翼有射程的单位全部归防空，其他栏的兼用武器保留原分类。
原版有三条升级关系跨栏，构建将对应防空兵牌作为独立行首。同栏升级、载具购买关系、导出路径及卡组编号保持原值。

| 去向 | 原特种栏单位 |
| --- | --- |
| 侦察 | 打击飞手、无人机 |
| 支援 | 消防飞机、电子战飞机、预警机 |
| 车辆 | 锐爪、电子战车 |
| 步兵 | 工兵 |

[`deck_tabs.py`](../tools/runtime/weapon_targets/deck_tabs.py) 在历史配方完成后统一分栏，
验证除指定字段外的对象及所有导入、导出身份。老实验脚本中的 SPECIAL 代表分流前的中间数据。
本轮离线回读确认 155 个原版和 18 个新增可用防空单位，一张旧测试卡继续隐藏。
旧卡组按单位编号重新归栏，个别卡组可能超过栏位或激活点限制。控制器不自动删卡。

### Steam 档案

从本版起用 `release/RDController.exe` 进行启用和恢复。控制器按已登记的 Steam 游戏库和当前账号查找
`userdata/<账号>/251060/remote/PROFILE.wargameprofile`，退出游戏后再切换。
首次迁移时若没有独立原版档案，控制器完整备份现有文件供 Mod 使用，恢复原版时留空，由游戏下次启动生成新档案。两边各自保存卡组及同文件中的设置。
原版可能无法读取 Mod 专用单位。不要用旧控制器、手动替换文件或 Steam 校验来代替切换。

档案存于游戏安装目录的 `RDMod-Profiles/<账号>/`。迁移或卸载前保留整个目录。
`profiles.xml` 指向原版和 Mod 各自的快照，`objects` 按内容摘要保留切换时的历史副本。
控制器先备份并验证，记录切换目标，完成游戏文件切换后再原子替换档案。旧控制器的两份指针若完全相同，视为尚无独立原版快照。全零摘要表示待游戏生成的空档位。切换前另将战役存档和录像按内容归档至同账号 history 目录，不改写原文件。
切换中断后重新执行目标操作。遇到无法判定的新档案、校验错误或云同步冲突时，
保留现场和备份，核对两份指针及实际文件后再恢复。控制器不修改 Steam 云同步配置。
多账号环境应在同一账号下完成切换和游戏。非 Steam 路径不执行档案分流。

本机离线执行控制器 Mod → 原版 → Mod，分别读到原版无运行扩展和 0.51.0-chi。
初始两份快照相同，原 PROFILE 内容和修改时间保持不变。两边分别修改后往返、写入中断、
外部替换和损坏快照使用 [独立测试文件](../tools/controller/tests/ProfileRegression.cs) 验证。
主包和战役包均已回读，尚未进入游戏验证组卡、购买或 Steam 云端同步。

## 0.47 无专精卡组

国家、联盟和阵营混编在未选专精时使用同一张基础栏位表。正式构建在
[`special_category/airborne.py`](../tools/runtime/special_category/airborne.py)
扩展空降栏后，将含 SPECIAL、空降在内的 11 栏各开放到 9 格。每行原有 9 项费用，
原样保留。卡槽表示可放卡的位置，仍受总激活点、可选单位、年代和单卡上限约束。

七种专精通过 `ModifiersForUnitType` 引用独立修正表。对每种专精逐栏计算
`原基础格数 + 原专精修正 − 9`，缺省修正按 0 处理。只依赖基础表的海军专精
也要补齐这 11 个有符号修正。空降栏采用 SPECIAL 原先的修正。构建校验分别比较
11 个通用格数、77 个专精有效格数、各档费用和其余字段。实际组卡界面另行复核。

### 12 格的离线检查

`python -B development/tools/audit/deck_capacity.py` 默认读取当前构建的主包，
也可传入战役层的 `NDF_Win.dat`。工具只在内存中把各栏扩至 12 格，
新增三格沿用第九格的基础费用，海军 0 点，其他栏 1 点。重新读入后核对
132 项费用、七种专精的 77 项有效格数和其余对象。另用同栏 12 个不同单位编号
构造独立卡牌记录，验证本地解码器的记录边界。未读取或写入个人卡组。

组卡上限和军械库的同系单位排列分开处理。0.47 的可见目录里，同国家、同栏的
`UpgradeRequire` 关系最长为 7 张，歼-10C 与歼-16 各一组。单个步兵班的
`TransportListAvailableForSpawn` 最多 5 项。这些统计不能推导出可点击的列数。
`components.ndfbin` 给出军械库参考尺寸和页边距，未找到直接设置列数的属性。
确认横向扩容还需检查实机末三格、右侧详情面板、移除再添加、保存重开和导入。
战斗内航空指挥分页使用独立的九机上限。

## Advanced Orders 与装甲卡组

扩展的三格移到上排，原生命令保留在下排。AMX-10P 实测下排依次是
Fast Move、Unload、Reverse；上排显示 smoke self。点击 Unload 后，
MILAN F2 步兵独立下车。普通 K111 指挥车也检查了上下排位置。

专精的原生卡组编码仅三位，七种已有专精加通用类型占满。因此按用户允许的
后备方案修改 Armored，不追加第八种专精。九类均九格，每张单位卡固定一组卡点；
混编装甲卡组至少 81 点。国家和年代原有点数加成继续叠加，装甲的坦克经验加成、
可选单位限制、同单位卡数上限及战内购买价格保留。

`deck_rules.py` 修改 `TShowRoomDeckRuleManager.ModifiersForUnitType` 对应的
`TDeckRulesModifier`。陆地价格结算在 EXE `BEABD0..BEABEA` 最低夹到 1；
海军最低夹到 0，因此陆地统一折扣、海军 +1。不是仅把画面上的 Cost 文本改成 1。
`combat_changes.json` 和 FPV 数据构建器均应用同一规则。

实机新建蓝方混编 Armored 卡组，名称 `New deck`，LOG、INF、SUP、TNK、REC、
VHC、HEL、AIR、NAV 各六张，共 54/81 点；保存、退出编辑器、重开后九栏仍全部六张。
随后选这副卡组进入 Mud Fight 遭遇战，部署 AMX-10P 并开始战斗、完成下车。
未将“九栏各九张的 81 卡实战测试”写为完成；九格和成本的全矩阵由数据回读检查，
本轮实机按用户要求验证每栏至少六张。

若找不到保存的卡组，先检查 Deck List 的 Filters：Thematic Decks 或 Coalition
Decks 关闭时，相应卡组会隐藏。本轮两次都确认属于过滤状态，而非保存失败。

装甲独立安装检查点：`20261209T155745265669Z`；安装后 NDF SHA256 为
`ff0a97d45b69662b35ec4d244d95369c6e616983778bad2681ad4b53b347887c`。

## 南非—荷兰联盟：追加成功

`country_probe.py build` 默认只追加内部标识 `SAHOL`，成员 `SA`、`HOL`。
保留所有已有国家、联盟和序列化顺序，不占用或改名现有联盟。需要同步：

- `TDeckAttributes.MapFactionToCoalition`、`MapCoalitionToCountry`；
- `TShowRoomDeckRuleManager.ModifiersForCoalition` 和 `ValidCombinations`；
- `TShowRoomDeckSerializer.Coalitions`，在末尾追加；
- `components.ndfbin` 的联盟旗帜映射及 `interface_outgame.dic` 名称。

验证原型从 NLGR 复制 16 条允许的专精／年代组合和组卡加成，没有调整平衡。
菜单名称为 `SOUTH AFRICA - NETHERLANDS`，名称前以 `#SA #HOL` 显示两国旗帜；
选卡页的国家筛选也正确显示这两国。卡组列表／房间所用单张联盟旗目前借用 NLGR，
因此仍是德荷徽标占位；不能误称已制作南非—荷兰新徽标。

实机选入南非 OLIFANT BV 与荷兰 LARO CO，3/55 点，保存后在列表找到并重新打开，
两张均保留。随后选这副新联盟卡组载入 Mud Fight，LARO CO 正常初始部署，
购买并部署 OLIFANT BV，开始战斗后分别选中，确认吉普与坦克模型、名称及坦克
L7A3 31/31、MG4 2400/2400 弹药，均可作为玩家单位选择。未验证联机或回放。

最终检查点 `20261209T164945825477Z`；NDF SHA256 为
`7080ff73f592d54f0ccb01d4696a4d36217e1308842f4a0e4540ce1fd1553117`。
新增 17 个对象，仅三个原始玩法对象发生修改；UI 另修改旗帜映射。

## 真正新增俄罗斯：失败候选已撤回

`build --with-russia` 留作调查复现入口，已知不能作为完成的新国家发布。
试验追加 `RUS`，克隆苏联 BMP-1K、BMP-685、BMP-2，给单位及 Company 独立 GUID、
私有 CompanyUnit／TypeUnit 选择器，追加三个空闲 PactUnitIds，并保留原苏联单位。
国家列表、国家修正、21 条国家约束、旗帜映射、国家序列化和名称均已追加。

实机建卡组窗口能同时看到 USSR 与 RUSSIA，RUSSIA 的点数为 100；进入选卡页后，
国家旗却回退为美国，LOG 没有出现克隆的 BMP-1K。离线对象回读成功不能替代这项
运行时失败。本轮没有把失败的 RUS 条目留在最终安装。

只读 EXE 调查发现 `A67F40` 逐个比较 23 个国家字符串并返回 0..22，未知国家
默认回到 0；静态名称表位于 `1DB0F30`，包含 US..ITA。字符串本身通过 `502540`
通用 intern 表解析，不等于整个国家系统可以随数据自动扩展。完整扩展仍需调查并
协调原生索引及其消费者的容量，不能仅追加几张表就宣布成功。用户已允许放弃
困难的新增国家，本轮停止这条原生扩展路线，保留调查代码和结果。

失败候选、哈希及离线报告留在本机 `development/build/country-probe/russia-prototype`。

## 复用国家、改变成员和更换大阵营外观

保留内部国家标识，替换显示名称、旗帜映射和所属单位，是更适合重新对齐国家列表的
路线。新名称通常以内部字符串的 NameToken 查 `interface_outgame.dic`，不是修改
`MotherCountry` 字符串本身。旗帜涉及长旗、普通旗、文本格式脚本里的 `#国家` 命令、
单位 `TextureMotherCountryForInterface` 等入口；需要按显示位置覆盖，避免只改一处。

联盟增减成员的核心是 `MapCoalitionToCountry`，本轮 `SAHOL -> [SA,HOL]` 的实机单位池
和部署已证明数据入口可用。正式改动仍要同步允许组合、加成及显示，不要求改成员国家
内部名字。

国家蓝红归属有数据入口：`MapFactionToCountry` 和单位 `Nationalite`（0 蓝／1 红），
同时要检查 `CountriesNATO/CountriesPACT`、`OtanUnitIds/PactUnitIds`、运输搭配和旧卡组
编码。FIN、YUG 等原本就出现在两个序列化国家列表中。此轮没有实际迁移某一国家，
因此不能宣称跨阵营迁移的保存和实战已验证。

两大阵营外观也有明确资源入口。`components.ndfbin` 对象 92
`TUIWargame2CommonFlagResource` 包含：

| 字段 | 当前纹理对象 |
| --- | --- |
| `Flag_NATO_Long` | 193 |
| `Flag_PACT_Long` | 194 |
| `Flag_NATO_Normal` | 195 |
| `Flag_PACT_Normal` | 196 |

文本脚本含 `NATO`、`OTAN`、`PACT` 图标命令。`interface_outgame.dic` 的
`NATO/PACT`、`CLS_NATO/CLS_PACT`、`BtnGTNvN/BtnGTPvP`，以及
`interface_ingame.dic` 的 `NATO/PACT` 控制不同位置的 BLUFOR／REDFOR 名称。
所以保留内部两阵营编号，只改名字和旗帜，在数据层面具备入口；本轮仅调查，
未替换大阵营外观，也未尝试新增第三个大阵营。

独立第十类 SPECIAL 的单位复制、运输关系、存档和实战验证见
[SPECIAL 单位大类](SPECIAL_CATEGORY.md)。该层保留 RECON，并在上述实验层之上安装。

## 构建、安装与恢复

关闭游戏后分步执行，构建不会自动安装或启动：

```powershell
python development/tools/runtime/deck_layout.py build
python development/tools/runtime/deck_layout.py install
python development/tools/runtime/country_probe.py build
python development/tools/runtime/country_probe.py install
```

当前已有装甲层时，直接构建／安装联盟即可；不要重复安装已有层。恢复顺序为
`country_probe.py restore`，然后按需 `deck_layout.py restore`，再按需 FPV restore。
恢复联盟也会移除它新建的 UI 词典归档，并还原此前的控制器登记及两层哈希账本。
下层安装器在联盟层仍启用时拒绝改动，防止绕过恢复顺序。

验证包括：候选归档逐成员隔离检查、NDF 重编码回读、所有已有序列化前缀保持不变、
词典旧条目保持不变；`test_deck_deployment.py` 三例验证新文件创建／删除恢复、安装失败
回滚及缺少候选时拒绝执行；编辑器 12 项回归和 Python 语法检查通过。
