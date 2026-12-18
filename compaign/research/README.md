# 原版战役战略地图调查

以下记录对应早期美术替换实验。后续分区、地图注册、开局脚本和实机验证见 [unfinished business](../docs/UNFINISHED_BUSINESS.md)。

- **早期已离线验证美术提取与局部替换。** 本机已读取五张 CampDyn 地图中的 PNG、TGV 高度／分区资源及分块美术，不能再将其笼统判断为严重加密、无法编辑。
- 第二次朝鲜战争地图的美术实验仅替换 highdef／lowdef 的根颜色纹理，重编码、归档 MD5 与读回像素均通过；其余成员逐字节保留。候选没有安装或启动，未改完整地理、战略区域或连接关系。
- 地图美术／地理、战略移动与区域连接、敌人决策和事件触发分别列为工作，不将复用原有战略逻辑与重画地图混为同一任务。完全导入新地图仍需验证地理与逻辑数据如何对应、注册和加载。
- 本机证据：`compaign/build/campaign-map-research/manifest.json`、`replacement-readback.json`；这些调查产物不随仓库分发。

[美术替换验证脚本](verify_art_replacement.py) 来自 v1.1.0-dev.1 的调查归档。使用本机已提取的贴图，输出到 `compaign/build/campaign-map-research/`。候选地图仅供离线回读。
