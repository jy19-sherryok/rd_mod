# v1.0.0 自动检查记录

2026-12-09。本次检查只构建本地产物、读取游戏文件或使用临时测试目录，没有启动游戏或安装新候选。

| 检查 | 命令或入口 | 结果 |
|---|---|---|
| 原版构建源与目录 | `python development/tools/bootstrap.py --check` | 3 份原版归档与目录数据库通过 |
| Python 语法 | `python -m compileall -q development/tools development/archive "modern data/tools"` | 通过，含救回的历史脚本 |
| JavaScript 语法 | `node --check` 检查编辑器 `app.js` 和 `weapon_editor.js` | 通过 |
| 编辑器回归 | `python development/tools/editor/test_editor.py` | 12 项全部通过 |
| 控制器回归 | C# 编译并执行 `development/tools/controller/tests/RestoreRegression.cs` | 恢复、备份、旧包、便携状态及模型加载器回归通过 |
| FPV 控制与原生适配 | `development/tools/runtime/fpv/test.cmd` | 生命周期、命令、碰撞、库存及原生适配编译通过 |
| 导弹弹道与重选 | `development/tools/runtime/missile/test.cmd` | HJ-9/HJ-8 弹道、顶甲资格、一次重选及几何/身份边界通过 |
| 导弹事务回滚 | `python development/tools/runtime/missile/test_deployment.py` | 临时文件安装/还原及第二文件故障回滚通过 |
| 主动烟雾 | `development/tools/runtime/smoke_self/test.cmd` | 库存、冷却、归属、失败与重入等通过 |
| 实际运行时编译 | `build-capture.cmd fpv` 和 `build-capture.cmd missile` | 两种 DLL 均构建成功；没有复制到游戏目录 |
| 现代武器草案 | `python "modern data/tools/weapon_check.py"` | 26 条武器与 26 条挂载读取及伤害计算通过 |
| 现代伤害阈值 | `python "modern data/tools/combat_math.py"` | KE/HEAT 全矩阵一致、两条阈值通过；生成表保持原字节 |
| 归档启动器 | `python development/tools/model_probe/archive/run_session.py reports.py` | 只读历史报告可读取，未连接 Toolkit |
| 原始文件保全 | `file-catalog.json` 逐项 SHA-256 回读 | 整理前 108 份文件及另救回 138 份源码全部一致 |
| 游戏与外部状态 | `audit_local_state.py` | 694 个游戏文件、616 个 Saved Games 文件、3 个旧控制器文件登记；13 项加载器哈希匹配，无读取错误 |

编辑器初次回归发现 2 项旧断言仍引用已在 FPV 里程碑移除的直射烟雾武器。修正测试为当前四挂载及同轴机枪移除后，12 项全部通过；产品代码与游戏参数未因此改变。

自动检查不替代游戏验收。已知失败、未验收候选和当前磁盘安装与源码候选的区别见 [阶段说明](RELEASE.md)。
