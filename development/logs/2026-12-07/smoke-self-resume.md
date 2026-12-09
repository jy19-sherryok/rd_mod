# Smoke Self continuation — 2026-12-07

## 最终配置表版本实测（最新）

- 已安装 `0.5.0-dev`，DLL SHA-256 `5790f8eddad5bfef0d55dd80768c80677754dcf725116975dd6741d2e872baa6`，加载与六处挂钩返回 0。中国 Skirmish 第三轮用新车型配置表正常显示 8，双击仅创建一团变 7；放大后确认原生白烟，标签保持正确，再单击变 6。线程 UI 16216、仿真 43340。
- 游戏内冷却精确实测成功：第二次创建 tick 790，按钮到 814 仍禁用，815 内从禁用恢复可用，正好相差 25 tick = 5 秒。只读 7 秒采样保存在 `smoke-self-ability-test/cooldown-live.json`。初版检查器错误地不允许边界同 tick 内先禁用后启用，已修正验证条件以容纳 UI 异步查询；无需改运行时代码、未重采样，原始 samples 保留。
- 核心新增不同车型配置共存和源高度放置测试，通过。运行时构建、核心测试、0.5.0 数据候选（6 规则、164 审计）及三个差分哈希校验均通过。最终游戏日志已保存为 `smoke-self-ability-test/final-0.5.0-dev.log`。测试完成后通过 Alt+F4 退出，能力 DLL 保留安装，用户下次可直接进中国卡组 Skirmish 验证。

## 整理与跨局复测（最新）

- 同一进程结束上局后重新进入中国 Skirmish，新的 ZTZ-100 显示 8，单击成功起烟并显示 7。UI 线程仍 73704，仿真新线程 8572，实体 a7 tick 597。日志已存 `smoke-self-ability-test/same-process-second-battle.log`，随后游戏通过 Alt+F4 正常退出。
- 新增 `bindings.h` 车型表；运行时不再把车型及烟雾选择写死在执行逻辑。容量、冷却、距离、方向、放置方式通过表项复用核心。UI 查询限制为最多一个待处理任务，发布缓存只保留最新查询选择，避免暂停积压。
- 整理版 `0.5.0-dev` 已通过 MSVC x86 `/W4 /WX` 构建，准备部署最后一轮复测。`combat_changes.json` 更新到 0.5.0，无旧迫击炮配置；空编辑器数据构建成功，6 条规则、164 审计行，候选 `development/build/smoke-self/release-0.5.0/`。根 release 尚未替换整合包。

## 无迫击炮独立能力实测通过（本轮记录）

- `0.4.2-dev` 已在离线 Paddy Field 中国卡组实测。无迫击炮的 ZTZ-100 使用第三个高级指令空槽显示 `smoke self(8)`。单击直接生成白色烟团、显示 7，无选点；缩放镜头后文案保持正确。武器栏仅 105 mm 主炮、7.62 mm 同轴、12.7 mm RWS。
- 两辆测试车独立库存：实体 `82` 使用后剩 6；切换 `7e` 首次仍为 8，使用后 7；切回 `82` 仍为 6。实体 `82` 八次成功生成后为 0，按钮置灰，再双击未新增日志或实体。快速双击可用按钮仅消耗一次。
- 保存完整引擎日志 `smoke-self-ability-test/no-mortar-ui-pass.log`。实体 `82` 成功 tick 为 271、386、573、615、652、689、722、795；另一车 `7e` tick 508。创建返回均非空，UI 线程 73704、仿真线程 67588。
- 当前游戏仍在本轮战场，插件 `0.4.2-dev` 已装，NDF 无迫击炮版本 SHA-256 `eda9bb1e7ef12463bc0cb5a230620d839eaf6242c6b1b844a8569c5377e19b10`。后续需验证同进程重新开局清零，整理配置表、配方、文档及可复现构建。精确 5 秒边界已有核心测试，游戏内目前验证了冷却置灰与防双击，尚未专门计时边界。

## 前期接续检查点（历史，当前状态见最上方）

### 单位接入续作

