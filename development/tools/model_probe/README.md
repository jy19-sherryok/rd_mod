# ZTZ-85-IIA 离线换模试验

2026-12-06。状态：已完成模型导入和单位源定义绑定，尚未形成可发布、可游戏验证的换模包。

本轮将“852A”对应到中国 **ZTZ-85-IIA**，单位对象 ID `20066`，内部名 `Unit_Type_85_IIA_CHI`。使用本机 WARNO 官方 `Mods/ExampleAssets/Meshes/M1_Abrams/M1_Abrams.blend` 作为可编辑样例。M1 仅用于验证转换流程。

## 已验证的部分

- Blender 4.5.17 可以打开官方样例：82 个对象、5,522 个多边形、4 个履带/轮组骨架，共 18 根骨骼。
- 修复样例中失效的 `E:/Meshes/...` 贴图路径，转换为三种简单漫反射材质。
- 在开发副本中冻结轮组骨架，保留车体、炮塔、炮管及其父子关系；炮塔等角色使用独立空节点，几何另加 `_geometry` 后缀。
- 删除第 3～5 炮塔的开火挂点，避免原单位只有两座炮塔时发生绑定冲突。额外机枪保留为外观，不增加游戏武器。
- FBX 内嵌贴图后，Toolkit 预览能显示车体、履带和机枪纹理。第一版仅带旁置贴图时被读作无贴图几何。
- Toolkit 0.13.6 将导入内容写入独立 Mod `ztz85iia_model_probe`，绑定现有 85-IIA 兵牌。最终载入状态为 `Active mod ztz85iia_model_probe`，没有第一版的 `1 edits skipped`。
- 最终预览有 41 个部件、3 个 LOD 槽。槽位数量不代表已制作三套优化模型。
- Toolkit 保存的 FBX 可被 Blender 重新导入：42 个对象、74 根生成骨骼。

## 原版绑定位置

| 项目 | 原版引用 |
|---|---|
| ApparenceModel 模块 | 29435 |
| Depiction | 42397 → 54387 |
| 高模 | `GameData:/Assets/3D/Units/CHI/Type_85_IIM/Type_85_IIM.Ase2NdfBin` |
| 中模 | `GameData:/Assets/3D/Units/CHI/Type_85_IIM_MID/Type_85_IIM_MID.Ase2NdfBin` |
| 主炮塔水平转轴 | `Tourelle_01` |
| 主炮俯仰转轴 | `Axe_Canon_01` |
| 副武器转轴 | `Tourelle_02` / `Axe_Canon_02` |
| 主炮开火挂点 | `Fx_Tourelle1_Tir_01` |
| 主炮俯仰范围 | -10°～+25° |

坦克适合作为第一种换模对象，但除炮塔旋转外，还需处理炮管俯仰、后坐、枪口位置、履带表现和损毁状态。

## 当前限制

**坐标轴仍需适配。** `-Z forward / Y up` 导出可直立显示，但主炮塔的本地 Z 旋转在预览中表现为倾斜。改用 `Y forward / Z up` 后，炮塔能在车体甲板平面内转动，整车的预览朝向又发生变化。当前保存的是后一版本；不能据此认定游戏内朝向、比例和俯仰已经正确。下一步需对比原版 FBX 的根变换、骨骼局部基底、导入归一化和引擎单位，避免只调外观相机掩盖问题。

Toolkit 仍提示 11,914 个三角形中有 5 个朝内。本轮选择保留样例面朝向，没有全模型翻面。动画页的部分特效挂点仍有警告，未验证开火特效、后坐、履带滚动、阴影、损毁模型或游戏内 LOD 切换。

本轮停在离线源文件和预览。没有点击 Repack，没有安装 WRG-Patcher，没有启动游戏，也没有切换当前 Mod。Toolkit 的 Repack 会连同安装一起执行，后续需要先接入控制器的备份、恢复和校验流程。

## 本地入口和文件

工具入口：`development/tools/modeling/WGRD-Toolkit.cmd`。

工作区：`development/build/modeling/toolkit-workspace`。打开后选择 `ztz85iia_model_probe`，在 Showroom 搜索 `Type_85_IIA_CHI`。若首次准备结束后列表为空，报告包含 `Mod source identity changed during preparation`，重新选择该 Mod 即可；本轮无需重新解包。

| 文件 | 用途 |
|---|---|
| `inspect_tank.py` | 用 Blender 后台检查官方 .blend 层级和材质 |
| `prepare_tank.py` | 从官方样例生成开发副本和内嵌贴图 FBX |
| `inspect_fbx.py` | 重新导入 FBX，记录对象和骨骼变换 |
| 工作区 `imports/ztz85iia-probe/` | 待导入的 .blend、.fbx 和素材记录 |
| 工作区 `mods/ztz85iia_model_probe/source/units/Type_85_IIA_CHI.unit.wsd` | Toolkit 保存的兵牌定义，含 `@mesh "type_85_iia_chi.fbx"` |
| 工作区 `mods/ztz85iia_model_probe/assets/meshes/type_85_iia_chi.fbx` | Toolkit 保存的模型 |
| `development/build/modeling/ztz85iia-probe/` | 原版绑定、回读、导入状态和游戏文件哈希报告 |

运行转换脚本时，需先把官方 `M1_Abrams.blend` 作为 Blender 输入文件；检查 FBX 的两个路径参数放在 `--` 后。脚本只写开发目录，不写游戏目录。

Git 只保存脚本和说明。WARNO/红龙资产、解包缓存、Toolkit 本体和本地连接凭据均留在忽略的开发目录中。

## 工具文档

- [Toolkit 模型导入与导出](https://blacktearemos.github.io/WGRD-Mod-Toolkit/tutorials/visuals/export-model/)
- [Toolkit 视觉参数](https://blacktearemos.github.io/WGRD-Mod-Toolkit/parameters/visuals/)
- [Toolkit 工作区和 Repack](https://blacktearemos.github.io/WGRD-Mod-Toolkit/guides/workspace/)
