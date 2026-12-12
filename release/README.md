# 红龙 Mod 发布包

当前完整私人测试包为 `dist/RD_Mod_0.22.3_Integrated_Test.zip`，解压后使用 `打开Mod控制器.cmd`。完整内容及旧包丢失后的恢复流程见 [当前分发包说明](../development/docs/FRIEND_TEST_PACKAGE.md)。本目录保留数据层构建基线和本机开发控制器，不能单独作为完整0.22.3整合包分发。

本目录是构建后的玩家文件：控制器、差分、清单和图片署名。Git 只保留本说明。

## 玩家安装（三步）

1. 解压到任意位置，确认红龙已经退出。
2. 双击 `RDController.exe`。
3. 确认窗口显示的游戏路径，点 **启用 Mod**。

想回到原版：再双击 `RDController.exe`，点 **恢复原版**。

- 首次启用会自动备份原版文件；备份和切换记录保存在解压目录上一级的 `controller-data/`。
- 切换前必须关闭游戏；游戏版本需为 Steam Build `15652829` / NDF `131544`。
- 不要解压进游戏目录，也不需要管理员权限（Steam 库目录可写即可）。
- 杀毒软件可能对未签名 exe 误报；程序只读写发布清单里的游戏文件，可加白名单。

## 构建（开发者）

在数据编辑器中点击"构建发布包"，或执行：

```powershell
$env:WGRD_GAME_DIR = (Resolve-Path development/build/source-game).Path
python development/tools/controller/build_release.py
```

生成 `RDController.exe`、差分文件、`manifest.xml`、`changes.csv` 和所需来源说明。分发时保留完整构建结果；无需把 `development/`、游戏原始归档、Blender 或模型工具放入玩家包。

构建不会向游戏注入修改。实际启用 / 恢复由控制器执行并记录。

控制器将备份和切换记录保存到上一级 `controller-data/`，双击与后台共用，不受 AppData 重定向影响。该目录保留在本地，不随玩家包分发。窗口提供"修复原版备份"和"启动诊断"；修复只接收哈希完全匹配的原版源，不改游戏文件。

分发与依赖预算见 [分发设计](../development/docs/DISTRIBUTION.md)。
