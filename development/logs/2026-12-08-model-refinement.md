# 四单位外观完善进度

用户授权依次更换四单位照片立绘、为 ZTZ-100 找可用模型或恢复 853、修复 ZTQ-15 轮组和材质、修复 J-20 机体与挂载，研究弹药外露。各项必须留下可复用步骤和验证结果。

## 接手检查

游戏已关闭，Toolkit 正运行，编辑 Mod 为 ztz99a_chi，实际加载入口为 ztz85iia_model_probe。DeepSeek 的 ZTZ-100 实际来自 MakerWorld 分盘打印模型重新装配，ZTQ-15 源 OBJ 和 J-20 源 Blend 均已在本机。J-20 当前整机合并为单网格，保留 J-7C 飞行员外观且仅有单个发动机挂点。ZTQ-15 的轮组选择半径与刚性网格层级需要重新核对。

## 1. 照片立绘

已安装四张照片卡图并完成 BC1 回读。99A、ZTQ-15、J-20 使用 Commons 摄影并记录 CC BY-SA 4.0 署名。J-20 创建独立图标，原 J-7C 引用保留。ZTZ-100 暂沿用本地已有阅兵摄影重新编码，新摄影候选的图片服务器返回 403，尚未取得不同的摄影原件。这项仍有 ZTZ-100 换新照片待补。来源、原图和卡图在 development/build/modeling/refinement/photos，安装前快照在 01-portraits。

## 2. ZTZ-100

已恢复 Type_85_III 的原版高、中、低及损毁模型引用，保留现有玩法数据。检查了 RenderHub FiniasK、CGTrader ShuyangXi 和 MVRsimulation 候选，前两者需购买，后者需要专用客户账户。当前可直接取得的资源仍是此前装配效果较差的打印套件，因此执行用户指定的 853 回退。脚本 restore_ztz100_appearance.py 回读逐档与原版比对，备份在 02-ztz100-stock。后续整体构建可能重新生成自制模型路径，部署后必须再次应用此回退。

## 3. ZTQ-15

制作与 Toolkit 导入完成，尚待资源包构建通过。真正可见的车轮位于 vehicle#ztq-15--ztq-15_4 的 id_diffuse_23e59469 材质面内，原来球选 suspension_left/right 分出的是悬挂件。现在从车体中按材质及轮位拆出左右各 8 个转动网格，悬挂臂保留在车体。轮组本身直接命名 Roue_D/G1…8 并挂到 Roue_Elev，下移网格局部坐标使原点落在轮心。Toolkit 保存版已回读确认 16 个轮位。车体与炮塔漫反射做统一绿色色调映射，保留 UV 和明暗细节，枪口位置改到实际前端。脚本 prepare_ztq15.py，回读文件 refinement/ztq-saved.json。

## 4. J-20

制作中。旧脚本将 100 倍比例留在 Chassis 根节点，改为网格坐标和节点位移中烘焙比例。增加 Pilot、Cockpit、双 FX_Reacteur、AA_1 侧弹仓两站和 AA_2 主弹仓四站。拆分副翼 Roulis_D/G、鸭翼 Tangage_D/G 和方向舵 Lacet。移除附加机炮几何。导入时 20,432 面中有 14 面的朝向提示，选择保留原方向，避免整机翻面。仅空节点的飞机 FBX 保存后仍是无骨架 FBX，因此补上显式 Armature 与逐件刚性权重，正在重导入。

构建阻塞记录。两次 Repack 报 file/mesh identity: 6157 file leaves against 6155 mesh rows - not a bijection，5 单位 clone pass 全部失败。已验证 vanilla 的四份 mesh_all.spk 与对应游戏归档内容相同。将原 Mod 的 .cache 改名 .cache-refinement-before 并重新生成缓存，错误仍复现。候选失败包尚未安装到当前有效加载入口。后续应检查是否由飞机刚性导入分支导致额外文件条目与网格记录不一致。原卡图和 853 回退已独立安装，仍可使用。

