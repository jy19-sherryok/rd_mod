# 模型制作、部署与历史调查工具

2026-12-09 整理。当前阶段基线见 [v1.0.0](../../versioning/v1.0.0/RELEASE.md)，逐文件分类与原始 SHA-256 见 [分类清单](../../versioning/v1.0.0/file-catalog.json)。

| 类别 | 文件 | 用途 |
|---|---|---|
| 模型制作 | `prepare_tank.py`、`prepare_ztz99a.py`、`prepare_ztz100.py`、`prepare_ztq15.py`、`prepare_j20.py`、`prepare_fpv.py` | 模型制作与轴向绑定 |
| 拼装调查 | `assemble_sandbox.py`、`auto_assemble.py`、`find_links.py`、`part_*.py` | 打印套件识别、装配和枢轴定位 |
| 检查与渲染 | `compare_space.py`、`inspect_*.py`、`render_*.py`、`audit_j20_native.py` | 尺寸、层级、权重、材质和原生结构对照 |
| Toolkit 桥接 | `toolkit_client.py`、`import_model.py`、`refine_import.py` | 当前桥接客户端与模型导入 |
| 数据与外观 | `refine_j20_*.py`、`refine_portraits.py`、`lift_j20_airframe.py` | 编队、武器命名、外观、立绘及起落架间隙 |
| 部署与回退 | `refinement_io.py`、`install_probe.py`、`verify_injection.py`、`deploy_*.py`、`restore_ztz100_appearance.py`、`isolate_j20_showroom.py` | 检查点安装、回读、回退和诊断候选 |
| FPV 外观 | `fpv_visuals.py`、`stage_fpv_visuals.py` | FPV 原生外观资源构建 |
| 固定模型参数 | `ztq15_verified_pivots.json` | 已验收的 ZTQ-15 轮轴坐标 |

模型制作流程见 [model.md](../../../model.md) 和 [tank_model_creation.md](../../../tank_model_creation.md)。部署脚本会修改游戏资源；本次版本整理没有运行部署。

## 历史归档

- [toolkit_sessions](archive/toolkit_sessions/)：53 个一次性脚本、API 名录和报告，原字节保留，包含旧对象 ID、候选和失败记录。
- [最初的 852A 试验](archive/ztz85iia-initial-probe.md)：保留 2026-12-06 离线记录；后续修复以根目录 `model.md` 为准。
- [本地调查源码](../../archive/local-investigations/2026-12-09/)：从忽略构建目录救回的历史代码，仅供追溯。

需要重放某个历史 Toolkit 操作时，先阅读脚本，再从仓库根目录运行：

```powershell
python development/tools/model_probe/archive/run_session.py st.py
```

启动器补齐原客户端导入路径和工作目录；只执行指定脚本。不要批量重放归档，克隆、导入、保存和 Repack 脚本会改变 Toolkit 或游戏安装。
