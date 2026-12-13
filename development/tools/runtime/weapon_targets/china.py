"""Turn the editable Chinese draft into one card per loadout. Never write into the editor."""
import hashlib
import json

from airborne_ew.build_data import token, digest
from awacs.build_data import body
from fpv.build_data import ROOT, Edat
from formats import dictionary
from special_category.build import export_units
from weapon_targets.aps import APSEditor
from weapon_targets.c625 import ICON

MOD = ROOT/'development/mod/china_cards.json'
DRAFT = ROOT/'modern data/data/brainstorm.json'
AUDIT = ROOT/'modern data/model_audit/platform_audit.json'
PHOTOS = ROOT/'development/build/chi-source'
TEST = (20067, 20189, 126387, 126643, 126813, 127538, 128043, 128060, 128077, 133418, 133452)
EFFECTS = {'cluster':'CLU', 'airburst':'AB', 'smoke':'SMK', 'illumination':'ILLUM', 'firefighter':'FIRE'}
SPECIAL = {'预警':'AEW','电子战':'EW','打击FPV':'FPV','FPV':'FPV','灭火':'FIRE','工兵':'ENG'}
C625 = 'CHI_533584e55c'
DECK_TYPES = {'motorized':'5e767965e3000000','airborne':'0bb7685ed9380000'}


def sources():
    spec = json.loads(MOD.read_bytes())
    return [MOD, DRAFT, AUDIT] + [PHOTOS/(name+'.jpg') for name in spec['photos']]


def plan():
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
            for s in load['slots']:
                weapon = weapons[s['weapon_id']]
                f = {**weapon['fields'], **s['overrides']}
                if f.get('datalink_enabled'):
                    tags.add('LINK')
                if f.get('attack_profile') in ('top','top_attack'):
                    tags.add('TOP')
                if f.get('effect_kind') in EFFECTS:
                    tags.add(EFFECTS[f['effect_kind']])
                slots.append(dict(weapon=weapon['id'], name=weapon['name'], group=s['magazine'],
                                  stock=load['magazines'][s['magazine']], anchor=weapon['retail_ammo_id']))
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
    assert len({c['platform'] for c in cards.values()})==152 and len(cards)==244
    selected = []
    for entry in spec['cards']:
        card = cards[entry['id']]
        assert entry['platform']==card['platform'] and 'donor' not in card
        assert entry['photo'] in spec['photos']
        card.update(entry)
        if card['role'].startswith('INF'):
            for slot in card['slots']:
                slot['label'] = spec['infantry_labels'][str(slot['anchor'])]
        selected.append(card)
    assert len(set(c['name'] for c in selected))==len(selected)
    for name, info in spec['photos'].items():
        if digest(PHOTOS/(name+'.jpg'))!=info['sha256']:
            raise ValueError('Photo changed: '+name)
    return cards, selected


