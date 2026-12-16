# 模型来源核查数据

主报告见 [MODEL_SOURCE_AUDIT.md](../MODEL_SOURCE_AUDIT.md)。日期为 2026-12-11，分发目标是免费非商业红龙 Mod。

- `platform_audit.json`：339 张中美兵牌到模型族、来源、改造需求、分发许可状态的对照。
- `payload_audit.json`：215 个实际引用武器 ID 到视觉/效果组的对照；数据链克隆不重复计模型。
- `sketchfab_search.json`、`workshop_search.json`：公开检索元数据。搜索命中包含无关项，只有人工归入对照表的来源参与统计。
- `sketchfab_selected_details.json`：选定候选的作者、许可、来源标记；没有网格和贴图。
- `*_local_inventory.json`：本机游戏文件名/大小清单，已忽略 Git；不是资产解包。
- `warthunder_datamine_inventory.json`：公开目录路径元数据；递归结果截断，不能独立用于判断资源不存在。
- `VALIDATION.json`：ID 覆盖、去重、输入文件哈希，以及离线验证范围。

`../tools/build_model_audit.py` 只根据本轮整理的元数据生成 JSON 和报告；不会联网下载模型，不操作注入器。它使用本轮名录的位置映射，名录发生变化后应重新核对映射，不直接沿用旧统计。

“找到来源”与“允许随 Mod 分发”是两个字段；免费订阅、Freeware、用户拥有游戏、模型已在本机都不自动消除分发许可要求。许可兼容项也只是候选，尚未完成网格质量、LOD、贴图、转换和游戏内验证。
