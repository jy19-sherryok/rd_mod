"""Turn the editable Chinese draft into one card per loadout. Never write into the editor."""
import hashlib
import json

from airborne_ew.build_data import token, digest
from awacs.build_data import body
from fpv.build_data import ROOT, Edat
from formats import dictionary
from special_category.build import export_units
from weapon_targets.aps import APSEditor
from weapon_targets import chi_visuals
from weapon_targets.c625 import ICON, WORK, DIST, TEST_ONLY, ROSTER, baseline, appearance, mesh

MOD = ROOT/'development/mod/china_cards.json'
DRAFT = ROOT/'modern data/data/brainstorm.json'
AUDIT = ROOT/'modern data/model_audit/platform_audit.json'
PHOTOS = ROOT/'development/build/chi-source'
TEST = (20189, 126387, 126643, 126813, 127538, 128043, 128060, 128077, 133418, 133452, 133474)

# These private templates still supply APS/weapon data during the build.
# Remove their public entries only after allocating all production slots.
RETIRED = {
    983:126387, 984:126643, 985:126813,  # aircraft and armor probes
    986:127509, 987:127513, 988:127517, 989:127521, 990:127525, 991:127529, 992:127533,
    993:127538, 994:128043, 995:128060, 996:128077, 997:133418, 998:133452,
    999:133474, 1000:133489, 1001:133493, 1002:133497,
} if ROSTER=='wz8' else {}
# The airborne EW truck keeps the original SX250 EW label. YW-381 is retail again.
if RETIRED:
    TEST = ()
DISABLED = dict(ShowInMenu=[False]*5,MaxPacks=0,MaxDeployableAmount=[0]*5)


def retired_ids(report):
    if not RETIRED:
        return {}
    assert report['c625']['serializer_id']==1003
    return {**RETIRED,1003:report['c625']['unit']}


def menu_groups(d, cards, report):
    """Rank production and legacy additions ahead of retail without changing deck IDs."""
    fresh = {report["c625"]["unit"]}
    for section in ("china", "naval", "airdrop", "landing", "strait"):
        fresh.update(row["unit"] for row in report.get(section, {}).get("cards", []))
    ranks = {}
    for row in cards:
        uid = row["ref"]
        name = d.read(uid).get("ClassNameForDebug", "")
        ranks[uid] = 0 if uid in fresh else 1 if name.startswith(("Unit_RD_", "Unit_XJU9_")) else 2
    return ranks


def menu_order(d, cards, report):
    ranks = menu_groups(d, cards, report)
    return sorted(cards, key=lambda row: ranks[row["ref"]])


def menu_tokens(d, report):
    """The armory re-sorts by translated label. Give shared retail labels a private copy."""
    retired=set(retired_ids(report).values())
    rows = [x for x in d.read(report['c625']['catalog'])['PlayableUnits'] if x['ref'] not in retired]
    ranks = menu_groups(d, rows, report)
    names = {i: d.read(i)['NameInMenuToken'] for i in ranks}
    retail = {name for i, name in names.items() if ranks[i] == 2}
    return {i: (name, token('weapon-targets/menu/'+name).hex() if name in retail else name)
            for i, name in names.items() if ranks[i] < 2}


def private_menu_names(old, d, report):
    priority = menu_tokens(d, report)
    assert all(src == dst for src, dst in priority.values())
    retail = {d.read(row['ref'])['NameInMenuToken']
              for row in d.read(report['c625']['catalog'])['PlayableUnits']
              if row['ref'] not in priority}
    renamed = {}
    for uid, (_, dst) in priority.items():
        if uid >= len(old.o):
            continue
        src = old.read(uid)['NameInMenuToken']
        if src == dst:
            continue
        assert src in retail and token('weapon-targets/menu/'+src).hex() == dst
        if uid not in report['fpv_control']['operators']:
            assert {**old.read(uid), 'NameInMenuToken': dst} == d.read(uid)
        renamed[uid] = dst
    return renamed


def menu_name(value, modules):
    # Keep the armory sorting space outside the native inline icon.
    value = value.lstrip(' ').removeprefix('#command ').lstrip(' ')
    return (' #command ' if 'CommandManager' in modules else ' ') + value


def menu_labels(data, names, db):
    from formats import extend_dictionary
    lang = dictionary(data)
    add, replace = {}, {}
    for uid, (src, dst) in sorted(names.items(), key=lambda item: item[1]):
        key = bytes.fromhex(dst)
        value = lang[bytes.fromhex(src)].decode('utf-16le')
        text = menu_name(value, dict(db.read(uid)['Modules'])).encode('utf-16le')
        changes = replace if src == dst else add
        if changes.setdefault(key, text) != text:
            raise ValueError(f"Conflicting command status for shared menu token {dst}")
    return extend_dictionary(data, add, replace)


def retire_prototypes(editor, report):
    retired=retired_ids(report)
    if not retired:
        return
    d=editor.db
    serial,catalog=(report['c625'][k] for k in ('serializer','catalog'))
    ids=d.read(serial)['PactUnitIds']
    cards=d.read(catalog)['PlayableUnits']
    for slot,uid in retired.items():
        assert dict(ids)[slot]=={'ref':uid} and cards.count({'ref':uid})==1
        editor.patch(uid,**DISABLED)
    editor.patch(serial,PactUnitIds=[row for row in ids if row[0] not in retired])
    rows=[r for r in cards if r['ref'] not in retired.values()]
    editor.patch(catalog,PlayableUnits=menu_order(d,rows,report))
    # Earlier categories retain their identifiers and per-airframe upgrade links.
    for section in ('china','naval','airdrop','landing'):
        for row in report[section]['cards']:
            if d.cls(row['unit']) != 'TUniteDescriptor':  # FOB has no menu-position property.
                editor.patch(row['unit'],PositionInMenu=-1)
    editor.patch(report['c625']['unit'],PositionInMenu=-1)


EFFECTS = {'cluster':'CLU', 'airburst':'AB', 'smoke':'SMK', 'illumination':'ILLUM', 'firefighter':'FIRE'}
SPECIAL = {'预警':'AEW','电子战':'EW','打击FPV':'FPV','FPV':'FPV','灭火':'FIRE','工兵':'ENG'}
C625 = 'CHI_533584e55c'
DECK_TYPES = {'motorized':'5e767965e3000000','airborne':'0bb7685ed9380000'}
AIR_FACTORY = {'AIR':7, 'NAV':12, 'SPECIAL':14, 'AIRBORNE':15}
DRONES = ('GJ11','WZ8','WZ7')
SUPPORT_AIR = ('KJ2R','KJ500','KJ600','KJ3K','KQ200','Y9EW','Y9EL','AG600',
               'H6K','H6J','GJ2','BZK5','CH802','VTU')
FIGHTERS = ('J11B','J16','J16D','J15D','J15T','J35A')
PROPS = {'KJ500':4,'KJ600':2,'KQ200':4,'Y9EW':4,'Y9EL':4,'AG600':4,
         'GJ2':1,'BZK5':1,'CH802':1,'VTU':5}
MISSION_MESHES = (*DRONES,*SUPPORT_AIR,'GJ11AT','GJ11LB','Y20')
PYLON_MESHES = ('J36','JXDS',*FIGHTERS)
WINGS = (*PYLON_MESHES,*DRONES,*SUPPORT_AIR)
JET_MESHES = ('J10','J15','SU35','J35','J20R',*WINGS)
SHOWROOM_GEAR = {'J10':'GEAR10','J20R':'GEAR20',**{k:'LG'+k for k in (*WINGS,'GJ11AT','GJ11LB','Y20')}}


def photo_path(key):
    if key == 'wujing':
        from weapon_targets.wujing import ART
        return ART/'wujing.png'
    return PHOTOS/(key+('.png' if key=='y20' else '.jpg'))
WHEEL_ART = ('HQ16B','HQ16A','HQ16FE','HQ12')
OPEN_RACKS = {'HQ6A':2,'HQ12':4}
ENCLOSED = ('HQ16A','HQ16B','HQ16FE','HQ17','PGZ04')
FLEET = ('HQ9B','HQ9','HQ16B','HQ16A','HQ17','S400C','S300C','HQ16FE','HQ6A',
         'HQ7B','PGZ04','HQ12','DF17','CJ1K','EWV')
FPV_OPERATORS = frozenset(('WU ZHEN', 'FPV ZU'))
TRUCKS = ('EQ2102','MSLOG','MV3','SX2190','SX2300')
CARRIERS = ('Z89LOG','ZSD89','ZBD04A','ZBD86A','ZBL09','Z09REC','Z09CMD',
            'ZSL10','Z10CMD','ZSL92','ZSL92B','MSREC','MSAPC','MSCMD',
            'Z100','Z96','Z96A','Z96B','Z99','Z99B','ZTL11','ZTD05','ZBD04','ZBD05',
            'ZBD03','Z92FS','Z100FS','VN20','ZBD05A','PLZ05','PLZ05B','PLL09','PLZ89','PLZ07',
            'AFT10','AFT09','AFT8','MSAT','HQ17A','PGZ09','HQ11','PLL05','PCL181','PCL161',
            'PCL171','PPZ10','PCP001','PHL16','PHL03','PHL11','PHZ89','CJ100','CLAW','CH901',*FLEET)


def sources():
    if ROSTER=='wz8':
        from weapon_targets.wz8 import sources as inputs
        return inputs()
    if TEST_ONLY:
        return []
    spec = json.loads(MOD.read_bytes())
    files = [MOD, DRAFT, AUDIT] + [PHOTOS/(name+'.jpg') for name in spec['photos']]
    files.extend([ROOT/'development/tools/model_probe/prepare_chi_jets.py',WORK/'imports/shared/CHI/coastal.png'])
    files.append(ROOT/'development/tools/model_probe/prepare_cargo.py')
    files.extend(ROOT/'development/tools/model_probe'/name
                 for name in ('prepare_carriers.py','prepare_armor.py','prepare_support.py','vehicle_art.py',
                              'prepare_fleet.py','prepare_wings.py','prepare_air.py','prepare_rotary.py'))
    for key in (*TRUCKS,*CARRIERS):
        files.extend([WORK/'imports/chi-ground'/key/'cargo.fbx',
                      DIST.parent/f'assets/meshes/xju9_{key.lower()}_chi.fbx',
                      DIST.parent/f'source/units/XJU9_{key}_CHI.unit.wsd'])
    files.append(ROOT/'development/tools/model_probe/prepare_showroom.py')
    for key in (*JET_MESHES,*SHOWROOM_GEAR.values()):
        files.append(WORK/'imports/chi-jets'/(key+'_paint.png'))
    for key in (*JET_MESHES,*ROTOR_BLADES,*SHOWROOM_GEAR.values()):
        files.append(WORK/'imports/chi-jets'/(key+'.fbx'))
        files.append(DIST.parent/f'assets/meshes/xju9_{key.lower()}_chi.fbx')
        files.append(DIST.parent/f'source/units/XJU9_{key}_CHI.unit.wsd')
    return files+chi_visuals.files()


def plan():
    if ROSTER=='wz8':
        from weapon_targets.wz8 import plan as single
        return single()
    if TEST_ONLY:
        return {}, []
    return catalog()


