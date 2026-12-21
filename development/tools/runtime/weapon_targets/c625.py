"""Private Chinese support card. Toolkit contributes only its visual graph."""
import json
import math
import shutil
import struct

from airborne_ew.build_data import token, digest
from awacs.build_data import body
from fpv.build_data import ROOT, Edat, MEMBER
from fpv.deploy import ACTIVE
from weapon_targets.aps import APSEditor
from weapon_targets.classification import Kind

WORK = ROOT/'development/build/modeling/toolkit-workspace'
DIST = WORK/'mods/ztz99a_chi/.dist'
FBX = WORK/'mods/ztz99a_chi/assets/meshes/xju9_c625e_chi.fbx'
CARD = WORK/'imports/c625/preview.png'
ICON = 'GameData:/Assets/2D/Interface/Common/UnitsIcons/PACT/ZZZZZ_RD_C625E.png'
NAME = 'Unit_XJU9_C625E_CHI'
ROSTER = json.loads((ROOT/'development/mod/weapon_targets.json').read_bytes())['china_roster']
if ROSTER not in ('test-only', 'wz8', 'legacy-batch'):
    raise ValueError('Unknown Chinese roster')
TEST_ONLY = ROSTER == 'test-only'
BASE_ART = ROSTER != 'legacy-batch'
if ROSTER == 'wz8':
    DIST = WORK/'mods/wz8_chi/.dist'
BASE = ROOT/'development/build/pre-chi-0272'
if BASE_ART:
    FBX = BASE/'c625/xju9_c625e_chi.fbx'
MASTER = FBX.with_name('c625.fbx') if BASE_ART else CARD.parent/'c625.fbx'
VISUALS = BASE/'NDF_Win.dat' if BASE_ART else DIST/'131544/NDF_Win.dat'


def baseline():
    """The last pre-batch resource set, including the original TEST art."""
    path = BASE/'report.json'
    assert digest(path)=='4c0b8e3b9a683b86d456bdefa19553a69776f4cf38265255145a5c17aa2f8f89'
    return json.loads(path.read_bytes())


def mesh(d, template):
    return d.read(template['DepictionAlternatives'][0]['ref'])['MeshDescriptor']


def appearance(d, module):
    return d.read(d.read(body(d,module))['Depiction']['ref'])['DepictionTemplate']['ref']


