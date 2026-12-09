# 红龙坦克模型制作与绑定

中国 ZTZ-99A 已通过游戏内验证。本文记录从外部模型到《Wargame: Red Dragon》可用单位的过程，以 852A（游戏内 ZTZ-85-IIA）已验证的 M1 换模作为尺寸、静止姿态和绑定轴向的参照，以朝鲜 T-90S 作为 ZTZ-99A 的单位数据与外观操作器模板。M1 的异常记录与修复过程见 [model.md](model.md)。

## 1. 当前画面精度

ZTZ-99A 高模为 **12,974 个三角面**，与 852A 的 M1 样例 **11,914 个三角面**处在同一量级。三角面总数只反映几何预算。炮塔轮廓、边缘倒角、圆形轮组用了多少面，以及每个面的法线和材质如何处理，都会影响近景观感。

| 项目 | 当前做法 | 近景表现 |
| --- | --- | --- |
| 贴图和 UV | 源 STL 没有 UV 或贴图。脚本为迷彩、履带钢材、轮胎和光学件各生成一张 64×64 PNG。每个面按法线的主方向做平面 UV 投影 | 车身主要呈现重复色块和少量亮度扰动。焊缝、螺栓、标识和掉漆等细节未写入贴图 |
| 材质 | Blender 预览使用基础颜色和统一的粗糙度数值。Toolkit 保存的 FBX 可见三种不同的图像名，履带钢材同时用在不同材质槽，轮胎图未作为独立图像保留。当前没有烘焙环境遮蔽或专门绘制的高光遮罩 | 漆面、钢材与橡胶的光照区分有限。以 Toolkit 回读及游戏内表现确认材质 |
| 几何和法线 | 车体、炮塔和炮管沿用了打印件的简化形状，再按部件减面。轮组及履带用简化的独立网格重建 | 轮缘、履带齿块和装甲外轮廓的折面会在特写中保留 |

