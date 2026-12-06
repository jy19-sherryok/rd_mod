from pathlib import Path
import sqlite3,json
from reader import DB,unpack,db
from paths import DATABASE as p
c=sqlite3.connect(p)
c.executescript('DROP TABLE IF EXISTS sources; CREATE TABLE sources (id TEXT PRIMARY KEY,title TEXT,url TEXT); DROP TABLE IF EXISTS comparisons; CREATE TABLE comparisons (unit_id INTEGER,ammo_id INTEGER,metric TEXT,game_value REAL,real_value REAL,unit TEXT,game_over_real REAL,source_id TEXT,comparability TEXT); DROP TABLE IF EXISTS observations; CREATE TABLE observations(unit_id INTEGER,field TEXT,value TEXT,evidence TEXT); DROP TABLE IF EXISTS constants; CREATE TABLE constants(source TEXT,object_id INTEGER,field TEXT,value REAL);')
sources=[
('G1','Eugen Systems · 游戏手册，单位卡与战斗状态','https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/251060/manuals/WARGAME_RED-DRAGON_manuel_INT-digital.pdf'),
('G2','WGRD Mod Toolkit · 内部量和显示单位','https://blacktearemos.github.io/WGRD-Mod-Toolkit/parameters/values-and-ownership/'),
('G3','WGRD Mod Toolkit · 武器、命中、齐射周期','https://blacktearemos.github.io/WGRD-Mod-Toolkit/parameters/weapons/'),
('G4','Pyro · Game Scales，含推导及旧版实测的局限','https://eightgold.com/RedDragon/GameScales.pdf'),
('G5','TK3600 · 伤害家族和 AP 档位速查','https://github.com/TK3600/Wargame-Red-Dragon-modding-wiki/wiki/TK3600%27s-cheat-sheets'),
('G6','ResidentMario · 内部字段手册','https://github.com/ResidentMario/wargame/blob/master/Wargame_Internal_Values_Manual.tex'),
('G7','社区军械库记录 · Pegasus 航速','https://wargame.fandom.com/wiki/Pegasus'),
('R1','加拿大战争博物馆 · Leopard C2 最高速度','https://www.museedelaguerre.ca/numerique/leopard-c2'),
('R2','美国陆军 WEG 2011，第 266 页 · AMX-13/90','https://cgsc.contentdm.oclc.org/digital/api/collection/p4013coll11/id/2089/download#page=266'),
('R3','Forecast International · AMX 13，90 mm 车型容量及路速','https://www.forecastinternational.com/archive/disp_old_pdf.cfm?ARC_ID=1107#page=2'),
('R4','美国海军舰史 DANFS · USS Oliver Hazard Perry (FFG-7)','https://www.history.navy.mil/research/histories/ship-histories/danfs/o/oliver-hazard-perry-ffg-7.html'),
('R5','美国海军舰史 DANFS · Aquila II，Pegasus 级姊妹舰','https://www.history.navy.mil/research/histories/ship-histories/danfs/a/aquila-ii.html'),
('R6','Vietnam Helicopters Museum · UH-1H 展机参数','https://www.vietnamhelicopters.org/uh-1h-huey/'),
('R7','澳大利亚国防部 · RAAF Base Amberley Heritage，第 55 页','https://www.defence.gov.au/sites/default/files/2022-11/RAAFAmberleyHeritageBook-190320.pdf#page=55'),
('R8','美国空军 · AIM-7 系列服役沿革','https://www.af.mil/About-Us/Fact-Sheets/Display/Article/104575/aim-7-sparrow/'),
('R9','Aeropedia · McDonnell F-4E，净构型最高速度','https://aeropedia.com.au/content/mcdonnell-f-4-phantom-ii/'),
('R10','美国陆军 ODIN · 初型 M109 / M126 最大射程','https://odin.t2com.army.mil/WEG/Asset/31359bd2b90c886158ed13a8906ccee7'),
('R11','美国海军陆战队 · M2HB 最大有效射程及循环射速，第 116 页','https://www.1stmlg.marines.mil/Portals/123/fleetmarineforce%28fmf%29studyguide_1.pdf#page=116'),
('R12','The Tank Museum · Chieftain Mk 11C','https://tankmuseum.org/tank-nuts/tank-collection/chieftain?country=all'),
('R13','美国陆军 WEG 2001 · AMX-13/90 炮塔局部装甲','https://man.fas.org/dod-101/sys/land/row/weg2001.pdf#page=124')]
c.executemany('insert into sources values(?,?,?)',sources)
rows=[
(18876,None,'公路速度/最高速度',110,65,'km/h','R1','车型一致；馆方列最高速度'),
(18671,None,'公路速度/最大公路速度',110,60,'km/h','R2','车型与口径一致'),
(18671,None,'公路速度/铺装路最高速度',110,63,'km/h','R3','同车型第二来源；不同来源区间保留'),
(18671,None,'油箱',480,480,'L','R3','同车型；补给点成本另计'),
(18950,None,'公路速度/最高速度',110,48,'km/h','R12','游戏 Mk.11；馆藏 Mk.11C，相邻构型'),
(20527,None,'基础速度/最大巡航速度',220,120*1.852,'km/h','R6','型号一致，采用最大巡航口径'),
(20527,None,'燃油容量/内油',800,209*3.785411784,'L','R6','美制加仑换算；展机数据'),
(20648,None,'基础速度/净构型极速',900,2304,'km/h','R9','载荷和飞行条件不同；仅作参照'),
(20275,None,'面板航速/同名首舰舰史速度',24,28,'kt','R4','用户截图与 DANFS 同名舰；未计时'),
(20279,None,'社区面板航速/姊妹舰舰史速度',38,51,'kt','R5','游戏数引 G7；现实为 Aquila II，异舰'),
(19331,84974,'M126 对地上限/初型 M109 最大射程',14000,14600,'m','R10','同型号；游戏弹药定义未细分至现实弹种'),
(19390,81464,'M2 对地上限/M2HB 最大有效射程',1050,1830,'m','R11','游戏只写 M2 Browning；同系列参照，安装条件未配对'),
(19390,81464,'M2 公式折算显示射速/循环射速下界',652,450,'次或发/min','R11','计数定义不同，不计算比例'),
(19390,81464,'M2 公式折算显示射速/循环射速上界',652,550,'次或发/min','R11','计数定义不同，不计算比例')]
c.executemany('insert into comparisons values(?,?,?,?,?,?,?,?,?)',[(i,a,m,g,r,u,None if '不计算' in desc else g/r,s,desc) for i,a,m,g,r,u,s,desc in rows])
obs={'price':'165','strength':'175','armor_front_side_rear_top':'4/2/4/0','ECM':'30%','optics_sea':'Very good','stealth':'Bad','speed':'24 kt','CIWS':'Medium','sailing':'DEEP SEA','year':'1980','OTO Melara':'480 rounds; ground/helo/plane 3150/2100/1400 m; accuracy and stabilizer 25%; HE 3; suppression 44; 45 r/m','RGM-84 Harpoon':'16 missiles; GROUND label 8750 m; accuracy and stabilizer 40%; AP 80; HE 4; suppression N/A; reload 10 s','SM1 MR block V':'16 missiles; helo/plane 3500/3850 m; accuracy and stabilizer 50%; HE 7; suppression 280; reload 6 s','weapon columns':'3 visible; Phalanx not shown as a column'}
c.executemany('insert into observations values(?,?,?,?)',[(20275,k,v,'用户提供的本机军械库截图，2026-12-05') for k,v in obs.items()])
for dbname,d,ids in [('everything.ndfbin',db,[113877,114051]),('gdconstanteoriginal.ndfbin',DB(unpack('gdconstanteoriginal.ndfbin')),None)]:
 for i in ids if ids is not None else range(len(d.o)):
  try:r=d.read(i)
  except Exception:continue
  for k,v in r.items():
   if 'FakeFactor' in k or 'DistanceFeedbackTactique' in k or (i==114051 and k=='Value'):c.execute('insert into constants values(?,?,?,?)',(dbname,i,k,v))
c.commit();print(c.execute('select * from constants').fetchall())