导弹后处理脚本 refine_j20_data.py 已准备。以 F-16C Block 50/52 的 AIM-9M / AIM-120 武器组为参照，独立复制弹药、挂载和炮塔对象，新增 PL-10 / PL-15 名称；两枚与四枚分别用 AA_1 / AA_2。复制 MissileCarriageConnoisseur 并指向 J-20 高模，复制原版导弹外观生成器以保留原版模型与发射状态。该脚本尚未执行，需在模型包构建部署成功后回读测试。

## 5. 弹药、挂架与发射逻辑

已核对原版 F-16C Block 50/52、J-7C 与当前 J-20 的数据链路。玩法弹药在 WeaponManager 的 TurretDescriptorList、MountedWeaponDescriptorList 与 Ammunition 中，库存由 Salves 以及 SalvoStockIndex 对应。挂在模型上的可见弹体由 MissileCarriage 模块、TMissileCarriageConnoisseur、TMissileCarriageWeaponInfo 与 TMissileCarriageSubDepictionGenerator 协作生成，挂架外形来自 PylonSet。原版导弹外观条目用 WeaponIndex 和 MissileIndex 区分武器组及组内枚数，TDepictionMissileSelector 读取 tourelleN_missile_M 物理状态决定该枚是否显示。发射出去的弹体与制导行为则由 Ammunition.MissileDescriptor 提供。车体刚性网格本身不会自动随着 Salves 减少而消失，需要接入这些状态和外观选择器。

本次采用原版 F-16 的两组导弹数据，独立克隆弹药、武器挂载与炮塔条目以加入 PL-10 / PL-15 名称，分别 2 枚和 4 枚。两组保留 AIM-9M / AIM-120 的原版 MissileDescriptor 和可见弹体模型。复制 F-16 的导弹外观生成器，Connoisseur 的 MeshDescriptor 改为 J-20 高模。侧弹仓骨骼为 AA_1_1/2，主弹仓骨骼为 AA_2_1…4。弹仓不设置打开动画，实际发射与库存显示由用户实战验收。

## 最终部署检查点

本轮后续排除了构建阻塞。Toolkit 将缺少可识别武器刚性网格的飞机走到了 static appearance 分支，保留导入器需要的 Canon_01 内部极小安装块后，保存版生成 Armature，飞行控制面与各挂点均进入骨架。这个安装块藏在机体内部，玩法机炮已从最终武器组移除。随后移除 J-20 仅有单炮塔模板无法解释的第二个 muzzle 自动绑定请求，Repack 成功完成。

部署顺序为 deploy_refined_models.py、restore_ztz100_appearance.py、refine_portraits.py、refine_j20_data.py --install。各步骤均备份了当时有效文件并更新加载器哈希，目录位于 development/build/modeling/refinement 的分步快照。构建与部署完成后的 23 国通用卡组总点数回读为 100。加载器登记全部哈希匹配。

四张立绘均已替换为摄影图。ZTZ-100 最终改用人民网转载的阅兵摄影，已记录来源。99A、ZTQ-15 和 J-20 使用 Commons 摄影。ZTZ-100 高中低及损毁引用已恢复原 Type_85_III。ZTQ-15 的 16 个旋转网格和履带骨骼已进入保存版，车体和炮塔做了统一绿色色调处理。

最终骨架和权重回读保存在 refinement/final-rig-audit.json。J-20 的 Roulis_D/G、Tangage_D/G、Lacet 均有刚性权重，ZTQ-15 的 Roue_D/G1…8 各自都有权重。双发动机效果使用复制原版 reactor 动作后合成为一次事件触发两个喷口。军械库起落架暂沿用 J-7C 的附属模型，双垂尾当前共用 Lacet 控制节点，这两处需要重点观察实际位置与转动效果。模型和数据回读通过，驾驶员位置、军械库摆放、尾焰及导弹实射尚待游戏内验证。

用户接手游戏内验证。Computer Use 已因物理 Escape 停止，本轮不再操作游戏。等待用户报告结果。

