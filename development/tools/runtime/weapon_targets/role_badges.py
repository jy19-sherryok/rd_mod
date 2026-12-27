"""Final, isolated Role / Prototype and identified-label pass for modern cards."""
from collections import Counter
import csv
import sys
from pathlib import Path
from airborne_ew.build_data import token, digest
from awacs.build_data import body
from fpv.build_data import Edat, MEMBER
from formats import dictionary, extend_dictionary
from equipment_polish.build_data import texture_entry
from weapon_targets.aps import APSEditor
from weapon_targets.wz8 import INTERFACE, ICONS
from fpv.deploy import GAME
from weapon_targets import role_art

PROTO = '9997715a192d1e00'   # Misc, NOT a thematic/deck specialization
# Airport cards are built in four native passes keyed by TypeUnitHintToken.
# Custom text belongs on the label. Changing this key hides a paid aircraft.
AIRPORT_HINTS = {'2deb4279ac5f0000', 'b5deddee02000000', 'cb12010000000000', 'cef2740000000000'}


def check_airport_hints(d):
    for uid in range(len(d.o)):
        if d.cls(uid) != 'TUniteAuSolDescriptor':
            continue
        mods = modules(d,uid)
        if 'AttacheAeroport' not in mods:
            continue
        selector = d.read(mods['TypeUnit']['ref'])
        variants = [selector['Default']] + [d.read(link['ref'])['Descriptor']
                    for link in selector.get('Selection',[]) if 'Descriptor' in d.read(link['ref'])]
        for variant in variants:
            hint = d.read(variant['ref'])['TypeUnitHintToken']
            assert hint in AIRPORT_HINTS, ('unlisted airport hint',uid,variant,hint)

