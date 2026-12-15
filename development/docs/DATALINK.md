# 弹药独立视野与数据链

## 整合版 0.31.5-gj11　LINK 颜色规则

构建从弹药目录的 `DATALINK` 标签选择直射炮弹、间射炮弹、炸弹和导弹。
按挂载的实际事件标签匹配 `tir`、`tir_c`，按弹体匹配发射与推进事件。
仅复制颜色输入到事件根之间的节点。炮口闪光使用 VFX_Bank 私有导出，
火焰、曳光和轨迹使用 GameFX 私有导出。没有炮口事件的航弹继续只显示蓝色轨迹。
保留原烟尘、命中、声音和粒子生命周期。普通弹药继续引用旧事件。

625E 导弹与普通弹药的共用实体拆开，重新生成弹药和目标目录，挂架仍使用原网格。
GJ-11 ATGM 保留原生推进事件与私有挂点，只新增蓝色发射事件。两款 LINK 制导航弹沿用
原生蓝色航弹轨迹。间射炮弹和普通航弹共用的飞行代理按标记拆分，原代理仍供普通弹药使用。

离线校验逐层比较新旧事件、核对原始特效对象和非 LINK 引用。另用临时标签测试
#85029 和 #92561，分别验证共享炮弹、航弹代理的隔离。临时标签不写入正式配方。
实战中的颜色、亮度和发射时序仍待观察。

## 整合版 0.31.3-gj11

**上版实战记录**　用户报告两次 GJ-11 ATGM 攻击特效过早消失、未见结算，个别弹体在空中抖动。
0.31.2 的日志在第 388 和 543 个仿真帧开始两轮发射，共 8 发。全部记录为
`scanner=00000000`，未出现观察者注册或 LINK 分配。第一轮的 53 号（十六进制）
直到第二轮清理后才销毁。旧日志没有这些 ATGM 的接触或受伤记录，无法据此判断各发去向。

**修复**　私有 ATGM 复制供体时缺少 `ScannerConfiguration`、`Scanner` 和
`Visibility`，已接入现有 LINK 模块。旧版每次刷新都清空目标编号并强制运动状态，
但 ATGM 用的是原生控制器。现在只在分配变化时交接目标，由游戏接管后续刷新、
状态维护和碰撞。原生结束后不重复绑定旧编号。LGB 继续使用航弹坐标逻辑。

原生 ATGM 的开、关事件绑定 `FX_Fumee_Missile`，而私有模型只有 `Fx_Reacteur`。
两项事件改用模型已有挂点，调整三个精度的挂点高度。复制原版 ATGM 使用的粒子分支，
只替换颜色输入，保留原生声音、发射事件和生命周期。航弹的蓝色粒子独立保留。

**离线验证**　比对 0.31.2 归档，旧对象中仅私有 ATGM 外观模板与弹体模块表变化。
检查两份骨架包、原生粒子分支及 LINK 分配、目标切换和释放测试。新版实战待验，
可按同一弹体编号对照 `observer registered`、`assign`、`ATGM contact`、
`LINK ATGM damage` 和 `removed`。发生接触本身不能证明目标扣血。

## 整合版 0.31.2-gj11

GJ-11 LGB 和 IL-102 LINK 的弹药外观通过 `fx_propulsion_on` 调用
`RD_LinkBombBlue`。它复制原生 `GEN_PROJECTILE_Bombe` 的 `Projectile_Trail`，
将初始色和演化颜色的白色端点都改为蓝色。保留原生粒子渲染器和寿命，
不再额外生成弹体或声音。其他航弹仍用原配方。构建生成 `RD_NATIVE_LINK_TRAIL`
时不再记录、绘制旧版的十点折线。实战需核对蓝色、可见性和弹体消失后的收尾。

`TGS`（末端指导）沿用原 `RETARGET` 的第 25 位。WZ-550、Z-9A 保留原有机制。
GJ-11 两版只复用一次重选逻辑，保留 LINK 的首次分配、队伍可见性和登记上限。
首次分配成功后，目标被摧毁或丢失视野才触发重选，未找到合适目标也消耗这次机会。
重选失败或第二次失去目标时沿用最后可见位置。IL-102 LINK 不带 TGS。
离线测试覆盖首次分配、重选成功与失败、禁止再次搜索。新版尚未实战验收。

## 早期独立版

本地整合版本更新至 `0.17.0-datalink-revision-dev`（验收范围见末节）。中国 SPECIAL 的显示名为 `IL-102 LINK`，
复制苏联 IL-102，保留两门机炮、供体属性和14枚库存。炸弹位改为原生制导
弹药，使用小 FPV 外观，每枚10 HE，不可单独选择或操作。飞行员绑定删除，
起落架保留原生军械库显示条件。原版 IL-102、消防飞机不受此配方修改。

## 投放、侦察和分配

- 单次生成1枚，间隔0.2秒（用户确认保留，约300发／分钟），投放距离4500米、最小距离0；保留14枚库存及原生重新装填。
- 默认飞行和低空飞行高度采用原版F-14的78000游戏单位，最低飞行高度采用其原生15600，保留引擎的高度控制余量。
- 每枚离舱水平速度取载机Position模块此刻的水平速度矢量，垂直初速0；重力取游戏每 tick 的原生常量。
  F-117制导炸弹的最大速度、加速度、转向能力乘3，半转向时间除3。
- 弹药拥有原生 Visibility、Scanner 和 ScannerConfiguration，光学强度220。
  每帧加入所属团队的原生逆向侦察输入，保留地形、隐蔽、可见性与玩家显示流程。
  不创建可操控的替身单位，也不绕过团队可见性读取隐藏敌人位置。
