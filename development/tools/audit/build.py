from loc import *
import sqlite3,math,collections
from paths import OUTPUT, DATABASE
OUTPUT.mkdir(parents=True,exist_ok=True)
sql=sqlite3.connect(DATABASE)
l=loc()
def js(v):return json.dumps(v,ensure_ascii=False,separators=(',',':'))
def add(table,rows,key=None):
 rows=list(rows)
 if not rows:return
 cols=list(dict.fromkeys(k for row in rows for k in row))
 def typ(k):
  types={type(row[k]) for row in rows if row.get(k) is not None}
  return 'INTEGER' if types and types<={int,bool} else 'REAL' if types and types<={int,float,bool} else 'TEXT'
 sql.execute('drop table if exists '+table);sql.execute('create table '+table+' ('+','.join('"'+k+'" '+typ(k)+(' PRIMARY KEY' if k==key else '') for k in cols)+')')
 sql.executemany('insert into '+table+' values ('+','.join('?' for _ in cols)+')',([js(row[k]) if isinstance(row.get(k),(dict,list)) else row.get(k) for k in cols] for row in rows))
def ref(r,k):return (r.get(k) or {}).get('ref')
def row(i):return db.read(i) if i is not None else {}
def val(x,n):return round(x/n,6) if x is not None else None
def rnd(x,n=4):return round(x,n) if x is not None else None
def name(t):return l.get(t)
facs={3:'LOG',6:'INF',7:'PLN',8:'VHC',9:'TNK',10:'REC',11:'HEL',12:'NAV',13:'SUP'}
units=[];ammo=[];mount=[];rawids=set(unitids);mat=[];modulemap=[]
def track(i):
 if i is not None:rawids.add(i)
 return i
for i in unitids:
 u=db.read(i); mods={}; ids={}
 for k,v in u.get('Modules',[]):
  j=v.get('ref');s=row(j) if j is not None and db.cls(j)=='TModuleSelector' else {}
  t=ref(s,'Default') if s else j; ids[k]=t
  modulemap.append(dict(unit_id=i,module=k,linked_id=j,default_id=t,default_class=db.cls(t) if t is not None else None))
  if k in ('Damage','MouvementHandler','Fuel','Scanner','ScannerConfiguration','WeaponManager','Visibility','Supply','Transporter','Transportable','GroupeCombat'):
   track(j);track(t);mods[k]=row(t)
 m=mods.get('MouvementHandler',{});h=mods.get('Damage',{});f=mods.get('Fuel',{});s=mods.get('ScannerConfiguration',{});w=mods.get('WeaponManager',{}); vis=mods.get('Visibility',{})
 cat=m.get('UnitMovingType',u.get('UnitMovingType'));speed=m.get('Maxspeed',m.get('MaxSpeed'));bonus=m.get('SpeedBonusOnRoad')
 km=val(speed,78 if cat==1 else 52) if cat in (1,2,3,4,5,6,7,8) else None
 d=dict(unit_id=i,name_en=name(u.get('NameInMenuToken')),debug=u.get('ClassNameForDebug'),alias=u.get('AliasName'),country=u.get('MotherCountry'),category=facs.get(u.get('Factory')),factory_raw=u.get('Factory'),year=u.get('ProductionYear'),show_any=int(any(u['ShowInMenu'])) if 'ShowInMenu' in u else None,price_first=(u.get('ProductionPrice') or [None])[0],move_type=cat,speed_raw=speed,combat_speed_raw=u.get('VitesseCombat'),base_kmh_est=km,road_bonus=bonus,road_kmh_est=rnd(km*(1+bonus)) if km is not None and bonus is not None else None,ship_kt_est=rnd(speed/(520*1.852)) if cat==9 and speed is not None else None,hp=h.get('MaxDamages'),hud_hp_field=h.get('MaxHPForHUD'),boat_target=h.get('IsTargetableAsBoat'),optics=s.get('OpticalStrength'),air_optics=s.get('OpticalStrengthAltitude'),special_optics=s.get('SpecializedOpticalStrengths'),stealth=vis.get('UnitStealthBonus'),fuel=f.get('FuelCapacity'),fuel_move_raw=f.get('FuelMoveDuration'),ecm_raw=u.get('HitRollECMModifier'),prototype=u.get('IsPrototype'),availability=u.get('MaxDeployableAmount'))
 common=row(track(ref(h,'CommonDamageDescriptor')));arm=row(track(ref(common,'BlindageProperties')))
 for side in ('Front','Sides','Rear','Top'):
  x=row(track(ref(arm,'ArmorDescriptor'+side))).get('BaseBlindage'); d['armor_'+side.lower()+'_raw']=x;d['armor_'+side.lower()+'_game']=max(0,x-4) if x is not None and 1<=x<=34 else None
 units.append(d)
 for tn,t in enumerate(w.get('TurretDescriptorList',[])):
  ti=track(t.get('ref'))
  for mn,mr in enumerate(row(ti).get('MountedWeaponDescriptorList',[])):
   mi=track(mr.get('ref'));mr=row(mi);aid=ref(mr,'Ammunition')
   if aid is None:continue
   mount.append(dict(unit_id=i,turret_index=tn,mount_index=mn,manager_id=ids.get('WeaponManager'),turret_id=ti,mount_id=mi,ammo_id=aid,stock_index_raw=mr.get('SalvoStockIndex'),ui_stock_index_raw=mr.get('SalvoStockIndex_ForInterface'),fire_on_move=mr.get('TirEnMouvement')))