这些后处理目前保存在独立脚本中。直接重新 Repack 后，需要再次运行 853 回退、照片图标路由和 J-20 导弹后处理，以恢复最终组合配置。后续应将确认通过的后处理整合到统一构建入口。

## 用户复测后的第二轮修复

用户报告 ZTQ-15 炮塔仍黑、轮子偏心，补充机枪能射击但外观不转且没有枪口特效。J-20 点击即崩溃。转储文件为 131544_Wargame Final_1e8.dmp，异常地址 0x011ec8e4，读地址 0x20。反汇编显示上一调用返回空指针后加 0x20，被调用方随后解引用。检查发现独立复制的两份弹药缺少 TOPO 顶层注册，而原版 AIM-9M、AIM-120 均在该表中。已给现有安装补登记，并在 refine_j20_data.py 中按原对象顶层状态同步复制注册。根表回读确认新弹药均已登记，崩溃消除仍需游戏点击验证。

ZTQ-15 的图像对象在读取像素前 has_data 为 false，旧脚本直接跳过了重绘和打包。现改为解析原纹理文件、reload、读取像素触发加载，再 pack，确保绿色漫反射实际内嵌进 FBX。轮心改为对 X/Z 平面圆形轮缘做 RANSAC 与最小二乘拟合，轮子以零局部变换挂到悬挂节点，移除原先的父逆矩阵。炮塔上的 coaxgun 分件拆出到 Tourelle_02 → Axe_Canon_02 → Canon_02，并新增 Fx_Tourelle2_Tir_01，与模板 tag3 的射击动作对应。

第二轮 Repack 已通过，四项后处理完成安装。加载器哈希一致，骨架回读确认 Canon_02_geometry 有独立权重、16 个车轮权重保留。轮心拟合报告在 imports/ztq15/wheel-centers.json，最终骨架权重在 refinement/final-rig-audit.json。当前正在尝试游戏内复测，尚未将上述用户报告标为全部解决。

实机复测补充。只将新弹药加入 TOPO 的候选引发启动阶段的新崩溃（Final_d60.dmp，读取 0x7c0）。该候选已撤回。当前使用已有注册的原版 AIM-9M / AIM-120 弹药对象，挂载与弹仓配置保留，武器面板暂显示原版名称。refine_j20_data.py 同步改为引用原版弹药。创建独立弹药需要进一步核对引擎注册、导出信息等完整流程，OBJE/CHNK/TOPO 的局部修改尚未证明足够。

### 第二轮后续回读发现与最终候选

进一步回读发现，仅强制加载图片和再次 pack 仍不足以确保 FBX 更新。Blender 已打包的 Image 在修改像素、另存 PNG 后再次 pack，会保留旧的内嵌文件字节。现改为从新 PNG 创建新的 Image 数据块，替换材质节点引用，再进行首次打包。输入 FBX 回读已确认 RGB 实际变化。

炮塔发黑还有一处独立原因。合并的 Tourelle_01_geometry 保留 7 个材质槽，其中槽 0 为未被面使用的暗色 id_diffuse_05e6b260。Toolkit 保存后整个炮塔 3282 面使用了这张暗色贴图。轮子同样保留了闲置槽，实际保存时套用了车体贴图。现在对单材质零件删除闲置槽，对多材质车体与炮塔分别合成 2048×2048 的单材质图集，并按原 UV 的整数范围重复采样和重映射，支持源 OBJ 的负 UV。再次导入并回读后，炮塔使用 Tourelle_01_geometry_atlas，轮子使用正确的 id_diffuse_23e59469。离线纹理预览 ztq-atlas-preview.png 已看到车体与炮塔为同一绿色。该预览不等同于游戏内验收。

