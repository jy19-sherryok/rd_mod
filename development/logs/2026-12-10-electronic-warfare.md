# SX250 EW 与朋友整合测试包

实现与使用说明：[电磁压制](../docs/ELECTRONIC_WARFARE.md)、
[安装及完整改动清单](../docs/FRIEND_TEST_PACKAGE.md)。

## 单机观察

用户最初看到 SX250 EW 在军械库但不能组卡。回读确认复制品保留原运兵车
Category6、TypeUnitValue10 与 Transporter。按用户建议改为坦克登记
Category3/TypeUnitValue2，保留 SPECIAL Factory14，去除 Transporter，
保留价格、生命、防护、机动及专精可用列表。原 SX250 与旧 SPECIAL 运输车未改。
用户随后确认：正确注册、保存、出生、自带紫圈均正常。

2000米敌 FPV 禁放/拦截、盟军雷达反辐射探测保护及 SEAD 原生丢失目标入口
均已接入，但敌我对抗与联机尚未验收，不把上述单机观察扩展为这些机制已实测。

## 离线检查

- x86 统一 EW 运行时与按最终 NDF 重建的航空路由 DLL 编译通过。
- EW 私有数据、原车/无关对象保留、库存、坦克登记与紫圈回读通过；
  圆形边界策略、FPV 原有核心测试及三项部署/恢复隔离回归通过。
- 控制器 RestoreRegression 通过：过期清单、损坏备份、未知文件、已登记旧版
  升级/恢复、旧 UTF8 别名配置、缺失的已登记加载器缓存补存及 DLL 保护。
- BundleRegression 通过：首次安装、错位原版块复制、使用本机系统 DLL、加载器
  关闭/开启、已登记资源升级、未知文件、补丁篡改、越界复制和损坏缓存。
- 以八份经完整 SHA256 验证的零售文件创建独立副本，使用分发包控制器完成
  首次 enable（35.44秒）、restore（3.28秒）、再次 enable（21.34秒）；
  逐项核对15份 Mod 文件与三份原版/修改数据，恢复时两个代理 DLL 均移走。
  本机证据：`development/build/bf-0630/result.json`，副本不启动游戏。
- 根控制器重新编译，真实安装的 restore/enable 再次通过；原版三文件 SHA256
  精确恢复，重新启用后全部登记文件匹配，登记文件本身未变。
  本机证据：`development/build/electronic-warfare/controller-final-roundtrip.json`。
- Windows PowerShell 5.1 收集器在副本检查19份资源哈希全部匹配，生成日志 ZIP，
  包含合成运行日志、崩溃报告和控制器记录，不附大型 objects 缓存。
- 五个已安装原生 DLL 的导入仅依赖 Windows 系统 DLL，不要求朋友安装编译环境
  或 Visual C++ 开发工具。Windows 系统 `version_real.dll` 不随包分发。

## 地图撤下

先逆序恢复 EW、AWACS，再用完整地图安装回执与五个下层账本验证前地图状态，
恢复精确原登记和只含组合单位 Mod 的加载顺序，未重写下层账本来接受未知文件。
地图 Mod、Toolkit 源/导入缓存、WARNO 导出/LevelBuild 与本项目生成归档已从
活动目录移入回收站；没有宣称已经释放其磁盘空间。保留创作文档、测试/重建工具
和少量撤下回执。本轮分发包以显式白名单打包，不含地图、诊断 ZIP、本机状态、
原始模型、游戏 EXE、开发工具或 Windows 系统 DLL。

## 最终状态

AWACS + EW 已重新安装。最终玩法 NDF：
`2228273bfd79c78271ab6090c838fd71415f2ba3ba4b5a3217ce39a99ca45cf6`。
玩家 ZIP 为 `dist/RD_Mod_0.11_EW_Test.zip`，约150 MiB；精确大小和 SHA256
由构建工具记录在 `development/build/friend-package/package.json`。
联机完成后双方在重启游戏前收集日志，并附同局录像、房主/双方归属、时间点、
最后操作和异常顺序。私人联机稳定性、同步与回放均待本轮朋友测试。
