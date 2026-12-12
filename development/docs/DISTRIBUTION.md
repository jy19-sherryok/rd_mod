# 分发与安装设计

2026-12-11：当前实现和完整功能以 [0.22.3整合测试包说明](FRIEND_TEST_PACKAGE.md) 为准。打包入口为 `development/tools/controller/build_bundle.py`；当前包会先恢复原版并清理所有已登记旧Mod资源，再注入新版，支持旧包及旧备份丢失的情况。下文0.4.2结构和依赖预算保留为早期设计记录。

目标：红龙没有 Steam 创意工坊，玩家要能"下载、解压、双击、能用"，全程不需要命令行、Python 或手工改路径。同时尽量少依赖带版权声明的第三方内容。

## 1. 现状能力

控制器已经具备分发的核心能力：

- 自动定位 Steam 游戏目录（可用 `WGRD_GAME_DIR` 覆盖），窗口显示实际路径。
- 首次启用时把原版文件按 SHA-256 备份到 `controller-data/installs/<安装标识>/objects/`，切换前校验，写入失败回滚，未知版本停止。
- "恢复原版"与"启用 Mod"一键切换；记录事务日志。
- 发布包自带清单 `manifest.xml`（原版/Mod/差分哈希）与修改清单 `changes.csv`。

因此**玩家侧不需要任何构建工具**，只需要控制器与差分包。

## 2. 玩家安装流程（数据 Mod）

发布包建议结构（一个 ZIP）：

```text
RDMod_v0.4.2/
  RDController.exe
  manifest.xml
  changes.csv
  NDF_Win.delta
  ZZ_Win.delta
  ZZ_4.delta
  README.txt          # 三步说明
  CREDITS.md          # 图片来源
```

步骤：

1. 解压到任意位置（不要放进游戏目录）。
2. 退出红龙。
3. 双击 `RDController.exe`，确认窗口里的游戏路径，点 **启用 Mod**。

恢复：再双击，点 **恢复原版**。备份与事务记录在解压目录上一级的 `controller-data/`。

约束：游戏必须关闭；游戏版本必须是 Steam Build `15652829` / NDF `131544`；Steam 库目录需要可写（不要装在需要管理员权限的 Program Files 下）。

## 3. 需要补的简化项

| 项目 | 现状 | 计划 |
|---|---|---|
| 入口 | 双击 `RDController.exe`，一次点击 | 保持；窗口按钮文案改成"安装 Mod / 恢复原版"更直白 |
| 备份目录 | 解压目录上一级 `controller-data/` | 玩家版改为与 exe 同级，避免"上一级"歧义 |
| 桌面快捷方式 | 无 | 首次启用成功后提供"创建桌面快捷方式"按钮，方便切换 |
| 一键命令行 | `RDController.exe --enable` | 保留给高级玩家；默认仍用窗口 |
| 杀毒误报 | 未签名 exe / 未来加载器 DLL | 发布说明提前告知；不修改系统、不注入其他进程，误报时加白名单 |
| 多语言 | 窗口中文 | 后续按需 |

## 4. 依赖预算（按"必须减少"排序）

| 依赖 | 当前是否随包 | 许可 / 版权 | 处理方向 |
|---|---|---|---|
| WARNO 官方 M1 模型与贴图 | 是（模型试验包） | Eugene / Paradox 资产，**有版权** | **最高优先**：换成自制或明确可再分发的模型，再公开分发模型包 |
| Toolkit 签名扩展 `blacktearemos_extensions.dll` | 是（模型包要求） | Toolkit 自定义许可，署名要求 | 中期：自建插件替代；若模型加载确实需要其 geometry arena，则只作为"图形扩展包"单独提供 |
| WGRD Mod Toolkit GUI | 否 | 自定义许可，禁止再分发 | 永不分发，只作为构建工具 |
| WRG-Patcher `version.dll` | 是（模型包） | Apache-2.0 | 可用我们的 fork，保留 LICENSE/NOTICE；数据 Mod 不需要 |
| Windows `version_real.dll` | 是（模型包） | 微软系统文件 | **不能随包**：安装时从本机 `SysWOW64` 复制 |
| Blender / WARNO Importer | 否 | 各自许可 | 仅构建期使用 |

数据 Mod（当前 0.4.2）本身**不依赖任何第三方运行时**，可以先按第 2 节单独发布；模型包作为可选"图形扩展包"后发。

## 5. 模型扩展包（第二阶段）

在模型验证通过后，图形包需要：我们的加载器 fork、`*.wrgp.dll` 插件、若干资源归档。安装同样交给控制器管理：

1. 控制器新增"图形扩展"页：检查/备份 `version.dll`、复制 `version_real.dll`（来源本机）、部署 `mods/<包名>/` 与 `load_order.txt`。
2. 与数据 Mod 共用事务日志与回滚。
3. 卸载时恢复两个 DLL 并把 `mods/` 内容移入备份。

目前的 `model-loader.xml` 已经管理两个代理 DLL 的启用/禁用；扩展包只需要把"包文件清单 + 插件 DLL"也纳入同一份登记。

## 6. 发布检查清单

- [ ] ZIP 内不含 `development/`、游戏原版文件、`version_real.dll`、Blender/Toolkit 安装包
- [ ] `manifest.xml` 的哈希与游戏内实际文件一致
- [ ] README 三步说明与"恢复原版"路径清楚
- [ ] 版权清单（CREDITS.md）与第三方许可文件（Apache LICENSE/NOTICE）齐全
- [ ] 在干净机器上试装一次（不同 Steam 库路径、非管理员账户）