J-20 还发现了挂载模块结构差异。旧后处理把 TMissileCarriageModuleDescriptor 直接放入单位 Modules，而原 F-16 用 TModuleSelector 包装，通过 ParamId=11 的 1/2 场景条件禁用挂载控制器。现复制原选择器，保留 Selection，Default 指向新控制器。两份克隆的 TypeUnit 名称原来仍指向 J-7C，现与单位的 J-20 名称 token 同步。先前军械库未搜索到 J-20，单位 TOPO 注册实际上仍存在，不能据此断言根表丢失；新名称和场景选择器对该现象与点击崩溃的影响仍待复测。

最新图集版 Repack 成功，随后已执行模型部署、853 外观回退、四张摄影立绘和 J-20 后处理。实际加载入口仍为 ztz85iia_model_probe。安装前游戏停在账号登录框，按 computer-use 技能未操作登录对话框；为安装资源关闭了游戏进程；安装完成后重新启动，新版本已进入账号登录框，未出现启动阶段崩溃。由于技能限制未操作登录框，当前保留在该界面供用户接手。最新备份分别在 03-refined-models-3、02-ztz100-stock-4、照片步骤快照和 04-j20-missiles-3。

最终回读记录 feedback-install-check.json 确认加载器 10 项哈希全部匹配、23 国通用卡组均为 100 点、J-20 引用原版弹药 89905/91728、挂载模块经原版场景选择器包装、TypeUnit 名称均为 J-20。final-rig-audit.json 确认机枪独立权重与 16 个轮子权重仍在。ztq-material-audit.json 为最终保存版纹理回读。用户报告的黑炮塔、轮轴偏心、机枪不转/无火光、J-20 点击崩溃均保持“已修改，待游戏内复测”，未标 resolved。当前导弹面板名称为 AIM-9M/AIM-120，PL-10/PL-15 独立命名尚未交付。


## 第三轮复测与修复

用户确认 ZTQ-15 的颜色正常、负重轮转轴正确。这两项单独标为游戏验收通过。新增报告为左右各三个小轮旁组件随负重轮旋转，J-20 依然只在卡组中出现、军械库不存在、点击崩溃。

### ZTQ-15 随转的小轮组件

原 OBJ 的 id_diffuse_23e59469 材质既用于 16 个车轮，也用于左右各三个上方小轮组件。原分割按材质和最近纵向站位逐面选择，将这些小组件一并带入负重轮旋转网格。对该材质按完整连通部件分析，找到 24 个应保持静止的部件、共 1992 个源面，分布在 raw Y 约 1.912、0.443、-2.257，Z 约 0.834，左右对称。

prepare_ztq15.py 现按完整连通部件与真实轮缘圆形包络分组，组件必须完整落在对应轮子的半径内才进入旋转网格。其余部分留在 Chassis。避免逐面最近站位切断零件，亦避免上方小轮绕负重轮轴公转。16 个已获用户认可的轮轴坐标冻结到 ztq15_verified_pivots.json，拆分改变后不重新移动。Toolkit 保存版回读转换坐标基底后最大位置差约 5.84e-7，仍保留全部 16 个轮子与机枪权重。新模型已重建并安装。

### J-20 原生模块编码错误

检查实际安装 NDF。J-20 存在于 TAllUnits.PlayableUnits、TShowRoomDeckSerializer.PactUnitIds 和 TOPO 中，卡组序列化编号 983 未丢失。原版 J-7C、F-16 及可工作的 ZTQ-15，其 Modules 字段均为类型 17（列表），每个元素为类型 34（键值对）。此前 refine_j20_data.py 手工重建 Modules 时使用类型 18（映射），导致游戏使用的二进制类型与原版不一致。DB.read() 将两种编码都解成 Python 的键值对列表，之前仅对解码后值做断言，未检出这个错误。

已修正后处理为 17 + 34 的原生布局，并增加类型断言。先对当前安装做单字段修复，保留全部 27 个模块的键和值不变，只改变封装类型，快照为 08-j20-module-wiretype。之后整体模型重建部署时也应用了修正后的脚本。对全部 TUniteAuSolDescriptor / TUniteDescriptor 的 Modules 进行原始类型检查通过。J-20 保留原来的 2025 年份、价格、卡组编号和模型，此轮未用修改年份或换回旧飞机模型来掩盖问题。军械库可见性和点击仍需要游戏验证。

