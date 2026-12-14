# v1.1.0 稳定开发基线

2026-12-14 · master · 运行时 `0.30.0-test-only`

## 范围

保留 0.27.2 的单位图、原有实验单位和 TEST 名称。撤下 0.28 起批量加入的 245 张中国兵牌，其中 241 张有组卡登记，4 张只展示。原有 625E TEST 仍为 1003。控制器使用原 TEST 的模型、立绘和纹理包，不加载后续模型工作区的批量资源。

`development/mod/weapon_targets.json` 的 `china_roster` 默认设为 `test-only`。历史批量配方仍在仓库中，保留作参考。后续按单个单位添加时保持这份基线不变，在新版本中单独登记并核验差异。`legacy-batch` 会重新引入整批旧卡。

## 本机重建与核对

- 使用已校验的下层构建和 `development/build/pre-chi-0272/` 下的 `report.json`、`NDF_Win.dat`、`c625/` 中的五个资源包、原始外链 `c625.fbx` 与导入缓存 `xju9_c625e_chi.fbx`。共享纹理仍取本机 CHI 材质库。原归档、第三方模型和本机安装状态不入库。
- 在下层已恢复时单独运行 `development/tools/runtime/weapon_targets/build.cmd`，随后运行同目录的 `python seal.py --check`。部署使用 `python deploy.py install`，回到下层使用 `python deploy.py restore`。构建、部署和启动各自独立。
- 本版 NDF SHA-256 为 `82d5ad4c8ca8a253de2c636b704be4da655cc69e4fdc94801cf313f916d2a66c`，与 0.27.2 完全一致。名称本地化另行保留 TEST 后缀。回读确认最高组卡编号为 1003，旧批次的 245 个单位名称均未注册，部署清单中的 12 个文件摘要一致。

## 验收边界

离线构建、注册表和资源核对、运行时测试及安装回读通过。实机从 Steam 进入游戏登录界面，日志确认加载本版 Mod，使用 Alt+F4 退出，主进程退出码为 0。未登录、未进行遭遇战或联机测试。

本机 Steam 在游戏退出后继续跟踪游戏启动的搜狗输入法子进程，相关进程结束后移除了运行记录。本版未添加输入法干预或后台清理逻辑。私人分发包仍为此前版本。
