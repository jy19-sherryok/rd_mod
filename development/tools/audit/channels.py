from reader import *
import sqlite3
from pathlib import Path
from paths import DATABASE as p
c=sqlite3.connect(p)
c.executescript("""DROP TABLE IF EXISTS sensors; CREATE TABLE sensors(unit_id INTEGER,scanner_id INTEGER,source_field TEXT,target_key INTEGER,target_group TEXT,measure TEXT,raw_value REAL,nominal_m REAL); DROP TABLE IF EXISTS notes; CREATE TABLE notes(topic TEXT, evidence TEXT, finding TEXT, unresolved TEXT);
DROP TABLE IF EXISTS strengths; CREATE TABLE strengths(unit_id INTEGER,damage_module INTEGER,common_module INTEGER,stun_threshold REAL,suppression_capacity REAL);""")
for u,j in c.execute("select unit_id,default_id from modules where module='ScannerConfiguration' and default_id is not null").fetchall():
 r=db.read(j)
 for k,dom,unit in [('OpticalStrength','ground','strength'),('OpticalStrengthAltitude','air/altitude','strength'),('OpticalStrengthAntiradar','anti-radar','special_raw'),('PorteeVision','general/ground','distance'),('DetectionTBA','low altitude','distance'),('PorteeVisionTBA','low altitude vision','distance'),('SpecializedOpticalStrengths',None,'strength'),('SpecializedDetections',None,'distance')]:
  if k not in r:continue
  for key,v in r[k] if dom is None else [(None,r[k])]:
   g=dom or {1:'ground',4:'aircraft',6:'ship'}.get(key,'key_unresolved')
   c.execute('insert into sensors values(?,?,?,?,?,?,?,?)',(u,j,k,key,g,unit,v,v*7/520 if unit=='distance' else None))
for u,j in c.execute("select unit_id,default_id from modules where module='Damage' and default_id is not null").fetchall():
 r=db.read(j);n=r.get('CommonDamageDescriptor',{}).get('ref');s=db.read(n) if n is not None else {};c.execute('insert into strengths values(?,?,?,?,?)',(u,j,n,s.get('StunDamagesToGetStunned'),s.get('MaxSuppressionDamages')))
notes=[
('舰艇极近拦截','用户实战观察，未复现','近防炮在极近处拦截反舰弹后，本舰可能大幅扣血，不伴随可见的额外负面状态。用户认为 HE 的海陆差异明显，AP/HEAT 差异较小。','无逐事件命中或扣血记录；伤害归属、海陆 HE 比例及是否发生多次结算未定。'),
('海陆空侦察','本机字段、用户观察、佩里面板','普通、对海、对空强度和按目标的距离条目分列。佩里普通 120，对空 160，对海 170，面板对海 Very good。','同一目标在多通道匹配时的优先级、回退、叠加、识别概率和实测发现距离均未验证。'),
('舰艇耐久','本机字段、佩里面板','佩里 Strength=175，MaxHPForHUD=11。全部32条 move_type=9 且有 Factory 的记录两字段均不同。','MaxHPForHUD 对战场血条绘制的具体作用未核。'),
('舰艇隐藏武器','本机字段、佩里面板','Phalanx 属实际挂载，ui_stock_index_raw=-1；武器面板只有三栏，独立 CIWS 等级为 Medium。','界面不显示该挂载，仍保留其独立字段；等级算法未验证。'),
('舰速单位','佩里面板与社区飞马卡片','24 kt、38 kt 与 round(raw/520/1.852) 一致。','两点不足以唯一识别系数与取整，航行速度未计时。'),
('移动时间','本机 UI 系数、旧版社区秒表','单位面板速度和地图光标里程/秒表使用不同口径。','本版本未计时，不用旧版经验值换算射速、装填或探测时钟。')]
c.executemany('insert into notes values(?,?,?,?)',notes)
loc='https://github.com/ResidentMario/wargame-data'
c.execute('insert or replace into sources values(?,?,?)',('G8','历史数据导出项目的字段解释与已知局限',loc))
extra={'TGroupeCombatModuleDescriptor','TModernWarfareVisibilityRollRule','TModernWarfareVisibilityRollRuleDescriptor','TPhysicalDamagesEffects','TSuppressDamagesEffects','TModuleModernWarfareSupplyDescriptor','TModernWarfareSupplyDescriptor','TModernWarfareHitRollRule','TArmorDescriptor','TGameplayArmeArmureContainer','TFloatArmeArmureContainer','TFuelModuleDescriptor','TScannerConfigurationDescriptor','TVisibilityModuleDescriptor','TModernWarfareDamageModuleDescriptor','TModernWarfareCommonDamageDescriptor'}
for i in range(len(db.o)):
 if db.cls(i) in extra:
  c.execute('insert or ignore into raw_objects values(?,?,?)',(i,db.cls(i),json.dumps(db.read(i),ensure_ascii=False,separators=(',',':'))))
c.execute('create index if not exists sensor_unit on sensors(unit_id)');c.commit()
print(c.execute('select count(*) from sensors').fetchone(),c.execute('select count(*) from raw_objects').fetchone())
