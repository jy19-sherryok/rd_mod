# 从 Git 仓库建立本地开发环境

仓库保存源码、配方和文档。游戏归档、数据库、解包立绘、图片原件、已下载的软件、控制器本机备份以及玩家发布包没有加入 Git。

## 1. 安装依赖

本项目当前使用 Windows 与 Python 3.11：

```powershell
python -m pip install -r requirements.txt
```

控制器使用 Windows 自带 .NET Framework 的 C# 编译器；编辑器界面不依赖 Node 或 Electron。建模环境独立于数据编辑器，见 [建模工具说明](../tools/modeling/README.md)。

## 2. 准备原版数据

需要拥有当前受支持版本的《战争游戏：红龙》（Steam Build 15652829 / NDF 131544）。

```powershell
python development/tools/bootstrap.py --game "D:\SteamLibrary\steamapps\common\Wargame Red Dragon"
```

准备程序依次寻找已存在的开发源、游戏原版文件和控制器已验证的原版备份，只接受 `development/config/game_sources.json` 列出的 SHA-256。它复制三个归档到 `development/build/source-game/`，生成 `development/baseline/131544/RedDragon_131544.sqlite`，并提取界面立绘。它不会改动游戏安装目录。

如果已准备过，只检查状态：

```powershell
python development/tools/bootstrap.py --check
```

游戏版本不匹配或原版备份缺失时会停止，避免把已修改数据当作原版。

## 3. 当前 Mod 的自定义图片与模型原件

两张图片文件未加入 Git。完整构建现有 Mod 时，需要在 `development/mod/assets/` 准备 `df17.jpg` 和 `ztz100.jpg`；来源与处理记录见该目录中的 [CREDITS.md](../mod/assets/CREDITS.md)。

图片缺失时，编辑器使用解码的原版单位立绘；完整 Mod 构建仍要求配方引用的原始图片存在。无需在 Git 中提交游戏贴图或原始图片。

### 本机模型原件

新建工作区时，从本机备份恢复 `development/build/model-sources/`，保留原目录结构，供模型重建与构建校验使用。清理构建缓存时请保留该目录。新一轮素材放到仓库根目录的 `model resources/`，整理流程见[模型原件的收集与归档](../../model.md#模型原件的收集与归档)。

## 4. 启动、验证与构建

```powershell
py -3.11 development/tools/editor/launch.py
python development/tools/editor/test_editor.py
```

也可双击根目录 `RDDataEditor.cmd`。编辑器写入 `development/mod/editor_changes.json`，保留已有单位和战斗配方。

构建发布包：

```powershell
$env:WGRD_GAME_DIR = (Resolve-Path development/build/source-game).Path
python development/tools/controller/build_release.py
```

结果写入 `release/`。向游戏注入由控制器另行执行，不包含在上述检查中。

## Git 文件边界

| 纳入版本控制 | 保留在本机 |
|---|---|
| Python / C# / 网页源码、启动脚本 | 游戏归档、解包后的模型和贴图 |
| 单位 / 武器 / 编辑器 JSON 与 CSV 配方 | SQLite、自动生成 CSV / 报告、构建缓存 |
| README、数据模型说明、历史 Markdown 记录 | 安装程序、第三方工具、便携应用配置 |
| 依赖、格式、CI 和 Git 配置 | 游戏切换日志、原版备份、可执行玩家包 |

仓库未添加项目源码的开源许可证。第三方来源说明不代表已经获得对其素材或工具的再分发许可。
