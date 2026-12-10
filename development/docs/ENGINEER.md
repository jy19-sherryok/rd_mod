# 自动清障工兵

中国 SPECIAL：`FANG HUA ENGINEER`，复制防化兵18892，保留生命、移动、价格、
模型和原版运输搭配。全部武器换成库存5000、射程25米、伤害／压制0的 `engineer tools`，
并禁用射击、攻击及攻击移动。三种出生运输单位也私有复制到同一分类，保持原属性。

点击原生高级命令栏的 `ENGINEER` 开始；持续作业显示 `ENGINEER ON` 并保持高亮。
从实时位置寻找500米内最近的合格残骸，距离相同按UID稳定排序。通过原版移动任务和寻路
走向它，距中心25米内停止，瞄准1秒后清理。每名工兵有独立的10秒装填冷却，
切换按钮、取消作业及重新编组都不重置冷却。清理成功才扣除1发工具弹药；目标
被其他工兵清除或自行消失时不扣弹、不进入新冷却，并重新瞄准。清理后及目标消失时，以新的当前位置
重新选最近目标。一次只清理一块，不缓存启动时的全局目标顺序。
每次重新解析UID，并比较对象身份；旧UID槽被回收复用时也重新选目标、重新瞄准，
从不解引用上次保存的目标指针。

再次点击停止并取消工兵自己的赶路；玩家下达新的原生命令则退出作业，并保留玩家
的新命令。附近没有合格残骸时关闭。自动清障的移动本身不会因位置变化而中断。
保留原版寻路、地形和碰撞；不瞬移工兵、不推移残骸、不修改全局障碍掩码。

合格对象为原生残骸实体，处于落地后的死亡阶段2／3／5，且是车辆、步兵或坠毁航空器。
正在坠落的固定翼／直升机阶段1／4不参与；着地稳定后允许。排除建筑，按原单位
`UnitMovingType=9` 的GUID表排除全部舰船残骸。

## 原生入口

- 战斗单位VT `199440C` 被击毁后会生成独立残骸实体，VT **`1995AC0`**，保留原描述符GUID。
  实战只读样本：卡车战斗UID4C退出，残骸新UID B1，含VT `19B5330` 的Cadavre模块。
- Cadavre模块 `+10` 为阶段，描述符VT `19B52E0`，类型位 `+19..1C` 为车／步兵／直升机／飞机。
- `C86F74..C86F7D` 是原生寿命到期：查实体后调用 **`A75D30(unit)`**。
  工兵复用此入口，交由原版Disappear处理模型、模块和碰撞清理，不再次施加死亡伤害。
- CompanyUnit VT `19B2350` 的 `+10` 是公司UID；公司StateEngine VT `19A26B4`。
  `B9CBA0` 取得每名工兵的移动处理器；按 `BEF45B..BEF4CD` 的原生顺序，
  `B12640(handler, point, 1, 1)` 创建路线，`B15D10` 生成任务号，
  `B1B400(handler, path, 2, direction, task)` 接管路线并发起原生寻路。
  单独写入StateEngine的Move标记不会创建路线。`B15C70` 取消工兵自己的旧路线。
  原生 `CFA730` 分配Move参数，`B6D520` 取得Move令牌8，`B71550` 接管参数所有权。
  不自行释放已交给引擎的参数。
- `B6D010` 取得Stop令牌2，在模拟线程同步下达。HUD Stop会排队延后执行，不能与
  此处下一次Move混用；`B6F190` 实际返回令牌3，也不能当成Move使用。
- StateEngine `+14` 是原生命令代次。记住自身Move／Stop后的代次，新代次取消作业。
  所有世界扫描、最近目标判断、Move和Disappear均在已有模拟任务中执行，HUD只消费快照。
- 同组成员共享公司命令状态，不能逐人覆盖公司Move。自动Move／Stop发送到每个
  战斗单位自身的StateEngine，公司代次仅用于侦测玩家的新命令；冷却仍以各自单位UID记录。
- 按钮使用 `11693E0`／`1169490` 的原生锁定／选中状态，操作按钮基址；
  回调、标签、说明使用按钮 `+8` 的UI接口，二者不可混用。`1173860` 接收独立说明文本。

## 构建和回滚

配置：[engineer.json](../mod/engineer.json)。源码：[engineer](../tools/runtime/engineer)。
层次为 `illumination → datalink → engineer`；先恢复engineer才能变动下层datalink。
每次安装校验下层精确哈希并生成事务检查点，单独替换NDF、字典、技能DLL、空指挥DLL和注册表。

```powershell
python development/tools/runtime/engineer/build_data.py
python development/tools/runtime/engineer/verify_data.py
development\tools\runtime\engineer\test.cmd
python development/tools/runtime/engineer/test_deploy.py
development\tools\runtime\smoke_self\build-capture.cmd engineer
development\tools\runtime\air_command\build.cmd development/build/engineer/NDF_Win.dat
```

以上不启动游戏。关闭游戏后单独执行 `python development/tools/runtime/engineer/deploy.py install`。
恢复下层用同一命令的 `restore`；生成包和资产保留在忽略目录。

## 验证记录

数据回读、原始对象隔离、策略边界／实时位置选目标／25米接触／1秒瞄准／每人独立10秒冷却、7项临时文件部署回归通过。
实战已观察组卡保存、购买、下车、编组／独立工兵步行与清除，
目标被抢先清理后的改选／无目标关闭、手动移动中断、库存5000→4999。
同一工兵连续两次清除相隔50模拟tick（10秒）；两名工兵互不影响冷却另有策略测试。
实战没有专门构造两名同组工兵同时各自连续清理的冷却时间对照。
末次增加的UID复用身份防护和跨单位按钮解锁通过编译检查，专项触发尚未实测。
联机、跨机录像一致性和大型舰船／航空残骸专项尚未实测。不能用离线断言代替这些结果。
本地控制器已完成恢复原版→重新启用的完整切换和哈希校验；当前分发包未重新打包。