def catalog():
    draft = json.loads(DRAFT.read_bytes())
    audit = json.loads(AUDIT.read_bytes())
    spec = json.loads(MOD.read_bytes())
    models = {c['id']:p for p in audit['platforms'] for c in p['cards'] if p['country']=='CHI'}
    weapons = {w['id']:w for w in draft['weapons']}
    cards = {}
    for u in draft['units']:
        if u['country']!='CHI':
            continue
        model = models.get(u['id'], {})
        for load in u['loadouts']:
            k = load['id']
            assert k not in cards and u['loadouts']
            tags = {SPECIAL[t] for t in u['tags'] if t in SPECIAL}
            slots = []
            mounts = load['slots']
            if k.endswith('_cluster_link'):
                # Two draft variations accidentally replace the cannon with
                # 564 bombs. Keep the sibling's stores and vary only its link.
                sibling, = [v for v in u['loadouts'] if v['id']==k.removesuffix('_link')]
                assert [weapons[s['weapon_id']]['retail_ammo_id'] for s in sibling['slots']]==[91538,84610,89905]
                assert sibling['magazines']==load['magazines']
                mounts = [dict(s, overrides={**s['overrides'],'datalink_enabled':n==1})
                          for n,s in enumerate(sibling['slots'])]
            for s in mounts:
                weapon = weapons[s['weapon_id']]
                f = {**weapon['fields'], **s['overrides']}
                if f.get('datalink_enabled'):
                    tags.add('LINK')
                if f.get('attack_profile') in ('top','top_attack'):
                    tags.add('TOP')
                if f.get('effect_kind') in EFFECTS:
                    tags.add(EFFECTS[f['effect_kind']])
                slots.append(dict(weapon=weapon['id'], name=weapon['name'], group=s['magazine'],
                                  link=bool(f.get('datalink_enabled')),
                                  stock=load['magazines'][s['magazine']], anchor=weapon['retail_ammo_id']))
            if u['branch']=='AIR' and k.endswith(('_cluster','_cluster_link')):
                # The ground rocket placeholder's attack profile isn't an aircraft ability.
                assert slots[1]['anchor']==84610 and slots[1]['stock']==4
                tags.discard('TOP')
                slots[1].update(anchor=93496,name='CLU')
            fields = dict(u['fields'])
            if fields['optics']>=170:
                tags.add('REC')
            if u['id']==C625:
                fields.update(ecm=40, year=2025, available_trained=0, available_hardened=3,
                              available_veteran=2, available_elite=0, packs=1)
                tags.update(('LINK','APS'))
            cards[k] = dict(platform=u['id'], id=k, title=u['base_name'], variant=load['name'],
                            main=u['planning_roster'], domain=u['domain'], branch=u['branch'],
                            role=u['class'], tags=sorted(tags), fields=fields, slots=slots,
                            smoke=4 if u['id']==C625 else u.get('active_smoke_count',0),
                            model=model.get('family'), availability=model.get('status','unreviewed'))
    assert len({c['platform'] for c in cards.values()})==150 and len(cards)==242
    # The pre-existing KJ-2000 demonstrator has no entry in the draft. Add the
    # production appearance at the end of the catalog, leaving TEST intact.
    support = cards['L_93c329208525']
    cards['L_e20000000abc'] = dict(support,platform='CHI_KJ2000',id='L_e20000000abc',
        title='KJ-2000',variant='预警',model='KJ-2000',fields=dict(support['fields']),
        tags=['AEW'],slots=[])
    selected = []
    for entry in spec['cards']:
        card = cards[entry['id']]
        assert entry['platform']==card['platform'] and 'donor' not in card
        assert entry['photo'] in spec['photos']
        card.update(entry)
        card['fields'].update(entry.get('tuning',{}))
        if entry.get('badges'):
            card['tags'] = sorted(set(card['tags'])|set(entry['badges']))
        if card['role']=='SCOUT_VEH':
            card['branch']='REC'
        if card['role']=='FPV':
            card['branch']='HEL'
        if card['role']=='MLRS':
            card['tags']=[t for t in card['tags'] if t!='TOP']
        if entry['donor'] in (20283,20287,20289):
            assert card['branch']=='NAV' and card['smoke']==16
            # Reserve is per turret in the engine, per ship in the draft.
            card['ship'] = {20289:[[0],[1,4],[3,5,6,7],[2]],20287:[[0],[1,3],[2,4]],20283:[[1]]}[entry['donor']]
            assert len(card['ship'])==len(card['slots'])
            for slot,group in zip(card['slots'],card['ship']):
                if len(group)==4:
                    slot['stock']=3040
        if entry.get('air')=='MISSION':
            assert len(card['slots'])<=1 and entry['donor']==127538
            if card['slots']:
                main, = card['slots']
                link = 'LINK' in card['tags']
                src, label = {89986:(89986,'CM-502KG'),
                              91867:(133466 if link else 91867,'LGB')}[main['anchor']]
                if 'store' in entry:
                    src = entry['store']
                    assert not link and src in (91432,133427)
                    label = 'HE' if src==91432 else 'FIRE'
                    if src==133427:
                        main['stock']=14
                main.update(source=src,label=label)
            else:
                assert 'LINK' not in card['tags']
        elif entry.get('air'):
            main, short = card['slots'][-2:]
            assert short['anchor']==89905 and short['stock']==2
            short.update(source=127437,label='PL-10')
            link = 'LINK' in card['tags']
            src, label = {91728:(127438,'PL-15'),89986:(89986,'CM-502KG'),
                          93496:(133466 if link else 93496,'CLU'),
                          91867:(133466 if link else 91867,'LGB'),
                          91700:(91700,'YJ-91'),89612:(89612,'YJ-83K')}[main['anchor']]
            assert not link or src in (89986,133466)
            main.update(source=src,label=label)
            if entry.get('mesh')=='SU35':
                short.update(source=93809,label='R-73M1')
                if src==127438:
                    main.update(source=93810,label='R-27R1')
            if len(card['slots'])==3:
                assert card['slots'][0]['anchor']==91538
                card['slots'][0].update(source=92828,label='CANNON',stock=150)
            if entry['air']=='EW':
                assert 'EW' in card['tags'] and len(card['slots'])==3
            elif src!=127438:
                card['role']='STRIKE'
        if 'gun' in entry:
            ap, he, hmg, *coax = card['slots']
            assert ap['group']==he['group']=='gun' and ap['stock']==he['stock']
            ap.update(name=entry['gun']+' AP',label=entry['gun'])
            he.update(name=entry['gun']+' HE',label=entry['gun'])
            hmg['label'] = entry.get('secondary','QJC-89')
            for slot in coax:
                slot['label'] = 'GPMG'
            if entry['donor']==126813 and entry.get('aps',True):
                card['tags'] = sorted(set(card['tags'])|{'APS'})
        if entry['donor']==20837:
            card['smoke'] = 0
            card['fields'].update(available_rookie=1,available_trained=0)
        if card['role'].startswith('INF') or entry['donor']==18883:
            for slot in card['slots']:
                slot['label'] = spec['infantry_labels'][str(slot['anchor'])]
        if 'layout' in entry:
            if 'select' in entry:
                slots = card['slots']
                card['slots'] = [slots[i] for i in entry['select']]
                card['omitted_slots'] = [s for i,s in enumerate(slots) if i not in entry['select']]
            for slot in entry.get('supplement',[]):
                card['slots'].append(dict(slot,link=False,weapon=None))
            for i,n in entry.get('stock',{}).items():
                card['slots'][int(i)]['stock']=n
            for idx, label in enumerate(entry['layout']):
                card['slots'][idx]['label'] = label
            if len(entry['layout'])<len(card['slots']):
                card['omitted_slots']=card['slots'][len(entry['layout']):]
                card['slots']=card['slots'][:len(entry['layout'])]
        selected.append(card)
    assert len(set(c['name'] for c in selected))==len(selected)
    for name, info in spec['photos'].items():
        if digest(PHOTOS/(name+'.jpg'))!=info['sha256']:
            raise ValueError('Photo changed: '+name)
    return cards, selected


FOOT_SPEED = {'reserve': 15, 'regular': 20, 'shock': 25, 'elite': 30}
MOUNTAIN = {'CHI_96666180fd'}  # SHANDI, all loadouts


def foot_speed(spec):
    # Use the draft class, not the donor's badge or available veterancy.
    kmh = FOOT_SPEED[spec['fields']['training']] + (5 if spec['platform'] in MOUNTAIN else 0)
    return kmh * 78.0  # UnitMovingType 1 has a different scale from vehicle movement.


def loadout_rows(selected):
    """Keep aircraft loadouts together within one tab, cheapest first."""
    groups = {}
    for c in selected:
        tab=c['branch']
        if c['domain'] not in ('air','heli') or c['role']=='FPV' or tab=='LOG':
            continue
        key=c.get('group',c['platform'])
        if tab=='SPECIAL' and c['role'] in ('AWACS','EW_AIR'):
            key=c['role']
        if tab=='HEL':
            model=c.get('name','').split(' ')[0]
            key={'Z-8G':'Z-8','Z-8L':'Z-8','Z-10A':'Z-10'}.get(model,model or c['platform'])
        groups.setdefault((tab,key),[]).append(c)
    return [[c['id'] for c in sorted(row,key=lambda c:c.get('price',0))]
            for row in groups.values() if len(row)>1]