def recipe(packed, r, c, labels):
    if BASE_ART:
        assert digest(VISUALS)==baseline()['ndf_sha256']
    source = Edat(VISUALS).get(MEMBER)
    compiled = APSEditor(source).db
    unit_name = 'Unit_RD_C625E_CHI' if BASE_ART else NAME
    visuals = next(compiled.read(i) for i in range(len(compiled.o)) if compiled.cls(i)=='TUniteAuSolDescriptor'
                   and compiled.read(i).get('ClassNameForDebug')==unit_name)
    art = compiled.read(appearance(compiled,dict(visuals['Modules'])['ApparenceModel']))
    assert not art.get('SubDepictions') and len(art.get('SubDepictionGenerators',[]))==int(BASE_ART)
    e = APSEditor(packed)
    d, ref = e.db, e.ref

    def clone(src, key, **fields):
        return e.patch(e.clone(src,'c625e/v1/'+key),**fields)

    def selector(src, key, **fields):
        return ref(e.selector(src,'c625e/v1/'+key,**fields)[0])

    def label(text):
        key = token('c625e/'+text)
        # Preserve the existing NDF key, including for the shared visual baseline.
        labels[key] = text.removesuffix(' [LINK]').encode('utf-16le')
        return key.hex()

    # Use the Chinese wheeled support card for country, crew and movement.
    # The cross-country visual donor never enters either deck list.
    origin = d.read(19078)
    assert origin['ClassNameForDebug']=='Unit_HQ_7_CHI' and 'UpgradeRequire' not in origin
    m = dict(origin['Modules'])
    pgz = d.read(19618)
    pm = dict(pgz['Modules'])
    name = label(c['name'])
    m['TypeUnit'] = selector(pm['TypeUnit']['ref'],'type',NameInMenuToken=name,GenerateName=False)
    cid = d.read(body(d,m['CompanyUnit']))['CompanyDescriptor']['ref']
    cm = dict(d.read(cid)['Modules'])
    # The wheeled donor uses the plain SAM map symbol. Keep its movement,
    # but take both identified map textures and hint from the PGZ95.
    radar_company = d.read(body(d,pm['CompanyUnit']))['CompanyDescriptor']['ref']
    cm['Label'] = dict(d.read(radar_company)['Modules'])['Label']
    assert d.read(body(d,cm['Label']))['NATOTextureName']=='NATO_AA_Flak_Vehicle_RAD'
    for k,v in list(cm.items()):
        if 'CompanyName' in d.read(body(d,v)):
            cm[k] = (selector(v['ref'],'company/'+k,CompanyName=name) if d.cls(v['ref'])=='TModuleSelector'
                     else ref(clone(v['ref'],'company/'+k,CompanyName=name)))
    company = clone(cid,'company',Modules=list(cm.items()),ClassNameForDebug='Company_RD_C625E_CHI',
                    _ShortDatabaseName='Descriptor_Company_RD_C625E_CHI')
    m['CompanyUnit'] = selector(m['CompanyUnit']['ref'],'company-link',CompanyDescriptor=ref(company))

    aps = r['aps']
    turrets = []
    private = {}
    lo, hi = map(math.radians, (c['pitch_min_deg'], c['pitch_max_deg']))
    rotation = math.radians(c['rotation_deg_per_second'])
    for key, group, src, mount_src, tr_src in [
            ('gun','C625_GUN',c['gun'],68153,53587),('aa','C625_AA',c['aa'],68154,53588)]:
        row = next(x for x in r['interceptors'] if x['ammo']==src)
        assert row['group']==('RADAR_GUN' if key=='gun' else 'RADAR_AA')
        changes = dict(TempsDeVisee=c[key+'_aim_seconds'])
        if key=='gun':
            changes.update(RadiusSplashPhysicalDamages=c['gun_splash_radius_m']*(520./7.))
        if key=='aa':
            changes.update(NbTirParSalves=c['aa_per_salvo'], AffichageMunitionParSalve=c['aa_per_salvo'],
                           IsFireAndForget=c['aa_fire_and_forget'], TempsEntreDeuxTirs=c['aa_interval_seconds'],
                           TempsEntreDeuxFx=c['aa_interval_seconds'], TempsEntreDeuxSalves=c['aa_reload_seconds'])
        aid = clone(src,key,Name=label('625E '+key.upper()+' [LINK]'),**changes)
        private[key] = aid
        r['interceptors'].append(dict(row,ammo=aid,group=group,changed=False))
        if key=='aa':
            missile = next(x for x in r['ammunition'] if x['ammo']==src)
            assert missile['kind']==Kind.RADAR_AA
            r['ammunition'].append(dict(missile,ammo=aid))
            r['categories']['RADAR_AA'] += 1
        mount = clone(mount_src,key+'/mount',Ammunition=ref(aid))
        # Independent native target, firing cursor and stock per turret.
        tag = d.read(tr_src)['TagIndex']
        turrets.append(ref(clone(tr_src,key+'/turret',MountedWeaponDescriptorList=[ref(mount)],
            VitesseRotation=rotation, AngleRotationMinPitch=lo, AngleRotationMaxPitch=hi,
            TargetPositionPhysicalPropertyName=f'TargetPositionTurret{tag}',
            FlyingTimeAndHitPhysicalPropertyName=f'FlyingTimeAndHit{tag}')))
    aps_mount = clone(aps['mount'],'aps-mount')
    turrets.append(ref(clone(aps['turret'],'aps-turret',MountedWeaponDescriptorList=[ref(aps_mount)])))
    stock = [c['gun_salvos'],c['aa_salvos']]+[-1]*27
    stock[aps['stock']] = c['aps']
    m['WeaponManager'] = selector(pm['WeaponManager']['ref'],'weapons',Salves=stock,
        HasMainSalvo=True,SalvoIsMainSalvo=[True,False,False,False],
        _ShortDatabaseName='WeaponDescriptor_RD_C625E_CHI',TurretDescriptorList=turrets)

    # PGZ95 uses eight weapon-2 selectors. Share only immutable definitions.
    # Preserve the installed effect schema. Only transfer the six verified
    # resource names, never Toolkit-specific action classes or gameplay.
    app = dict(d.read(19900)['Modules'])['ApparenceModel']
    carrier = d.read(body(d,app))['Depiction']['ref']
    template = d.read(appearance(d,app))
    alternatives, meshes = [], {}
    for old, new in zip(template['DepictionAlternatives'],art['DepictionAlternatives'],strict=True):
        a, b = d.read(old['ref']), compiled.read(new['ref'])
        assert a['SelectorId']==b['SelectorId']
        path = compiled.read(b['MeshDescriptor']['ref'])['FileName']
        assert 'XJU9_C625E_CHI' in path
        if path not in meshes:
            meshes[path] = ref(clone(a['MeshDescriptor']['ref'],'lod/'+path,FileName=path))
        alternatives.append(ref(clone(old['ref'],'view/'+a['SelectorId'],MeshDescriptor=meshes[path])))
    assert len(meshes)==3
    high = next(iter(meshes.values()))
    tid = clone(appearance(d,app),'template',DepictionAlternatives=alternatives)
    depiction = clone(carrier,'carrier',DepictionTemplate=ref(tid))
    m['ApparenceModel'] = ref(clone(body(d,app),'appearance',Depiction=ref(depiction)))
    con = clone(52199,'stations',MeshDescriptor=high)
    m['MissileCarriage'] = selector(26883,'carriage',Connoisseur=ref(con))
    m['TurretSkeleton'] = ref(clone(26884,'skeleton',MeshDescriptor=high))
    projectile = d.read(d.read(c['aa'])['MissileDescriptor']['ref'])
    flying = appearance(d,dict(projectile['Modules'])['ApparenceModel'])
    missile_mesh = mesh(d,d.read(flying))
    assert d.read(missile_mesh['ref'])['FileName'].endswith('/OSA.Ase2NdfBin')
    rounds = []
    for mr in d.read(68147)['Missiles']:
        info = d.read(mr['ref'])
        n = info['MissileIndex']
        alternatives = list(d.read(info['Depiction']['ref'])['DepictionAlternatives'])
        alternatives[0] = ref(clone(alternatives[0]['ref'],f'high/{n}',MeshDescriptor=missile_mesh))
        visual = clone(info['Depiction']['ref'],f'visual/{n}',DepictionAlternatives=alternatives)
        rounds.append(ref(clone(mr['ref'],f'round/{n}',Depiction=ref(visual))))
    assert len(rounds)==c['aa_salvos']*c['aa_per_salvo']==8
    gen = clone(68147,'generator',Missiles=rounds,MissileCarriageConnoisseur=ref(con))
    assert not template.get('SubDepictionGenerators')
    event = [d.read(aps['mount'])['EffectTag'],'tir','1']
    # Two co-located mesh pivots consume ONE common yaw property. Keep
    # separate elevation properties so the rack pitches independently.
    operators = [ref(clone(op['ref'],'operator/'+str(op['ref']),MinYAngle=lo,MaxYAngle=hi,
                           ZAxisPhysicalPropertyName='tourelle1'))
                 if op['ref'] in (59059,60294) else op for op in template['Operators']]
    e.patch(tid,Operators=operators+[ref(59061)],SubDepictionGenerators=[ref(gen)],
            Actions=template['Actions']+[[event,ref(aps['effect'])]])
    icon = clone(origin['TextureForInterface']['ref'],'icon',FileName=ICON)
    uid = clone(19078,'unit',Modules=list(m.items()),NameInMenuToken=name,AliasName=c['name'],
        ClassNameForDebug='Unit_RD_C625E_CHI',_ShortDatabaseName='Descriptor_Unit_RD_C625E_CHI',
        ProductionPrice=[c['price']]+origin['ProductionPrice'][1:],ProductionYear=c['year'],
        MaxPacks=1,MaxDeployableAmount=c['availability'],IsPrototype=True,HitRollECMModifier=-c['ecm']/100,
        IconeType=pgz['IconeType'],Category=pgz['Category'],AcknowUnitType=pgz['AcknowUnitType'],
        UnitTypeTokens=pgz['UnitTypeTokens'],TextureForInterface=ref(icon),VitesseCombat=5200.)
    # Preserve the existing 0.25 object numbers for saved decks.
    assert uid==134901, 'Check 625E skirmish compatibility before moving the unit'
    for key in ('gun','aa'):
        rule = clone(d.read(c[key])['HitRollRule']['ref'],key+'/accuracy',
                     HitProbability=c['accuracy'],HitProbabilityWhileMoving=c['moving_accuracy'])
        e.patch(private[key],HitRollRule=ref(rule))
    serial = next(i for i in range(len(d.o)) if d.cls(i)=='TShowRoomDeckSerializer')
    catalog = next(i for i in range(len(d.o)) if d.cls(i)=='TAllUnits')
    ids = d.read(serial)['PactUnitIds']
    sid = next(i for i in range(1,2048) if i not in dict(ids))
    e.patch(serial,PactUnitIds=ids+[[sid,ref(uid)]])
    e.patch(catalog,PlayableUnits=d.read(catalog)['PlayableUnits']+[ref(uid)])
    art_spec = json.loads((ROOT/'development/mod/shared_liveries.json').read_text())['units']['C625E']
    atlas = WORK/'imports/shared'/art_spec['country']/(art_spec['scheme']+'.png')
    assert atlas.read_bytes() in FBX.read_bytes(), 'Reimport the active country paint through Toolkit'
    master = MASTER.read_bytes()
    assert atlas.name.encode() in master and b'\x89PNG' not in master
    r['c625'] = dict(unit=uid,company=company,serializer=serial,catalog=catalog,serializer_id=sid,
                     livery=art_spec,atlas_sha256=digest(atlas),
                     template=tid,missile_mesh=missile_mesh['ref'],stock=stock[:4],smoke=c['smoke'],
                     ecm=c['ecm'],name_token=name,prefer_unassigned=c['prefer_unassigned'],
                     gun_projectile_range_m=next(x['range'] for x in r['interceptors'] if x['ammo']==private['gun'])*7/520,shared_yaw='tourelle1',
                     gun_splash_radius_m=c['gun_splash_radius_m'],
                     rotation_deg_per_second=c['rotation_deg_per_second'],
                     accuracy=c['accuracy'],moving_accuracy=c['moving_accuracy'],**private)
    return e.finish()