- 无迫击炮首轮发现原生 HUD 三个固定槽仅使用 Move Fast、Reverse，最后空槽 `order=FFFFFFFF`，所以不会找到现成 Smoke Pos。已新增 `bind_smoke`，对本地支持单位使用原生 `11C9EE0(root, flags, smoke-order-descriptor, current-order, empty-button)` 为未用槽绑定烟雾描述符，再覆盖文案及独立触发。新构建 `0.4.2-dev` 编译通过，准备部署复测。此阶段无迫击炮数据已安装，勿把 UI 缺失误报为实现完成。
- 已构建并部署 `0.4.1-dev`，修正原生标签被覆盖时的恢复，并将所有车辆解析、位置、库存和仿真时钟读取移到仿真同步任务。UI 每 100 ms 发无副作用查询，只使用发布的状态缓存，析构递增 epoch 丢弃旧 HUD 请求。
- 为验证彻底脱离武器的行为，游戏退出后已保存当前模型包和 XML 到 `development/build/smoke-self/legacy-removal-backup/`，使用既有 `patch_pack_ndf.py` 从炮塔移除 126031、库存组 3 改为 -1，模型包回读验证通过，外观对象校验未变。新 NDF SHA-256 `eda9bb1e7ef12463bc0cb5a230620d839eaf6242c6b1b844a8569c5377e19b10`，控制器 model-loader.xml 已同步。当前 release 和 combat_changes.json 仍为 0.4.2 历史迫击炮版本，需测试成功后同步构建配方，避免今后构建恢复旧武器。
- `0.4.0-dev` 首次 UI 实测成功。原生按钮显示 `smoke self(8)`，单击后无选点流程，日志记录创建并显示 7，后续再次点击显示 6。放大后已亲眼看见车辆附近的白色烟团。双击试验仅额外创建一团，剩余降到 5。连续三次创建的 tick 为 430、479、825，返回均非空，旧烟雾武器仍是 8/8。证据 `smoke-self-ability-test/first-ui-pass.log`。发现原生 UI 会在换镜头/刷新时重写 Smoke Pos 标签，插件只按数量更新的缓存会漏掉恢复，准备改为校验当前 SmartText 后重应用。
- 首轮实测 UI 线程 16976、任务执行线程 12852，确认为不同线程。已有递归锁只保护能力状态，不能保护引擎对象寿命，准备进一步将所有仿真对象解析移动到原生同步任务，UI 只读发布的状态缓存与发送查询/激活请求，避免 UI 线程调用位置模块。
- 新增 `runtime.cpp` 的 `0.4.0-dev` 完整接入候选，`build-capture.cmd ability` 编译通过 `/W4 /WX`。替换 HUD 逐帧虚方法 `19FFEF4`、命令回调 `19FFF38`、三个 HUD 析构入口和原生同步任务执行 CALL `1359D1F`，先逐项校验原值，再安装并提供失败回滚。所有选择均为 ZTZ-100 时将 Smoke Pos 替换为 `smoke self(Y)`，自建原生 GenericGiveOrderToSelectionSyncItem 队列任务标记 `534D4B`，在仿真执行入口调用独立 Ability 与烟雾工厂。保存和恢复原标签通过原生 SmartText 引用计数，未使用临时指针当持久文本。此版本尚待首次启动验证。
- 修正 GUID 后第二轮中国卡组实测成功。选中 ZTZ-100，移动后点击 Stop，记录 `ztz100=1`，车辆位置 `(1078499.38,843701.62,32770.00)`，车体前向 `(0.8982,0.4395)`，直接生成返回 `A29C9A30`，地形投影后落点 `(1079833.88,844354.62,32760.00)`，水平距离约 1485.7 内部单位即 20 米。`second-pass.log` 保存本轮证据。游戏继续响应，无需旧迫击炮开火。当前镜头未及时捕捉烟团视觉，仍需专门复测。
- 当前修正版 `0.3.0-unit-proof` 已安装，游戏 PID 53724 处于离线 Skirmish，已切 Bullet Time。该测试版本只在本进程首次合格 Stop 时生成一次，后续不会重复。下步接入独立 UI 按钮与原生同步任务，再验证画面、库存和冷却。
- 新增 `native_unit.h`，从 UI 注册 ID 经 `0xB07460`、`0xB00690` 解析活跃车辆，验证归属，再从模块列表找到位置模块，使用 `0xB50580` 取得车体变换和前向。第一轮中国卡组实测在移动后点击 Stop，原生同步任务调用点 `0x1359D1F` 的包装器成功命中，记录实际 ZTZ-100 的 UI ID `c00000c3`、仿真 ID `a5`、位置 `(1094503.50,852315.94,32770.00)`、水平前向 `(0.8774,0.4798)`。未移动时 Stop 置灰，无事件。
- 此轮车辆 GUID 验证提前退出，没有尝试创建。已读取实际描述符，确认 ZTZ-100 GUID 正是 `00000000000000000000000096070000`。此前从另一个 Paladin 样本推断第三字为 3 不适用于本车，现已改用完整精确 GUID。证据已保存到 `development/logs/2026-12-07/smoke-self-unit-proof/first-pass.log` 和 `first-pass-unit.json`。
- 烟雾原生初始化 `0xD10B2D–0xD10B75`、寿命更新 `0xD10EFD–0xD10F0E` 确认当前仿真 tick 位于世界对象 `[*0x201D31C]+0x2BC`，秒转 tick 常量 `0x193DE20` 为 5.0，5 秒冷却对应 25 tick，仍需通过暂停与变速实测。
- 开发命令 `build-capture.cmd unit-proof` 和 `deploy-capture.ps1 -UnitProof` 已加入，MSVC x86 `/W4 /WX` 编译通过。该版本保留 Stop 原行为并在第一次合格 ZTZ-100 Stop 后尝试额外起烟，用于先验证前方 20 米原生生成。它尚无专用按钮和库存。第一轮结束时游戏仍运行，准备退出后部署修正版复测。

