from pathlib import Path
import sqlite3,zipfile,csv,io,json,hashlib
from paths import BASELINE, OUTPUT as folder, DATABASE as dbfile
con=sqlite3.connect(dbfile.as_uri()+'?mode=ro',uri=True)
def scalar(query):return con.execute(query).fetchone()[0]
assert scalar('PRAGMA integrity_check')=='ok'
assert scalar('select count(*) from loadout')==scalar('select count(*) from mounts')==4986
assert scalar('select count(*) from mounts m left join units u using(unit_id) left join ammo a using(ammo_id) where u.unit_id is null or a.ammo_id is null')==0
assert scalar("select count(*) from raw_objects where not json_valid(properties)")==0
assert scalar('select count(*) from sensors')==15642
assert scalar("select count(*) from units where category is not null")==2227
assert con.execute("select hp,hud_hp_field,armor_front_game,armor_sides_game,armor_rear_game,armor_top_game from units where unit_id=20275").fetchone()==(175,11,4,2,4,0)
assert con.execute("select ship_max_m,ground_max_m,accuracy_pct from ammo where ammo_id=89612").fetchone()==(8750,None,40)
assert scalar("select count(*) from mounts where unit_id=20275")==4
assert scalar("select count(*) from sensors where unit_id=20275 and target_key=6 and measure='strength' and raw_value=170")==1
assert scalar("select count(*) from comparisons")==14
assert scalar("select count(*) from comparisons a left join sources b on a.source_id=b.id where b.id is null")==0
assert scalar("select count(*) from comparisons a left join units b using(unit_id) where b.unit_id is null")==0
assert scalar("select count(*) from damage_matrix")==2170
docs=BASELINE/'RedDragon_Baseline.md'
queries={'Units':'select * from units where category is not null order by country,category,name_en','Ammunition':'select * from ammo order by ammo_id','Loadouts':'select * from loadout order by unit_id,turret_index,mount_index','Sensors':'select * from sensors order by unit_id,source_field,target_key','Comparisons':'select u.name_en,a.*,s.title,s.url from comparisons a join units u using(unit_id) join sources s on s.id=a.source_id order by a.unit_id,a.metric'}
archive=folder/'RedDragon_131544_Workfiles.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in (docs,dbfile):z.write(p,p.name)
 for name,q in queries.items():
  cur=con.execute(q);s=io.StringIO(newline='');w=csv.writer(s);w.writerow([h[0] for h in cur.description]);w.writerows(cur);z.writestr(name+'.csv',s.getvalue().encode('utf-8-sig'))
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 assert z.read(docs.name)==docs.read_bytes()
 assert hashlib.sha256(z.read(dbfile.name)).digest()==hashlib.sha256(dbfile.read_bytes()).digest()
 print(z.namelist(),archive.stat().st_size)
