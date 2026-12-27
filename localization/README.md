# 《红龙》战役简体中文

在游戏的 Options → Gameplay 中选择文本语言“简体中文”，应用后重启。语音单独设置。原有英文、繁体中文仍可选。停用整个战役模组前请先切回原有语言并应用。

首批翻译包括战役区块、部队、购买分组及编制内的单位、载具和武器。战役工程提供部队名称，购买分组沿用工程生成的中文名。[单位表](campaign_units.tsv)和[武器表](campaign_weapons.tsv)配合[命名规则](../development/tools/localization/campaign_terms.py)处理型号、年份、挂载和职能。新式兵牌的改型也一起覆盖。共享的单位与武器词条在军械库等界面同样生效。事件、任务指令、属性和通用界面继承当前英文词典。

## 构建与校验

在已经同步的战役工程和游戏安装上使用 Python 3.11、项目依赖及 fontTools。简中构建不需要 OpenCC。三个操作独立执行，只有安装步骤需要先退出游戏。

```powershell
python -B -X utf8 -m unittest discover -s development/tools/localization
python -B -X utf8 development/tools/localization/campaign_sc.py build
python -B -X utf8 development/tools/localization/campaign_sc.py install
python -B -X utf8 development/tools/localization/campaign_sc.py verify
```

生成物及事务备份位于本机 `development/build/localization/campaign-sc/`。工具把语言管理器和词典放在已有的 `unfinished_business` 层内。单独追加一层曾令有效版本升至 131546 并在启动时崩溃，已撤销。现有方案维持 131545 和原加载顺序。安装后，`sync_strategy.py` 和 `sync_units.py` 在更新时会从最新英文内容重新生成对应简中词典。若从头重建整个战役包，需重新运行上述简中构建和安装。

本机已实测语言选择、重启保留、Day 0 地图、海陆军购买分组、合成第2旅编成及护卫舰第13支队的 054B 武器卡。其余词条按归档回读和字体码位检查，未逐卡核对布局。以下为早期调查记录，备选方案与清点数字仅对应当时的版本。

## 调查资料

- [人工术语表](terms.csv)保留 25 条候选，按语境区分同名指令。
- 本次调查的[完整对照表](snapshot/reference.csv)、[模组新增词条](snapshot/mod_delta.csv)和[单位及武器名称](snapshot/unit_terms.csv)保存在本机的 `snapshot/`，不随 Git 分发。后续重新清点不会覆盖这批文件。
- [词典清点工具](../development/tools/localization/inventory.py)、[语言注册试验](../development/tools/localization/probe_sc.py)及[回归测试](../development/tools/localization/test_inventory.py)保留在项目工具目录。

本次核对的是 Windows Steam 版，游戏数据版本 131544，当前 Mod 按 `ztz85iia_model_probe`、`unfinished_business` 顺序加载。所有试验在内存与临时目录完成。没有改动安装目录、Steam 选项、存档或运行中的进程。

## 早期备选方案

建议先在测试包里验证独立的 `SC`。语言表能扩展，游戏内选择、重启保留和排版仍需实测。若独立入口不能稳定使用，首版可以将简中做成**可选的繁中覆盖包**。两种路径使用同一套译文。默认英文不变，保留原版和玩家已有的繁中资源。

| 方式 | 数据处理 | 玩家如何使用 | 待验证 |
|---|---|---|---|
| 独立 SC | 文本语言表新增 SC，已有各语言菜单补上“简体中文”，另建 sc 词典目录 | 预期在游戏内选择，英、繁、简可同时存在 | 语言项是否开放、重启是否回退、中文换行和字体路径 |
| 覆盖 TC | 在最终 Mod 之上按需覆盖 tc 词典，无需新增语言项 | 选择繁中并启用简中包，停用包恢复繁中 | 安装顺序、卸载回滚、朋友联机包的版本检查 |

**覆盖方式只省去语言注册与选择的工作。** 两种方案都要翻译新增英文、处理程序拼接文案、核对占位符及测试实际布局。覆盖包要根据相同版本的最终词典生成。直接叠加较早版本的整份 `unites.dic` 可能会丢掉后来新增的单位和武器名。

### 证据与边界

