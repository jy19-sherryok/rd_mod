"""Permanent Blue deck IDs and private US/TW combat descriptors; no deployment."""
import json, math, re, hashlib
from pathlib import Path
from collections import Counter,defaultdict
from awacs.build_data import body
from airborne_ew.build_data import token
from fpv.build_data import ROOT,MEMBER,Edat
from weapon_targets.aps import APSEditor
from special_category.build import export_units
from weapon_targets.type100 import resource
from weapon_targets import strait_stores

DRAFT=ROOT/'modern data/data/brainstorm_2030.json'
PAWNS={'US197','US198','US199','US200'}
BRANCH={'TNK':9,'LOG':3,'AA':13,'SUP':13,'INF':6,'AIR':7,'VHC':8,'HEL':11,'NAV':12,'REC':10,'AIRBORNE':15}
UNIFORMS={
 'UMAR':'US117 US118 US132 US134 US136 US137 US139 US187',
 'UARM':'US111 US112 US130 US131 US133 US135 US138 US141',
 'USOF':'US119 US120 US121 US122',
 'ULIT':'US113 US114 US115 US123 US124 US129 US140',
 'TARM':'TW001 TW008 TW009 TW013 TW014 TW015 TW017 TW018 TW019 TW020',
 'TLIT':'TW010 TW011 TW012 TW016 TW021 TW022 TW023 TW024 TW025'}
UNIFORM={s:k for k,codes in UNIFORMS.items() for s in codes.split()}
# Prices are estimates in deck points. The fourth column selects the gameplay chassis.
ROWS="""
US001 195 19391 M1A2 SEPv3
US002 180 19391 M1A2 SEPv2
US005 40 19405 M2A4 BRADLEY
US006 35 19405 M2A3 BRADLEY
US009 55 19416 M3A3 CFV
US010 25 19353 M1296 DRAGOON
US011 60 18874 M1134 TOW
US012 15 19353 M1126 ICV
US013 35 19245 M1127 RV
US014 55 19314 M1129 MCV
US015 120 19441 M1130 CV
US019 10 19487 M1278 JLTV
US021 135 19330 M109A7
US022 115 19330 M109A6 PALADIN
US023 150 19399 M270A2
US025 125 19399 M142 HIMARS
US026 165 19664 PATRIOT PAC-3 MSE
US027 150 19664 PATRIOT PAC-3
US028 135 19664 PATRIOT PAC-2
US029 95 19548 NASAMS
US030 45 19319 M1097 AVENGER
US031 80 19319 M-SHORAD SGT STOUT
US032 70 18635 CENTURION C-RAM
US033 175 20316 AH-64E GUARDIAN
US034 155 20316 AH-64D LONGBOW
US035 135 20314 AH-1Z VIPER
US036 55 20319 AH-6M
US037 25 20533 UH-60M
US039 25 20532 UH-1Y VENOM
US041 35 20358 CH-47F
US042 40 20358 CH-53K
US043 210 20635 F-22A RAPTOR
US044 195 20635 F-35A
US045 180 20619 F-15EX
US046 135 20635 F-16C BLK 50
US047 180 20635 F-35B
US048 195 20666 F-35C
US049 155 20666 F/A-18E/F
US050 165 20596 EA-18G GROWLER
US051 170 20619 F-15E
US053 180 20638 AC-130J
US055 300 20613 B-2A SPIRIT
US056 260 20613 B-1B LANCER
US057 240 20613 B-52H
US058 90 20638 MQ-9 REAPER
US059 75 20638 MQ-1C GRAY EAGLE
US060 120 20613 RQ-4 GLOBAL HAWK
US062 55 20262 SEA HUNTER
US064 500 20268 BURKE FLIGHT III
US065 445 20268 BURKE FLIGHT IIA
US066 435 20268 ZUMWALT
US069 205 20275 LCS INDEPENDENCE
US076 15 19353 M1283 AMPV
US077 20 19262 ACV-P
US078 15 19262 AAVP7A1
US080 5 19487 M1151 HMMWV
US082 25 19308 JLTV SCOUT
US084 45 19416 M7A4 BFIST
US085 40 19486 M1167 TOW
US086 50 19486 JLTV TOW
US087 30 19262 ACV-30
US088 15 19308 M1151 .50
US089 20 19308 M1151 MK 19
US090 50 19314 M1287 AMPV
US091 40 19314 M1064A3
US094 150 19399 NMESIS
US095 95 19548 IFPC ENDURING SHIELD
US096 75 19319 JLTV MADIS MK1
US100 30 20533 MH-60M
US101 40 20358 MH-47G
US103 45 20358 MV-22B OSPREY
US108 35 20262 RIVERINE COMMAND
US109 70 20270 LCAC
US110 50 20270 LCU-1700
US111 20 20107 MECH RIFLES
US112 20 20107 STRYKER RIFLES
US113 15 20108 LIGHT RIFLES
US114 25 20108 AIRBORNE
US115 25 20108 AIR ASSAULT
US117 35 20106 US MARINES
US118 30 20106 LITTORAL MARINES
US119 35 19733 RANGERS
US120 35 18965 GREEN BERETS
US121 35 20111 NAVY SEALS
US122 40 18965 DELTA FORCE
US123 25 18718 CAV SCOUTS
US124 35 20111 RECON MARINES
US129 10 20108 AT4 TEAM
US130 25 20108 JAVELIN
US131 30 20108 TOW TEAM
US132 30 20106 USMC JAVELIN
US133 20 19239 STINGER
US134 25 19239 LAAD STINGER
US135 20 18731 COMBAT ENGINEERS
US136 30 18731 ASSAULT ENGINEERS
US137 30 20106 USMC FIRE SUPPORT
US138 15 20107 M2 TEAM
US139 20 20106 MK 19 TEAM
US140 30 19733 SCOUT SNIPERS
US141 100 20109 TACOM
US142 100 19307 M1152 CV
US143 105 19307 JLTV CV
US144 125 19441 M1286 AMPV
US145 115 19307 LAV-C2
US146 75 20848 US FOB
US147 10 19410 M1152 LOG
US148 15 19410 JLTV LOG
US149 20 19410 FMTV
US150 35 19075 HEMTT
US151 40 19075 M1075 PLS
US152 30 19075 M978
US153 25 19410 MTVR
US154 25 19075 M992A3
US155 40 19075 LVSR
US156 30 20360 UH-60M LOG
US157 55 20360 CH-47F LOG
US158 65 20361 CH-53K LOG
US159 55 20360 MV-22B LOG
US161 115 20613 MC-130J
US162 110 20613 HC-130J
US163 20 20527 MH-6M
US164 50 20358 CV-22B
US165 95 20415 MH-60M DAP
US166 30 20533 HH-60W
US168 150 20596 EA-37B
US169 160 20613 RC-135V/W
US172 175 20613 E-2D HAWKEYE
US173 220 19399 LRHW DARK EAGLE
US174 200 19399 MRC TYPHON
US175 110 20508 MH-60R
US176 30 20533 MH-60S
US177 195 20666 P-8A POSEIDON
US178 125 20613 MQ-4C TRITON
US179 30 20613 RQ-20 PUMA
US180 40 20613 SCANEAGLE
US181 20 20551 FPV
US183 25 20613 SWITCHBLADE 300
US184 40 20613 SWITCHBLADE 600
US185 65 19245 TLS-BCT
US187 25 20106 FPV TEAM
US188 40 19245 LAV-25A2
US189 45 19246 LAV-AT A2
US190 45 19248 LAV-M
US191 120 19441 ACV-C
US192 160 19664 THAAD
US193 100 20613 C-130J-30
US194 145 20613 C-17A
US195 115 20613 KC-135R
US196 280 20275 SAN ANTONIO
US201 150 20263 LEGEND
US202 475 20268 TICONDEROGA
TW001 100 20109 LU ZHI HUI
TW002 100 19307 M998 CV
TW003 110 19441 CM-26
TW004 120 19441 CM-32 CV
TW005 15 19410 M35A2
TW006 10 19410 M998 LOG
TW007 75 20848 ROC FOB
TW008 20 20107 JI BU
TW009 20 20107 YUN BAO JI BU
TW010 15 19752 BU BING
TW011 10 19752 HOU BEI
TW012 15 19752 WAI DAO
TW013 30 20106 LU ZHAN DUI
TW014 15 20108 XIAN BING
TW015 20 18731 GONG BING
TW016 10 20108 HONG SUN
TW017 25 20108 BIAO QIANG
TW018 25 20108 TAO SHI
TW019 20 19239 DU CI
TW020 30 20106 HUO LI ZU
TW021 25 18718 ZHEN CHA
TW022 35 18965 TE ZHAN
TW023 35 20111 HAI LONG
TW024 30 20111 LIANG QI
TW025 25 19733 JU JI
TW026 170 19391 M1A2T
TW027 55 19454 M60A3 TTS
TW028 65 19454 CM-11 YONG HU
TW029 45 19430 CM-12
TW030 25 19419 M41D
TW031 10 19352 CM-21
TW032 40 19188 CM-25 TOW
TW033 15 19353 CM-33
TW034 25 19405 CM-34
TW035 15 19262 AAV7A1
TW036 10 20122 V-150
TW037 5 19487 M998
TW038 35 19486 M966 TOW
TW039 20 19308 M998 SCOUT
TW040 40 19314 CM-22
TW041 35 19369 CM-23
TW042 75 19328 M109A2
TW043 95 19324 M109A5
TW044 110 19333 M110A2
TW045 130 19399 THUNDERBOLT 2000
TW046 125 19399 M142 HIMARS
TW047 140 19399 HF-II
TW048 165 19399 HF-III
TW049 150 19664 PATRIOT PAC-3
TW050 155 19664 TIEN KUNG III
TW051 125 19664 TIEN KUNG II
TW052 85 19548 TIEN CHIEN II
TW053 45 19319 M1097 AVENGER
TW054 40 19428 M48 CHAPARRAL
TW055 95 19548 NASAMS
TW056 165 20316 AH-64E
TW057 115 20314 AH-1W
TW058 65 20482 OH-58D
TW059 25 20533 UH-60M
TW060 35 20358 CH-47SD
TW061 145 20630 F-16V
TW062 155 20635 F-16C BLK 70
TW063 135 20756 MIRAGE 2000-5EI
TW064 120 20635 F-CK-1C
TW065 95 20613 C-130H
TW066 155 20613 E-2K
TW067 150 20666 P-3C ORION
TW068 30 20613 CARDINAL II
TW069 55 20638 CHUNG SHYANG
TW070 100 20508 S-70C(M)
TW071 365 20268 KEE LUNG
TW072 225 20275 CHENG KUNG
TW073 200 20271 KANG DING
TW074 170 20280 TUO CHIANG
TW075 75 20279 KUANG HUA VI
TW076 250 20275 YU SHAN
TW077 100 20270 PAN SHIH
"""
PLAN={code:(int(price),int(unit),name) for code,price,unit,name in
      (row.split(maxsplit=3) for row in ROWS.strip().splitlines())}