def proxy_records(data):
    """Index the fixed-size PRXY v8 records by their directory path."""
    assert data[:8]==b'PRXYPCPC' and struct.unpack_from('<I',data,8)[0]==8
    a,n,b,m,count,c,z,count2 = struct.unpack_from('<8I',data,32)
    assert count==count2 and n==count*24 and z==count*264
    assert a+n==b and b+m==c and c+z==len(data)
    index = {data[pos:pos+8]:pos for pos in range(a,b,24)}
    records = {}
    for j in range(c,c+z,264):
        key = data[j:j+256].split(b'\0')[0].lower()
        pos = index[data[j+256:j+264]]
        start,size = struct.unpack_from('<II',data,pos+8)
        assert start+size<=m
        records[key] = (pos,data[b+start:b+start+size])
    assert len(records)==count
    return records


def retain_proxies(original, compiled):
    # The lower layer has an independent quadcopter palette. Reuse its exact
    # bytes already present in the new proxy pool, preserving the new index.
    before, after = proxy_records(original),proxy_records(compiled)
    assert before.keys()<=after.keys()
    offsets = {payload:compiled[pos+8:pos+16] for pos,payload in after.values()}
    result = bytearray(compiled)
    for key,(_,payload) in before.items():
        pos,current = after[key]
        if current!=payload:
            # Toolkit allocates CHI airplane texture indices in alphabetical order.
            # Keep the new references and require the prior palettes to survive.
            if b'/units/chi/avions/000000' in key:
                assert any(b'/units/chi/avions/000000' in k and v==payload for k,(_,v) in after.items())
                continue
            assert b'/units/us/helicos/0000000000000000000' in key and payload in offsets
            result[pos+8:pos+16] = offsets[payload]
    result = bytes(result)
    check = proxy_records(result)
    assert all(check[k][1]==(after[k] if b'/units/chi/avions/000000' in k else before.get(k,after[k]))[1]
               for k in after)
    return result