# Existing interface_ingame keys. Private strings are added to the all-language unit dictionary.
STOCK = {
    'Infantry: Anti-Tank':'de026153192d1e00', 'Infantry: Fire Support':'5e374165b4780000',
    'Infantry: Anti-Aircraft':'cb026153192d1e00', 'Infantry: Engineer':'103645d853468b07',
    'Infantry: Commando':'99733565b4780000', 'Infantry: Reserve':'4f3359d355468b07',
    'Infantry: Light':'10365965b4780000', 'Recon: Infantry':'cdc36153192d1e00',
    'Command: Wheeled':'ced594d1e2010000', 'Fire Support':'d2036a5f57468b07',
    'Transport: Infantry Fighting Vehicle':'203495d1e2010000',
    'Transport: Armored Personal Carrier':'8db694d1e2010000',
    'Artillery: Anti-Ship':'93d4490f58468b07', 'Artillery: Howitzer':'a3c72d65b4780000',
    'Aircraft: Anti-Tank':'57b494d1e2010000','Aircraft: Air Superiority':'dad771d352468b07',
    'Aircraft: Anti-Ship':'93d471d352468b07','Aircraft: SEAD':'cef27450192d1e00',
    'Aircraft: Bomber':'cc95318f54468b07','Aircraft: Multirole':'dce459df55468b07',
    'Helicopter: Anti-Aircraft':'99f548cb52468b07','Helicopter: Gunship':'8f847d51192d1e00',
    'Helicopter: Anti-Tank':'99f548de52468b07','Helicopter: Anti-Ship':'93d4598f54468b07',
    'Ship: Escort':'de9231dd53468b07','Ship: Command':'1307395753468b07',
}
# Role, type hint, RTS silhouette, APP-06 main symbol. A blank sprite keeps its original binding.
RULES = {
    'FPV': ('UAV: FPV','FPV Drone','fpv','VT'),
    'PILOT': ('Infantry: FPV Operator','FPV Operator','pilot','pilot'),
    'UAV_ISR': ('UAV: Reconnaissance','Reconnaissance UAV','uas','UAV'),
    'UCAV': ('UAV: Combat','Combat UAV','uas','UCAV'),
    'LOITERING': ('UAV: Loitering Munition','Loitering Munition','uas','UCAV'),
    'AWACS': ('Aircraft: AWACS','Airborne Early Warning','aew','AEW'),
    'TRANSPORT_PLANE': ('Aircraft: Transport','Transport Aircraft','cargo','C'),
    'TANKER': ('Aircraft: Tanker','Aerial Refuelling Tanker','tanker','K'),
    'ISR_AIR': ('Aircraft: Reconnaissance','Reconnaissance Aircraft','cargo','R'),
    'EW_AIR': ('Aircraft: Electronic Warfare','Electronic Warfare Aircraft','jam','J'),
    'MARITIME_PATROL': ('Aircraft: Maritime Patrol','Maritime Patrol Aircraft','cargo','P'),
    'FIREFIGHTER': ('Aircraft: Firefighting','Firefighting Aircraft','cargo','C'),
    'FIGHTER': ('Aircraft: Air Superiority','Air Superiority Fighter','NATO_Air_Sup','F'),
    'SEAD': ('Aircraft: SEAD','SEAD Aircraft','NATO_SEAD','SEAD'),
    'ASHM': ('Aircraft: Anti-Ship','Anti-Ship Aircraft','NATO_Antiship','ASUW'),
    'AT': ('Aircraft: Anti-Tank','Anti-Tank Aircraft','NATO_CAS','A'),
    'STRIKE': ('Aircraft: Ground Attack','Ground Attack Aircraft','NATO_CAS','A'),
    'BOMBER': ('Aircraft: Bomber','Bomber','NATO_CAS','B'),
    'EW_GROUND': ('Vehicle: Electronic Warfare','Electronic Warfare Vehicle','NATO_Camion','EW'),
    'UGV': ('Vehicle: UGV','Unmanned Ground Vehicle','ugv','UGV'),
    'BALLISTIC': ('Missile: Ballistic','Ballistic Missile Launcher','bm','BM'),
    'CRUISE': ('Missile: Cruise','Cruise Missile Launcher','cm','CM'),
    'COAST': ('Artillery: Anti-Ship','Coastal Anti-Ship Missile Launcher','NATO_SSM_Vehic','SSM'),
    'TOWED': ('Artillery: Howitzer','Towed Howitzer','',''),
    'DESTROYER': ('Ship: Destroyer','Destroyer','dd','DD'),
    'CRUISER': ('Ship: Command','Cruiser','dd','CG'),
    'FRIGATE': ('Ship: Command','Frigate','Frigate','FF'),
    'CORVETTE': ('Ship: Escort','Corvette','Corvette','FS'),
    'LPD': ('Ship: Landing Ship','Landing Platform Dock','lpd','LPD'),
    'LST': ('Ship: Landing Ship','Landing Ship','lpd','LS'),
    'LC': ('Ship: Landing Craft','Landing Craft','lc','LC'),
    'AGI': ('Ship: Intelligence','Intelligence Collection Ship','agi','AGI'),
    'USV': ('Ship: USV','Unmanned Surface Vessel','usv','USV'),
    'ADV': ('MBT: Advanced','Advanced Tank','advanced','armor'),
    'NEXT': ('MBT: Next Generation','Next Generation Tank','next','armor'),
    'INF_AT': ('Infantry: Anti-Tank','Anti-Tank Team','NATO_AT_Infantry','infAT'),
    'INF_AA': ('Infantry: Anti-Aircraft','Anti-Aircraft Team','NATO_AA_SAM_Infantry',''),
    'INF_SUPPORT': ('Infantry: Fire Support','Fire Support Squad','NATO_Infantry',''),
    'ENGINEER': ('Infantry: Engineer','Engineers Squad','NATO_Flame_Infantry',''),
    'SF': ('Infantry: Commando','Commando Squad','NATO_Special_force',''),
    'RESERVE': ('Infantry: Reserve','Reserve Infantry','NATO_Infantry',''),
    'LIGHT': ('Infantry: Light','Light Infantry','NATO_Infantry',''),
    'SCOUT': ('Recon: Infantry','Recon Squad','NATO_Recon_Infantry',''),
    'WCV': ('Command: Wheeled','Wheeled Command Vehicle','NATO_Command_Vehicle',''),
    'FIRE_SUPPORT': ('Fire Support','Fire Support Vehicle','fsv','armor'),
    'APC': ('Transport: Armored Personal Carrier','Armored Personnel Carrier','NATO_Transport_APC',''),
    'IFV': ('Transport: Infantry Fighting Vehicle','Infantry Fighting Vehicle','NATO_Transport_IFV',''),
    'HEL_AA': ('Helicopter: Anti-Aircraft','Anti-Aircraft Helicopter','NATO_Attack_Helico',''),
    'HEL_AT': ('Helicopter: Anti-Tank','Anti-Tank Helicopter','NATO_Attack_Helico',''),
    'HEL_MARITIME': ('Helicopter: Anti-Ship','Maritime Helicopter','NATO_Antiship_Helico',''),
    'HEL_ATK': ('Helicopter: Gunship','Gunship Helicopter','NATO_Attack_Helico',''),
}
# Do not assign a ground vehicle's type to its launcher or a hull's role to its deck aircraft.
SPECIAL = {
    'TYPE 071':'LPD', 'TYPE 072':'LST', 'TYPE 726':'LC', 'ZUBR':'LC',
    'LCAC JMSDF':'LC','ROC LCU':'LC','TYPE 815A':'AGI','ORCA':'USV','ORCA UAV':'UAV_ISR',
    'ZTZ-100':'NEXT','ABRAMSX':'NEXT','M1A1HC [Landing]':'ADV','Type-100 SCV':'FIRE_SUPPORT',
    'SX250':'EW_GROUND','TYPE 12 SSM':'COAST','M777A2':'TOWED','E-7A':'AWACS',
    'F-47 CAP':'FIGHTER','B-21 RAIDER':'BOMBER','YY-20':'TANKER','F-15SE STRIKE':'STRIKE',
    'MH-60R':'HEL_MARITIME','AAV7 JGSDF':'APC','FANG KONG':'INF_AA',
    'QING FAN TAN':'INF_AT','HUOLI ZU':'INF_SUPPORT',
    'SAN ANTONIO':'LPD','YU SHAN':'LPD','TICONDEROGA':'CRUISER',
    'NMESIS':'COAST','HF-II':'COAST','HF-III':'COAST','Z-20 AA':'HEL_AA',
    'lijian 20':'SF','YUBEIYI':'RESERVE',"HOU BEI '10":'RESERVE','QING XING':'LIGHT',
    'WU ZHEN':'SCOUT','MQ-9 REAPER ISR':'UAV_ISR','ACV-30':'IFV',
    'M3A3 CFV':'','RIVERINE COMMAND':'',
}


