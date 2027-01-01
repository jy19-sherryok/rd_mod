# 固定翼与补给验证记录

## 0.43.0-flight

用户提供的 12 个文件来自本机 `development/build/model-sources/CHI`。原文件、162 张对照图及原始地址、重建纹理、FBX、Toolkit 工作区和游戏包保留在本机。参考图与来源记录在 `development/build/modeling/flight/refs`。代码中 `flight_sources.files` 列出源文件匹配规则。保留原有 UV 和可用的机身图案，对缺色或打印件使用逐机投影、面板细节和机号。每个机身和起落架都有独立外链贴图。只有供 Toolkit 使用的 bridge 文件嵌入贴图。

| 分类 | 本轮新增卡 | 机型 |
|---|---:|---|
| 空军 | 51 | 歼-10C、歼-11B、歼-16、歼-20、歼-20A、歼-35A、歼-36、歼-50、轰-6K、翼龙 I |
| 海军 | 21 | 歼-15、歼-15T、歼-35、轰-6J |
| 特种 | 6 | 歼-15D、歼-16D、空警-2000 |

同机体按平台与栏位建立连续的 UpgradeRequire 关系。保留原 TEST 卡和序列号。翼龙 I 使用错标为 wz-7 的源包，四种挂载和兵牌照片沿用攻击-2。名称歼-50 对应草案 J-XDS。空警-2000 使用既有预警提供者逻辑。挂载与选项是游戏设定，未推定各机型的现实武器兼容性。

## 量尺与参考

