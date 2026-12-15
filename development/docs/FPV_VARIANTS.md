# 五架库存与朝鲜打击无人机

## 0.31.6-fpv-ew　实时控制半径

普通猎人 18889、SPECIAL 猎人 127509、NAVY SEALS 20111 和 JEONGCHALDAE 19563
使用各自班组的实时位置作为圆心。选中班组时，私有 Halo 在原有选择与高亮之外增加
浅蓝色 3500 米水平控制圈。半径 260000 内部单位，包含边界，忽略高度。
其他操作者不自动继承这个上限。独立库存、单架在途与续航规则保留。

- FPV 主动飞向圈外时，限制本次水平位移并停止命令，可重新向圈内飞行。
- 班组移动时 FPV 悬停，控制圈随班组更新。新圆心使 FPV 越界时，在本次仿真检查
  立即清空延迟载荷并自毁，不牵引飞机，也不退库存。
- 圈外目标不进入末段和延迟命中。原有失去班组、敌方电子战拦截和燃料耗尽流程保留。

离线核对四个操作者 GUID、原步兵光环隔离、360 个方向的停止点、边界等号及移动圆心。
实战待观察选中圈、悬停、主动抵达边界后向内移动、反向移开班组导致断链，以及库存显示。

当前整合运行时为 `0.18.0-fpv-variants-dev`，分发版本为 `0.18.0-integrated-test`。
配方位于[fpv_variants.json](../mod/fpv_variants.json)，叠加于已安装的LINK修订层。

普通猎人18889、SPECIAL猎人127509、NAVY SEALS20111、朝鲜两人侦察狙击班
JEONGCHALDAE19563均携带5架。猎人使用库存槽2，海豹和朝鲜狙击班使用槽3。
海豹与朝鲜原有武器及库存完整保留。0.18虽然读取原生库存，HUD仍遗留2发截断与
固定分母；已在0.20.2修复为仿真快照中的真实余量/容量，实机5/5→4/5证据见
[fpv.md](../../fpv.md)。

朝鲜生成独立 `STRIKE DRONE` 单位133646／公司133647，继承现有四轴外观和FPV机制。
生命5，四向装甲1，速度200 km/h，地面／空中光学强度170（优秀）。装甲引用原版Apache
前／侧的81199列，`BaseBlindage=5`是原生伤害列索引，不是面板装甲5。
猎人和海豹的原FPV单位127439及公司127440保持逐字节不变。

共享运行时按操作者GUID选择生成的单位、公司和库存槽；新旧无人机都参加经验虚影保护、
操控链和电子战拦截。保留每名操作者一架在途、出生爬升、移动／惊慌暂停控制、
原生经验归属、HE5／HEAT10顶甲载荷、100km续航和连线，不新增独立伤害算法。

数据回读、x86严格编译、FPV生命周期测试、部署事务与回滚测试已通过。
代理单机检查完成朝鲜狙击班购买／部署，放飞检查因用户按Escape停止；随后用户明确确认
已自行测试朝鲜无人机，可认为没有明显问题。该确认属于用户单机观察，不扩展为联机验收。

游戏关闭、下层已安装时分别执行：

```powershell
python development/tools/runtime/fpv_variants/build_data.py
python development/tools/runtime/fpv_variants/verify_data.py
cmd /c development\tools\runtime\smoke_self\build-capture.cmd fpv-variants
cmd /c development\tools\runtime\air_command\build.cmd development\build\fpv-variants\NDF_Win.dat
python development/tools/runtime/fpv_variants/test_deploy.py
```

另次运行 `python development/tools/runtime/fpv_variants/deploy.py install`。
`restore`精确退回LINK修订层；控制器恢复原版则切换整个受管整合版本。
