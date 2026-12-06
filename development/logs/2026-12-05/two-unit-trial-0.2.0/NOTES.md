# 0.2.0 两车测试修改与注入记录

2026-12-05，通过发布目录控制器的“启用 Mod”按钮注入本机 Steam 游戏，界面确认“Mod 已启用，发布版本 0.2.0”。没有启动游戏，没有在注入后恢复原版。

## 数据改动

- ZTZ-85-III：单位对象 20067，主炮 AP/HE 弹药 88703/88704。`TempsEntreDeuxTirs`、`TempsEntreDeuxFx`、`TempsEntreDeuxSalves` 均从 8.5 秒改为 4 秒；地面及对舰最大射程从 169000 改为 195000 内部单位，对应 2275 → 2625 米。
- PHL-81：单位对象 20061，`ProductionPrice[0]` 从 80 改为 300。
- 从原版美军 M270 ATACMS 的 M39 弹药对象 85333 创建独立对象 126019，分配新 DescriptorId。原美军弹药和 PHL-81 原共享弹药 86802 不变。
- 新弹药瞄准时间 10 → 2 秒；`FX_vitesse_de_depart` 55000 → 550000；伤害与压制半径 13000 → 39000，pinned 半径 7800 → 23400；每轮发射数及显示弹数 2 → 1。
- PHL-81 挂载对象 72152 改为引用新弹药；炮塔 54367 的 `NbFX` 20 → 1；外观模板 54366 的首个发射事件 60106 → 66092，复用 ATACMS 导弹特效。其他发射点因 `NbFX=1` 不参与轮换。
- 其余弹药参数沿用原版 ATACMS，包括 105000 米最大/8400 米最小射程、240 秒齐射间隔、弹头类型及补给成本。

## 游戏资源替换

| 游戏相对路径 | 修改 |
|---|---|
| `Data/WarGame/PC/131544/NDF_Win.dat` | `everything.ndfbin` 内上述武器、价格、弹药和特效引用 |
| `Data/WarGame/PC/116084/130278/ZZ_4.dat` | `pc/texture/pack/commoninterface.ppk` 中两张单位卡纹理 |

内层 PPK 也是 EDAT；其中 `pc/texture/assets/2d/interface/common/unitsicons/pact/type_85_iii_chi.tgv` 替换为 ZTZ-100，`type_81_chi.tgv` 替换为东风-17。保留原版 164×84、单层 mip、DXT1/BC1 和 ZIPO 结构。原图与来源保存在 `development/mod/assets/`。

## 校验和备份

构建时回读 NDF 对象、核对克隆引用，确认其他对象和归档成员一致；生成的两张纹理完成解码回读。MSDelta 无法处理大体积资源包，因此控制器新增 `RDSPLT1` 分块差分；约 159 MiB 的 ZZ_4 只需约 28 KiB 差分。

注入后两份完整游戏文件的 SHA-256 均与发布清单一致；两份原版资源均已备份，备份哈希一致。准确路径与哈希见 [injection.json](injection.json)。[manifest.xml](manifest.xml)、[changes.csv](changes.csv)、[combat_changes.json](combat_changes.json) 保存本次变更；[controller-history.xmls](controller-history.xmls) 为累计日志副本，末尾为本次注入事务。

游戏内属性显示、单发行为、导弹速度、爆炸效果和单位卡显示均等待用户检查，本记录不声称已通过游戏运行验证。
