# 本地建模工具

所有工具放在开发目录，未加入 `release/`，也未向红龙安装目录写入加载器。

| 入口 | 版本 / 状态 |
|---|---|
| [Blender.cmd](Blender.cmd) | Blender 4.5.17 LTS，便携配置；后台启动检查通过 |
| WARNO Importer | 1.7.0，已安装到上述 Blender 并启用；插件加载检查通过 |
| [WGRD-Toolkit.cmd](WGRD-Toolkit.cmd) | WGRD Mod Toolkit 0.13.6，已创建独立工作区并导入 M1 样例；当前为离线试验 |
| `downloads/version.dll` | WRG-Patcher 3.0.0，仅准备文件；尚未部署至红龙 |

WARNO 已通过 Steam 安装到 `D:\SteamLibrary\steamapps\common\WARNO`，Steam 已显示“开始游戏”。安装 Build 为 `26779245`，日志确认更新正常完成。未启动任何游戏。安装状态记录见 `installation-status.json`。

Blender 配置目录：`blender-profile/`。插件源文件、配套 moddingSuite 和缓存目录：`warno-importer-1.7.0/`。`config.json` 已填写本机 WARNO、红龙路径，并关闭自动安装 Python 依赖；发行包自带 Python 3.11 依赖。系统已存在 .NET Desktop Runtime 9.0.3，无需重复安装。

安装包全部经过 SHA-256 校验。Blender 校验清单位于 `downloads/blender-4.5.17.sha256`；其他发布包的来源、版本、大小和 SHA-256 位于 `downloads/verified-packages.json`。未运行附带的 `install.bat` 或运行库安装程序。

## 模型适配路线

1. 先使用 WARNO 自带 `Mods/ExampleAssets/Meshes` 中的 Blender / FBX 示例，验证可编辑场景结构。
2. 使用 WARNO Importer 提取本体或工坊资产。工坊发布包可能只包含编译后资源，需要逐项核实；获取作者提供的源文件可以减少提取修复。
3. 在 Blender 中适配红龙的尺寸、坐标、炮塔 / 炮管节点、发射挂点、UV、材质和 LOD。
4. 使用 WGRD Mod Toolkit 导入 FBX、检查模型 / 绑定 / 材质并构建资源包。
5. 若采用该工具的加载方案，控制器还需要支持 WRG-Patcher、`mods/` 和加载顺序文件的备份、启用与恢复；现有三个数据文件的差分切换尚未包含这些资源。

工具文档已经描述 FBX 导入和重打包；本机尚未验证 WARNO 模型在红龙内运行。WARNO 的模型、贴图和节点需要转换，其单位技能和战斗逻辑不会随模型导入。

现有 ZTZ-100 的原版模型沿用 Type_85_III，主炮塔节点为 `Tourelle_01`，炮管俯仰节点为 `Axe_Canon_01`。模型节点、外观操作器和玩法中的炮塔 / 武器挂载必须分别对接。

工坊候选为 Death Or Dishonor（3395350736）；其页面描述列出多种现代中国装备并提及 ZTZ-100，但具体模型是否独立、是否适合作为本项目素材仍待文件检查。若资源不适用，可采用可编辑的低面数 FBX / Blender 车辆素材，或制作车体、炮塔、炮管、履带分别建模的自有模型，再复用红龙既有绑定模板。

## 来源

- Blender 官方发行目录：https://download.blender.org/release/Blender4.5/
- WARNO Importer：https://github.com/kilivan4iK/warno-blender-plugin/releases/tag/1.7.0
- WGRD Mod Toolkit：https://github.com/BlackTeaRemos/WGRD-Mod-Toolkit/releases/tag/v0.13.6
- 模型导入说明：https://blacktearemos.github.io/WGRD-Mod-Toolkit/tutorials/visuals/export-model/
- WRG-Patcher：https://github.com/BlackTeaRemos/WRG-Patcher
- 工坊候选：https://steamcommunity.com/sharedfiles/filedetails/?id=3395350736

Toolkit 允许使用官方程序制作 Mod，其工具本身采用自定义许可，不能直接打包进我们开发的编辑器；模型作者、游戏资产和其他素材的授权另行记录。

## 85-IIA 最小换模进展（2026-12-06）

已将 WARNO 官方 M1 样例导入独立的 ZTZ-85-IIA 兵牌源定义，并完成带纹理预览和 FBX 回读。坐标轴、整车朝向、游戏比例、特效和动画仍需适配；未打包安装或启动游戏。试验脚本、路径、绑定位置和限制见 [model_probe/README.md](../model_probe/README.md)。