def resources(stage, d, cards, weapon_keys):
    """Keep Toolkit texture proxies paired with their TGVS and preserve unrelated packs."""
    from scenario import portrait
    root = stage/'c625'
    root.mkdir(parents=True,exist_ok=True)
    live = json.loads((ACTIVE/'mod.json').read_text())['packs']
    if ROSTER=='wz8':
        from weapon_targets.wz8 import resources
        return resources(root,d,cards,weapon_keys)
    if TEST_ONLY:
        assert not cards
        resources = baseline()['c625']['resources']
        for rel,row in resources.items():
            assert rel in live and digest(ACTIVE/rel)==row['source']
            src = BASE/'c625'/rel
            assert digest(src)==row['sha256']
            (root/rel).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,root/rel)
        return resources
    assets = {}
    trucks = {c[k] for c in cards for k in ('truck','vehicle') if k in c}
    from weapon_targets.china import JET_MESHES, SHOWROOM_GEAR, ROTOR_BLADES
    aircraft = (*JET_MESHES,*ROTOR_BLADES,*SHOWROOM_GEAR.values())
    from weapon_targets.chi_visuals import AIR, MODELS, LIVERIES
    from collections import Counter
    aircraft = set(aircraft)|AIR
    trucks |= set(MODELS)-AIR
    def counts(keys,default):
        schemes=Counter(LIVERIES[k]['scheme'] if k in MODELS else default for k in keys)
        return sorted(3*n for n in schemes.values())
    # Independent fixed-wing finishes, with sharing only across a mesh's LODs.
    shared_air = sorted([3]*(len(JET_MESHES)+len(SHOWROOM_GEAR))+counts(set(ROTOR_BLADES)|AIR,'coastal'))
    shared_land = counts(trucks,'woodland')

    def register(rel, out):
        assert rel in live and not rel.startswith('/') and '..' not in rel and ':' not in rel
        assets[rel] = dict(source=digest(ACTIVE/rel),sha256=digest(out))

    allowed = {f'pc\\mesh\\pack\\gfxdescriptor\\{n}.spk' for n in
               ('mesh_all','skeleton_all','skeleton_ger','skeleton_us','skeleton_common')}
    allowed.add(r'pc\textureproxy\pack\gfxdescriptor\mesh_all.ppk')
    for rel in json.loads((DIST/'mod.json').read_text())['packs']:
        if rel.endswith('Win.dat'):
            continue
        assert rel in live
        old, new = Edat(ACTIVE/rel), Edat(DIST/rel)
        assert old.entries.keys() <= new.entries.keys()
        changes = [k for k in new.entries if k not in old.entries or old.get(k)!=new.get(k)]
        if not changes:
            continue
        preserve = {}
        airplane = r'\units\chi\avions\000000'
        if rel.endswith('ZZ_3b.dat'):
            from hashlib import sha256
            layers = lambda pack: Counter(sha256(pack.get(k)).digest() for k in pack.entries if airplane in k)
            prior, current = layers(old),layers(new)
            assert not prior-current and sorted((current-prior).values())==shared_air
        for k in changes:
            if airplane in k:
                assert k.endswith(('.tgv','texobject_.ndfbin'))
                continue
            if k not in old.entries:
                assert '\\units\\cz\\000000' in k or ('\\units\\chi\\000000' in k and
                        k.endswith(('.tgv','texobject_.ndfbin'))), k
            elif k.endswith('mesh_all.ppk'):
                preserve[k] = retain_proxies(old.get(k),new.get(k))
            elif k not in allowed:
                assert '\\units\\us\\helicos\\0000000000000000000' in k and k.endswith('.tgv'), k
                preserve[k] = old.get(k)
            elif k.endswith('.spk'):
                pack = new.get(k).lower()
                assert all(name in pack for name in (b'c625e',b'xju9_j10',b'xju9_j15',b'xju9_j35',b'xju9_su35'))
                assert all(('xju9_'+key.lower()+'_chi').encode() in pack for key in trucks)
                assert all(('xju9_'+key.lower()+'_chi').encode() in pack for key in aircraft)
                del pack
        del old
        out = root/rel
        out.parent.mkdir(exist_ok=True,parents=True)
        compact = rel.endswith('ZZ_3b.dat')
        if preserve or compact:
            new.write(out,preserve,share_textures=compact)
            check = Edat(out)
            assert check.entries.keys()==new.entries.keys()
            assert all(check.get(k)==(preserve[k] if k in preserve else new.get(k)) for k in new.entries)
            if compact:
                all_lods = [check.entries[k][1] for k in changes if k not in preserve and airplane not in k]
                assert sorted(Counter(all_lods).values())==shared_land
                assert sorted(Counter(check.entries[k][1] for k in check.entries if airplane in k).values())==sorted([3,3,*shared_air])
                saved = sum((size+check.align-1)//check.align*check.align
                            for _,_,size in check.entries.values())+check.start-out.stat().st_size
                print(f'PASS: {len(check.entries)} TGV paths, {saved} bytes saved, {len(trucks)} ground assets use {len(shared_land)} atlases')
            del check
        else:
            shutil.copyfile(DIST/rel,out)
        del new
        register(rel,out)
        if compact:
            assets[rel]['shared_bytes_saved'] = saved
        assets[rel]['members'] = [k for k in changes if k not in preserve or k.endswith('.ppk')]
    rel = '116084/130278/ZZ_4.dat'
    outer = Edat(ACTIVE/rel)
    member = r'pc\texture\pack\commoninterface.ppk'
    path = root/'cards.ppk'
    path.write_bytes(outer.get(member))
    inner = Edat(path)

    def entry(name):
        return 'pc\\texture\\'+name.removeprefix('GameData:/').lower().replace('/','\\').removesuffix('.png')+'.tgv'

    from equipment_polish.build_data import draw_badge, decode
    from PIL import Image, ImageOps
    from weapon_targets.china import PHOTOS, portraits
    photo = next(card['photo'] for card in cards if card['donor']==134901)
    art = ImageOps.fit(Image.open(PHOTOS/(photo+'.jpg')).convert('RGB'), (164,84),
                       method=Image.Resampling.LANCZOS, centering=(0.5,0.56))
    draw_badge(art,'LINK')
    art.save(root/'link.png')
    card = portrait(inner.get(entry(d.read(23749)['FileName'])),root/'link.png',root/'card.png')
    assert decode(card).getpixel((1,72))[2]>100
    dest = entry(ICON)
    template = max(k for k in inner.entries if k.rpartition('\\')[0]==dest.rpartition('\\')[0])
    images = portraits(root,inner.get(entry(d.read(23749)['FileName'])),cards)
    images[dest] = card
    inner.add_siblings(path,template,images)
    check = Edat(path)
    assert check.get(dest)==card and all(check.get(k)==inner.get(k) for k in inner.entries)
    out = root/rel
    out.parent.mkdir(exist_ok=True,parents=True)
    from weapon_targets.weapon_icons import pack
    pack(path,weapon_keys)
    outer.write(out,{member:path.read_bytes()})
    register(rel,out)
    return assets


