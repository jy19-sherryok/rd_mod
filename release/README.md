# 玩家发布包

此目录用于构建后的玩家文件，Git 只保留本说明。

完成本地资源准备后，在数据编辑器中点击“构建发布包”，或执行：

```powershell
$env:WGRD_GAME_DIR = (Resolve-Path development/build/source-game).Path
python development/tools/controller/build_release.py
```

生成 `RDController.exe`、差分文件、`manifest.xml`、`changes.csv` 和所需来源说明。分发时保留完整构建结果；无需把 `development/`、游戏原始归档、Blender 或模型工具放入玩家包。

构建不会向游戏注入修改。实际启用 / 恢复由控制器执行并记录。
