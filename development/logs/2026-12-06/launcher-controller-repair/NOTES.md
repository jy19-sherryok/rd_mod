# 2026-12-06 启动入口与原版备份修复

## 入口

- 数据编辑器：项目根目录 RDDataEditor.cmd。明确选择本地 Python 3.11，固定工作目录，检查同一项目服务就绪后打开浏览器。失败保留窗口和错误提示；日志位于 development/logs/editor/。
- Mod 控制器：项目根目录 RDModController.cmd，固定打开 release/RDController.exe，避免误开构建目录中的旧程序。
- 两个 CMD 保留 CRLF，.gitattributes 已规定检出换行格式。

## 截图问题与现场证据

截图表示旧 AppData 内容仓库缺失 NDF 原版对象（实际 SHA-256 为 missing），不是游戏文件的哈希不同。本次在桌面上下文读取该对象成功，旧控制器恢复原版也成功；因此没有现场重现截图中的确切缺失状态，不能将具体原因完全归结于启动环境。

已确认的差异：后台执行环境的 LOCALAPPDATA 与 .NET LocalApplicationData 指向 Packages/sandbox…/AC；桌面上下文指向正常用户 AppData/Local。旧默认路径依赖该值，可能形成独立备份仓库。CacheProbe 在两种上下文中均能显式读取正常用户目录的原版 NDF，长度 24281088 字节。后台 py.exe 另有无法发现 Python 注册信息的差异，编辑器入口优先使用明确的 Python311/python.exe。

新控制器以自身程序所在目录计算上一级 controller-data/installs，位于 release 外，GUI 与后台共用。窗口显示实际路径及三份原版备份状态。“启动诊断”提供 exe 路径与哈希、工作目录、两种 AppData、有效状态目录、游戏路径和状态。

缺失备份可从 development/build/source-game 或已知旧 AppData 仓库导入，必须逐文件匹配清单原版 SHA-256；错误源不会使用，损坏缓存继续拒绝，未知游戏文件继续阻止切换。GUI“修复原版备份”及 CLI --prepare 不修改游戏；--diagnose 只读。bootstrap 同步识别新旧备份位置。旧仓库保留，未删除。

## 对游戏本体的实际操作

初始为 Mod 0.4.0；未启动 WarGame3.exe。

1. 09:03 UTC：为调查现场错误，通过桌面上下文运行旧控制器恢复原版，成功。事务 6f4ee4dd23914049b2a22dfd072a0bd9，日志保留于旧 AppData 仓库。
2. 新控制器 --prepare 将三份已验证原版备份准备到项目 controller-data，不写游戏。
3. 09:16:59–09:17:01 UTC：从资源管理器双击 RDModController.cmd，窗口确认三份备份就绪，点击“启用 Mod”，回到测试前的 0.4.0。事务 2bd420a913024ee4a0c88686bc061330，日志位于 controller-data/installs/870c605eb220e9160cd187b9/history.xmls。
4. 最终逐文件计算：三个游戏文件均等于 modified，三个原版备份均等于 original。没有其他游戏文件写入，没有实际启动游戏。

| 游戏相对路径 | 原版 / 恢复后 SHA-256 | Mod / 最终 SHA-256 |
|---|---|---|
| `Data/WarGame/PC/131544/NDF_Win.dat` | `172e481d80b4e07c057b43b758191e389e5f79b34d0e566357f768a1e2be151b` | `7bcce13dd531b578e5231b2d9a2bf50e6fa852e02fbe1cd49c03672b8ad32dc0` |
| `Data/WarGame/PC/130278/131544/ZZ_Win.dat` | `1adcc75bb803761a9e1cb48eb4fd157899a3cde42222f4c62f0afff272280b7b` | `5d0ee5e5fd7d4e3acf249c0cd24421468b895b21e358c494ecce3c7af8ebd603` |
| `Data/WarGame/PC/116084/130278/ZZ_4.dat` | `fe584cd8e0df6c23e5826a20eb3419af80b22c8f195fafdeeee126ec3f94b83b` | `6757317d0d60d91c4143cde2de6cb9057ee23590ec0085b3eed768e3f59a7ffb` |

## 验证

- 资源管理器启动控制器成功，窗口显示 Mod 已启用、0.4.0、三份原版备份 SHA-256 已核对，与后台有效目录一致。
- 资源管理器启动编辑器成功，Chrome 打开 http://127.0.0.1:18710，正常显示 ZTZ-100 资料卡；没有保存额外配方修改。
- 从 C:/Windows 工作目录执行编辑器入口 --check 成功；服务复用成功。
- 编辑器 7 项回归通过，覆盖目录、配方、独立模块、原版武器变体复制、挂载校验、保存冲突、发布失败回滚。
- 控制器合成数据回归通过：旧窗口清单、当前清单恢复、损坏备份、未知游戏文件、历史升级/恢复、历史清单篡改、缺失备份修复、错误原版源拒绝、固定状态目录。
- Python 语法检查通过。真实游戏只执行一次恢复及一次启用，未启动游戏。
- 本目录本地附有原控制器备份、后台与桌面诊断 XML、verification.json；这些生成文件不提交 Git。

## 同轮界面调整

按用户补充要求，直接改名单位在资料卡标题和单位列表旁显示原版名称，基于只读原版名称与当前名比较；同名不重复。浏览器刷新后已确认 ZTZ-100（原版：ZTZ-85-III）正常显示；未保存任何额外配方，JavaScript 语法检查通过。