for i in range(len(db.o)):
 c=db.cls(i)
 if c in ('TGameplayArmeArmureContainer','TFloatArmeArmureContainer'):
  track(i)
  for k,values in db.read(i)['Values']:
   for col,v in enumerate(values):mat.append(dict(container=i,container_class=c,row_code=k,column_index=col,value=v))
 if c!='TAmmunition':continue
 a=row(track(i));hid=track(ref(a,'HitRollRule'));h=row(hid);code=a.get('Arme');family={0:'small arms',1:'HMG',3:'HE'}.get(code)
 if code is not None and 5<=code<=64:family='KE' if code<=34 else 'HEAT'
 if ref(a,'SmokeDescriptor'):special='smoke'
 else:special=None
 n=a.get('NbTirParSalves');dt=a.get('TempsEntreDeuxTirs');delay=a.get('TempsEntreDeuxSalves');disp=a.get('AffichageMunitionParSalve')
 period=(n-1)*dt+delay if None not in (n,dt,delay) else None
 d=dict(ammo_id=i,name_en=name(a.get('Name')),weapon_type_en=name(a.get('TypeArme')),caliber_en=name(a.get('Caliber')),arme_raw=code,family=family,classification_note='Arme omitted' if code is None else ('unclassified code' if family is None else None),ap_rung=code-4 if code is not None and 5<=code<=34 else code-34 if code is not None and 35<=code<=64 else None,physical=a.get('PhysicalDamages'),suppression=a.get('SuppressDamages'),fire_module=ref(a,'FireDescriptor'),smoke_module=ref(a,'SmokeDescriptor'),submunition=a.get('IsSubAmmunition'),hit_rule=hid,accuracy_pct=rnd(100*h['HitProbability']) if 'HitProbability' in h else None,moving_accuracy_pct=rnd(100*h['HitProbabilityWhileMoving']) if 'HitProbabilityWhileMoving' in h else None,aim_s=a.get('TempsDeVisee'),shots_per_salvo=n,simultaneous=a.get('NbrProjectilesSimultanes'),display_rounds=disp,shot_interval_s=dt,salvo_interval_s=delay,period_s=rnd(period),display_count_per_min_est=math.trunc(60*disp/period) if disp is not None and period and period>0 else None,game_events_per_min_est=rnd(60*n/period) if n and period and period>0 else None,indirect=a.get('TirIndirect'),show_menu_raw=a.get('AffichageMenu'),supply_cost=a.get('SupplyCost'))
 for target,suf in [('ground',''),('helo','TBA'),('air','HA'),('ship','Bateaux'),('projectile','Projectile')]:
  for mm,prefix in [('max','PorteeMaximale'),('min','PorteeMinimale')]:
   x=a.get(prefix+suf);d[target+'_'+mm+'_raw']=x;d[target+'_'+mm+'_m']=val(x,520/7)
 ammo.append(d)
