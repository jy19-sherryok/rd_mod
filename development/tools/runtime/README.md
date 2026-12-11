# 运行时扩展：自建加载器插件（路线 D）

当前统一开发层为`0.21.0-integrated-weapons-dev`，使用
`weapon_targets/build.cmd`离线构建全部已接入机制；`weapon_targets/deploy.py`
统一install/restore，游戏须关闭。输入固定为0.18整合包对应的fpv-variants层，先
生成HJ-9/HJ-8机制图，再生成可拦截分类，保留680米APS和五架库存HUD。
不在当前上层运行下文历史单功能安装器；当前基线与验证记录见[missile.md](../../../missile.md)。

本地最新整合层为 `0.15.0-datalink-dev`：使用 `smoke_self/build-capture.cmd datalink`，
加入原生制导弹药的独立视野、共享目标登记与中国 SPECIAL IL-102 测试机。
构建和验证边界见 [弹药数据链](../../docs/DATALINK.md)。

其下层 `0.14.0-illumination-dev` 使用 `smoke_self/build-capture.cmd illumination`
保留主动烟雾、FPV、空警、地面／空中电子战和消防飞机，加入 YW-381 照明弹。
私有数据头、部署顺序与单机实测见 [照明弹](../../docs/ILLUMINATION.md)；
[消防飞机](../../docs/FIREFIGHTER.md) 是其下层。下文 fpv／missile 命令是各历史层入口。

FPV v1 入口为 [../../../fpv.md](../../../fpv.md)。共享运行时 `smoke_self/runtime.cpp` 以 `smoke_self/build-capture.cmd fpv` 构建；`fpv/test.cmd` 验证离线控制核心及原生适配编译，`fpv/verify_data.py` 回读本机生成的数据候选。构建需要本机游戏资源及加载器头文件，GitHub 只保存源码与制作配方。

WZ-550 红箭 9 候选入口为 [../../../missile.md](../../../missile.md)：`missile/build.cmd` 构建与验证，`missile/deploy.py install|restore` 独立安装 / 回退。共享运行时用 `build-capture.cmd missile` 构建，包含原 Smoke Self 与 FPV。当前本机已安装，游戏内效果待实测。

当前状态（2026-12-08）：Smoke Self 已扩展到全部陆地单位与全部直升机，并为军舰加入持续弹幕（Kongo 实装测试）。`smoke_self/runtime.cpp` 使用原生 HUD 空槽与仿真任务；机制规格见 [new schema.md](../../../new%20schema.md)，实现与验证见 [SMOKE_SELF.md](../../docs/SMOKE_SELF.md)。`smoke_self_probe` 1.2 和捕获/proof 构建属于历史诊断，不要作为能力部署；下文探针记录保留为历史。

本目录保存我们自己的运行时插件方案：不修改、不反编译 BlackTeaRemos 的工具，而是基于 **WRG-Patcher 的 Apache-2.0 源码**构建一个带插件加载的 `version.dll`，再用我们自己的插件实现数据层做不到的行为（例如 Smoke Self 按钮）。

## 许可边界（先读）

| 组件 | 许可 | 我们能做什么 |
|---|---|---|
| WGRD Mod Toolkit（`wgrd-gui.exe`） | 自定义许可：Mod 归作者，**工具本身保留一切权利**；只允许下载和使用官方二进制；禁止再分发、反编译、反汇编、逆向 | 可以用它做 Mod；**不能**打包进发布包；**不能**反编译/逆向 |
| Toolkit 生成的 Mod（含 `mod.json` 署名） | 归 Mod 作者 | 可以分发、出售，保留 `Created with WGRD Mod Toolkit by BlackTeaRemos` 署名 |
| WRG-Patcher（`version.dll`） | **Apache-2.0** | 可以阅读、修改、重新编译、再分发（保留 LICENSE/NOTICE，标注修改） |
| `blacktearemos_extensions.dll` | Toolkit 的签名扩展；加载器只信任固定公钥与固定文件名 | 不自行修改；由 Toolkit 构建进 Mod；我们的 fork 保留对该扩展的信任 |
| `version_real.dll` | Windows 系统库副本 | **不能随包分发**，安装时从本机 `SysWOW64` 复制 |