MODES={
 '主炮穿甲与多用途弹':'MP','近距榴霰':'CAN','反装甲':'AT','对地反装甲':'AT','制空':'CAP','内置制空':'CAP',
 '反坦克':'AT','反辐射':'SEAD','反辐射压制':'SEAD','对地支援':'CAS','海上打击':'ASM','电子战护航':'EW',
 '武装侦察':'SCOUT','近程自卫':'SHORAD','防空升级推演':'AA','轻型支援':'CAS','软目标HE5':'HE','硬目标HEAT10顶甲':'HEAT',
 '制导火箭':'GMLRS','战术弹道导弹':'ATACMS','精确打击':'PRSM','集束火箭':'CLUSTER','精确投弹':'LGB','精确对地':'JDAM',
 '防区外打击':'STANDOFF','高爆与烟幕':'SMK','高爆弹':'HE','小直径航弹':'SDB','混合火力':'MIX','护航':'ESCORT',
 '远程常规打击':'STRIKE','常规投弹':'BOMB','巡航导弹':'CM','侦察与对地':'ISR'}
TRAIN={'regular':20107,'shock':20106,'elite':20111,'reserve':18890}
US_VISUAL={'US156':20533,'US042':20361,'US163':20319,'US050':20666,'US154':19441,
           'US147':19487,'TW006':19487,'US145':19245,'US088':19308,'US089':19308,
           'US032':19319,'US076':19405,'US144':19405}
LAND_RIDES={'US':'US019 US012 US005 US006 US010 US076 US077 US078 US080 US087',
            'TW':'TW031 TW033 TW034 TW035 TW036 TW037'}
def suffix(name,code):
    return re.sub(r"\s+(?:['’])?(?:10|20)$",'',name)+(" '10" if code.startswith("TW") else " '20")

