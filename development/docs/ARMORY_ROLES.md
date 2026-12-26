# 军械库小类和识别兵牌

在武器、登陆和组卡规则生成后，[role_badges.py](../tools/runtime/weapon_targets/role_badges.py) 对当前版本的 593 张登记牌和 4 张仅展示的 FPV 做最后一轮检查。搭乘菜单、实际舰体和放飞的无人机有时使用不同的连队描述符，需要分别检查。对非菜单实体只绑定对应外观。

## 小类和筛选

- 每张兵牌只写一个 `TypeUnit.Filters[1]`。沿用原版已经存在的 Role token。新增英文小类写入 12 种语言各自的 `interface_ingame.dic`，并与类型提示一起写入 `unites.dic`。只写后者会使军械库 Role 菜单出现空白选项。
- 以 `IsPrototype` 决定是否在 `Filters[4]` 中保留唯一的 Prototype token。缺省按否处理。不动年代、专精、价格、国籍、解锁链和原型资格本身。
- TNK 全部按 Advanced 处理，仅 ZTZ-100 和 ABRAMSX 使用 Next Generation。M1A1HC 和 ZTZ-100 待登陆牌分别跟随上述两类。两档是玩家指定的游戏分类，不按价格判断。
- 以挂载区分普通飞机的制空、反坦克、对地、反舰和防空压制。专业电子战平台优先保留电子战分类。LINK 不改变主用途。岸基反舰使用原版 Artillery: Anti-Ship，战术弹道导弹与火箭弹按购买配置区分。
- 类型说明同步到默认和备选 TypeUnit 以及连队 Label。保留 TypeUnitValue、Factory、运输类别、未识别图标和所有原生作战控制器。显示分类和底层枚举可以不同。

## 两种图标

[role_art.py](../tools/runtime/weapon_targets/role_art.py) 用矢量坐标生成 42 × 26 的预乘白色蒙版。RTS 的四旋翼、固定翼无人机和飞手眼镜参考用户提供的三张图。其余图形按游戏的小尺寸重绘。封装为 A8R8G8B8_LIN 单层 TGV，独立追加到现有 commoninterface.ppk。游戏按识别状态和阵营着色。

北约样式依据 [APP-06 E v1](https://coi.nato.int/EWCOI/EW%20COI%20Shared%20Documents/WGs/NEWWG/EW%20Info%20Exchange%20Requirements%20Panel%20%28IERP%29/01_Governing%20Documents/Publications/APP-06%20NATO%20Symbology/APP-06%20EDE%20V1%20E.pdf) 的空中、地面与海面主符号，交叉核对 [milsymbol](https://github.com/spatialillusions/milsymbol) 的 APP6 选项。采用固定友方框形与游戏阵营色，按现有像素尺寸简化。预警机用 AEW，运输机用 C，干扰机用 J，驱逐舰用 DD，船坞登陆舰用 LPD，电子侦察舰用 AGI。FPV 使用垂直起降无人机符号，飞手用无人系统分队符号。两档坦克共用装甲符号。BM 和 CM 是发射车图形旁的游戏简写。未实现完整态势图中的阵营变框、隶属、状态和比例尺等标绘要素。原参考文件与比对工具只留本地。

## 回归

构建后用 `development/tools/runtime/weapon_targets/verify_data.py` 验证。保留 before-roles.ndfbin，逐字节重放分类步骤，检查替换范围、语言包、图标资源、默认小类数、Prototype 和坦克例外。兵牌差异表输出到构建目录的 roles.csv。安装后分别检查基础 Mod 和 unfinished_business 覆盖层的 GFX、语言和界面包。离线回读无法判断实际战场上的缩放和阵营着色。

- 安装回读覆盖 597 张兵牌，每张都只有一个 Role。311 张小类变化，143 张移除误标的 Prototype，12 张补上缺失标记，最终 19 张拥有原型资格。两个 Mod 层的兵牌数据一致。49 个新增图标逐个核对，其中 RTS 18 个，北约 31 个。
- 英文离线军械库实测看到 BURKE FLIGHT IIA、CM-11 YONG HU 和 ABRAMSX 的新侧影。TNK 中单选 Next Generation 显示 ABRAMSX 和 ZTZ-100，加入 Advanced 后共 20 张，再单选 Misc 中的 Prototype 只剩 ABRAMSX。待登陆牌另计。未进入战斗验证北约模式与远近缩放。
