# 红龙模型修改与注入工作流程

## 1. 当前结果与适用范围

本流程记录本项目实际完成的 **WARNO 官方 M1 样例 → 红龙中国 ZTZ-85-IIA 兵牌** 换模试验。修正后的 V2 模型已注入，用户已在游戏中确认模型加载成功。

这次保留原兵牌和单位身份，替换其三维外观。单位名称、国家、武器和战斗数值不会因为导入 M1 模型自动变成美国 M1 的配置。

| 项目 | 本次使用值 |
|---|---|
| 项目根目录 | `D:\codex\rd_mod` |
| 红龙目录 | `D:\SteamLibrary\steamapps\common\Wargame Red Dragon` |
| 模型来源 | WARNO 官方 `Mods/ExampleAssets/Meshes/M1_Abrams/M1_Abrams.blend` |
| 目标兵牌 | 中国 ZTZ-85-IIA |
| 单位对象 ID | `20066` |
| 内部单位名 | `Unit_Type_85_IIA_CHI` |
| Toolkit 单位键 | `Type_85_IIA_CHI` |
| 独立模型 Mod | `ztz85iia_model_probe` |
| Blender | 4.5.17 LTS |
| WGRD Mod Toolkit | 0.13.6 |
| 运行时加载器 | WRG-Patcher 3.0.0，配套 Toolkit 扩展 |

以下尺寸和导出参数来自这个 M1 样例。其他模型需要重新对照原版模型测量，不能直接套用缩放倍率。

## 2. 开发文件与安装文件分开

开发工作区：

```text
development/build/modeling/toolkit-workspace/
```

| 相对工作区的路径 | 用途 |
|---|---|
| `imports/ztz85iia-probe/m1_rigid_probe.blend` | 转换后的 Blender 场景 |
| `imports/ztz85iia-probe/m1_rigid_probe.fbx` | 交给 Toolkit 导入的 FBX |
| `imports/ztz85iia-probe/probe_asset.json` | 转换参数和源资产记录 |
| `mods/ztz85iia_model_probe/source/units/Type_85_IIA_CHI.unit.wsd` | Toolkit 单位外观源定义 |
| `mods/ztz85iia_model_probe/assets/meshes/type_85_iia_chi.fbx` | Toolkit 保存的模型 |
| `mods/ztz85iia_model_probe/.dist/` | Repack 生成的安装包 |

脚本保存在 [development/tools/model_probe](development/tools/model_probe/)。安装前快照、备份、失败版本和校验结果保存在 `development/build/modeling/m1-injection/`。原始游戏资产、转换资产、下载工具和完整构建包不进入 Git；Git 保存脚本和工作说明。

## 3. 确认原版单位的外观绑定

先定位目标单位，再沿 `ApparenceModel` 查找 Depiction、Mesh 和炮塔操作器。不要只凭显示名称选择单位，也不要直接修改多个单位共用的外观对象。

本次原始绑定如下，数字 ID 仅用于这次构建的定位记录：

| 内容 | 原始绑定 |
|---|---|
| ApparenceModel | `29435` |
| Depiction 链 | `42397 → 54387` |
| 高模 | `GameData:/Assets/3D/Units/CHI/Type_85_IIM/Type_85_IIM.Ase2NdfBin` |
| 中模 | `GameData:/Assets/3D/Units/CHI/Type_85_IIM_MID/Type_85_IIM_MID.Ase2NdfBin` |
| 主炮塔水平节点 | `Tourelle_01` |
| 主炮俯仰节点 | `Axe_Canon_01` |
| 副炮塔节点 | `Tourelle_02` / `Axe_Canon_02` |
| 主炮发射挂点 | `Fx_Tourelle1_Tir_01` |
| 主炮俯仰范围 | −10°～+25° |

同时导出一份原版模型 FBX，作为尺寸、朝向、节点位置和局部坐标轴的参照。模型节点、外观操作器、玩法中的炮塔与武器绑定需要分别核对。