def build(packed, report, labels, stage):
    cards, selected = plan()
    (stage/'chi-plan.json').write_text(json.dumps(cards,indent=2,ensure_ascii=False),encoding='utf8')
    e = APSEditor(packed)
    d, ref = e.db, e.ref
    base = report['c625']
    serial, catalog = base['serializer'], base['catalog']
    ids = list(d.read(serial)['PactUnitIds'])
    playable = list(d.read(catalog)['PlayableUnits'])
    free = iter(i for i in range(1,2048) if i not in dict(ids) and i!=1007)
    result = dict(cards=[], tests={}, link_guns=[], link_air=[], plan=digest(stage/'chi-plan.json'))
    report['china'] = result
    labels[bytes.fromhex(base['name_token'])] = '625E TEST'.encode('utf-16le')
    for uid in TEST:
        key = d.read(uid)['NameInMenuToken']
        assert sum(d.cls(i)=='TUniteAuSolDescriptor' and d.read(i).get('NameInMenuToken')==key
                   for i in range(len(d.o)))==1
        result['tests'][str(uid)] = key
    if TEST_ONLY:
        # Keep the existing object graph and exports byte-for-byte. Only
        # localisation gives these original units their TEST suffix.
        result['loadout_rows'] = []
        return packed, d
    for spec in selected:
        donor = spec['donor']
        u = d.read(donor)
        assert u['MotherCountry']=='CHI' and 'UpgradeRequire' not in u
        m = dict(u['Modules'])
        key = 'chi2030/'+spec['id']+'/'
        fields = spec['fields']
        def clone(src, label, **changes):
            return e.patch(e.clone(src,key+label),**changes)
        def module(src, label, **changes):
            if d.cls(src)=='TModuleSelector':
                return ref(e.selector(src,key+label,**changes)[0])
            return ref(clone(src,label,**changes))
        def label(suffix, value):
            t = token(key+suffix)
            assert t not in labels
            labels[t] = value.encode('utf-16le')
            return t.hex()
        name = label('name',spec['name'])
        radar = spec['branch']=='AA' and 'R' in spec['tags']
        symbol = spec.get('symbol',19618 if spec['role']=='SPAAG' else 19077) if radar else spec.get('symbol')
        if symbol:
            style = d.read(symbol)
            sm = dict(style['Modules'])
            m['TypeUnit'] = sm['TypeUnit']
        sid = spec['serializer_id'] if 'serializer_id' in spec else next(free)
        assert sid not in dict(ids)
        tag = 'CHI_'+spec['id'].upper()
        fob = donor==20837
        type_fields = {} if fob else dict(GenerateName=False)
        if spec.get('air') and spec['branch']=='NAV':
            filters = dict(d.read(body(d,m['TypeUnit']))['Filters'])
            filters[3] = d.read(20694)['UnitTypeTokens']
            type_fields['Filters'] = list(filters.items())
        infantry=ROSTER=='wz8' and 'GroupeCombat' in m
        if infantry:
            filters=dict(d.read(body(d,m['TypeUnit']))['Filters'])
            category_source={'LOG':18883, 'REC':18889}.get(spec['branch'],18880)
            filters[1]=dict(d.read(body(d,dict(d.read(category_source)['Modules'])['TypeUnit']))['Filters'])[1]
            if symbol:
                filters[3]=d.read(donor)['UnitTypeTokens']
            if 'deck_types' in spec:
                filters[3]=[DECK_TYPES[v] for v in spec['deck_types']]
            type_fields['Filters']=list(filters.items())
        if spec.get('ground') and spec.get('vehicle') in ('Z100FS','ZBD04A','ZBL09','MSAPC'):
            filters=dict(d.read(body(d,m['TypeUnit']))['Filters'])
            passengers = (18880,) if spec['vehicle']=='ZBD04A' else (18880,18881)
            if spec['vehicle']=='ZBL09':
                passengers=(18880,18881,18888,18889,18894)
            if spec['vehicle']=='MSAPC':
                passengers=(18880,18881,18883,18888,18889,18890,18894,133474,127509)
            filters[3]=list(dict.fromkeys(t for uid in passengers for t in d.read(uid)['UnitTypeTokens']))
            type_fields['Filters']=list(filters.items())
        if spec.get('vehicle') in ('ZBD03','ZSL10'):
            filters=dict(d.read(body(d,m['TypeUnit']))['Filters'])
            if spec['vehicle']=='ZBD03':
                filters[3]=list(dict.fromkeys([*u['UnitTypeTokens'],DECK_TYPES['airborne']]))
            else:
                filters[3]=[DECK_TYPES[v] for v in spec['deck_types']]
            type_fields['Filters']=list(filters.items())
        m['TypeUnit'] = module(m['TypeUnit']['ref'],'type',NameInMenuToken=name,**type_fields)
        cid = d.read(body(d,m['CompanyUnit']))['CompanyDescriptor']['ref']
        cm = dict(d.read(cid)['Modules'])
        if symbol:
            sc = d.read(body(d,sm['CompanyUnit']))['CompanyDescriptor']['ref']
            cm['Label'] = dict(d.read(sc)['Modules'])['Label']
        for k, link in cm.items():
            if 'CompanyName' in d.read(body(d,link)):
                cm[k] = module(link['ref'],'company/'+k,CompanyName=name)
        company = clone(cid,'company',Modules=list(cm.items()),ClassNameForDebug='Company_RD_'+tag,
                        _ShortDatabaseName='Descriptor_Company_RD_SPECIAL_'+tag)
        m['CompanyUnit'] = module(m['CompanyUnit']['ref'],'company-link',CompanyDescriptor=ref(company))
        is625 = spec['platform']==C625
        changes = {}
        if infantry:
            # LU ZHANDUI '90 owns both soldier LOD sets and their animation
            # table. Keep weapon control, identity and damage on the new squad.
            marines=dict(d.read(18881)['Modules'])['GroupeCombat']
            visual=d.read(body(d,marines))
            squad=clone(visual['BehaviourDescriptor']['ref'],'marine-formation',
                        NbSoldatInGroupeCombat=fields['squad_size'])
            from weapon_targets import riflemen
            pair=riflemen.visual(d,visual,spec,clone,ref)
            m['GroupeCombat']=module(marines['ref'],'marine-model',BehaviourDescriptor=ref(squad),GfxWeaponModels=pair)
            changes['Factory']=riflemen.FACTORIES[spec['branch']]
        if symbol:
            changes.update({k:style[k] for k in ('IconeType','Category','AcknowUnitType')})
        frame = spec.get('frame')
        rotor = spec['role'].startswith('HEL_') or donor==20478 or spec['role']=='FPV'
        if frame:
            if 'deck_types' in spec:
                changes['UnitTypeTokens'] = [DECK_TYPES[v] for v in spec['deck_types']]
            # Keep CHI names, company and deck filters. Use a coherent set of
            # native movement, art, turret, carriage and damage modules.
            donor_unit = d.read(frame)
            src = dict(donor_unit['Modules'])
            for k in ('WeaponManager','MouvementHandler','ApparenceModel','Damage',
                      'MissileCarriage','TurretSkeleton','Fuel','Position','CriticModule',
                      *(('HeliApparence','Cadavre') if rotor else ())):
                if k in src:
                    m[k]=src[k]
                else:
                    m.pop(k,None)
            if spec.get('vehicle')=='Z09CMD':
                # Keep the armed ASLAV frame, but track sector changes like
                # its same-radius command variant. Never edit the shared APC.
                position=dict(d.read(18709)['Modules'])['Position']
                cmd=d.read(body(d,position))
                assert cmd['MustUpdateZoneIndice'] and cmd['Radius']==d.read(body(d,m['Position']))['Radius']
                m['Position']=position
            changes.update(UnitMovingType=donor_unit['UnitMovingType'],IsPrototype=bool(fields['prototype']))
        cargo = spec['role']=='SUPPLY' and not fob
        if cargo and rotor:
            # Cargo uses transport art only. Retain the supply donor's unarmed role.
            # HUD prefers fuel over supply. Match the stock supply helicopter.
            for k in ('WeaponManager','MissileCarriage','TurretSkeleton','Fuel'):
                m.pop(k,None)
            assert 'WeaponManager' not in m and not spec['slots'] and fields['supply_capacity']>0
            m['Supply'] = module(m['Supply']['ref'],'supply',SupplyCapacity=float(fields['supply_capacity']))
            changes.update(AliasName=spec['name'],ProductionYear=fields['year'])
            stocks = []
        elif cargo:
            assert donor==19832 and 'WeaponManager' not in m and not spec['slots']
            other = d.read(spec['chassis'])
            src = dict(other['Modules'])
            m['ApparenceModel'] = src['ApparenceModel']
            m['Supply'] = module(m['Supply']['ref'],'supply',SupplyCapacity=float(fields['supply_capacity']))
            m['Damage'] = module(src['Damage']['ref'],'health',MaxDamages=float(fields['hp']),MaxHPForHUD=fields['hp'])
            m['MouvementHandler'] = module(src['MouvementHandler']['ref'],'drive',Maxspeed=fields['speed']*52.,
                                            SpeedBonusOnRoad=fields['road_speed']/fields['speed']-1.)
            changes.update(AliasName=spec['name'],ProductionYear=fields['year'],UnitMovingType=other['UnitMovingType'],
                           VitesseCombat=fields['combat_speed']*52.)
            stocks = []
        elif fob:
            assert 'Building' in m and 'WeaponManager' not in m and not spec['slots']
            m['Supply'] = module(m['Supply']['ref'],'supply',SupplyCapacity=float(fields['supply_capacity']))
            stocks = []
        else:
            wm = d.read(body(d,m['WeaponManager']))
            stocks = list(wm['Salves'])
            turrets = list(wm['TurretDescriptorList'])
            changes.update(AliasName=spec['name'],ProductionYear=fields['year'])
        if is625:
            if 'AB' in spec['tags']:
                gun = base['gun']
                # A separate airburst loadout retains the existing LINK rules.
                aid = clone(gun,'ab',Name=label('gun','625E AB'),AffichageMunitionParSalve=600,
                            RadiusSplashSuppressDamages=32.*520./7.)
                result['link_guns'].append(aid)
                row = next(a for a in report['interceptors'] if a['ammo']==gun)
                report['interceptors'].append(dict(row,ammo=aid))
                tr = turrets[0]['ref']
                mount, = d.read(tr)['MountedWeaponDescriptorList']
                mounted = clone(mount['ref'],'ab/mount',Ammunition=ref(aid))
                turrets[0] = ref(clone(tr,'ab/turret',MountedWeaponDescriptorList=[ref(mounted)]))
        elif spec.get('air'):
            assert 'AttacheAeroport' in m and not spec['smoke']
            changes['Factory'] = AIR_FACTORY[spec['branch']]
            if spec['branch']=='AIRBORNE':
                changes.update(ProductionYear=fields['year'],AliasName=spec['name'])
            if spec['branch']=='NAV':
                changes['UnitTypeTokens'] = d.read(20694)['UnitTypeTokens']
            mission = spec['air']=='MISSION'
            if mission and 'visual' in spec:
                art = dict(d.read(spec['visual'])['Modules'])
                for k in ('ApparenceModel','Cadavre'):
                    m[k] = art[k]
            if donor==20807 or (mission and 'visual' in spec):
                app = d.read(body(d,m['ApparenceModel']))
                dep = app['Depiction']['ref']
                template = d.read(dep)['DepictionTemplate']['ref']
                parts = d.read(template)['SubDepictions']
                kept = [p for p in parts if not any(d.read(p['ref']).get(k,'').lower().startswith('pilot')
                                                     for k in ('Anchor','IdName'))]
                visual_changes = dict(SubDepictions=kept)
                if mission and spec['slots']:
                    # Internal stores own their depiction. Suppress only the
                    # borrowed airframe's extra cosmetic bomb on release.
                    visual_changes['Actions'] = [[event,action] for event,action in d.read(template)['Actions']
                                                 if event[:2]!=['weapon_effet_tag3','tir']]
                clean = clone(template,'no-pilot',**visual_changes)
                carrier = clone(dep,'depiction',DepictionTemplate=ref(clean))
                m['ApparenceModel'] = module(m['ApparenceModel']['ref'],'appearance',Depiction=ref(carrier))
            changes.update(HitRollECMModifier=-fields['ecm']/100.)
            m['Visibility'] = module(m['Visibility']['ref'],'visibility',UnitStealthBonus=float(fields['stealth']))
            optics = dict(OpticalStrengthAltitude=float(fields['air_optics']))
            if mission:
                optics['SpecializedOpticalStrengths'] = [[6,float(fields['optics'])]]
                if ROSTER=='wz8':
                    from weapon_targets.wz8 import configure
                    configure(d,m,fields,changes,optics,module,clone)
                    if spec['role']!='EW_AIR':
                        turrets,stocks=[],[-1]*len(stocks)
                else:
                    m['Damage'] = module(m['Damage']['ref'],'health',MaxDamages=float(fields['hp']),MaxHPForHUD=fields['hp'])
                    m['MouvementHandler'] = module(m['MouvementHandler']['ref'],'flight',Maxspeed=fields['speed']*52.)
                if spec['role']=='EW_AIR':
                    # Keep one command slot and reuse the existing EW switch.
                    tr, = turrets
                    mount, = d.read(tr['ref'])['MountedWeaponDescriptorList']
                    switch = ref(clone(mount['ref'],'switch',Ammunition=ref(128069)))
                    turrets = [ref(clone(tr['ref'],'ew',MountedWeaponDescriptorList=[switch]))]
                elif spec['slots']:
                    # A single internal store. No fighter pylons or radar switch.
                    m['WeaponManager'] = dict(d.read(20613)['Modules'])['WeaponManager']
                    wm = d.read(body(d,m['WeaponManager']))
                    turrets, stocks = list(wm['TurretDescriptorList']), list(wm['Salves'])
            else:
                main, short = spec['slots'][-2:]
                cid_air = d.read(body(d,m['MissileCarriage']))['Connoisseur']['ref']
                infos = d.read(cid_air)['WeaponInfos']
                assert [d.read(i['ref'])['WeaponIndex'] for i in infos]==[2,3]
                pairs = [ref(clone(i['ref'],'store/'+str(n),Count=slot['stock'],
                                   MissileType=2 if slot['source'] in (91867,133466,93496) else 1))
                         for n,(i,slot) in enumerate(zip(infos,(short,main)))]
                carriage = clone(cid_air,'pylons',WeaponInfos=pairs)
                m['MissileCarriage'] = module(m['MissileCarriage']['ref'],'carriage',Connoisseur=ref(carriage))
            if spec.get('flight') and not mission:
                from weapon_targets.wz8 import configure
                configure(d,m,fields,changes,optics,module,clone)
            m['ScannerConfiguration'] = module(m['ScannerConfiguration']['ref'],'scanner',**optics)
        elif 'ship' in spec:
            assert u['UnitMovingType']==9 and u['Factory']==12
            changes.update(HitRollECMModifier=-fields['ecm']/100.)
            m['Damage'] = module(m['Damage']['ref'],'health',MaxDamages=float(fields['hp']),MaxHPForHUD=fields['hp'])
            if donor==20283:
                turrets = [turrets[1]]
            stocks = [-1]*len(stocks)
            mounts = {d.read(v['ref']).get('SalvoStockIndex',0):d.read(v['ref'])['Ammunition']['ref']
                      for t in turrets for v in d.read(t['ref'])['MountedWeaponDescriptorList']}
            assert set(mounts)=={idx for group in spec['ship'] for idx in group}
            for slot,group in zip(spec['slots'],spec['ship']):
                for idx in group:
                    size=d.read(mounts[idx])['AffichageMunitionParSalve']
                    stocks[idx],extra=divmod(slot['stock'],len(group)*size)
                    assert stocks[idx]>0 and extra==0
            if 'MissileCarriage' in m:
                con=d.read(body(d,m['MissileCarriage']))['Connoisseur']['ref']
                infos=d.read(con)['WeaponInfos']
                counts=[4,4]+([spec['slots'][3]['stock']] if donor==20289 else [])
                assert len(counts)==len(infos)
                racks=[ref(clone(v['ref'],'bay/'+str(i),Count=counts[i])) for i,v in enumerate(infos)]
                carriage=ref(clone(con,'bays',WeaponInfos=racks))
                m['MissileCarriage']=module(m['MissileCarriage']['ref'],'carriage',Connoisseur=carriage)
        elif rotor:
            assert frame and 'HeliApparence' in m and donor_unit['UnitMovingType']==6
            if spec['role']=='FPV':
                m['TypeUnit']=module(dict(donor_unit['Modules'])['TypeUnit']['ref'],'fpv-type',
                                     NameInMenuToken=name,GenerateName=False)
                changes['DeathExplosionAmmo']=donor_unit['DeathExplosionAmmo']
            changes.update(VitesseCombat=fields['speed']*52.,HitRollECMModifier=-fields['ecm']/100.)
            if spec.get('key'):
                from weapon_targets import z20
                z20.configure(spec,d,m,changes,module,clone,ref)
                if not cargo:
                    turrets=z20.stations(spec,d,turrets,clone,ref)
            else:
                m['MouvementHandler']=module(m['MouvementHandler']['ref'],'drive',Maxspeed=fields['speed']*52.)
                m['Damage']=module(m['Damage']['ref'],'health',MaxDamages=float(fields['hp']),MaxHPForHUD=fields['hp'])
                m['ScannerConfiguration']=module(m['ScannerConfiguration']['ref'],'scanner',
                    OpticalStrength=float(fields['optics']),OpticalStrengthAltitude=float(fields['air_optics']))
            dep=d.read(body(d,m['ApparenceModel']))['Depiction']['ref']
            tid=appearance(d,m['ApparenceModel'])
            parts=d.read(tid).get('SubDepictions',[])
            kept=[p for p in parts if not any(d.read(p['ref']).get(k,'').lower().startswith('pilot')
                                              for k in ('Anchor','IdName'))]
            if len(kept)!=len(parts):
                clean=clone(tid,'no-pilot',SubDepictions=kept)
                carrier=clone(dep,'depiction',DepictionTemplate=ref(clean))
                m['ApparenceModel']=module(m['ApparenceModel']['ref'],'appearance',Depiction=ref(carrier))
            if frame==20515:
                assert len(turrets)==3
                mixed=len(spec['slots'])==3
                if not mixed:
                    del turrets[1]
                    stocks[2]=-1
                cid_air=d.read(body(d,m['MissileCarriage']))['Connoisseur']['ref']
                rocket, missile=d.read(cid_air)['WeaponInfos']
                assert d.read(missile['ref'])['WeaponIndex']==3
                rack=clone(missile['ref'],'rack',WeaponIndex=3 if mixed else 2,Count=spec['slots'][0]['stock'])
                carriage=clone(cid_air,'pylons',WeaponInfos=[rocket,ref(rack)] if mixed else [ref(rack)])
                m['MissileCarriage']=module(m['MissileCarriage']['ref'],'carriage',Connoisseur=ref(carriage))
        elif 'gun' in spec or frame:
            if spec['role']=='LOITERING':
                stocks[:2]=[10,1]
            if spec['name'].startswith('ZTZ-96'):
                changes['IsPrototype']=False
            if donor==126813 and 'APS' not in spec['tags']:
                assert len(turrets)==3 and stocks[3]==4
                turrets=turrets[:2]
                stocks[3]=-1
                if spec.get('asset47')=='Z99':
                    from weapon_targets.armor import mounts as tank_mounts
                    turrets=tank_mounts(d,turrets,clone,ref,'Z99')
            speed = fields['speed']
            changes.update(VitesseCombat=fields['combat_speed']*52.,HitRollECMModifier=-fields['ecm']/100.)
            if not spec.get('ground'):
                m['MouvementHandler'] = module(m['MouvementHandler']['ref'],'drive',Maxspeed=speed*52.,
                                                SpeedBonusOnRoad=fields['road_speed']/speed-1.)
                m['ScannerConfiguration'] = module(m['ScannerConfiguration']['ref'],'scanner',
                                                   OpticalStrength=float(fields['optics']),
                                                   OpticalStrengthAltitude=float(fields['air_optics']))
            common = d.read(body(d,m['Damage']))['CommonDamageDescriptor']['ref']
            armor = d.read(common)['BlindageProperties']['ref']
            tiers = {d.read(i)['BaseBlindage']:i for i in range(len(d.o))
                     if d.cls(i)=='TArmorDescriptor' and 'BaseBlindage' in d.read(i)}
            sides = {f'ArmorDescriptor{k}':ref(tiers[4+fields['armor_'+k.lower()]])
                     for k in ('Front','Sides','Rear','Top')}
            private = clone(common,'health',BlindageProperties=ref(clone(armor,'armor',**sides)))
            m['Damage'] = module(m['Damage']['ref'],'damage',CommonDamageDescriptor=ref(private),
                                 MaxDamages=float(fields['hp']),MaxHPForHUD=fields['hp'])
            if spec.get('ground'):
                m['MouvementHandler']=module(m['MouvementHandler']['ref'],'ground-drive',
                    Maxspeed=speed*52.,SpeedBonusOnRoad=fields['road_speed']/speed-1.,
                    TempsDemiTour=float(fields['turn_time_s']),MaxAcceleration=float(fields['acceleration_raw']),
                    MaxDeceleration=float(fields['deceleration_raw']))
                m['ScannerConfiguration']=module(m['ScannerConfiguration']['ref'],'ground-scanner',
                    OpticalStrength=float(fields['optics']),OpticalStrengthAltitude=float(fields['air_optics']),
                    PorteeVision=fields['ground_vision_m']*520./7,SpecializedOpticalStrengths=[[6,float(fields['sea_optics'])]],
                    SpecializedDetections=[[4,fields['air_vision_m']*520./7],[6,fields['sea_vision_m']*520./7]])
            elif frame:
                m['Visibility']=module(m['Visibility']['ref'],'visibility',UnitStealthBonus=float(fields['stealth']))
        elif not fob and not cargo:
            assert spec['role'].startswith('INF') or donor==18883
            speed = foot_speed(spec)
            from weapon_targets import wujing
            hp = dict(MaxDamages=float(fields['hp']),MaxHPForHUD=fields['hp'])
            if spec['id']==wujing.ID:
                hp['CommonDamageDescriptor']=wujing.protection(e,m,clone)
            changes['VitesseCombat'] = speed
            for k, patch in (
                    ('MouvementHandler',dict(Maxspeed=speed)),
                    ('Damage',hp),
                    ('Visibility',dict(UnitStealthBonus=float(fields['stealth']))),
                    ('ScannerConfiguration',dict(OpticalStrength=float(fields['optics']),
                                                 OpticalStrengthAltitude=float(fields['air_optics'])))):
                m[k] = module(m[k]['ref'],k,**patch)
            slots = spec['slots']
            if 'deck_types' in spec:
                changes['UnitTypeTokens'] = [DECK_TYPES[v] for v in spec['deck_types']]
            if spec['id']==wujing.ID:
                turrets=wujing.stations(d,turrets,stocks,clone,ref)
            elif 'strike' in spec or donor==133474 and 'soldiers' in spec:
                turrets=riflemen.stations(spec,d,turrets,stocks,clone,ref)
            elif spec.get('passenger'):
                from weapon_targets import z20
                turrets=z20.passengers(spec,d,turrets,stocks,clone,ref)
            elif donor==18883:
                turrets = turrets[:1]
                stocks[2] = -1
            elif donor==133474:
                assert 'ENG' in spec['tags'] and stocks[0]==slots[1]['stock']
            elif spec['role']!='INFANTRY':
                # Preserve infantry graphics, native AA guidance and the
                # primary/secondary weapon ordering of the donor squad.
                tr = turrets[1]['ref']
                mount = d.read(tr)['MountedWeaponDescriptorList'][0]['ref']
                aid = slots[1]['anchor']
                if spec['role']=='INF_AA':
                    aid = 82738
                if spec['role']=='INF_AT' and donor==18894:
                    aid = 82769
                new_mount = clone(mount,'inf/mount',Ammunition=ref(aid))
                mounts = [ref(new_mount)]
                if donor==127509:
                    mounts.append(d.read(tr)['MountedWeaponDescriptorList'][1])
                turrets[1] = ref(clone(tr,'inf/turret',MountedWeaponDescriptorList=mounts))
        if spec.get('ground'):
            from weapon_targets import type100
            type100.configure(spec,d,m,changes,module)
            if spec.get('vehicle')=='MSAPC':
                changes['UnitTypeTokens']=filters[3]
            if spec.get('vehicle') in ('Z99A','Z99B'):
                from weapon_targets.armor import mounts as tank_mounts
                turrets=tank_mounts(d,turrets,clone,ref,spec['vehicle'])
            if spec.get('vehicle') in ('ZBL09','Z09CMD') or spec.get('pcl') or 'scout' in spec:
                from weapon_targets.road import stations
                turrets=stations(spec,d,turrets,stocks,clone,ref)
                if spec.get('vehicle')=='ZBL09':
                    changes['UnitTypeTokens']=filters[3]
            if spec['name']==type100.SCV:
                stocks[3]=spec['fpv']['carried']
            elif spec.get('vehicle')=='ZBD04A':
                from weapon_targets.zbd04a import station
                changes['UnitTypeTokens']=filters[3]
                turrets=station(d,turrets,clone,ref)
        if not fob and not cargo:
            empty = dict(HasMainSalvo=False,SalvoIsMainSalvo=[]) if ROSTER=='wz8' and not turrets else {}
            m['WeaponManager'] = module(m['WeaponManager']['ref'],'weapons',TurretDescriptorList=turrets,Salves=stocks,**empty)
        if spec['role']=='UGV' and 'UNMAN' in spec['tags']:
            changes['Factory']=14
        if spec.get('vehicle')=='ZBD03':
            changes['UnitTypeTokens']=filters[3]
        icon = ICON.replace('C625E',tag)
        texture = clone(u['TextureForInterface']['ref'],'portrait',FileName=icon)
        avail = [fields['available_'+level] for level in ('rookie','trained','hardened','veteran','elite')]
        preview = spec['role']=='FPV'
        if preview:
            avail = [0]*5
        elif 'FPV' in spec['tags'] and spec['role'].startswith('INF'):
            assert spec['name'] in FPV_OPERATORS and spec['role'].startswith('INF')
            avail = [0,0,6,4,0]
        # A CHI donor can still default to NATO (the M8 used by ZTQ-15).
        # The armory resolves UpgradeRequire inside the card's own side.
        uid = clone(donor,'unit',Nationalite=1,Modules=list(m.items()),NameInMenuToken=name,
                    ClassNameForDebug='Unit_RD_'+tag,_ShortDatabaseName='Descriptor_Unit_RD_SPECIAL_'+tag,
                    TextureForInterface=ref(texture),MaxPacks=0 if preview else fields['packs'],
                    MaxDeployableAmount=avail,ProductionPrice=([spec['price']]*len(u['ProductionPrice'])
                        if spec.get('air') or cargo or 'gun' in spec or frame or 'ship' in spec else [spec['price']]+u['ProductionPrice'][1:]),**changes)
        # Consume the old deck number without exporting it. Never shift later cards.
        if not preview:
            ids.append([sid,ref(uid)])
        playable.append(ref(uid))
        if spec['role']=='FPV':
            report['fpv_units'].append(uid)
        result['cards'].append(dict(id=spec['id'],unit=uid,company=company,source=tag,serializer_id=sid,
                                    name=spec['name'],name_token=name,icon=icon,photo=spec['photo'],
                                    donor=donor,role=spec['role'],tags=spec['tags'],price=spec['price'],stocks=stocks,
                                    armory_only=preview,smoke=spec['smoke']))
    byid = {c['id']:c['unit'] for c in result['cards']}
    result['loadout_rows'] = loadout_rows(selected)
    for row in result['loadout_rows']:
        for parent,child in zip(row,row[1:]):
            e.patch(byid[child],UpgradeRequire=ref(byid[parent]))
    e.patch(serial,PactUnitIds=ids)
    e.patch(catalog,PlayableUnits=playable)
    packed, after = e.finish()
    packed, after = arm_cards(packed, report, cards, labels)
    packed, after = jet_models(packed, result, cards)
    if ROSTER=='wz8':
        from weapon_targets import type100
        packed,after=vehicle_models(packed,result,cards)
        editor=APSEditor(packed)
        from weapon_targets import z20
        z20.recon(editor,report,cards)
        from weapon_targets.road import observer
        observer(editor,report,cards)
        type100.restore(editor)
        type100.fpv(editor,report,next(s for s in selected if s['name']==type100.SCV))
        packed,after=editor.finish()
        return export_units(packed,result['cards']), after
    packed, after = vehicle_models(packed, result, cards)
    packed, after = chi_visuals.apply(packed,result,cards)
    return export_units(packed,result['cards']), after