for c in ['TModernWarfareUnitDescriptorResource','TModernWarfareHitRollRule','TArmorDescriptor','TBlindageProperties','TModernWarfareVisibilityRollRuleDescriptor','TModernWarfareVisibilityRollRule','TModernWarfareSupplyDescriptor']:
 rawids.update(i for i in range(len(db.o)) if db.cls(i)==c)
# Preserve reachable selectors and helper condition records for inspected modules; preserve HUD lookup expression trees.
def refs(v):
 if isinstance(v,dict) and 'ref' in v:yield v['ref']
 elif isinstance(v,list):
  for x in v:yield from refs(x)
def descend(i,seen):
 if i in seen:return
 seen.add(i);r=row(i);track(i)
 for x in r.values():
  for j in refs(x):descend(j,seen)
for i in (113884,113887,113888):descend(i,set())
for i in list(rawids):
 if db.cls(i)=='TModuleSelector':
  for x in row(i).get('Selection',[]):
   j=x.get('ref');track(j)
   if j is not None:
    for k in ['Condition','Module','Default']:track(ref(row(j),k))
raw=[]
for i in sorted(rawids):
 try:r=row(i)
 except (ValueError,IndexError,struct.error,AssertionError) as e:raise RuntimeError((i,db.cls(i))) from e
 raw.append(dict(object_id=i,class_name=db.cls(i),properties=js(r)))
add('units',units,'unit_id');add('ammo',ammo,'ammo_id');add('mounts',mount);add('modules',modulemap);add('damage_matrix',mat);add('raw_objects',raw,'object_id')
add('meta',[{'key':k,'value':str(v)} for k,v in {'build_id':'15652829','ndf_directory':'131544','relative_path':source.relative_to(base_dir),'ndf_container_sha256':hashlib.sha256(archive).hexdigest(),'total_everything_objects':len(db.o),'inspection_date':'2026-12-05','language_strings':'US localisation / ZZ_Win.dat irrespective of in-game client language'}.items()],'key')
sql.executescript('DROP VIEW IF EXISTS loadout; CREATE VIEW loadout AS SELECT u.name_en AS unit_name,u.country,u.category,m.*,a.name_en AS weapon_name,a.family,a.ground_max_m,a.helo_max_m,a.air_max_m,a.ship_max_m,a.accuracy_pct,a.moving_accuracy_pct,a.display_count_per_min_est FROM mounts m JOIN units u USING(unit_id) JOIN ammo a USING(ammo_id); CREATE INDEX IF NOT EXISTS mount_unit ON mounts(unit_id); CREATE INDEX IF NOT EXISTS mount_ammo ON mounts(ammo_id); CREATE INDEX IF NOT EXISTS module_unit ON modules(unit_id);')
sql.commit()
for q in ['select count(*) from raw_objects','select count(*) from mounts','select count(*) from ammo','select count(*) from damage_matrix','select count(*) from modules','select count(distinct unit_id) from mounts','select count(distinct ammo_id) from mounts','select count(*) from units where factory_raw is not null','select count(*) from units where factory_raw is not null and name_en is null','select category,move_type,round(road_kmh_est),count(*) from units where factory_raw is not null and road_kmh_est is not null group by move_type,round(road_kmh_est) order by count(*) desc limit 12','select * from loadout where unit_id=20275','select name_en,road_kmh_est,base_kmh_est,armor_front_game,optics,stealth from units where unit_id in (18671,18876,18950,19331,20527,20648)','select weapon_name,ground_max_m,accuracy_pct,display_count_per_min_est from loadout where unit_id=19331','select count(*) from ammo where ground_max_m>0','select count(*) from ammo where ground_max_m>0 and abs(ground_max_m/175-round(ground_max_m/175))<.00001','select count(*) from units where factory_raw is not null and move_type=9','select count(*) from units where factory_raw is not null and hp!=hud_hp_field','select count(distinct country) from units where factory_raw is not null']:
 print(q,sql.execute(q).fetchall())