def mission(title):
    post=' LINK' if '数据链' in title or '视野回传' in title else ''
    if '外挂近距' in title:return 'CAP+'
    if '雷霆' in title:return title.split()[-1]
    return MODES.get(title.split(' · ')[0].split(' / ')[0],'')+post

def cards():
    draft=json.loads(DRAFT.read_bytes())
    weapons={w['id']:w for w in draft['weapons']}
    units={u['campaign']['code']:u for u in draft['units'] if u['country'] in ('US','TW') and u['planning_roster']}
    assert units.keys()==PLAN.keys()|PAWNS
    assert {k for k,u in units.items() if u['campaign'].get('campaign_only')}==PAWNS
    ids={u['id']:k for k,u in units.items()}
    for code,(price,unit,name) in PLAN.items():
        u=units[code];f=u['fields']
        rides=[]
        if f['squad_size']:
            name=suffix(name,code)
            assert code in UNIFORM
            rides=[ids[r] for r in u['recommended_transports'] if r in ids and ids[r] in LAND_RIDES[code[:2]].split()]
            if not rides:rides=['US019' if code.startswith('US') else 'TW037']
            if code in ('US117','US118','US124','US132','US134','US136','US137','US139','US187'):
                rides.extend(['US103','US039'])
            if code in ('US113','US114','US115','US123','US141','US130','US133','US135'):
                rides.extend(['US037','US041'])
            if code in ('US119','US120','US121','US122','US140'):
                rides.extend(['US163','US100','US101','US164'])
            if code in ('TW001','TW010','TW013','TW019','TW021','TW022','TW023','TW024','TW025'):
                rides.extend(['TW059','TW060'])
            rides=sorted(set(rides),key=lambda x:(units[x]['domain']=='heli',PLAN[x][0],x))
        for index,load in enumerate(u['loadouts']):
            variant=mission(load['name']).strip() if len(u['loadouts'])>1 else ''
            title=(name+' '+variant).strip()
            if f['squad_size']:
                title=suffix(name[:-4]+(' LINK' if 'LINK' in variant else ''),code)
            slots=[]
            for s in load['slots']:
                w=weapons[s['weapon_id']]
                a=dict(w['fields'],**s.get('overrides',{}))
                text=s.get('display_name') or w['name']
                ammo=w['retail_ammo_id']
                if u['class']=='MORTAR' and a['effect_kind']=='blast':ammo=89034
                if a['effect_kind']=='illumination':ammo=133437
                if a['guidance']=='IR' and ammo==86718:
                    ammo=85461  # IR SAM, never inherit a Patriot radar controller
                if 'Stinger' in text or '毒刺' in text:ammo=target_stinger()
                label=re.sub(r"\s*(?:/\s*)?(?:\[?LINK\]?|\[?TGS\]?)$","",latin(text),flags=re.I).strip()
                if label=='155/152mmSMK (HC/RP)':label='155mm SMK (HC/RP)'
                for target in ('ground','air','ship','helo'):
                    if not a[target+'_max_m']:a[target+'_min_m']=0
                ranges=[(a[t+'_min_m'],a[t+'_max_m']) for t in ('ground','air','ship','helo')]
                assert any(hi>0 for _,hi in ranges) and all(0<=lo<=hi for lo,hi in ranges),(code,label,ranges)
                slots.append((s['magazine'],load['magazines'][s['magazine']],ammo,a,label,s['fire_on_move']))
            yield dict(code=code,index=index,source=f'{code}_{index+1}',name=title,
                       donor=unit,role=u['class'],tab=BRANCH[u['branch']],branch=u['branch'],nation='NOR' if code.startswith('TW') else 'US',
                       fields=f,slots=slots,rides=rides,smoke=u['active_smoke_count'],id=load['id'],
                       price=price+(5 if variant in ('LINK','CAN','CAP+','CLUSTER') else 10 if variant in ('ATACMS','PRSM') or variant.endswith(' LINK') else 0))

def target_stinger():
    return 0 # Resolved against the retail LAAD launcher in the source NDF.

def latin(text):
    for src,value in {'红隼':'Kestrel','天剑一型':'TC-1','天剑二型':'TC-2','雄风二型':'HF-II','雄风三型':'HF-III',
        '天弓二型':'TK-II','天弓三型':'TK-III','海剑二':'TC-2N','海麻雀':'ESSM','陆剑二':'TC-2','海榭树':'Sea Chaparral','照明弹':'ILLUM','迫击炮榴弹':'MORTAR HE',
        '清障工具':'BREACH','榴霰弹':'CAN','双向数据链':'LINK','多用途弹':'MP','筛烟弹':'SMK','战斧':'TOMAHAWK','原版锚点':'',
        '机炮':'','航空火箭弹':'','（':' (', '）':')'}.items():text=text.replace(src,value)
    return re.sub(r'\s+',' ',text.encode('ascii','ignore').decode().replace('()','')).strip(' /') or 'HE'

def _clean(e,records):
    # Remove optional links at their encoded span only after the rest was serialized.
    for i,keys in records.items():
        spans={};e.db.decode(i,spans)
        b=bytearray(e.objects[i])
        for a,z in sorted((spans[k] for k in keys if k in spans),reverse=True):
            del b[a-4:z]
        e.objects[i]=bytes(b);e.patch(i)

class Private(APSEditor):
    # Cache field templates for descriptors where the property defaults to zero.
    def __init__(self,data):
        super().__init__(data)
        self.templates={}
        self.identities={self.db.read(i)['DescriptorId'] for i in range(len(self.db.o))
                         if self.db.cls(i) in ('TAmmunition','TUniteAuSolDescriptor','TUniteDescriptor') and 'DescriptorId' in self.db.read(i)}
    def template(self,source,field):
        key=(self.db.cls(source),field)
        if field in self.db.read(source):return super().template(source,field)
        if key not in self.templates:self.templates[key]=super().template(source,field)
        return self.templates[key]
    def clone(self,source,key):
        # Avoid walking the entire NDF once per GUID. Use the full digest key and
        # reject any collision within the source and this batch.
        if 'DescriptorId' not in self.db.read(source):return super().clone(source,key)
        key='strait/blue/'+key
        assert key not in self.aliases
        guid=hashlib.sha256(key.encode()).digest()[:16].hex()
        assert guid not in self.identities
        self.identities.add(guid)
        oid=len(self.objects);self.objects.append(self.db.o[source])
        self.sources[oid]=source;self.aliases[key]=oid
        if source in self.original_topo:self.topo.append(oid)
        return self.patch(oid,DescriptorId=guid)