def rolling_art(d, key, template):
    ops = template['Operators']
    if key not in WHEEL_ART:
        return ops
    truck = d.read(appearance(d,dict(d.read(19664)['Modules'])['ApparenceModel']))
    def name(o):
        return d.read(o['ref']).get('OperatorId')
    wheels, = [o for o in truck['Operators'] if name(o)=='Wheels']
    assert sum(name(o)=='Tracks' for o in ops)==1
    return [wheels if name(o)=='Tracks' else o for o in ops]


def check_carriage(d, mods, art, data, *, original=None):
    con = d.read(body(d,mods['MissileCarriage']))['Connoisseur']
    info = d.read(con['ref'])
    if original is not None:
        # A covered vehicle has no external AA sockets. Its inventory lookup
        # must still resolve every station against the native descriptor.
        prior = d.read(body(d,original))['Connoisseur']
        assert info==d.read(prior['ref'])
        assert not art.get('SubDepictionGenerators')
        return
    assert info['MeshDescriptor']==mesh(d,art)
    generator, = art['SubDepictionGenerators']
    generator = d.read(generator['ref'])
    assert generator['MissileCarriageConnoisseur']==con
    expected = []
    for group,entry in enumerate(info['WeaponInfos'],1):
        row = d.read(entry['ref'])
        for n in range(1,row['Count']+1):
            anchor = f'AA_{group}_{n}'.encode()
            assert anchor in data and anchor+b'_geometry' not in data
            expected.append((row['WeaponIndex'],n))
    actual = [d.read(item['ref']) for item in generator['Missiles']]
    assert [(item['WeaponIndex'],item['MissileIndex']) for item in actual]==expected
    for item in actual:
        if 'Depiction' in item:
            visual = d.read(item['Depiction']['ref'])
            prop = d.read(visual['Selector']['ref']).get('PhysicalProperty')
            assert prop==f"tourelle{item['WeaponIndex']}_missile_{item['MissileIndex']}"


def store_visual(d,own,src,idx,n):
    """Each store must listen to its own visibility flag, including extra sockets."""
    prefix = f'store/{idx}/{n}'
    template = d.read(src)['Depiction']['ref']
    selector = d.read(template)['Selector']['ref']
    prop = f'tourelle{idx}_missile_{n}'
    extra = {}
    if d.read(selector)['PhysicalProperty']!=prop:
        visibility = own(selector,prefix+'/visibility',PhysicalProperty=prop)
        extra['Depiction'] = own(template,prefix+'/visual',Selector=visibility)
    return own(src,prefix,WeaponIndex=idx,MissileIndex=n,**extra)


def vehicle_models(packed, result, cards):
    """Retain each unit's movement and cosmetic graph, changing all six views together."""
    from fpv.build_data import MEMBER
    compiled = APSEditor(Edat(DIST/'131544/NDF_Win.dat').get(MEMBER)).db
    units = {compiled.read(i).get('ClassNameForDebug'):i for i in range(len(compiled.o))
             if compiled.cls(i)=='TUniteAuSolDescriptor'}
    e = APSEditor(packed)
    d, ref = e.db, e.ref
    installed = {}
    for c in result['cards']:
        spec = cards[c['id']]
        if spec.get('asset46'):continue
        kind = 'vehicle' if 'vehicle' in spec else 'truck'
        key = spec.get(kind)
        if not key:
            continue
        assert key in (CARRIERS if kind=='vehicle' else TRUCKS) or (ROSTER=='wz8' and key in ('PCL161L','Q15','Z99A'))
        mods = dict(d.read(c['unit'])['Modules'])
        app = (dict(d.read(19832)['Modules']) if kind=='truck' else mods)['ApparenceModel']
        if key in installed:
            # Loadout variants share the entire appearance only on an identical base.
            platform, previous, custom = installed[key]
            assert platform==spec['platform'] and previous==app, key
            mods['ApparenceModel'] = custom
            e.patch(c['unit'],Modules=list(mods.items()))
            c[kind] = key
            continue
        dep = d.read(body(d, app))['Depiction']['ref']
        template = appearance(d, app)
        original = d.read(template)
        generators = original.get('SubDepictionGenerators',[])
        assert len(generators)==int(key in OPEN_RACKS or key in ENCLOSED), key
        assert all(d.read(p['ref']).get('Anchor')=='Driver' for p in original.get('SubDepictions',[]))
        originals = original['DepictionAlternatives']
        name = 'XJU9_'+key+'_CHI'
        source = compiled.read(units['Unit_'+name])
        art = compiled.read(appearance(compiled,dict(source['Modules'])['ApparenceModel']))
        assert not art.get('SubDepictions') and not art.get('SubDepictionGenerators')
        def clone(i,part,**fields):
            return ref(e.patch(e.clone(i,'chi2030/ground/'+key+'/'+part),**fields))
        meshes, views = {}, []
        for before, after in zip(originals, art['DepictionAlternatives'], strict=True):
            a, b = d.read(before['ref']), compiled.read(after['ref'])
            path = compiled.read(b['MeshDescriptor']['ref'])['FileName']
            assert name in path and a['SelectorId']==b['SelectorId'], (name,path)
            if path not in meshes:
                meshes[path] = clone(a['MeshDescriptor']['ref'],path,FileName=path)
            views.append(clone(before['ref'],a['SelectorId'],MeshDescriptor=meshes[path]))
        assert len(meshes)==3 and len(views)==6
        high = next(iter(meshes.values()))
        extra = {}
        if ROSTER=='wz8':
            from weapon_targets import road,armor
            if key in ('Z99A','Z99B'):
                extra['Actions']=armor.actions(original,key)
            if key in road.KEYS:
                extra.update(road.visuals(e,mods,high,clone,original,key))
        if key=='Z100FS' and ROSTER=='wz8':
            from weapon_targets.type100 import stores
            extra['SubDepictionGenerators']=stores(e,mods,high,clone)
        if key in FLEET or key=='ZBD04A':
            extra['Operators'] = rolling_art(d,key,original)
            if 'TurretSkeleton' in mods:
                mods['TurretSkeleton'] = clone(mods['TurretSkeleton']['ref'],'skeleton',MeshDescriptor=high)
            if 'MissileCarriage' in mods:
                slot = mods['MissileCarriage']
                old = d.read(body(d,slot))['Connoisseur']
                # The engine resolves even unused carriage meshes on startup.
                # Only point it to a replacement with real external sockets.
                lookup = high if key in OPEN_RACKS else d.read(old['ref'])['MeshDescriptor']
                con = clone(old['ref'],'con',MeshDescriptor=lookup)
                mods['MissileCarriage'] = ref(e.selector(slot['ref'],'chi2030/ground/'+key+'/carriage',
                                                         Connoisseur=con)[0])
                if generators:
                    gen = generators[0]['ref']
                    assert d.read(gen)['MissileCarriageConnoisseur']==old
                    extra['SubDepictionGenerators'] = [] if key in ENCLOSED else [
                        clone(gen,'external',MissileCarriageConnoisseur=con)]
        clean = clone(template,'template',DepictionAlternatives=views,SubDepictions=[],**extra)
        carrier = clone(dep,'depiction',DepictionTemplate=clean)
        mods['ApparenceModel'] = clone(body(d,app),'app',Depiction=carrier)
        installed[key] = (spec['platform'],app,mods['ApparenceModel'])
        e.patch(c['unit'],Modules=list(mods.items()))
        c[kind] = key
    assert set(installed)==({'Z100','Z100FS','ZBD04A',*road.KEYS,*armor.KEYS,'MSLOG','MSAPC'} if ROSTER=='wz8' else set(TRUCKS+CARRIERS))
    if ROSTER=='wz8':
        from weapon_targets import chi46
        chi46.visuals(e,compiled,units,result,cards)
    return e.finish()