def build(packed, report, labels, stage):
    cards, selected = plan()
    (stage/'chi-plan.json').write_text(json.dumps(cards,indent=2,ensure_ascii=False),encoding='utf8')
    e = APSEditor(packed)
    d, ref = e.db, e.ref
    base = report['c625']
    serial, catalog = base['serializer'], base['catalog']
    ids = list(d.read(serial)['PactUnitIds'])
    playable = list(d.read(catalog)['PlayableUnits'])
    free = iter(i for i in range(1,2048) if i not in dict(ids))
    result = dict(cards=[], tests={}, link_guns=[], plan=digest(stage/'chi-plan.json'))
    report['china'] = result
    labels[bytes.fromhex(base['name_token'])] = '625E TEST'.encode('utf-16le')
    for uid in TEST:
        key = d.read(uid)['NameInMenuToken']
        assert sum(d.cls(i)=='TUniteAuSolDescriptor' and d.read(i).get('NameInMenuToken')==key
                   for i in range(len(d.o)))==1
        result['tests'][str(uid)] = key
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
        sid = next(free)
        tag = 'CHI_'+spec['id'].upper()
        m['TypeUnit'] = module(m['TypeUnit']['ref'],'type',NameInMenuToken=name,GenerateName=False)
        cid = d.read(body(d,m['CompanyUnit']))['CompanyDescriptor']['ref']
        cm = dict(d.read(cid)['Modules'])
        for k, link in cm.items():
            if 'CompanyName' in d.read(body(d,link)):
                cm[k] = module(link['ref'],'company/'+k,CompanyName=name)
        company = clone(cid,'company',Modules=list(cm.items()),ClassNameForDebug='Company_RD_'+tag,
                        _ShortDatabaseName='Descriptor_Company_RD_SPECIAL_'+tag)
        m['CompanyUnit'] = module(m['CompanyUnit']['ref'],'company-link',CompanyDescriptor=ref(company))
        is625 = spec['platform']==C625
        changes = {}
        wm = d.read(body(d,m['WeaponManager']))
        stocks = list(wm['Salves'])
        turrets = list(wm['TurretDescriptorList'])
        if is625:
            if 'AB' in spec['tags']:
                gun = base['gun']
                # A separate airburst loadout retains the existing LINK rules.
                aid = clone(gun,'ab',Name=label('gun','625E AB [LINK]'),AffichageMunitionParSalve=600,
                            RadiusSplashSuppressDamages=32.*520./7.)
                result['link_guns'].append(aid)
                row = next(a for a in report['interceptors'] if a['ammo']==gun)
                report['interceptors'].append(dict(row,ammo=aid))
                tr = turrets[0]['ref']
                mount, = d.read(tr)['MountedWeaponDescriptorList']
                mounted = clone(mount['ref'],'ab/mount',Ammunition=ref(aid))
                turrets[0] = ref(clone(tr,'ab/turret',MountedWeaponDescriptorList=[ref(mounted)]))
        else:
            assert spec['role'].startswith('INF')
            speed = fields['speed']*52.
            changes['VitesseCombat'] = speed
            for k, patch in (
                    ('MouvementHandler',dict(Maxspeed=speed)),
                    ('Damage',dict(MaxDamages=float(fields['hp']),MaxHPForHUD=fields['hp'])),
                    ('Visibility',dict(UnitStealthBonus=float(fields['stealth']))),
                    ('ScannerConfiguration',dict(OpticalStrength=float(fields['optics']),
                                                 OpticalStrengthAltitude=float(fields['air_optics'])))):
                m[k] = module(m[k]['ref'],k,**patch)
            slots = spec['slots']
            if 'deck_types' in spec:
                changes['UnitTypeTokens'] = [DECK_TYPES[v] for v in spec['deck_types']]
            if spec['role']!='INFANTRY':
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
                turrets[1] = ref(clone(tr,'inf/turret',MountedWeaponDescriptorList=[ref(new_mount)]))
        m['WeaponManager'] = module(m['WeaponManager']['ref'],'weapons',TurretDescriptorList=turrets,Salves=stocks)
        icon = ICON.replace('C625E',tag)
        texture = clone(u['TextureForInterface']['ref'],'portrait',FileName=icon)
        avail = [fields['available_'+level] for level in ('rookie','trained','hardened','veteran','elite')]
        if 'FPV' in spec['tags']:
            avail = [0,0,6,4,0]
        uid = clone(donor,'unit',Modules=list(m.items()),NameInMenuToken=name,AliasName=spec['name'],
                    ClassNameForDebug='Unit_RD_'+tag,_ShortDatabaseName='Descriptor_Unit_RD_SPECIAL_'+tag,
                    TextureForInterface=ref(texture),ProductionYear=fields['year'],MaxPacks=fields['packs'],
                    MaxDeployableAmount=avail,ProductionPrice=[spec['price']]+u['ProductionPrice'][1:],**changes)
        ids.append([sid,ref(uid)])
        playable.append(ref(uid))
        result['cards'].append(dict(id=spec['id'],unit=uid,company=company,source=tag,serializer_id=sid,
                                    name=spec['name'],name_token=name,icon=icon,photo=spec['photo'],
                                    donor=donor,role=spec['role'],tags=spec['tags'],price=spec['price'],stocks=stocks))
    e.patch(serial,PactUnitIds=ids)
    e.patch(catalog,PlayableUnits=playable)
    packed, after = e.finish()
    packed, after = arm_cards(packed, report, cards, labels)
    return export_units(packed,result['cards']), after