def build(packed,report,labels,*,models=None):
    from weapon_targets import riflemen,interception
    from weapon_targets.classification import Kind
    e=Private(packed);d=e.db;ref=e.ref
    serial=report['c625']['serializer'];catalog=report['c625']['catalog']
    blue=list(d.read(serial)['OtanUnitIds'])
    playable=list(d.read(catalog)['PlayableUnits'])
    assert max(dict(blue))<1500
    from weapon_targets.ground055 import extend_blue
    queue=extend_blue(list(cards()),DRAFT)
    assert len(set(a['id'] for a in queue))==len(queue)
    info=report['strait']=dict(cards=[],source=hashlib.sha256(DRAFT.read_bytes()).hexdigest(),pawns=sorted(PAWNS))
    flag=e.patch(e.clone(18622,'blue/flag'),FileName='GameData:/Assets/2D/Interface/Common/Flags/Normal/ROC_FLAG.png')
    armor={d.read(i)['BaseBlindage']:i for i in range(len(d.o)) if d.cls(i)=='TArmorDescriptor' and 'BaseBlindage' in d.read(i)}
    ids={}; drop=defaultdict(set)
    owners={r['ammo']:r for r in report['ammunition']}
    labels_chi={}
    for c in report['china']['cards']:
        if 'GroupeCombat' not in dict(d.read(c['unit'])['Modules']):continue
        k=bytes.fromhex(c['name_token'])
        labels_chi[k.hex()]=suffix(c['name'],'CHI')
        labels[k]=labels_chi[k.hex()].encode('utf-16le')
    info['chi_names']=labels_chi
    def modules(i):return dict(d.read(i)['Modules'])
    def typeinfo(i):return d.read(body(d,modules(i)['TypeUnit']))
    def weapons(i):return d.read(body(d,modules(i)['WeaponManager']))
    def mounts(t):return d.read(t['ref'])['MountedWeaponDescriptorList']
    def stinger():
        return next(d.read(a['ref'])['Ammunition']['ref'] for t in weapons(19239)['TurretDescriptorList'] for a in mounts(t)
                    if d.read(d.read(a['ref'])['Ammunition']['ref']).get('PorteeMaximaleHA',0))
    def label(key,text):
        k=token('strait52/'+key)
        assert k not in labels;labels[k]=text.encode('utf-16le')
        return k.hex()
    for n,s in enumerate(queue):
        code=s['code'];i=s['donor'];f=s['fields'];country=s['nation'];k=s['source']+'/'
        if code=='US063':
            i=next(row['unit'] for row in report['china']['cards'] if row['name']=='SHARP CLAW')
        if code=='US181':
            target=('FPV FO HE','FPV FO AT')[s['index']]
            i=next(row['unit']for row in report['china']['cards'] if row['name']==target)
        u=d.read(i);m=modules(i);inf='GroupeCombat' in m
        air='AttacheAeroport' in m;ship=u.get('UnitMovingType')==9
        assert bool(f['squad_size'])==inf,code
        def clone(src,part,**patch):return e.patch(e.clone(src,'blue/'+k+part),**patch)
        def module(src,part,**patch):
            if d.cls(src)!='TModuleSelector':return ref(clone(src,part,**patch))
            return ref(e.selector(src,'blue/'+k+part,**patch)[0])
        def change(field,**patch):
            if field in m:m[field]=module(m[field]['ref'],field,**patch)
        sid=1500+n
        name=label(k+'unit',s['name'])
        unit=clone(i,'unit')
        ids.setdefault(code,unit)
        if s['role']=='FPV':report['fpv_units'].append(unit)
        # card_rows assembles independent, price-sorted chains after all variants exist.
        if 'UpgradeRequire'in u:drop[unit].add('UpgradeRequire')
        av=[f['available_'+a] for a in ('rookie','trained','hardened','veteran','elite')]
        if not any(av):av=[0,2,0,1,0]
        icon='GameData:/Assets/2D/Interface/Common/UnitsIcons/PACT/ZZZZZ_RD_ST_'+s['source']+'.png'
        texture=clone(u['TextureForInterface']['ref'],'portrait',FileName=icon)
        changes=dict(TextureForInterface=ref(texture),NameInMenuToken=name,AliasName=s['name'],MotherCountry=country,Nationalite=0,
                     ClassNameForDebug='Unit_RD_'+s['source'],_ShortDatabaseName='Descriptor_Unit_RD_SPECIAL_'+s['source'],
                     TextureMotherCountryForInterface=ref(flag) if code.startswith('TW') else d.read(19391)['TextureMotherCountryForInterface'],
                     MaxPacks=max(1,f['packs']),MaxDeployableAmount=av,ShowInMenu=[True]*5,ProductionPrice=[s['price']]*5,
                     ProductionYear=int(f['year']),IsPrototype=bool(f['prototype']),Factory=s['tab'],
                     HitRollECMModifier=-float(f['ecm'] or 0)/100.)
        if d.cls(i)=='TUniteDescriptor':
            changes={key:val for key,val in changes.items() if key in u}
        # Keep both selected and default TypeUnit bodies private (campaign, deck and in-game contexts).
        typepatch=dict(NameInMenuToken=name,MotherCountry=country)
        if inf:typepatch['Training']=typeinfo(TRAIN[f['training']])['Training']
        if 'Building' not in m:typepatch['GenerateName']=False
        select=d.read(m['TypeUnit']['ref'])
        links=[]
        for j,a in enumerate(select.get('Selection',[])):
            row=d.read(a['ref'])
            if 'Descriptor' in row:
                val=row['Descriptor']['ref']
                a=ref(clone(a['ref'],f'select{j}',Descriptor=ref(clone(val,f'style{j}',MotherCountry=country,NameInMenuToken=name))))
            links.append(a)
        change('TypeUnit',**typepatch)
        if links:e.patch(m['TypeUnit']['ref'],Selection=links)
        orig=d.read(body(d,m['CompanyUnit']))['CompanyDescriptor']['ref']
        cm=modules(orig)
        for field,a in list(cm.items()):
            if 'CompanyName' in d.read(body(d,a)):
                cm[field]=module(a['ref'],'company/'+field,CompanyName=name)
        company=clone(orig,'company',Modules=list(cm.items()),ClassNameForDebug='Company_RD_'+s['source'],
                      _ShortDatabaseName='Descriptor_Company_RD_SPECIAL_'+s['source'])
        change('CompanyUnit',CompanyDescriptor=ref(company))
        if 'Supply'in m:
            if f['supply_capacity']:change('Supply',SupplyCapacity=float(f['supply_capacity']))
            elif ship:m.pop('Supply')
        elif f['supply_capacity'] and ship:
            m['Supply']=modules(20270)['Supply']
            change('Supply',SupplyCapacity=float(f['supply_capacity']))
        if 'Building' not in m:
            speed=(78. if inf else 520. if ship else 52.)
            changes.update(VitesseCombat=float(f['combat_speed'] or f['speed'])*speed)
            drive=dict(Maxspeed=f['speed']*speed)
            if f['road_speed'] and f['speed'] and not inf:drive['SpeedBonusOnRoad']=f['road_speed']/f['speed']-1.
            if air and f['altitude_m']:drive['FlyingAltitude']=f['altitude_m']*520./7.
            change('MouvementHandler',**drive)
            if f['fuel'] and f['endurance_s']:change('Fuel',FuelCapacity=float(f['fuel']),FuelMoveDuration=float(f['endurance_s']))
            change('Visibility',UnitStealthBonus=float(f['stealth']))
            opt=dict(OpticalStrength=float(f['optics']),OpticalStrengthAltitude=float(f['air_optics'] or 0))
            if f['ground_vision_m']:opt.update(PorteeVision=f['ground_vision_m']*520./7.)
            if f['sea_optics']:opt.update(SpecializedOpticalStrengths=[[6,float(f['sea_optics'])]])
            change('ScannerConfiguration',**opt)
            health=dict(MaxDamages=float(f['hp']),MaxHPForHUD=f['hp'])
            if not inf and not ship and 'Damage' in m:
                com=d.read(body(d,m['Damage']))['CommonDamageDescriptor']['ref']
                ar=d.read(com)['BlindageProperties']['ref']
                faces={'ArmorDescriptor'+x:ref(armor[4+int(f['armor_'+x.lower()] or 0)]) for x in ('Front','Rear','Sides','Top')}
                health['CommonDamageDescriptor']=ref(clone(com,'health',BlindageProperties=ref(clone(ar,'armor',**faces))))
            change('Damage',**health)
        visual=(models or {}).get(code)
        if inf:
            base=18881 if models else (20108 if UNIFORM[code]=='TLIT' else 20106)
            gc=modules(base)['GroupeCombat'];row=d.read(body(d,gc))
            visual=(models or {}).get(UNIFORM[code])
            pair=riflemen.visual(d,row,dict(soldiers=visual),clone,ref) if visual else row['GfxWeaponModels']
            m['GroupeCombat']=module(gc['ref'],'body',GfxWeaponModels=pair,BehaviourDescriptor=ref(
                clone(row['BehaviourDescriptor']['ref'],'formation',NbSoldatInGroupeCombat=f['squad_size'])))
        else:
            if code in US_VISUAL:m['ApparenceModel']=modules(US_VISUAL[code])['ApparenceModel']
            if 'ApparenceModel'in m and 'Building' not in m:
                apply_art(e,m,clone,module,visual,air,s)
        equipment,stocks=weapons_for(e,s,m,modules,clone,module,label,owners,report,k,stinger,air,ship,inf)
        if air and not equipment:report['china']['evac_reserve']['units'].append(unit)
        e.patch(unit,Modules=list(m.items()),**changes)
        blue.append([sid,ref(unit)])
        tags=[]
        if any(x['source']==133437 for x in equipment):tags.append('ILLUM')
        if code in ('US063','US058','US059','US060','US178','US179','US180','US183','US184','TW068','TW069'):tags.append('UNMAN')
        info['cards'].append(dict(unit=unit,company=company,name_token=name,serializer_id=sid,equipment=equipment,stocks=stocks,
                                  icon=icon,portrait=s['source'],visual=visual,rotary='HeliApparence' in m and not air,tags=tags,**{a:b for a,b in s.items() if a not in ('slots','fields','tab')}))
    for c in info['cards']:
        if not c['rides']:continue
        uid=c['unit'];m=dict(e.changes[uid]['Modules'])
        transport=body(d,m['Transportable'])
        choices=[ref(ids[r]) for r in c['rides']]
        if 'US010' in c['rides']:
            choices.extend(ref(a['unit']) for a in info['cards'] if a['code']=='US010' and a['index'])
        m['Transportable']=ref(e.patch(e.clone(transport,'blue/rides/'+c['source']),TransportListAvailableForSpawn=choices))
        e.patch(uid,Modules=list(m.items()))
    for card in info['cards']:
        if card['code']=='US063':
            card.update(portrait=None,photo=next(c['photo'] for c in report['china']['cards'] if c['name']=='SHARP CLAW'))
        elif card['code']=='US071':card['portrait']='US001_1'
        elif card['code']=='US010':card['portrait']='US010_1'
    e.patch(serial,OtanUnitIds=blue)
    e.patch(catalog,PlayableUnits=[ref(c['unit'])for c in info['cards']]+playable)
    packed,after=e.finish()
    e=strait_stores.InventoryEditor(packed)
    if models:strait_stores.bind(e,info['cards'])
    _clean(e,drop)
    packed,after=e.finish()
    from weapon_targets import unman
    packed,after=unman.apply(packed,after,[c for c in info['cards'] if c['code']=='US063'])
    packed=export_units(packed,info['cards'])
    return packed,after


