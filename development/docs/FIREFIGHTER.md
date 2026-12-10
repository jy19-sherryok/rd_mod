# IL-102 FIRE 消防飞机

本地开发层 `0.13.0-firefighter-dev`，接在空中电子战层上方。中国 SPECIAL
新增 `IL-102 FIRE`，复制苏联 IL-102（单位20678），组卡序号997，购买后进入
SPECIAL 空中指挥部。价格180、14枚 FAB 500、飞行与防护等参数继承供体。
移除两处 Pilot/Pilote 子外观，保留原生起落架／InShowRoom 条件。

## 投弹行为

- 全部炸弹使用私有弹药，物理伤害1、压制1；机炮和其余弹药参数保持供体值。
- 正常结算原版爆炸，然后以实际散布落点为圆心，在炸弹物理爆炸半径内
  查找地面火焰，立即执行原版火焰消失事件。当前半径9750内部单位，约131.25米。
- 每个消灭的火焰实体，在其地面位置生成一团原版60mm真烟幕，寿命10秒。
  复用烟幕实体、遮蔽模块与美术资源，私有版本仅修改寿命；不是纯视觉粒子。
- 没有火焰便没有额外烟幕。同一火焰不会因重叠爆炸重复产烟；新生成的火焰
  可再次被灭。没有持续阻燃范围，后续燃烧弹或相邻火焰仍可重新点燃该处。

保留原版炸弹散布和爆炸特效，因此仍能看到爆炸、弹坑及焦黑贴花。火焰和
旧黑烟粒子按原版消失事件收尾，画面淡出不等于火焰实体仍在结算燃烧。
原炸弹起火概率等其他参数也保留，没有偷偷将原武器改成零伤害／无起火版本。

## 原生入口与隔离

在 `CF8490` 正常命中处理之后读取实际落点，只识别生成的消防弹药 GUID。
火焰在 World7，使用基础 `TUnite`（vtable `199D9A8`）和 `TFireModule`
（`19B3A84`），不是战斗单位子类。收集列表后用通用 UID 解析器 `B006D0`
复核身份，再调用 `AFEB30` 原版消失事件（原因FFFFFFFF）；与原版火焰
到期分支 `C71A10..C71A30` 一致。不直接改写火焰模块或遗留无清理的对象。

烟幕使用私有原生描述符与原版创建路径，继承投弹方团队。World8 中有真实
`TSmokeModule`，十秒为50个模拟 tick。单位、公司、炸弹挂载、外观、烟幕均
有私有副本，原版苏联 IL-102、原版炸弹与60mm烟幕不变。

## 重建与切换

先退出游戏。下层须已安装空中电子战；首次安装跳过第一行：

```powershell
python development/tools/runtime/firefighter/deploy.py restore
python development/tools/runtime/firefighter/build_data.py
python development/tools/runtime/firefighter/verify_data.py
development/tools/runtime/air_command/build.cmd development/build/firefighter/NDF_Win.dat
development/tools/runtime/smoke_self/build-capture.cmd firefighter
development/tools/runtime/firefighter/test.cmd
python development/tools/runtime/firefighter/test_deploy.py
python development/tools/runtime/firefighter/deploy.py install
```

五文件事务包含 NDF、LOC、运行时、机场路由和控制器 profile，记录前后哈希与
检查点，不修改下层部署账本。消防层安装期间，空中电子战部署工具拒绝覆盖。
恢复消防层只退到空中电子战；日常完整切回原版仍使用现有 Mod 控制器。
朋友包0.11仍是旧快照，尚未重新打包这两项新功能。

## 实战复核

只读采样工具不写游戏内存，也不调用游戏函数：

```powershell
python development/tools/runtime/firefighter/inspect_live.py --out development/build/firefighter/testing/live.json --samples 240 --interval 0.1
```

已通过购买、SPECIAL 出动、原版 J-5 燃烧弹造火、灭火与逐火产烟、十秒烟幕
退出、范围外火焰保留，以及同一区域再次点燃。详细证据和未验证范围见
[实测记录](../logs/2026-12-10-firefighter.md)。尚未验证双机联机与战役。