def arm_cards(packed, report, cards, labels):
    """Append per-card mounts after the unit pass to keep saved unit indices stable."""
    from math import gcd
    e = APSEditor(packed)
    d = e.db
    tables = {k:{r['ammo']:r for r in report[k]} for k in ('ammunition','interceptors')}
    for card in report['china']['cards']:
        spec = cards[card['id']]
        vehicle = spec['platform']==C625
        if vehicle and 'AB' in spec['tags']:
            continue
        if not vehicle and not spec['role'].startswith('INF'):
            continue
        # The engine orders squad slots as rifle / AT / MG. Scout FPV
        # operators use the third slot for the existing controller payload.
        mapping = {0:1} if vehicle else {0:0,1:1}
        if spec['role']=='INFANTRY':
            mapping[1] = 2
            if 'FPV' not in spec['tags']:
                mapping[2] = 1
        mid = body(d,dict(d.read(card['unit'])['Modules'])['WeaponManager'])
        turrets = d.read(mid)['TurretDescriptorList'].copy()
        key = 'chi2030/'+card['id']+'/private/'
        card['equipment'] = []
        for ti, tr in enumerate(turrets):
            old = d.read(tr['ref'])['MountedWeaponDescriptorList']
            mounts = list(old)
            for mi, m in enumerate(old):
                mount = d.read(m['ref'])
                idx = mount.get('SalvoStockIndex',0)
                if idx not in mapping:
                    continue
                slot = spec['slots'][mapping[idx]]
                aid = mount['Ammunition']['ref']
                if card['donor']==18882 and idx==1:
                    aid = 82693
                src = d.read(aid)
                changes = {}
                if not vehicle:
                    name = token(key+str(idx))
                    labels[name] = slot['label'].encode('utf-16le')
                    changes['Name'] = name.hex()
                size = 600 if vehicle else gcd(slot['stock'],src['AffichageMunitionParSalve'])
                changes['AffichageMunitionParSalve'] = size
                card['stocks'][idx] = slot['stock']//size
                path = key+f'{ti}/{mi}/'
                private = e.patch(e.clone(aid,path+'ammo'),**changes)
                for table,rows in tables.items():
                    if aid in rows:
                        report[table].append(dict(rows[aid],ammo=private))
                if vehicle:
                    report['china']['link_guns'].append(private)
                mounts[mi] = e.ref(e.patch(e.clone(m['ref'],path+'mount'),Ammunition=e.ref(private)))
                card['equipment'].append(dict(ammo=private,source=aid,slot=idx,stock=slot['stock'],
                                              label=slot.get('label')))
            if mounts!=old:
                turrets[ti] = e.ref(e.patch(e.clone(tr['ref'],key+str(ti)),MountedWeaponDescriptorList=mounts))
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
        image = ImageOps.fit(Image.open(PHOTOS/(card['photo']+'.jpg')).convert('RGB'), (164,84),
                             method=Image.Resampling.LANCZOS,centering=(.5,.51))
        x = 0
        for badge in sorted(card['tags'],key=lambda t:t!='LINK'):
            tile = image.copy()
            draw_badge(tile,badge)
            font = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',10)
            width = ImageDraw.Draw(tile).textbbox((0,0),badge,font=font)[2]+9
            assert x+width<=image.width
            image.paste(tile.crop((0,70,width,84)),(x,46 if card['role'].startswith('INF') else 70))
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
    for name, test in [('c625',lambda c:c['donor']==134901), ('chi_land',lambda c:c['donor']!=134901)]:
        ids = [c['unit'] for c in report['china']['cards'] if test(c)]
        if name=='c625':
            ids.append(report['c625']['unit'])
        lines += [f'inline const std::array<Guid,{len(ids)}> {name}_units{{{{',
                  ','.join('Guid'+guid(i) for i in ids),'}};']
    lines += ['inline bool matches(const void* id,const Guid& key){',
              '    const auto* p=static_cast<const unsigned char*>(id);',
              '    for(auto b:key)if(*p++!=b)return false;',
              '    return true;}']
    return lines


