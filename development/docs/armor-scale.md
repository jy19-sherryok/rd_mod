# 地面装甲模型校准 0.42.4

## 0.42.4 装甲车增补

三张卡均从 Brainstorm 载入，序列号 1051–1053。ZTZ-96B、ZTL-11、ZTD-05 分别用履带、轮式、两栖履带移动，售价 130、70、65。全部进入 TNK，均有 8 发主动烟雾。ZTD-05 仅有坦克版，未增加组卡搭乘关系。

| 车型 | 校准尺寸与参考 | 保留和调整的部分 |
| --- | --- | --- |
| ZTZ-96B | 采用 [WEG 车型资料](https://www.scribd.com/document/730709731/WEG-Tanques-Chineses-2023) 的 96 系列炮向前 10.65 m、宽 3.45 m。[96B 独立条目](https://armsnet.app/equipment/286651ea-6b13-48d5-57d7-08ded044b36a) 宽度有差异，按带附件整车估算。 | `ztz96b.zip`。保留沙色数码迷彩、红旗、磨损和侧裙轮廓。调平主炮，单独校准炮管前伸量。 |
| ZTL-11 | [Military Factory](https://www.militaryfactory.com/armor/detail.php?armor_id=1190) 列长 8 m、宽 3 m。结合侧视图，把 8 m 作为车体参考，炮口前伸后约 9.72 m，带附件宽约 3.02 m。 | `chinese-zlt-11.zip`。保留源林地迷彩、星徽和 TJ717。分离内层车体、炮塔壳体，内收底层，保留外部装甲与原 UV。四轴轮胎减面后按实际最低点重新接地。 |
| ZTD-05 | 按 [Army Recognition](https://www.armyrecognition.com/military-products/army/main-battle-tanks/amphibious-tanks/ztd-05-china-uk) 的 9.50 × 3.37 m 校准带挡浪板状态，保留所给 AG 模型顶部布局。 | `odztd-05ag-aav-05.zip`。源文件以材质区分部件，重新投射海洋数码迷彩，区分车窗、灯、钢件、履带和橡胶。校正炮塔侧面零件绕序，清理车顶机枪退化面，按轮毂和轮胎拆出十二个轮组。 |

三份 ZIP 及原图均由用户提供，保存在本地 `development/build/model-sources/CHI`。下载的多角度实车和示意图仅供比对，网址与图片同名，保存在 `development/build/modeling/armor/three`。核对车首、履带和轮距、侧板坡度、炮塔、天线及挡浪板。底部缺少完整实车正投影依据，主要检查源几何和接地。

### 复现与离线检查

1. 用 Python 运行 `model_probe/assault_art.py`，每车生成独立 4096 × 4096 外链图集。使用 NumPy、Pillow、OpenCV 和 SciPy。
2. 用 Blender 后台依次运行 `model_probe/prepare_armor_refresh.py`、`model_probe/armor_triangles.py`、`audit/armor_views.py`，分别追加 `-- Z96B ZTL11 ZTD05`。另运行 `audit/armor_rigs.py` 核对车轮、炮口、炮塔和材质。以上脚本路径相对 `development/tools`。
3. 用 Python 运行 `audit/armor_depth.py Z96B ZTL11 ZTD05`。三车均无同向重复三角面。以 12° 仰角每 10° 采样，间距小于 0.004 场景单位的可见像素均值分别为 0.94%、0.39%、0.99%。ZTL-11 调整前为 5.59%。该指标包括接缝，不能直接判定实际闪烁。
4. 导入后核对各自的 `@mesh` 和实际生成的 FBX。若 Toolkit 等待面向确认，先检查源模型和退化面。对各自的活动单位文件运行 `strip_pilots.py`，重载并重新打包。回读 SPK 检查 11 辆装甲车的外包尺寸及本批顶点缓冲区。与 0.42.3 相比新增三组网格，原有 38 组顶点数据未变。

### 安装回读和军械库观察

0.42.4 安装后核对了 13 个文件。原有 18 份非空出场搭乘清单逐项相同，ZTD-05 自身可由玉清级登陆艇运载。冷启动进入离线军械库，中国坦克栏显示 18 项。三辆车均能选中，96B 显示沙色涂装与红旗，ZTL-11 车号可见，05 显示海洋数码迷彩、星徽和挡浪板。未验证实战涉水、行驶、开火或全视距闪烁。

## 标尺和口径

从原版 19391 的 `m1a2_abrams.ase2ndfbin` 回读纵向 2160.3、横向 802.3。按 [GDLS M1A2 规格](https://international.gdls.com/english/products/ABRAMS/M1A2.pdf) 的炮向前 387 英寸和车宽 144 英寸分别换算，取平均得到 219.561 游戏单位／米。Blender 场景对应 2.19561 单位／米。炮管单独配长，车体围绕自身中心定位。车宽以车体附件为界，顶部天线不计入炮塔顶高。

| 游戏条目 | 车体长 m | 车宽 m | 炮向前总长 m | 依据与不确定性 |
| --- | ---: | ---: | ---: | --- |
| ZTZ-99A、99B | 约 7.3（参考） | 3.50 | 11.00 | [国防部报道](https://www.mod.gov.cn/gfbw/spbb_214126/mtbd/4870795.html) 和[车型研究](https://www.mnd.gov.tw/NewUpload/202205/4.%E4%B8%AD%E5%85%B1ZTZ99A%E6%88%B0%E8%BB%8A%E4%BD%9C%E6%88%B0%E6%95%88%E8%83%BD%E4%B9%8B%E7%A0%94%E7%A9%B6_415320.pdf)。以含后油桶、炮向前的外包全长和全宽校准。保留源模型纵向布局和高度。99B 沿用 99A 底盘和炮管，保留 SCV 榴弹站。 |
| ZTQ-15 | 7.50 | 3.30 | 9.20 | [Weaponsystems 资料](https://weaponsystems.net/system/1631-ZTQ15)，炮塔顶约 2.50 m。 |
| ZTZ-100、Type 100 SCV | 约 7.39 | 约 3.675 | 9.485（坦克） | [MENG 1∶35 模型](https://www.1999.co.jp/eng/11446695) 长 271 mm、宽 105 mm，按侧视比例推车体长，参考[阅兵影像](https://www.news.cn/20250903/4b78f31cfef4412fbd050f2e982ac3f8/c.html)。两车共用估值，SCV 炮口未超出车体。无原厂尺寸，精度受套件和透视影响。 |
| ZBD-04A | 7.20 | 3.20 | — | [Weaponsystems 资料](https://weaponsystems.net/system/398-CC04%20-%20ZBD04A)。 |
| ZBL-09 运输和指挥 | 8.00 | 3.01 | — | [Forecast International 车型资料](https://www.forecastinternational.com/archive/disp_pdf.cfm?DACH_RECNO=1188#page=2)，车体高按 2.10 m。 |

## 重建

先按现有模型制作说明生成专属贴图、原始 `ZTQ.blend` 和各车 `cargo.blend`。下列 PowerShell 命令在仓库根目录运行。Python 环境需有 Shapely 2.1、NumPy、Numba 和 Pillow。Blender 使用项目已有的 4.5 版。

```powershell
$blender = 'development/tools/modeling/blender-4.5.17-windows-x64/blender.exe'
$probe = 'development/tools/model_probe'
$audit = 'development/tools/audit'
$vehicles = 'Z100','Z100FS','Z99A','Z99B','Q15','ZBD04A'
python "$probe/armor_paint.py"
& $blender -b --factory-startup --python-exit-code 1 -P "$probe/armor_triangles.py" -- ZTQ
python "$probe/ztq_panels.py"
& $blender -b --factory-startup --python-exit-code 1 -P "$probe/prepare_armor_refresh.py" -- --preview @vehicles
& $blender -b --factory-startup --python-exit-code 1 -P "$probe/prepare_road.py" -- --preview --ifv
& $blender -b --factory-startup --python-exit-code 1 -P "$probe/armor_triangles.py" -- @vehicles ZBL09 Z09CMD
python "$audit/armor_depth.py" @vehicles ZBL09 Z09CMD
& $blender -b --factory-startup --python-exit-code 1 -P "$audit/armor_rigs.py"
& $blender -b --factory-startup --python-exit-code 1 -P "$audit/armor_views.py"
```

从源几何重新生成，避免重复缩放。ZTQ-15 每次更换源模型后需重新提取三角形，核对机枪区域、平面距离和贴图分区。两辆 100 的前段在原始坐标 X=5.55 截断，按各自上甲板高度接合。防护板在车体节点下，履带和轮轴独立。SCV 另保留外露弹体挂点。每个 FBX 经 Toolkit 导入后对实际 unit.wsd 调用 `strip_pilots.py`，确认重载无跳过项再 Repack。生成归档和第三方模型留在本地。

## 0.42.3 的整车替换

用户提供 `development/build/model-sources/CHI/chinese-ztz-99a.zip`。源文件位于两层内包 `source/ztz99a-war-thunder.zip` 和 `source/ZTZ99A.zip` 的 `ZTZ99A.obj`，按相邻 MTL 读取。工作区仅保留本地源包和导出结果。没有核实再分发授权。历史 3MF 拆件脚本不再进入生产配方。

* 先生成 Z100FS 的独立贴图和校准后的 Blender 文件。单独重建两辆 99 可运行 `python development/tools/model_probe/ztz99_art.py`，再对 `Z99A Z99B` 运行上述准备、导出三角形和验收步骤。整批重建时先生成 Z100FS。每次从 ZIP 解出相同的 199 个对象，保持同一坐标原点，按材质及活动件分组。保留车尾两只油桶、翼子板、侧裙和两侧轮组的相对位置，主炮回到水平零位。
* 车体跨三段同向重面 29,755 个，机枪座 863 个。按相同绕序查重，保留反向薄片。前翼子板外边缘的窄缝从内侧补衬。由车体中段到前方 2.8 m，五个截面的外侧上沿逐段降低，左侧约 15.1 cm、右侧约 12.3 cm。两侧附件不同，这里测量的是模型外轮廓。
* 对应 [2019 年阅兵照片](https://arabic.people.com.cn/n3/2019/1001/c31664-9619899.html)、[实车正面](https://mil.sina.cn/sd/2019-09-09/detail-iicezzrq4618280.d.html) 和[前斜视角](https://jmqmil.sina.cn/ifeng/doc-ifypsvkp3198276.d.html)，保留弧形翼子板下方可见的履带。按新车的前轮上方弧段取样，高度 2.10 至 2.70 场景单位。每车 9,552 个采样点均先命中车首件。旧装配的长垂板检查范围只适用于旧车。
* 99A 使用原车顶机枪。99B 去掉原机枪、供弹组件及立架，转接已校准的 SCV 武器站、俯仰轴和枪口。垫座固定在炮塔上，平射时每隔 10° 用三角网格检测与舱盖、瞄具、尾篮的干涉。
* 保留源图的数码迷彩、红星、纹理和 UV 分区，按 04A 调整中间调并用法线图强化小细节。99B 武器站保留 SCV 的明暗纹理并改为绿色。没有移植旧套件另画的 716、829 车号。贴图各自为 4096² 不透明图集。
* 开背面剔除检查六个正交方向和八个斜视角，输出图和参考图留在 `development/build/modeling/armor/zip99/`。未找到可靠实车底视图，底部仅核对源模型。99B 是按项目要求制作的改型。成品三角面 99A 为 113,275，99B 为 108,956，同向完全重面均为零。仰角 12° 环绕 36 个方位，间距小于 0.004 的采样占比均值分别为 0.849% 和 0.814%。该统计不能代替游戏内转动观察。

## 车首装配与旧卡清理

* 0.42.2 的 ZTZ-99A/B 使用 3MF 的 32 号前车体和一体弧形翼子板，另加下垂护板、加强筋和橡胶末端。原件 91、97 的长度和斜边匹配 85 号尾篮，10、26 为五管烟幕发射器。去掉原先额外添加在炮塔侧面的直板。
* ZTQ-15 的短护板独立挂在车体上，专属 4096 × 4096 贴图的第 14 格按从零起算供护板使用。保留玻璃和履带贴图区。
* 由原版快照恢复 ZTZ-85-IIA 的单位 20066、编组 54386 和兵牌。保留卡组编号 369 及与 85-II、85-III 的升级链。旧的 ZTQ-15 TEST 和 99A TEST 仍是内部数据模板，成品将其从可用单位及卡组注册表移除，关闭全部菜单标志并将可用卡数及各经验档数量归零。
* 取消空降栏 ZTQ-15 的选购和装载。原卡组编号 984、985 和 1017 不再使用。其余空降载荷保持 1015、1016、1018 至 1022。保留 `AB_126643` 的单位和编组导出路径、GUID 及内部关联。该记录不可选购，未写入空降载荷表。直接删除旧引用曾在读取旧 PROFILE 时导致游戏启动崩溃。构建不会改写玩家存档，游戏加载后可能清理失效卡位。

## 验证边界

* 近重合检查以六个正交机位记录两个向前表面间距。橙色小于 0.018，红色小于 0.004，单位为 Blender 场景单位。包含棱边和紧贴的零件，不能直接当作闪烁率。ZTQ-15 的 90°、仰角 2° 机位从 0.42.0 的 34.740% / 19.651% 降至 2.932% / 0.735%。另固定仰角 12° 且每 10° 取样，36 个机位的均值从 17.293% / 7.054% 降至 2.774% / 0.641%。
* 正面采样覆盖两车各自履带横向范围内缩 0.03、高 0.76 到 2.10 的区域。两辆 100 的四处共 36,808 个采样点最先命中车首部件。0.42.2 旧版两辆 99 和轻坦的六处另有 55,426 个采样点均被遮挡。反转面朝向后比较挡板内侧和履带外侧，仅对实际打到履带的射线测距，采样最小纵向间隙分别约 6.2 cm 和 2.0 cm。下方接地段可见。
* `armor_rigs.py` 核对接地、火炮端点、车顶武器父节点及 SCV 与 99B 遥控站一致性。`armor.verify_scale` 回读成品 SPK，原版 M1A2 未取整时为 219.557 单位／米，检查八个成品模型的外包尺寸。
* 0.42.3 冷启动后在军械库切换原版 85-IIA、新 99A 和 99B。两辆 99 均显示数码迷彩、后油桶和各自的车顶武器。99B 转塔时侧裙跟随车体，自动榴弹发射器随炮塔转动。未在游戏中完成车身环绕或全视距闪烁测试。
* 0.42.2 修正版冷启动进入离线卡组和军械库。中国坦克栏 15 项、空降栏 8 项。核对了沙漠涂装 ZTQ-15、ZTZ-99A、带自动榴弹发射器的 ZTZ-99B 和恢复的 ZTZ-85-IIA。与 0.42.1 对比，16,021 条导出路径全部保留。存档对象计数和界面可见数分开核对。
* 本轮离线遮挡检查和军械库观察未覆盖所有实物底视图和动态视角。后续按[所有模型的注入必检项](../../model.md#所有模型的注入必检项)保存六面和斜视依据。
* 实战仍需观察悬挂、转向、俯仰、开火、补给回挂及不同视距切换。离线检查不涵盖这些行为。