结论：官方的 Toolkit GUI 不能进发布包；WRG-Patcher 可以；扩展仍由 Toolkit 提供。若走本目录的路线，玩家的运行时只需要"我们的加载器 + 我们的插件 + 数据包"，不依赖 Toolkit 的任何二进制。

## 我们改了什么

官方 release 构建把 Mod 插件加载编译掉了（README：*Mod-provided DLL plugins are disabled by `WRG_RELEASE`*）。本 fork 增加一个最小改动：

- `src/plugin_load.cpp`（新增）：遍历 `mods/load_order.txt` 中启用的每个 Mod 目录，加载其中所有 `*.wrgp.dll`，调用导出 `WrgPluginInit(const WrgApi*, WrgPlugin*)`，把结果写进 `patcher.log`（`WRGPLUGIN` / `WRGPLUGIN-LOAD-FAIL` / `WRGPLUGIN-NO-INIT`）。
- `src/patcher.cpp`：在加载签名扩展之后调用 `wrg_plugins_load()`。
- `src/internal.h`：声明 `wrg_plugins_load`。

补丁见 [plugin-load.patch](plugin-load.patch)。

插件拿到 `include/wrg_patcher.h` 的 `WrgApi`：`redirect_pack`、`splice`、`hook_import`、`read_mem`、`write_mem`、`module_base`、`on_event`、`game_version`。这套 API 是官方公开头文件，足够做运行时改动。

## 构建

需要本机 MSVC（x86）与 Windows SDK。当前机器：Visual Studio 2022 Build Tools 17.13，MSVC 14.43，Windows SDK 10.0.26100。

```powershell
git clone https://github.com/BlackTeaRemos/WRG-Patcher.git development/build/wrg-patcher
Copy-Item development/tools/runtime/plugin-load.patch development/build/wrg-patcher/
cd development/build/wrg-patcher
git apply plugin-load.patch
```

然后在 x86 开发者命令提示符（`vcvars32.bat`）里编译：

```bat
cl /nologo /O2 /LD /EHsc /std:c++latest /D_CRT_SECURE_NO_WARNINGS /DWRG_RELEASE /I include ^
  src\patcher.cpp src\hook.cpp src\redirect.cpp src\overlay.cpp src\overlay_load.cpp ^
  src\manifest.cpp src\edat.cpp src\version_gate.cpp src\version_anchor.cpp ^
  src\plugin.cpp src\plugin_load.cpp src\ipc.cpp src\mapdir.cpp src\tier.cpp src\revision.cpp ^
  src\version_shim.cpp /Fe:version.dll /link /DEF:src\version.def /OUT:version.dll
```

插件：

```bat
cl /nologo /O2 /LD /EHsc /std:c++latest /D_CRT_SECURE_NO_WARNINGS /I include ^
  plugin\smoke_self_probe.cpp /Fe:smoke_self_probe.wrgp.dll
```

离线校验插件契约（不进游戏）：

```bat
cl /nologo /O2 /EHsc /std:c++latest /I include plugin\host_test.cpp /Fe:host_test.exe
host_test.exe smoke_self_probe.wrgp.dll
```

2026-12-06 实测输出：`init result=0 name=smoke_self_probe version=0.1 api=65536`，并收到一次 `WRG_EV_GAME_LOADED`。

## 安装与回滚

安装：

1. 备份游戏根目录的 `version.dll`（官方 3.0.0 为 `836af52a…`）。
2. 用我们编译的 `version.dll` 覆盖。
3. 把 `*.wrgp.dll` 放进任一启用 Mod 的目录。
4. 若控制器登记了模型加载器，同步修改 `controller-data/installs/<id>/model-loader.xml` 中 `version.dll` 的 SHA-256。

回滚：把官方 `version.dll` 复制回去，并把 `model-loader.xml` 的哈希改回 `836af52a…`。当前探针版本安装的哈希为 `160a1e4b…`。

游戏内确认：查看 `mods/patcher.log`，应出现 `WRGPLUGIN ... result=0 name=smoke_self_probe version=0.1`。

## 已知限制与风险

