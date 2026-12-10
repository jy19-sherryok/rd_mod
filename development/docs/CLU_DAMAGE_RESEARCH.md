# CLU 集束弹能否增加反步兵伤害

2026-12-10，只读调查；未改当前消防／电子战安装，未启动游戏或进行本项实战。
用户确认“榴霰弹”指飞机及火箭炮的 CLU 集束弹。

## 结论

效果可以实现，但原生弹药没有一个独立的“额外反步兵伤害”开关可直接补上。
已经找到的直接限制是伤害矩阵：原版 CLU 常用 HEAT 的 Arme 编码，对步兵的
倍率为零。增加 PhysicalDamages 仍会乘零；仅添加显示词条不会更改结算。

原生 TAmmunition 只选择一个 Arme 行，不能把同一字段同时设置成 HEAT 和 HE。
保留 IsSubAmmunition=True 并将 Arme 改成3，可以得到按 HE 规则计算的集束弹
候选，但它同时改变对车辆的伤害曲线，不能当作“保留反甲，再附加反步兵”。

| 方案 | 涉及改动 | 影响范围／限制 |
| --- | --- | --- |
| 改全局伤害表的步兵倍率 | 对相关 Arme 行的步兵列填入非零倍率 | 同行所有弹药一起变化，例如GAU-8/A也使用40行；车辆列可保持 |
| 把指定弹药改为 HE | Arme=3，再设定 PhysicalDamages | 可按 HE 伤步兵，但失去原 HEAT 反甲曲线 |
| 指定弹药追加反步兵结算 | 私有参数／GUID识别，在原生伤害流程增加只针对步兵的 HE 伤害记录 | 可单独控制反步兵值并保留原车辆结算；需要实现、验证范围／掩体／友伤／经验归属等 |

若以后只调整部分新型集束弹，第三种隔离范围更合适。这是实现建议，尚未
完成或安装候选，不把只读调用链分析当作已完成的游戏验证。

## 本机原版数据证据

原版131544数据 SHA256：
`172e481d80b4e07c057b43b758191e389e5f79b34d0e566357f768a1e2be151b`。
支持的 EXE SHA256：
`5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d`。

| 原版弹药对象 | 原版名称 | Arme | PhysicalDamages | IsSubAmmunition | 伤害表步兵列2倍率 |
| --- | --- | --- | --- | --- | --- |
| 91334 | Mk 20 Rockeye II | 40（HEAT AP6） | 1 | True | 0 |
| 92012 | CBU-87 | 42（HEAT AP8） | 1 | True | 0 |
| 85348 | M26 集束版 | 40 | 1 | True | 0 |
| 85339 | M26 HE版 | 3（HE） | 11 | 未设置 | 1 |
| 92584 | FAB 500 | 3 | 15 | 未设置 | 1 |

作为目标的猎人18889，四向 TArmorDescriptor.BaseBlindage 全为2。这里的2是
内部特殊步兵装甲档，不是界面上的“2点装甲”。TGameplayArmeArmureContainer
112746包含0～64共65行；多数行30列，类别2的原始列表仅25列。
Arme40及42的列2为0，Arme3的列2为1。最终伤害还经过距离、环境等原生修正，
表中1不意味着任何距离下都固定掉1血。

TAmmunition 注册属性中未发现独立 InfantryDamage／附加第二伤害行字段。
本轮检查的是原版类支持的属性，不是自行给 NDF 写入游戏不会读取的新名称。

## 原生结算与集束标记

- 反射注册 C2FCCD..C2FCE9 确认 IsSubAmmunition 位于 TAmmunition+F9。
- C842C0..C84312 在集束标记为真时直接返回命中面4；这是顶甲选择路径，
  不能把该字段视为纯兵牌文字开关。猎人四向装甲相同，改命中面仍为步兵档2。
- CFA120..CFA309 建立原生伤害记录。CFA19C 从弹药+E8读取 Arme，之后取得
  目标装甲档；CFA2A1..CFA2AD 使用全局表并调用 A9E380，所得倍率参与浮点乘算。
- CF96D0 调用该伤害记录构建；CF96D5..CF96E4 检查结果大于零才继续实际派发。
  因而零倍率并不是只影响面板数字。
- IsSubAmmunition 还被散布／弹道及武器目标资格路径读取。本轮没有穷尽所有
  上游分支，不能保证改一格后所有集束投放场景都已实测通过。

## 重现与外部交叉核对

```powershell
python development/tools/runtime/damage_probe.py
```

工具验证原版源与EXE，输出 `development/build/damage-research/report.json` 和
限定函数范围的反汇编。只读文件，不打开进程、不修改游戏、不生成安装包。
输出包含六组原版弹药、全部弹药属性名、猎人装甲、选定伤害行及精确指令校验。

社区[内部机制手册](https://github.com/ResidentMario/wargame/blob/master/Wargame_Internal_Values_Manual.tex)
记录了 IsSubAmmunition 与 CLUS 标签的关系，但没有完整描述目前确认的原生命中面行为。
[Airland Dragon 的作者更新记录](https://www.nexusmods.com/wargamereddragon/mods/1?tab=description)
在2019.9.16版本列出“HEAT／集束弹可伤步兵、车辆伤害不变”的改动，说明这一
玩法已有先例；该说明没有公开其实现细节，不据此认定使用了哪一种方案。