此前关于“独立弹药加入 TOPO 仍缺少其他注册”的判断不成立为已证实结论。那些候选同时带有错误的 Modules 编码，实验未隔离变量。当前继续使用原版 AIM-9M / AIM-120 对象和名称，先验证原生模块布局；后续再单独复验弹药克隆与命名。

最新资源由完整后处理顺序安装。加载器 10 项哈希全部匹配，四张摄影立绘、853 回退和 100 点国家卡组保留。检查记录为 third-round-verification.json。颜色和轮轴保持已验收，上方小组件及 J-20 的新修正尚待游戏实测。


## 第四轮，歼-20 展示与场景残留

用户确认修正 Modules 原始编码后，J-20 已正确出现在军械库，也能在对局内调用。此前的单位缺失和点击崩溃按用户反馈记为通过。当前新增问题分开记录，不能混为单纯模型偏移。

- 主预览问题，选中 J-20 后机体没有正常出现在展示中心。
- 场景残留问题，第一次选择 J-20 后，两侧背景出现额外机体，切换歼-5、ZTZ-99A 等单位仍存在。用户最初回答刚进军械库就存在，随后明确更正为首次点选 J-20 后才出现，以更正后的复现顺序为准。

飞行员为 Anchor=Pilot 的独立 TSubDepiction，指向原版 US_Marines/Pilote 模型，与飞机移动和武器模块分开。已从该 J-20 的 SubDepictions 中移除，保留原版起落架。两种导弹使用独立 TAmmunition 克隆、唯一 DescriptorId、PL-10 / PL-15 名称 token，并登记到 TOPO，保留 AIM-9M / AIM-120 的玩法参数和 MissileDescriptor，原版弹药对象和其他单位不变。对应脚本 refine_j20_presentation.py 已合入 refine_j20_data.py 的最终后处理。该步骤安装前快照在 09-j20-presentation。

军械库 scenery/showroom/modelesshowroom.ndfbin 与原版逐字节一致。三个模型归档中的变动成员为 gfxdescriptor 的 mesh/skeleton/textureproxy，以及新增贴图资源。没有发现直接修改军械库装饰场景包的证据。新 mesh_all.spk 相对原版增加 15 个文件条目，原有索引随插入重排，不能仅以索引变化判断覆盖或碰撞。解析后的文件树有 6157 项，J-20 高模路径独立为 Assets/3D/Units/ZZ_XJU9_J20_CHI。材料参数对照与原版标准飞机材质基本一致。相关树与差分在 refinement/mesh-file-tree.json 和 spk-*-tree-diff.json。

离线比较 j20-vs-j7-current-space.json，J-20 水平中心为原点，长度与参照相近，骨架全局基底基本一致。垂直范围与原版不同，但尚不能据此解释场景里额外机体持续存在。因此没有把整体模型平移当作场景残留问题的修复。

另发现挂载外观资源注册差异。原版 TMissileCarriageConnoisseur 57425 为顶层对象，克隆对象 127430 未登记。已补齐相同注册状态并整合进后处理。当前候选与此前已安装包逐节比较，只有 TOPO 改变，所有对象记录和模型资源均未变化。该候选快照为 10-j20-carriage-resource-root，差分报告为 j20-lifetime-candidate.json。当前仍是待实机验证的候选，尚未确认它是场景残留根因。

已请求用户分别复测背景残留和主预览中心位置，两项结果独立记录。不能在尚无结果时把任一问题标为 resolved。若登记候选无效，下一步应隔离 J-20 的可选外观生成器与主外观的生命周期，而非修改整个军械库或移动模型来遮挡额外机体。

### 原生飞机结构对照：发现错误的四机编队

