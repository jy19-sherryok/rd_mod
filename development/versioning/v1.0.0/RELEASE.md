# v1.0.0 — 统一 master 重大阶段稳定基线

日期：2026-12-09（America/Edmonton）。版本文件：根目录 `VERSION`。分支：`master`。版本标签：`v1.0.0`。

## 阶段成果

本次将控制器、数据编辑器、Smoke Self、猎人 FPV、模型制作与修整、HJ-9/HJ-8 候选机制、现代单位数据设计和历史调查统一保存到 `master`，建立可追溯的开发基线。

稳定标记指本次整理、合并和自动检查通过的源码归档基线。已知游戏内失败与未验收候选继续明确记录，不将版本标记当作全功能游戏稳定性证明。本次版本整理不启动游戏，不向游戏重新安装候选，也不更改玩家存档。

## 功能分类

| 分类 | 内容 | 权威入口 |
|---|---|---|
| 控制器与编辑器 | 原版恢复、配方编辑、武器与弹药库、差分发布、回滚 | `development/tools/controller/`、`development/tools/editor/` |
| 主动烟雾 | 独立 Smoke Self 按钮、库存、冷却与原生反馈 | `development/tools/runtime/smoke_self/` |
| 猎人 FPV | 原生单位控制、锁定爬升、HE/HEAT 俯冲、显示同步、地形跟随、暂停与武器开关联动 | 根目录 `fpv.md`、`development/tools/runtime/fpv/` |
| 导弹候选 | WZ-550 HJ-9、Z-9A HJ-8 射后不理、高抛、条件顶甲、每枚一次目标重选 | 根目录 `missile.md`、`development/tools/runtime/missile/` |
| 模型制作与修整 | 852A/M1、ZTZ-99A、ZTZ-100、ZTQ-15、J-20、立绘、枢轴与编队修正 | 根目录 `model.md`、`tank_model_creation.md`、模型工具 README |
| 单位源定义 | 从被忽略 Toolkit 工作区保存的 11 份手写 `.wsd` | `development/mod/model_sources/` |
| 现代数据设计 | 中美俄 378 台单位名册及分类、价格、机动、防护、传感、武器草案 | `modern data/README.md` |
| 历史调查 | 原始 Toolkit 会话、失败记录、构建目录内救回的手写源码 | `development/tools/model_probe/archive/`、`development/archive/local-investigations/` |

## 文件整理与保全

- 整理前的 106 个未追踪文件和 2 个已跟踪修改全部纳入分类清单。
- 一次性 Toolkit 会话与报告单独归档，可复用模型脚本保留原路径以保持导入关系。
- 从忽略目录另行救回 138 份源码与单位定义。每项均记录原路径、归档路径、大小与原始 SHA-256。
- 不删除任何原始构建产物、外部部署或分支。
- `file-catalog.json` 用于验证原始归档内容；后续正常编辑的文件以 Git 提交历史为准。

## 分支来源

| 来源 | 整理前提交 | 纳入内容 |
|---|---|---|
| `origin/main` | `d3daa69` | 控制器、编辑器、烟雾及 FPV 基础与显示平滑记录 |
| 本地 `main` | `e1d8bc2` | 4 个 HJ-9/HJ-8 开发提交与最新 FPV 修复 |
| `fpv-motion-fix` / `origin/fpv-motion-fix` | `72c86de` | 独立保存的 FPV 运动修复提交 |

`master` 从本地 `main` 建立，并通过正式 merge 纳入 `fpv-motion-fix`。两份 FPV 修复的 FPV 目录及文档相同，导弹代码保留。原分支保留供历史追溯，本地与 GitHub 的同名分支分别同步。

## 外部目录与本机状态

完整审计见 [external-state.json](external-state.json)。

- `game-files.csv`：游戏主目录逐文件 SHA-256，覆盖原版数据、加载器、全部安装 Mod、运行日志和崩溃转储。
- `local-artifacts.csv`：仓库忽略产物的逐文件目录、大小与时间；文本和源码（不超过 8 MiB）另计算 SHA-256。大体积缓存与备份只登记元数据，不声称逐字节云备份。
- `saved_game-files.csv`：游戏相关 Saved Games 目录的哈希记录，仅登记文件状态，不上传存档内容。
- `legacy_controller-files.csv`：旧 AppData 控制器目录存在时登记其文件状态。
- 加载器检查逐项比对实际文件与 `model-loader.xml`；原版归档只对已有可信基线的三个文件判断是否改变，其他原版文件没有官方基线，不能据此声称从未被修改。

当前游戏实际加载 `ztz85iia_model_probe`。旧导弹部署记录中部分哈希已被后续 FPV 安装覆盖；本版本保留导弹源码候选，不能以旧记录的 `installed` 字样认定磁盘仍运行导弹候选。以实际哈希和加载器检查为准。

本轮实际核对：游戏目录 694 个文件全部计算 SHA-256；加载器登记的 13 项文件全部匹配。游戏原版目录中三个已知归档均已修改，且逐项匹配旧控制器 0.4.2 发布清单，属于已登记修改。另记录 Saved Games 下 616 个存档/回放/配置文件与旧 AppData 控制器目录的 3 个文件。小型部署配置和历史安装状态保存在 `configuration/`，用于解释哈希及回退来源。

GitHub 同步源码、文档、单位源定义及上述审计记录。商业游戏归档、第三方软件、缓存、完整备份、模型源二进制和本机凭据仍留在本机。清单用于追溯和比对，不替代二进制备份，也不能仅凭 Git clone 还原全部本机内容。

重新审计（只读游戏与本机文件，写入指定报告目录）：

```powershell
python development/tools/versioning/audit_local_state.py --out development/build/versioning/recheck
```

## 验证与已知边界

本次自动检查的命令和结果见 [VALIDATION.md](VALIDATION.md)。本次修正编辑器两个过时回归断言：旧测试仍期待已移除的直射烟雾挂载，现改为核对当前四挂载与实际可移除的同轴机枪；没有因此恢复旧烟雾武器或改变游戏参数。

保留以下验收边界：

- FPV 平地 T 攻击、普通飞行暂停/恢复、地形跟随与武器开关已有通过记录；山坡 T 攻击仍有载荷未提交失败，已提交俯冲中断、联机与回放未覆盖。
- HJ-9/HJ-8 最新弹道、一次目标重选和失控回退仍待游戏内验收。
- J-20 军械库注册、对局调用、展示中心和背景残留已有用户通过记录；机体/起落架间隙修正已安装，仍待用户验收。
- 模型 LOD、阴影及独立损毁网格仍有完善空间，历史归档内还包含已放弃诊断候选。

此前功能的详细成功、失败和用户反馈保留在 `fpv.md`、`missile.md`、`model.md` 和 `development/logs/`，不在本次归档中改写历史结论。