def verify(old,d,r,c,stage):
    rec = r['c625']
    uid = rec['unit']
    u = d.read(uid)
    assert u['ClassNameForDebug']=='Unit_RD_C625E_CHI' and u['MotherCountry']=='CHI'
    assert u['Factory']==13 and 'UpgradeRequire' not in u and u['UnitMovingType']==3
    assert abs(u['HitRollECMModifier']+.4)<.00001 and rec['smoke']==4
    from weapon_targets.china import RETIRED, DISABLED
    assert u['ProductionPrice'][0]==c['price']
    if RETIRED:
        assert all(u[k]==v for k,v in DISABLED.items())
    else:
        assert u['MaxPacks']==1 and u['MaxDeployableAmount']==c['availability'] and max(c['availability'])==3
    assert d.read(u['TextureForInterface']['ref'])['FileName']==ICON
    for oid,key,item in [(rec['serializer'],'PactUnitIds',[rec['serializer_id'],{'ref':uid}]),
                         (rec['catalog'],'PlayableUnits',{'ref':uid})]:
        extra = [[a['serializer_id'],{'ref':a['unit']}] if key=='PactUnitIds' else {'ref':a['unit']}
                 for a in r['china']['cards']+r['naval']['cards']+r.get('airdrop',{}).get('cards',[])+r.get('landing',{}).get('cards',[])
                 if key!='PactUnitIds' or not a.get('armory_only')]
        prefix=[row for row in old.read(oid)[key]
                if (row[1] if key=='PactUnitIds' else row)['ref'] not in RETIRED.values()]
        expected=prefix+([] if RETIRED else [item])+extra
        if key=='PlayableUnits' and RETIRED:
            from weapon_targets.china import menu_order
            expected=menu_order(d,expected,r)
        edits={key:expected}
        blue = r.get('strait',{}).get('cards',[])
        if key=='PlayableUnits':
            edits[key]=[{'ref':a['unit']} for a in blue]+expected
        elif blue:
            edits['OtanUnitIds']=old.read(oid)['OtanUnitIds']+[[a['serializer_id'],{'ref':a['unit']}]for a in blue]
        assert d.read(oid)==dict(old.read(oid),**edits)
    m = dict(u['Modules'])
    assert d.read(body(d,m['CompanyUnit']))['CompanyDescriptor']['ref']==rec['company']
    label = d.read(body(d,dict(d.read(rec['company'])['Modules'])['Label']))
    assert label==dict(old.read(86467),CompanyName=rec['name_token'])
    assert label['NATOTextureName']=='NATO_AA_Flak_Vehicle_RAD'
    assert label['RTSTexture']=={'ref':94169} and label['NATOTexture']=={'ref':94170}
    assert d.read(body(d,m['TypeUnit']))['NameInMenuToken']==rec['name_token']
    manager = d.read(body(d,m['WeaponManager']))
    assert manager['Salves']==[2,2,-1,4]+[-1]*25
    turrets = [d.read(t['ref']) for t in manager['TurretDescriptorList']]
    mounts = [d.read(t['MountedWeaponDescriptorList'][0]['ref']) for t in turrets]
    assert [a['Ammunition']['ref'] for a in mounts]==[rec['gun'],rec['aa'],r['aps']['ammo']]
    assert [a.get('SalvoStockIndex',0) for a in mounts]==[0,1,3]
    assert manager['HasMainSalvo'] is True
    assert manager['SalvoIsMainSalvo']==[True,False,False,False]
    assert [a['Ammunition']['ref'] for a in mounts
            if manager['SalvoIsMainSalvo'][a.get('SalvoStockIndex',0)]]==[rec['gun']]
    assert [t['TagIndex'] for t in turrets]==[1,2,3]
    template = d.read(appearance(d,m['ApparenceModel']))
    assert not any(d.read(a['ref']).get('Anchor','').lower().startswith('pilot')
                   for a in template.get('SubDepictions',[]))
    assert all('XJU9_C625E_CHI' in d.read(d.read(a['ref'])['MeshDescriptor']['ref'])['FileName']
               for a in template['DepictionAlternatives'])
    assert {58996,59061} <= {op['ref'] for op in template['Operators']}
    ops = {op['OperatorId']:op for link in template['Operators']
           if 'OperatorId' in (op := d.read(link['ref']))}
    for n,key in enumerate(('gun','aa'),1):
        ammo = d.read(rec[key])
        assert ammo['Name']==token('c625e/625E '+key.upper()+' [LINK]').hex()
        base = d.read(c[key])['HitRollRule']['ref']
        private = ammo['HitRollRule']['ref']
        assert private!=base and d.read(base)==old.read(base)
        for prop,setting in [('HitProbability','accuracy'),('HitProbabilityWhileMoving','moving_accuracy')]:
            assert math.isclose(d.read(private)[prop],c[setting],abs_tol=1e-6)
        t = turrets[n-1]
        assert len(t['MountedWeaponDescriptorList'])==1
        assert t['TargetPositionPhysicalPropertyName']==f'TargetPositionTurret{n}'
        assert t['FlyingTimeAndHitPhysicalPropertyName']==f'FlyingTimeAndHit{n}'
        assert math.isclose(t['AngleRotationMax'], math.tau, rel_tol=1e-6)
        assert math.isclose(math.degrees(t['VitesseRotation']),c['rotation_deg_per_second'],rel_tol=1e-6)
        op = ops[t['Tag']]
        assert op['ZAxisPhysicalPropertyName']==rec['shared_yaw']=='tourelle1'
        assert op['YAxisPhysicalPropertyName']==f'tourelle{n}axe'
        assert op['ZAxisNode']==f'Tourelle_{n:02}' and op['YAxisNode']==f'Axe_Canon_{n:02}'
        if key=='gun':
            row=next(x for x in r['interceptors'] if x['ammo']==rec[key])
            assert rec['gun_projectile_range_m']==4200
            assert 1.5*row['base_range']==row['range']==4200*(520./7.)
            assert math.isclose(ammo['PorteeMaximaleProjectile'],row['range'],rel_tol=1e-7)
            assert rec['gun_splash_radius_m']==c['gun_splash_radius_m']==25
            assert math.isclose(ammo['RadiusSplashPhysicalDamages'],25*(520./7.),rel_tol=1e-7)
            for prop in ('PorteeMaximale','PorteeMaximaleTBA','PorteeMaximaleHA','PorteeMaximaleBateaux',
                         'PhysicalDamages','SuppressDamages','RadiusSplashSuppressDamages'):
                assert ammo.get(prop)==old.read(c[key]).get(prop)
        for bound in ('Min','Max'):
            value = t[f'AngleRotation{bound}Pitch']
            assert value==op[bound+'YAngle']
            assert math.isclose(math.degrees(value),c['pitch_'+bound.lower()+'_deg'],rel_tol=1e-6)
        assert math.isclose(d.read(rec[key])['TempsDeVisee'],c[key+'_aim_seconds'],rel_tol=1e-6)
    aa = d.read(rec['aa'])
    assert aa['IsFireAndForget'] is c['aa_fire_and_forget']
    assert aa['TempsEntreDeuxTirs']==aa['TempsEntreDeuxFx']==c['aa_interval_seconds']
    assert aa['TempsEntreDeuxSalves']==c['aa_reload_seconds']
    assert aa['NbTirParSalves']==aa['AffichageMunitionParSalve']==c['aa_per_salvo']
    assert all(any(key[0]==a['EffectTag'] for key,_ in template['Actions']) for a in mounts)
    con = d.read(body(d,m['MissileCarriage']))['Connoisseur']
    assert d.read(con['ref'])['MeshDescriptor']==mesh(d,template)==d.read(body(d,m['TurretSkeleton']))['MeshDescriptor']
    info = d.read(d.read(con['ref'])['WeaponInfos'][0]['ref'])
    assert info['WeaponIndex']==2 and info['Count']==8==manager['Salves'][1]*d.read(rec['aa'])['NbTirParSalves']
    gen = d.read(template['SubDepictionGenerators'][0]['ref'])
    assert gen['MissileCarriageConnoisseur']==con and len(gen['Missiles'])==8
    flying = dict(d.read(d.read(rec['aa'])['MissileDescriptor']['ref'])['Modules'])
    air_mesh = mesh(d,d.read(appearance(d,flying['ApparenceModel'])))
    fbx = FBX.read_bytes()
    for n,link in enumerate(gen['Missiles'],1):
        item = d.read(link['ref'])
        view = d.read(item['Depiction']['ref'])
        assert item['MissileIndex']==n and item['WeaponIndex']==2 and mesh(d,view)==air_mesh
        assert d.read(view['Selector']['ref'])['PhysicalProperty']==f'tourelle2_missile_{n}'
        assert f'AA_1_{n}'.encode() in fbx and f'AA_1_{n}_geometry'.encode() not in fbx
    for key in ('aa','gun'):
        row = next(a for a in r['interceptors'] if a['ammo']==rec[key])
        assert row['group']=='C625_'+key.upper() and row['range']>0 and d.read(rec[key])['Guidance']==1
    shared=d.read(c['aa'])['MissileDescriptor']['ref']
    assert r['link_fx']['splits'][str(rec['aa'])]==shared
    assert aa['MissileDescriptor']['ref']!=shared
    assert 'c625_smoke=4;' in (stage/'weapon_targets_data.h').read_text()
    assert len(rec['resources'])==5
    for rel,item in rec['resources'].items():
        assert digest(stage/'c625'/rel)==item['sha256']
    print('PASS: 625E private support card, 8 carriage selectors, AA/gun, APS, smoke and ECM')