用户复测明确回答候选 10 的两个问题均与此前相同。挂载识别器 TOPO 差异没有解释现象，不能继续将其当作修复依据。随后曾安装候选 11（bare-presentation），只保留主机体与原生位姿操作器、清空附加外观/生成器/动作。用户尚未验收该诊断版，并要求优先尽力寻找原生代码与注册差异。因此候选 11 未形成有效实验结果，已由下面的完整外观候选替代。

新增只读 `audit_j20_native.py`，默认读取候选 11 安装前的完整资源快照，避免把临时隔离版与原生飞机混比。`--installed` 对照当前安装。按 Modules 名称和 Actions 键对齐递归引用图，而非直接比较数字对象 ID；比较字段是否存在、所属类、值、原始顶层类型、TOPO 状态和引用别名。对歼-7C 检查 223 对对象，对 F-16C 检查 215 对对象。解析 TRAN/EXPR 的导出树，检查导出路径碰撞、DescriptorId 碰撞及单位/编队导出状态。

发现关键差异：歼-20 的公司/编队对象 126363 引用 UnitListCompany 对象 126364，其中 `NbUniteInCompagnieToSpawn` 和 `NbUniteInCompagnieMax` 都是 4。原生歼-7C 57833 和 F-16C 57419 都引用原生 77119，两个值均为 1。原版 baseline 同样为 1；这不是当前 Mod 把全部原生飞机都改为 4 的结果。构建源 `source/units/XJU9_J20_CHI.unit.wsd` 第 1586/1587 行也确实写为 4。公司成员间距为 8000，与原生相同。过大的生成数量能够解释额外实例的方向，但是否同时造成军械库残留及主预览偏移，必须由实测确认。

已新增 `refine_j20_company.py`，通过单位的 CompanyUnit 选择器追踪到独立 UnitListCompany，以原生对象的编码替换两个字段为 1。所有其他对象字节保持不变。将同一修正接入 `refine_j20_presentation.patch_presentation`，并修改 Toolkit 的 WSD 构建源，避免后续 Repack 恢复错误值。没有为此改动模型坐标、包围盒或军械库装饰场景。

候选 12 从候选 11 安装前快照恢复完整外观后应用编队修正，安装检查点 `12-j20-native-company`。相对候选 10 的完整版本，只有 gfx/everything.ndfbin 的对象 126364 改变，其他归档成员和对象均相同。7 个操作器、16 个 Actions、起落架和导弹外观生成器均已恢复。加载器 10 项哈希全部匹配。不是把四机编队修正与 bare 诊断同时交给用户测试。

对照排除项与剩余差异：

- 位置模块全部选择分支、相机跟随参数、公司场景选择器，与原生歼-7C 除独立对象名称之外一致。
- 主外观模块、载体、模板类、LOD 选择器及各对照对象的 TOPO 状态一致。未发现额外的位置参数。
- EXPR 中歼-20 单位和编队使用独立导出路径；原生歼-7C 导出未被覆盖。未发现重复导出路径或 DescriptorId。
- 编队修正后，位置/编队/其他非武器模块的差异只剩独立身份、独立资源名称及 J-20 名称 token。
- 外观剩余差异是独立模型路径、移除飞行员、两组导弹、双喷口 reactor 复合动作，以及相应原生武器效果差异。这些不是已证实的残留根因，暂保留以维持单变量测试。

报告：`j20-native-graph-audit.json`（修正前完整版）、`j20-native-graph-installed.json`（当前安装）、`j20-native-company.json`、`j20-native-company-verification.json`。已请求用户重启后分别报告主预览中心与切换歼-5后的残留情况，两项均保持待验收。

用户随后明确反馈“两项都已经正确解决”。主预览偏移及两侧额外机体残留均标为 resolved，根因确认是歼-20 编队生成配置误设为 4。没有修改主模型坐标，单独两个编队字段的改变即同时消除两项现象。用户建议优先与原生代码/注册对照的调查方向在本轮得到有效验证。

### 机体贴地与独立起落架高度

