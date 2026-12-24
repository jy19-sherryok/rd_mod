"""本地草案字段注册。这里没有ProductionPrice或任何编译/注入映射。"""
def field(key,label,group,unit='',kind='number',minimum=0,maximum=1000000,choices=None):
    return {'key':key,'label':label,'group':group,'unit':unit,'kind':kind,'min':minimum,'max':maximum,'choices':choices}

UNIT_FIELDS=[
 field('year','设计服役年','编成'),field('hp','生命','防护','HP',minimum=0.1),
 *[field('armor_'+s,label+'装甲','防护',maximum=25) for s,label in [('front','正面'),('sides','侧面'),('rear','后部'),('top','顶部')]],
 field('ecm','电子对抗','防护','%',maximum=100),field('stealth','隐蔽系数','侦察',maximum=3),
 field('size_class','体型','防护',kind='select',choices=['very_small','small','medium','large','very_large']),
 field('size_modifier','原版目标体型修正（含 FOB）','防护',minimum=-1,maximum=10),
 field('speed','基础速度','机动'),field('road_speed','公路速度','机动','km/h'),field('combat_speed','战斗速度','机动'),
 field('fuel','燃料容量','机动','L'),field('endurance_s','原生燃料移动时长','机动','s'),field('autonomy_km','设计兵牌航程','机动','km'),
 field('turn_time_s','掉头时间','机动','s'),field('acceleration_raw','加速度原始值','机动'),field('deceleration_raw','减速度原始值','机动'),
 field('agility','敏捷（草案）','机动',kind='select',choices=['N/A','Bad','Poor','Medium','Good','Very Good','Exceptional']),
 field('turn_radius_m','转弯半径','机动','m'),field('altitude_m','巡航高度','机动','m'),field('spawn_altitude_m','出生高度','机动','m'),
 field('optics','对地光学强度','侦察',maximum=900),field('air_optics','基础对空侦察强度','侦察',maximum=900),field('sea_optics','对海侦察强度','侦察',maximum=900),
 field('ground_vision_m','对地最大侦察距离','侦察','m'),
 field('air_vision_m','对空最大侦察距离','侦察','m'),
 field('sea_vision_m','对海最大侦察距离','侦察','m'),
 field('training','基础训练','编成',kind='select',choices=['reserve','regular','shock','elite']),field('packs','可用卡数','编成',maximum=99),
 field('deploy_time_s','部署时间','编成','s'),
 *[field('available_'+s,label+'每卡数量','编成',maximum=999) for s,label in [('rookie','新兵'),('trained','受训'),('hardened','熟练'),('veteran','老练'),('elite','精英')]],
 field('transport_capacity','运载人数','运输与补给',maximum=999),field('squad_size','班组人数','运输与补给',maximum=100),
 field('supply_capacity','补给容量','运输与补给'),field('hardpoint_capacity','挂点预算','挂载',maximum=100),
 field('command','指挥','编成',kind='boolean'),field('amphibious','两栖','机动',kind='boolean'),field('prototype','prototype','编成',kind='boolean'),
]
WEAPON_FIELDS=[
 field('ew_role','电子战适用通道','身份',kind='select',choices=['auto','none','aam','asm','defence','sead']),
 field('damage_type','伤害族','伤害',kind='select',choices=['KE','HEAT','HE','HMG','SMALL_ARMS']),
 field('arme_code','Arme原始编码','伤害',maximum=64),field('ap_rung','AP矩阵等级','伤害',maximum=30),field('physical','基础物理倍率/HE','伤害'),
 field('top_physical','攻顶私有弹药物理倍率','伤害'),field('suppression','压制','伤害'),
 field('caliber','口径','身份',kind='text'),field('guidance','制导方式','身份',kind='text'),
 field('attack_profile','攻击方式','身份',kind='select',choices=['direct','conditional_top','top','collision']),
 field('effect_kind','效果类型','范围',kind='select',choices=['direct','blast','smoke','incendiary','thermobaric','canister','airburst','cluster','sensor_fuzed','illumination','firefighter']),
 field('effect_radius_m','主要效果半径','范围','m'),field('effect_duration_s','主要效果持续','范围','s'),
 field('smoke_radius_m','单团烟幕遮蔽半径','范围','m'),field('smoke_duration_s','烟幕持续','范围','s'),
 field('fire_radius_m','单片火焰半径','范围','m'),field('fire_duration_s','火焰持续','范围','s'),
 field('fire_tick_s','燃烧伤害间隔','范围','s'),field('fire_damage_tick','单次燃烧基础伤害','范围'),field('fire_probability_pct','起火概率','范围','%',maximum=100),
 *[field(t+'_'+suffix+'_m',label+vlabel,'射程','m') for t,label in [('ground','地面'),('helo','直升机'),('air','固定翼'),('ship','舰船')] for suffix,vlabel in [('min','最小'),('max','最大')]],
 field('accuracy','静止命中','命中','%',maximum=100),field('moving_accuracy','移动命中','命中','%',maximum=100),
 field('aim_s','瞄准时间','循环','s'),field('shots_per_salvo','每轮射击事件','循环',minimum=1),field('display_rounds','每轮显示弹数','循环',minimum=1),
 field('simultaneous','同时弹体数','循环',minimum=1),field('shot_interval_s','短装填（轮内）','循环','s',minimum=0.001),field('salvo_interval_s','长装填（轮间）','循环','s',minimum=0.001),
 field('indirect','间接火力','身份',kind='boolean'),field('radar','雷达制导/受雷达机制影响','身份',kind='boolean'),field('fire_and_forget','射后不理','身份',kind='boolean'),
 field('radar_asm','雷达反舰弹资格（预警加成）','身份',kind='boolean'),
 field('initial_speed_raw','发射初速原始值','弹道',maximum=1000000000),field('max_speed_raw','导弹最高速度原始值','弹道',maximum=1000000000),field('acceleration_raw','导弹加速度原始值','弹道',maximum=1000000000),
 field('turn_time_s','导弹掉头时间','弹道','s'),field('friction','阻力','弹道'),
 field('blast_radius_m','物理爆炸半径','效果','m'),field('suppression_radius_m','压制半径','效果','m'),field('pinned_radius_m','Pinned半径','效果','m'),
 field('dispersion_min_m','最小射程散布','效果','m'),field('dispersion_max_m','最大射程散布','效果','m'),field('supply_cost','补给消耗（非购买分数）','补给'),
 field('datalink_enabled','双向数据链','新机制',kind='boolean'),
 field('datalink_mode','数据链载荷类型','数据链',kind='select',choices=['none','guided_bomb','missile','cruise_missile','shell','direct_fire']),
 field('datalink_ballistic','弹道积分（炸弹）','数据链',kind='boolean'),
 field('datalink_release_interval_s','逐枚释放间隔','数据链','s'),field('datalink_release_range_m','释放距离','数据链','m'),
 field('datalink_share_allies','盟军共享目标登记','数据链',kind='boolean'),field('datalink_keep_last_position','失见保留最后坐标','数据链',kind='boolean'),
 field('datalink_optics','弹药独立光学强度','新机制'),field('datalink_radius_m','弹药搜寻半径','新机制','m'),
 field('datalink_angle_deg','弹药搜寻角度','新机制','°',maximum=360),
 field('datalink_tank_limit','坦克登记上限','新机制'),field('datalink_vehicle_limit','车辆登记上限','新机制'),field('datalink_infantry_limit','步兵登记上限','新机制'),
 field('top_direct_range_m','攻顶近距直射阈值','新机制','m'),field('top_height_m','攻顶爬升高度','新机制','m'),
 field('top_climb_s','攻顶爬升时长','新机制','s'),field('top_dive_range_m','攻顶俯冲阈值','新机制','m'),field('top_terminal_multiplier','攻顶末段倍率','新机制'),
]
UNIT_BY_KEY={f['key']:f for f in UNIT_FIELDS}
WEAPON_BY_KEY={f['key']:f for f in WEAPON_FIELDS}