def classify(name, role):
    if name in SPECIAL:
        return SPECIAL[name]
    if role in ('MBT','LT'):
        return 'ADV'
    if role in ('UAV_SMALL','SOF_TRANSPORT','ATTACKER','LANDING'):
        return dict(UAV_SMALL='UAV_ISR', SOF_TRANSPORT='TRANSPORT_PLANE',
                    ATTACKER='STRIKE', LANDING='LC')[role]
    if role in ('FIGHTER','STRIKE','MULTIROLE'):
        suffix = name.removesuffix(' LINK').split()[-1]
        return {'CAP':'FIGHTER','CAP+':'FIGHTER','ASM':'ASHM','ASHM':'ASHM','AT':'AT',
                'SEAD':'SEAD','2000-5EI':'FIGHTER'}.get(suffix, 'STRIKE')
    if role == 'HEAVY_MISSILE_TEL':
        return 'CRUISE' if name.startswith(('CJ-', 'MRC ')) else 'BALLISTIC'
    if role == 'MLRS' and name.endswith(('ATACMS','PRSM')):
        return 'BALLISTIC'
    if role == 'INF_SUPPORT':
        if 'FPV' in name: return 'PILOT'
        if 'GONG BING' in name or 'ENGINEERS' in name: return 'ENGINEER'
        if 'SNIPER' in name or name.startswith('JU JI'): return ''
    if role == 'COMMAND' and name.startswith(('ZBL-09','ZSL-10','M1130','ACV-C','CM-32')):
        return 'WCV'
    if role == 'HEL_ATK':
        return 'HEL_AT' if name.endswith(' AT') else 'HEL_ATK'
    return role if role in RULES else ''


def plan(d, report):
    cards = {c['unit']:c for k in ('china','strait') for c in report[k]['cards']}
    for c in report.get('lift',{}).get('cards',[]):
        if c['role']=='TRANSPORT_PLANE':
            cards[c['unit']]=c
        elif c['country']=='CHI':
            cards[c['unit']]=cards[c['donor']]
    deck = d.read(report['c625']['serializer'])
    ids = {m['ref'] for k in ('OtanUnitIds','PactUnitIds') for _,m in deck[k]
           if m['ref'] >= report['original_objects']}
    result = {}
    for i in sorted(ids | cards.keys()):
        row, c = d.read(i), cards.get(i,{})
        name = c.get('name',row.get('AliasName',''))
        result[i] = (name, classify(name,c.get('role','')))
    return result


