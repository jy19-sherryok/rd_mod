# 空警-2000 团队光环

2026-12-10 开发候选。中国新增 SPECIAL 固定翼 KJ-2000，组卡序列号 993，价格 250。
已安装，用户整体验收认为没有问题。专项实战证据及未逐项覆盖的范围见
[开发记录](../logs/2026-12-10-awacs.md)；不能用离线检查代替实测。

## 规格

| 对象 | 预警机在场时 |
| --- | --- |
| 本方及盟友固定翼 | 对空侦测距离及探测强度 ×1.5（对地视野保持原值） |
| 固定翼雷达射后不理空空弹 | 对空射程 ×1.25 |
| 地面及舰载雷达防空 | 对空射程 ×1.25 |
| 上述受益武器 | 基础面板精准度 ×1.5，上限 90% |
| 本方及盟友固定翼对海侦察 | 对海侦测距离、探测强度 ×1.5 |
| 本方及盟友雷达制导反舰导弹（空／海／陆及直升机平台） | 对海射程 ×1.25，基础精准度 ×1.5，上限 90% |

按原生队伍联盟关系判断。每项只取最高值，不按预警机数量连乘；最后一架盟军
预警机退出地图或被毁后恢复。原生燃油、返航、训练、士气等流程继续运行。
未将红外弹、半主动固定翼空空弹或普通地面射程纳入增益。
对海扩展仅作用于雷达制导反舰导弹；舰炮、机炮、ATGM、企鹅红外弹及反辐射弹
不获得对海加成。原生 `Guidance=1` 不覆盖全部空射／岸射雷达反舰型号，故通过
实际绑定的导弹描述符族名筛选。31 组雷达反舰弹药与原 90 组雷达防空弹药独立克隆。

`radar` 为独立弹药，库存 1，所有射程、伤害、压制与起火概率均为零，禁止反射
开火，且在原生开火判定处额外阻止它。保留主弹药库存避免刚进场便触发耗弹撤离。

航空指挥部的 `air / naval / special` 三页全局可用。SPECIAL 中具有机场模块的
固定翼进入第三页，每页 9 架，保持 SPECIAL 地面单位原有购买入口。

## 模型和起落架

模型来源：[CadNav KJ-2000](https://www.cadnav.com/3d-models/model-46530.html)。
下载包中的说明允许修改并要求署名，禁止独立再分发；网页标为非商业用途。
原始模型、贴图、生成 FBX 和游戏归档保留在本机忽略目录，不加入代码仓库。

模型通过既有 WGRD Toolkit 0.13.6 FBX 导入和 Repack 流程注入，保留三档 LOD。
机体与翼面为静态，空警-2000 是喷气式，没有螺旋桨动画。独立起落架沿用歼-7C
的 `Landing Gear` 子外观，使用原版 `InShowRoom` 选择器和前后起落架节点。
Toolkit 静态飞机打包需要一个刚性武器骨架，内部极小的不可见节点只满足模型
编译要求；它没有可见武器或可动控制翼面。

2026-12-10 修订：去除供体 `Pilot` 子外观，所有后续注入模型也默认去除飞行员。
沿源模型机身两侧的舱门边界各补一个同色封闭面，解决透穿机身的问题；不封闭
发动机进出口或起落架开口。模型准备脚本要求恰好找到两个门洞，避免静默修错位置。
尾焰由四个独立喷口挂点驱动，替换歼-7C 供体的单发挂点。

原生面板 `Air detection` 的 Good 等级取自 `OpticalStrengthAltitude`，并非最大
侦测距离。初版只增大距离，现同时增大扫描器实例的对空探测强度，并在原生等级
分类器的这一个面板调用点传入增益值；不改共享单位描述符或军械库基础数值。

## 实现

- `prepare_kj2000.py`：3DS 读取、坐标变换、材质、静态 FBX 与本地预览。
- `configure_kj2000_source.py`：清理供体挂弹和飞行员，保留独立起落架，固定单机编队。
- `awacs/graph_import.py`：将 Toolkit 新单位图移入现有组合 Mod，保留旧对象。
- `awacs/build_data.py`：SPECIAL/机场登记、radar 及 121 组独立雷达防空／反舰弹药。
- `awacs/native.h`：原生模拟任务中枚举存活单位、判断盟军、更新独立扫描器和
  武器游标。使用实际 NDF 弹药对象；不修改全局共享弹药对象。
- `awacs/panel.h`：选中实战单位的原生武器面板使用同一增益弹药构建数值，
  光环状态改变时重建；军械库使用基础数值。

部署位于 FPV、deck-layout、country-probe、air-command、special-category 之上。
五份历史部署账本保持原字节。海岸测试图较晚修改的两个共享文件，必须有一份
完整匹配的地图安装回执，才接受其继承状态；其余任何未知改动均拒绝覆盖。
AWACS 部署保存九个文件的前后哈希和备份，恢复前检查当前文件及备份哈希。
下层安装器和地图安装器在 AWACS 已安装时拒绝改写共享文件。

## 本地构建与检查

游戏关闭后分别执行构建、安装、启动。若 AWACS 已安装，先恢复它，再构建。

```powershell
python development/tools/runtime/awacs/deploy.py restore
python development/tools/runtime/awacs/build_data.py
python development/tools/runtime/awacs/verify_data.py
cmd /c development\tools\runtime\smoke_self\build-capture.cmd awacs
cmd /c development\tools\runtime\air_command\build.cmd development\build\awacs\data\NDF_Win.dat
python development/tools/runtime/awacs/stage_assets.py
python development/tools/runtime/awacs/deploy.py install
```

纯离线回归：

```powershell
cmd /c development\tools\runtime\awacs\test.cmd
python development/tools/runtime/awacs/test_deploy.py
```

数据回读检查单机编队两个字段、SPECIAL 与机场模块、radar 单库存和零伤害，
以及所有独立增益弹药的射程、精准度上限、射后不理标记和未改变的地面/舰船射程。
事务回归检查精确恢复、历史账本不变、未知修改拦截及缺失地图回执拒绝继承。

实战只读快照：`python development/tools/runtime/awacs/inspect_live.py --out <本地JSON>`。
该工具只读取已知单位、扫描器和武器游标，报告实际弹药 GUID、对空距离和探测强度；
不写入进程，不调用游戏函数，不发送界面输入。

反舰筛选中的雷达指令制导 AS.15TT，见 [MCIA 装备手册](https://info.publicintelligence.net/MCIA-SaudiArabiaHandbook.pdf#page=236)；
C-701 雷达版本参见 [Air Power Australia 型号资料](https://www.ausairpower.net/APA-PLA-Cruise-Missiles.html)。
筛选不改变原生弹药的制导、射后不理或开火方式。
