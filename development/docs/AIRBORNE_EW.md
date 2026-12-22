# J-16D / J-15D 空中电子战

新版平衡讨论见[复杂电磁环境的 PvP 数值提案](EW_BALANCE.md)。下文记录原有机制。

本地开发层最初为 `0.12.0-air-ew-dev`，位于SX250 EW上方。
现已纳入[0.18整合分发包](FRIEND_TEST_PACKAGE.md)。

## 单位与独立 radar

| 单位 | 原版供体 | SPECIAL 序号 | radar X | 继承价格 |
| --- | --- | --- | --- | --- |
| J-16D | Su-27PU，20809，内部名 Unit_Su30_URSS | 995 | 2 | 180 |
| J-15D | Su-27S，20808 | 996 | 1.8 | 155 |

二者均为中国 SPECIAL 固定翼，购买后进入 SPECIAL 空中指挥部。保留供体
机炮、中距弹和飞行、防护数值，将格斗弹替换为各自独立 GUID 的假 radar，
库存1、补给成本1、零射程和伤害，并在武器可用入口禁止发射，避免空弹撤离。
可用量设为训练4／精英2以测试四机叠加；中国卡组额外可用量可能显示训练5。

参数源为 [airborne_ew.json](../mod/airborne_ew.json)，每个单位的 radar 可独立
设置 X；修改后重建数据和运行时。X 是本 Mod 的配置参数，不伪造原版 NDF
类不支持的字段。只复用本地原版模型，移除所有 Pilot/Pilote 挂点，保留原生
Landing Gear / InShowRoom 条件。兵牌国旗单独使用中国引用，图片和机体涂装
仍继承供体；功能国籍、组卡分类、国旗与美术资源不是自动联动字段。

## 结算

同一机型在己方和队友间合计，n 为在场数量：

`S(X,n) = X × (1 + (min(n,4)-1)/3)`，无飞机时为0。

| 机型 | 1架 | 2架 | 3架 | 4架及以上 |
| --- | --- | --- | --- | --- |
| J-16D | 2 | 2.666667 | 3.333333 | 4 |
| J-15D | 1.8 | 2.4 | 3 | 3.6 |

不同机型先各自合计，再取最大值。双方各得到 A、B 后，分别使用
`max(A-B,0)`、`max(B-A,0)`。只有较强方有最终压制。机场候机实体不计入，
被毁或离场后重新计算，按原生盟友／敌人关系判断，支持镜像中国。

受到敌方最终系数 C 压制的一方，光环倍率为 `f=1/(C+1)`：

- 空警只缩减额外加成：实际值 `原版 + (完整光环值-原版)×f`，保留原版能力。
  固定翼对空／对海探测、既有合资格防空与雷达反舰弹射程／精准度同步处理。
- 精准度先取得已经90%封顶的完整值，再衰减其额外部分。例如原版80%、完整90%，
  受 C=2 压制时为83.333%，不会维持90%。
- SX250 EW 的保护、禁放与拦截半径均为 `2000×f` 米；紫圈同倍率缩小。
  多辆 SX250 按各车位置覆盖，原有光环不叠加规则不变。

23种可达净系数分别生成121种弹药的原生 NDF 私有版本。模拟与信息面板引用
同一版本；不创建缺失生命周期字段的假弹药对象。扫描强度与距离在实例上
从原始值重新计算，不在上一帧结果上反复乘算。

紫圈绘制只读取位置和倍率快照，不在渲染线程访问团队／实体或等待模拟/UI锁。
首次实测发现购买 KJ-2000 时原生面板等待绘制线程、绘制线程等待共享锁的
死锁；已改为短时独立快照锁，锁内无游戏调用。

## 重建、安装与恢复

先退出游戏；活动安装须处于 SX250 EW 层。构建、部署、启动分别执行：

```powershell
python development/tools/runtime/airborne_ew/deploy.py restore
python development/tools/runtime/airborne_ew/build_data.py
python development/tools/runtime/airborne_ew/verify_data.py
development/tools/runtime/air_command/build.cmd development/build/airborne-ew/NDF_Win.dat
development/tools/runtime/smoke_self/build-capture.cmd air-ew
development/tools/runtime/airborne_ew/test.cmd
python development/tools/runtime/airborne_ew/deploy.py install
```

首次安装跳过 restore。层部署记录 NDF、LOC、运行时、机场路由和控制器 profile
五个文件的前后哈希，不重写下层账本；下层部署拒绝覆盖仍安装的空中 EW 层。
控制器沿用当前 profile，恢复原版／启用 Mod 仍使用完整哈希检查。

只读实战采样可使用：

```powershell
python development/tools/runtime/awacs/inspect_live.py --ndf development/build/airborne-ew/NDF_Win.dat --air-ew-report development/build/airborne-ew/report.json --out development/build/airborne-ew/testing/live.json
```

## 验证边界

离线检查包括原供体和无关对象保持、国旗、独立武器／公司／外观链、无飞行员
且保留起落架、23档原生弹药数值、四机及超过四机上限、混合机型取最大、双方
相减、封顶精准度、并发紫圈快照。实战记录见
[本轮日志](../logs/2026-12-10-airborne-ew.md)。策略测试不等于实战或联机通过。