def apply_art(e,m,clone,module,visual,air,s):
    d=e.db;ref=e.ref
    if air and visual:
        return layout(e,s,m,clone,module,visual)
    app=m['ApparenceModel']
    dep=d.read(body(d,app))['Depiction']['ref']
    tid=d.read(dep)['DepictionTemplate']['ref']
    templ=d.read(tid)
    subs=[v for v in templ.get('SubDepictions',[]) if not any(
        d.read(v['ref']).get(k,'').lower().startswith('pilot') for k in ('Anchor','IdName'))]
    edits={}
    if len(subs)!=len(templ.get('SubDepictions',[])):edits['SubDepictions']=subs
    if visual:
        views=[]
        for idx,q in enumerate(templ['DepictionAlternatives']):
            root=d.read(q['ref'])
            if 'MeshDescriptor' in root:
                mesh=clone(root['MeshDescriptor']['ref'],f'mesh{idx}',FileName=resource(visual))
                q=ref(clone(q['ref'],f'view{idx}',MeshDescriptor=ref(mesh)))
            views.append(q)
        edits['DepictionAlternatives']=views
        if subs:edits['SubDepictions']=[]
        if templ.get('SubDepictionGenerators'):edits['SubDepictionGenerators']=[]
        m.pop('MissileCarriage',None)
        if visual=='BUV22':
            ops=[x for x in templ['Operators'] if d.cls(x['ref'])!=d.cls(59061)]
            for n in (1,2):
                b='Helice_Ls_'+str(n)
                ops.append(ref(clone(59061,b,OperatorId=b,OperatedBone=b,RPM=242,WaitTimeInSeconds=0.)))
            edits['Operators']=ops
    elif 'MissileCarriage' in m and s['code'] not in ('US029','TW055'):
        # Never attach donor missiles to a different magazine or to an unarmed variant.
        m.pop('MissileCarriage')
        if templ.get('SubDepictionGenerators'):edits['SubDepictionGenerators']=[]
    if edits:
        template=clone(tid,'template',**edits)
        m['ApparenceModel']=module(app['ref'],'appearance',Depiction=ref(
            clone(dep,'depiction',DepictionTemplate=ref(template))))