## 4. 将 WARNO 样例整理为可导入 FBX

本次直接使用官方可编辑 `.blend`，没有通过工坊提取模型。源文件位于：

```text
D:\SteamLibrary\steamapps\common\WARNO\Mods\ExampleAssets\Meshes\M1_Abrams\M1_Abrams.blend
```

转换脚本：[prepare_tank.py](development/tools/model_probe/prepare_tank.py)。主要处理顺序：

1. 修复源文件中失效的 `E:/Meshes/...` 贴图路径，指向本机样例目录。
2. 为车体、履带、机枪建立三套简单贴图材质，使用 `M1_Abrams.png`、`M1_Abrams_tracks.png`、`M240_tank.png`。
3. 为车体、炮塔、炮管建立明确的枢轴空对象；对应网格名追加 `_geometry`，避免网格名与节点角色混淆。改父子关系时保留世界变换。
4. 将求值后的网格固化，清除原修改器、顶点组和履带骨架。本次履带、车轮保持静止；额外机枪作为静态外观。
5. 删除第 3～5 炮塔的多余发射挂点，避免与原版单位现有的两套炮塔绑定冲突。
6. 保留 `Chassis`、`Tourelle_01`、`Axe_Canon_01`、`Canon_01`、`Tourelle_02`、`Axe_Canon_02` 等节点，以及主炮发射挂点。
7. 统一处理网格尺寸和节点位移，再导出带嵌入贴图的 FBX。

在项目根目录使用 PowerShell 执行转换：

```powershell
& '.\development\tools\modeling\blender-4.5.17-windows-x64\blender.exe' `
  --background `
  'D:\SteamLibrary\steamapps\common\WARNO\Mods\ExampleAssets\Meshes\M1_Abrams\M1_Abrams.blend' `
  --python '.\development\tools\model_probe\prepare_tank.py'
