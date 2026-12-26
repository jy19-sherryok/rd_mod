# 舰载武器与补给 0.55.4

## 发射单元与弹数

公开资料用于确定发射单元数量。表内混装是战役设定。按每个发射通道的真实库存槽计算，弹数等于库存轮数乘每轮弹数。中国舰的两组反舰架分开记账。舰空弹保留现有型号和射程，包括用 HQ-7 表示的中国舰空弹。

| 舰艇 | 垂发单元 | 防空弹 | 反舰弹或对陆弹 | 近防炮对弹射程（游戏米） |
|---|---:|---:|---|---:|
| 056A | 0 | 沿用现有炮防 | 外置 4 | 2,100 |
| 054A / B | 32 | 32 | 外置 8 | 2,450 / 2,625 |
| 052C | 48 | 48 | 外置 8 | 2,800 |
| 052D / DL | 64 | 48 | 16 枚 YJ-18A | 3,150 |
| 055 | 112 | 88 | 24 枚 YJ-18A | 3,500 |
| 伯克 IIA / III | 96 | 80 | 16 枚反舰型 SM-6 | 3,150 / 3,500 |
| 提康德罗加 | 122 | 112 | 外置鱼叉 8，另预留 10 个垂发单元 | 3,150 |
| 朱姆沃尔特 | 80 | 48 枚 SM-2 和 32 枚 ESSM | 24 枚战斧，对陆 | 2,800 |
| 071 / 072 | 0 | 沿用现有炮防 | 无 | 2,100 / 1,750 |

056A 采用原版现代级四个 AK-630 射界、独立库存、命中表和节奏。四通道复用两个特效点，模型保持原样。原有主炮仍可拦截。保留独立级的 11 发近防弹和 8 发 NSM、圣安东尼奥的 42 发近防弹。朱姆沃尔特的 ESSM 按每单元 4 发设定。

056A 的现实配置含独立近程防空弹发射架。本轮只调整已有导弹槽，未在游戏中额外增加该发射架。原版历史舰船保留原有弹量。

中国舰容量参考 [056](https://www.navalnews.com/naval-news/2021/12/china-transferring-navy-type-056-corvettes-to-the-coast-guard/)、[054 系列](https://www.navalnews.com/naval-news/2023/08/first-new-type-054b-frigate-for-chinese-navy-launched-in-shanghai/)、[052C](https://odin.t2com.army.mil/WEG/Asset/Type_052C_Class_%28Luyang_II_Class%29_Chinese_Destroyer)、[052D](https://www.navalnews.com/naval-news/2022/08/five-type-052d-destroyers-under-construction-in-china/) 和 [055](https://www.navalnews.com/naval-news/2022/01/plan-in-motion-chinese-navys-massive-ship-commissionings-in-2021/)。

美舰容量参考美国海军的[伯克级资料](https://www.surfpac.navy.mil/Warships/By-Class/US-Navy-Destroyer-Ship-Class-DDG/)、[巡洋舰资料](https://www.doncio.navy.mil/CHIPS/ArticleDetails.aspx?ID=7336)、[朱姆沃尔特交付说明](https://www.navy.mil/Press-Office/Press-Releases/display-pressreleases/Article/2257132/us-navy-accepts-delivery-of-future-uss-zumwalt-ddg-1000/)和 [ESSM 装填说明](https://www.secnav.navy.mil/fmc/fmb/Documents/16pres/WPN_BOOK.PDF#page=179)。

## 近防与分配

YJ-18A 沿用 YJ-82 外观、制导、伤害和垂直出射流程。独立运动描述符的速度上限为 208000，加速度为 52000，原弹为 156000 和 26000。这里使用引擎单位，不推算真实马赫数。战斧脱离制导炸弹的共享目标分类，保留原生制导和电子干扰判定。

近防允许 SEAD、ATGM、反舰弹和巡航弹。自动选敌优先防御瞄准自己的 SEAD，其次是其他瞄准自己的弹丸，再依次考虑直升机、固定翼、其他单位和其他弹丸。仅指定地面坐标的巡航弹处于最后一档。同档优先未被友方其他炮塔、在途拦截弹或本模拟步的预选占用的目标。仍需通过射界、视野、剩余弹药与可用性检测，不强制覆盖手动命令。

## 主动烟雾与补给

大型舰每舰 8 次，冷却 15 秒。库存槽 28 每次消耗一份，补充单次按 4 发 M185 的 155 毫米高爆弹计，原始补给值为 4 × 240。小艇维持原配置。071 的购买和实战形态各有四座 AK-630。

903A、约翰·刘易斯和磐石采用复制的 MUNA 补给模块，保留海上移动类别、无需展开的设置和补给优先级。供油、维修、弹药、物资每秒供给量与对应支出一起放大十倍，作用半径不变。每个模拟步结束时按舰体标识恢复原生 15000 点周转库存。界面可显示有限数值，同一步内仍受周转库存与接收方限制。

## 离线试验

`probe_naval.py` 只在内存中为 055 和伯克 III 各拆出四个独立的单发防空通道，分别按每通道 22 发和 20 发计。优先一目标一发，只有剩余通道才能补第二发，限制按单舰同目标在途数计算。要接入实战还需同步跟踪发射和失效事件，并检查实际发射时的并发、手动齐射和共用特效。试验不参与游戏安装。

归档回读和规则测试无法证明实战拦截率、烟雾按钮、航行中补给或四通道并发。实战复核需使用新对局，分别观察同向多弹、单一目标、烟雾耗尽后补充以及供受双方持续航行。
