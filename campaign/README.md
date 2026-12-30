# 战役工作目录

[战役设计与验证笔记](../campaign.md) 汇总触发、易帜、直接增援、战术开局与台北地图的证据和待测项。

双击 [RDCampaignEditor.cmd](RDCampaignEditor.cmd) 打开本机战役编辑器。仓库根目录的同名启动器也指向这里。下列命令在仓库根目录运行。

## 从这里继续

### 海峡战役的棋子与库存

[动员、冲绳驻防与南北两线护航](docs/STRAIT_DEFENSE_PLAN.md)更新后共 531 枚棋子，开局 227 枚，预备 304 枚。名称按[棋子编号](story/pawn_names.csv)绑定，购买栏、编制栏和运输形态共用名称。编辑器把行动说明放到名称下方，购买价格独立靠右。

在原有固定节点项目上用 `python -B campaign/tools/strait_defense.py check` 预检，再用 `save` 备份并写入本机项目。生成战役包后用 `candidate` 查候选归档，安装后用 `verify` 核对简繁两套中文词典、实际底座和各形态共享的库存。重复迁移不会重复发船或增援，手工改过的棋子名和母舰会提示核对。

### 战后存档与电脑回合

战斗返回战略地图时，游戏会重新载入棋子的目标列表。[战役构建器](tools/day0_build.py)将每个地块和跟随目标登记到 `TOPO`，并在 `GFX/Everything` 导出独立名称。只写入 `ObjectivesList` 会让旧档留下空引用，导致 131545 在电脑回合解析目标时崩溃。复查时需要从实际战斗返回或重新读档，再点 Next Turn。

[旧档兼容](tools/fleet_adapter.inl)按棋子身份、目标序号和列表长度恢复缺失的目标，不会重建部队或改写存档。日志中的 `UB legacy objective` 类型 2 表示地块，1 表示跟随，0 表示未解析。编辑编制后应同时重建战役数据和插件，保持目标顺序一致。

对仍须等待登陆或动员的编制，在电脑读取目标时临时以驻区为目标，保留原有移动限制和编制表目标。金门战后旧档第一次复测恢复了目标，但 20 支待命部队收到移动指令，超过 6 分钟仍未交回控制。改为驻区待命后，同一战斗的战后副本约 19 秒进入 Day 1，出现第 74 集团军通报。日志记录 22 条动作 38，每次相隔约 0.8 秒。台岛与美军非舰队已经满凝聚力，缺口在 7 支外岛台军、13 支台军舰队和 2 支美军舰队。尚未实测解锁后的行动。测试期间另遇一次战果自动保存异常，重读战后副本时未重现。

增设冲绳驻军前的 224 支开局部队均按各自凝聚力上限出场。除旧档中尚存的 22 支外，蓝方另补齐金门战后已不在场的 4 支，红方补齐 31 支。上述 19 秒是调整前的旧档实测结果，新开局的首轮耗时尚未实测。

### 战略棋子落点

[排布网格](tools/counter_grid.py)保留原版驻区网格原点，单独按地块多边形的面积质心生成可用站位，扣除边界、机场和港口的避让范围。[排布逻辑](tools/counter_grid.h)优先把大型舰艇放在中心，其他棋子向空余方向分散。小岛中心放不下两枚时先尝试分居两侧，再考虑压缩间距。实际驻区、通路和行动力仍由游戏处理。

远离原点、原网格无法识别的落点须连续两次稳定，且位置控制器报告的驻区范围与落点相符。可在游戏日志中检索 `UB distant arrival`。改动网格生成器后须先用当前剧本和驻区表重新生成 `day0_grid.inc`，再运行 `campaign/tools/camera.cmd` 编译并检查。离线排布测试不代替游戏中跨区移动和选中操作的复测。

### 未竟之事的战役选择页