def jet_models(packed, result, cards):
    """Append shared appearances after registration so earlier skirmish decks keep their IDs."""
    from fpv.build_data import MEMBER
    compiled = APSEditor(Edat(DIST/'131544/NDF_Win.dat').get(MEMBER)).db
    units = {compiled.read(i).get('ClassNameForDebug'):i for i in range(len(compiled.o))
             if compiled.cls(i)=='TUniteAuSolDescriptor'}
    e = APSEditor(packed)
    d, ref = e.db, e.ref
    bind_transports(e,result,cards)
    models = {}
    for key in (tuple(c['mesh'] for c in cards.values() if 'mesh' in c and not c.get('flight')) if ROSTER=='wz8' else JET_MESHES):
        # Preserve the mission-specific action filter and internal stores.
        source = next(c['unit'] for c in result['cards'] if cards[c['id']].get('mesh')==key) if key in MISSION_MESHES else 126387
        app = dict(d.read(source)['Modules'])['ApparenceModel']
        dep = d.read(body(d,app))['Depiction']['ref']
        tid = appearance(d,app)
        name = 'XJU9_'+key+'_CHI'
        src = compiled.read(units['Unit_'+name])
        art = compiled.read(appearance(compiled,dict(src['Modules'])['ApparenceModel']))
        parts = [compiled.read(v['ref']) for v in art.get('SubDepictions',[])]
        assert any(p.get('IdName')=='Landing Gear' for p in parts)
        assert not any(p.get(k,'').lower().startswith('pilot') for k in ('Anchor','IdName') for p in parts)
        def clone(i,s,**changes):
            return ref(e.patch(e.clone(i,'chi2030/visual/'+name+'/'+s),**changes))
        meshes, views = {}, []
        # CN135's three compiled LODs have the same geometry. Keep one rigid
        # resource resident across distance and wreck selector transitions.
        stable = ROSTER=='wz8'
        high = compiled.read(mesh(compiled,art)['ref'])['FileName'] if stable else None
        for orig, new in zip(d.read(tid)['DepictionAlternatives'],art['DepictionAlternatives'],strict=True):
            a, b = d.read(orig['ref']), compiled.read(new['ref'])
            path = high or compiled.read(b['MeshDescriptor']['ref'])['FileName']
            assert name in path and a['SelectorId']==b['SelectorId']
            if path not in meshes:
                meshes[path] = clone(a['MeshDescriptor']['ref'],path,FileName=path)
            views.append(clone(orig['ref'],a['SelectorId'],MeshDescriptor=meshes[path]))
        assert len(meshes)==(1 if stable else 3)
        extra = {}
        if stable:
            extra['Actions'] = [[event,action] for event,action in d.read(tid)['Actions']
                                if not event[0].startswith('weapon_effet_')
                                and not (key in ('GJ11AT','GJ11LB','Y20') and event==['reactor'])]
        if key in SUPPORT_AIR or key in FIGHTERS or key in ('GJ11AT','GJ11LB','Y20','WZ7'):
            operators = [v for v in d.read(tid)['Operators'] if d.cls(v['ref']) in
                         ('TCosmeticSetToPoseOperatorDesc','TCosmeticMovementSoundOperatorDesc')]
            for n in range(1,PROPS.get(key,0)+1):
                bone = 'Prop'+str(n)
                operators.append(clone(59061,bone,OperatorId=bone,OperatedBone=bone,
                                       RPM=242 if n%2 else -242,WaitTimeInSeconds=0.))
            extra['Operators'] = operators
        if key in MISSION_MESHES and d.read(tid).get('SubDepictionGenerators'):
            extra['SubDepictionGenerators'] = []
        if key in SHOWROOM_GEAR:
            gear_name = 'XJU9_'+SHOWROOM_GEAR[key]+'_CHI'
            carrier_unit = compiled.read(units['Unit_'+gear_name])
            carrier_art = compiled.read(appearance(compiled,dict(carrier_unit['Modules'])['ApparenceModel']))
            gear_path = compiled.read(mesh(compiled,carrier_art)['ref'])['FileName']
            assert gear_name in gear_path
            part, = d.read(tid)['SubDepictions']
            part = part['ref']
            assert d.read(part)['IdName']=='Landing Gear'
            gear = d.read(part)['Depiction']['ref']
            show, hide = d.read(gear)['DepictionAlternatives']
            assert d.read(hide['ref'])=={'SelectorId':'none'}
            gear_mesh = clone(d.read(show['ref'])['MeshDescriptor']['ref'],'gear-mesh',FileName=gear_path)
            visible = clone(show['ref'],'show',MeshDescriptor=gear_mesh)
            choices = clone(gear,'gear',DepictionAlternatives=[visible,hide])
            extra['SubDepictions'] = [clone(part,'gear-slot',Depiction=choices)]
            if stable and key in ('GJ11AT','GJ11LB'):
                # Show the same mesh as the card's private projectile, but no
                # projectile events, inventory controller or gameplay entity.
                owner, = [c for c in result['cards'] if cards[c['id']].get('mesh')==key]
                equipped, = owner['equipment']
                projectile=d.read(equipped['ammo'])['MissileDescriptor']['ref']
                visual=dict(d.read(projectile)['Modules'])['ApparenceModel']
                asset=mesh(d,d.read(appearance(d,visual)))
                assert set(d.read(59727))=={'Anchor','Depiction'} and d.cls(59727)=='TSubDepiction'
                for n in (1,2):
                    model=clone(show['ref'],f'display-view-{n}',MeshDescriptor=asset)
                    display=clone(gear,f'display-{n}',DepictionAlternatives=[model,hide])
                    extra['SubDepictions'].append(clone(59727,f'display-slot-{n}',
                                                        Anchor=f'AA_1_{n}',Depiction=display))
        template = clone(tid,'template',DepictionAlternatives=views,**extra)
        carrier = clone(dep,'depiction',DepictionTemplate=template)
        models[key] = (clone(body(d,app),'app',Depiction=carrier),next(iter(meshes.values())),tid,dep,body(d,app),views,extra)
    for c in result['cards']:
        spec = cards[c['id']]
        key = spec.get('mesh')
        if not key or spec.get('flight'):
            continue
        c['mesh'] = key
        mods = dict(d.read(c['unit'])['Modules'])
        mods['ApparenceModel'], high, tid, dep, root, views, extra = models[key]
        if key in MISSION_MESHES:
            assert 'MissileCarriage' not in mods
            e.patch(c['unit'],Modules=list(mods.items()))
            continue
        con = d.read(body(d,mods['MissileCarriage']))['Connoisseur']['ref']
        e.patch(con,MeshDescriptor=high)
        if key in PYLON_MESHES:
            # Each loadout already has private inventory. Give its appearance
            # the matching generator, including stations 5 and 6 on CAP.
            def own(i,part,**changes):
                return ref(e.patch(e.clone(i,'chi2030/wings/'+c['id']+'/'+part),**changes))
            gen, = d.read(tid)['SubDepictionGenerators']
            gen = gen['ref']
            rounds = []
            for item in d.read(con)['WeaponInfos']:
                info = d.read(item['ref'])
                idx = info['WeaponIndex']
                group = [v for v in d.read(gen)['Missiles'] if d.read(v['ref'])['WeaponIndex']==idx]
                assert group and info['Count']<=6
                for n in range(1,info['Count']+1):
                    rounds.append(store_visual(d,own,group[(n-1)%len(group)]['ref'],idx,n))
            mounted = own(gen,'pylons',Missiles=rounds,MissileCarriageConnoisseur=ref(con))
            custom = own(tid,'template',DepictionAlternatives=views,SubDepictionGenerators=[mounted],**extra)
            carrier = own(dep,'body',DepictionTemplate=custom)
            mods['ApparenceModel'] = own(root,'art',Depiction=carrier)
        if key in ('J20R','J36'):
            # Cosmetic replacement only. Keep the existing flight and damage descriptors.
            assert c['donor']==126387
            e.patch(c['unit'],Modules=list(mods.items()))
            continue
        for module, fields in [('Damage',dict(MaxDamages=float(spec['fields']['hp']),MaxHPForHUD=spec['fields']['hp'])),
                               ('MouvementHandler',dict(Maxspeed=spec['fields']['speed']*52.))]:
            src = mods[module]['ref']
            mods[module] = ref(e.selector(src,'chi2030/'+c['id']+'/jet/'+module,**fields)[0])
        e.patch(c['unit'],Modules=list(mods.items()))
    if ROSTER!='wz8':
        rotary_models(e,compiled,units,result,cards)
    else:
        from weapon_targets import z20
        z20.visuals(e,compiled,units,result,cards)
        from weapon_targets import flight
        flight.visual(e,compiled,units,result,cards)
        rotary_models(e,compiled,units,result,cards)
    return e.finish()


ROTOR_BLADES = {'Z10H':(5,4),'Z19H':(4,9),'Z10AH':(5,4),'Z21H':(5,4),
                'Z20H':(5,4),'Z8G':(6,5),'Z8L':(6,5),'MI171':(5,3),'Z20F':(5,4),'Z18F':(6,5)}


def rotary_models(e,compiled,units,result,cards):
    """Use the Toolkit carrier only for its paths. Retain native helicopter animation."""
    d,ref = e.db,e.ref
    assets = {}
    for c in result['cards']:
        key = cards[c['id']].get('rotary')
        if not key:
            continue
        c['rotary'] = key
        mods = dict(d.read(c['unit'])['Modules'])
        root = body(d,mods['ApparenceModel'])
        dep = d.read(root)['Depiction']['ref']
        tid = appearance(d,mods['ApparenceModel'])
        art = d.read(tid)
        assert not art.get('SubDepictions') and 'HeliApparence' in mods
        def own(i,part,**changes):
            return ref(e.patch(e.clone(i,'chi2030/rotary/'+c['id']+'/'+part),**changes))
        if key == 'MI171':
            # Retain the transport's HMG firing events, but use the six Mi-8T
            # views and native rotor operators. The T has fixed firing sockets,
            # not the animated chin gun pivot of the preceding Mi-8P carrier.
            src = dict(d.read(20467)['Modules'])
            retail = d.read(appearance(d,src['ApparenceModel']))
            template = own(tid,'retail-8t',Operators=retail['Operators'],
                           DepictionAlternatives=retail['DepictionAlternatives'],SubDepictions=[])
            carrier = own(dep,'depiction',DepictionTemplate=template)
            mods['ApparenceModel'] = own(root,'art',Depiction=carrier)
            e.patch(c['unit'],Modules=list(mods.items()))
            assets[key] = None
            continue
        if key not in assets:
            name = 'XJU9_'+key+'_CHI'
            source = compiled.read(units['Unit_'+name])
            src = compiled.read(appearance(compiled,dict(source['Modules'])['ApparenceModel']))
            assert all(compiled.read(p['ref']).get('IdName')=='Landing Gear' for p in src.get('SubDepictions',[]))
            meshes,views = {},[]
            for orig,new in zip(art['DepictionAlternatives'],src['DepictionAlternatives'],strict=True):
                a,b = d.read(orig['ref']),compiled.read(new['ref'])
                path = compiled.read(b['MeshDescriptor']['ref'])['FileName']
                assert name in path and a['SelectorId']==b['SelectorId']
                if path not in meshes:
                    meshes[path] = own(a['MeshDescriptor']['ref'],path,FileName=path)
                views.append(own(orig['ref'],a['SelectorId'],MeshDescriptor=meshes[path]))
            assert len(meshes)==3
            rotors = [own(100172+i,'blade/'+str(i),NbBlade=n) for i,n in enumerate(ROTOR_BLADES[key])]
            motion = own(74534,'motion',RotorPack=own(89837,'pack',ListeRotor=rotors))
            assets[key] = (views,next(iter(meshes.values())),motion)
        views,high,motion = assets[key]
        ops = [motion if v['ref']==74534 else v for v in art['Operators']
               if 'WeaponManager' in mods or d.cls(v['ref'])!='TCosmeticTurretOperatorDesc']
        assert motion in ops
        updates = dict(Operators=ops,DepictionAlternatives=views)
        if 'MissileCarriage' in mods:
            old = mods['MissileCarriage']['ref']
            con = d.read(body(d,mods['MissileCarriage']))['Connoisseur']['ref']
            private = own(con,'inventory',MeshDescriptor=high)
            mods['MissileCarriage'] = ref(e.selector(old,'chi2030/rotary/'+c['id']+'/rack',Connoisseur=private)[0])
            gen, = art['SubDepictionGenerators']
            gen = gen['ref']
            # Pods stay closed. Individual stores have a private visibility
            # selector even when a shorter loadout changes the weapon index.
            rack = d.read(d.read(con)['WeaponInfos'][-1]['ref'])
            group = d.read(gen)['Missiles']
            assert rack['Count']<=len(group)
            items = [store_visual(d,own,group[i]['ref'],rack['WeaponIndex'],i+1) for i in range(rack['Count'])]
            updates['SubDepictionGenerators'] = [own(gen,'pylons',Missiles=items,MissileCarriageConnoisseur=private)]
        template = own(tid,'template',**updates)
        carrier = own(dep,'depiction',DepictionTemplate=template)
        mods['ApparenceModel'] = own(root,'art',Depiction=carrier)
        e.patch(c['unit'],Modules=list(mods.items()))
    assert set(assets)=={v['rotary'] for v in cards.values() if v.get('rotary')}


def check_rotary(d,mods,art,key,visual):
    if key=='MI171':
        def template(unit):
            return d.read(appearance(d,dict(d.read(unit)['Modules'])['ApparenceModel']))
        base=template(20467)
        assert not art.get('SubDepictions') and 'MissileCarriage' not in mods
        assert art['DepictionAlternatives']==base['DepictionAlternatives']
        assert art['Operators']==base['Operators'] and art['Actions']==template(20460)['Actions']
        return
    data = chi_visuals.cache(visual).read_bytes()
    assert not art.get('SubDepictions')
    names = [d.read(d.read(t['ref'])['MeshDescriptor']['ref'])['FileName'] for t in art['DepictionAlternatives']]
    assert len(names)==6 and len(set(names))==3 and all('XJU9_'+visual+'_CHI' in s for s in names)
    ops = art['Operators']
    motion, = [d.read(v['ref']) for v in ops if d.cls(v['ref'])=='TCosmeticRotorPortingDesc']
    blades = [d.read(v['ref']) for v in d.read(motion['RotorPack']['ref'])['ListeRotor']]
    for i,(n,blade) in enumerate(zip(ROTOR_BLADES[key],blades,strict=True)):
        assert blade==dict(d.read(100172+i),NbBlade=n)
        assert all(blade[k].encode() in data for k in ('BladesBoneName','RotorBoneName'))
    turn = [v for v in ops if d.cls(v['ref'])=='TCosmeticTurretOperatorDesc']
    assert bool(turn)==('WeaponManager' in mods and key not in ('Z20F','Z18F'))
    if turn:
        assert b'Tourelle_01' in data and b'Axe_Canon_01' in data
    if 'MissileCarriage' in mods:
        con = d.read(body(d,mods['MissileCarriage']))['Connoisseur']
        assert d.read(con['ref'])['MeshDescriptor']==mesh(d,art)
        infos = d.read(con['ref'])['WeaponInfos']
        gen, = [d.read(v['ref']) for v in art['SubDepictionGenerators']]
        assert gen['MissileCarriageConnoisseur']==con
        rack = d.read(infos[-1]['ref'])
        assert len(gen['Missiles'])==rack['Count']
        for i,v in enumerate(gen['Missiles'],1):
            it = d.read(v['ref'])
            assert it['WeaponIndex']==rack['WeaponIndex'] and it['MissileIndex']==i
            show = d.read(d.read(it['Depiction']['ref'])['Selector']['ref'])
            assert show['PhysicalProperty']==f"tourelle{rack['WeaponIndex']}_missile_{i}"
            assert f'AA_{len(infos)}_{i}'.encode() in data


def bind_transports(e,result,cards):
    """Attach new transport IDs only after all IDs exist, without editing retail squads."""
    d=e.db
    fleet={c['name']:e.ref(c['unit']) for c in result['cards'] if c['role'] in ('APC','IFV','HEL_TRN') or c['name']=='Type-100 SCV'}
    for c in result['cards']:
        if c['armory_only']:
            # A zero-size pack still occupies a row. Use the game's transport-only
            # filter on the display copy, with no valid passengers or spawn links.
            assert c['role']=='FPV'
            key = 'chi2030/'+c['id']+'/preview'
            m = dict(d.read(c['unit'])['Modules'])
            cm = dict(d.read(c['company'])['Modules'])
            donor = dict(d.read(20540)['Modules'])
            company = d.read(body(d,donor['CompanyUnit']))['CompanyDescriptor']['ref']
            m['Transporter'] = e.ref(e.selector(donor['Transporter']['ref'],key,Categories=[])[0])
            cm['TransporterCompany'] = dict(d.read(company)['Modules'])['TransporterCompany']
            cm['Label'] = e.ref(e.selector(cm['Label']['ref'],key+'/label',IsTransporter=True)[0])
            e.patch(c['unit'],Modules=list(m.items()))
            e.patch(c['company'],Modules=list(cm.items()))
            continue
        u=c['unit']
        m=dict(d.read(u)['Modules'])
        rides=cards[c['id']].get('rides')
        if rides is None and not (ROSTER=='wz8' and 'GroupeCombat' in m):
            continue
        # Only deck purchases use the allowlist. Preserve field boarding categories.
        base=body(d,m['Transportable'])
        choices=[fleet[k] for k in rides or []]
        private=e.clone(base,'chi2030/'+c['id']+'/transport')
        m['Transportable']=e.ref(e.patch(private,TransportListAvailableForSpawn=choices))
        e.patch(u,Modules=list(m.items()))


