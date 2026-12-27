# 战役购买栏立绘

`shop_art.tsv` 每行依次记录键、居中裁剪倍率百分比、原图 SHA-256、报道页、图片地址。分组使用 division/，编制使用 group/，同一编制的不同运输形态共用。当前 39 个分组、168 支编制。按题材选取公开报道图，部分机型使用同类装备或展品示意，不代表照片里就是该编制。原图与归档仅留本地，发布前需单独确认图片授权。

将授权使用的原图按 SHA-256 命名放在 `development/build/card-art/sources` 下。游戏关闭后，分别运行以下命令。

```powershell
python -B -X utf8 campaign/tools/shop_art.py build
python -B -X utf8 campaign/tools/sync_strategy.py install
python -B -X utf8 campaign/tools/shop_art.py verify
python -B -X utf8 campaign/tools/sync_strategy.py verify
```

脚本引用 UI/Components 下导出的战略纹理，图像放进主单位包 commoninterface.ppk 的副本。同步战役时重建引用，同步单位时从新单位包合并已有立绘，避免覆盖单位图标。离线检查会核对引用、加载掩码、尺寸、像素摘要、透明度和重复图片。仍需在新战役中检查分组与单张购买牌的实际显示，尤其是国旗、价格和文字正常但背景透明的情况。
