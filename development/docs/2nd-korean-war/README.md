# 《第二次朝鲜战争》事件与支线设计参考

**按游玩时看到的名字查事件。** 蓝方是原战役玩家，红方是电脑，和 unfinished business 相反。下文含全部结局。点击蓝色的 **D 编号和提要** 可以看这一段的游戏繁中、英文原文和按钮。提要由我们编写，D389 对应脚本里的 `IR_389`。箭头表示对白接续，顿号分开的独立弹窗按脚本列表排列，实际显示次序可能不同。

**本机完整读本**　[逐段对白](../../build/campaign-map-research/2nd-korean-war/README.md#逐段对白) · [地图地名](../../build/campaign-map-research/2nd-korean-war/README.md#地图地名) · [编制索引](../../build/campaign-map-research/2nd-korean-war/README.md#编制索引) · [蓝方购买池](../../build/campaign-map-research/2nd-korean-war/README.md#蓝方购买池) · [红方购买池](../../build/campaign-map-research/2nd-korean-war/README.md#红方购买池) · [蓝方开局编制](../../build/campaign-map-research/2nd-korean-war/README.md#蓝方开局编制) · [红方开局编制](../../build/campaign-map-research/2nd-korean-war/README.md#红方开局编制) · [预购表](../../build/campaign-map-research/2nd-korean-war/README.md#预购表) · [运输对照](../../build/campaign-map-research/2nd-korean-war/README.md#运输对照)

原版文本仅在本机生成。若上方链接打不开，在仓库根目录运行 `python development/tools/campaign/korea_guide.py`。没有原版文件也可以直接阅读下文的全部 82 段提要。

## 飞龙撤离与平壤易手

**蓝方先拿下平壤，飞龙再进去，最后回沈阳，仍然符合撤离成功条件。** 这里的“成功”指中方撤离成功，蓝方拦截失败。游戏检查的是 'Flying Dragon' Spec. Unit（`SKW_CHI_Heli3`）的位置。它刚生成时位于沈阳不算返程，必须先被检测到进入平壤。

| 你在地图上看到的情况 | 对白和脚本判定 |
|---|---|
| 蓝方控制甕津 Ongjin、開城 Kaesong、元山 Wonsan 任一 | 570 等蓝方结束回合，第一批编制在瀋陽 Shenyang 出场，[D395 侦察报告发现大批中国飞机](../../build/campaign-map-research/2nd-korean-war/README.md#d395) |
| 再等 1 回合 | 第二批出场后，563 在瀋陽生成 **'Flying Dragon' Spec. Unit**，[D394 中方派直升机撤离平壤高官](../../build/campaign-map-research/2nd-korean-war/README.md#d394)。随后 531 开始同时监听以下两条分支 |
| 飞龙先到平壤 Pyongyang，后到瀋陽 Shenyang | 476 依次检查两个位置，[D389 撤离成功，金日成及随行人员已获中国保护](../../build/campaign-map-research/2nd-korean-war/README.md#d389) |
| 在完成上述行程前飞龙被摧毁 | 477 触发 [D392 特遣队被歼灭，撤离失败](../../build/campaign-map-research/2nd-korean-war/README.md#d392)。在平壤出现过也可能走到这一支 |
| 红方不再控制平壤 | 524 单独触发 [D362 中国抗议蓝军出现在平壤](../../build/campaign-map-research/2nd-korean-war/README.md#d362) |
| 蓝方控制平壤 | 466 单独触发 [D360 夺下平壤，接下来要看中苏反应](../../build/campaign-map-research/2nd-korean-war/README.md#d360) |

因此“夺下平壤”和“撤离成功”能在同一局先后发生。476 用两次 `ConditionIsPawnInSector`，没有要求红方占领平壤，也没有装载乘客或停留一整回合的检查。仅飞越区块是否能被检测到、交战时能否顺利离开，仍要实测。若战役已提前结算，后续对白自然看不到。

**为什么大胜时又说他在山里？** 对照下文青岛线和清津线的第一句。两条大胜线都会说情报部门认为金日成藏在山中。531 两个分支的直接结果只有对白，没有改写终局判断或加政治点的动作。两段剧情可能互相矛盾。

## 目标与结局

### 三次地图任务变化

- **南部三港**是釜山 Busan、麗水 Yeosu、木浦 Mokpo。
- **南韩全境**共 11 区，含三港及首爾 Seoul、春川 Chuncheon、束草 Sokcho、大田 Daejeon、原州 Wonju、光州 Gwangju、大邱 Daegu、盈德 Yeongdeok。脚本里的 `Daejon` 和 `Wongju` 在地图上显示为 Daejeon 和 Wonju。
- **全胜目标**共 14 区，在南韩全境上加平壤 Pyongyang、青島 Qingdao、清津 Chongjin。

| 阶段 | 玩家看到的任务 | 节点 |
|---|---|---|
| T0 | 三港同时挂主目标 **佔領其中一個防衛區 / Hold one of these sectors** | 512，P1 |
| T5 | 首爾挂主目标 **拯救整個南韓 / Free all of South Korea**，三港原文字降为次目标 | 511，P2 和 P1 |
| 回合比较类型 4 对 5 成立，再等蓝方控制南韩全境 | 撤下首爾和三港旧标签。平壤为主目标，清津、青島为次目标，三地文字都是 **22回合前佔領 / Take before turn 22** | 510，P3 和 S3 |

577 与第三阶段使用相同的等待条件，剧情依次为 [D572 最后一支队伍退向临津阁桥](../../build/campaign-map-research/2nd-korean-war/README.md#d572) → [D565 南韩自由了，代价惨重](../../build/campaign-map-research/2nd-korean-war/README.md#d565) → [D536 白宫决定推翻金日成政权](../../build/campaign-map-research/2nd-korean-war/README.md#d536) → [D484 新任务点名平壤、清津和青岛](../../build/campaign-map-research/2nd-korean-war/README.md#d484) → [D404 中苏介入风险与最后的鼓励](../../build/campaign-map-research/2nd-korean-war/README.md#d404)。

### 七条结局对白

584 同时等待提前胜利、提前失败和到期判定。前两条可以抢先结束。若 583 的相对等待先完成，再从上到下判定其余五行。**地图和倒计时写第 22 回合**，脚本 583 的等待参数为 23，开局标为 T0。不要把等待值直接当成界面显示的截止回合。

| 判定与节点 | 结局名 | 结算前的三段对白 |
|---|---|---|
| 提前 · 蓝方拿齐全胜目标 14 区，551 | **TOTAL VICTORY** 完全勝利 | [D513 全面胜利，三个政权受到冲击](../../build/campaign-map-research/2nd-korean-war/README.md#d513) → [D452 北京急于谈判移交青岛港](../../build/campaign-map-research/2nd-korean-war/README.md#d452) → [D337 戈巴契夫和叶利钦获释](../../build/campaign-map-research/2nd-korean-war/README.md#d337) |
| 提前 · 红方同时控制南部三港，552 | **TOTAL DEFEAT** 完全挫敗 | [D514 金日成宣布胜利](../../build/campaign-map-research/2nd-korean-war/README.md#d514) → [D453 清算合作者及其家属](../../build/campaign-map-research/2nd-korean-war/README.md#d453) → [D339 常风行动，玩家被解除指挥权](../../build/campaign-map-research/2nd-korean-war/README.md#d339) |
| 到期 · 南韩未全部收复，582 → 557 | **MINOR DEFEAT** 小輸 | [D519 停火后重划边界](../../build/campaign-map-research/2nd-korean-war/README.md#d519) → [D458 西方撤军，民众不满](../../build/campaign-map-research/2nd-korean-war/README.md#d458) → [D345 警告下一次战争](../../build/campaign-map-research/2nd-korean-war/README.md#d345) |
| 到期 · 收复南韩但未控制平壤，579 → 556 | **DRAW** 不分勝負 | [D518 恢复战前三八线](../../build/campaign-map-research/2nd-korean-war/README.md#d518) → [D457 纽约、巴黎和柏林爆发示威](../../build/campaign-map-research/2nd-korean-war/README.md#d457) → [D344 莫斯科和北京的下一步](../../build/campaign-map-research/2nd-korean-war/README.md#d344) |
| 到期 · 南韩、平壤、青島，575 → 553 | **MAJOR VICTORY** 重大勝利 · 青岛线 | [D515 统一典礼，金日成藏在山中](../../build/campaign-map-research/2nd-korean-war/README.md#d515) → [D454 青岛在手，北京被迫接受](../../build/campaign-map-research/2nd-korean-war/README.md#d454) → [D341 仍担忧苏联反应，提及清津](../../build/campaign-map-research/2nd-korean-war/README.md#d341) |
| 到期 · 南韩、平壤、清津，未控制青島，569 → 554 | **MAJOR VICTORY** 重大勝利 · 清津线 | [D516 统一典礼，金日成藏在山中](../../build/campaign-map-research/2nd-korean-war/README.md#d516) → [D455 清津与海参崴令莫斯科让步](../../build/campaign-map-research/2nd-korean-war/README.md#d455) → [D342 担心北京反应，提及青岛](../../build/campaign-map-research/2nd-korean-war/README.md#d342) |
| 到期 · 南韩和平壤，未控制青島与清津，569 → 555 | **MINOR VICTORY** 小勝 | [D517 平壤陷落，北韩政府崩溃](../../build/campaign-map-research/2nd-korean-war/README.md#d517) → [D456 华盛顿担心中苏行动](../../build/campaign-map-research/2nd-korean-war/README.md#d456) → [D343 错失两个次目标，白宫反对统一](../../build/campaign-map-research/2nd-korean-war/README.md#d343) |

七段结算共六个评级。两条大胜的首句相同，第二个弹窗才能看出分歧。英文及繁中列名取自局内界面词典。局外词典中完全勝利、完全挫敗、重大勝利、小輸另作 **勝利總計、戰敗總計、大勝、小敗**。各结算画面具体使用哪套繁中标签尚未逐屏核验。

## 开局与战况广播

| 何时出现 | 对话 | 节点 |
|---|---|---|
| T0，海軍防衛區 K / Naval Sector Kilo 的 USS Enterprise 遇袭 | [D540 企业号呼救](../../build/campaign-map-research/2nd-korean-war/README.md#d540) → [D490 引擎受损，企业号特殊规则](../../build/campaign-map-research/2nd-korean-war/README.md#d490) → [D423 温菲尔德要求保住企业号](../../build/campaign-map-research/2nd-korean-war/README.md#d423) | 567 |
| 首次等待红方结束回合后 | [D422 固守方案](../../build/campaign-map-research/2nd-korean-war/README.md#d422)、[D421 行动代价与政治点规则](../../build/campaign-map-research/2nd-korean-war/README.md#d421)、[D420 提前行动授权](../../build/campaign-map-research/2nd-korean-war/README.md#d420)、[D419 宋少校报告边境动向](../../build/campaign-map-research/2nd-korean-war/README.md#d419)、[D418 华盛顿研判局势](../../build/campaign-map-research/2nd-korean-war/README.md#d418) | 573 |
| 接上行，仅当此时为 T0 且 USS Enterprise 已被摧毁才跳过 | [D416 企业号报告击退攻击，急需支援](../../build/campaign-map-research/2nd-korean-war/README.md#d416) | 566、539 |
| USS Enterprise 被摧毁与等待 5 回合竞争，计时先完成则不播这两段 | [D459 企业号准备弃舰](../../build/campaign-map-research/2nd-korean-war/README.md#d459) → [D346 失去联系，为企业号复仇](../../build/campaign-map-research/2nd-korean-war/README.md#d346)。另有独立的购买关闭事件 | 558、520 |
| T1 | [D414 法国海军通报福煦号与皇家方舟号行程](../../build/campaign-map-research/2nd-korean-war/README.md#d414)、[D413 援军部署前的困境](../../build/campaign-map-research/2nd-korean-war/README.md#d413)、[D412 国际联军成立](../../build/campaign-map-research/2nd-korean-war/README.md#d412)、[D411 全面进攻警报](../../build/campaign-map-research/2nd-korean-war/README.md#d411) | 538 |
| T2 | [D398 第九侦察联队在冲绳报到](../../build/campaign-map-research/2nd-korean-war/README.md#d398) | 533 |
| 等待 5 回合，再等红方结束回合 | [D525 侦察发现部分部队北撤](../../build/campaign-map-research/2nd-korean-war/README.md#d525) → [D468 平壤调令与失踪将领](../../build/campaign-map-research/2nd-korean-war/README.md#d468) → [D364 局势扭转，解放南韩](../../build/campaign-map-research/2nd-korean-war/README.md#d364) | 560 |
| T18 | [D358 最后五天，第 22 回合期限](../../build/campaign-map-research/2nd-korean-war/README.md#d358) | 523 |
| T20 | [D356 联合国达成共识，72 小时内停火](../../build/campaign-map-research/2nd-korean-war/README.md#d356) | 522 |

### 哪支编制触发了这句话

| 触发条件 | 玩家听到的消息 | 节点 |
|---|---|---|
| 红方控制大田 | [D409 放弃大田，不能再丢三港](../../build/campaign-map-research/2nd-korean-war/README.md#d409) | 487 |
| 红方控制首爾 | [D486 第 16 侦察队报告首尔失守](../../build/campaign-map-research/2nd-korean-war/README.md#d486) → [D407 汉江最后一座桥被炸断](../../build/campaign-map-research/2nd-korean-war/README.md#d407) | 537 |
| 红方控制首爾、春川、束草，蓝方仍控制大田 | [D402 第一防线瓦解，提到大田和原州](../../build/campaign-map-research/2nd-korean-war/README.md#d402) | 535 |
| 蓝方控制青島 | [D354 控制青岛基地，中国向联合国抗议](../../build/campaign-map-research/2nd-korean-war/README.md#d354) | 463 |
| 612. Special Forces Rgt. 或 32. Infantry Rgt. 进入海軍防衛區 D / Naval Sector Delta | [D481 黄海上空的直升机报告](../../build/campaign-map-research/2nd-korean-war/README.md#d481) → [D400 发现新装备的补充报告](../../build/campaign-map-research/2nd-korean-war/README.md#d400) | 534 |
| 2. Air Defense Coy. 或 2. Armor Rgt. 进入開城，或 9. Infantry Rgt. 进入甕津。另需回合比较类型 5 对 1 | [D371 部队越过非军事区](../../build/campaign-map-research/2nd-korean-war/README.md#d371) | 561 |
| 33. Guards Rifle Rgt. 进入清津 | [D369 苏联军队越境](../../build/campaign-map-research/2nd-korean-war/README.md#d369) | 471 |
| 运输形态的 'Red Banner' Marine Rgt. 进入海軍防衛區 N / Naval Sector November | [D350 侦察报告海军陆战队离开海参崴](../../build/campaign-map-research/2nd-korean-war/README.md#d350) | 461 |
| 36. Surface Ship Div.、30. Surface Ship Div. 和 31. Auxiliary Vessel Bde. 全部被摧毁 | [D367 日本海舰队覆灭](../../build/campaign-map-research/2nd-korean-war/README.md#d367) | 526 |
| Admiral Kuznetsov 被摧毁 | [D365 库兹涅佐夫号遇袭](../../build/campaign-map-research/2nd-korean-war/README.md#d365) | 469 |
| 415-FS 'Nightstalkers' 被摧毁，且回合比较类型 2 对 16 | [D352 战略指挥部确认损失两架飞机](../../build/campaign-map-research/2nd-korean-war/README.md#d352) | 559 |
| 40. Commando 在场 | [D348 皇家海军陆战队从皇家方舟号报到](../../build/campaign-map-research/2nd-korean-war/README.md#d348) | 460 |

## 出场与支线索引

576 下有五条独立的出场链，共 33 次直接生成。表中“+1”表示从上一批再等一回合。这里列出的是脚本生成地点，与购买菜单分开。

### 中国增援

| 触发与出场地 | 第一批 | 再等 1 回合 |
|---|---|---|
| 570、563 · 甕津、開城、元山任一归蓝。等蓝方结束回合，在瀋陽出场 | 67. Fighter Sqd.、4. Multirole Sqd.、2. Aviation Rgt.，接 D395 机群报告 | 52. Multirole Sqd.、51. Strike Sqd.，随后 'Flying Dragon' Spec. Unit，接 D394 和上文的平壤撤离支线 |
| 562 · 宣川 Sonchon、泰川 Thaechon、端川 Tanchon、平壤任一不再归红。等蓝方结束回合，在瀋陽出场 | 11. Artillery Coy.、23. Tank Rgt.、22. Tank Rgt.、103. Infantry Rgt.、104. Infantry Rgt.，接 [D384 侦察发现鸭绿江边重新集结](../../build/campaign-map-research/2nd-korean-war/README.md#d384) | 96. Infantry Rgt.、64. Anti-Tank Coy. |
| 529 · 蓝方控制宣川、泰川、端川、平壤任一。等蓝方结束回合，在瀋陽出场 | 34. Tank rgt.、4. Air Defense Coy.，接 [D382 空军指挥部确认中国新增援抵达](../../build/campaign-map-research/2nd-korean-war/README.md#d382) | 107. Infantry Rgt. |
| 571 · 宣川归蓝且青島归红。等蓝方结束回合，在青島出场 | 1. Marine Infantry Rgt.。原条件树重复写了两次宣川，无弹窗 | 无 |

562 和 529 可以同时发生。若争夺状态下双方都未取得控制，两条链可能错开，具体要看引擎如何认定控制权。

### 苏联增援

528 等蓝方控制清津、吉州 Kilju、端川 Tanchon、中川 Jonchon 任一，先播 [D380 苏联边境出现准备行动](../../build/campaign-map-research/2nd-korean-war/README.md#d380)，再等蓝方结束回合。以下累计回合从第一批出场开始算。

| 相对时间 | 地点与编制 | 节点 |
|---|---|---|
| 当即 | 海參崴 Vladivostok · 33. Guards Rifle Rgt.、12. Guards Tank Rgt.、33. Fighter Sqd. | 379 |
| +1 | 海參崴 · 59. Air Defense Coy.、33. Tank Destroyers Coy.、237. Heavy Artillery Coy.、13. Guards Tank Rgt. | 378 |
| +3 | 海軍防衛區 O / Naval Sector Oscar · 'Red Banner' Marine Rgt.（海运）。海參崴 · 40. Strike Sqd.、58. Air Defense Coy.、24. Rifle Btn. | 377 |
| +4 | 海參崴 · Marine Air Assault Rgt. | 376 |
| +5 | 海參崴 · 38. Strike Sqd.、39. Strike Sqd. | 375 |
| +6 | 海參崴 · 3. Attack Sqd.、293. Multirole Sqd. | 374 |

## 左上角购买菜单

括号是编制的政治点价格。玩家初始 15 点，509 开局另加 5 点。双方各有 8 个生产槽。蓝方购买池 71 条中，**60 项有明确的剧情开放动作**。这些动作共 62 次，另有 21 次关闭。完整清单含上级分组、分类、槽位、出发区和脚本键。

### 按回合开放

除开局外，以下每行均先等指定回合，再等红方结束回合。开局 19 次开放中，3. Armor Btn. 和 156. Attack Sqd. 各重复一次。表内按商品去重。

| 回合与节点 | 新开放的购买选项 | 同期对白或点数 |
|---|---|---|
| 开局 · 509、448，韩国 | 3. Armor Btn.（50）、156. Attack Sqd.（20）、4. Mechanized Inf. Rgt.（30）、Attack Helicopter Sqd.（20）、5. Air Defense Coy.（10）、152. Attack Sqd.（20）、161. Fighter Sqd.（25）、38. Infantry Rgt.（25）、15. Armor Btn.（30）、3. Artillery Coy.（10）、4. Air Defense Coy.（10）、9. Air Supply Coy.（10） | 开局另加 5 点 |
| 开局 · 同一批，美国 | VA-52 'Knightriders'（15）、VAQ-137 'Rooks'（15）、VFA-136 'Knighthawks'（40）、VMA-23 'Bulldogs'（30）、Escort Flotilla 4（20） | 前四项与企业号绑定 |
| T1 · 549 | 无 | 仅等待 |
| T3 · 578、574 | 1. Airborne Inf. Rgt.（25）、2. Airborne Inf. Btn.（15）、Airborne Supply Coy.（10）、Foch（35）、Meuse Supply Group（10） | [D568 日本第一伞兵旅抵达福冈](../../build/campaign-map-research/2nd-korean-war/README.md#d568) → [D548 福煦号就绪，皇家方舟号因风暴推迟](../../build/campaign-map-research/2nd-korean-war/README.md#d548) → [D506 福煦号编队介绍](../../build/campaign-map-research/2nd-korean-war/README.md#d506) → [D445 青岛警告](../../build/campaign-map-research/2nd-korean-war/README.md#d445) |
| T4 · 547、504 | HMS Ark Royal（30） | [D443 欧洲和日本援军抵达，获得 50 点政治点](../../build/campaign-map-research/2nd-korean-war/README.md#d443) |
| T5 · 546 | 1. REC（30）、4. Dragoons Btn.（25）、2. REI（20）、3. Anti-Air Coy.（10）、11. Artillery Coy.（5）、USS Belleau Wood（35） | [D502 墨西哥鹿师团准备部署](../../build/campaign-map-research/2nd-korean-war/README.md#d502) → [D441 贝洛森林号与海军防卫区 H](../../build/campaign-map-research/2nd-korean-war/README.md#d441) |
| T10 · 545 | 5. RHC（40）、1. RHC（30） | [D439 法国 ALAT 两个中队就绪](../../build/campaign-map-research/2nd-korean-war/README.md#d439) |
| T11 · 544 | 6. RAAF Strike Sqd.（40）、501. Tank Btn.（60） | [D499 法国增援与德国后续部队](../../build/campaign-map-research/2nd-korean-war/README.md#d499) → [D437 柯休上校介绍澳洲与联邦增援](../../build/campaign-map-research/2nd-korean-war/README.md#d437) |
| T13 · 543 | 64. Panzer Rgt.（50）、'Provence' Fighter Sqd.（30）、72. Air Defense Coy.（20）、21. Artillery Coy.（20） | 无 |
| T14 · 542 | 25-FS 'Assam Draggins'（30）、Royal Australian Rgt.（40）、5. Parachute Rgt.（30）、Canadian Airborne Rgt.（35） | [D434 福冈的联邦伞兵旅就绪](../../build/campaign-map-research/2nd-korean-war/README.md#d434) |
| T16 · 541 | 415-FS 'Nightstalkers'（40）、44-FS 'Vampires'（35） | [D432 第 37 联队与另一支中队报到](../../build/campaign-map-research/2nd-korean-war/README.md#d432) |

### 按棋子动态开关

| 在地图上找这艘船 | 受影响的购买选项 | 开关规则 |
|---|---|---|
| **USS Enterprise** 企业号 | VAQ-137 'Rooks'（15）、VA-52 'Knightriders'（15）、VFA-136 'Knighthawks'（40）、VMA-23 'Bulldogs'（30） | 492 只负责被摧毁时关闭。即使已过弃舰对白的五回合时限，商店链仍独立监听 |
| **USS Belleau Wood** 贝洛森林号 | VMA-211 'Avengers'（35）、9. Marines Rgt.（25）、Combat Assault Btn.（35）、Light Attack Sqd. 773（20）、4. Armored Rgt.（35） | 493 在场开放，被摧毁关闭 |
| **HMS Ark Royal** 皇家方舟号 | 809 Naval Air Sqd.（20）、800 Naval Air Sqd.（30）、40. Commando（20）、815 Naval Air Sqd.（10）、RM Recce Coy.（10） | 494 在场开放，被摧毁关闭 |
| **Foch** 福煦号 | 21. RIMa（20）、11.F Naval Strike Sqd.（20）、17.F Strike Sqd.（35）、16.F Strike Sqd.（15）、12.F Fighter Sqd.（10）、RICM（15）、3. RAMa（10） | 495 在场开放，被摧毁关闭 |

例如T4 解锁、售价 30 点的 HMS Ark Royal 自身属于 **Ark Royal Naval Group**。等它在场后才开放上表五项。脚本未在关闭时移除已买下的编制。对白提到的福岡 Fukuoka 和海軍防衛區 H / Naval Sector Hotel 也可在本机地名表查到。

### 购买池里另外 11 条

未找到明确的剧情解锁。下列分组名来自菜单，括号内是价格。十条记录的编制名称在英、繁两套原表里都是占位串，不能据此推断一定能买到。尤其注意美方一条记录显示成了韩方的键。

| 菜单分组 | 原表中的编制名 |
|---|---|
| Enterprise Taskforce、Belleau Wood Taskforce | `SKW_USA_Nav3`（10）、`SKW_USA_Avia8`（10） |
| ANZAC、ANZAC Air Force | `SKW_ANZ_Inf1`（10）、`SKW_ANZ_Art1`（10）、`SKW_ANZ_Avia2`（20） |
| Blindés canadiens | Canadian Airborne Rgt.（10，键为 `SKW_CAN_Arm1`，与 T14 同名商品不同） |
| 3. Marines Exped. Bde. | `SKW_ROK_Arm3`（10，实际键为 `SKW_USA_Arm3`） |
| US Air Force、Apaches、82. Airborne、7. Armoured | `SKW_USA_Avia10`（10）、`SKW_USA_Heli3`（10）、`SKW_USA_Para3`（10）、`SKW_UK_Arm2`（10） |

### 电脑的预定购买

场景 466 的蓝方预购表为空。红方七条记录如下，日期直接取 Date。这里的编号来自场景参数，与对白编号分开。

| 日期 | 地点 | 编制及记录 |
|---|---|---|
| 1 | 海軍防衛區 B / Naval Sector Bravo | 5. Surface Ship Bde.（472） |
| 2 | 海軍防衛區 B / Naval Sector Bravo | Qingdao Defense Div.（473） |
| 2 | 平壤 | 4. Fighter Sqd.（467）、5. Strike Sqd.（468） |
| 3 | 平壤 | 7. Strike Sqd.（469）、6. Strike Sqd.（471） |
| 4 | 平壤 | 8. Strike Sqd.（470） |

## 用到自己的战役里

| 玩法 | 对应的原版事件 | 在编辑器里记录 |
|---|---|---|
| 临时商店 | 皇家方舟号与 40. Commando 等五项 | 设为等待解锁，给同组商品写在场开放与被摧毁关闭两条事件 |
| 限时支线 | 企业号弃舰与五回合计时 | 写两个结果和时限，标注只执行先完成的一支 |
| 到访再返回 | 飞龙先到平壤再回沈阳 | 两个目标设前置关系，另建被摧毁事件并记明互斥关系 |
| 中途换任务 | 三港、南韩全境、平壤与两个次目标 | 记录前置目标、最早回合与撤下旧标签的时机 |
| 同一地区多波事件 | 鸭绿江集结与空军指挥部通报 | 区分原阵营失控与另一方取得控制 |
| 分级结局 | 全胜、三港失守与到期评级 | 先写主线胜负，再写到期判定的优先级。沙盒可以像 unfinished business 一样保留回合循环，暂不设最终条件 |

编辑器保存设计意图。前置目标、关联区块、棋子状态、加分、购买开关、消息、出场、胜负有独立字段。互斥竞赛、复杂条件树、精确到阵营的回合结束、连续对话、目标标签切换和分级结局还需在注入时单独编排。编辑器的变量、份数和排序属于设计字段，未证明每一项都有单独的原版字段。

## 如何读事件树

`ER_589 → 588 → 587` 先执行视频 330，再发送加载完成 329，随后进入 586 的四个并行分支。开关 1 关闭了最大回合、无单位、点数上限三个自动结束入口，保留胜负事件。手动加载完成已启用。

| 分支 | 职责 | 直接子项 |
|---|---|---|
| 581 | 购买与政治点 | 开局、9 条按回合安排的链、4 条按棋子状态安排的链 |
| 580 | 剧情、支线、出场 | 24 条并行链，含 576 的 5 组出场事件 |
| 585 | 胜负 | 584 组织三条竞争链 |
| 550 | 地图目标标记 | 512、511、510 |

- 58 个顺序容器、16 个并行容器、3 个竞争容器，均标注执行 1 次。顺序容器能记住已经走过的步骤。例如先等飞龙到平壤，再等它回沈阳，不要求两个位置同时满足。
- 52 个等待条件、16 个等待指定阵营回合结束、11 个相对回合等待。**等待 5 回合**相对当前步骤起算，**检查当前回合**读取全局回合。部分等待位于其他条件之后。
- 条件包括 33 个区块控制、21 个回合比较、12 个棋子被摧毁、9 个棋子在区内、4 个棋子在场。组合有 6 个 AND、8 个 OR、5 个 NONE，另外有 5 个即时 if/else。等待会挡住当前链，if/else 在运行到该节点时选择下一步。
- 比较器的类型 0 与脚本中命名的 T0、T1、T3 等一致，本文按相等解读。类型 2、4、5 保留原值，未核实包含等号的边界。多区控制条件按整组要求解读。竞赛按先完成者决定后续解读，同一帧同时满足时的优先级未实测。
- 82 个发起对话节点对应 82 个对白行节点。所有 `Action1` 均为空。部分 `Action0` 会接下一段对白或最终结算。存在第二组按钮字段，不能据此认定该战役使用了双选项剧情。

购买参数中，`NdfScriptingForAlternative1` 的 0、1 记录点数和槽位，95 分列开局与购买池。`TBattleGroupInitialisationParameters` 给出 DepartureZone、ProductionSlot，部分电脑编制另有目标序列。`NdfScripting` 的 `TDynamicCampaignProducerModuleDescriptor` 记录 Price、Category、DivisionName、DivisionNationality、DivisionTexture 和 ProductiblePawnList。皇家方舟号对应模块 3839，关联五项。

## 本地复核

`python development/tools/campaign/korea_guide.py` 只读本机游戏数据，生成 `development/build/campaign-map-research/2nd-korean-war/README.md`。工具从 48574 的 ZZ_Win.dat 读取繁中与英文词典，用 DataMap.dat 的区块 GUID 对应地名，按 131544 的 NDF_Win.dat 编制名与购买池引用核对显示名。每次生成都会校验 82 个对白链接、103 个事件编制、41 个区块、113 条购买记录和 72 条开局记录。

运行 `python development/tools/campaign/korea_events.py`。工具只读 `Data/WarGame/PC/49964/58710/ZZ_Win.dat` 的两个 EffetMap.xyz，静态解析构造指令，不执行游戏脚本。输出在 `development/build/campaign-map-research/korea-0110.json` 和 `korea-1000.json`，不纳入版本库。0110 带较完整的编辑器名称，优先查看这一份。

两份各 739 个记录，去掉 EditorName、GUID 后逐项一致，全部可由入口沿引用到达，包含 41 个区块标签和 109 个位置标签。节点数包含标签、条件和动作。购买参数另从原版 `131544/NDF_Win.dat` 的同名场景读取。本次只做静态核对，未逐一打通这些剧情，也未验证争夺区、购买排序或条件竞争的边界时序。

## 运输形态与装卸

在本机运行 `python development/tools/campaign/transport.py` 会逐个检查五个原版战役的 `NdfScripting.ndfbin`，把设施、转换模块、双向引用、费用和清单引用写到 `development/build/campaign-map-research/transport.json`。本节依据这些对象及其引用，未执行底层控制器。

**在第二次朝鲜战争里，装卸是同一编制在两个战略棋子描述之间转换。** 18 组样本全部共用 Deck，运输形态全部指回原本体。购买开关和直接出场事件都可能直接引用带 `_TR` 后缀的运输形态。设计一支已经在途的编制时，出场形态应为已装载，单位清单只计一次。

| 检查项 | 10 组海运 | 8 组空运 |
|---|---|---|
| 提供转换的模块 TransformerType | 1，港口或部分海上出场点 | 2，机场 |
| 本体 TransformerNeeded | 1 | 2 |
| 运输形态 TransformationType | 1 | 2 |
| MovementType 变化 | [1] → [2] → [1] | [1] → [3] → [1] |
| CanTransformOrders | 两边均为真 | 两边均为真 |
| APCostTransformOrders | 双向均显式写 1 | 本体写 1，运输形态省略 |
| PreservePA | 7 组两边均为真，3 组两边省略 | 2 组两边均为真，6 组仅运输形态显式为真 |
| TakeAlamoAfterTransformation | 两边均省略 | 7 组两边均为真，1 组两边省略 |

### 如何追踪一对棋子

- 空运样本在 82. Airborne 分组下，原表两种形态都显示占位名 `SKW_USA_Para3`。本体对象 751 引用模块 845，TransformationResult 指向 963。963 的模块 1052 再指回 751。海运样本 1. Marine Infantry Rgt. 的本体 4856 经模块 4865 指向 4872，再经模块 4882 返回 4856。
- 转换关系位于 DynamicCampaignTransformableModule。提供转换资格的是设施上的 DynamicCampaignTransformerModule。是否允许发命令和费用看 BattleGroupOrderable。移动类别看 BattleGroupMouvementHandler。单位清单要比较 BattleGroupUnitList.Deck，不能只看名字。
- 平壤撤离支线的 476、477 和 531 监视 'Flying Dragon' Spec. Unit。若设计“卸载后抵达”支线，应记录监听的是本体还是运输形态。是否会自动跨形态追踪同一实例有待实机检查。

### 不同战役的例外

| 场景 | 带 TransformerNeeded 的源记录数 | 返回原本体且共用清单 |
|---|---:|---:|
| 2nd Korean War | 18 | 18 |
| Climb Narodnaia | 12 | 10 |
| Crown Jewel | 5 | 3 |
| Pusan Pocket | 4 | 4 |
| Proto1 | 17 | 16 |

取数单位为带需求字段的源记录，部分场景双向均有该字段。Climb Narodnaia 有 2 条返回不同本体且清单不同，Crown Jewel 的 2 条例外仍回原本体但清单不同。Proto1 的类型组合也与第二次朝鲜战争不完全相同。注入时需核对所选模板的实际引用。

省略字段不能直接当作零或否。PreservePA 和费用同时出现时的运算先后、冲突区是否允许卸载、TakeAlamoAfterTransformation 的效果、士气与损耗如何继承，均需独立的实机测试。