def arm_cards(packed, report, cards, labels):
    """Append per-card mounts after the unit pass to keep saved unit indices stable."""
    from math import gcd
    from weapon_targets import wujing
    e = APSEditor(packed)
    d = e.db
    tables = {k:{r['ammo']:r for r in report[k]} for k in ('ammunition','interceptors')}
    for card in report['china']['cards']:
        spec = cards[card['id']]
        vehicle = spec['platform']==C625
        if vehicle and 'AB' in spec['tags']:
            continue
        if card['donor'] in (19832,20837,133474,20478) and 'soldiers' not in spec:
            continue
        if spec['role']=='EW_GROUND' or ('ship' in spec and spec.get('asset47')!='JARI'):
            continue
        # The engine orders squad slots as rifle / AT / MG. Scout FPV
        # operators use the third slot for the existing controller payload.
        mapping = {0:1} if vehicle else {0:0,1:1}
        if spec.get('asset47')=='JARI':
            mapping={1:0}
        air = spec.get('air')
        if air:
            if air=='MISSION' and not spec['slots']:
                card['equipment'] = []
                continue
            mapping = {2:-1,3:-2}
            if len(spec['slots'])==3:
                mapping[0]=0
        tank = 'gun' in spec
        if tank:
            mapping = {0:0,1:2,2:3}
        if 'layout' in spec:
            mapping = {int(k):v for k,v in spec.get('mapping',{}).items()} or dict(enumerate(range(len(spec['slots']))))
        if spec['role']=='INFANTRY':
            mapping[1] = 2
            if 'FPV' not in spec['tags']:
                mapping[2] = 1
        if spec.get('passenger') and len(spec['slots'])==2:
            mapping={0:0,1:1}
        mid = body(d,dict(d.read(card['unit'])['Modules'])['WeaponManager'])
        turrets = d.read(mid)['TurretDescriptorList'].copy()
        key = 'chi2030/'+card['id']+'/private/'
        card['equipment'] = []
        indirect = spec['role'] in ('SPG','MORTAR')
        if indirect:
            card['stocks'] = [-1]*len(card['stocks'])
        for ti, tr in enumerate(turrets):
            old = d.read(tr['ref'])['MountedWeaponDescriptorList']
            mounts = list(old)
            for mi, m in enumerate(old):
                mount = d.read(m['ref'])
                idx = mount.get('SalvoStockIndex',0)
                aid = mount['Ammunition']['ref']
                mount_changes = {}
                if spec['role']=='FPV':
                    if aid!=(127468 if 'TOP' in spec['tags'] else 127470):
                        mounts[mi]=None
                    continue
                if spec['role']=='LOITERING':
                    if aid==85912:
                        mounts[mi]=None
                    continue
                if spec.get('pcl'):
                    assert ti==0 and idx==0
                    if mi==1:
                        aid=133437
                elif indirect:
                    # Stock SPGs normally share salvos between HE and smoke.
                    # Keep the UI group, isolate the command reserve and omit
                    # the donor's optional direct-fire mount.
                    if 'SmokeDescriptor' in d.read(aid):
                        if 'ILLUM' in spec['tags']:
                            reserve = idx+1
                            command = 133437
                            qty, extra = divmod(spec['slots'][1]['stock'],d.read(command)['AffichageMunitionParSalve'])
                            assert qty and not extra
                            card['stocks'][reserve] = qty
                            mounts[mi] = e.ref(e.patch(e.clone(m['ref'],key+'illum'),Ammunition=e.ref(command),
                                                      SalvoStockIndex=reserve))
                            continue
                        if 'SMK' not in spec['tags']:
                            mounts[mi] = None
                            continue
                        assert idx==0
                        idx = 1
                        mount_changes['SalvoStockIndex'] = idx
                    elif spec['role']=='SPG' and idx==1:
                        mounts[mi] = None
                        continue
                if idx not in mapping:
                    continue
                slot = spec['slots'][1 if tank and idx==0 and d.read(aid)['Arme']==3 else mapping[idx]]
                if spec.get('key')=='Z20AT' and idx==1 and mi==1:
                    slot=spec['slots'][3]
                if 'mount_slots' in spec:
                    slot=spec['slots'][spec['mount_slots'][mi]]
                if air:
                    aid = slot['source']
                    if aid in (127437,127438,93496,91432,133427):
                        # These two IDs are used by the existing AWACS and EW tables.
                        size = d.read(aid)['AffichageMunitionParSalve']
                        assert slot['stock']%size==0
                        card['stocks'][idx] = slot['stock']//size
                        if mount['Ammunition']['ref']!=aid:
                            mounts[mi] = e.ref(e.patch(e.clone(m['ref'],key+f'air/{ti}/{mi}'),Ammunition=e.ref(aid)))
                        continue
                if card['donor']==18882 and idx==1:
                    aid = 82693
                aid = spec.get('sources',{}).get(str(idx),aid)
                scv=spec.get('ground') and spec.get('vehicle')=='Z100FS'
                if scv and idx==0:
                    aid=89986
                src = d.read(aid)
                changes = {}
                if not vehicle:
                    # PCL uses the same stock index for two distinct commands.
                    name = token(key+str(idx)+('/flash' if spec.get('pcl') and mi==1 else ''))
                    labels[name] = slot['label'].encode('utf-16le')
                    changes['Name'] = name.hex()
                size = 600 if vehicle else gcd(slot['stock'],src['AffichageMunitionParSalve'])
                if spec['role'] in ('MLRS','HEAVY_MISSILE_TEL'):
                    changes['NbTirParSalves']=size
                if air and aid in (91867,133466):
                    # Both the direct and linked recipes can inherit SALH / FPV text.
                    text_source = d.read(93496 if slot['anchor']==93496 else 93993)
                    changes.update(Caliber=text_source['Caliber'],TypeName=d.read(91867)['TypeName'])
                    if slot['anchor']==93496:
                        changes['TypeArme']=text_source['TypeArme']
                if air and aid==133466:
                    changes['NbTirParSalves'] = size = 2
                    if slot['anchor']==93496:
                        payload=d.read(93496)
                        for field in ('Arme','IsSubAmmunition','PhysicalDamages','SuppressDamages',
                                      'RadiusSplashPhysicalDamages','RadiusSplashSuppressDamages','InterfaceWeaponTexture'):
                            changes[field]=payload[field]
                if tank and idx==0:
                    size = slot['stock']
                    changes['NbTirParSalves'] = size
                    if spec['gun'].startswith('125mm'):
                        changes['Caliber']=d.read(133549)['Caliber']
                    elif spec['gun'].startswith('105mm'):
                        changes['Caliber']=d.read(88654)['Caliber']
                if spec['role']=='SPAAG' and 'AB' in spec['tags'] and idx==0:
                    changes['RadiusSplashSuppressDamages'] = src['RadiusSplashSuppressDamages']*1.25
                changes['AffichageMunitionParSalve'] = size
                card['stocks'][idx] = slot['stock']//size
                path = key+f'{ti}/{mi}/'
                if spec['id']==wujing.ID:
                    wujing.tune(e,aid,path,changes,labels,token(key+'blank'))
                if 'draft_fields' in slot:
                    from weapon_targets.wz8 import tune_loadout
                    tune_loadout(e,src,path,slot,changes)
                    card['stocks'][idx] = slot['stock']//changes['AffichageMunitionParSalve']
                if spec.get('pcl'):
                    from weapon_targets.road import shell
                    shell(spec,mi,changes)
                    changes['Caliber']=d.read(82580)['Caliber']
                    card['stocks'][idx]=slot['stock']//changes['AffichageMunitionParSalve']
                elif spec.get('vehicle')=='Z09CMD' and idx==1:
                    changes.update(AffichageMunitionParSalve=1,NbTirParSalves=1)
                    card['stocks'][idx]=2
                elif 'ground_fields' in slot:
                    from weapon_targets import type100
                    type100.tune(e,src,path,slot,changes,aid,scv,idx,mount_changes)
                    card['stocks'][idx]=slot['stock']//changes['AffichageMunitionParSalve']
                    if scv and idx==0:
                        type100.missile(e,src,path,changes,slot['ground_fields'])
                if spec.get('vehicle') in ('Z09CMD','ZBL09') and idx==0:
                    changes['Caliber']=d.read(slot['anchor'])['Caliber']
                if spec.get('vehicle')=='ZBD04A' and idx==1:
                    changes['TempsEntreDeuxFx']=changes['TempsEntreDeuxTirs']
                    if slot['ground_fields']['damage_type']=='HEAT':
                        changes['FireTriggeringProbability']=0.
                if spec.get('asset46'):
                    from weapon_targets import chi46
                    chi46.apply_round(spec,slot,changes,src)
                    card['stocks'][idx]=slot['stock']//changes['AffichageMunitionParSalve']
                private = e.patch(e.clone(aid,path+'ammo'),**changes)
                if scv and idx==0:
                    mounts.append(type100.dual(e,report,slot,private,m['ref'],path,changes))
                if (spec.get('pcl') or spec['role'] in ('MLRS','HEAVY_MISSILE_TEL')) and 'LINK' in spec['tags']:
                    # Indirect fire has a shot proxy, no native seeker.
                    report['china'].setdefault('link_indirect',[]).append(private)
                if (air and idx==(2 if air=='MISSION' else 3) and 'LINK' in spec['tags']) or idx==spec.get('link_slot'):
                    report['china']['link_air'].append(dict(ammo=private,bomb=aid==133466))
                for table,rows in tables.items():
                    if aid in rows and not spec.get('cruise') and not spec.get('cruise_ground'):
                        row=dict(rows[aid],ammo=private)
                        if table=='ammunition' and 'MissileDescriptor' in changes:
                            row['missile']=changes['MissileDescriptor']['ref']
                        report[table].append(row)
                        if scv and idx==0:
                            report[table].append(dict(row,ammo=report['china']['hj10']['he']))
                if vehicle:
                    report['china']['link_guns'].append(private)
                mounts[mi] = e.ref(e.patch(e.clone(m['ref'],path+'mount'),Ammunition=e.ref(private),**mount_changes))
                card['equipment'].append(dict(ammo=private,source=aid,slot=idx,stock=slot['stock'],
                                              label=slot.get('label')))
            if mounts!=old:
                mounts = [m for m in mounts if m]
                assert mounts
                turrets[ti] = e.ref(e.patch(e.clone(tr['ref'],key+str(ti)),MountedWeaponDescriptorList=mounts))
        if spec.get('vehicle')=='Z100FS' and spec.get('ground'):
            type100.arrange(e,card,mid,turrets,key)
        else:
            e.patch(mid,TurretDescriptorList=turrets,Salves=card['stocks'])
    return e.finish()


def localize(data, labels, china):
    from formats import extend_dictionary
    loc = dictionary(data)
    replace = {}
    for key in china['tests'].values():
        t = bytes.fromhex(key)
        value = loc[t].decode('utf-16le')
        if 'TEST' not in value.upper():
            replace[t] = (value+' TEST').encode('utf-16le')
    return extend_dictionary(data,labels,replace)


def portraits(root, original, cards):
    from equipment_polish.build_data import draw_badge, texture_entry, decode
    from scenario import portrait
    from PIL import Image, ImageOps, ImageDraw, ImageFont
    added = {}
    for card in cards:
        custom = card.get('portrait')
        picture = ROOT/'development/build/ustw/cards'/(custom+'.png') if custom else photo_path(card['photo'])
        image = ImageOps.fit(Image.open(picture).convert('RGB'), (164,84),
                             method=Image.Resampling.LANCZOS,centering=(.5,.51))
        x = 0
        for badge in sorted([] if custom else card['tags'],key=lambda t:t!='LINK'):
            tile = image.copy()
            draw_badge(tile,badge)
            font = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',10)
            width = ImageDraw.Draw(tile).textbbox((0,0),badge,font=font)[2]+9
            assert x+width<=image.width
            image.paste(tile.crop((0,70,width,84)),(x,39 if card['role'].startswith('INF') else 70))
            x += width+1
        path = root/(card['source']+'.png')
        image.save(path)
        content = portrait(original,path,root/(card['source']+'-card.png'))
        decode(content).load()
        added[texture_entry(card['icon'])] = content
        card['texture_sha256'] = hashlib.sha256(content).hexdigest()
    return added


def registry(d, report, guid):
    lines = []
    reserve = report['china'].get('evac_reserve')
    ids = [reserve['ammo']] if reserve else []
    lines += [f'inline const std::array<Guid,{len(ids)}> evac_reserves{{{{',
              ','.join('Guid'+guid(i) for i in ids),'}};']
    for name, test in [('c625',lambda c:c['donor']==134901),
                       ('unman',lambda c:'UNMAN' in c['tags']),
                       ('zbl_command',lambda c:c['smoke']==6),
                       ('zbl_transport',lambda c:c['smoke']==3),
                       ('chi_land',lambda c:c['smoke']==8),
                       ('land_two',lambda c:c['smoke']==2 and not c.get('rotary')),
                       ('land_four',lambda c:c['smoke']==4 and c['donor']!=134901),
                       ('chi_heli',lambda c:c['smoke']==2 and c.get('rotary')),
                       ('chi_naval',lambda c:c['smoke']==16),
                       ('chi_ew',lambda c:c['role']=='EW_GROUND' or 'EW' in c['tags'] and c.get('vehicle')=='Z100FS'),
                       ('fpv_vehicle',lambda c:c.get('vehicle') and not c.get('armory_only') and 'FPV' in c['tags']),
                       ('chi_fpv',lambda c:c['role']=='FPV'),
                       ('chi_illum',lambda c:'ILLUM' in c['tags'] and (c['role'] in ('MORTAR','SPG') or c.get('vehicle')=='Z100FS')),
                       ('chi_engineer',lambda c:c['donor']==133474)]:
        ids = [c['unit'] for c in report['china']['cards']+report.get('strait',{}).get('cards',[]) if test(c)]
        if name in ('chi_land','zbl_command','zbl_transport','chi_heli'):
            sources=set(ids)
            ids.extend(c['unit'] for c in report['airdrop']['cards']
                       if 'production' in c and c['donor'] in sources)
        from weapon_targets import lift
        ids+=lift.copies(report,ids)
        if name=='chi_fpv' and 'drone' in report['china']:
            ids.append(report['china']['drone']['unit'])
        if name=='chi_fpv' and 'recon' in report['china']:
            ids.append(report['china']['recon']['unit'])
        if name=='c625':
            ids.append(report['c625']['unit'])
        lines += [f'inline const std::array<Guid,{len(ids)}> {name}_units{{{{',
                  ','.join('Guid'+guid(i) for i in ids),'}};']
    if 'drone' in report['china']:
        from weapon_targets.type100 import registry as ground_registry
        lines += ground_registry(report['china'],guid)
    from weapon_targets.road import registry as road_registry
    road_registry(lines,report['china'],guid)
    lines += ['inline bool matches(const void* id,const Guid& key){',
              '    const auto* p=static_cast<const unsigned char*>(id);',
              '    for(auto b:key)if(*p++!=b)return false;',
              '    return true;}']
    return lines