# Caliber is also the game's displayed guidance key. Use native tokens for
# gun classes and guidance families recognised by the runtime. Only labels
# with no matching vanilla value receive a private localisation entry.
CALIBER = {name: token_id for token_id, names in {
    'b27c18a501000000': ('M249', 'T75 5.56mm'),
    'b23c1c2502000000': ('M110A1', 'T93 7.62mm'),
    'b21c0c0000000000': ('M197 20mm',),
    'a9c9c97230000000': ('Centurion 20mm',),
    'b26c0c0000000000': ('M242 25mm AP', 'M242 25mm HE', 'GAU-22/A 25mm'),
    'b21c100000000000': ('DEFA 554 30mm',),
    'b21c140000000000': ('Mk 19 40mm', 'Mk 19', 'M32 MGL'),
    'b28c180000000000': ('Mk 110 57mm',),
    'b27c200000000000': ('M32K1 76mm AP', 'M32K1 76mm HE'),
    'b22c240000000000': ('81mm MORTAR HE', '81mm ILLUM'),
    'b26c040200000000': ('M102 105mm HE', 'M68 105mm APFSDS', 'M68 105mm MP',
                         'M68A1 105mm APFSDS', 'M68A1 105mm MP'),
    'b28c040200000000': ('107mm MORTAR HE', '107mm ILLUM'),
    'b28c0c0200000000': ('Mk 45 127mm',),
    'b26c180200000000': ('155mm SMK (HC/RP)',),
    'b24c040300000000': ('203mm HE',),
    'b28c0c0300000000': ('M26',),
    'def248b27c1c0000': ('Kestrel 66mm', 'M72A7', 'M72A2', 'M72 66mm'),
    'def248b25c240000': ('AT4', 'AT4 CS'),
    '5d66354b07000000': ('BGM-71F TOW-2B', 'BGM-71E TOW-2A'),
    'a97a9bf73a4f0000': ('FGM-148 Javelin', 'AGM-65G Maverick', 'NSM'),
    'b7999ab7d9010000': ('SM-1MR', 'SM-2', 'RIM-162 ESSM'),
    'b7999a1c00000000': ('AGM-114L Longbow Hellfire',),
    '2c8c0c0300000000': ('Mk 82',)
}.items() for name in names}
SPECIAL_LABEL = {
    'MK15':'117mm', 'MK30':'180mm', 'MK45':'230mm', 'Mk 22':'8.6mm',
    'BREACH':'Demo', 'Switchblade 300':'EO', 'Switchblade 600':'EO',
    'M57 ATACMS':'INS', 'PrSM':'INS', 'LRHW':'INS', 'AGM-179 JAGM':'Laser/RF',
    'GBU-32 JDAM':'GPS', 'GBU-39/B SDB':'GPS', 'AGM-158 JASSM':'GPS',
    'BGM-109 TOMAHAWK':'GPS'
}