当前已打通独立调用原生烟雾工厂的第一轮实测。ZTZ-100 的完整 Smoke Self 功能仍待接入。结束本次记录时已关闭游戏，并通过部署脚本移除了测试 DLL，原始采样及加载器日志已归档。

### 已完成与证据

- 独立能力核心在 `development/tools/runtime/smoke_self/ability.h`，支持按车型配置烟雾描述符、次数、冷却、前向距离和放置方式。ZTZ-100 目标为 8 次、5 秒模拟时间冷却、前方 20 米，显示 `smoke self(Y)`。现有离线测试通过，覆盖扣次数、冷却边界、车辆身份、归属、失败和重入。
- `native_spawn.h` 已实现按完整 GUID 查询 60 mm 烟雾描述符、地形投影、调用原生构造器、创建实体及清理引擎管理成员。入口来自本地可执行文件 `0xCF9342–0xCF94EC` 的原版烟雾落弹序列。生成过程独立于迫击炮弹道。
- 第一轮 proof 因归属参数理解错误提前退出。现已确认 `0xB3A3A0` 接收 `sipTTeam*`，并已修正。修正后的离线 Skirmish 复测成功，加载器报告 `0.2.0-proof` 安装成功，随后记录 `team=91A69BD0 smoke60=7DB828F0 result=649971F0 XY Z=(825227.0,885700.6,32760.0)`。返回对象的 `+0x28` 已由代码核对为请求的烟雾描述符，记录成功后游戏仍响应。
- 此次 proof 借助本地 Paladin 的首次正常 155 mm 烟雾落弹进入已知仿真回调，再直接调用工厂额外创建一团 60 mm 烟雾。诊断落点沿内部 X 轴偏移 165 米以便辨认。该试验尚未使用车辆位置、炮塔朝向或独立按钮，烟雾视觉表现与实际遮蔽仍待专门验证。
- 最新证据已复制到 `development/logs/2026-12-07/smoke-self-factory-proof/`，包括 `patcher.log`、`paladin-proof.bin` 和解码后的 `paladin-proof.json`。捕获为 5 条原版落弹记录，共 4820 字节，SHA-256 为 `c00f6ff6f26b906bf0a35d4f92c3349d0e30c03ad89333cf338391918b709f27`。额外工厂创建绕过被观察的调用点，其成功证据在同目录的 `patcher.log`。
- `build-capture.cmd proof` 用 MSVC x86 `/W4 /WX` 构建通过，产物位于 `development/build/smoke-self/capture-proof/`。默认捕获构建目录为 `capture/`。解码器已将 source 字段更名为 team，避免把队伍对象当成车辆。

### 当前安装与恢复状态

- 游戏已退出。`deploy-capture.ps1 -Action Remove` 已完成，游戏 Mod 目录中的 `smoke_capture.wrgp.dll` 已移出，`installed.json` 已归档。停用的 DLL 和采样继续保存在 `development/logs/smoke-self-capture/`。
- 临时 875 米迫击炮诊断包此前已经恢复。本次再次核对已安装模型包 SHA-256 为 `b338715d4765cd777960c4e2f0af8c6a7b2a72183c3a162f75bfd537d49097a7`。ZTZ-100 的旧烟雾武器目前仍存在，完整替代与移除尚未完成。
- 本会话确认完全访问权限有效，用户手动登录曾成功进入主菜单。后续对照局通过 Cancel 跳过可选登录进入离线 Skirmish。新代码及日志目前保存在工作区，尚未提交 Git，也未形成新发布版本。