def operators(stage, d, report, guid):
    if TEST_ONLY:
        return
    aircraft_profiles(stage,d,report,guid)
    path = stage/'fpv_variants_data.h'
    lines = path.read_text().splitlines()
    rows = [s for s in lines if s.startswith('Operator{')]
    additions = []
    for card in report['china']['cards']:
        if 'FPV' not in card['tags'] or card['role']=='FPV':
            continue
        if card.get('vehicle') in ('Z100FS','Z100'):
            drone=report['china']['drone']
            additions.append('Operator{'+','.join(guid(i)[1:-1] for i in (card['unit'],drone['unit'],drone['company']))+',3},')
            continue
        assert card['name'] in FPV_OPERATORS and card['role'].startswith('INF')
        old = guid(card['donor'])[1:-1]
        row, = [s for s in rows if s.startswith('Operator{'+old+',')]
        additions.append(row.replace(old,guid(card['unit'])[1:-1],1))
    if 'recon' in report['china']:
        recon=report['china']['recon']
        for operator,index in [(recon['operator'],2),(recon['armed'],3)]:
            additions.append('Operator{'+','.join(guid(i)[1:-1] for i in (operator,recon['unit'],recon['company']))+f',{index}}},')
    for card in report.get('strait',{}).get('cards',[]):
        if card['code']=='US187':
            drone=next(c for c in report['strait']['cards'] if c['code']=='US181' and not c['index'])
            additions.append('Operator{'+','.join(guid(i)[1:-1] for i in (card['unit'],drone['unit'],drone['company']))+',2},')
    end = lines.index('}};')
    lines[end:end] = additions
    path.write_text(('\n'.join(lines)+'\n').replace(f'array<Operator,{len(rows)}>',
                                                   f'array<Operator,{len(rows)+len(additions)}>'))


def aircraft_profiles(stage,d,report,guid):
    from datalink.build_data import target_kind
    path = stage/'air_ew_data.h'
    lines = path.read_text().splitlines()
    original = [s for s in lines if s.startswith('Aircraft{')]
    extra = []
    for c in report['china']['cards']+report.get('strait',{}).get('cards',[]):
        if c['role']=='EW_AIR':
            old = guid(128060 if 'code' in c or c['donor']==127538 else c['donor'])
            row, = [s for s in original if s.startswith('Aircraft{'+old+',')]
            extra.append(row.replace(old,guid(c['unit']),1))
    end = lines.index('}};')
    lines[end:end] = extra
    path.write_text(('\n'.join(lines)+'\n').replace(f'array<Aircraft,{len(original)}>',
                                                   f'array<Aircraft,{len(original)+len(extra)}>'))
    path = stage/'awacs_data.h'
    lines = path.read_text().splitlines()
    start, = [i for i,s in enumerate(lines) if ' platforms{{' in s]
    end = lines.index('}};',start)
    added = []
    for c in report['china']['cards']+report.get('strait',{}).get('cards',[]):
        unit=d.read(c['unit'])
        kind=1 if 'AttacheAeroport' in dict(unit['Modules']) else {9:2,6:3,7:3}.get(unit.get('UnitMovingType'),0)
        provider=str(c['role']=='AWACS').lower()
        added.append('    Platform{'+guid(c['unit'])[1:-1]+','+str(kind)+','+provider+'},')
    lines[start]='inline const std::array<Platform,'+str(end-start-1+len(added))+'> platforms{{'
    lines[end:end]=added
    path.write_text('\n'.join(lines)+'\n')
    from weapon_targets.full_salvo import extend_awacs
    extend_awacs(stage,report['full_salvo'],guid)
    path = stage/'datalink_data.h'
    lines = path.read_text().splitlines()
    if 'blue' in report['bomb_fx']:
        lines.append('#define RD_NATIVE_LINK_TRAIL 1')
    index, = [i for i,s in enumerate(lines) if ' profiles{{' in s]
    original = lines[index].split(' profiles{{')[1][:-3]
    profiles = [original]
    for row in report['china']['link_air']:
        p = original.replace('ammunition',guid(row['ammo']))
        if not row['bomb']:
            p = p.replace('true','false')
        if row['ammo'] in report['china'].get('hj10',{}).values():
            p=p.replace('limits','{2,1,1}').replace('search_radius','78000.f').replace('search_cosine','0.70710678f')
        profiles.append(p)
    lines[index] = f'inline const std::array<Profile,{len(profiles)}> profiles'+'{{'+','.join(profiles)+'}};'
    first, = [i for i,s in enumerate(lines) if ' classes{{' in s]
    last = lines.index('}};',first)
    classes = {}
    for i in range(len(d.o)):
        if d.cls(i)=='TUniteAuSolDescriptor':
            kind = target_kind(d,d.read(i))
            if kind is not None:
                classes[d.read(i)['DescriptorId']] = 'TargetClass{'+guid(i)+','+str(kind)+'},'
    lines[first:last] = [f'inline const std::array<TargetClass,{len(classes)}> classes{{{{']+[
        classes[k] for k in sorted(classes)]
    path.write_text('\n'.join(lines)+'\n')


def verify_transports(d,cards,specs):
    names={c['unit']:c['name'] for c in cards}
    for c in cards:
        mods=dict(d.read(c['unit'])['Modules'])
        spec=specs[c['id']]
        if 'rides' not in spec and not (ROSTER=='wz8' and 'GroupeCombat' in mods):
            continue
        rider=d.read(body(d,mods['Transportable']))
        donor=dict(d.read(c['donor'])['Modules'])
        base=d.read(body(d,donor['Transportable']))
        choices=rider['TransportListAvailableForSpawn']
        assert [names[a['ref']] for a in choices]==spec.get('rides',[])
        assert rider==dict(base,TransportListAvailableForSpawn=choices)
        for option in choices:
            vehicle=dict(d.read(option['ref'])['Modules'])
            carrier=d.read(body(d,vehicle['Transporter']))
            assert set(carrier['Categories']).intersection(rider['Categories'])