用户新增截图反馈：机体贴地，起落架轮子/支柱穿入机身。原生 J-7C FBX 包含独立 train：最低 Z=-0.0315514，最高 Z=-0.0003006；原生主机体最低 Z=-0.0204824。歼-20 主机体最低 Z=-0.0316000，实际上被制作脚本对齐到了轮胎接地点。`prepare_j20.py` 的归一化在 `lo.z + 0.0316` 处造成这种对齐，不能用整架飞机（含起落架）的最低点作为新机腹最低点。

横截面回读进一步确认：原生机身在 X≈0 的中位高度约 -0.00147，歼-20 约 -0.02781。准备上移机体及其全部骨架/FX/导弹挂点 +0.025，保持独立原生起落架不动。`lift_j20_airframe.py` 对当前已经验收的 Toolkit FBX 同时平移网格顶点及休止骨架，断言所有顶点/关节移动一致、轴向与蒙皮权重不变。`prepare_j20.py` 同步在分件和挂点完成后平移 Chassis，避免改变分件判断的高度阈值。

离线组合原生起落架的侧视预览在 `imports/j20-ground-clearance/gear-side.png`，修正后机腹与轮胎之间有正常间隙。当前正在导入和构建，尚未部署或记为游戏验收通过。

高度候选构建与部署补充：

1. Toolkit 导入需要在面朝向对话框选择 Import as is。原版已验证的少量反向面继续保留，不全模型翻面。桥接状态在对话框挂起时可能显示非 busy，不能仅凭这个字段把导入记为完成；必须回读已保存的 FBX 或材料状态。
2. 导入会重新生成 `_effect_bindings.card.wsd` 中歼-20 的第二个 muzzle 自动绑定请求，导致原始单炮塔模板 clone replay 失败。仅删除 J-20 条目的 `fx_tourelle2_tir_01` 自动请求后通过，保留实际骨骼及其他单位的机枪绑定。最终导弹玩法仍由独立后处理提供。
3. 第一次 FBX 往返时 Blender 默认未导出自定义属性，导致 Toolkit 的 `WrdMaterialSpec` 丢失，原 CombinedDSTexture 被重置为 diffuseTextureNoAlpha。这个构建没有部署。修正导出为 `use_custom_props=True` 并恢复材质元数据后重导入，确认最终材质语义、参数、蒙皮重映射均与原版候选一致。仅材料源文件名称由 j20.fbm 变为 j20-ground.fbm。全部贴图包和 textureproxy 保持原字节。
4. 旧构建输出及 Toolkit 安装副本均用文件系统 Move-Item 移入 `13-j20-ground-build-backup`，保留撤回路径。未删除这些数据。Toolkit 桥接 Repack 的游戏路径校验仍有已知不一致，故用 computer-use 技能在 Toolkit 中启动正常构建。这里只控制 Toolkit，没有操作游戏登录或游戏验收。
5. `deploy_j20_clearance.py` 对比构建产物，只安装两份 ZZ_1.dat。变化成员严格为 mesh_all.spk 与四份 skeleton SPK，其他归档成员不变。三档 J-20 包围盒的 X/Y 不变，Z 均增加 250 游戏资源单位（0.025 导出单位），偏差在 0.1 资源单位以内。材质对象逐个语义对比通过，贴图归档与当前安装逐字节一致。
6. 当前 NDF 与用户验收单机编队时的 SHA256 完全一致，未重装构建器生成的原始 NDF。保留 PL-10/PL-15、移除飞行员、军械库注册与所有其他单位数据。Toolkit 构建会把 ztz99a_chi 加入 load_order.txt，已恢复仅加载 ztz85iia_model_probe，避免原始构建覆盖后处理。加载器 10 项哈希全部匹配。

部署检查点 `14-j20-ground-clearance`；报告为 `j20-clearance-deployment.json`、`j20-clearance-final-check.json`。Toolkit 保存模型与原生起落架的高度回读在 `j20-gear-height-audit.json`。已请求用户重启检查机腹离地、前后轮着地及支柱连接，当前高度问题仍为“已安装，待游戏验收”。主预览偏移与背景残留仍保持用户已验收解决。