- [Steam 商店语言表](https://store.steampowered.com/app/251060/Wargame_Red_Dragon/?l=english)列出 11 种语言，中文仅有繁中。[Steamworks 语言代码](https://partner.steamgames.com/doc/store/localization/languages)区分 `schinese`、`tchinese`。本地改包不会在游戏的 Steam 属性中新增语言。
- 本机 `WarGame3.exe` 的语言转换分支将 `schinese` 映射到 `SC`，将 `tchinese` 和 `zh` 映射到 `TC`。静态检查还找到按 JPN 或 TC 设置的单独标志，尚未验证它的具体视觉影响。不能据此保证 SC 使用相同的排版。
- `NDF_Win.dat` 中的 `pc/ndf/nonpatchable/misc/localisation.ndfbin` 包含文本管理器 `TLocalisationManager.SupportedLanguages`。原表有 US、FR、ITA、GER、SPA、POL、RU、JPN、TC、KOR、UKR，默认 US。语音是另一张表。游戏选项文件的语言段分 Text 与 Audio。此处只考虑文字。
- `gameoptionsinterface.ndfbin` 有语言选项、列表生成器和 `Localisation::UpdateLanguage`。测试在文本管理器增加一项，保留前 11 项，加入 SC 独立路径和各语言的 `lang.dic` 菜单名。在临时归档重新解析得到 12 项和 331 份 SC 词典。游戏能否挂载这份非补丁区配置，需要在测试安装里确认。
- 覆盖试验只对最终 TC 做 OpenCC 1.1.9 的 `t2s` 转换。5,009 条含汉字，其中 4,299 条发生变化，分布在 23 份词典。只写入有变化的词典即可复现此次字形转换。人工翻译还会增加变化项。例如“兵工廠”自动转换得到“兵工厂”，项目可以另选“军械库”。
- `fonts.ndfbin` 引用了 `48574/Data.dat` 的 `assets/fonts/msjhbd.ttf`。转换稿在 U+3400 至 U+9FFF 范围内有 1,799 个不同汉字，该字体的字符映射表全部覆盖。控件实际选用的字体、小字号、换行、非汉字符号及后续人工新增汉字仍需复核。

## 两字按钮与短字符串

原版 `localisation/interface_ingame.dic` 的 TC 记录中，`UNLOAD` 和 `DISEMBARK` 都是“卸下”。两条记录的 UTF-16LE 有效内容均为 `78 53 0B 4E`，恰好两个字，没有填充空格。`EMBARK` 对应“裝載”。界面绘制时的字符间距另由控件处理。

[自定义按钮代码](../development/tools/runtime/smoke_self/runtime.cpp#L1371)里的 `set_label` 在 UTF-8 转换后遇到长度小于 8 直接返回。舰载直升机的 `"UNLOAD  "` 末尾确实有两个空格。附近的 `set_action_help` 也要核对短标题的传参。

本机游戏构造字符串的函数在 `0x4D7C80` 读取长度和容量。非空时，容量小于 8 就从对象开头的内联缓冲区取字，否则从外部指针取字。现有按钮包装只放外部指针，且把容量填成了长度。直接删除长度检查会使短标签被错误读取。接入中文时可复用[已有的内联短字符串写法](../development/tools/runtime/weapon_targets/airdrop.h#L197)，同时处理按钮、悬浮标题和正文。用长度 0、1、2、7、8 和带计数的文本回归。词表里的中文无需补空格。

## 词表与工作量

按原版各次补丁、加载顺序及各 `mod.json` 声明的 replace 和 append 包推算最终词典。相同路径由最后一份文件提供。未列入清单的旧调试文件不参与统计。这里统计资源记录，无法证明每一条都会在当前玩法里出现。

| 范围 | 条数 | 说明 |
|---|---:|---|
| 原版英繁对照 | 20,135 | 按相对路径和原始 token 配对，排除字符表和完全重复的同键记录 |
| 含当前 Mod | 22,087 | 两边的键均可配对 |
| 相对原版增加 | 1,952 | 1,641 条英繁同文，187 条不同，124 条双空。包括复制的战役脚本 |
| 其中单位及武器 | 1,617 | 全部英繁同文。保留空格、大小写和标签，合并完全相同的文本后有 850 组 |

1. [人工术语表](terms.csv)用稳定语义键配合场景，列出英文、繁中、简中及备注。`review` 是候选，`keep` 表示建议保留缩写，`approved` 表示已审定。当前没有把候选自动写回游戏。
2. 资源键使用不含语言的相对路径和 8 字节 token。CSV 的 `0x` 后是文件中的字节顺序。相同英文不能充当唯一键。例如同一份局内词典里的 `STRENGTH`，`0x9217610fe7750000` 表示耐久值，`0x9217610fe7751e00` 表示兵力。重新生成的地图内部路径另需关联稳定的地图或地块 ID。
3. 审校时先确认共用的型号、年份和标签，再处理职能、步兵班名、菜单和长提示。保留前导空格、换行、`#3vs3`、`#lower{...}`、`%1`、`EW30%` 等格式。分开管理简中和繁中。原 TC 中既有简体地名也有英文，自动繁转简只生成草稿。
4. 接入构建时建议另存经审定的逐键译文及 `source_sha256`。该摘要覆盖当前英繁原文，变化时重新审核。按语言优先取逐键定稿，其次采用明确绑定的术语，缺译时保留当前基底。写入后按文件更新字形清单并回读。当前[发布工具](../development/tools/controller/build_release.py)已有逐语言武器名和字形补充逻辑。
5. [空降与登陆待命](../development/tools/runtime/air_command/panel.h#L106)、齐射、烟幕、工兵等运行时按钮使用程序字符串，不在词典数字内。应为这些字符串单独分配语义键。使用 TC 覆盖时，运行时需要同时读取“是否启用简中包”，仅检测 TC 无法区分两种中文。

## 离线复现

以下命令从仓库根目录运行，`$game` 指向游戏安装目录。普通清点和回归测试只需要 Python。转换草稿与临时归档试验另需 OpenCC 和 fontTools，依赖仅放本地构建目录。

```powershell
python -B development/tools/localization/test_inventory.py
python -B development/tools/localization/inventory.py "$game"
python -m pip install -t development/build/localization/vendor OpenCC==1.1.9 fonttools
$env:PYTHONPATH = (Resolve-Path development/build/localization/vendor).Path
python -B development/tools/localization/inventory.py "$game" --draft
python -B development/tools/localization/probe_sc.py "$game"
```

清点工具会重建 `development/build/localization/` 内的 `reference.csv`、`mod_delta.csv`、`unit_terms.csv`。这些是本地参考文件，人工定稿请分开保存。无 `--draft` 时简中草稿列留空。按 UTF-8 文本导入，文本列保持原样。临时试验在退出时清理归档。两项工具都不会更新游戏。

军械库、组卡、局内按钮和长段落的完整排版检查仍待后续批次进行。