### 下一次从这里继续

1. 先读本节及 `native_spawn.h`、`capture.cpp`。后者默认只捕获，显式 proof 构建会在首次本地 155 mm 落弹后尝试额外生成一次 60 mm 烟雾。它仍是开发验证入口。
2. 优先验证直接创建的 60 mm 烟雾视觉、存活和实际遮蔽，并将触发入口从 Paladin 落弹迁移到适合独立能力的仿真调度。
3. 结合下方已定位的单位注册、持有队伍、位置模块与 HUD 路径，接入被选中 ZTZ-100 的身份、存活、归属、位置和炮塔前向。允许先用车体前向。识别模拟时钟，接通每车状态及跨局清理。
4. 实装单击 `smoke self(Y)`、8 次、5 秒冷却、固定前方 20 米立即生成，并验证连点、耗尽、换选车辆和重新开局。完成替代验证后移除旧烟雾迫击炮，同步数据包及控制器哈希。
5. 游戏 UI 使用 `@oai/sky`。有时默认截图会报 `foreground window did not report a process id`。此次单独 `activate_window` 后先读取 `include_text:true, include_screenshot:false`，再读取 `include_text:true, include_screenshot:true` 恢复了画面。结束时游戏已关闭，后续需重新枚举窗口。

## 完全访问会话检查点

ZTZ-100 的独立主动烟雾尚未接入游戏。最终规格为每车 8 次、5 秒模拟时间冷却，按钮显示 `smoke self(Y)`，从当前位置沿炮塔前向 20 米立即生成烟雾。车体前向可作为后备。接通并验证后移除旧烟雾挂载。离线能力层已按这个文案更新，测试覆盖 8、7、0 次、冷却边界、落点、不同车辆和生成失败。

### 实测

- 当前会话可以写游戏目录。探针 0.1.0 最初在插件初始化时返回 −1，内存的原调用字节保持 `e8 8f fc df ff`。0.1.1 改在 `WRG_EV_GAME_LOADED` 安装，加载日志确认插件及挂钩均返回 0。手动登录后成功进入主菜单，后续跳过登录也能开离线遭遇战。
- Paddy Field 中国卡组两轮均部署并选中 ZTZ-100。原 17.5 米直射版和临时 875 米曲射诊断版发出 Smoke Pos 后，地面出现指令十字，但弹量保持 8/8，探针两次均无记录。该试验只用于采样。玩家确认原短射程版已有尝试移动后拒绝射击的问题，最终能力无需修复该弹道。临时修改过的模型包及控制器 XML 已按备份哈希恢复，模型包 SHA-256 为 `b338715d4765cd777960c4e2f0af8c6a7b2a72183c3a162f75bfd537d49097a7`。
- 美国卡组同图购买原版 M109A6 Paladin，使用 Smoke Pos 在 HOTEL 起烟。地图可见白烟，弹量从 35/35 降到 30/35，探针采集到 5 条有效记录，共 4820 字节。原始证据在 `development/build/smoke-self/paladin-stock.bin`，SHA-256 为 `cf0eac53efbdd0893fae6eb8f03719a09a2e5beee5bb29209c4e8fcB7cf495c2`，解码文件同名 `.json`。
- 5 条记录线程均为 1720。创建参数 `+0x14` 指向 `sipTTeam`，样本地址为 `0x91B196E0`，vtable 为 `0x1993D9C`，队伍 ID 在 `+0x20`，归属索引在 `+0x5C`。带烟雾的车辆与该对象是两个不同的仿真实体。烟雾世界索引 8，Paladin 烟雾 GUID 为 `000000000000000004000000ed030000`（与 ZTZ-100 预期使用的 60 mm 实体 GUID 不同）。返回对象非空，vtable `0x199D9A8`。首发位置 X/Y/Z 为 `446374.6875, 1138127.75, 36860.0`。这些地址与线程 ID 属于本次进程。

### 接续入口