- 官方 release 加载器不加载任意插件；本方案需要玩家使用我们的 `version.dll`。它与官方加载器同源，保留对官方签名扩展的信任，因此现有模型 Mod 仍可加载。
- 插件加载任意 DLL 是安全边界：只有放进启用 Mod 目录的 `*.wrgp.dll` 才会被加载，发布时应只带我们自己的插件。
- 下文 `plugins/smoke_self_probe.cpp` 是历史探针；实际能力入口是 `smoke_self/runtime.cpp`，构建命令 `smoke_self/build-capture.cmd ability`。

## 逆向进展：烟幕网络动作（2026-12-06）

目标是把"玩家点烟幕"这条链路找出来，最终改成"点按钮即在前方 20 m 生成"。目前定位到：

| 地址 | 内容 |
|---|---|
| `0x19A01CC` | `TNetworkActionLaunchFumigene` 的 vtable（RTTI 已解析：字符串 `.?AVTNetworkActionLaunchFumigene@IA@Eugen@@`） |
| `0xB2AED0` | 该类的析构/清理函数 |
| `0xB2ED60` | 分配 0x2c 字节并构造该动作（`operator new` → 初始化 → 写 vtable） |
| `0xB36490` | 另一个构造/派发路径（`0x4e69f0`、`0x5231b0`、`0x51ceb0`…），4 个参数 |
| `0xB23268` | `push esi` 后 `call 0xB2ED60` 的调用点 |
| `0x1309167` | 压入 3 个参数后 `call 0xB36490` 的调用点 |

探针插件 0.2 在这两个调用点安装 5 字节 `E8` 重定向到自己的 naked stub：stub 保存寄存器、记录 `ecx` 与栈上 4 个参数，然后尾跳回原目标。这样不改变调用语义，只观察。

下一步：玩家在游戏里点一次烟幕（B + 选点），读 `patcher.log` 的 `smoke_probe:` 行，确定哪条路径生效、参数里哪个是位置/朝向，再实现"固定 20 m"。

### 第一次采集结果（2026-12-07 00:00）

玩家完成一次烟幕射击后，`patcher.log` 只有钩子安装记录，**两条调用点都没有触发**：

```
smoke_probe: site_A(0xB23268->0xB2ED60) patch ... result=0
smoke_probe: site_B(0x1309167->0xB36490) patch ... result=0
```

结论：玩家的烟幕命令走的是"射击到指定位置"的普通弹药订单（烟雾由弹丸命中的 `SmokeDescriptor` 生成），不是 `TNetworkActionLaunchFumigene`——后者大概是舰船烟幕/特定单位的能力，不走我们的坦克。

### 探针 0.3：订单工厂探针

改为观察订单创建链，钩住 10 个调用点：动作工厂 thunk（`0xB23231/3C/47/52/5D/68`，分别对应 `0xB2F1A0`、`0xB2E240`、`0xB2F650`、`0xB2E330`、`0xB2E9F0`、`0xB2ED60`），`GiveOrderStandard` 的另一构造（`0xB36161`、`0xBD7940`），以及 `TShootOrderParameters` 的两个构造（`0xCFAE97`、`0xD2BEE0`）。

统一用一个 naked stub：保存寄存器 → 按返回地址反查站点 → 记录 `ecx` 与 4 个栈参数，并对看起来像指针的参数转储 6 个 dword → 覆写 pushad 帧里的 EAX 槽为原目标地址 → `popfd/popad/jmp eax`。无全局跳转目标，避免多线程竞争。

已装入（`smoke_self_probe.wrgp.dll`，SHA-256 `0cef1889…`），等待第二次采集。

### 第一次启动崩溃与修复（2026-12-07 00:05）

探针 0.3 首次进入游戏第一屏即 `ACCESS VIOLATION (Reading 0x00000002)`。日志显示只命中过一次站点 `0xB2323C`（`ecx=0`），随后崩溃。复盘出两个错误：

1. **站点 `0xBD7940` 不是真正的 call 指令**（反汇编边界检查为 False），覆盖它破坏了正常代码；
2. **naked stub 写错了保存槽偏移**：`pushad` 帧里保存的 EAX 在 `[esp+32]`，写成了 `[esp+28]`（那是 ECX）。结果 `popad` 之后 `jmp eax` 跳到了原来的 EAX 值（垃圾指针），并把 ECX 改成了目标地址。

修复：移除 `0xBD7940`，偏移改为 `[esp+32]`；9 个站点全部通过 call 边界检查。修复版已重新装入（`e3946353…`）。