- 每枚以自己的出舱位置投影为固定圆心，记录载机该刻机头朝向，在正前方120°、6000米半径扇区内选敌。
  角度左右各60°，角度／距离边界包含；该区域不随载机继续转向而改变。此处按120°扇区解释用户的“半圆”。
  等首次原生扫描后开始搜索，通常比出生晚1 tick（0.2秒）；未登记目标时每tick重试，
  在等待期间沿用轰炸命令点。首个真实目标登记成功后停止重新选敌，之后失见攻击最后位置。
- 优先坦克，然后其他地面／海面载具和直升机，再步兵；同类按距离、UID排序。
  同时登记上限分别8、4、2。记录覆盖所有仍在飞行的己方及盟军同机制弹药，
  后出舱的弹药读取先出舱弹药的实时登记，不按单架飞机或单次齐射重置。
- 自动选不到目标时，使用原生 T 地板点或右键单位。右键跟踪也占登记名额；
  名额已满则仅攻击该单位最后可见坐标，不额外登记。
- 目标被毁、失见或身份变化时释放登记，攻击最后可见位置。弹药销毁时移除
  记录；每帧侦察列表自动重建，弹药消失后不再提供新扫描。

坦克分类由描述符产生：TNK内非卡车及 TypeUnitValue=7 的侦察坦克；
GroupeCombat为步兵，直升机与其余非航空移动载具归其他载具。固定翼和FPV不作为自动候选。
直升机按其最后可见空中坐标制导，重力不变、弹药不会改为爬升导弹。特殊指挥坦克等边缘
描述符应在新增时检查分类，不能依赖兵牌图标猜测。

## 原生适配与复用

实现位于 [native.h](../tools/runtime/datalink/native.h)、
[policy.h](../tools/runtime/datalink/policy.h)，配方为
[datalink.json](../mod/datalink.json)。生成头中的 `Profile` 按弹药描述符GUID
匹配，各武器可独立配置搜索半径、速度、登记上限和 `ballistic`。
`ballistic=false` 保留原生导弹运动，只接管可见目标坐标、共享登记与侦察。
当前仅此炸弹完成游戏验证，其他导弹类型仍需单独接入与实测。

出舱搜索扇区只是自动选敌的范围；原生侦察仍按Scanner及地形、隐蔽结算，不保证6000米内所有敌人可见。
五倍尺寸使用独立 `ZZ_XJU9_FPV_Link_Bomb_CHI` 编译网格及骨架，不改步兵FPV资源。
蓝色掉落轨迹复用原生路径绘制器和材质，取弹药最近10个仿真位置构成短尾迹，弹药销毁即清除；
仅显示本地队伍弹药，避免通过轨迹暴露敌方隐藏投弹。不是新增带伤害的视觉弹药。

原生制导弹药不在普通单位团队树中。只增加 ScannerConfiguration 不会供眼；
增加 Visibility 仍不足以注册。`DB3A49 → D9F230` 保留原调用后，将在飞弹药UID
按顺序附加到当帧团队逆向扫描列表，使用原生容器扩容，不改持久单位树。
`CAAAD0` 结果仍由原生侦察处理。目标位置只有原生 `A737F0` 判为可见后才读取。
弹药 Position 的 `InGeoDb`／`AddToHexagonMap` 保持关闭；独立供眼不依赖把
投射物注册成普通地面单位。此设置下已再次记录弹药自身的原生扫描来源，并正常完成战后清理。

IL-102原生 Bombardier 炮塔不能发射 type-5 制导弹药，私有复制改用 F-117 的
Unit 炮塔；供体机炮不变。私有投弹器俯仰范围放开至±90°，关闭要求机身配合俯仰的标志。
高度使用F-14的默认／最低高度组合，不能把默认高度同时设成硬性最低高度。
原生坐标目标维护会把弹药切入丢失目标状态，因此
本机制接管自己的刷新与维护；销毁、碰撞、爆炸仍走原生链。运动和碰撞共用
每 tick 的同一段积分，避免在两个回调中重复施加重力。

## 构建和部署

当前修订构建在equipment-polish之上，保留既有单位／公司／弹药GUID和卡组身份。
游戏关闭后分别执行，构建、安装、启动分开：

```powershell
python development/tools/runtime/datalink_revision/stage_visuals.py
python development/tools/runtime/datalink_revision/build_data.py
cmd /c development\tools\runtime\smoke_self\build-capture.cmd datalink-revision
cmd /c development\tools\runtime\air_command\build.cmd development\build\datalink-revision\NDF_Win.dat
cmd /c development\tools\runtime\special_category\build.cmd
python development/tools/runtime/datalink_revision/verify_data.py
cmd /c development\tools\runtime\datalink\test.cmd
python development/tools/runtime/datalink_revision/test_deploy.py
```

另次执行 `python development/tools/runtime/datalink_revision/deploy.py install`；restore精确回到装备整理层。
模型编译输出需要本机Toolkit工作区；不把商业游戏资源和FBX加入Git。

以下保留初次数据链层的从零构建入口，需要照明弹下层已安装、游戏关闭。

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
全部目标类型、命中效果量化、联机同步和录像重放仍待专项验收。
本层后续已纳入[0.18整合分发包](FRIEND_TEST_PACKAGE.md)。

本轮修订另见[修订验证记录](../logs/2026-12-10-datalink-revision.md)：实际水平速度继承、
等待期间首次获敌、五倍编译网格、SPECIAL购买栏顺序均有对应检查。
最终候选单局两条远端T航线各投放14枚并弹尽撤离；受击样本继续沿原航向进场，
战后正常返回菜单并退出。该样本没有复现提前盘旋，尚不能覆盖所有地图和攻击姿态。
