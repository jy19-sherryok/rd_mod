# 开发约定

开发源码、Mod 配方和调查文档保存在 Git。游戏原始归档、解包资源、审计数据库、第三方软件、本机状态、完整备份及生成的玩家包保留在本机。

## 环境与本地检查

使用 Windows、Python 3.11、Pillow 和系统 .NET Framework C# 编译器。运行环境准备与资源边界见 [本地准备](development/docs/SETUP.md)。

```powershell
python development/tools/bootstrap.py --check
python development/tools/editor/test_editor.py
```

编辑器测试需要本机基线，使用临时文件验证数据隔离和发布流程。CI 不包含商业游戏资产，只检查 Python / JavaScript 语法与控制器的临时文件回归。

## 修改与提交

1. 功能代码放在 `development/tools/`，数值和名称配方放在 `development/mod/`。
2. 保留原版基线验证、回读验证、共享对象隔离和切换回滚机制。
3. 完成一个功能后提交代码、必要测试和说明；提交信息说明修改的具体行为。
4. 提交前检查 `git diff --cached --stat` 和 `git status --short`，不要强制加入已忽略的游戏资源、软件安装包或本机凭据。
5. 构建、向游戏注入和启动游戏分别执行。普通开发检查不启动游戏，也不自动恢复或启用 Mod。

第三方模型、贴图和工具分别记录来源；获取授权前不将这些文件加入仓库。
