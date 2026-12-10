# 新增非步兵装备整理

配方：`development/mod/equipment_polish.json`。这是 engineer 之上的独立可回滚层，
不改现有单位、公司 GUID、组卡序列号或存档导出路径。范围为22种非步兵装备：
13种主要新增／改装装备，以及9种 SPECIAL 普通复制载具和工兵运输工具。
所有价格的5个上下文槽位统一，保留第一档原价的普通复制载具不改变实际售价。

## 名称、兵牌与售价

| 装备显示名 | 原实际售价 → 新售价 | 兵牌处理 |
|---|---:|---|
| DF-17 (TEST) | 300 → 300 | 保留照片，TEST；仍是基于原火箭炮的玩法试验 |
| M1 MODEL TEST | 80 → 80 | M1兵牌，TEST；原 ZTZ-85-IIA 的 M1换模试验，非正式 M1数据 |
| ZTZ-100 | 220 → 220 | 保留照片，PROTO；项目设定，不据名称编造现实性能 |
| YW-381 ILLUM | 40 → 55 | 原迫击炮兵牌，ILLUM |
| J-20 | 180 → 200 | 保留对应照片、统一本体／TypeUnit上下文／公司显示名 |
| ZTQ-15 | 55 → 85 | 独立照片，解除与原版 M8 的共享贴图 |
| ZTZ-99A | 170 → 180 | 独立照片 |
| KJ-2000 | 250 → 250 | 对应空警照片，AEW |
| SX250 EW | 5 → 80 | 原卡车兵牌，EW；身份仍为可独立选卡的SPECIAL车辆 |
| J-16D | 180 → 220 | 对应 J-16D 照片，EW |
| J-15D | 155 → 200 | J-15D 照片裁切，EW |
| IL-102 FIRE | 180 → 80 | 供体图片，FIRE；虚构消防改装试验 |
| IL-102 LINK | 180 → 220 | 供体图片，LINK；原 IL-102 DATALINK，机制试验机 |

以下复制品保持原名称、兵牌、实际售价及其他属性，仅统一价格槽：
BJ212 ZC 25、SX250 5、ZZC-55 15、WZ-551 15、Z-5 15、Z-9A 25、
工兵运输 ZSL-56 10、ZSD-63A 5、Mi-8T 25。

13个主单位都有独立的 `TUIResourceTexture` 和归档成员。照片不覆盖共享兵牌；
原版 M8 的立绘已恢复。用途角标放在图片左下角，避开游戏自己绘制的左上国旗
和右上价格。全部主单位的界面国旗独立指向中国。

J-16D、ZTQ-15、ZTZ-99A 和 ZTZ-100 解除供体升级前置引用：前两者原先分别
指向苏联 Su-27S、美国 M8链，在仅中国筛选时会被隐藏。前三者同时取消供体
原型标记及对应筛选词条。既有单位身份及可用量保留。

## 主要数值

这些值按红龙的战斗尺度取舍；分数、AP、装甲、命中率、隐蔽、留空时间等
都是游戏平衡值，不是现实采购价格、RHA毫米数、雷达RCS或实测概率。
装备本身可核实的口径、年代、道路速度及任务定位用于约束调整方向。

- ZTQ-15：2018，越野60／公路70 km/h，装甲8/4/2/2（原3/2/1/1）；
  105mm主炮20 AP、2450m、70%静止／60%行进命中、6秒间隔、38发。
  保持原450km自主行程与10HP，不赋予重型主战坦克的正面防护。
- ZTZ-99A：2011，65／80 km/h，主炮更名125mm ZPT-98；24 AP、2450m、
  70%／60%、7.5秒、42发。原装甲22/10/5/4、10HP及700km行程保留。
- J-20：显示名按用户选择保持 `J-20`，2017，200点，50% ECM，隐蔽系数2；
  对空探测强度150→300、对海60→80，留空75→180秒，燃料显示2500→10000L。
  燃料容量是游戏尺度的重型战斗机近似值，不将公开资料的公斤数冒充升数。
  保留1000km/h战斗速度和2枚PL-10＋4枚PL-15，不增加机炮／外部挂载。
  PL-10对机4200→5250m、对直升机2100→2800m；PL-15对机7700→8400m；
  两者基础命中60%→70%，5HE不变。删除未绑定武器却库存3的旧槽0，
  仅槽2、3参与主弹药耗尽判断，避免无效库存阻止正常自动撤离。
  两枚原有独立弹药GUID保留，PL-15所有23个原生增益／压制档位同步重算：
  完整预警机加成为10500m、90%，压制仍只缩减额外加成；PL-10不获得雷达射程增益。