# Form keys are flat. Keep the original nested strike_variant on disk.
FPV_FIELDS=[
    field('speed_kmh','飞行速度','飞行','km/h',minimum=0.1),
    field('endurance_s','续航时间','飞行','s',minimum=0.1),
    field('launch_height_m','初始高度','飞行','m'),
    field('cruise_height_m','巡航高度','飞行','m'),
    field('launch_seconds','起飞耗时','飞行','s'),
    field('range_m','控制半径','飞行','m'),
    field('drone_hp','机体生命','防护','HP',minimum=0.1),
    *[UNIT_BY_KEY[k] for k in ('ecm','armor_front','armor_sides','armor_rear','armor_top')],
    *[UNIT_BY_KEY[k] for k in ('optics','ground_vision_m','air_optics','air_vision_m','sea_optics','sea_vision_m','stealth')],
    field('carried','携带数量','操控','架',minimum=1),
    field('airborne_per_operator','同时在空上限','操控','架',minimum=1),
    field('move_breaks_control','移动时暂停控制','操控',kind='boolean'),
    field('panic_breaks_control','恐慌时暂停控制','操控',kind='boolean'),
    field('fiber_bypass_implemented','启用光纤链路豁免','操控',kind='boolean'),
    field('strike_hp','打击型生命','打击型','HP',minimum=0.1),
    field('strike_speed_kmh','打击型速度','打击型','km/h',minimum=0.1),
    field('dive_start_m','俯冲起始距离','打击型','m'),
    field('accuracy_pct','命中率','打击型','%',maximum=100),
    field('he','高爆伤害','打击型'),field('heat_ap','破甲等级','打击型'),
]
FPV_COUNTS={'carried','airborne_per_operator','armor_front','armor_sides','armor_rear','armor_top'}
FPV_FIELDS=[dict(s,step=1) if s['key'] in FPV_COUNTS else s for s in FPV_FIELDS]
FPV_BY_KEY={f['key']:f for f in FPV_FIELDS}
