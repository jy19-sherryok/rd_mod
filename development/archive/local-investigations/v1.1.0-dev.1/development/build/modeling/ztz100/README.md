# ZTZ-100 换模记录（2026-12-07）

仿照 [tank_model_creation.md](../../../../../tank_model_creation.md) 的 ZTZ-99A 流程，为中国 ZTZ-100（单位 `20067`，内名 `Unit_Type_85_III_CHI`，菜单名 `ZTZ-100`）制作并注入新的三维模型。

## 1. 源模型

- 作者 wannawow，[ztz-100战车（百式）—沙漠迷彩皮肤版](https://makerworld.com/zh/models/1775345)。
- 许可：Standard Digital File License（署名、个人使用）。本仓库不收录源文件。
- 下载内容：`source/ztz100-makerworld.zip`，含 6 个打印盘 GLB；`source/ztz100-assembly.pdf` 为作者提供的 28 页装配说明。
- GLB 为 1:35、多件拆分、按打印盘平铺，零件不在装配位置。原始下载链接带时效签名，重新获取时需从模型页导出。

## 2. 装配与减面

套件零件按打印盘平铺，无法直接整体导入。处理方式：

1. 用 Blender 导入全部 6 盘，按包围盒、四视图和装配说明识别出车体下壳（`Cube.205`）、上甲板（`Cube.181`）、后甲板（`Cylinder.063`）和无人炮塔/主炮一体件（`Cube.191`）。
2. 车体下壳居中，上甲板落到壳体上沿（由侧壁顶点的 90 分位高确定），后甲板落在甲板尾部；炮塔件整体抬到甲板上方，炮塔底部与甲板齐平。
3. 履带和轮组不采用套件的 200 余个履带块与分体轮，改为按套件轮廓重建：每侧 6 个负重轮、主动轮、诱导轮和履带环，保证红龙能独立驱动每个轮位和履带纹理。
4. 车体按 0.13、炮塔按 0.58 的 Decimate 比率减面，最终高模 **10,074 个三角面**（99A 为 12,974）。
5. 生成 64×64 迷彩、履带钢、轮胎、光学件四张贴图，按面主方向做平面 UV；导出前重算法线。

导出沿用 99A 已验证的轴向处理：`axis_forward='-Z'`、`axis_up='Y'`、`apply_unit_scale=True`、`METRIC`/`scale_length=0.01`，并把 FBX 坐标转换写入网格顶点和各枢轴局部基底。Toolkit 保存后的 FBX 回读包围盒为 `0.2005 / 0.0820 / 0.0655`，与 99A 的 `0.1952 / 0.0673 / 0.0590` 同量级；`Chassis`、`Tourelle_01`、`Axe_Canon_01`、`Canon_01` 的静止矩阵与游戏原有 Type_85_III 一致。

节点层级：

```text
Chassis
├── 车体、侧裙、履带、12 个轮组（Roue_Elev_* / Roue_*）
├── Tourelle_01
│   ├── Axe_Canon_01 → Canon_01 → Fx_Tourelle1_Tir_01
│   └── Tourelle_02 → Axe_Canon_02 → Canon_02 → Fx_Tourelle2_Tir_01（12.7 遥控武器站）
└── Fx_Moteur / Fx_Incendie / Fx_Stress_01/02 / Fx_Fumee_Chenille_D1/G1
```

## 3. Toolkit 导入与构建

- 工作区 `development/build/modeling/toolkit-workspace`，Mod `ztz99a_chi`，单位 `Unit_Type_85_III_CHI`（catalogue index 2369，object id 20067）。
- 通过本地 MCP 桥（`tools/model_probe/toolkit_client.py`）选择单位后，以 `whole_unit` 导入 `ztz100.fbx`；Toolkit 生成 3 档 LOD、24 个预览部件、51 根骨骼，并写入 `assets/meshes/type_85_iii_chi.fbx`。
- **构建阻塞**：Repack 的 unit-clone 回放报 `Firing event weapon_effet_tag3 resolves to 3 mounts; select an unambiguous event`。原因是数据 Mod 给该车加了同轴机枪和烟幕，三个挂载共用 `weapon_effet_tag3`。处理：在单位源定义中为两个额外挂载分配 `weapon_effet_tag4`/`weapon_effet_tag5`，并在 Actions 表中以别名指向原 tag3 的复合事件（同一套机枪效果）。主炮 tag1/tag2 不受影响。
- **MCP Repack 限制**：`gui_mod_repack`/`gui_confirmation_respond` 报 `The GUI game field differs from the loaded workspace's game directory`。工作区路径与游戏路径在本机磁盘上一致；改用 GUI 自身的 Repack 按钮与 `Delete + Repack` 确认框完成构建。MCP 的 Workspace/Mod 选择、单位选择、模型导入、状态读取均正常。
- 构建产物：`mods/ztz99a_chi/.dist`，8 个文件；其中 `131544/NDF_Win.dat`、两个 `ZZ_1.dat`、`48574/ZZ_1.dat`、`ZZ_3b.dat`、`ZZ_Win.dat` 被替换进当前加载入口 `mods/ztz85iia_model_probe/`，保留原有 `ZZ_4.dat` 立绘包。

## 4. 数据与校验

- 构建后的 NDF 中，单位 `20067` 的三档模型路径为：
  - `GameData:/Assets/3D/Units/ZZ_Type_85_III_CHI/ZZ_Type_85_III_CHI.Ase2NdfBin`
  - `GameData:/Assets/3D/Units/ZZ_Type_85_III_CHI_mid/ZZ_Type_85_III_CHI_mid.Ase2NdfBin`
  - `GameData:/Assets/3D/Units/CHI/LODS/ZZ_Type_85_III_CHI_low.Ase2NdfBin`
- 主、副炮塔操作器仍为 `Tourelle_01`/`Axe_Canon_01` 与 `Tourelle_02`/`Axe_Canon_02`。
- 23 个国家通用卡组的激活点数在候选 NDF 中为 60，部署脚本用 `combat_changes.json` 的 `national_deck_points` 重新补到 100（`deck totals {100}`）。
- `mesh_all.spk` 由 175,440,252 增至 175,613,692 字节，`skeleton_all.spk`/`skeleton_us.spk` 各增加 27,992 字节，且首次出现 `zz_type_85_iii_chi`；模型确实进入归档。
- 控制器登记 `controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml` 的 10 项校验哈希与安装文件全部一致；`mods/load_order.txt` 恢复为只加载 `ztz85iia_model_probe`。

## 5. 部署文件（相对游戏目录）

| 文件 | 作用 |
| --- | --- |
| `mods/ztz85iia_model_probe/131544/NDF_Win.dat` | 单位数据 + ZTZ-100 新外观引用 + 国家卡组点数 |
| `mods/ztz85iia_model_probe/130278/131544/ZZ_1.dat` | 模型网格、骨骼 |
| `mods/ztz85iia_model_probe/116084/130278/ZZ_1.dat` | 骨骼 |
| `mods/ztz85iia_model_probe/48574/ZZ_1.dat` | 资源 |
| `mods/ztz85iia_model_probe/130278/131544/ZZ_3b.dat` | 材质纹理 |
| `mods/ztz85iia_model_probe/130278/131544/ZZ_Win.dat` | 本地化 |
| `mods/ztz85iia_model_probe/mod.json` | 包清单 |
| `controller-data/.../model-loader.xml` | 加载器登记哈希 |

安装前快照、哈希与候选记录在 `development/build/modeling/ztz100/deploy/`。

## 6. 待确认

游戏内验收仍需按 99A 的检查表逐项确认：中国卡组与军械库中的名称/立绘/模型、炮塔水平转动与主炮俯仰、正面/侧面/正后方瞄准、开火火光与弹道起点、车轮滚动与履带侧别、拉远拉近和损毁档切换。
