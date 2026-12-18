# 战役工作目录

双击 [RDCampaignEditor.cmd](RDCampaignEditor.cmd) 打开本机战役编辑器。仓库根目录的同名启动器也指向这里。下列命令在仓库根目录运行。

## 从这里继续

| 工作 | 入口 |
| --- | --- |
| 编辑 unfinished business | [编辑器操作与项目格式](docs/CAMPAIGN_EDITOR.md) · [编辑器源码](tools/campaign_editor.py) · [网页](tools/web/) |
| 战略地图、战略区划、空间索引、开局和回滚 | [构建与实测记录](docs/UNFINISHED_BUSINESS.md) · [构建脚本](tools/business.py) |
| 五张原版地图的资源调查、根纹理替换实验 | [美术调查](research/README.md) · [替换验证](research/verify_art_replacement.py) |
| 第二次朝鲜战争的事件、对白、购买、运输与 AI | [事件与支线索引](docs/2nd-korean-war/README.md) · [事件提取](tools/korea_events.py) · [双语读本](tools/korea_guide.py) · [运输分析](tools/transport.py) |

编辑器保存的是设计稿。保存不会更新已安装战役，构建脚本也不会自动把全部设计稿转换为游戏数据。战役工具继续共用仓库的 [地图格式工具](../development/tools/maps/) 与 [原版基线](../development/baseline/)。

## 编辑器当前底图

当前模板保持原图比例向东扩展到 127.87°E。福建拆为九市，金门、澎湖、宫古岛各为独立战区，西表与石垣合为一区，巴丹北岛与南岛分属两个战区，中间为南部海域。战略层共 38 个陆区、15 个海区和 54 条陆路。新版战役包和编辑器共用这套模板。构建时使用模板，不自动导入后续手动编辑的项目。

先按[地图数据准备](docs/UNFINISHED_BUSINESS.md)缓存 Natural Earth 及 Python 依赖。重建模板和预览另需[阿里云 DataV 福建市界](https://geo.datav.aliyun.com/areas_v3/bound/350000_full.json)。已保存的设计稿自带区界和海岸线，直接打开时无需重新下载市界。数据留在本机，下载版本由 `tools/eastern.py` 的 SHA-256 校验。

```powershell
Invoke-WebRequest https://geo.datav.aliyun.com/areas_v3/bound/350000_full.json -OutFile compaign/build/campaign-map-research/350000_full.json
python compaign/tools/preview_sectors.py
python -m unittest discover -s compaign/tools -p "test_*.py"
python compaign/tools/test_ai_ui.py
```

预览脚本从新模板生成 `build/preview-sectors/` 中的无标注底图 `terrain.png`、全区划 `board.png`、缩略图 `overview.png`、福建陆路图 `fujian.png` 和岛屿详图 `islands.png`。预览使用微软雅黑粗体。最后一项浏览器测试使用 Playwright 和 Chrome，工程放在临时目录。

## 早期向东扩展方案对照

在仓库根目录执行 `python compaign/tools/preview_east.py`。结果放在 `compaign/build/preview-east/`，包括无标注底图、带标注全图、缩略预览和东侧局部。脚本使用本机 Natural Earth 陆地数据和现有战役调色，不写入编辑器工程、正式地形或游戏目录。

试稿把东界从东经 124.35° 移至 127.87°，显示约 39% 的冲绳本岛。东经 122.06° 以西保留原投影，东侧仅压缩较宽海域的横向距离。此图不能按统一比例量距。尚未将投影应用到游戏分区、通路、设施或空间索引。

执行 `python compaign/tools/preview_east.py --wide` 可以在相同东界下预览不压缩的版本。画布沿原图经纬度比例向东延伸至 4375 × 3072，输出在 `compaign/build/preview-east/wide/`。同目录的 `comparison.png` 将两种方案按相同高度并排展示，左图压缩海面，右图保留原图比例。

## 本机工作文件

- `projects/unfinished-business.json` 是当前设计稿，`projects/unfinished-business.bak.json` 是上一次保存的版本。
- `build/unfinished-business/` 存放地形、预览、区划和本地战役包。请保留其中的 `order.original` 和 `installed.json`，主包校验与战役回滚会读取它们。
- `build/campaign-map-research/` 保存五张原版地图的提取结果、实验脚本、Natural Earth 缓存和依赖、运输对照及双语读本。
- `backups/` 保存地图缩放前的两份历史快照与迁移前的文件校验值。

这些目录仅在本机保存。游戏目录中的已安装包由加载器管理。

## 检查

```powershell
python -X utf8 compaign/tools/campaign_editor.py --check compaign/projects/unfinished-business.json
python -m unittest discover -s compaign/tools -p "test_*.py"
python -X utf8 compaign/tools/test_ai_ui.py
```

战役包测试需要本机已经生成的预览，浏览器测试需要 Playwright 和 Chrome。测试使用临时设计稿。
