# Smoke Self：陆地单位 / 直升机 / 军舰

0.55.4 的大型舰库存、补给和适用范围见[舰载武器与补给](NAVAL_DEFENCE.md)。以下记录保留早期版本的配置。

2026-12-08，运行时候选版本 `0.5.4-dev`。能力通过自己的原生 HUD 与仿真任务实现，不依赖地图选点或武器开火。**机制规格以 [`new schema.md`](../../new%20schema.md) 为准**，本文记录实现与验证细节。

## 适用范围

| 域 | 适用单位 | 次数 | 冷却 | 齐射 | 烟雾 |
|---|---|---|---|---|---|
| 陆地 | 全部 INF/VHC/SUP/REC/LOG/TNK，含步兵与两栖车辆 | 8 | 5 秒 | 立即前向 75 米 2 团；0.2 秒后前方 50 米、左右各 50 米各 2 团 | 60 mm，地面投影 |
| 直升机 | 全部 HEL，含运输/武装/海军直升机 | 2 | 5 秒 | 立即前向 75 米 2 团 + 机身正下方地面 2 团；0.2 秒后前方 50 米、左右各 50 米各 2 团 | 主/侧 60 mm 按 `max(高度−25 米, 地面)`；正下方落地 |
| 军舰 | 当前仅 Kongo（测试实装） | 16 | 15 秒 | 10 秒内每秒 1 波；每波正前方 200 米、前方 100 米左右各 75 米各 2 团海面烟；0.2 秒后仅正前方空中 150 米 2 团；位置按释放瞬间的实时舰位计算 | 155 mm，海面/空中 |

| 通用项目 | 实现 |
|---|---|
| 按钮 | 高级指令第三槽，`smoke self(N/M)`；0/M 时彻底置灰 |
| 触发 | 一次点击直接创建原生烟雾实体；没有弹丸或选点阶段 |
| 消耗 | 整轮齐射/弹幕只扣 1 次；冷却同样只由首次生成触发 |
| 多选 | 全部为支持单位时可批量触发；显示最少剩余数，每单位独立检查冷却 |
| 生命周期 | 原生任务在仿真线程解析单位；按战局、实体及生成身份计数，HUD 退出清理；新局恢复满次数 |
| 失败 | 无效单位、非本地归属、地形失败、创建失败不扣次数；延迟烟团失败只丢弃、不重试也不补扣 |

方向统一使用车体/机身/舰体前向；炮塔独立朝向尚未接入。主动烟雾库存不接补给、不持久化；本轮只验证离线 Skirmish。军舰一轮会产生 120 个烟雾实体，性能仍需实测。

## 结构与扩展

源码在 [smoke_self](../tools/runtime/smoke_self/)。

- `ability.h`：不依赖游戏地址的能力核心，按配置生成齐射（Spread）或持续弹幕（Barrage）计划；延迟烟团由 `pump()` 在仿真时钟到期时释放。
- `bindings.h`：三类配置（陆地 / 直升机 / 军舰）与车型分派；Kongo 显式匹配，其余按生成的 DescriptorId 表匹配。
- `unit_registry.h`：从 NDF 生成的陆地 1708 个与直升机 167 个 DescriptorId 全表，二分查找。
- `native_unit.h`：UI ID 转换到活动仿真单位，核对存活与归属，读取位置和朝向。
- `native_spawn.h`：原生烟雾创建及管理成员清理。只在仿真任务执行时调用。
- `runtime.cpp`：原生 HUD 空槽绑定、托管标签、点击调度、仿真时钟、跨局清理。UI 只读取发布缓存，每 100 ms 最多一个待处理查询，避免暂停时积压。

固定版本适配：`WarGame3.exe` SHA-256 `5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d`。安装检查映像基址、时间戳、大小和每处原始指令/虚表值；有不匹配则拒绝挂钩。没有修改磁盘上的 EXE。

## 构建与本机部署

```powershell
development/tools/runtime/smoke_self/test.cmd
development/tools/runtime/smoke_self/build-capture.cmd ability
# 必须先退出游戏。已有候选先 Remove，再 Install。
powershell -NoProfile -ExecutionPolicy Bypass -File development/tools/runtime/smoke_self/deploy-capture.ps1 -Action Remove
powershell -NoProfile -ExecutionPolicy Bypass -File development/tools/runtime/smoke_self/deploy-capture.ps1 -Ability
```

`Remove` 需要先有该脚本保存的安装状态。脚本检查 EXE 哈希、拒绝覆盖现有 DLL，并归档移除的版本。能力构建产物为 `development/build/smoke-self/ability/smoke_capture.wrgp.dll`，目前沿用开发部署文件名。默认无 `ability` 的构建为历史捕获器，不是能力实现；不要同时装旧探针或 proof 版。

运行时依赖自建的 WRG-Patcher 插件加载器及已启用的模型 Mod；见 [运行时说明](../tools/runtime/README.md)。本机模型 NDF 已改为无迫击炮版本，SHA-256 `eda9bb1e7ef12463bc0cb5a230620d839eaf6242c6b1b844a8569c5377e19b10`，控制器登记哈希一致。

数据配方 `combat_changes.json` 已更新到 `0.5.0`，删除旧烟雾克隆、挂载、库存及本地化，保留其他改动。数据构建候选位于 `development/build/smoke-self/release-0.5.0/`；它是控制器数据包，单独安装不包含运行时能力。仓库根 `release/` 仍保留此前发布包，本轮尚未替换为整合分发包。

## 验证证据

- MSVC x86 `/W4 /WX` 构建与核心测试通过。核心检查 4999/5000 ms 冷却边界、8 次耗尽、不同车辆、不同配置、失败不扣数、重入、跨局身份、陆地齐射（2 团主烟 + 0.2 秒后每侧 2 团、只扣 1 次、延迟 199/200 ms 边界）、直升机 Z 规则（主/侧 100 m→75 m、低空钳地，正下方双烟落地），以及军舰弹幕（10 波、每波 3 点各 2 团 + 0.2 秒后仅正前方空中 2 团、16 次、15 秒冷却、移动后按实时位置落点）。
- 无迫击炮 UI 实测：8→7、镜头缩放后标签保持、双击只消耗一次、两车独立库存、8 次耗尽及 0 次拒绝；看到原生白烟。
- 同一游戏进程退出战场后重新建立 Skirmish，车辆恢复 8 次，并再次成功创建烟雾显示 7。
- 游戏内只读采样记录生成 tick 790、恢复可用 tick 815，确认 25 tick = 5 秒，详见 `smoke-self-ability-test/cooldown-live.json`。

日志与继续入口：[smoke-self-resume.md](../logs/2026-12-07/smoke-self-resume.md)。完整游戏日志位于同目录 `smoke-self-ability-test/`。