```

脚本内的源目录和输出目录目前针对本机固定配置。换机器或换模型时，先调整脚本中的 `SOURCE` 和输出路径。此步骤只写开发工作区。

### 已成功加载版本的导出参数

| 参数 | V2 使用值 |
|---|---|
| 网格顶点缩放 | `model_scale = 2.0`，烘焙进网格数据 |
| 节点世界坐标位移 | 同步乘 `2.0`，按父对象到子对象的顺序恢复变换 |
| 场景单位 | `METRIC`，`scale_length = 0.01` |
| FBX 轴向 | `axis_forward='-Z'`、`axis_up='Y'` |
| 单位换算 | `apply_unit_scale=True` |
| 输出对象 | `MESH`、`EMPTY` |
| 贴图 | `path_mode='COPY'`、`embed_textures=True` |
| 动画 | `bake_anim=False` |

网格和节点必须使用一致的尺度。仅缩放外观网格，或仅修改 FBX 单位元数据，都可能使模型与炮塔、挂点脱离。

## 5. 在 Toolkit 中导入并绑定

1. 用 `development/tools/modeling/WGRD-Toolkit.cmd` 打开工具，加载上述独立工作区。
2. 选择 Mod `ztz85iia_model_probe`，确认目标为 `Type_85_IIA_CHI`。
3. 导入 `imports/ztz85iia-probe/m1_rigid_probe.fbx`，本次采用整车替换 `whole_unit`。
4. 保存单位源定义与模型资源，确认源定义引用 `@mesh "type_85_iia_chi.fbx"`。
5. 检查预览中的车体、炮塔、炮管、贴图和 LOD，并确认编辑属于当前 Mod，状态为 `Active mod ztz85iia_model_probe`。
6. 检查报告是否有 `edits skipped` 或绑定冲突。本次成功导入显示 41 个预览部件；该数量仅用于本样例核对。

本次还通过 Toolkit 的本地 MCP 接口执行过单位选择和模型导入：`gui_units_list`、`gui_unit_select`、`gui_model_import_fbx`。调用需要使用当前 revision，避免使用旧状态。会话配置和令牌属于本机临时文件，不写入文档或 Git。

准备阶段如出现 `Mod source identity changed during preparation`，重新选择当前 Mod 后检查状态。本次曾出现过跳过编辑的问题，不能把预览出现模型当作已保存成功。

## 6. 回读模型，先排查尺度与坐标

使用 [compare_space.py](development/tools/model_probe/compare_space.py) 在 Blender 中分别导入原版 FBX 和 **Toolkit 保存后的 FBX**，测量所有网格的世界坐标包围盒，并记录关键骨骼矩阵。检查最终转换产物，不能只检查导入前的源 FBX。

本次记录：

| 模型 | 回读后的包围盒尺寸 X / Y / Z |
|---|---|
| 原版 Type_85_IIM | `0.179880 / 0.071675 / 0.100975` |
| 加载失败的 V1 M1 | `9.801448 / 3.533626 / 3.847878` |
| 加载成功的 V2 M1 | `0.196029 / 0.076958 / 0.070673` |

这些数值是该回读流程中的坐标值，不直接代表米；它们用于比较量级与坐标一致性。

V1 的主要异常是模型整体约大了 50 倍，且网格发生米到厘米的 100 倍转换，刚性节点位移却保留了原来的数值。V2 同时统一网格和节点缩放，并调整单位元数据、导出轴向；重新打包后用户确认模型可见。本次没有逐项隔离这些参数，因此不将某一个参数认定为唯一原因。

对应记录位于 `development/build/modeling/ztz85iia-probe/space-comparison.json` 和 `space-v2.json`。失败 V1 的 FBX、单位源定义、加载器配置和完整安装包保留在 `development/build/modeling/m1-injection/failed-v1-*`。

## 7. 构建资源包并注入

安装前关闭游戏，记录当前游戏文件清单及哈希，并备份当前数据 Mod 使用的基础归档。本次基础为已有的 Mod 0.4.0；这些备份不能混称为原版备份。

2026-12-06 先在 0.4.1 中移除 ZTZ-100 烟幕挂载并同步补丁模型包内 NDF；用户随后确认自动交战恢复，0.4.2 又按原样恢复该挂载。现在模型包内 NDF 直接还原为 0.4.0 的备份副本（`b338715d…`，`development/build/modeling/m1-injection/packs-0.4.0/`），与 0.4.2 数据包语义一致，加载器登记中的哈希也改回该值。

本次使用 Toolkit 的 **Repack** 构建资源包。该工具的构建与安装操作相连，确认游戏目录、清理范围及备份后再执行。构建输出位于 Mod 的 `.dist/`，然后安装到游戏的 `mods/ztz85iia_model_probe/`。

本机通过 MCP 执行 Repack 时遇到“GUI game field differs from loaded workspace”路径校验错误；检查实际目录后，改用 GUI 完成构建安装。没有通过更改游戏路径绕过校验。

### 本次安装到游戏目录的文件

| 相对游戏目录的路径 | 作用 |
|---|---|
| `version.dll` | WRG-Patcher 代理加载器 |
| `version_real.dll` | 本机 Windows `SysWOW64/version.dll` 的副本，供代理转发 |
| `mods/load_order.txt` | 启用 `ztz85iia_model_probe` |
| `mods/ztz85iia_model_probe/mod.json` | 模型包元数据 |
| `mods/ztz85iia_model_probe/blacktearemos_extensions.dll` | Toolkit 配套运行时扩展 |
| `mods/ztz85iia_model_probe/131544/NDF_Win.dat` | 包含新外观绑定的单位数据 |
| `mods/ztz85iia_model_probe/130278/131544/ZZ_3b.dat` | Toolkit 构建的资源归档 |
| `mods/ztz85iia_model_probe/48574/ZZ_1.dat` | Toolkit 构建的资源归档 |
| `mods/ztz85iia_model_probe/116084/130278/ZZ_1.dat` | Toolkit 构建的资源归档 |
| `mods/ztz85iia_model_probe/130278/131544/ZZ_1.dat` | Toolkit 构建的资源归档 |

共 10 个部署文件。加载器运行时还会生成 `mods/patcher.log`、`mods/patcher_version.txt` 等文件，它们与部署清单分开记录。

加载器将游戏的资源读取重定向到 Mod 包，模型注入未覆盖下列现有数据归档，也未修改 `WarGame3.exe`：

| 现有归档 | 注入前后保持一致的 SHA-256 |
|---|---|
| `Data/WarGame/PC/131544/NDF_Win.dat` | `7bcce13dd531b578e5231b2d9a2bf50e6fa852e02fbe1cd49c03672b8ad32dc0` |
| `Data/WarGame/PC/130278/131544/ZZ_Win.dat` | `5d0ee5e5fd7d4e3acf249c0cd24421468b895b21e358c494ecce3c7af8ebd603` |
| `Data/WarGame/PC/116084/130278/ZZ_4.dat` | `6757317d0d60d91c4143cde2de6cb9057ee23590ec0085b3eed768e3f59a7ffb` |

[install_probe.py](development/tools/model_probe/install_probe.py) 记录了首次部署时的文件预检、复制、哈希校验和控制器登记逻辑。它要求已有安装前快照与编译后的控制器，遇到现有登记或未知文件会停止；它并非通用的一键更新脚本。V2 更新通过 Toolkit GUI 安装，并同步更新了控制器配置中的包哈希。

## 8. 接入原版 / Mod 切换控制器

只恢复三个基础数据归档会留下模型加载器，仍可能读入模型包中的 NDF。因此，本次给控制器增加了模型加载器登记和切换逻辑，源码为 [Controller.cs](development/tools/controller/Controller.cs)。

本机登记文件：

```text
controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml
```

登记内容包括游戏绝对路径、配置版本、启用状态、模型包校验项，以及两个代理 DLL 的哈希。XML 声明使用 `encoding="utf-8"`。

- 启用 Mod：验证模型包与 DLL 缓存，从控制器对象缓存恢复两个代理 DLL。
- 恢复原版：将两个代理 DLL 移入控制器的 `loader-disabled/<事务号>/` 目录，保留可恢复副本；模型包可以留在 `mods/` 中，但不再通过该代理加载。
- 真正切换基础归档前先停用代理，基础切换成功后按目标状态恢复代理。
- 已处于目标数据状态时，也同步代理状态。
- 每次重新 Repack 后更新登记中的包哈希，避免把正常更新识别为损坏。

控制器入口为项目根目录的 `RDModController.cmd`。新增逻辑已通过临时目录中的回归检查，包括恢复时停用代理、启用时从缓存恢复，以及遇到未知 DLL 时停止；本轮没有为验证该逻辑反复切换真实游戏。

模型包包含完整的外观 NDF。以后更新单位数据时，需要同时检查模型包内 NDF 是否仍与数据 Mod 一致，避免运行时重定向覆盖后续数值修改。

## 9. 校验与游戏确认

[verify_injection.py](development/tools/model_probe/verify_injection.py) 执行只读检查：

1. 比较已安装文件、控制器和 DLL 缓存的 SHA-256。
2. 比较安装前记录的基础归档，确认模型安装没有改写它们。
3. 解包模型包 NDF，确认 `Unit_Type_85_IIA_CHI` 唯一存在。
4. 沿目标单位的外观引用检查高、中、低三个 Mesh 路径。

本次 V2 回读得到新的 ApparenceModel 对象 `126258`，三个路径分别为：

```text
GameData:/Assets/3D/Units/ZZ_Type_85_IIA_CHI/ZZ_Type_85_IIA_CHI.Ase2NdfBin
GameData:/Assets/3D/Units/ZZ_Type_85_IIA_CHI_mid/ZZ_Type_85_IIA_CHI_mid.Ase2NdfBin
GameData:/Assets/3D/Units/CHI/LODS/ZZ_Type_85_IIA_CHI_low.Ase2NdfBin
```

安装审计目录中的 `before.json`、`install-events.jsonl`、`installed.json`、`installed-v2.json`、`verification.json` 保存了本机详细清单和哈希。安装阶段记录中的 `game_launched=false` 是当时的状态，校验脚本本身也不启动游戏；该字段不代表后续没有启动。

验证应分开记录：

| 层次 | 本次结果 |
|---|---|
| 部署文件与基础归档校验 | 通过 |
| 单位外观引用回读 | 通过 |
| 加载器资源重定向 | 日志有对应记录 |
| 游戏军械库显示 M1 | 用户已确认加载成功 |
| 炮塔动画、战斗动作、LOD 与特效完整适配 | 尚未完成 |

加载器日志成功只能证明加载和重定向链路生效。模型是否可见，需要游戏画面确认。后续修改优先做文件校验和模型回读，必要时再启动游戏。

## 10. 已知问题与后续记录

### ZTZ-100 主炮无法自动瞄准和开火，后续处理

用户实战反馈：调整后的 ZTZ-100 坦克主炮不会自动瞄准敌人并开火，用户报告复现率为 100%。原因未知，尚未开展定位。本项单独记录，不与 ZTZ-85-IIA 换模后的外观动作问题合并归因。

### ZTZ-85-IIA 换模后的炮塔与炮管动作异常，后续处理

用户观察到，军械库中原版坦克会让炮塔左右约 20° 往复摆动；当前注入的 M1 炮塔不动，炮管左右摆动。本轮只记录，保留已成功加载的版本。

用户补充的实战表现：

- 换模后的 ZTZ-85-IIA（用户称“852A”）可以正常自动开火。
- 攻击侧面大角度的敌人时，炮塔不转，炮管向侧面最多转动约 20°。
- 炮弹仍从正确的炮口位置飞出，沿偏离炮管朝向的斜向弹道命中敌人。

这些表现不能简单归结为炮栓或炮管完全被错误绑定到炮塔基座。用户推测仍有尚未调查清楚的模型骨架绑定问题，具体原因未确认。本轮只补充记录，不修改模型或武器绑定。

后续检查 `Tourelle_01` 与 `Axe_Canon_01` 的实际网格归属、父子层级、局部轴向和蒙皮权重，并对照 `TCosmeticTurretOperatorDesc` 的 `ZAxisNode`、`YAxisNode`，分别核对玩法瞄准、外观转向和发射挂点。上述内容是排查方向，尚未确认具体原因。节点名称存在并不代表动画绑定正确。

### 问题 3：ZTZ-85-IIA 负重轮旋转轴异常，后续处理

用户实战反馈：换模后的 ZTZ-85-IIA（“852A”）负重轮位置和初始摆放正常，但行进时绕竖直轴在水平方向旋转，没有绕车轮轴滚动。用户观察到旋转速度似乎正常。

用户推测问题来自模型注入后的旋转逻辑绑定，具体原因尚未确认。本轮只记录，不调整模型、节点或动画。该反馈补充了转换时“固化车轮网格”的说明：源履带骨架虽已移除，游戏运行时仍会驱动相关部件，不能据此认定车轮在游戏中保持静止。

### 其他未完成项

- 军械库背景和大角度旋转镜头时的轻微异常已记录，按用户要求延后处理。
- 转换阶段已固化履带和车轮网格；游戏内负重轮存在上述旋转轴异常，履带运动效果尚待核对。额外机枪主要作为外观。
- 材质采用三套简单贴图，未完成 WARNO 材质效果的完整转换。
- Toolkit 曾报告 11,914 个三角面中有 5 个绕序相关警告，本次保留原面朝向，没有全模型翻面。
- LOD 优化、发射挂点、阴影、损毁模型、战斗中的炮塔与炮管动作仍需后续分别验证。

本次确认范围为：新 M1 外观已经能够在红龙的 ZTZ-85-IIA 兵牌上加载显示。