def weapons_for(e,s,m,modules,clone,module,label,owners,report,k,stinger,air,ship,inf):
    d=e.db;ref=e.ref;slots=list(s['slots'])
    if s['role']=='FPV':
        # Retain the actual one-shot charges and the donor death explosion.
        return [],d.read(body(d,m['WeaponManager']))['Salves']
    if not slots:
        for field in ['MissileCarriage','WeaponManager']:m.pop(field,None)
        if air:
            reserve=report['china']['evac_reserve']['units'][0]
            m['WeaponManager']=modules(reserve)['WeaponManager']
            return [],[1]+[-1]*28
        return [],[]
    wm=modules(20106)['WeaponManager'] if inf else m.get('WeaponManager',modules(20262)['WeaponManager'])
    origin=d.read(body(d,wm))
    base=[a['ref'] for a in origin['TurretDescriptorList'] if d.read(a['ref']).get('MountedWeaponDescriptorList')]
    if not base:
        wm=modules(20262)['WeaponManager']
        base=[a['ref'] for a in d.read(body(d,wm))['TurretDescriptorList']]
    if inf and len(slots)==3 and slots[-1][3]['damage_type']=='HEAT':slots[1],slots[2]=slots[2],slots[1]
    mags=list(dict.fromkeys(slot[0] for slot in slots))
    groups=defaultdict(list)
    stocks=[-1]*29
    equipment=[]
    for j,(mag,n,src,f,title,move) in enumerate(slots):
        idx=strait_stores.magazine(s['code'],title,mags.index(mag))
        if s['code'] in strait_stores.ROTARY and title.startswith('Hydra'):
            idx=1  # AIM-9 occupies bank 2 in the mixed escort configuration
        sz=math.gcd(int(n),max(1,int(f['display_rounds'])))
        assert stocks[idx] in (-1,n//sz),(s['code'],mag)
        stocks[idx]=n//sz
        src=src or stinger()
        if f['datalink_enabled'] and src==91867:src=133466
        ammo=d.read(src)
        rule=clone(ammo['HitRollRule']['ref'],f'hit{j}',HitProbability=(f['accuracy'] or 0)/100.,
                   HitProbabilityWhileMoving=f['moving_accuracy']/100.)
        fields=dict(Name=label(k+'ammo'+str(j),title),PhysicalDamages=float(f['physical']),
                    SuppressDamages=float(f['suppression']),HitRollRule=ref(rule),
                    NbTirParSalves=f['shots_per_salvo'],AffichageMunitionParSalve=sz,
                    NbrProjectilesSimultanes=f['simultaneous'],TempsEntreDeuxTirs=float(f['shot_interval_s']),
                    TempsEntreDeuxSalves=float(f['salvo_interval_s']),TempsDeVisee=float(f['aim_s']),
                    SupplyCost=int(f['supply_cost']))
        if title in CALIBER:
            fields['Caliber']=CALIBER[title]
        elif title in SPECIAL_LABEL:
            fields['Caliber']=label(k+'caliber'+str(j),SPECIAL_LABEL[title])
        if title in ('T75 5.56mm','M249'):
            from weapon_targets.gun_classes import LMG
            fields['TypeArme']=LMG
        if 'Arme' in ammo:fields['Arme']=int(f['arme_code'])
        for suf,prefix in [('','ground'),('TBA','helo'),('HA','air'),('Bateaux','ship')]:
            for word,bound in [('Maximale','max'),('Minimale','min')]:
                key='Portee'+word+suf
                distance=f[prefix+'_'+bound+'_m']
                if distance or key in ammo:fields[key]=distance*520./7.
        for field,key in [('RadiusSplashPhysicalDamages','blast_radius_m'),('RadiusSplashSuppressDamages','suppression_radius_m'),('RayonPinned','pinned_radius_m')]:
            if key in f:fields[field]=f[key]*520./7.
        aid=clone(src,f'ammo{j}',**fields)
        if f['datalink_enabled']:
            report['china']['link_air'].append(dict(ammo=aid,bomb=src==133466))
        if src in owners:
            from weapon_targets.classification import Kind
            report['ammunition'].append(dict(owners[src],ammo=aid))
            report['categories'][Kind(owners[src]['kind']).name]+=1
        tr=base[min(mags.index(mag),len(base)-1)]
        mounts=d.read(tr)['MountedWeaponDescriptorList']
        slot=mounts[min(len(groups[tr]),len(mounts)-1)]['ref']
        mounted=clone(slot,f'mount{j}',Ammunition=ref(aid),SalvoStockIndex=idx,
                      SalvoStockIndex_ForInterface=idx,TirEnMouvement=bool(move))
        if src in report['artillery_fx']['ammunition']:
            # All mortar and gun rounds use the native barrel event, even in
            # a third slot. The coaxial weapon must never trigger this event.
            e.patch(mounted,EffectTag='weapon_effet_tag1')
        elif s['role']=='MORTAR':
            e.patch(mounted,EffectTag='weapon_effet_tag4')
        elif src==81464 and any(x[2]==85029 for x in slots):
            e.patch(mounted,EffectTag='weapon_effet_tag3')
        if f['datalink_enabled'] or src==91867 or (s['code'] in ('US045','US051') and src!=91538):
            # These projectiles carry their own visuals. Do not reuse the
            # donor's ATACMS or Mk84 release animation for another store.
            e.patch(mounted,EffectTag='weapon_effet_tag8' if f['datalink_enabled'] else 'weapon_effet_tag7')
        groups[tr].append(ref(mounted))
        equipment.append(dict(ammo=aid,source=src,stock=idx,count=n,name=title))
    turrets=[ref(clone(tr,f'turret{i}',MountedWeaponDescriptorList=mounts)) for i,(tr,mounts) in enumerate(groups.items())]
    if s['code']=='US187':
        operator=next(c['unit'] for c in report['china']['cards'] if c['name']=='FPV ZU')
        original=d.read(body(d,modules(operator)['WeaponManager']))
        turrets.append(original['TurretDescriptorList'][1])
        stocks[2]=original['Salves'][2]
    m['WeaponManager']=module(wm['ref'],'weapons',TurretDescriptorList=turrets,Salves=stocks,
                              HasMainSalvo=bool(air or ship),SalvoIsMainSalvo=[bool(air or ship) and i==equipment[0]['stock'] for i in range(max(len(mags),4))])
    return equipment,stocks

ASSETS={
 'HIM':'US025 TW046','JLTV':'US019 US082 US086 US096 US143 US148','MTVR':'US153 US155','THAAD':'US192',
 'F22':'US043','F35':'US044 US047','F35C':'US048','B1':'US056','B2':'US055','B52':'US057',
 'DDG':'US064 US065','ZUM':'US066','LCS':'US069','SAN':'US196','CG':'US202',
 'C130':'US053 US161 US162 US193 TW065','C17':'US194','KC135':'US169 US195','E2D':'US172 TW066',
 'RQ4':'US060 US178','MQ1':'US059','MQ9':'US058','SCAN':'US180',
 'P8':'US177','V22':'US103 US159 US164'}
from weapon_targets.strait_catalog import EXTRA,AIR,PODS,STORE_KEYS
ASSETS.update(EXTRA)
GEARS=set('F22 F35 F35C B1 B2 B52 C130 C17 KC135 E2D RQ4 MQ1 MQ9 SCAN P8'.split())
GEARS.update(AIR)
ART={code:'BU'+k for k,codes in ASSETS.items() for code in codes.split()}
SUITS=['BU'+key+x for key in UNIFORMS for x in 'AB']
ART.update({k:['BU'+k+'A','BU'+k+'B'] for k in UNIFORMS})
KEYS=['BU'+k for k in ASSETS]+['LGBU'+k for k in sorted(GEARS)]+SUITS+STORE_KEYS

def layout(e,s,m,clone,module,key):
    d=e.db;ref=e.ref
    # Dedicated showroom gear, with the native empty flight branch.
    example=dict(d.read(126387)['Modules'])['ApparenceModel']
    dep=d.read(body(d,example))['Depiction']['ref']
    template=d.read(dep)['DepictionTemplate']['ref']
    tpl=d.read(template)
    def asset(name):return ref(clone(126581,'mesh/'+name,FileName=resource(name)))
    slot=tpl['SubDepictions'][0]['ref']
    gear=d.read(slot)['Depiction']['ref']
    show,hide=d.read(gear)['DepictionAlternatives']
    lg=ref(clone(show['ref'],'visible',MeshDescriptor=asset('LG'+key)))
    child=ref(clone(gear,'gear',DepictionAlternatives=[lg,hide]))
    parts=[ref(clone(slot,'leg',Depiction=child))]
    mesh=asset(key)
    choices=[ref(clone(v['ref'],f'level{j}',MeshDescriptor=mesh))for j,v in enumerate(tpl['DepictionAlternatives'])]
    ops=[a for a in tpl['Operators']if d.cls(a['ref'])in ('TCosmeticSetToPoseOperatorDesc','TCosmeticMovementSoundOperatorDesc')]
    count={'BUC130':4,'BUE2D':2,'BUMQ1':1,'BUMQ9':1,'BUP3':4,'BUPUMA':1,'BUCARD':1,'BUALBA':1,'BUSB3':1,'BUSB6':1}.get(key,0)
    for j in range(count):
        b='Prop'+str(j+1)
        ops.append(ref(clone(59061,b,OperatorId=b,OperatedBone=b,RPM=242,WaitTimeInSeconds=0.)))
    events=[[path,v] for path,v in tpl['Actions'] if not path[0].startswith('weapon_effet_') and not(count and path==['reactor'])]
    graph=clone(template,'template',DepictionAlternatives=choices,SubDepictions=parts,SubDepictionGenerators=[],
                Operators=ops,Actions=events)
    m['ApparenceModel']=module(example['ref'],'appearance',Depiction=ref(clone(dep,'depiction',DepictionTemplate=ref(graph))))
    m.pop('MissileCarriage',None)
def verify(d,r,stage):
    from weapon_targets.china import dictionary, menu_name
    from weapon_targets.c625 import appearance,mesh
    from weapon_targets.card_rows import purchase_rows
    from weapon_targets.apron import gear_file
    info=r['strait'];rows=info['cards']
    assert len({c['code']for c in rows})==230 and len(rows)==310
    assert sorted(PAWNS)==info['pawns']
    assert hashlib.sha256(DRAFT.read_bytes()).hexdigest()==info['source']
    serial=dict(d.read(r['c625']['serializer'])['OtanUnitIds'])
    loc=Edat(stage/'ZZ_Win.dat')
    languages=[dictionary(loc.get(n)) for n in loc.entries if n.endswith(r'\localisation\unites.dic')]
    assert languages
    choices=purchase_rows(d,r)
    # Check the real purchase rows, including REC, LOG and paratrooper copies.
    # Chinese project names are kept as keys in other recipes.
    for uid in choices:
        u=d.read(uid)
        ending=" '10" if u['MotherCountry']=='NOR' else " '20"
        name=bytes.fromhex(u['NameInMenuToken'])
        for lang in languages:
            shown=lang[name].decode('utf-16le')
            assert shown.endswith(ending) and not re.search(r" ['’]?(10|20)$",shown[:-4]),(uid,shown)
    assert len(choices)==len(info['chi_names'])+sum(bool(c['rides']) for c in rows)+sum(
        c['unit'] in choices for c in r['airdrop']['cards'])
    from equipment_polish.build_data import texture_entry,decode
    icons=Edat(stage/'c625/cards.ppk')
    assert len({c['icon'] for c in rows})==len(rows)
    for card in rows:
        entry=d.read(d.read(card['unit'])['TextureForInterface']['ref'])['FileName']
        assert entry==card['icon']
        content=icons.get(texture_entry(entry))
        assert hashlib.sha256(content).hexdigest()==card['texture_sha256']
        decode(content).load()
    first={c['code']:c['unit'] for c in rows if not c['index']}
    for c in rows:
        uid=c['unit'];u=d.read(uid);mods=dict(u['Modules'])
        assert u['MotherCountry']==c['nation'] and u['ProductionPrice']==[c['price']]*5
        assert u['Factory']==(14 if c['branch']=='AA' else BRANCH[c['branch']]),c['code']
        assert all(u['ShowInMenu']) and serial[c['serializer_id']]=={'ref':uid}
        from weapon_targets.ew_balance import display
        assert all(lang[bytes.fromhex(c['name_token'])].decode('utf-16le')==display(r,c['name_token'],menu_name(c['name'], mods)) for lang in languages),c['code']
        if c['code'].startswith('TW'):
            assert c['nation']=='NOR'
            assert d.read(u['TextureMotherCountryForInterface']['ref'])['FileName'].endswith('ROC_FLAG.png')
        strait_stores.verify(d,c)
        if c['role']=='FPV':
            assert uid in r['fpv_units'] and u['DeathExplosionAmmo']
            assert any(t['id']==uid and 'FPV' in t['tags'] for t in r['ammo_tags']['targets'])
        if c['rides']:
            extra=[v['unit'] for v in rows if v['code']=='US010' and v['index']] if 'US010' in c['rides'] else []
            from weapon_targets.campaign_cards import SOF
            if uid in SOF:
                extra.append(r['landing']['support']['MHX'])
            assert choices[uid]==[first[k] for k in c['rides']]+extra, uid
            assert c['name'].endswith(" '10" if c['nation']=='NOR' else " '20")
        if c['visual'] and isinstance(c['visual'],str):
            tid=appearance(d,mods['ApparenceModel'])
            assert d.read(mesh(d,d.read(tid))['ref'])['FileName']==resource(c['visual']),c['code']
            if 'AttacheAeroport'in mods:assert gear_file(d,tid)==resource('LG'+c['visual']).lower()
        if 'WeaponManager'in mods:
            mgr=d.read(body(d,mods['WeaponManager']))
            active=[d.read(m['ref'])for v in mgr['TurretDescriptorList']for m in d.read(v['ref'])['MountedWeaponDescriptorList']]
            for a in c['equipment']:
                assert any(t['Ammunition']['ref']==a['ammo'] for t in active)
                caliber=d.read(a['ammo'])['Caliber']
                if a['name'] in CALIBER:
                    assert caliber==CALIBER[a['name']],a
                if a['name'] in SPECIAL_LABEL:
                    assert all(lang[bytes.fromhex(caliber)].decode('utf-16le')==SPECIAL_LABEL[a['name']] for lang in languages),a
                if a['source']==133437:
                    assert 'ILLUM' in c['tags']
                    assert any(t['id']==a['ammo'] and {'ILLUMINATION','EFFECT_ONLY'}<=set(t['tags'])
                               for t in r['ammo_tags']['ammo'])
                assert mgr['Salves'][a['stock']]*d.read(a['ammo'])['AffichageMunitionParSalve']==a['count']
    print('PASS: US/TW serializer, price, slots, equipment, uniforms, gear, ROC flag and infantry names')

def flag_pack(original,root):
    # Reuse the locally authored normal and long ROC flags. Build in a clean
    # subprocess so map and runtime module search paths remain independent.
    import subprocess,sys
    target=root/'flags.dat'
    subprocess.run([sys.executable,'-B','-c',
                    'import taipei,sys;from pathlib import Path;'
                    'taipei.textures(Path(sys.argv[1]),art=Path(sys.argv[2]),work=Path(sys.argv[3]),replace_nor=True)',
                    str(target),str(original),str(root)],check=True,cwd=ROOT/'campaign/tools')
    path=r'pc\texture\pack\commoncomponents.ppk'
    return path,Edat(target).get(path)
