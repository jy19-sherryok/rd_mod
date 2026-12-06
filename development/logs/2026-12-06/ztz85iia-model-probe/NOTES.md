# ZTZ-85-IIA 模型试验记录

完成编辑器 0.2 后进行的独立离线探索。具体绑定、脚本和未解决项见 [模型试验说明](../../../tools/model_probe/README.md)。

本轮写入范围：`development/tools/model_probe`、工具说明、`development/build/modeling`，以及 Toolkit 自身的便携配置。工作区初始化解包和转换约 25.73 GiB / 61,846 个文件，全部位于开发目录。地图包仅被读取解包，未编辑地形。

没有写入红龙安装目录，没有安装 `version.dll`，没有安装试验 Mod，没有启动红龙或 WARNO，没有操作现有 Mod 控制器。结束时关闭了 Toolkit 的本地 MCP 访问。

现有启用版本仍为 Mod 0.4.0。试验前后重新计算了三个受控制器管理的游戏归档，SHA-256 均保持一致：

| 游戏相对路径 | SHA-256 |
|---|---|
| `Data/WarGame/PC/131544/NDF_Win.dat` | `7bcce13dd531b578e5231b2d9a2bf50e6fa852e02fbe1cd49c03672b8ad32dc0` |
| `Data/WarGame/PC/130278/131544/ZZ_Win.dat` | `5d0ee5e5fd7d4e3acf249c0cd24421468b895b21e358c494ecce3c7af8ebd603` |
| `Data/WarGame/PC/116084/130278/ZZ_4.dat` | `6757317d0d60d91c4143cde2de6cb9057ee23590ec0085b3eed768e3f59a7ffb` |

Toolkit 生成的兵牌源定义与 FBX 已保存在忽略的试验工作区；源码仓库不含游戏模型和贴图。当前成果仅证明官方样例可以转换、导入并绑定到既有兵牌源定义，尚不能证明游戏内换模成功。