def operators(stage, d, report, guid):
    path = stage/'fpv_variants_data.h'
    lines = path.read_text().splitlines()
    rows = [s for s in lines if s.startswith('Operator{')]
    additions = []
    for card in report['china']['cards']:
        if 'FPV' not in card['tags']:
            continue
        old = guid(card['donor'])[1:-1]
        row, = [s for s in rows if s.startswith('Operator{'+old+',')]
        additions.append(row.replace(old,guid(card['unit'])[1:-1],1))
    end = lines.index('}};')
    lines[end:end] = additions
    path.write_text(('\n'.join(lines)+'\n').replace(f'array<Operator,{len(rows)}>',
                                                   f'array<Operator,{len(rows)+len(additions)}>'))


def verify(d, report, stage, packed):
    from weapon_targets.shot_fx import paths
    from equipment_polish.build_data import texture_entry
    db = report['china']
    assert digest(stage/'chi-plan.json')==db['plan']
    cards = db['cards']
    source = json.loads(MOD.read_bytes())['cards']
    assert [c['id'] for c in cards]==[c['id'] for c in source]
    exports = paths(packed,'EXPR')
    ppk = Edat(stage/'c625/cards.ppk')
    loc = Edat(stage/'ZZ_Win.dat')
    languages = [dictionary(loc.get(n)) for n in loc.entries if n.endswith(r'\localisation\unites.dic')]
    assert languages
    for lang in languages:
        for t in [*db['tests'].values(), report['c625']['name_token']]:
            assert 'TEST' in lang[bytes.fromhex(t)].decode('utf-16le').upper()
    for c in cards:
        unit = d.read(c['unit'])
        mods = dict(unit['Modules'])
        assert unit['MotherCountry']=='CHI' and unit['ProductionPrice'][0]==c['price']
        assert unit['NameInMenuToken']==d.read(body(d,mods['TypeUnit']))['NameInMenuToken']==c['name_token']
        assert all(lang[bytes.fromhex(c['name_token'])].decode('utf-16le')==c['name'] for lang in languages)
        assert d.read(body(d,mods['CompanyUnit']))['CompanyDescriptor']=={'ref':c['company']}
        manager = d.read(body(d,mods['WeaponManager']))
        assert manager['Salves']==c['stocks']
        mounted = {d.read(m['ref'])['Ammunition']['ref'] for t in manager['TurretDescriptorList']
                   for m in d.read(t['ref'])['MountedWeaponDescriptorList']}
        for item in c.get('equipment',[]):
            assert item['ammo'] in mounted and item['source'] not in mounted
            ammo = d.read(item['ammo'])
            assert ammo['AffichageMunitionParSalve']*c['stocks'][item['slot']]==item['stock']
            if item['label']:
                assert all(lang[bytes.fromhex(ammo['Name'])].decode('utf-16le')==item['label'] for lang in languages)
        assert d.read(unit['TextureForInterface']['ref'])['FileName']==c['icon']
        assert hashlib.sha256(ppk.get(texture_entry(c['icon']))).hexdigest()==c['texture_sha256']
        for kind in ('Unit','Company'):
            assert exports[('$','GFX','Everything','Descriptor_'+kind+'_RD_SPECIAL_'+c['source'])]==c[kind.lower()]
    print('PASS: Chinese independent cards, companies, localisation, portraits and exports',len(cards))
