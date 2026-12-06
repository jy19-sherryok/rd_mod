# 编辑器 0.2：武器、弹药、目标与伤害类型

已实现兵牌双击武器数值编辑、弹药参数编辑与重新绑定、独立武器 / 弹药快照库、即时搜索及大类 / 小类、主要目标、威力、准度显示。原版具体挂载继续分列。新增地面 / 舰船 / 直升机 / 飞机开关与对应射程，AP / HEAT / HE / HMG 类型及穿甲等级编辑。

12 项编辑器回归通过，包含共享数据隔离、独立导弹运动模块、库另存后立即检索、弹药重新绑定、复用后二次编辑隔离、目标通道、伤害类型转换、原有发布回滚及外部修订冲突。Python 与两个 JavaScript 文件语法检查通过。

在 development/build/editor/arsenal-ui-check/recipe.json 的隔离副本上，通过浏览器实测：双击射程 2625→3000，修改初速 / 爆炸半径，另存武器和弹药并立即搜索、复制新增、重新绑定和保存重读。另测关闭地面、增加直升机射程 2100、AP→HEAT、保存重读；兵牌把地面射程从 0 改为 2850 时同步启用目标。测试条目没有写入正式配方。

正式 development/mod/editor_changes.json 的 SHA-256 仍为 7e4712652d1e44207765c217ea065e07496a9b0fde584df108270c00f5472bfe，保留用户已有 BJ212 HJ-8 配置。主服务已升级至 0.2.0，入口仍是 RDDataEditor.cmd。

二进制测试使用已有开发 NDF，写入临时 everything-test.ndfbin，逐对象自动回读；独立验证 12 份语言字典。结果：

```json
{
  "result": "PASS",
  "dictionaries": 12,
  "changes": 124,
  "cannon_range": 3332.99994,
  "cannon_accuracy": 91.000003,
  "cannon_rate": 21.0,
  "rebound_name": "Binary Test Shell",
  "copied_name": "Binary Test Cannon",
  "acceleration": 1234567.0,
  "max_speed": 7654321.0,
  "hellfire_helo_range": 2100.0,
  "hellfire_damage": "KE",
  "game_written": false,
  "release_published": false
}
```

所有对象更改、测试 JSON 和二进制输出均在 development/build 下。没有发布测试包、没有调用控制器切换、没有写游戏安装文件，也没有启动游戏。详情见 development/tools/editor/ARSENAL.md。