制作高清版本时，先给车体、炮塔、炮管和履带整理 UV，使需要辨识的部位有足够的纹素密度。然后重绘迷彩、接缝、金属磨损与标识，按需要烘焙环境遮蔽并准备游戏支持的高光遮罩。单纯把现有 64×64 色块放大只会增加像素数。轮廓上的方折和明显的圆柱折线需要调整几何或法线。Toolkit 中 `CombinedDSTexture` 的 Alpha 用作高光遮罩，`CombinedDATexture` 的 Alpha 用作不透明度遮罩。先确认现有材质槽语义和游戏效果，再决定如何转换 Blender 材质。 [Toolkit 材质与动画参数](https://blacktearemos.github.io/WGRD-Mod-Toolkit/parameters/visuals/)

## 2. 选取源模型与游戏内参照

1. 选取可下载、许可允许改编的源资产，记录作者、来源、许可证和具体改动。有 UV 和贴图的分件模型能减少材质重做。导入后确认车体、炮塔、炮管、机枪、轮组与履带是否能独立运动，同时检查前向、原点、镜像件和已有贴图。
2. 导出目标单位或原版同类单位的 FBX，同时保存外观操作器、FX 挂点、玩法武器分组和 LOD 引用。新坦克优先找炮塔结构与武器布置接近的原版模板。本次用 T-90S 的武器、车辆与外观定义，原版模型路径为 `GameData:/Assets/3D/Units/NK/T_90/T_90.Ase2NdfBin`。
3. 比较原版 FBX 和 852A 修正版的 `Chassis` 静止变换、转轴、轮组和炮口。852A 的 Toolkit 参考 FBX 位于 `development/build/modeling/toolkit-workspace/mods/ztz85iia_axis_probe/assets/meshes/type_85_iia_chi.fbx`。参照的是坐标和绑定习惯，每辆车仍应按自身炮塔环、炮耳、轮心和枪口摆放枢轴。

本次使用 Xdhsqj 的 1:100 打印套件。原件提供车体、炮塔、炮管、附加装甲、裙板、一体式履带与打印连接销，无 UV 和材质。两个履带 STL 把轮组与履带合在一起。解压后的原件在 `development/build/modeling/ztz99a/source-4324227/`，目录保留了原始说明和许可证，项目署名也记录了几何与材质改动。 [源模型](https://www.thingiverse.com/thing:4324227) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [项目署名](development/mod/assets/CREDITS.md)

## 3. 在 Blender 中装配和减面

本次使用 Blender `4.5.17 LTS` 和 Toolkit `0.13.6`。在仓库根目录运行以下 PowerShell 命令，可用原始 STL 重建本次资产。 [模型制作脚本](development/tools/model_probe/prepare_ztz99a.py) · [本地建模工具](development/tools/modeling/README.md)

```powershell
& '.\development\tools\modeling\blender-4.5.17-windows-x64\blender.exe' `
  --background --factory-startup --python-exit-code 1 `
  --python '.\development\tools\model_probe\prepare_ztz99a.py' -- `
  'development/build/modeling/ztz99a/source-4324227' `
  'development/build/modeling/toolkit-workspace/imports/ztz99a'
```

1. **统一朝向和尺寸。** 原 STL 的 X 表示车长且车头朝负 X，Y 表示高度，Z 表示宽度。脚本映射成 Blender 中车头朝 +X、+Z 向上、Y 为横向，并用原件坐标 `(38.6, 0, 17.7)` 定位车身基准、统一乘以 `0.19`。该比例通过本次打印件与 M1 的尺寸回读确定。复用脚本时须按新资源重新测量。
2. **拼接车身，保留独立活动件。** 将前后车体、裙板装到 `Chassis`，将炮塔外壳和随炮塔转动的附加装甲放到 `Tourelle_01`。将炮管放到 `Canon_01`。副武器用独立的机枪座和枪管简模，瞄具跟随主炮塔。打印连接销从游戏模型中省略。
3. **按部件减面。** 两片车体和附加装甲的 Decimate 比率为 `0.84`，炮塔为 `0.77`，炮管为 `0.63`，裙板保留。优先保护炮塔外轮廓、炮口圆截面、装甲接缝和部件之间的间隙。总面数包含另行制作的履带、轮组和机枪，不能由原件总面数直接乘以一个比率得到。
4. **重建履带与轮组。** 依据原件侧面轮廓重建左右履带带体和简化齿块。每侧建立 8 个独立轮位，每轮包含轮胎、轮缘和轮毂。轮组三部分合为以轮轴命名的刚性网格，左右带体分别合成各自的网格。合并同时保留静止姿态与轮心，履带和车轮分别交给游戏驱动。
5. **写入 UV 和材质，检查面朝向。** 脚本按面主方向建 UV、写入基础色材质，并重新计算网格面朝向。检查车体底面、履带内侧和轮缘有无意外剔除。由 STL 改编的新部件可在这个阶段整理平滑边、硬边和独立的履带 UV。

输出目录包括可编辑的 `ztz99a.blend`、内嵌贴图的 `ztz99a.fbx`、四张独立材质 PNG、透明立绘 `ztz99a-card.png` 和记录来源、面数与轮组数量的 `probe_asset.json`。`.blend` 保存的是 Blender 制作坐标。FBX 的节点局部基底已按游戏参照转换。

## 4. 游戏关节、蒙皮与特效绑定

### 节点层级

以下是 ZTZ-99A 的制作层级，省略了其余静态网格。后缀 `D`/ `G` 分别代表右侧和左侧，轮号每侧从 1 到 8。

```text
Chassis
├── 车体和裙板网格
├── Tourelle_01                        主炮塔水平转动，子网格随动
│   ├── 炮塔外壳、附加装甲和瞄具
│   ├── Axe_Canon_01                   主炮俯仰枢轴
│   │   └── Canon_01                   炮管安装节点，保留独立炮管位移层
│   │       ├── 炮管网格
│   │       └── Fx_Tourelle1_Tir_01     主炮炮口
│   └── Tourelle_02                    随主炮塔移动的副武器方位枢轴
│       └── Axe_Canon_02                副武器俯仰枢轴
│           └── Canon_02
│               ├── 机枪网格
│               └── Fx_Tourelle2_Tir_01 副武器枪口
├── Roue_Elev_D1 … D8 / Roue_Elev_G1 … G8
│   └── Roue_D1 … D8 / Roue_G1 … G8     各轮位各有一个同号的子节点
├── Chenille_Droite_01 / Chenille_Gauche_01
└── Fx_Moteur、Fx_Incendie、Fx_Stress_01/02、Fx_Fumee_Chenille_D1/G1
```

| 部件 | 游戏侧绑定 | 制作与核对 |
| --- | --- | --- |
| 主、副炮塔 | `TCosmeticTurretOperatorDesc` 中的 `ZAxisNode` 分别引用 `Tourelle_01` 和 `Tourelle_02`，`YAxisNode` 引用对应的 `Axe_Canon_01/02` | 水平枢轴放在炮塔环或枪座轴心，俯仰枢轴放在炮耳或武器俯仰轴。字段名来自游戏的操作器，FBX 空间中的旋转轴方向按原版节点基底确认 |
| 炮口和武器事件 | `TWeaponManagerModuleDescriptor` 的 `TurretDescriptorList` 配置武器分组，外观中的 `weapon_effet_tag*` 触发射击事件，通过 `SousMobile` 引用炮口节点。T-90S 模板的主、副组对应各自炮口 | 把炮口放到枪管前端，挂在 `Canon_*` 下，使炮口继承水平转动、俯仰以及炮管节点可能发生的位移。T-90S 模板的主炮外观俯仰范围为 −10° 到 +25° |
| 悬挂与车轮 | 高模保留 `Chassis` 和 `Tracks` 外观操作器，`Roue_Elev_*` 是轮位，`Roue_*` 是其下的旋转网格 | 每个转动网格刚性归属同名轮轴，原点在轮心，轴线沿车体横向。检查左右各轮均按各自轮心滚动 |
| 履带 | 左右履带各自归属车体，导入后检查 Toolkit 分配的履带材质槽及侧别。Toolkit 的 `IndexedChenilles` 控制履带纹理滚动 | 分开检查轮组滚动与履带纹理滚动。滚动纹理依赖沿履带方向连续的 UV 和正确的材质设置。[Toolkit 履带材质](https://blacktearemos.github.io/WGRD-Mod-Toolkit/parameters/visuals/) |
| 地面扬尘与车辆 FX | `_effect_bindings.card.wsd` 为 ZTZ-99A 登记两个炮口、左右履带扬尘和两个应激挂点。车辆模板另外定义各事件 | 车身效果挂在 `Chassis`，武器效果挂在武器子树。是否触发某个效果，用单位的事件和绑定表确认 |

脚本在 Blender 用命名空节点摆枢轴，用刚性子网格表示外壳和炮管。每个轮组和每侧履带则直接形成同名刚性网格。Toolkit 保存后生成游戏骨骼和刚性蒙皮，回读时既要核对骨骼的层级，也要核对网格权重归属。基本炮塔、炮管、轮组由红龙外观操作器实时驱动，导出时关闭 Blender 动画烘焙。

### FBX 坐标与轴向转换

1. Blender 场景使用 `METRIC`、`scale_length=0.01`。导出使用 `axis_forward='-Z'`、`axis_up='Y'`、`apply_unit_scale=True`，只导出 `MESH` 和 `EMPTY`，关闭 `add_leaf_bones` 与 `bake_anim`，用 `path_mode='COPY'` 和 `embed_textures=True` 复制并内嵌贴图。
2. 取 Blender 到 FBX 的轴转换矩阵 `C`，保存每个对象的静止世界矩阵 `W`。按父节点到子节点的顺序，将对象世界矩阵设为 `W @ C⁻¹`，并将网格局部顶点变为 `C @ v`。两者在静止几何上互相抵消，导出器再写入 FBX 轴向。这样底层枢轴采用与原版一致的局部基底，炮口、轮心和车身仍处在预期位置。
3. 检查导出前后以及 Toolkit 保存后的结果。以原版 FBX 的 +Y 为上、Z 轴为横向，`Chassis` 静止旋转应接近零。分别看空节点、轮位、旋转轴和网格尺寸。只看静止预览，会漏掉局部基底继承错误。

852A 的 M1 曾在 FBX 根节点带入 X 轴约 −90° 的旋转，而且 Toolkit 保存时保留了它。游戏水平瞄准时炮塔不转、炮管横摆，攻击正后方时炮塔竖翻入车身，车轮也绕竖直轴旋转。炮口仍可发射，但视觉炮管方向与弹道分离。修复来自根节点与子节点基底的转换，原有炮口和武器定义可正常驱动修正版。 [852A 异常与修复](model.md#统一轴向的修正版)

## 5. 在 Toolkit 新建单位并导入

1. 从 `development/tools/modeling/WGRD-Toolkit.cmd` 打开 Toolkit，加载 `development/build/modeling/toolkit-workspace`，将 `ztz99a_chi` 设为当前工作区 Mod。准备重复导入时，对照当前 Mod、所选单位和源文件路径。
2. 用 **Clone unit** 克隆朝鲜 `T90S_NK`。设置新显示名、新标识和中国所属国，加入适用的中国可用单位表。当前新单位为 `Unit_XJU9_ZTZ_99A_CHI`，部署后的 NDF 索引为 `126220`，`MotherCountry` 为 `CHI`。数值索引和 `XJU9` 前缀属于本次产物。价格 170、年份 1995、原型标记、武器和车辆参数以及 `[0, 2, 0, 1, 0]` 可用量来自 T-90S。升级前置改为中国 ZTZ-85-IIA，移除继承的朝鲜预设 AI 卡组引用。
3. 将 `imports/ztz99a/ztz99a.fbx` 作为整车 `whole_unit` 导入新单位，保存源定义和网格。该次源定义位于 `mods/ztz99a_chi/source/units/XJU9_ZTZ_99A_CHI.unit.wsd`，其中 `@mesh "xju9_ztz_99a_chi.fbx"` 指向 `assets/meshes/` 的保存版，`@showroom "PACT"` 用于军械库显示。
4. 检查高、中、低档的引用和保留的损毁档选择器。当前包为 ZTZ-99A 注册了三个独立模型路径，由本次导入生成，未为各档单独重拓扑或手工制作损毁网格。近景动作验证以高模为准，并在游戏中拉远镜头查看换档是否出现错模或消失。
5. 保存后重新打开单位检查绑定，确认报告没有跳过编辑或资源冲突。若报 `Mod source identity changed during preparation`，重新选中当前 Mod 和目标单位后检查保存状态。Toolkit 能预览并显示外形，只能说明模型已被加载到当前预览。

## 6. 独立立绘

Blender 在导出后恢复制作坐标，用正交相机、侧前方视角和三盏面光源输出 `656×336` 的透明 RGBA 渲染。游戏版将透明图合成到深色背景，缩到 `164×84`，按同类立绘的 BC1/TGV 格式编码。可复用现有的 `portrait()`，必要时用 `Edat.add_sibling()` 在归档中创建新纹理条目。 [立绘编码](development/tools/controller/scenario.py#L220) · [归档条目处理](development/tools/controller/formats.py#L38)

单位的 `TextureForInterface.FileName` 指向 `GameData:/Assets/2D/Interface/Common/UnitsIcons/PACT/T90S_ZTZ99A_CHI.png`。实际打包条目为 `pc/texture/assets/2d/interface/common/unitsicons/pact/t90s_ztz99a_chi.tgv`，在 `116084/130278/ZZ_4.dat` 的 `pc/texture/pack/commoninterface.ppk` 内。自定义兵牌使用独立路径和单位名词条，模板 T-90S 的立绘仍由它原有的资源引用提供。

## 7. 回读与构建部署

### 回读 Toolkit 保存的 FBX

用 [compare_space.py](development/tools/model_probe/compare_space.py) 在 Blender 中对照原版、M1 参照、源 FBX 和 Toolkit 保存版。用 [inspect_fbx.py](development/tools/model_probe/inspect_fbx.py) 查看保存版骨骼与静止矩阵，并结合 FBX 的蒙皮和材质连线确认关键网格的归属。比对的包围盒数值是同一脚本回读的统一坐标，供比例比较使用。

| FBX | 包围盒 X / Y / Z |
| --- | --- |
| 852A 的 M1 轴向修正版 | `0.196029 / 0.076958 / 0.070673` |
| ZTZ-99A 导出源 | `0.195238 / 0.067260 / 0.058971` |
| ZTZ-99A Toolkit 保存版 | `0.195238 / 0.067260 / 0.058971` |

保存版有 28 个 FBX 几何网格。回读确认 `Chassis` 旋转接近 `0°`，两条炮塔至炮口的父子链存在，16 个轮组分别归属各自的滚动骨骼。报告保存在 `development/build/modeling/ztz99a/space-readback.json` 和 `rig-readback.json`。

### 用当前加载入口部署

1. 关闭游戏，备份当前有效的 Mod 归档与 `model-loader.xml`，记录路径、成员和哈希。备份标明当前 Mod 状态，便于对应到同一套文件恢复。
2. 用 Toolkit 的 **Repack** 构建槽位对应的资源。此次在 `ztz99a_chi` 内制作和构建，游戏加载入口继续使用 `ztz85iia_model_probe`。在候选包中合并单位、模型和骨架、3D 贴图、立绘以及本地化；保留同一数据基线里的 852A、ZTZ-100 Smoke Self 和国家通用卡组配置。先在候选包读取各成员，再更新游戏目录。
3. 核对 `131544/NDF_Win.dat` 中新单位唯一、国别正确、三档模型路径及立绘路径指向新资源。核对各 `ZZ_1.dat` 中模型和骨架成员、`130278/131544/ZZ_3b.dat` 中材质资源、`116084/130278/ZZ_4.dat` 中独立立绘，以及 `130278/131544/ZZ_Win.dat` 中的 `ZTZ-99A` 本地化词条。用 `mod.json` 和加载器登记核对发布包实际包含的归档。
4. 校验候选文件哈希后安装，同步更新加载器登记。重启游戏，用 `mods/patcher.log` 核对实际重定向到的 Mod 与归档。若安装中断，按同一份快照恢复归档、`mod.json` 和加载器登记，恢复后重新核对哈希。

当前部署证据在 `development/build/modeling/ztz99a/deploy/`，包括 `before/`、`before.json`、`candidate.json` 和 `installed.json`。该次合并脚本 `development/build/modeling/ztz99a/finalize_deployment.py` 使用本机安装路径、现有归档与版本索引。新坦克可复用检查顺序，具体归档与对象索引应从新候选包提取。

## 8. 游戏内验收和故障定位

后续坦克复用此流程时，按下面的动作和视角逐项验收。本次 ZTZ-99A 的整体游戏内表现由用户确认正常。

| 场景 | 观察点 |
| --- | --- |
| 中国卡组与军械库 | ZTZ-99A 出现在中国选项中，名称、价格、立绘与实际模型对应。军械库预览检查炮塔摆动、炮管角度、车身位置和材质 |
| 实战攻击车头、侧面、正后方 | 炮塔在车体平面内转向，主炮沿自身俯仰轴运动。特别看正后方约 180° 时有无竖翻、卡住或穿入车体 |
| 实战开火与近景直行 | 炮口火光和弹道起点与武器一致。左右车轮分别绕车轴滚动，履带与地面效果的侧别正确 |
| 拉远、拉近与损毁 | 切换模型档位时确认资源可见、位置连续，损毁表现符合模板和已提供的资源 |

| 异常 | 优先检查 |
| --- | --- |
| 近景看不到整车，或模型占满镜头 | FBX 导出单位、根节点比例、Toolkit 保存前后的包围盒，以及已加载的模型路径 |
| 炮塔不转、炮管横摆，或正后方目标触发翻转 | `Chassis` 是否带有约 ±90° 的根旋转，`Tourelle_*` 与 `Axe_Canon_*` 是否继承了正确基底，以及外观操作器引用 |
| 弹道偏离炮管或火光位置异常 | 先判断炮管方位是否正确，再核对 `Canon_*` 到炮口挂点的父子关系、局部位置、射击事件和武器分组 |
| 车轮绕竖轴或绕车身打转 | 检查各轮基底与轮心位置，核对 `Roue_Elev_*` 的父子层级和同号 `Roue_*` 的刚性蒙皮 |
| 预览正常，游戏仍显示旧模型或旧立绘 | 对照加载日志、实际启用的 Mod、资源与骨架归档、NDF 路径以及 PPK 内立绘条目 |

## 9. 复用到中国 ZTZ-100

2026-12-07 用同一流程给中国 **ZTZ-100**（单位 `20067`，内名 `Unit_Type_85_III_CHI`，菜单名来自本地化词条）换装新模型。源为 MakerWorld 上 wannawow 的 [ztz-100 沙漠迷彩打印套件](https://makerworld.com/zh/models/1775345)（Standard Digital File License，个人使用；仓库不收录源文件）。与原流程不同的地方：

1. 源 GLB 是 6 个打印盘、零件平铺、未装配。车体下壳、上甲板、后甲板和无人炮塔/主炮一体件按包围盒与 28 页装配说明重新落位；履带和 16 个轮位按套件轮廓重建，以保留游戏驱动的枢轴。
2. 减面后高模 10,074 三角面；导出轴向、包围盒（`0.2005 / 0.0820 / 0.0655`）、`Chassis` 与炮塔/炮管静止矩阵都与原版 Type_85_III 对齐。
3. Toolkit 构建时 unit-clone 回放拒绝 `weapon_effet_tag3 resolves to 3 mounts`：数据 Mod 增加的同轴机枪与烟幕和原 12.7 挂载共用同一效果标签。为两个额外挂载分配 `weapon_effet_tag4/5`，并在 Actions 中别名指向原 tag3 事件后构建通过。
4. 本机 MCP 的 Repack 被 `GUI game field differs from the loaded workspace's game directory` 拒绝，改用 Toolkit GUI 的 Repack 按钮和确认框完成；MCP 仍用于选择单位、导入模型和读取状态。
5. 构建产物替换进现有加载入口 `mods/ztz85iia_model_probe/`，保留立绘包 `ZZ_4.dat`；国家卡组激活点数在候选 NDF 中重新补到 100，控制器登记哈希同步更新。

详细记录、部署文件与校验见 [ZTZ-100 换模记录](development/build/modeling/ztz100/README.md)。游戏内表现仍按第 8 节检查表逐项确认。


## 10. ZTQ-15 复测带来的导入规则补充

2026-12-08 用户复测报告炮塔发黑、轮子偏心，以及机枪可以造成伤害却不转动、没有枪口火光。以下修正已进入新的资源包，仍待游戏内复测。

1. **检查真正导入的材质。** OBJ 合并后经常保留未使用的材质槽。该炮塔有 7 个槽，槽 0 的黑色纹理没有被任何面使用，但 Toolkit 保存时将它用于整个炮塔。不能只检查源 Blender 场景，也不能只确认“贴图文件存在”。必须重新导入 Toolkit 保存的 FBX，核对每个可见分件实际使用的图片。单材质分件清除未使用槽，多材质分件先合成为一个图集和一个材质。本次车体、炮塔各使用 2048×2048 图集，按原 UV 的整数范围重复采样，再重映射各材质面的 UV，保留负 UV 和重复采样的效果。
2. **避免旧的内嵌贴图缓存。** 已 pack 的 Blender Image 修改 pixels、保存新 PNG 后，再次 pack 可能仍保留旧的 packed_file 字节。本次从新 PNG 加载新的 Image 数据块，替换材质节点引用后首次 pack。以导出 FBX 的像素均值和预览核对修改，不能凭文件名带 green 就认定内容已更新。
3. **轮心取自轮缘。** 不对带有不对称细节、或按轮位切出的网格简单取包围盒中心。对轮缘所在平面作 RANSAC 圆拟合，再用内点最小二乘求圆心。将世界顶点烘焙后减去圆心，轮子挂到同号 Roue_Elev，局部变换和 parent inverse 均归零。Toolkit 保存后仍须核对 16 个旋转骨骼的刚性权重。悬挂臂留在车体，不能随负重轮转动。
4. **副武器需要自己的运动链和射击挂点。** 从炮塔网格中拆出机枪，绑定 Tourelle_02 → Axe_Canon_02 → Canon_02，再将 Fx_Tourelle2_Tir_01 放在真实枪口。对照实际武器效果标签和 Actions 绑定，不以“能造成伤害”推断模型或火光已接通。本次模板 tag3 对应副武器射击事件。
5. **回读和游戏验收分开记录。** 新模型离线预览已显示绿色炮塔，骨架和材质回读均已通过。车轮转轴、机枪跟踪与开火火光仍需实战确认。相关脚本是 development/tools/model_probe/prepare_ztq15.py，详细检查点在 development/logs/2026-12-08-model-refinement.md。

飞机挂载的额外经验。复制原版武器数据时要保留场景选择器。原版 F-16 的 MissileCarriage 模块经过 TModuleSelector，在军械库等 ParamId=11 的 1/2 场景不启用模拟控制器。直接挂入底层 TMissileCarriageModuleDescriptor 会绕过这道条件。本次已恢复这层结构，但歼-20 点击崩溃是否消除仍待复测。独立导弹弹药克隆与 TOPO 注册的尝试未通过完整实机验收，当前候选使用原版 AIM-9M / AIM-120 对象和名称。
## 飞机克隆补充：模型外的编队生成配置

2026-12-08 的歼-20 排查发现，不能仅检查导入网格、骨架与外观模块。单位的 `CompanyUnit → CompanyDescriptor → UnitListCompany` 同样参与实例生成。歼-20 构建源误将 `NbUniteInCompagnieToSpawn`、`NbUniteInCompagnieMax` 都设为 4；原生歼-7C/F-16C 均为 1。用户观察到选中后两侧出现额外机体并在切换单位后保留，主预览也异常。只恢复这两个字段为 1 后，用户确认两项现象均已解决；模型本身的坐标没有改动。

坦克原生通常允许编队上限 4，但初始生成数仍是 1。不要把坦克的编队上限或任意默认值直接移植到飞机。检查时分别核对生成数、上限、成员间距和场景条件选择器。脚本 `development/tools/model_probe/refine_j20_company.py` 从当前单位追踪对象，按原生飞机复制这两个字段的原始编码，并断言其他对象不变；修正已接入外观后处理及 Toolkit WSD 源。

比较克隆与原生资源时，应递归对齐引用对象的类和属性，不能把数字 ID 不同当作语义差异。注册检查至少包含 TOPO、EXPR 的独立导出路径和 DescriptorId 唯一性。`audit_j20_native.py` 提供本次可复现审计；它还比较字段原始类型，避免重演 Modules 解码值相同、实际封装类型错误的情况。军械库主预览偏移和切换后的场景残留须分别记录和验收。

飞机的独立起落架还要求单独核对垂直基准。不要将新机腹最低点对齐到原生整机（含起落架）的最低点；歼-20 曾因此整个机身贴地。修正时将主机体网格与其全部骨骼、控制面和 FX/导弹挂点一起上移，独立 train 外观保持原位，检查轮胎接地点、机腹间隙和支柱连接。当前高度候选已部署，尚待游戏验收。

Blender 往返编辑 Toolkit FBX 时，导出必须设置 `use_custom_props=True`，否则 `WrdMaterialSpec` 等材质语义会丢失。不能只看离线颜色正常就认为材质保持不变；应比较最终 mesh SPK 的贴图槽、参数和 SkinningRemapping。本次恢复 CombinedDSTexture 后，最终贴图包和 textureproxy 与已验收版本逐字节相同。局部调整模型时可只部署受影响的模型/骨架归档，保留已验收的 NDF；Toolkit 自动启用的原始构建入口必须从最终加载顺序移除。
