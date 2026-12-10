# 弹药独立视野与数据链

本地整合版本 `0.15.0-datalink-dev`。中国 SPECIAL 新增 `IL-102 DATALINK`，
复制苏联 IL-102，保留两门机炮、供体属性和14枚库存。炸弹位改为原生制导
弹药，使用小 FPV 外观，每枚10 HE，不可单独选择或操作。飞行员绑定删除，
起落架保留原生军械库显示条件。原版 IL-102、消防飞机不受此配方修改。

## 投放、侦察和分配

- 单次生成1枚，间隔0.2秒。投放距离1000米；保留原生射击、库存及重新装填。
- 离舱水平速度取 B-5/H-5 的原生39000；重力取游戏每 tick 的原生常量。
  F-117制导炸弹的最大速度、加速度、转向能力乘3，半转向时间除3。
- 弹药拥有原生 Visibility、Scanner 和 ScannerConfiguration，光学强度220。
  每帧加入所属团队的原生逆向侦察输入，保留地形、隐蔽、可见性与玩家显示流程。
  不创建可操控的替身单位，也不绕过团队可见性读取隐藏敌人位置。
- 每枚以自己的出舱位置投影为固定圆心，在1000米水平半径内选敌人。
  等首次原生扫描后执行一次初选，通常比出生晚1 tick（0.2秒）。
- 优先坦克，然后其他地面／海面载具，再步兵；同类按距离、UID排序。
  同时登记上限分别8、4、2。记录覆盖所有仍在飞行的己方及盟军同机制弹药，
  后出舱的弹药读取先出舱弹药的实时登记，不按单架飞机或单次齐射重置。
- 自动选不到目标时，使用原生 T 地板点或右键单位。右键跟踪也占登记名额；
  名额已满则仅攻击该单位最后可见坐标，不额外登记。
- 目标被毁、失见或身份变化时释放登记，攻击最后可见位置。弹药销毁时移除
  记录；每帧侦察列表自动重建，弹药消失后不再提供新扫描。

坦克分类由描述符产生：TNK内非卡车及 TypeUnitValue=7 的侦察坦克；
GroupeCombat为步兵，其余非航空移动载具归其他载具。特殊指挥坦克等边缘
描述符应在新增时检查分类，不能依赖兵牌图标猜测。

## 原生适配与复用

实现位于 [native.h](../tools/runtime/datalink/native.h)、
[policy.h](../tools/runtime/datalink/policy.h)，配方为
[datalink.json](../mod/datalink.json)。生成头中的 `Profile` 按弹药描述符GUID
匹配，各武器可独立配置搜索半径、速度、登记上限和 `ballistic`。
`ballistic=false` 保留原生导弹运动，只接管可见目标坐标、共享登记与侦察。
当前仅此炸弹完成游戏验证，其他导弹类型仍需单独接入与实测。

原生制导弹药不在普通单位团队树中。只增加 ScannerConfiguration 不会供眼；
增加 Visibility 仍不足以注册。`DB3A49 → D9F230` 保留原调用后，将在飞弹药UID
按顺序附加到当帧团队逆向扫描列表，使用原生容器扩容，不改持久单位树。
`CAAAD0` 结果仍由原生侦察处理。目标位置只有原生 `A737F0` 判为可见后才读取。

IL-102原生 Bombardier 炮塔不能发射 type-5 制导弹药，私有复制改用 F-117 的
Unit 炮塔；供体机炮不变。原生坐标目标维护会把弹药切入丢失目标状态，因此
本机制接管自己的刷新与维护；销毁、碰撞、爆炸仍走原生链。运动和碰撞共用
每 tick 的同一段积分，避免在两个回调中重复施加重力。

## 构建和部署

需要照明弹下层已安装、游戏关闭。构建不自动安装，安装不自动启动游戏。

```powershell
python development/tools/runtime/datalink/build_data.py
development\tools\runtime\smoke_self\build-capture.cmd datalink
development\tools\runtime\air_command\build.cmd development/build/datalink/NDF_Win.dat
python development/tools/runtime/datalink/verify_data.py
development\tools\runtime\datalink\test.cmd
python development/tools/runtime/datalink/test_deploy.py
```

另次执行 `python development/tools/runtime/datalink/deploy.py install` 安装；
`restore` 只退回照明弹层。控制器的恢复原版／启用则切换整个受管整合版本。
修改数据前先退回此层，不能从已安装的自身产物继续叠加构建。
`--isolate-carrier-vision` 是独立实验构建，将载机侦察清零以验证弹药自身供眼；
当前安装为正常载机视野版。默认构建不输出逐 tick 轨迹，诊断需另定义
`RD_DATALINK_TRACE`。只读采样工具为 `inspect_live.py`。

## 验证范围

数据回读、x86严格编译、策略边界与部署事务测试通过。单机已观察购买、
进场、逐枚投放、原生扫描注册、共享分配、目标失见保留坐标与弹药清理。
载机侦察清零的实验中，敌方 Scanner 的探测来源明确记录炸弹UID，后续弹药
读取由此获得的可见敌人，确认不是载机提供的视野。红色出生区实测载具4枚、
步兵2枚封顶；正常最终版首枚也已成功自动分配。详见
[实测记录](../logs/2026-12-10-datalink.md)。

坦克8枚封顶与优先级已有离线策略验证，尚未采到完整实战8枚登记样本。
单机画面看到了敌方红色单位标签，但正常最终版有载机视野，不能单凭该画面
归因于弹药；独立供眼的证据来自隔离实验原生探测来源。盟友跨玩家共享、
全部目标类型、命中效果量化、联机同步和录像重放仍待专项验收。朋友包仍是
0.11快照，本轮没有重建分发包。