- KJ-2000：2007，速度1000→750km/h，对空强度150→300、对海60→220；
  600秒留空、250点和所有光环规则保留。
- J-16D：2021，220点，保留50% ECM，180→210秒留空。
- J-15D：2024公开展示年代，200点，ECM30%→40%，180秒留空保留。
- YW-381、SX250 EW、两架IL-102试验改装：整理用途与售价，其余既定技能参数不变。

J-16D/J-15D仍复用苏-27供体的三维外形、涂装及剩余武器；图片修正不等同于
新建准确机体。消防／数据链改装和SX250电战能力亦为本项目机制载体。
本轮不把这些试验装备描述为现实列装型号。

## 参考依据

- [Type 15，Army Recognition](https://www.armyrecognition.com/archives/archives-land-defense/2021/chinese-army-deploys-type-15-light-tanks-fitted-with-new-era-armor)：105mm、38发、公路70km/h、2018年前后列装定位。
- [Type 15，CENJOWS](https://cenjows.in/wp-content/uploads/2022/04/Chinese-Light-Tank-%E2%80%93-ZTQ15-VT5-Dec-2019.pdf)：2018年12月宣布列装、自动装填、现代火控。
- [Type 99A，Army Recognition](https://www.armyrecognition.com/archives/archives-land-defense/defense-news-army-2025/analysis-discover-how-the-type-99a-tank-has-become-a-key-asset-of-chinas-modern-ground-forces)：125mm、公路75–80km/h。具体AP／装甲没有公开可直接转换的标定。
- [J-20武器，IISS](https://www.iiss.org/online-analysis//military-balance/2020/04/air-launched-missiles-china-plaaf-j-20-fighter)：PL-10／PL-15及主舱4枚PL-15。
- [中国航空力量，RUSI](https://static.rusi.org/20181101_next_generation_combat_aircraft_web.pdf)：J-20航程、内置武器、低可探测性和AESA定位。
- [中国战斗机年代，MP-IDSA](https://idsa.in/publisher/backgrounder/chinas-fighter-aircraft-development)：J-20 2017、J-16D 2021。
- [中国军力报告2024](https://media.defense.gov/2024/Dec/18/2003615520/-1/-1/0/MILITARY-AND-SECURITY-DEVELOPMENTS-INVOLVING-THE-PEOPLES-REPUBLIC-OF-CHINA-2024%20.PDF)：KJ-2000、J-16D、J-15D的预警／电战定位。
- [KJ-2000公开性能汇总](https://en.wikipedia.org/wiki/Shaanxi_KJ-2000)：公开最高速度约850km/h，游戏使用较低巡航速度；不照搬数小时真实续航。
- [DF-17，CSIS](https://missilethreat.csis.org/missile/df-17/)：2019公开展示。

## 构建、验证和回滚

先关闭游戏，逐条运行，构建／安装／启动相互分开：

```powershell
python development/tools/runtime/equipment_audit.py
python development/tools/runtime/equipment_polish/build_data.py
python development/tools/runtime/equipment_polish/verify_data.py
python development/tools/runtime/equipment_polish/test_deploy.py
cmd /c development\tools\runtime\air_command\build.cmd development\build\equipment-polish\NDF_Win.dat
python development/tools/runtime/equipment_polish/deploy.py install
```

`deploy.py restore` 恢复到精确engineer层；engineer部署器在本层启用时拒绝修改
下层。部署同步更新NDF、单位字典、兵牌归档、机场路由DLL与控制器profile，
保留现有机制DLL。事务检测外部变化并在写入失败时回滚。

离线回读检查22个装备、13张独立牌、原版M8恢复、无关对象隔离、固定单位和公司身份、
卡组序列号、2+4导弹库存及全部23档预警／电子压制插值。安装／恢复往返、
外部修改拒绝与部分写入失败回滚使用临时文件测试。

本机生成物、照片原件、归档及校验报告均保存在被Git忽略的
`development/build/equipment-polish/`。分发目录 `dist/` 不在本轮重打包。
实机观察和控制器最终版本往返结果记录于本轮开发日志，不能用离线断言替代。