def verify(d, report, stage, packed):
    from weapon_targets.shot_fx import paths
    from equipment_polish.build_data import texture_entry
    db = report['china']
    assert digest(stage/'chi-plan.json')==db['plan']
    cards = db['cards']
    if cards:
        verify_transports(d,cards,json.loads((stage/'chi-plan.json').read_bytes()))
    profiles = (stage/'datalink_data.h').read_text()
    assert ('#define RD_NATIVE_LINK_TRAIL 1' in profiles)==('blue' in report['bomb_fx'])
    if ROSTER=='wz8':
        from weapon_targets.wz8 import verify as check
        check(d,report,stage,packed)
        return
    if TEST_ONLY:
        original = baseline()
        assert not cards and not db['loadout_rows'] and not json.loads((stage/'chi-plan.json').read_bytes())
        assert report['ndf_sha256']==original['ndf_sha256']
        assert report['c625']['resources']==original['c625']['resources']
        assert db['tests']=={str(i):d.read(i)['NameInMenuToken'] for i in TEST}
        tokens = [*db['tests'].values(), report['c625']['name_token']]
        loc = Edat(stage/'ZZ_Win.dat')
        languages = [dictionary(loc.get(n)) for n in loc.entries if n.endswith(r'\localisation\unites.dic')]
        assert languages and all('TEST' in lang[bytes.fromhex(t)].decode('utf-16le').upper()
                                 for t in tokens for lang in languages)
        print('PASS: original TEST graph and five resource packs, no batch cards')
        return
    source = json.loads(MOD.read_bytes())['cards']
    assert [c['id'] for c in cards]==[c['id'] for c in source]
    exports = paths(packed,'EXPR')
    ppk = Edat(stage/'c625/cards.ppk')
    loc = Edat(stage/'ZZ_Win.dat')
    languages = [dictionary(loc.get(n)) for n in loc.entries if n.endswith(r'\localisation\unites.dic')]
    assert languages
    specs = {s['id']:s for s in plan()[1]}
    assert db['loadout_rows']==loadout_rows(specs.values())
    chi_visuals.verify(d,cards,specs)
    byid = {c['id']:c['unit'] for c in cards}
    parents = {b:byid[a] for row in db['loadout_rows'] for a,b in zip(row,row[1:])}
    guid = lambda i: '{{'+','.join(str(x) for x in bytes.fromhex(d.read(i)['DescriptorId']))+'}}'
    ew = (stage/'air_ew_data.h').read_text()
    awacs = (stage/'awacs_data.h').read_text()
    fire = (stage/'firefighter_data.h').read_text()
    for p in db['link_air']:
        assert 'Profile{'+guid(p['ammo'])+',' in profiles
    eligible = {c['name'] for c in cards if 'FPV' in c['tags'] and c['role']!='FPV'}
    assert eligible == FPV_OPERATORS
    operator_table = (stage/'fpv_variants_data.h').read_text()
    serial = dict(d.read(report['c625']['serializer'])['PactUnitIds'])
    showroom = d.read(report['c625']['catalog'])['PlayableUnits']
    for lang in languages:
        for t in [*db['tests'].values(), report['c625']['name_token']]:
            assert 'TEST' in lang[bytes.fromhex(t)].decode('utf-16le').upper()
    for c in cards:
        unit = d.read(c['unit'])
        parent = parents.get(c['id'])
        assert unit.get('UpgradeRequire')==({'ref':parent} if parent else None)
        if parent:
            assert all(unit.get(field)==d.read(parent).get(field) for field in ('Factory','PositionInMenu'))
        mods = dict(unit['Modules'])
        assert unit['MotherCountry']=='CHI' and unit['ProductionPrice'][0]==c['price']
        assert unit.get('Nationalite', 0) == 1, (c['name'], c['unit'], c['donor'])
        if 'GroupeCombat' in mods:
            drive = d.read(body(d, mods['MouvementHandler']))
            assert drive['UnitMovingType'] == 1
            assert unit['VitesseCombat'] == drive['Maxspeed'] == foot_speed(specs[c['id']])
            assert body(d, mods['MouvementHandler']) != body(d, dict(d.read(c['donor'])['Modules'])['MouvementHandler'])
        assert unit['NameInMenuToken']==d.read(body(d,mods['TypeUnit']))['NameInMenuToken']==c['name_token']
        displayed = report.get('strait',{}).get('chi_names',{}).get(c['name_token'], c['name'])
        from weapon_targets.ew_balance import display
        assert all(lang[bytes.fromhex(c['name_token'])].decode('utf-16le')==display(report,c['name_token'],menu_name(displayed, mods)) for lang in languages)
        assert d.read(body(d,mods['CompanyUnit']))['CompanyDescriptor']=={'ref':c['company']}
        if c['donor']==20837:
            assert 'Building' in mods and 'WeaponManager' not in mods and not c['smoke']
            assert d.read(body(d,mods['Supply']))['SupplyCapacity']==50000
            assert unit['MaxDeployableAmount']==[1,0,0,0,0]
        if c['donor']==18883:
            assert 'CommandManager' in mods
        manager = d.read(body(d,mods['WeaponManager'])) if c['stocks'] else {}
        assert manager.get('Salves',[])==c['stocks']
        mounted = {d.read(m['ref'])['Ammunition']['ref'] for t in manager['TurretDescriptorList']
                   for m in d.read(t['ref'])['MountedWeaponDescriptorList']} if manager else set()
        if 'ENG' in c['tags']:
            assert mounted=={133484} and c['stocks'][0]==5000
        spec = specs[c['id']]
        if spec.get('vehicle'):
            key=spec['vehicle']
            art=d.read(appearance(d,mods['ApparenceModel']))
            assert not art.get('SubDepictions')
            assert len(art.get('SubDepictionGenerators',[]))==int(key in OPEN_RACKS or key=='DF17')
            parent=spec.get('frame',spec.get('chassis',c['donor']))
            base=d.read(appearance(d,dict(d.read(parent)['Modules'])['ApparenceModel']))
            assert art['Operators']==rolling_art(d,key,base)
            views=[d.read(x['ref']) for x in art['DepictionAlternatives']]
            meshes=[d.read(v['MeshDescriptor']['ref'])['FileName'] for v in views]
            assert len(set(meshes))==3 and meshes[:3]==meshes[3:] and len(meshes)==6
            visual=chi_visuals.model(spec)
            assert all('XJU9_'+visual+'_CHI' in path for path in meshes)
            data=chi_visuals.cache(visual).read_bytes()
            assert b'Deformer' in data and b'Roue_Elev_' in data
            if key in FLEET:
                if 'TurretSkeleton' in mods:
                    assert d.read(mods['TurretSkeleton']['ref'])['MeshDescriptor']==mesh(d,art)
                if 'MissileCarriage' in mods:
                    original = None if key in OPEN_RACKS or key=='DF17' else dict(d.read(parent)['Modules'])['MissileCarriage']
                    check_carriage(d,mods,art,data,original=original)
                if key in OPEN_RACKS:
                    gen, = art['SubDepictionGenerators']
                    assert len(d.read(gen['ref'])['Missiles'])==OPEN_RACKS[key]
            for link in art['Operators']:
                op=d.read(link['ref'])
                if op.get('OperatorId')=='Tracks':
                    assert all(name in data for name in (b'chenille_d',b'chenille_g'))
                for axis in ('ZAxisNode','YAxisNode','OperatedBone'):
                    if axis in op:
                        assert op[axis].encode() in data
        if c['donor']==19832:
            assert not mounted and 'WeaponManager' not in mods and unit['Factory']==3
            assert d.read(body(d,mods['Supply']))['SupplyCapacity']==spec['fields']['supply_capacity']
            assert d.read(body(d,mods['Damage']))['MaxDamages']==spec['fields']['hp']
            if spec.get('truck'):
                art = d.read(appearance(d, mods['ApparenceModel']))
                assert not art.get('SubDepictions') and not art.get('SubDepictionGenerators')
                assert any(d.cls(x['ref'])=='TCosmeticWheelsOperatorDesc' for x in art['Operators'])
                views = [d.read(v['ref']) for v in art['DepictionAlternatives']]
                meshes = [d.read(v['MeshDescriptor']['ref'])['FileName'] for v in views]
                assert len(set(meshes))==3 and meshes[:3]==meshes[3:] and len(meshes)==6
                assert all('XJU9_'+spec['truck']+'_CHI' in path for path in meshes)
            elif not spec.get('vehicle'):
                assert mods['ApparenceModel']==dict(d.read(spec['chassis'])['Modules'])['ApparenceModel']
            assert d.read(body(d,mods['MouvementHandler']))['UnitMovingType']==unit['UnitMovingType']
        if spec.get('air'):
            assert 'AttacheAeroport' in mods and 'FlareModule' in mods
            assert unit['Factory']==AIR_FACTORY[spec['branch']]
            if spec['branch']=='NAV':
                assert unit['UnitTypeTokens']==d.read(20694)['UnitTypeTokens']
                assert dict(d.read(body(d,mods['TypeUnit']))['Filters'])[3]==unit['UnitTypeTokens']
            changed = c['donor']==20807 or bool(spec.get('mesh') or spec.get('visual'))
            assert (mods['ApparenceModel']!=dict(d.read(c['donor'])['Modules'])['ApparenceModel'])==changed
            app = d.read(body(d,mods['ApparenceModel']))
            tpl = d.read(d.read(app['Depiction']['ref'])['DepictionTemplate']['ref'])
            parts = [d.read(s['ref']) for s in tpl['SubDepictions']]
            assert not any(p.get(k,'').lower().startswith('pilot') for k in ('Anchor','IdName') for p in parts)
            gear, = [d.read(p['Depiction']['ref']) for p in parts if p.get('IdName')=='Landing Gear']
            assert d.read(gear['Selector']['ref'])['PhysicalProperty']=='InShowRoom'
            if spec.get('mesh') in SHOWROOM_GEAR:
                show, hide = [d.read(v['ref']) for v in gear['DepictionAlternatives']]
                assert show['SelectorId']=='high' and hide=={'SelectorId':'none'}
                expected_gear = 'XJU9_'+SHOWROOM_GEAR[spec['mesh']]+'_CHI'
                assert expected_gear in d.read(show['MeshDescriptor']['ref'])['FileName']
                fbx = (DIST.parent/'assets/meshes'/(expected_gear.lower()+'.fbx')).read_bytes()
                assert all(name in fbx for name in (b'Train_Avant',b'Train_Arriere'))
                assert len(parts)==1
            assert d.read(body(d,mods['MouvementHandler']))['LandingGearOutPhysicalPropertyName']=='InShowRoom'
            mission = spec['air']=='MISSION'
            if mission:
                assert 'MissileCarriage' not in mods
                if spec['slots'] and spec.get('visual'):
                    assert all(k[:2]!=['weapon_effet_tag3','tir'] for k,_ in tpl.get('Actions',[]))
                assert d.read(body(d,mods['ScannerConfiguration']))['SpecializedOpticalStrengths']==[[6,spec['fields']['optics']]]
                assert d.read(body(d,mods['Damage']))['MaxDamages']==spec['fields']['hp']
                assert d.read(body(d,mods['MouvementHandler']))['Maxspeed']==spec['fields']['speed']*52.
            else:
                info = d.read(d.read(body(d,mods['MissileCarriage']))['Connoisseur']['ref'])
                stores = [d.read(v['ref']) for v in info['WeaponInfos']]
                assert [v['Count'] for v in stores]==[s['stock'] for s in spec['slots'][-2:][::-1]]
            if spec.get('mesh'):
                if not mission:
                    assert info['MeshDescriptor']==mesh(d,tpl)
                if spec['mesh'] in SUPPORT_AIR or spec['mesh'] in FIGHTERS:
                    op = tpl['Operators']
                    assert not any(d.cls(v['ref'])=='TCosmeticHingeOperatorDesc' for v in op)
                    spins = [d.read(v['ref']) for v in op if d.cls(v['ref'])=='TCosmeticMvtCarouselOperatorDesc']
                    assert len(spins)==PROPS.get(spec['mesh'],0)
                    for n,spin in enumerate(spins,1):
                        assert spin['OperatedBone']==spin['OperatorId']=='Prop'+str(n)
                        assert abs(spin['RPM'])==242 and spin['WaitTimeInSeconds']==0.
                if spec['mesh'] in MISSION_MESHES:
                    assert mission and not tpl.get('SubDepictionGenerators')
                elif spec['mesh'] in PYLON_MESHES:
                    data=(DIST.parent/f"assets/meshes/xju9_{spec['mesh'].lower()}_chi.fbx").read_bytes()
                    check_carriage(d,mods,tpl,data)
                assert all('XJU9_'+spec['mesh']+'_CHI' in d.read(d.read(t['ref'])['MeshDescriptor']['ref'])['FileName']
                           for t in tpl['DepictionAlternatives'])
                if spec['mesh'] in ('J20R','J36'):
                    base = dict(d.read(126387)['Modules'])
                    assert all(mods[k]==base[k] for k in ('Damage','MouvementHandler'))
                else:
                    assert d.read(body(d,mods['Damage']))['MaxDamages']==spec['fields']['hp']
                    assert d.read(body(d,mods['MouvementHandler']))['Maxspeed']==spec['fields']['speed']*52.
            expected = {a['source']:a['ammo'] for a in c['equipment']}
            command = 128069 if spec['role']=='EW_AIR' else 127793
            assert mounted==({expected.get(s['source'],s['source']) for s in spec['slots']} or {command})
            assert 'Platform{'+guid(c['unit'])[1:-1]+',1,'+str(c['role']=='AWACS').lower()+'},' in awacs
            if 'store' in spec:
                aid=spec['store']
                assert c['stocks'][2]*d.read(aid)['AffichageMunitionParSalve']==spec['slots'][0]['stock']
                assert ('Bomb{'+guid(aid)+',' in fire)==('FIRE' in c['tags'])
            if 'CLU' in c['tags']:
                linked='LINK' in c['tags']
                aid=expected[133466] if linked else 93496
                row,=[a for a in report['ammunition'] if a['ammo']==aid]
                assert d.read(aid)['IsSubAmmunition'] and row['kind']==(7 if linked else 6)
                assert d.read(aid)['AffichageMunitionParSalve']*c['stocks'][3]==4
                if not linked:
                    assert row['missile']==report['bomb_fx']['groups']['BL755_Cluster']['proxy']
            assert bool(mounted.intersection(p['ammo'] for p in db['link_air']))==('LINK' in c['tags'])
            assert ('Aircraft{'+guid(c['unit'])+',' in ew)==('EW' in c['tags'])
        if 'ship' in spec:
            assert unit['UnitMovingType']==9 and unit['Factory']==12 and c['smoke']==16
            assert d.read(body(d,mods['Damage']))['MaxDamages']==spec['fields']['hp']
            assert 'Platform{'+guid(c['unit'])[1:-1]+',2,false},' in awacs
            actual={d.read(v['ref']).get('SalvoStockIndex',0):d.read(v['ref'])['Ammunition']['ref']
                    for t in manager['TurretDescriptorList'] for v in d.read(t['ref'])['MountedWeaponDescriptorList']}
            for slot,group in zip(spec['slots'],spec['ship']):
                assert sum(c['stocks'][i]*d.read(actual[i])['AffichageMunitionParSalve'] for i in group)==slot['stock']
            if c['donor']==20289:
                assert any(a['ammo']==actual[2] and a['group']=='SHIP_AA' for a in report['interceptors'])
        if c['role']=='FPV':
            assert 'Operator{'+guid(c['unit'])[1:-1]+',' not in operator_table
            assert c['armory_only'] and not unit['MaxPacks'] and not any(unit['MaxDeployableAmount'])
            assert c['serializer_id'] not in serial and {'ref':c['unit']} not in serial.values()
            assert {'ref':c['unit']} in showroom and all(unit['ShowInMenu'])
            assert not d.read(body(d,mods['Transporter'])).get('Categories')
            cm = dict(d.read(c['company'])['Modules'])
            assert 'TransporterCompany' in cm and d.read(body(d,cm['Label']))['IsTransporter']
            assert mounted=={127468 if 'TOP' in c['tags'] else 127470}
            assert c['unit'] in report['fpv_units'] and d.read(body(d,mods['TypeUnit']))['TypeUnitValue']==38
        elif 'FPV' in c['tags']:
            assert 'Operator{'+guid(c['unit'])[1:-1]+',' in operator_table
            assert 127476 in mounted and c['stocks'][2]>0
        if c['role']=='LOITERING':
            assert mounted=={81287,report['loitering']['ammo']} and c['stocks'][1]==1
        if c['role']=='EW_GROUND':
            assert mounted=={127793} and unit['Factory']==14
        if c['role'] in ('MBT','LT'):
            guns = [a for a in c['equipment'] if a['slot']==0]
            assert len(guns)==2 and len({a['label'] for a in guns})==1
            assert c['stocks'][0]==1 and sum(d.read(a['ammo'])['Arme']==3 for a in guns)==1
            if 'APS' in c['tags']:
                assert report['aps']['ammo'] in mounted and c['stocks'][3]==4
            else:
                assert report['aps']['ammo'] not in mounted
            if not spec.get('vehicle'):
                assert mods['ApparenceModel']==dict(d.read(spec.get('frame',c['donor']))['Modules'])['ApparenceModel']
            if spec['name'].startswith('ZTZ-96'):
                assert not unit.get('IsPrototype')
            for a in guns:
                calib = 133549 if spec['gun'].startswith('125mm') else 88654
                assert d.read(a['ammo'])['Caliber']==d.read(calib)['Caliber']
        if spec.get('frame'):
            src=dict(d.read(spec['frame'])['Modules'])
            if 'HeliApparence' in mods:
                art=d.read(appearance(d,mods['ApparenceModel']))
                base=d.read(appearance(d,src['ApparenceModel']))
                if spec.get('rotary'):
                    assert c['rotary']==spec['rotary']
                    check_rotary(d,mods,art,c['rotary'],chi_visuals.model(spec))
                else:
                    assert art['DepictionAlternatives']==base['DepictionAlternatives']
                assert mods['HeliApparence']==src['HeliApparence']
                assert not any(d.read(p['ref']).get(k,'').lower().startswith('pilot')
                               for p in art.get('SubDepictions',[]) for k in ('Anchor','IdName'))
                if c['donor']==20478:
                    assert not mounted and 'WeaponManager' not in mods and 'Fuel' not in mods
                    assert d.read(body(d,mods['Supply']))['SupplyCapacity']==spec['fields']['supply_capacity']>0
                if spec['frame']==20515:
                    rack=d.read(body(d,mods['MissileCarriage']))['Connoisseur']['ref']
                    infos=[d.read(i['ref']) for i in d.read(rack)['WeaponInfos']]
                    assert [i['WeaponIndex'] for i in infos]==list(range(2,len(spec['slots'])+1))
                    assert infos[-1]['Count']==spec['slots'][0]['stock']
            elif spec.get('vehicle'):
                for k in ('TurretSkeleton','MissileCarriage'):
                    if spec['vehicle']=='DF17' and k=='MissileCarriage':
                        assert k in mods and k not in src
                        continue
                    assert (k in mods)==(k in src)
                    if k in mods:
                        assert spec['vehicle'] in FLEET and mods[k]!=src[k]
            else:
                assert all(src.get(k)==mods.get(k) for k in ('ApparenceModel','TurretSkeleton','MissileCarriage'))
            assert unit['UnitMovingType']==d.read(body(d,mods['MouvementHandler']))['UnitMovingType']
            assert ('CommandManager' in mods)==(spec['role']=='COMMAND')
            assert unit['Factory']=={'REC':10,'AA':13,'SUP':13,'LOG':3,'VHC':8,'TNK':9,'HEL':11,'NAV':12,'SPECIAL':14}[spec['branch']]
            if 'R' in c['tags']:
                flak = spec['role']=='SPAAG'
                group = 'RADAR_GUN' if flak else 'RADAR_AA'
                assert any(a['ammo'] in mounted and a['group']==group for a in report['interceptors'])
                company = dict(d.read(c['company'])['Modules'])
                expected = 'NATO_AA_Flak_Vehicle_RAD' if flak else 'NATO_AA_SAM_Vehicle_RAD'
                assert d.read(body(d,company['Label']))['NATOTextureName']==expected
                assert unit['IconeType']==3 and unit['Category']==5
        if 'layout' in spec and c['role']!='EW_GROUND':
            commands = {133437} if c['role']=='MORTAR' else set()
            assert mounted=={a['ammo'] for a in c['equipment']}|commands
            assert {a['label'] for a in c['equipment']}|({'ILLUM'} if commands else set())==set(spec['layout'])
            if c['role'] in ('SPG','MORTAR'):
                actual = {d.read(x['ref'])['Ammunition']['ref']:d.read(x['ref']).get('SalvoStockIndex',0)
                          for t in manager['TurretDescriptorList'] for x in d.read(t['ref'])['MountedWeaponDescriptorList']}
                assert len(set(actual.values()))==len(spec['slots'])==len(actual)
                assert all(actual[a['ammo']]==a['slot'] for a in c['equipment'])
                reserve = [a for a in mounted if 'SmokeDescriptor' in d.read(a)]
                assert len(reserve)==int(bool({'ILLUM','SMK'}.intersection(c['tags'])))
                assert all(c['stocks'][actual[a]]*d.read(a)['AffichageMunitionParSalve']==12 for a in reserve)
            links=set(db.get('link_indirect',[]))|{p['ammo'] for p in db['link_air']}
            assert bool(mounted & links)==('LINK' in c['tags'])
        for item in c.get('equipment',[]):
            assert item['ammo'] in mounted and item['source'] not in mounted
            ammo = d.read(item['ammo'])
            if spec.get('air') and item['source'] in (91867,133466):
                assert ammo['Caliber']==d.read(93496 if 'CLU' in c['tags'] else 93993)['Caliber']
                assert ammo['TypeName']==d.read(91867)['TypeName']
            assert ammo['AffichageMunitionParSalve']*c['stocks'][item['slot']]==item['stock']
            if item['label']:
                assert all(lang[bytes.fromhex(ammo['Name'])].decode('utf-16le')==item['label'] for lang in languages)
        assert d.read(unit['TextureForInterface']['ref'])['FileName']==c['icon']
        assert hashlib.sha256(ppk.get(texture_entry(c['icon']))).hexdigest()==c['texture_sha256']
        for kind in ('Unit','Company'):
            assert exports[('$','GFX','Everything','Descriptor_'+kind+'_RD_SPECIAL_'+c['source'])]==c[kind.lower()]
    print('PASS: Chinese independent cards, companies, localisation, portraits and exports',len(cards))