《未竟之事》仍排在《攀登纳罗达峰》下方，现已使用独立战役包，无需先通关其他战役。从 RD0563 升级后请新开一局。旧《未竟之事》存档可留在原目录，实测不在读档列表显示。新版第 0 回合已验证能够保存并从主菜单读回，详见[战役入口对照记录](../development/docs/CAMPAIGN_CHECK.md#修复与读档实测)。

[完整构建](tools/business.py)和[增量同步](tools/sync_strategy.py)都会生成独立入口。若仅更新已经启用且部署记录完整的本机集成版，退出游戏后可分步运行以下命令。第一步只构建并比对归档，第二步备份、安装并同步清单，第三步只读检查。备份和安装记录保存在 `campaign/build/strategic-update/campaign-entry/`。工具不修改玩家档案或存档。

```powershell
python -B campaign/tools/campaign_entry.py build
python -B campaign/tools/campaign_entry.py install
python -B campaign/tools/campaign_entry.py verify
```

[封面编译器](tools/campaign_cover.py)从本机的 `events/封面.png`、`events/内部封面.png` 和四张通报配图生成列表横幅与两套静态预启动画面。已有双语封面的战役可用 `python campaign/tools/sync_strategy.py build` 重新生成，需安装支持 drawtext、WMV2 和 VP8 的 FFmpeg。标题、年份和旗帜随视频加载，正文由游戏从 `maps.dic` 读取。改正文时保留手动换行，中文连续长句会在右边界截断。

战役插件启动时读取游戏文字语言，简中和繁中选用 `Briefing/SC.dat`，其他语言使用英文版。替换后重启游戏，在选择页和 Launch 前分别检查横幅、建筑轮廓、五行正文及四张小图。封面源图、字体和生成资源均留在本机。

### 中英文通报

[通报编译器](tools/briefings.py)读取作者提供的本地原稿 `events/通报文本.txt` 和[英文对白](events/briefings.en.txt)。章节、发言人和回应按钮逐行配对。简体中文直接采用原文，原稿中的条件说明用于分支，回应文字显示在按钮上。繁中菜单下这批对白也使用简体，其他语言使用英文。

本地图片取自 `events/士兵` 和相应的事件目录。根目录的 `2.PNG` 用于发现驻岛美军后开放的 076 编队。修改配图页码时编辑 `PICTURES`，页码从 1 开始，未列出的页只显示人物。原始图片及生成的游戏贴图留在本机。

用 `python campaign/tools/briefings.py build` 构建候选战役。游戏退出后用 `python campaign/tools/sync_strategy.py install` 安装，随后用 `python campaign/tools/briefings.py verify` 回读。离线检查覆盖脚本、字典、资源引用和贴图数据。按钮长文本和连续换图的显示效果仍需游戏内检查。

### 剧本与编制

Show Map 通过战役 `ScenarioAlternative1/ClusterMap` 为 `NdfScripting` 指定的专用贴图包读取底图。将本地纹理只放在公共界面包会导致弹窗没有地图尺寸，旗帜仍然显示。更新单位或购买立绘时应保留 `Pack/CampDyn_UB/NdfScriptingTexturePack_CampDyn.ppk`。

[战术区块分配](tools/battle_layout.py)按同地形的原版战役、遭遇战和本机导入场景选择现成轮廓。沿海图缺少独立入口时，按实际高程和连通海域缩放、平移额外的原版轮廓。各入口保留战略连接、海陆类型和分值。编辑器保存的轮廓、增援点与实战共用，普通构建跳过已有布局。一次性迁移函数 `migrate` 只接受未修改的旧自动布局。修改后须一起导出场景、指挥区空间索引和预览。

[预览地表](tools/battle_surface.py)从所选战场的 TMST 地表纹理和高程生成，海色、浅滩和光照为近似效果。自制沿海地图另读街区建筑轮廓。区块轮廓以战术场景为准，仍由游戏绘制实时阵营旗帜。区名和分值已画入共用贴图，切换语言不会改变它们。原版战役自带的截图含其他地图的区块与箭头，不能按编号直接复用。

2030 年联合利剑剧本从[出场与编制说明](story/strait.md)、[逐棋库存](story/strait_pawns.csv)和[逐单位明细](story/strait_units.csv)开始。下面的候选库保留原编号，出场批次以新清单为准。

| 工作 | 入口 |
| --- | --- |
| 换阵营、侦察、跨区参战、剧情分支和多阵营 | [战役引擎边界与试验](docs/ENGINE_LIMITS.md) · [离线探针](tools/probe_engine.py) |
| 战术战斗中敌军主动撤退 | [AI 撤退条件、点值算法与边界测试](docs/AI_RETREAT.md) |
| 战前预览和战术区块 | [导出战术场景](tools/battle_export.py)时按战略 AREA 编号重建[底图、区块和增援属性](tools/battle_preview.py)。在 `campaign/tools` 运行 `python -m unittest test_battle_export` 可将候选包内全部预览重新绘制并逐张比对。 |
| 战略残骸与剧情增援 | [残骸生成和清理](docs/ENGINE_LIMITS.md#战略残骸的生成与保留时间) · [逐枚增援、镜头与操作限制](docs/ENGINE_LIMITS.md#逐枚增援与剧情镜头) · [增援计时验证](tools/probe_spawn_timing.py) |
| 编辑 unfinished business | [编辑器操作与项目格式](docs/CAMPAIGN_EDITOR.md) · [编辑器源码](tools/campaign_editor.py) · [网页](tools/web/) |
| 战略地图、战略区划、空间索引、开局和回滚 | [构建与实测记录](docs/UNFINISHED_BUSINESS.md) · [构建脚本](tools/business.py) |
| 已移除的两旅测试与战役专用单位 | [历史实测](docs/UNFINISHED_BUSINESS.md#台北空中突击测试) · [隐藏单位与旗帜](tools/taipei.py) |
| 五张原版地图的资源调查、根纹理替换实验 | [美术调查](research/README.md) · [替换验证](research/verify_art_replacement.py) |
| 第二次朝鲜战争的事件、对白、购买、运输与 AI | [事件与支线索引](docs/2nd-korean-war/README.md) · [事件提取](tools/korea_events.py) · [双语读本](tools/korea_guide.py) · [运输分析](tools/transport.py) |

编辑器保存的是设计稿。保存不会更新已安装战役，构建脚本也不会自动把全部设计稿转换为游戏数据。战役工具继续共用仓库的 [地图格式工具](../development/tools/maps/) 与 [原版基线](../development/baseline/)。

## 2030 年剧本编制候选

[参战编制 CSV](story/formations.csv) 供编剧和编组使用。[战役单位与模型索引](story/README.md) 可按编号互查。按 [Brainstorm](../modern%20data/data/brainstorm_2030.json) 的 2030 年背景整理。它独立于编辑器项目和已安装战役。编号用于剧情互引，调整排序时保留原编号。

在表格中筛选「表现形式＝棋子」，再按「剧情层次」逐步放开。首版共 387 条，覆盖 13 个国家或地区。

| 剧情层次 | 新增棋子候选 | 编剧用法 |
| --- | ---: | --- |
| 首发 | 35 | 红方 13、蓝方 22。先验证两岸主线，允许部分守备队固定在本区。 |
| 主线 | 52 | 红方 28、蓝方 24。通过购买、动员和剧情奖惩分批解锁。 |
| 介入 | 19 | 美国 11、日本 7、菲律宾 1。分支分别判定，保留只提供救援的结局。 |
| 扩展 | 32 | 红方 17、美国 8、日本 7。用于较长剧本，按前面已开启的分支取舍。 |
| 外溢 | 0 | 北方危机和欧洲舰队等先保留事件、合编与替换方案。 |

138 条独立棋子候选之外，90 条「备选」用于替换或另开分支，61 条「合编」并入其他单位，78 条「事件」交给剧情处理，20 条「上级」只作编制索引。按旅、师查原型，地面棋子通常只抽一个加强营。支援连、航空中队和舰艇分队可以单列。上级与所辖部队、舰队与抽调护航舰、运输与展开形态都要核对库存，避免重复发兵。

第一条可以试写的支线是巴丹救援。北岛收到图外联络点的求救消息（PH-MV），南岛决定是否开放空运（PH-TOG2）。成功可只结算撤运，另一分支可让 PH-MB10 转为守备棋子，PH-MC30 随营合编。两岛分别记录进度。原型来自[菲律宾军方的分遣队记录](https://www.afp.mil.ph/news/afp-chief-brings-christmas-spirit-to-troops-at-northernmost-military-outpost)和[巴丹救灾报道](https://www.pna.gov.ph/articles/1259608)。求救情节、岛区映射和分支结果均为虚构。

### 资料边界

- 「编制或原型」包括有番号的单位、公开演训编组、单舰和按兵种推演的分队。「上级或参考体系」允许列举演训或任务背景。出处按行给出，二手序列、历史轮换和未具名单位在定稿前复核。演训与救灾记录仅说明当时出现过相应人员、单位或装备。
- 剧本阵营、是否介入、首发顺序、装备替换和能力均为游戏设计提案。七个兵牌池沿用 Brainstorm，台军归 TW。「剧本专用待建」暂留其余剧本单位需求。兵牌参考按阵营和名称匹配，忽略末尾的侦察符号，空白项待选或无需兵牌。匹配成功不代表已经注入或现实列装。

### 五个原版战役的取舍尺度

离线读取原版各战役的 `TModularUnitDescriptor`，统计带有 `BattleGroupUnitList.Deck` 的描述符，再按战役内的卡组引用去重。转换关系另用 [transport.py](tools/transport.py) 读取。下表用于估算编组工作量，不能直接推出开局兵力、同时在场棋子数或引擎上限。

| 战役 | 有卡组的描述符 | 不同卡组引用 | 转换关系 | 其中共用卡组 |
| --- | ---: | ---: | ---: | ---: |
| Crown Jewel | 70 | 66 | 5 | 3 |
| Pusan Pocket | 93 | 86 | 4 | 4 |
| Climb Mount Narodnaia | 153 | 132 | 12 | 10 |
| Bear vs Dragon（proto1） | 178 | 152 | 17 | 16 |
| 第二次朝鲜战争 | 214 | 196 | 18 | 18 |

两岸首发加主线合计 87 个棋子候选，可以先按 Pusan Pocket 的卡组规模做短版。全部分支的 138 个候选在 Climb Mount Narodnaia 与 Bear vs Dragon 的卡组数量之间。实际卡组数取决于共用模板和分支互斥。原版会复用指挥卡组，也有转换前后改变卡组的例子。特战队可参考[飞龙撤离](docs/2nd-korean-war/README.md#飞龙撤离与平壤易手)，完成任务后离场。

## 编辑器当前底图

战略地图和编辑器共用四倍世界坐标，可玩范围约为 11,199,552 × 7,864,320。旧版宽图打开时会等比换算区界、岛间海面、锚点、通路与设施，保存后才写回项目文件。战役底图使用地形晕渲和游戏内动态着色，编辑器保留阵营色预览。镜头、数据来源和回滚步骤见[四倍战略地图](docs/UNFINISHED_BUSINESS.md#四倍战略地图)。

当前模板向东扩展至 127.87°E。福建拆为九市，新竹与嘉义各合并县市，台北、淡水河口、新北西和新北东分别成区。绿岛、兰屿和冲绳沿用巴丹北岛的战区外扩规则。模板共 42 个陆区、23 个海区，陆区之间有 55 条通路，海区之间有 42 条，海陆之间有 46 条。夏威夷是贴太平洋右缘的左半圆形独立机场，关岛是右下角的四分之一圆形独立机场。关岛方向、日本方向和东沙群岛保留海上机场。指定项目和设施操作见[战役编辑器](docs/CAMPAIGN_EDITOR.md)。

已安装 UB 且还在制作遭遇战地图、更新单位时，使用 [sync_strategy.py](tools/sync_strategy.py) 同步编辑器保存的项目。先构建，关闭游戏后再安装和回读。脚本以当前安装清单为基础，保留遭遇战地图和单位覆盖层。单位编号与存档名称不符时会停止。备份位于本机 `campaign/build/strategic-update/`。

```powershell
python -B -X utf8 campaign/tools/sync_strategy.py build
python -B -X utf8 campaign/tools/sync_strategy.py install
python -B -X utf8 campaign/tools/sync_strategy.py verify
```

先按[地图数据准备](docs/UNFINISHED_BUSINESS.md)缓存 Natural Earth 及 Python 依赖。重建模板和预览另需[阿里云 DataV 福建市界](https://geo.datav.aliyun.com/areas_v3/bound/350000_full.json)。已保存的设计稿自带区界和海岸线，直接打开时无需重新下载市界。数据留在本机，下载版本由 `tools/eastern.py` 的 SHA-256 校验。

```powershell
Invoke-WebRequest https://geo.datav.aliyun.com/areas_v3/bound/350000_full.json -OutFile campaign/build/campaign-map-research/350000_full.json
python campaign/tools/preview_sectors.py
python -m unittest discover -s campaign/tools -p "test_*.py"
python campaign/tools/test_ai_ui.py
```

预览脚本从新模板生成 `build/preview-sectors/` 中的无标注底图 `terrain.png`、全区划 `board.png`、缩略图 `overview.png`、福建陆路图 `fujian.png` 和岛屿详图 `islands.png`。预览使用微软雅黑粗体。最后一项浏览器测试使用 Playwright 和 Chrome，工程放在临时目录。

## 早期向东扩展方案对照

在仓库根目录执行 `python campaign/tools/preview_east.py`。结果放在 `campaign/build/preview-east/`，包括无标注底图、带标注全图、缩略预览和东侧局部。脚本使用本机 Natural Earth 陆地数据和现有战役调色，不写入编辑器工程、正式地形或游戏目录。

试稿把东界从东经 124.35° 移至 127.87°，显示约 39% 的冲绳本岛。东经 122.06° 以西保留原投影，东侧仅压缩较宽海域的横向距离。此图不能按统一比例量距。尚未将投影应用到游戏分区、通路、设施或空间索引。

执行 `python campaign/tools/preview_east.py --wide` 可以在相同东界下预览不压缩的版本。画布沿原图经纬度比例向东延伸至 4375 × 3072，输出在 `campaign/build/preview-east/wide/`。同目录的 `comparison.png` 将两种方案按相同高度并排展示，左图压缩海面，右图保留原图比例。

## 本机工作文件

- `projects/unfinished-business.json` 是当前设计稿，`projects/unfinished-business.bak.json` 是上一次保存的版本。
- `build/unfinished-business/` 存放地形、预览、区划和本地战役包。请保留其中的 `order.original` 和 `installed.json`，主包校验与战役回滚会读取它们。
- `build/campaign-map-research/` 保存五张原版地图的提取结果、实验脚本、Natural Earth 缓存和依赖、运输对照及双语读本。
- `backups/` 保存地图缩放前的两份历史快照与迁移前的文件校验值。

这些目录仅在本机保存。游戏目录中的已安装包由加载器管理。

## 检查

```powershell
python -X utf8 campaign/tools/campaign_editor.py --check campaign/projects/unfinished-business.json
python -m unittest discover -s campaign/tools -p "test_*.py"
python -X utf8 campaign/tools/test_ai_ui.py
```

战役包测试需要本机已经生成的预览，浏览器测试需要 Playwright 和 Chrome。测试使用临时设计稿。