以游戏对象 20809 Su-27PU 的 `su30.ase2ndfbin` 为基准。原版长 4839.9、宽 3148.0，分别除以 [Su-30 参考尺寸](https://www.milavia.net/aircraft/su-30/su-30_specifications.htm) 21.935 米和 14.7 米，两者比值取平均，每米 217.3985 游戏单位。SPK 验证同时核对长宽与轮底，机鼻探管单独计入包围盒。旧档 [运-20](https://www.mnd.gov.tw/NewUpload/202105/%E5%85%B1%E8%BB%8D%E9%81%8B%E8%BC%B8%E6%A9%9F%E7%99%BC%E5%B1%95%E5%B0%8D%E6%88%91%E5%8F%8D%E7%A9%BA%E9%99%8D%E4%BD%9C%E6%88%B0%E5%A8%81%E8%84%85%E4%B9%8B%E7%A0%94%E6%9E%90_285977.pdf#page=12)、[攻击-11](https://www.japcc.org/wp-content/uploads/A-Comprehensive-Approach-to-Countering-Unmanned-Aircraft-Systems.pdf#page=563)、[无侦-8](https://xinwen.bjd.com.cn/content/s6157b6d6e4b08aed9d77769d.html) 分别按 47 × 45、11.65 × 14、13 × 4.5 米调整。旧机起落架、挂点和特效位置随模型一起缩放。

[歼-15D](https://www.janes.com/defence-intelligence-insights/defence-news/defence/airshow-china-2024-china-unveils-operationalised-j-15d-electronic-warfare-aircraft) 加长座舱轮廓，歼-15 与 T 区别包括探管和前起落架。[歼-16D](https://www.janes.com/defence-intelligence-insights/defence-news/defence/chinese-air-force-deploying-recently-unveiled-j-16d-in-combat-training) 和歼-15D 移除原光电头，增加翼尖和翼下电子战附件。[歼-35](https://euro-sd.com/2024/11/major-news/41489/j-35a-makes-its-official-debut/) 与 A 型区分机翼、前轮和尾钩。[轰-6J](https://www.scmp.com/news/china/military/article/3340595/chinas-new-h-6j-maritime-strike-bomber-more-vision-more-range-more-roles) 增加整流罩及翼端附件。[两型无尾战机](https://www.twz.com/air/chinas-6th-generation-stealth-fighters-both-appear-at-secretive-test-base) 的编号、外形和长宽存在不确定性。歼-36 暂按 23 × 24 米，歼-50 暂按 20.6 × 16.9 米。其他尺寸与 [空警-2000](https://www.mitchellaerospacepower.org/weapons/kj-2000/) 对照后按 `flight_defs.py` 的模型目标值处理。

## 复建

在项目根目录使用本机 Blender 4.5 运行带 bpy 的脚本，其他脚本使用项目 Python。

1. 执行 `flight_sources.py`，再在 Blender 后台执行 `flight_scan.py`。归档的中间结果位于 `development/build/modeling/flight`。
2. 执行 `flight_art.py` 和 `flight_stores.py` 生成机身与附件材质。Blender 依次执行 `flight_rigs.py --` 与 `flight_stores.py --`。再次调整旧机前保留刷新前的原始 blend。Blender 脚本 `flight_legacy.py` 首次从原始工程缓存到 `flight/legacy`，后续从该目录读取，避免反复缩放。
3. Blender 执行 `development/tools/audit/flight_views.py --`，生成六个正视图和八个斜视图。Python 执行 `development/tools/audit/flight_depth.py`，比较前向深度最靠前的两层。此数值反映近重叠风险，不能单独判断是否会闪烁。
4. 先备份 Toolkit 的效果绑定及游戏加载顺序。对已有的 wz8_chi 工程执行 `flight_import.py --stage` 补充缺失 WSD。重新加载工程，再执行 `flight_import.py`。脚本逐个调用 `strip_pilots.py`。出现面朝向警告时停下核查，不能盲目翻转整个机体。导入完成后检查效果绑定，重载 Mod，确认无跳过项，再 Repack。复核加载顺序，避免同时启用中间包。
5. 退出游戏，按既有步骤恢复底层，执行 `development/tools/runtime/weapon_targets/build.cmd`。校验通过后单独安装并检查控制器状态。可用 `deploy.py restore` 恢复安装前的文件。

## 功能检查

- 攻击-11 ATGM 和 LGB 在军械库地面各展示两枚舱内武备样弹。检查时保留这两处陈列，核对其与起落架同步显隐。详见[内置弹舱的军械库地面陈列](../../model.md#内置弹舱的军械库地面陈列)。
- 机翼保持静态。翼龙 I 只有推进桨独立旋转，转速采用原版旋翼控制器。独立机轮沿用 InShowRoom 条件。外露弹体分别关联挂点、库存和显隐条件。电子战舱、油箱使用不会被 Toolkit 清理的空闲 AA 编号，与逐枚消耗的弹药分开。隐身机内置挂载、轰-6 高爆弹不挂外模。歼-35 反舰弹例外。
- 主动烟雾使用第 28 号库存。单次扣除值从 120 毫米迫击炮高爆弹 89034 的 SupplyCost 读取，当前为 120。命中、燃料、维修等项目仍按各自规则处理。成功释放首团后统一扣款，后续烟团不再扣。读回完整补给份数时保留冷却。库存容量按原有各单位设置，原本无武器的载具借用零射程隐藏库存。校验重放最后一层并逐字节比较，再检查每个单位的库存与隐藏挂点。
- 空空 LINK 包括苏-27PU 的 R-77、原歼-20 TEST、符合条件的新 PL-15 与 PL-17 挂载。歼-10C 和歼-11B 保留原弹。普通锁定射击使用自身的射程。Full Salvo 与正常射击共用同一库存，只发射剩余中远程雷达弹。距离下限沿用两倍转弯半径，选点和逐枚发射时读取相邻主挂载当前对空射程，上限为其 1.5 倍。仅该次齐射生成的弹体使用放大后的飞行距离，保留原生碰撞、速度、制导和命中结算。
- 实战验收需要观察发射后逐枚脱架、补给回挂、空载返航、飞行收轮、主动烟雾补给与冷却、预警和电战状态改变时的齐射距离及中断。数据回读和离线策略测试不能代替这些观察。

## 本次验收

### 离线检查与安装回读

- 对 17 个新机体和 4 个重校的旧机体分别检查六个正视图及八个斜视图。对照图逐机取景，比例由游戏包中的网格尺寸核验。歼-15 系列鼻端探管使包围盒比目标长约 0.13 米，其余新机长宽误差在 0.02 米以内。已修复歼-10C 机尾缺面和非标准附件挂点导入后被清除的问题。
- 歼-10C 与空警-2000 的近重叠风险像素分别约为 0.21% 和 0.25%。歼-36 在 51,999 个三角面中有 23 个触发 Toolkit 面朝向提示，结合多视图检查保留，后续需留意旋转和远距离表现。新机沿用 24,000 顶点限制。旧无侦-8 和两个攻击-11 外观沿用较密的原网格，只对这三项放宽到 44,000 顶点，保留 204,800 字节限制。
- 环境检查、12 项编辑器测试、烟雾、齐射策略与标签测试通过。安装后核对 13 个文件的哈希和加载顺序，回读 78 张卡、252 枚外露弹体的库存关联、13 个空空齐射配置、72 个射程及干扰状态描述和 1,910 个主动烟雾单位描述。控制器报告版本 0.43.0-flight。

### 军械库观察

- 最终包启动后观察到歼-10C 后机身闭合并带副油箱，歼-15D、歼-16D 的电子战附件可见，歼-35 反舰挂载与起落架可见，翼龙 I 推进桨在不同时刻角度有变化。歼-36 显示 6 枚 PL-17、9,800 米和 LINK。空警-2000 可见主轮与机腹，当前镜头无法容纳全机。
- 当前界面每行五张。同机体、同栏位保持连续，歼-10C 和歼-16 的七张挂载显示为五加二，歼-15、歼-15T 和歼-35 的六张挂载显示为五加一。未修改全局军械库布局。

### 实战观察

本轮未进入对局。上文列出的逐枚脱架、回挂、返航、收轮、烟雾补给、齐射射程与中断仍待实战观察。
