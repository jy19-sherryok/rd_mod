# 本地原版基线

`131544/RedDragon_131544.sqlite` 和其他审计导出由本机合法安装的游戏生成，未上传到 Git。所需原版归档的路径与 SHA-256 记录在 `../config/game_sources.json`。

从仓库重新建立本地基线：

```powershell
python -m pip install -r requirements.txt
python development/tools/bootstrap.py --game "D:\SteamLibrary\steamapps\common\Wargame Red Dragon"
```

准备程序只读取游戏，复制经过哈希确认的原版归档到开发目录，再生成单位数据库和界面立绘。如果游戏正在使用本项目的 Mod，会尝试读取控制器已保存的原版备份，不需要为了准备数据切换游戏。
