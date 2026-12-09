# FPV 四轴外观

`visuals.json` 是现有 FPV 数据构建器的可选外观清单。模型路径指向 Toolkit 编译后的私有资源，旋翼速度是原生 `TGfxDescriptorRotor.RotationSpeed` 参数，未将其单位擅称为 RPM。

- 来源：Innerscene 的 [CC0 四轴 FPV 模型](https://www.innerscene.com/tools/library/3d-parts/fpv-quadcopter-5-in-freestyle-assembled-8b538f52)。原 GLB 保存在 `development/build/modeling/fpv-source.glb`。
- 制作脚本：`development/tools/model_probe/prepare_fpv.py`。输出 `.blend`、FBX、64px 调色板、三视图和尺寸/三角面记录到 Toolkit 的 `imports/fpv/`。
- 原型四轴外廓约0.374×0.396×0.131m，机腹简模按60mm弹体直径、约0.30m总长制作。用户为游戏性要求整体显示放大2.5倍，当前显示外廓约0.934×0.990×0.328m，炮弹随整体等比放大。
- 机体、电池、电机、天线、相机和炮弹合为 `FPV_Body`。四个桨叶为独立网格，各自归属 `FPV_Motor_n/FPV_Rotor_n` 骨骼。静态电机仍属于机体。
- 制作版总计 6,159 个三角面；一个 64×64 颜色图集和一个材质。Toolkit 转换会移除部分量化后的退化三角形。
- `stage_fpv_visuals.py` 从 Toolkit `.dist` 提取外观资源清单，保留当前游戏归档的其他成员。数据构建仍使用 FPV 安装状态中记录的原始 NDF/本地化备份，不从 Toolkit 的整份玩法 NDF 覆盖当前 FPV。
- `build_data.py` 追加四个原生旋翼描述符及其 pack/operator，只改 FPV 的私有外观引用。`deploy.py` 将资源归档、原 FPV 玩法数据、DLL 和加载器登记一起做备份及哈希校验安装。

详细命令、安装检查点、已知问题和验收状态见仓库根目录fpv.md。用户已确认首版模型正常；2.5倍显示、1秒爬升到80米、750米移动中俯冲候选已安装，静态回读/构建与爬升控制逻辑测试通过，游戏体感待验收。