def modules(d,i):
    return dict(d.read(i)['Modules'])


def company(d,i):
    return d.read(body(d,modules(d,i)['CompanyUnit']))['CompanyDescriptor']['ref']


def appearance(d,i):
    return d.read(body(d,modules(d,company(d,i))['Label']))


def type_info(d,i):
    return d.read(body(d,modules(d,i)['TypeUnit']))


def filename(style,key):
    # The active common interface pack already has an appendable ZT3A prefix.
    return 'GameData:/Assets/2D/Interface/Common/InterfaceWeaponsTexture/ZT3AZZZ_RD_ZZZ_ROLE_'+style+'_'+key.replace('/','_')+'.png'


def sprites():
    keys = {('RTS',v[2]) for v in RULES.values() if v[2] and v[2].islower()}
    keys |= {('NATO',v[3]) for v in RULES.values() if v[3]}
    return {texture_entry(filename(style,k)):role_art.encode(
        role_art.rts(k) if style=='RTS' else role_art.nato(k)) for style,k in sorted(keys)}


def patch(packed,report):
    e = APSEditor(packed)
    d = e.db
    labels, art, badges, rows = {}, {}, {}, []
    roster = plan(d,report)
    count = Counter()

    def word(key):
        k = token('unit-role/v1/'+key)
        labels[k] = key.encode('utf-16le')
        return k.hex()

    def copy(source, key, **fields):
        return e.patch(e.clone(source,'role/'+key),**fields)

    for i in range(len(d.o)):
        if d.cls(i)=='TWargameLabelModuleDescriptor':
            label = d.read(i)
            if label.get('NATOTextureName') and 'RTSTexture' in label:
                badges.setdefault(label['NATOTextureName'],label)

    def texture(style, key, src):
        if (style,key) not in art:
            path = filename(style,key)
            art[style,key] = e.ref(copy(src['ref'],style+'/'+key,FileName=path))
        return art[style,key]

    def badge(i,kind):
        comp = company(d,i)
        if comp in processed:
            assert processed[comp]==kind
            return
        processed[comp] = kind
        role, hint, rts, nato = RULES[kind]
        cm = modules(d,comp)
        src = cm['Label']['ref']
        label = appearance(d,i)
        fields = dict(HintToken=word(hint))
        if rts:
            if rts.islower():
                fields.update(RTSTexture=texture('RTS',rts,label['RTSTexture']),
                              NATOTextureName='RD_'+rts)
            else:
                template = badges[rts]
                fields.update({k:template[k] for k in ('RTSTexture','NATOTextureName','NATOTexture')})
        if nato:
            fields['NATOTexture'] = texture('NATO',nato,label['NATOTexture'])
        key = 'label/'+str(comp)
        if d.cls(src)=='TModuleSelector':
            new,_ = e.selector(src,key,**fields)
        else:
            new = copy(src,key,**fields)
        cm['Label'] = e.ref(new)
        e.patch(comp,Modules=list(cm.items()))

    processed = {}
    for i,(name,kind) in roster.items():
        unit = d.read(i)
        m = modules(d,i)
        before = type_info(d,i)
        filters = dict(before.get('Filters',[]))
        old = filters.get(1,[])
        fields = {}
        if kind:
            role, hint, _, _ = RULES[kind]
            filters[1] = [STOCK[role] if role in STOCK else word(role)]
            fields['TypeUnitHintToken'] = before['TypeUnitHintToken'] if 'AttacheAeroport' in m else word(hint)
            badge(i,kind)
            count[kind]+=1
        if len(filters.get(1,[])) != 1:
            raise ValueError((i,name,filters))
        proto = bool(unit.get('IsPrototype'))
        misc = filters.get(4,[])
        fixed = (PROTO in misc)!=proto
        if fixed:
            filters[4] = [x for x in misc if x!=PROTO] + ([PROTO] if proto else [])
        rows.append([i,name,kind,old[0] if old else '',filters[1][0],fixed])
        if not kind and not fixed: continue
        fields['Filters'] = list(filters.items())
        key = 'type/'+str(i)
        src = m['TypeUnit']['ref']
        sel,_ = e.selector(src,key,**fields)
        # Alternate context descriptors may be shared with retail or other units.
        if kind:
            links = list(d.read(src).get('Selection',[]))
            for j,link in enumerate(links):
                item = d.read(link['ref'])
                if 'Descriptor' not in item: continue
                alt = item['Descriptor']['ref']
                k = key+'/style'+str(j)
                op = {} if 'AttacheAeroport' in m else dict(TypeUnitHintToken=fields['TypeUnitHintToken'])
                if 'NameInMenuToken' in d.read(alt):
                    op['NameInMenuToken'] = unit['NameInMenuToken']
                links[j] = e.ref(copy(link['ref'],k+'/link',Descriptor=e.ref(copy(alt,k,**op))))
            if links: e.patch(sel,Selection=links)
        m['TypeUnit'] = e.ref(sel)
        e.patch(i,Modules=list(m.items()))

    # The live vessels and launchable drones have their own companies.
    landing = report['landing']
    for obj,kind in ((landing,'LPD'),(landing['lst'],'LST'),(landing['san'],'LPD'),
                     (landing['zubr'],'LC'),(landing['orca'],'USV')):
        badge(obj['ship'],kind)
    badge(landing['orca']['heli'],'UAV_ISR')
    for uid in report['fpv_units']:
        assert d.read(company(d,uid))['_ShortDatabaseName'].startswith('Descriptor_Company_RD_')
        badge(uid,'FPV')
    (data,db) = e.finish()
    check_airport_hints(db)
    info = dict(total=len(rows), rules=dict(count), roles_changed=sum(x[3]!=x[4] for x in rows),
                prototypes=sum(x[5] for x in rows), labels=len(labels), sprites=len(art),
                companies=len(processed))
    return data,db,info,labels,rows


