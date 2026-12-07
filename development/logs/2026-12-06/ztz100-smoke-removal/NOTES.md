# 0.4.1：移除 ZTZ-100 烟幕发射器

2026-12-06。用户游戏内反馈（首要问题）：ZTZ-100（单位 `20067`）用右键指定目标时主炮可以正常开火并造成正确伤害（超过原 2625 米射程也正常），同轴机枪表现正常；但下达 attack 命令后，无法在发现射程内对目标自动停车、瞄准、开火。

0.4.0 对主炮塔的唯一结构性改动就是新增第 4 件挂载（直射烟幕，0–17.5 米、`TirReflexe` 关、引燃概率 0、库存组 3、`Salves[3]=8`）；原版数据里也不存在把近零射程直射烟幕挂在主炮塔上的先例。为缩小范围，本轮先移除该挂载。

## 配方改动（`combat_changes.json` → 0.4.1）

| 项目 | 改动 |
|---|---|
| 克隆 | 删除 `rd_mod/smoke/ammo/v1`（源 113096）与 `rd_mod/smoke/mount/v1`（源 72210） |
| 炮塔 54394 | 挂载列表改回 `[72208, 72209, 126028]`，烟幕是列表最后一项 |
| 武器总管 42405 | `Salves[3]` 由 8 改为 −1 |
| 字典 | 删除 `Smoke` / `烟幕弹` 的 token `63b7d69259918c05` |
| 保留 | 0.3.0 的 `Salves[1]=6`（遥控武器站）与 `Salves[2]=20`（同轴机枪） |

构建使用空编辑器配方（`development/build/empty_editor.json`），没有把 `editor_changes.json` 里尚未实测的 BJ212 试验带进发布包。0.4.1 构建结果：6 条单位规则、164 条审计行。

## 发布、模型包与注入

1. 先用 0.4.0 包（`development/build/previous-release-0.4.0/`）恢复原版：三份游戏文件回到原版哈希，两个代理 DLL 移入 `loader-disabled/<事务>/`。
2. 构建 0.4.1 到 `release/`。
3. 同步模型包 `mods/ztz85iia_model_probe/131544/NDF_Win.dat`：只改 20067 的两个字段（`54394.MountedWeaponDescriptorList`、`42405.Salves`），20066 的外观绑定保持不变。旧包 NDF 备份在 `development/build/modeling/m1-injection/packs-0.4.0/NDF_Win.dat`。
4. 更新 `controller-data/installs/870c605eb220e9160cd187b9/model-loader.xml` 中该 NDF 的校验哈希，再用控制器启用 0.4.1（代理 DLL 从缓存恢复）。

哈希：

| 文件 | 0.4.1 |
|---|---|
| `Data/WarGame/PC/131544/NDF_Win.dat` | `716512af22381ef2294557cf9b2fd5c5071f1b717d3e6e36b0ecbdf1eb1ee788` |
| `Data/WarGame/PC/130278/131544/ZZ_Win.dat` | `6c604c607dae81dfe596f4c7fa6ac5c8d6aaa5363db7a430409614083c856856` |
| `Data/WarGame/PC/116084/130278/ZZ_4.dat` | `6757317d0d60d91c4143cde2de6cb9057ee23590ec0085b3eed768e3f59a7ffb`（不变） |
| `mods/ztz85iia_model_probe/131544/NDF_Win.dat` | `eda9bb1e7ef12463bc0cb5a230620d839eaf6242c6b1b844a8569c5377e19b10` |

## 验证

- 回读 0.4.1 NDF：126,030 个对象；炮塔 54394 挂载为 `[72208, 72209, 126028]`；`Salves = [1, 6, 20, -1, …]`；20067 价格 220、年份 2025 不变。
- 回读模型包 NDF：126,417 个对象，同一挂载与库存；20066 外观仍是 `ZZ_Type_85_IIA_CHI` 三档网格。
- 控制器 `--enable` 返回 `mod`；三份游戏文件哈希与 `manifest.xml` 一致；`version.dll` / `version_real.dll` 已恢复；`model-loader.xml` 中的 NDF 哈希与包文件一致。
- 没有启动游戏。

## 已知遗留

- 模型包内仍保留烟幕克隆对象 126030 / 126031（当前 EDAT/NDF 写入器不支持删除对象），已无任何引用。
- 0.4.0 烟幕配方的历史描述保留在 [smoke-trial-0.4.0](../../2026-12-05/smoke-trial-0.4.0/NOTES.md)。
- 下一步由用户游戏内验证：attack 命令下自动停车、瞄准、开火是否恢复；若恢复，说明问题出在这件 17.5 米直射烟幕挂载与主炮塔的交互。
