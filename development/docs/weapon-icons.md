# 武器栏剪影

武器栏读取 TAmmunition.InterfaceWeaponTexture。单位照片使用另一套 TextureForInterface。要同时检查近远距离、同炮 AP 和 HE、LINK、顶攻、齐射和特殊弹药的引用。直接覆盖旧图会影响仍在使用它的原版单位。

## 制作和校验

1. 在 `development/tools/runtime/weapon_targets/weapon_art.py` 里画白色侧影和黑色负形，枪口或弹头向右。使用 132 × 50 的原版坐标和六倍采样，细线缩小后尽量保留一个像素。导弹可以用弹头折线、翼面和分段位置定义。肩射武器优先显示士兵携行的发射具。没有明确武器型号的功能位采用图形标识。
2. `weapon_icons.py` 在常规配方结束后从本次构建的 dev 字典取稳定名称，按型号选择图像。同名 30 毫米机炮依照载具细分。原版对象、预警机与电子战的原版备份弹药、不可见的烟雾和撤离库存计数器不改。新增型号需要定义剪影，不能静默继承供体图。重建旧弹药库时复核 FIRST_MOD 和早期弹药库边界。
3. 追加独立的 TUIResourceTexture 到数据库末尾。资源名中的 ZT3AZZZ 适配 EDAT 索引最后一个压缩前缀，和实际武器型号无关。将新 TGV 追加到 commoninterface.ppk 的 InterfaceWeaponsTexture 目录。沿用原版 A8R8G8B8_LIN、全不透明灰阶、ZIPO 同步刷新和四字节补齐。游戏用黑色作为空白区域。
4. 运行 weapon_targets 的 build.cmd。verify_data.py 比较注入前后的完整对象集合，逐个核对弹药只修改贴图引用，检查 TGV 像素与图形定义一致、无空白或完全重复的图标。打包时验证原有条目逐字节不变。中国兵牌中直接使用的两种原版炸弹 250-1 和 Mk 82 Snakeye 保留各自原图。相同武器的不同玩法共享剪影，LINK 等标签仍由原界面绘制。
5. 查看本地 `development/build/weapon-icons/` 下的 weapons.png、missiles.png 和 bindings.csv。弹药记录包含离线备用记录和未在菜单显示的模式，不能按行数统计武器种类。战役覆盖包包含独立的 everything.ndfbin，主包通过验证后还要更新 compaign/tools/business.py 的输入校验并重新构建、测试和安装覆盖包。

## 外形依据与取舍

参考项目单兵道具、机载挂载、已注入的车辆与公开图片。图标均由代码独立绘制，图片、模型和解包的原版贴图不提交。部分公开资料只显示展示弹或模型，翼面及附件按小尺寸识别需要简化，不作为实物尺寸或子型号鉴定。7、18、19 孔火箭巢按已装载的发射器区分。

- 步兵参考 [QBZ-95](https://commons.wikimedia.org/wiki/File:QBZ95_automatic_rifle.jpg)、[191 枪族](https://commons.wikimedia.org/wiki/Category:QBZ-191)、[QCQ-171](https://weaponsystems.net/system/1703-QCQ-171)、[QLZ-04](https://weaponsystems.net/system/1020-QLZ04)、[QLZ-87](https://modernfirearms.net/en/grenade-launchers/china-grenade-launchers/qlz-87-w87-eng/) 和 [QLU-11](https://k.sina.com.cn/article_5939161420_16200694c00100lxfj.html)。
- 导弹参考 [AKD-20 航展挂载](https://commons.wikimedia.org/wiki/File:CJ-20_cruise_missiles.jpg)、[红箭-10 发射照片](https://eng.mod.gov.cn/news/2018-07/23/content_4820124_3.htm)、[霹雳-17 展示模型](https://www.scmp.com/news/china/military/article/3341883/has-chinas-pl-17-missile-likely-pacific-game-changer-finally-been-seen-close)、[天燕-90 展示照片](https://mil.news.sina.com.cn/2007-09-19/1342464735.html) 及项目 flight_defs.py 和 flight_stores.py 的挂载外形。

## 首次安装记录

- 主包读取到 68 个不同剪影，339 条弹药引用，其中 262 条有直接挂载记录。旧 AGM114A/C 引用中的 32 条分别换作 AKD-10、CM-502KG、HJ-10、HJ-12 或 FPV。对照上一版主包，添加图标前的 everything.ndfbin 逐字节相同。战役包保留先前的视频，11 个文件中仅 NDF_Win.dat 的 everything.ndfbin 发生改变。
- 游戏内军械库抽查 625E TEST 的机炮和导弹、FPV ZU 的 QBZ-192 和无人机、GJ-11 ATGM 的 CM-502KG 均正常显示。未逐个兵牌进行实战检查。飞手班的步枪口径及无人机弹药说明仍继承原有文本，本次仅替换图标。