1. 活动车辆使用 `sipTUniteGamePlay`（vtable `0x199440C`）。注册 ID 位于 `+0x20`，描述符位于 `+0x28`，`0xB00690` 对注册 ID 解析有效车辆并检查 `+0x2C == 1`。游戏用 `0xB9C670` 通过车辆 `+0x3C` 解析当前持有队伍，再以 `0xB3A3A0` 验证本地归属。位置模块 `0x19A1184` 的 `+0x30` 为 XYZ；`0xB50580` 构造模块变换矩阵。单位寿命识别、炮塔朝向和仿真时钟仍需实测。运行时不得缓存活动对象的裸指针跨局使用。
2. 照 `0xCF9342–0xCF94EC` 的构造与清理序列封装地形投影和实体创建。独立工厂已在后续 proof 中成功返回对象，详见最上方最新检查点。能力按钮尚待连接。
3. 定位 HUD 的选择和按钮调度。部署阶段用的战场右侧 HUD 类 vtable 是 `0x19FFEEC`，构造处在 `0x11C36F9`。旧 Smoke Pos 行为不适合当作能力执行器。
4. 此处早期记录之后已完成 proof 复测及停用归档，当前游戏关闭、诊断 DLL 已移除，详见最上方最新检查点。

### 独立工厂试验

- 新增 `native_spawn.h`，按引擎调用构造和清理烟雾参数，并从描述符注册表按完整 GUID 查询 60 mm 烟雾。`build-capture.cmd proof` 和 `deploy-capture.ps1 -Proof` 构建及安装独立的离线对照 DLL。默认捕获版仍只观察原版落弹。
- 第一次对照局原版落弹成功，测试入口在归属校验处退出。对照 `0xCFE2D5–0xCFE2E3` 与活跃世界的 `+0x64` 字段确认 `0xB3A3A0` 比较的是 `sipTTeam*`，之前推断为队伍索引。已改用指针参数，后续复测成功返回烟雾实体，详情见最新检查点。

## 上一会话记录（历史）

下文中的访问权限问题已解决。此次采用原版 Paladin 对照取得了样本，ZTZ-100 原烟雾迫击炮试验和恢复均见上文。

### Actual status

Smoke Self is **not implemented in the game yet**. The independent charge/cooldown
core passes its offline tests; this does not validate a native action or smoke spawn.
The legacy mortar remains installed. No release/profile/game data was changed in
this continuation.

## New development bridge

- `development/tools/runtime/smoke_self/capture.cpp`: typed cdecl wrapper for the
  original smoke-impact call at `0xCF946C`, preserving all five original arguments
  and the original return value. No naked stubs or global saved registers.
- Validates image timestamp, image size, base and exact original call bytes before
  patching. It changes one call in process memory only, not the executable on disk.
- Saturating atomic limit of eight records per process, each 964 bytes. No scans,
  per-frame hooks or formatted per-event logging. Native call runs first.
- Records source object, smoke descriptor, native parameters and returned entity;
  it cannot create extra smoke and cannot install an ability button.
- `decode_capture.py` reads the bounded binary format offline.
- `deploy-capture.ps1` has explicit Install/Remove operations, verifies the game
  executable, refuses to overwrite an existing DLL, records the installed hash,
  and preserves removed DLL/capture bytes in project logs. No administrator request
  or automatic launch. Never include this diagnostic DLL in release artifacts.

## Validation

MSVC x86 `/W4 /WX` DLL build succeeded. Export `WrgPluginInit` and x86 machine type
verified. Malformed/truncated/oversized captures rejected by decoder. PowerShell
deployment script parses successfully. Existing ability tests passed again.

## Concrete deployment blocker

The previous host Node tool is unavailable (`Managed execution requires a usable
CODEX_CLI_PATH`). A normal Copy-Item to
`D:\SteamLibrary\steamapps\common\Wargame Red Dragon\mods\ztz85iia_model_probe\smoke_capture.wrgp.dll`
failed with Access denied. Current writable roots exclude the game directory.
No elevation or other write route was attempted after that denial.

The game was opened once, reached its login dialog, then exited with Alt+F4 before
the attempted deployment. No skirmish or new capture was run this continuation.
The game directory must be writable in this session before deployment/verification
can continue. The DLL remains in `development/build/smoke-self/capture/`.

## Next unresolved integration work

1. Capture a real ZTZ-100 mortar smoke event in a China-deck skirmish to verify the
   actual source object's type, identity and simulation thread. Do not infer this
   from a client display object or old probe labels.