def role_dictionaries():
    # The Role dropdown only looks in interface_ingame.dic. Unit hints use unites.dic.
    source = Edat(GAME/'Data/WarGame/PC/48574/ZZ_Win.dat')
    words = {token('unit-role/v1/'+s):s.encode('utf-16le')
             for s,_,_,_ in RULES.values() if s not in STOCK}
    return {k:extend_dictionary(source.get(k),words,{}) for k in source.entries
            if k.endswith(r'\localisation\interface_ingame.dic') and 'deprecated' not in k}


def build(stage,report):
    """Apply once, after the last gameplay pass. Preserve the clean input for replay."""
    assert 'role_badges' not in report
    archive = Edat(stage/'NDF_Win.dat')
    before = archive.get(MEMBER)
    payload,db,info,words,rows = patch(before,report)
    (stage/'before-roles.ndfbin').write_bytes(before)
    loc = Edat(stage/'ZZ_Win.dat')
    updated = {k:extend_dictionary(loc.get(k),words,{}) for k in loc.entries
               if k.endswith(r'\localisation\unites.dic')}
    assert len(updated)>=2
    layout = stage/'c625/cards.ppk'
    old = Edat(layout)
    folder = texture_entry(filename('RTS','fpv')).rpartition('\\')[0]
    anchor = max(k for k in old.entries if k.rpartition('\\')[0]==folder)
    resources = stage/'c625'/INTERFACE
    bank = Edat(resources)
    assert bank.get(ICONS)==layout.read_bytes()
    old.add_siblings(layout,anchor,sprites())
    check = Edat(layout)
    assert all(check.get(k)==old.get(k) for k in old.entries)
    bank.write(resources,{ICONS:layout.read_bytes()})
    archive.write(stage/'NDF_Win.dat',{MEMBER:payload})
    from importlib.util import module_from_spec, spec_from_file_location
    spec = spec_from_file_location('edat_create',Path(__file__).resolve().parents[2]/'maps/edat_create.py')
    creator = module_from_spec(spec)
    paths = sys.path[:]
    try:
        spec.loader.exec_module(creator)
    finally:
        sys.path[:] = paths
    members = {k:updated.get(k,loc.get(k)) for k in loc.entries}
    interface = role_dictionaries()
    assert len(interface)==len(updated) and not members.keys() & interface.keys()
    creator.create(stage/'ZZ_Win.dat',members | interface,stage/'ZZ_Win.dat')
    earlier = {company(db,i) for i in report['fpv_units'] if i < report['original_objects']}
    report['modified_original_objects'] = sorted(set(report['modified_original_objects']) | earlier)
    report['role_badges'] = info
    report['components'].append('role-badges')
    report['c625']['resources'][INTERFACE]['sha256'] = digest(resources)
    report.update(ndf_sha256=digest(stage/'NDF_Win.dat'),loc_sha256=digest(stage/'ZZ_Win.dat'))
    with (stage/'roles.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        out = csv.writer(fp)
        out.writerow(['ID','Unit','Rule','Old Role','New Role','Prototype fixed'])
        names = {v:k for k,v in STOCK.items()} | {k.hex():v.decode('utf-16le') for k,v in words.items()}
        for i,n,k,a,b,fixed in rows:
            out.writerow([i,n,k,names.get(a,a),names.get(b,b),fixed])
    print('Role and badge build',info)


def verify(stage,report,actual):
    before = (stage/'before-roles.ndfbin').read_bytes()
    expected,d,info,words,rows = patch(before,report)
    assert actual == expected and info == report['role_badges']
    old = APSEditor(before).db
    # Two launch-only mod companies predate the weapon-targets layer.
    earlier = {company(old,u) for u in report['fpv_units'] if u < report['original_objects']}
    assert earlier == {127440,133647}
    assert {i for i in range(report['original_objects']) if old.o[i]!=d.o[i]} == earlier
    for i,name,kind,_,role,_ in rows:
        new = type_info(d,i)
        filters = dict(new['Filters'])
        assert filters[1]==[role] and filters.get(4,[]).count(PROTO)==int(bool(d.read(i).get('IsPrototype')))
        assert new.get('TypeUnitValue')==type_info(old,i).get('TypeUnitValue')
        if kind:
            label = appearance(d,i)
            if 'AttacheAeroport' in modules(d,i):
                assert new['TypeUnitHintToken']==type_info(old,i)['TypeUnitHintToken']
            else:
                assert label['HintToken']==new['TypeUnitHintToken']
            assert words[bytes.fromhex(label['HintToken'])].decode('utf-16le')==RULES[kind][1]
            for style,art in zip(('RTS','NATO'),RULES[kind][2:]):
                if not art or (style=='RTS' and not art.islower()): continue
                ref = label[style+'Texture']['ref']
                assert d.read(ref)['FileName']==filename(style,art)
        if d.read(i).get('Factory')==9:
            assert kind==('NEXT' if name in ('ZTZ-100','ABRAMSX') else 'ADV')
    for i in range(len(old.o)):
        if old.o[i]==d.o[i]: continue
        a,b = old.read(i),d.read(i)
        assert {k for k in a.keys()|b.keys() if a.get(k)!=b.get(k)}=={'Modules'}
        aa,bb = modules(old,i),modules(d,i)
        diff = {k for k in aa.keys()|bb.keys() if aa.get(k)!=bb.get(k)}
        assert diff in ({'TypeUnit'},{'Label'}), (i,diff)
        if diff=={'Label'}:
            allowed = {'NATOTexture','RTSTexture','NATOTextureName','HintToken'}
            x,y = old.read(body(old,aa['Label'])),d.read(body(d,bb['Label']))
        else:
            allowed = {'Filters','TypeUnitHintToken'}
            x,y = type_info(old,i),type_info(d,i)
            f,g = (dict(u.get('Filters',[])) for u in (x,y))
            for k in f.keys()|g.keys():
                if k!=1:
                    assert [v for v in f.get(k,[]) if v!=PROTO]==[v for v in g.get(k,[]) if v!=PROTO]
        assert not {k for k in x.keys()|y.keys() if x.get(k)!=y.get(k)}-allowed
    local = Edat(stage/'ZZ_Win.dat')
    for key,raw in role_dictionaries().items():
        assert local.get(key)==raw
    langs = [dictionary(local.get(k)) for k in local.entries if k.endswith(r'\localisation\unites.dic')]
    assert langs and all(lang[k]==v for lang in langs for k,v in words.items())
    pack = Edat(stage/'c625/cards.ppk')
    assert Edat(stage/'c625'/INTERFACE).get(ICONS)==pack.data
    for key,raw in sprites().items():
        assert pack.get(key)==raw,key
    print('PASS: private labels, single Role, prototype, native role and gameplay isolation',info)
    return before
