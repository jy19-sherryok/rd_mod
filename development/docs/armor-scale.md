# 地面装甲模型校准 0.42.2

## 标尺和口径

从原版 19391 的 `m1a2_abrams.ase2ndfbin` 回读纵向 2160.3、横向 802.3。按 [GDLS M1A2 规格](https://international.gdls.com/english/products/ABRAMS/M1A2.pdf) 的炮向前 387 英寸和车宽 144 英寸分别换算，取平均得到 219.561 游戏单位／米。Blender 场景对应 2.19561 单位／米。炮管单独配长，车体围绕自身中心定位。车宽以车体附件为界，顶部天线不计入炮塔顶高。

| 游戏条目 | 车体长 m | 车宽 m | 炮向前总长 m | 依据与不确定性 |
| --- | ---: | ---: | ---: | --- |
| ZTZ-99A、99B | 7.30 | 3.50 | 11.00 | [国防部报道](https://www.mod.gov.cn/gfbw/spbb_214126/mtbd/4870795.html) 和[车型研究](https://www.mnd.gov.tw/NewUpload/202205/4.%E4%B8%AD%E5%85%B1ZTZ99A%E6%88%B0%E8%BB%8A%E4%BD%9C%E6%88%B0%E6%95%88%E8%83%BD%E4%B9%8B%E7%A0%94%E7%A9%B6_415320.pdf)。炮塔顶 2.37 m，烟幕弹架收在车宽范围内。99B 沿用 99A 底盘和炮管，保留 SCV 榴弹站。 |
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
python "$probe/armor_source.py"
python "$probe/armor_paint.py"
& $blender -b --factory-startup --python-exit-code 1 -P "$probe/armor_triangles.py" -- ZTQ
python "$probe/ztq_panels.py"
& $blender -b --factory-startup --python-exit-code 1 -P "$probe/prepare_armor_refresh.py" -- --preview @vehicles
& $blender -b --factory-startup --python-exit-code 1 -P "$probe/prepare_road.py" -- --preview --ifv
& $blender -b --factory-startup --python-exit-code 1 -P "$probe/armor_triangles.py" -- @vehicles ZBL09 Z09CMD
python "$audit/armor_depth.py" @vehicles ZBL09 Z09CMD
& $blender -b --factory-startup --python-exit-code 1 -P "$audit/armor_rigs.py"
```

从源几何重新生成，避免重复缩放。ZTQ-15 每次更换源模型后需重新提取三角形，核对机枪区域、平面距离和贴图分区。两辆 100 的前段在原始坐标 X=5.55 截断，按各自上甲板高度接合。防护板在车体节点下，履带和轮轴独立。SCV 另保留外露弹体挂点。每个 FBX 经 Toolkit 导入后对实际 unit.wsd 调用 `strip_pilots.py`，确认重载无跳过项再 Repack。生成归档和第三方模型留在本地。

## 车首装配与旧卡清理

* ZTZ-99A/B 使用 3MF 的 32 号前车体和一体弧形翼子板，另加下垂护板、加强筋和橡胶末端。原件 91、97 的长度和斜边匹配 85 号尾篮，10、26 为五管烟幕发射器。去掉原先额外添加在炮塔侧面的直板。
* ZTQ-15 的短护板独立挂在车体上，专属 4096 × 4096 贴图的第 14 格按从零起算供护板使用。保留玻璃和履带贴图区。
* 由原版快照恢复 ZTZ-85-IIA 的单位 20066、编组 54386 和兵牌。保留卡组编号 369 及与 85-II、85-III 的升级链。旧的 ZTQ-15 TEST 和 99A TEST 仍是内部数据模板，成品将其从可用单位及卡组注册表移除，关闭全部菜单标志并将可用卡数及各经验档数量归零。
* 取消空降栏 ZTQ-15 的选购和装载。原卡组编号 984、985 和 1017 不再使用。其余空降载荷保持 1015、1016、1018 至 1022。保留 `AB_126643` 的单位和编组导出路径、GUID 及内部关联。该记录不可选购，未写入空降载荷表。直接删除旧引用曾在读取旧 PROFILE 时导致游戏启动崩溃。构建不会改写玩家存档，游戏加载后可能清理失效卡位。

## 验证边界

* 近重合检查以六个正交机位记录两个向前表面间距。橙色小于 0.018，红色小于 0.004，单位为 Blender 场景单位。包含棱边和紧贴的零件，不能直接当作闪烁率。ZTQ-15 的 90°、仰角 2° 机位从 0.42.0 的 34.740% / 19.651% 降至 2.932% / 0.735%。另固定仰角 12° 且每 10° 取样，36 个机位的均值从 17.293% / 7.054% 降至 2.774% / 0.641%。
* 正面采样覆盖两车各自履带横向范围内缩 0.03、高 0.76 到 2.10 的区域。两辆 100 的四处共 36,808 个采样点最先命中车首部件。两辆 99 和轻坦的六处另有 55,426 个采样点均被遮挡。反转面朝向后比较挡板内侧和履带外侧，仅对实际打到履带的射线测距，采样最小纵向间隙分别约 6.2 cm 和 2.0 cm。下方接地段可见。
* `armor_rigs.py` 核对接地、火炮端点、车顶武器父节点及 SCV 与 99B 遥控站一致性。`armor.verify_scale` 回读成品 SPK，原版 M1A2 未取整时为 219.557 单位／米，检查八个成品模型的外包尺寸。
* 0.42.2 修正版冷启动进入离线卡组和军械库。中国坦克栏 15 项、空降栏 8 项。核对了沙漠涂装 ZTQ-15、ZTZ-99A、带自动榴弹发射器的 ZTZ-99B 和恢复的 ZTZ-85-IIA。与 0.42.1 对比，16,021 条导出路径全部保留。存档对象计数和界面可见数分开核对。
* 本轮离线遮挡检查和军械库观察未覆盖所有实物底视图和动态视角。后续按[所有模型的注入必检项](../../model.md#所有模型的注入必检项)保存六面和斜视依据。
* 实战仍需观察悬挂、转向、俯仰、开火、补给回挂及不同视距切换。离线检查不涵盖这些行为。