2. Connect direct native smoke creation with correct managed-member cleanup and
   source/ownership validation, then verify actual occlusion in battle.
3. Connect a distinct tactical button/dispatch, unit position and heading,
   simulation clock, eight charges and five-second cooldown. Show remaining count.
4. Remove legacy mortar only after its independent replacement works; update
   affected archives, controller hashes and modification audit together.

## 0.5.1-dev：按钮 N/M、200 米主烟 + 0.2 秒扩散

- `ability.h`：`View::label()` 改为 `smoke self(N/M)`；`Config` 新增 `extra_count/extra_forward_m/extra_lateral_m/extra_delay_ms`；`activate()` 只立即生成主烟团，其余按仿真时钟排进 `pump()`；扩散不额外扣次数、不延长冷却。
- `bindings.h`：ZTZ-100 主落点 20→200 米，扩散 2 发、前方 150 米、左右 200 米、延迟 200 ms。
- `runtime.cpp`：`Sink::context()` 携带队伍指针供延迟烟团使用；`execute()` 在仿真任务里按到期时间释放扩散；`refresh()` 用实际容量显示 N/M。版本 `0.5.1-dev`。
- 核心测试已更新并通过（延迟 199/200 ms 边界、左右坐标、只扣 1 次）；DLL `8767bda2…` 已部署。

## 0.5.2-dev：75 米双发主烟、50 米四发侧烟，Z-9A HJ-8 接入

- 按钮维持 `smoke self(N/M)`：ZTZ-100 为 8 次，Z-9A HJ-8（unit 20544，DescriptorId `000000000000000000000000f6080000`）为 2 次；0/M 时置灰。
- 主落点：车体前向 75 米一次生成 2 团重叠烟；0.2 秒后在前方 50 米、左右各 50 米各生成 2 团重叠烟（共 4 团）。整组只扣 1 次。
- 新增 `Placement::AboveGroundClamped`：烟雾 Z = max(单位高度 − 25 米, 该点地面)；Z-9A 用它把烟放在机身下 25 米、且不低于地面。
- `ability.h` 增加 `main_count`/`clearance_m`，扩散位置在激活时一次算好，`pump()` 只按到期时间生成；`bindings.h` 两条表项；`native_layout.h` 增加 Z-9A GUID。
- 核心测试通过（双主烟、四侧烟、199/200 ms 边界、直升机 100 m→75 m、低空 10 m→地面 7 m）；DLL `735a4a67…` 已部署，版本 `0.5.2-dev`。

## 0.5.3-dev：全陆地/全直升机默认启用，军舰弹幕，Kongo 实装

- `unit_registry.h`：从 NDF DescriptorId 与 baseline 类别生成陆地 1708、直升机 167 的全表；`bindings.h` 改为三类配置（land/heli/naval）并按其分派，Kongo 显式匹配。
- 陆地：8 次、5 秒、75 米双发主烟 + 0.2 秒后 50 米/左右 50 米各两发。直升机：2 次、5 秒、同一齐射 + 机腹正下方两发、Z=max(高度−25, 地面)。军舰（Kongo）：16 次、15 秒、10 波×1 秒、每波 3 点各 2 团海面 + 0.2 秒后空中 150 米各 2 团，155 mm 烟。
- `ability.h` 新增 `Pattern::Barrage` 与计划式激活；核心测试通过（陆地齐射、机腹双烟、10 波弹幕、199/200 ms 边界）。
- 机制规格写入 `new schema.md`；DLL `ef9ecb0b…` 已部署，版本 `0.5.3-dev`。

## 0.5.4-dev：直升机正下方落地、军舰实时弹幕、空中只留正前方

- 直升机：`below_count` 两团改为直接落在地面（Z=地面高度），主/侧仍为 max(高度−25 米, 地面)。
- 军舰：每波 3 个水面位置各 2 团；0.2 秒后只保留正前方位置的空中 150 米 2 团，删除两侧空中烟。每波 8 团、每轮 80 团。
- 弹幕改为锚定式：pending 记录单位实体与相对偏移，`pump()` 在释放瞬间通过 `SpawnSink::unit_pose()` 重新解析单位实时位置；新增 `resolve_entity` 按仿真 ID 取姿态。
- 核心测试通过（移动后 0.2 秒空中烟与后续波次均落在新位置；机腹双烟 z=地面）。DLL `98751d6e…` 已部署，版本 `0.5.4-dev`。
