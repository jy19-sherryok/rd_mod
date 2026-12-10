# ZTQ-15 单位与模型注入（2026-12-07）

为中国新增 ZTQ-15 轻型坦克：克隆美国 M8 AGS 的全套单位数据，替换为下载的 ZTQ-15 模型并按红龙枢轴拆分绑定，立绘使用模型商店页截图。

## 1. 源模型与许可

- 作者 KojfDiscord，[ZTQ-15 (Armored Warfare)](https://sketchfab.com/3d-models/ztq-15-armored-warfare-9c4cbc8f3c624625a1621032d7f58dc1)，许可 **CC BY 4.0**。
- 通过已登录的 Sketchfab 页面下载原始包：`ZTQ-15.obj`（18.8 MB）+ MTL + 贴图（漫反射/法线/AO/玻璃）。
- 源 OBJ 为 36 个命名分件（Armored Warfare 游戏模型）：车体、炮塔、炮管、炮盾、左右履带、左右悬挂、裙板、反应装甲块、APS、烟幕、天线等，共 213,624 三角面，Z 向上、车头朝 -Y。

## 2. 拆分与绑定

脚本：[prepare_ztq15.py](../../../tools/model_probe/prepare_ztq15.py)。

1. 按名称分组：车体 + 裙板 + 车体反应装甲 → `Chassis_geometry`；炮塔壳 + 炮塔反应装甲 + APS + 烟幕 + 护栏 + 同轴机枪 + 天线 → `Tourelle_01_geometry`；炮管 + 炮盾 → `Canon_01_geometry`。
2. 左右悬挂各含 370 个碎块。按六个负重轮中心（Y = 1.81 / 1.07 / 0.34 / -0.49 / -1.42 / -2.36，Z = 0.56）以半径 0.31 做球选分离，得到每侧 6 个完整轮组。
3. 整体旋转 +90°，使车头朝 +X、翼展沿 Y；缩放至 20 个导出单位（FBX 外接尺寸 **0.1999 / 0.0716 / 0.0733**），与 ZTZ-100 的 0.2005 同量级。
4. Decimate：车体 0.09、炮塔 0.09、炮管 0.60、履带 0.05、每个轮 0.25，最终 **21,000 三角面**（源 213k）。
5. 材质保留原 OBJ 的漫反射贴图（导出内嵌）。
6. 节点：`Chassis`、`Tourelle_01`（炮塔环中心）、`Axe_Canon_01` → `Canon_01`（炮耳）、`Fx_Tourelle1_Tir_01`（炮口）、12 个 `Roue_Elev_*`/`Roue_*` 轮组、`Chenille_Gauche_01`/`Chenille_Droite_01`、`Fx_Moteur`/`Fx_Incendie`/`Fx_Stress_*`/`Fx_Fumee_Chenille_*`。
7. Toolkit 保存后的 FBX 回读：尺寸 0.1999 / 0.0716 / 0.0733，`Chassis`、`Tourelle_01`、`Axe_Canon_01`、`Canon_01` 基底正常，51 根骨骼含 12 个轮组。

已知限制：Toolkit 未给两条履带生成 `Chenille_*` 骨骼，履带网格随 `Chassis` 渲染，游戏内履带纹理滚动可能不生效。

## 3. 单位数据

克隆美国 M8 AGS（object 19477）为 `XJU9_ZTQ15_CHI`，保留其全套数据（105 mm 机关炮与并列武器、价格 [55,70,70,70,70]、1992 年、机动/装甲），仅改：

| 项目 | 值 |
| --- | --- |
| 名称 | `ZTQ-15`（新 token `9a7c150000000001`，12 个语言词典均写入） |
| 国别 | `MotherCountry = CHI`、`Nationalite = 1`、国旗纹理 CHI |
| 展馆 | `@showroom "PACT"` |
| 序列 | 移除克隆继承的 3 条美军卡组 `@membership`，由中国国家卡组按国别归入 |
| 模型 | 三档 `ZZ_XJU9_ZTQ15_CHI`，操作器 `Tourelle_01`/`Axe_Canon_01` |
| 立绘 | 新纹理 `GameData:/Assets/2D/Interface/Common/UnitsIcons/OTAN/ZZ_XJU9_ZTQ15_CHI.png` |

## 4. 立绘

使用 Sketchfab 模型页截图（`page-clean.png` 裁剪 430,230–1030,650），按零售 M8 AGS 的 164×84 BC1 卡图规格重编码：

- 在嵌套立绘包 `pc\texture\pack\commoninterface.ppk` 内新增纹理条目 `...\unitsicons\otan\zz_xju9_ztq15_chi.tgv`（`Edat.add_sibling`，排序在 `zippo.tgv` 之后）。
- 在 NDF 字符串表末尾追加新 `FileName` 字符串，并把单位 `TextureForInterface` 指向它（旧字符串索引保持不变）。

## 5. 部署

与 ZTZ-100、J-20 共用加载入口 `mods/ztz85iia_model_probe/`：

- `131544/NDF_Win.dat`：新单位 + 立绘路径 + 国家卡组点数 100
- `130278/131544/ZZ_1.dat`、`116084/130278/ZZ_1.dat`：ZTQ-15 网格/骨骼
- `130278/131544/ZZ_3b.dat`：材质
- `130278/131544/ZZ_Win.dat`：ZTQ-15 / J-20 名称词条
- `116084/130278/ZZ_4.dat`：立绘包
- `mod.json` 与控制器 `model-loader.xml` 哈希已更新，10 项校验一致，`load_order.txt` 只加载 `ztz85iia_model_probe`

## 6. 游戏内核对

中国坦克卡组查 ZTQ-15：名称、立绘、M8 AGS 的全套数值/武器；模型比例、炮塔旋转、主炮俯仰、12 个负重轮滚动、履带与地面效果。
