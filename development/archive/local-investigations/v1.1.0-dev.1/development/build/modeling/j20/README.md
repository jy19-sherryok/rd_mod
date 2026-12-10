# 歼-20 单位与模型注入（2026-12-07）

为中国新增一个歼-20 飞行单位：克隆中国 J-7C，整卡 4 架，只保留一门 23 mm 机炮并把它放在机头左侧，替换为下载的 J-20 三维模型。

## 1. 源模型

- 作者 andertan，[Chengdu J-20 Fighter](https://sketchfab.com/3d-models/chengdu-j-20-fighter-817bcfb55c3e4fcb864e4296e2e57a95)，许可 **CC BY 4.0**（署名、允许商用与改编）。
- 通过已登录的 Sketchfab 页面下载原始 `.blend`（2.4 MB）。原始文件含 36 个对象、5,015 个基础三角面，主要细节来自 Subdivision 修改器；按视口级别求值后为 219,002 三角面。
- 原文件里的 `Cube.001` 是一段 29 单位长的展示轨道，不属于飞机，已删除。

## 2. 模型处理

脚本：[prepare_j20.py](../../../tools/model_probe/prepare_j20.py)。

1. 删除展示轨道；把 Subdivision 降到 1 级后应用修改器，合并全部部件为单一机体网格，最终 **20,446 三角面**。
2. 38 个材质槽按名称归并：含 `glass` 的 4 个槽改为透明座舱材质，其余使用生成的 512×512 深灰隐身蒙皮贴图（带轻微面板线噪声）。
3. 以 J-7C 导出 FBX 为参照（`0.3323 / 0.1511 / 0.0875`）统一尺寸：机头朝 +X、翼展沿 Y、机腹最低点对齐 `Z=-0.0316`；导出后包围盒 `0.3323 / 0.2093 / 0.0521`，与 J-20 真实长宽比一致。
4. 新增机炮：机头左侧 `(nose-0.06, +0.012, 0)` 处 0.06×0.006×0.006 的炮管，挂在 `Tourelle_01 → Axe_Canon_01 → Canon_01` 下，炮口 `Fx_Tourelle1_Tir_01` 位于管口。
5. 其他挂点：`Fx_Reacteur`、`Fx_Stress_01/02`、`Fx_Vortex_D/G`。导出沿用 ZTZ-99A 的轴向转换（`-Z forward / Y up`、`scale_length=0.01`、内嵌贴图）。
6. Toolkit 保存后的 FBX 回读：尺寸 `0.3323 / 0.2093 / 0.0521`，`Chassis`、`Tourelle_01`、`Axe_Canon_01`、`Canon_01` 的静止矩阵与 J-7C 完全同型。

## 3. 单位数据

Toolkit 工作区 `ztz99a_chi`，克隆 `J7C_CHI`（unit index 1155，object 20690）为 `XJU9_J20_CHI`（object 127123，构建后 NDF 内 126388）。

| 项目 | 值 |
| --- | --- |
| 名称 | `J-20`（新本地化 token `fa20c0de00000001`，12 个语言词典均写入） |
| 国别 / 军种 | CHI / 空军（Plane） |
| 价格 / 年份 | 180 / 2025 |
| 每卡架数 | `NbUniteInCompagnieToSpawn = 4`、`NbUniteInCompagnieMax = 4`（克隆出独立 CompanyDescriptor `126364`，原 J-7C 仍为 1 架） |
| 武器 | 仅保留 `tourelle1` 的 GSh-23 23 mm 机炮（tag1），删除导弹炮塔与 `MissileCarriage` 模块 |
| 模型 | 三档 `ZZ_XJU9_J20_CHI` 路径，操作器 `Tourelle_01`/`Axe_Canon_01` |
| 立绘 | 仍沿用 J-7C 的 `J7C_CHI.png`（新贴图条目需要新增 NDF 字符串，尚未做） |

构建时曾报 `carriage generation failures ... 2 carriage weapons need station groups`：克隆保留了 J-7C 的导弹挂架数据，而新模型没有挂架节点。删除 `MissileCarriage` 模块后构建通过。

## 4. 部署

产物替换进现有加载入口 `mods/ztz85iia_model_probe/`（与 ZTZ-100 同包）：

- `131544/NDF_Win.dat`：新增单位 + 国家卡组点数补到 100
- `130278/131544/ZZ_1.dat`、`116084/130278/ZZ_1.dat`：J-20 网格与骨骼（`skeleton_*` 内已含 `xju9_j20_chi`）
- `130278/131544/ZZ_3b.dat`：材质贴图
- `130278/131544/ZZ_Win.dat`：J-20 名称词条
- `mod.json` 与控制器 `model-loader.xml` 哈希已更新

Toolkit 的 Repack 会再次把 `ztz99a_chi` 写入 `mods/load_order.txt`，部署脚本已恢复为只加载 `ztz85iia_model_probe`，10 项加载器校验全部一致。

## 5. 游戏内核对

中国空军卡组查 J-20：名称、价格、整卡 4 架、机头左侧机炮；模型比例、朝向、机炮火光位置和飞行姿态。立绘仍是 J-7C，如需可后续制作独立卡图。
