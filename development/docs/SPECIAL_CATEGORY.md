# 独立 SPECIAL 单位大类

统一版 0.35.0 在此基础上增加了第十一类 [AIRBORNE](AIRBORNE.md)。
以下内容记录单独构建 SPECIAL 时的十类布局。

零售版 131544 的离线实验层，位于 FPV、装甲组卡、SAHOL 联盟和 air/naval 指挥层之上。
保留原来的九类与 RECON，新增第十个组卡行和战场购买分类 SPECIAL。
数据使用原有但未用于这九类的 `Factory=14 (Defense)`，不是把 RECON 改名。

## 单位与运输关系

中国原单位保留。复制猎人、BJ212 ZC 和猎人全部五种运输载具；复制品有独立单位、
CompanyDescriptor、GUID、导出路径和卡组序列化 ID。仅对猎人的 Transportable 模块
建立私有副本，再将其中五个运输引用全部指向复制品。

| 单位 | 原对象 | 新对象 | 红方组卡 ID |
| --- | ---: | ---: | ---: |
| LIE REN | 18889 | 127509 | 986 |
| BJ212 ZC | 18739 | 127513 | 987 |
| SX250 | 19831 | 127517 | 988 |
| ZZC-55 | 20023 | 127521 | 989 |
| WZ-551 | 20160 | 127525 | 990 |
| Z-5 | 20549 | 127529 | 991 |
| Z-9A | 20551 | 127533 | 992 |

`TAllUnits.PlayableUnits`、`PactUnitIds` 和 `EXPR/TRAN` 路径登记是不同入口。
只添加组卡 ID 不足以保证存档跨启动恢复。构建保留旧 ID 前缀、旧导出路径和所有
未修改对象；为七个 Unit 与七个 Company 增加 `$/GFX/Everything` 导出路径。

## 原生接口适配

`runtime.cpp` 只在运行时修改内存，EXE 磁盘文件不变。所有修改点先逐字节验证，
任一不兼容则拒绝安装；写入失败回滚已修改点。

- `C94F10` 的公共分类数组扩为十项，SPECIAL 位于 RECON 与 VEH 之间。
- 对指定短名和长名调用添加 SPECIAL 文本，原九类继续调用原函数。
- 购买分类 `BCBFF0/BCC990` 双向映射 `Factory 14 <-> category 11`。
  原版 category 10 是 ALL 哨兵，不能直接拿来作为新分类。
- `132FFE0` 在读取单位前只初始化购买分类 1..9。补充 category 11 的可用状态，
  避免打开购买面板时 `13300D2` 解引用不存在的记录。
- 战斗购买栏另在 `11DBCAC → 132FFE0` 的返回临时列表上按公共分类顺序稳定排列。
  组卡公共数组不会自动决定此处顺序；不排序时新插入的 SPECIAL 会显示在第一位。
  只调整界面临时列表，保留分类编号、可用状态、卡组序列化与购买路由。
- 原版工厂服务表中没有 Factory 14。对十个 `C17440` 调用点，将该类路由到现有
  ground/recon 出兵服务。单位数据、组卡分类及购买分类仍然独立；当前不创建独立
  的底层生产队列。否则下单后部署会在 `BA8190` 因工厂对象为空而崩溃。

各类的组卡成本、槽位和专精修正从 RECON 规则复制到独立键 14。其他分类规则不变；
此前的装甲 9 槽、每卡 1 AP 配方继续保留。空类是否显示仍由原生购买面板决定。

## 实机验证（2026-12-09）

经用户明确批准，仅删除此前产生无效引用的一张中国 `New deck` 实验卡组，其他
149 张不动；重建后总数仍为 150。恢复旧实验卡组用过的临时指针保护已移除。

新中国卡组为 LOG 的 BJ212 指挥车，加 SPECIAL 的猎人/WZ-551、猎人/Z-9A、
BJ212 ZC，总计 6/100 AP。正常保存、导出、退出、重启和重新打开编辑器均成功，
三张 SPECIAL 卡片、训练度及运输组合保留。

实际游戏导出码：`@SN8Ak9p7ye0+Ah3L2w==`。`deck_code.py` 解出两张猎人 986，
运输分别为 990、992，以及指挥车 119 和侦察车 987。码中没有分类字段，分类从单位
描述的 Factory 恢复。头部为 26 位；双运输、单运输和独立卡记录分别为 36、25、14 位。
导入窗口的工具键盘/粘贴未能生效，因此没有宣称 UI 导入已验证。

使用 4v4 海陆地图 Strait to the point 进行实际 1v1 遭遇战。购买面板显示独立 SPECIAL，
猎人/WZ-551、猎人/Z-9A 和 BJ212 ZC 均成功购买并部署。开始战斗后，两种运输均成功
卸载猎人，猎人接受移动命令，单位武器和模型正常显示，模拟持续运行超过三分钟。
开战后再次购买的 BJ212 ZC 成功从出生点进入地图，游戏随后正常退出。
同时可见 WZ-551 的 Move Fast 在左下、Unload 在下方中间，原先进指令布局继续生效。

已验证的运输样本为 WZ-551 和 Z-9A；SX250、ZZC-55、Z-5 已复制并在编辑器出现，
尚未逐个部署。多人联机、战役、AI 自动组卡和完整战斗存档恢复未验证。

## 构建、验证、安装与恢复

构建、安装、启动分别执行。安装和恢复必须先退出游戏。

```powershell
development/tools/runtime/special_category/build.cmd
python development/tools/runtime/special_category/build.py independent
python development/tools/runtime/special_category/test_recipe.py
python development/tools/runtime/special_category/test_deck_code.py
python development/tools/runtime/special_category/test_deploy.py
python development/tools/runtime/special_category/deploy.py install
```

已安装时需要先 `deploy.py restore`，再从下层基线重新构建，避免重复追加。
恢复会还原 NDF、插件、控制器登记和四层嵌套哈希账本；下层安装器在 SPECIAL 启用时
拒绝修改，必须按层逆序恢复。含 SPECIAL 单位的卡组需使用对应 Mod 才能正确解析。

`test_recipe.py` 使用本机安装检查点验证七份复制、五条私有运输引用、原单位隔离、
序列化前缀、PlayableUnits 和导出登记后对象字节不变。无本机资产时跳过。
另外五项卡组码测试使用实际游戏导出样本；四项临时文件部署测试验证准确恢复、
哈希冲突阻止恢复、源变化拒绝安装及目标越界拒绝。
