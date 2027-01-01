"""Read back every new category, its interception graph, FPV isolation and PE calls."""
import json
from pathlib import Path
import struct
import sys
import math
import subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from weapon_targets.build_data import STAGE, CONFIG, ROOT
from weapon_targets.classification import Kind, ROLE_BASE, ROLE_FPV, classify_in_db
from weapon_targets.interception import plan, aa_mounts, platforms
from weapon_targets.ammo_tags import catalog, header
from weapon_targets import gun_classes as guns
from airborne_ew.build_data import AircraftEditor, digest
from fpv.build_data import Edat, MEMBER
from fpv.deploy import GAME
from awacs.build_data import body


def verify():
    import pefile
    r=json.loads((STAGE/'report.json').read_text());config=json.loads(CONFIG.read_text())
    loit=r['loitering'];config=dict(config,loitering_ammunition=[loit['ammo'],loit['heat_ammo']],loitering_units=[loit['entity']])
    assert r['version']==config['version']
    assert f'char version[]="{r["version"]}"' in (STAGE/'weapon_targets_data.h').read_text()
    assert digest(STAGE/'source-NDF_Win.dat')==r['source_sha256']
    assert digest(STAGE/'NDF_Win.dat')==r['ndf_sha256']
    assert digest(STAGE/'ZZ_Win.dat')==r['loc_sha256']
    original=Edat(STAGE/'source-NDF_Win.dat');candidate=Edat(STAGE/'NDF_Win.dat')
    gameplay = candidate.get(MEMBER)
    if 'amphibious-fx' in r['components']:
        from weapon_targets import amphibious_fx
        before = (STAGE/'before-amphibious-fx.ndfbin').read_bytes()
        assert amphibious_fx.gameplay(before, config['road_speed']) == gameplay
        amphibious_fx.verify(gameplay, config['road_speed'], STAGE/'c625')
        gameplay = before
    if 'zsl-motion-fx' in r['components']:
        from weapon_targets import zsl_motion_fx
        before = (STAGE/'before-zsl-motion-fx.ndfbin').read_bytes()
        assert zsl_motion_fx.build(before) == gameplay
        rigs = Edat(STAGE/'c625/130278/131544/ZZ_1.dat').get(zsl_motion_fx.SKELETONS)
        zsl_motion_fx.verify_sockets(AircraftEditor(gameplay).db, rigs)
        gameplay = before
    if 'combat-update' in r['components']:
        from weapon_targets import combat_update
        gameplay = combat_update.verify_build(STAGE,r,gameplay)
    if 'strike-vision' in r['components']:
        from weapon_targets import strike_vision
        gameplay = strike_vision.verify_build(STAGE,candidate,r,gameplay)
    if 'zubr-motion' in r['components']:
        from weapon_targets import zubr_motion
        before = (STAGE/'before-zubr-motion.ndfbin').read_bytes()
        zubr_motion.verify(before,gameplay,r['zubr_motion'],config['zubr_motion'])
        gameplay = before
    if 'type100-aps-z10-smoke' in r['components']:
        from weapon_targets import defence
        before = (STAGE/'before-defence.ndfbin').read_bytes()
        expected = defence.apply(before,r)[0]
        if 'isolated-smoke-stock' in r['components']:
            from weapon_targets import smoke_stock
            expected = smoke_stock.isolate(expected,r)[0]
        assert expected == gameplay
        gameplay = before
    if 'role-badges' in r['components']:
        from weapon_targets import role_badges
        gameplay = role_badges.verify(STAGE,r,gameplay)
    baseline=AircraftEditor(original.get(MEMBER)).db
    from weapon_targets import smoke_stock
    before_smoke=(STAGE/'before-smoke.ndfbin').read_bytes()
    from weapon_targets import elite_fire
    before_infantry=(STAGE/'before-infantry.ndfbin').read_bytes()
    smoke_units=smoke_stock.verify(before_smoke,before_infantry,r)
    before_apron=(STAGE/'before-apron.ndfbin').read_bytes()
    fire_units=elite_fire.verify(before_infantry,before_apron,r,STAGE)
    from weapon_targets import apron
    from weapon_targets import weapon_icons
    before_icons=(STAGE/'before-weapon-icons.ndfbin').read_bytes()
    from weapon_targets import deck_tabs
    before_tabs=(STAGE/'before-tabs.ndfbin').read_bytes()
    icon_objects=weapon_icons.verify(before_icons,before_tabs,r,STAGE)
    from weapon_targets import ew_balance
    before_ew=(STAGE/'before-ew.ndfbin').read_bytes()
    from weapon_targets import ground055,air055
    before_air=(STAGE/'before-air055.ndfbin').read_bytes()
    before_road=(STAGE/'before-road.ndfbin').read_bytes()
    tab_objects=deck_tabs.verify(before_tabs,before_road,r)
    from weapon_targets import fleet
    before_fleet=(STAGE/'before-fleet.ndfbin').read_bytes()
    air055.verify(before_air,before_fleet,candidate.get(MEMBER),r,STAGE)
    from weapon_targets import lift
    before_lift=(STAGE/'before-lift.ndfbin').read_bytes()
    fleet.verify(before_fleet,before_lift,candidate.get(MEMBER),r,STAGE)
    from weapon_targets import air_atgm, sea_strike
    from copy import deepcopy
    before_strike=(STAGE/'before-strike.ndfbin').read_bytes()
    lift.verify(before_lift,before_strike, candidate.get(MEMBER),r,STAGE)
    replay=deepcopy(r)
    assert sea_strike.build(before_strike,replay,STAGE)[0]==before_ew
    assert all(replay[k]==r[k] for k in ('ammunition','air055','fleet'))
    strike_db=AircraftEditor(candidate.get(MEMBER)).db
    air_atgm.verify(strike_db,r,STAGE)
    assert (STAGE/'air_atgm_data.h').read_text()==air_atgm.header(strike_db,r)
    del strike_db
    ew_balance.verify(before_ew,gameplay,r,STAGE,config['electronic_warfare'])
    from weapon_targets import deck_visitors
    before_visitors=(STAGE/'before-visitors.ndfbin').read_bytes()
    before_craft=(STAGE/'before-craft.ndfbin').read_bytes()
    deck_objects=deck_visitors.verify(before_visitors,before_craft,r,STAGE)
    from weapon_targets import landing
    import copy
    replay=copy.deepcopy(r)
    prev=replay['landing']
    prev['boat']=20290
    prev['cards']=prev['cards'][:7]
    assert landing.build(before_craft,replay,config['landing'],{},extension=True)==before_icons
    assert replay['landing']==r['landing']
    deck_objects.update(prev['replaced'])
    from weapon_targets.campaign_cards import SOF
    deck_objects.update(SOF)
    deck_objects.add(19145)  # private JSDF AAV-7 purchase list
    apron_objects,expected_apron=apron.verify(before_apron,before_visitors,STAGE)
    assert len(smoke_units)==r['smoke_stock']['units']
    d=AircraftEditor(before_smoke).db
    from weapon_targets import card_rows
    assert (STAGE/'showroom_purchases.h').read_text()==card_rows.purchase_header(AircraftEditor(before_ew).db,r)
    # Read the display registry back against actual deployment descriptors,
    # including independently selectable LINK variants.
    cards = r['china']['cards']
    import re
    text = (STAGE/'showroom_units.h').read_text()
    entries = re.findall(r'\{\{([0-9,]+)\}\},(\d+),\{([-0-9,]+)\}',text)
    craft_db=AircraftEditor(before_icons).db
    added = {prev["support"][k] for k in ("YY20", "B21", "E7A", "F47CAP", "F15SE")}
    registry = apron.registry(craft_db, STAGE)
    assert added <= registry.keys()
    expected_apron.update({bytes.fromhex(craft_db.read(i)["DescriptorId"]):registry[i] for i in added})
    lift_db=AircraftEditor(before_ew).db
    full_registry=apron.registry(lift_db,STAGE)
    for rec in r['lift']['cards']:
        if rec['role']!='TRANSPORT_PLANE':continue
        uid=rec['unit']
        assert full_registry[uid]==full_registry[rec['visual']]
        expected_apron[bytes.fromhex(lift_db.read(uid)['DescriptorId'])]=full_registry[uid]
    del lift_db
    assert len(entries) == len(expected_apron)
    assert {bytes(map(int,k.split(','))):(int(v),*map(int,b.split(','))) for k,v,b in entries} == expected_apron
    if expected_apron:
        assert {'FH6J','FH6K','FKJ2','Y20'} <= {c.get('mesh') for c in cards}
    print('PASS showroom GUID, span and six bounds readback',len(entries))
    ships=apron.ships(AircraftEditor(candidate.get(MEMBER)).db,STAGE)
    assert (STAGE/'showroom_ships.h').read_text()==apron.display_header(craft_db,ships,"shipUnits")
    assert len({craft_db.read(uid)["DescriptorId"] for uid in ships})==len(ships)
    if r.get('strait'):
        assert {"CHI","US","NOR"} <= {craft_db.read(uid)["MotherCountry"] for uid in ships}
    print('PASS showroom large ship GUID and complete mesh bounds',len(ships))
    assert config['integrate_top_attack'] and r['missile']
    mechanics=STAGE/'missile'
    assert digest(mechanics/'NDF_Win.dat')==r['missile']['ndf_sha256']
    assert digest(STAGE/'loitering/NDF_Win.dat')==r['taxonomy_input_sha256']==loit['ndf_sha256']
    assert r['missile']['source_sha256']==r['source_sha256']
    subprocess.run([sys.executable,str(ROOT/'development/tools/runtime/missile/verify_data.py'),
                    '--out',str(mechanics),'--source',str(STAGE/'source-NDF_Win.dat')],check=True)
    from loitering.verify_data import verify as verify_loitering
    from loitering.build_data import FX_MEMBER
    verify_loitering(mechanics/'NDF_Win.dat',STAGE/'loitering/NDF_Win.dat',loit)
    old=AircraftEditor(Edat(STAGE/'loitering/NDF_Win.dat').get(MEMBER)).db
    from weapon_targets import link_fx
    assert all(candidate.get(n)==original.get(n) for n in original.entries if n not in (MEMBER,FX_MEMBER,link_fx.BANK))
    link_fx.verify(candidate.get(MEMBER),candidate.get(FX_MEMBER),original.get(link_fx.BANK),candidate.get(link_fx.BANK),r)
    from weapon_targets import artillery_fx
    artillery_fx.verify(candidate.get(MEMBER),original.get(FX_MEMBER),candidate.get(FX_MEMBER),r)
    attached={r['proxies']['artillery']} | {g['proxy'] for g in r['bomb_fx']['groups'].values()}
    assert len(attached)==18 and 'bomb-fx' in r['components']
    index={a['ammo']:a for a in r['ammunition']}
    attached.update(index[int(a)]['missile'] for a,src in r['link_fx']['splits'].items() if src in attached)
    interceptor_index={a['ammo']:a for a in r['interceptors']}
    expected=set(config['fpv_units'])|{config['ztz99a_aps']['unit'],loit['entity']}
    from special_category import airborne
    assert 'airborne-category' in r['components']
    from weapon_targets import strait
    from weapon_targets import infantry_armor
    final_db=AircraftEditor(candidate.get(MEMBER)).db
    if 'ship-movement' in r['components']:
        from weapon_targets import ship_movement
        assert (STAGE/ship_movement.HEADER).read_text()==ship_movement.header(
            final_db, STAGE/'c625/130278/131544/ZZ_1.dat')
    from weapon_targets import water_speed,road_speed
    road_objects=road_speed.verify(before_road,before_air,final_db,r,config['road_speed'])
    water_speed.verify(final_db,r,STAGE)
    fleet_input=AircraftEditor(before_fleet).db
    strait.verify(fleet_input,dict(r,lift={}),STAGE)
    infantry_armor.verify(final_db,r,config['infantry_armor'],STAGE)
    landing.verify(fleet_input,r,config['landing'],final=final_db)
    del fleet_input
    registrations=dict(final_db.read(r['c625']['serializer'])['PactUnitIds'])
    playable=final_db.read(r['c625']['catalog'])['PlayableUnits']
    blue=dict(final_db.read(r['c625']['serializer'])['OtanUnitIds'])
    for card in r['landing']['cards']:
        assert (blue if card['serializer_id']>=1500 else registrations)[card['serializer_id']]=={'ref':card['unit']}
        assert playable.count({'ref':card['unit']})==1
    del final_db
    expected.update(airborne.verify(old,d,r['china']['cards']+r['strait']['cards']+r['airdrop']['cards']))
    from weapon_targets import airdrop
    airdrop.verify(d,r,config['airdrop'])
    assert r['interception']==config['interception']
    assert r['interception']['fallback']=='deny' and r['interception']['radar_multiplier']==1.5
    air,ships=platforms(d)
    planned=list(plan(d,baseline,r,1.5))
    assert [row for row in planned if row['range']>0]==[a for a in r['interceptors'] if a['ammo']<r['fleet']['ammo']]
    for row in planned:
        i=row['ammo']
        a=d.read(i)
        assert a.get('PorteeMaximaleProjectile',0)==struct.unpack('<f',struct.pack('<f',row['range']))[0],i
        if i in air and guns.family(a):assert not row['range']
        if i in ships and i<len(baseline.o) and baseline.read(i).get('PorteeMaximaleProjectile'):
            assert row['role']=='SHIP_DEF'
    naval_shells={i for i in ships if d.read(i).get('TypeArme')==guns.NAVAL_GUN}
    assert naval_shells and naval_shells=={i for i,x in index.items() if x['missile']==r['proxies']['naval_shell']}
    from weapon_targets.c625 import verify
    verify(old,d,ground055.previous(r),config['c625'],STAGE)
    from weapon_targets import china
    base_ground=(STAGE/'before-ground055.ndfbin').read_bytes()
    china.verify(AircraftEditor(base_ground).db,ground055.previous(r),STAGE,base_ground)
    ground055.verify(base_ground,before_smoke,candidate.get(MEMBER),r,STAGE)
    from weapon_targets import cruise
    cruise.verify(d,r,config['cruise'])
    if 'pcl' in r['china']:
        for unit in (18882,18893):
            ride=body(d,dict(d.read(unit)['Modules'])['Transportable'])
            assert all(baseline.o[i]==d.o[i] for i in (unit,ride))
    from weapon_targets import naval
    naval.verify(d,r['naval'])
    expected.add(r['naval']['main'])
    from weapon_targets import full_salvo
    full_salvo.verify(old,d,r,config['full_salvo'])
    expected.update(p['unit'] for p in r['full_salvo']['planes'] if p['unit']<len(old.o))
    from weapon_targets.type100 import RESTORE
    expected.update(RESTORE)
    from weapon_targets import wujing
    if any(c['id']==wujing.ID for c in r['china']['cards']):
        # wz8.verify compares every entry against the original damage table.
        expected.add(wujing.TABLE)
    expected.update(china.RETIRED.values())
    expected.update(card_rows.verify(old,d,r))
    from weapon_targets import unarmed_air
    unarmed_air.verify(d,r)
    from fpv.build_data import unpack_ndf
    from reader import names
    raw,sections=unpack_ndf(candidate.get(MEMBER))
    section=lambda key:bytes(raw[sections[key][0]:sum(sections[key])])
    tokens=names(section('TRAN'))
    tree=section('EXPR')
    for kind in ('Unit','Company'):
        token=tokens.index(f'Descriptor_{kind}_RD_SPECIAL_C625E_CHI')
        assert tree.count(struct.pack('<III',token,r['c625'][kind.lower()],0))==1
    expected.update((r['c625']['serializer'],r['c625']['catalog']))
    for split in r['platform_splits']:
        a=d.read(split['source']);copy=d.read(split['ammo'])
        assert copy==dict(a,DescriptorId=copy['DescriptorId'],MissileDescriptor={'ref':split['missile']},PorteeMaximaleProjectile=0.)
        assert copy['DescriptorId']!=a['DescriptorId']
        projectile=d.read(split['missile']);src=d.read(a['MissileDescriptor']['ref'])
        assert projectile==dict(src,DescriptorId=projectile['DescriptorId'])
        assert projectile['DescriptorId']!=src['DescriptorId']
        for m in split['mounts']:
            assert old.read(m)['Ammunition']['ref']==split['source']
            assert d.read(m)==dict(old.read(m),Ammunition={'ref':split['ammo']})
            expected.add(m)
    fixed=set(r['fixed_wing'])
    for entry in index.values():
        if entry['kind'] in (Kind.RADAR_AA,Kind.RADAR_AAM):
            assert (entry['missile'] in fixed)==(entry['kind']==Kind.RADAR_AAM)
    for uid, mount, _, plane in aa_mounts(old):
        aid=d.read(mount)['Ammunition']['ref']
        assert (d.read(aid)['MissileDescriptor']['ref'] in fixed)==plane,(uid,mount,aid)
        if old.read(uid).get('UnitMovingType')==9 and old.read(aid).get('PorteeMaximaleProjectile'):
            assert interceptor_index[aid]['group']=='SHIP_DEF'
    assert index[133466]['kind']==int(Kind.GUIDED_BOMB)  # IL-102 LINK
    renamed={pair[key] for pair in (r['missile'],r['missile']['hj8'])
             for key in ('ammo','top_ammo')} if 'tgs' in r['components'] else set()
    retyped=guns.reclassifications(old)
    assert not guns.reclassifications(d)
    expected.update(retyped)
    for i in range(len(old.o)):
        if old.cls(i)!='TAmmunition':continue
        if i in RESTORE:
            # These two gun entries are compared in full with the stock archive in type100.verify.
            assert i in (88703,88704)
            continue
        a=old.read(i);kind=Kind.LOITERING if i in config['loitering_ammunition'] else classify_in_db(old,a)
        after=d.read(i)
        range_changed=after.get('PorteeMaximaleProjectile',0.)!=a.get('PorteeMaximaleProjectile',0.)
        if i in naval_shells:kind=Kind.INDIRECT
        if range_changed:expected.add(i)
        if kind==Kind.OTHER:
            if i in retyped:
                a=dict(a,TypeArme=retyped[i])
            assert {k:v for k,v in after.items() if k!='PorteeMaximaleProjectile'}=={k:v for k,v in a.items() if k!='PorteeMaximaleProjectile'},i
            continue
        entry=index[i];assert entry['kind']==int(kind)
        ignore={'MissileDescriptor','PorteeMaximaleProjectile'}
        if i in renamed:
            assert after['Name']!=a['Name']
            ignore.add('Name')
        assert {k:v for k,v in after.items() if k not in ignore}=={k:v for k,v in a.items() if k not in ignore},i
        missile=entry['missile'];m=d.read(missile);mods=dict(m['Modules'])
        assert d.cls(missile)=='TUniteDescriptor'
        assert d.read(body(d,mods['TypeUnit']))['TypeUnitValue']==ROLE_BASE+int(kind)
        flags=d.read(body(d,mods['Flags']))['InitialFlagSet']
        assert {10,57,109}.issubset(flags) and 78 not in flags
        assert d.read(body(d,mods['Position']))['InGeoDb'] is True
        assert d.read(body(d,mods['Damage']))['MaxDamages']>0
        if entry['representation']=='managed-loitering':
            assert i in config['loitering_ammunition'] and missile==loit['entity']
            assert after==a and not any(k in mods for k in ('GuidedMissile','MouvementHandler','CompanyUnit','Selection'))
            assert all(k in mods for k in ('ApparenceModel','Scanner','ScannerConfiguration','Visibility'))
            assert d.read(body(d,mods['Damage']))['MaxDamages']==3
        elif entry['native_missile'] is not None:
            assert after['MissileDescriptor']=={'ref':missile};expected.add(i)
            previous=dict(old.read(entry['native_missile'])['Modules'])
            assert mods['MouvementHandler']==previous['MouvementHandler']
            assert mods['GuidedMissile']==previous['GuidedMissile']
        else:
            assert {k:v for k,v in after.items() if k!='PorteeMaximaleProjectile'}=={k:v for k,v in a.items() if k!='PorteeMaximaleProjectile'},i
            assert not any(k in mods for k in ('GuidedMissile','MouvementHandler'))
            assert ('ApparenceModel' in mods)==(missile in attached)
    for uid in config['fpv_units']:
        u=d.read(uid);ou=old.read(uid);mods=dict(u['Modules']);om=dict(ou['Modules'])
        assert {k:v for k,v in u.items() if k!='Modules'}=={k:v for k,v in ou.items() if k!='Modules'}
        assert {k:v for k,v in mods.items() if k!='TypeUnit'}=={k:v for k,v in om.items() if k!='TypeUnit'}
        assert d.read(body(d,mods['TypeUnit']))['TypeUnitValue']==ROLE_FPV
        assert d.cls(body(d,mods['MouvementHandler']))=='TMouvementHandlerHelicopterDescriptor'
    from weapon_targets.fpv_control import verify_ring
    private_names = china.private_menu_names(old,d,r)
    verify_ring(old,d,r['fpv_control'],private_names)
    expected.update(r['fpv_control']['operators'])
    expected.update(private_names)
    changed={i for i in range(len(old.o)) if old.o[i]!=d.o[i]}
    assert changed==expected
    root_changed={i for i in range(len(baseline.o)) if baseline.o[i]!=d.o[i]}
    assert root_changed=={i for i in expected if i<len(baseline.o)}|{20194,20544,loit['unit']}
    air_legacy={i for i,_,_ in r['air055']['missiles'] if i<len(baseline.o)}
    assert len(air_legacy)==25 and {127437,127438}<=air_legacy
    assert all(baseline.read(i)['Name']==baseline.read(127438)['Name'] for i in air_legacy-{127437})
    prior_fpv = {127440,133647} if 'role-badges' in r['components'] else set()
    fleet_legacy={i for i in fleet.LARGE if i<len(baseline.o)}
    assert sorted(root_changed|air_legacy|prior_fpv|fleet_legacy|{i for i in set(smoke_units)|fire_units|apron_objects|deck_objects|icon_objects|tab_objects|road_objects if i<len(baseline.o)})==r['modified_original_objects']
    verify_integrated_missiles(d,r,index)
    assert set(r['categories'])=={k.name for k in Kind if k!=Kind.OTHER}
    verify_aps(old,d,r['aps'],config['ztz99a_aps'])
    verify_tags(AircraftEditor(before_ew).db,r,config['ammo_tags'])
    exe=GAME/'WarGame3.exe';assert digest(exe)=='5eaa6d6168c9570ff9789bffb3b2cc16fd908be61263b12fcc1e8b2f09efc75d'
    pe=pefile.PE(str(exe));im=pe.get_memory_mapped_image();base=pe.OPTIONAL_HEADER.ImageBase
    # Terrain event, original speed dispatch for movement classes 7/8,
    # and the downstream native terrain multiplier (effect 3).
    assert im[0xae534d-base:0xae5361-base]==bytes.fromhex('8b45e88b4de08b4004ff701ce8a2b2fcffd95de0')
    assert im[0xab06a8-base:0xab06b0-base]==struct.pack('<II',0xab063b,0xab065d)
    assert im[0xae5376-base:0xae537d-base]==bytes.fromhex('6a03e8a3630300')
    # Supply module vtable and capacity -> stock initialisation used by refill_oiler.
    assert struct.unpack_from('<I',im,0x19b9f60+11*4-base)[0]==0xcf33b0
    assert im[0xcf33ca-base:0xcf33d9-base]==bytes.fromhex('f30f104118f30f114614f30f114618')
    control=r['fpv_control']
    assert control==config['fpv_control'] and control['radius_m']==3500
    assert [d.read(i)['ClassNameForDebug'] for i in control['operators']]==[
        'Unit_CHI_Rangers','Unit_RD_SPECIAL_18889','Unit_US_SEAL','Unit_NK_Scouts']
    aura=r['sx250_aura']
    assert aura==config['sx250_aura'] and aura['ecm_points']==20
    assert d.read(aura['unit'])['ClassNameForDebug']=='Unit_RD_EW_SX250'
    # Fixed-ride FPV operators are added after the original smoke snapshot.
    operator_db=AircraftEditor(before_ew).db
    def guid(i):
        return '{'+','.join(str(x) for x in bytes.fromhex(operator_db.read(i)['DescriptorId']))+'}'
    ew=(STAGE.parent/'electronic-warfare/ew_data.h').read_text()
    assert 'jammer_guid'+guid(aura['unit'])+';' in ew
    header_text=(STAGE/'weapon_targets_data.h').read_text()
    assert '\n'.join(full_salvo.header(r['full_salvo'],lambda i:'{'+guid(i)+'}')) in header_text
    # CE1830 uses a 12-word cdecl frame. The order's temporary class 5
    # must resolve to HA range (+7c), independently of scanner channel 4.
    assert im[0xcdf121-base:0xcdf124-base]==bytes.fromhex('83c430')
    assert struct.unpack_from('<I',im,0xc2baa8+4*4-base)[0]==0xc2ba87
    assert im[0xc2ba87-base:0xc2ba8d-base]==bytes.fromhex('d9417cc20400')
    assert im[0xcedc2c-base:0xcedc38-base]==bytes.fromhex('f30f1086ac0100000f2f4744')
    operators=list(control['operators'])
    if 'recon' in r['china']:
        operators.extend(r['china']['recon'][k] for k in ('operator','armed'))
    operators+=lift.copies(r,operators)
    assert 'limited_operators{{'+','.join('{'+guid(i)+'}' for i in operators)+'}};' in header_text
    # Retail reads a target entity ID, then size and ECM separately. The
    # adapter replaces just the latter getter within the existing hit roll.
    assert struct.unpack_from('<I',im,0x19b4834-base)[0]==0xc8f700
    assert im[0xc8f831-base:0xc8f83c-base]==bytes.fromhex('8b7310f30f1145e88d4e60')
    assert im[0xc8f84e-base:0xc8f856-base]==bytes.fromhex('8d4e60dec1d95de0')
    assert im[0xc8f85b-base:0xc8f861-base]==bytes.fromhex('8b88dc000000')
    assert im[0xb9c0d0-base:0xb9c0d4-base]==bytes.fromhex('d94144c3')
    checks=[]
    assert struct.unpack_from('<I',im,0xc2baa8+5*4-base)[0]==0xc2ba8d
    assert im[0x11db74a-base:0x11db751-base]==bytes.fromhex('8d8560ffffff50')
    assert im[0x11db797-base:0x11db7a0-base]==bytes.fromhex('8b4de03b812c010000')
    # Validate the retail image before the signed extension takes ownership.
    assert im[0xb50460-base:0xb50467-base]==bytes.fromhex('8d8188000000c3')
    for target,sites in ((0xbc3030,(0x11db751,)),(0xbccd60,(0x11db792,)),(0xd7baf0,(0xd89b60,)),(0xda5b90,(0xb54c13,0xc2bacb,0xd87d05,0xd8cfc9)),(0xce1830,(0xcdf11c,)),(0xcd7580,(0xcdf148,)),(0xce3440,(0xd8df86,)),
                         (0xb9ce00,(0x12bee41,0x12bfda3)),(0x12cdd60,(0x12bef1e,0x12bfec3)),
                         (0xab2990,(0xb559b3,)),(0xab4f70,(0xab2a92,)),(0xb99710,(0xba70de,)),(0xab0020,(0xc66f68,)),
                         (0xb996e0,(0xc66faa,)),(0xb006d0,(0xb99808,)),(0x11c9ee0,(0x11cee9b,0x11cecf6)),(0xb31620,(0xb3157e,)),
                         (0xb9c0d0,(0xc8f861,)),(0xc83900,(0xcf8672,)),(0xcfa120,(0xcf96d0,)),(0xcf7fe0,(0xcdf2e3,0xce1b50)),(0xcf81f0,(0xc71ad5,0xc821d8)),
                         (0xb50460,(0xb1d4c2,)),(0xcbe370,(0x11f0670,)),(0x731110,(0x11f0790,0x11f093f,0x11f0976)),
                         (0xda2c70,(0xc44143,0xd87e24,0xd8bb6d,0xd8d8e4,0xdaee0b))):
        for site in sites:
            expected_bytes=b'\xe8'+struct.pack('<i',target-site-5)
            assert im[site-base:site-base+5]==expected_bytes,hex(site)
            checks.append({'site':hex(site),'target':hex(target),'bytes':expected_bytes.hex()})
    # Game turret order wrapper takes a unit and a manual-order flag. It
    # resolves the prior target and delegates to the native change routine.
    for addr,code in [(0xd8f970,'8a442408'),(0xd8f986,'8d8e20010000'),
                      (0xd8f99e,'e8bde6ffff'),(0xd8f9a4,'c20800')]:
        assert im[addr-base:addr-base+len(bytes.fromhex(code))]==bytes.fromhex(code),hex(addr)
    assert im[0xcf81e4-base:0xcf81e7-base]==bytes.fromhex('c22c00')
    assert im[0xcf83dd-base:0xcf83e0-base]==bytes.fromhex('c23000')
    result=dict(status='passed',ndf_sha256=r['ndf_sha256'],loc_sha256=r['loc_sha256'],
                categories=r['categories'],fpv_role=ROLE_FPV,original_changes=len(root_changed),
                components=r['components'],top_attack_integrated=True,loitering_integrated=True,
                tag_counts=r['ammo_tags']['counts'],native_calls=checks,installed=False,combat_tested=False)
    (STAGE/'verification.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result))


def verify_tags(d,r,spec):
    # Rebuild from the packed archive, not the editor's pending patches.
    tags=catalog(d,r,spec)
    assert tags==r['ammo_tags'] and 'ammo-tags' in r['components']
    compiled=(STAGE/'weapon_targets_data.h').read_text()
    assert '\n'.join(header(tags)) in compiled
    from weapon_targets import panel_tags
    from formats import dictionary
    assert '\n'.join(panel_tags.header(d,r)) in compiled
    loc=Edat(STAGE/'ZZ_Win.dat')
    languages=[dictionary(loc.get(n)) for n in loc.entries if n.endswith(r'\localisation\unites.dic')]
    from weapon_targets import china
    from weapon_targets import fleet
    priority = china.menu_tokens(d,r)
    assert languages and len(panel_tags.labels())==6
    for lang in languages:
        assert lang[fleet.YJ18].decode('utf-16le')=='YJ-18A'
        for uid, (_, t) in priority.items():
            label = lang[bytes.fromhex(t)].decode('utf-16le')
            command = 'CommandManager' in dict(d.read(uid)['Modules'])
            assert label.startswith(' ') and label.count('#command') == int(command), (uid, label)
            assert label.startswith(' #command ') == command, (uid, label)
        assert all(lang[k]==v for k,v in panel_tags.labels().items())
        for row in tags['ammo']:
            name=lang.get(bytes.fromhex(d.read(row['id']).get('Name','')),b'').decode('utf-16le')
            assert '[TGS]' not in name and '[LINK]' not in name,(row['id'],name)
            assert not name.rstrip().endswith((' LINK',' TGS')),(row['id'],name)
    ammo={row['id']:row for row in tags['ammo']}
    targets={row['id']:row for row in tags['targets']}
    shown=panel_tags.capabilities(d,r)
    for profile in r['china']['link_air']:
        i=profile['ammo']
        projectile=d.read(i)['MissileDescriptor']['ref']
        assert projectile==ammo[i]['entity']
        modules=dict(d.read(projectile)['Modules'])
        assert all(modules.get(k) for k in ('Visibility','Scanner','ScannerConfiguration')),i
        assert shown.get(i)==(True,True),i
    print('Weapon panel: all guided LINK profiles have observers',len(r['china']['link_air']))
    if 'pcl' in r['china']:
        roster={c['serializer_id']:c for c in r['china']['cards']}
        keys=[bytes.fromhex(d.read(i)['NameInMenuToken']) for i in (18882,18893,roster[1047]['unit'])]
        for lang in languages:
            assert [lang[k].decode('utf-16le') for k in keys]==["LÌ JIÀN '90",'LÌ JIÀN'," lijian '20"]
        for sid in (1044,1045):
            for index,weapon in enumerate(roster[sid]['equipment']):
                key=bytes.fromhex(d.read(weapon['ammo'])['Name'])
                assert all(lang[key].decode('utf-16le')==weapon['label'] for lang in languages)
                flags=set(ammo[weapon['ammo']]['tags'])
                assert 'PROXY' in flags and 'AUTO_ACQUIRE' not in flags
                assert flags & {'DATALINK','OWN_VISION'}==({'DATALINK','OWN_VISION'} if sid==1045 else set())
                assert flags & {'ILLUMINATION','EFFECT_ONLY'}==({'ILLUMINATION','EFFECT_ONLY'} if index else set())
    light={x['ammo'] for x in r['interceptors'] if x['role']=='LIGHT_MG'}
    limited={i for i,a in ammo.items() if 'FPV_ONLY' in a['tags']}
    gun_tags=set(guns.TAGS.values())
    fixed,_=platforms(d)
    sensitive={i for i,row in ammo.items() if 'ECM_SENSITIVE' in row['tags']}
    loiter={r['loitering']['ammo'],r['loitering']['heat_ammo']}
    laser_bombs={c['equipment'][0]['ammo'] for c in r['china']['cards'] if c['name']=='GJ-11 LGB'}
    for i,row in ammo.items():
        a=d.read(i)
        types=gun_tags.intersection(row['tags'])
        guided=(a.get('ProjectileType')==5 and 'INVENTORY' not in row['tags']
                and i!=r['full_salvo']['command'])
        radar=a.get('Guidance')==1
        aa_gun=(i not in fixed and (
            ('GUN_AUTOCANNON' in types and (radar or a.get('PorteeMaximaleHA',0)>0))
            or (radar and a.get('TypeArme')==guns.NAVAL_GUN)))
        # Independent NDF check, including the two SALH ADATS entries.
        token=a.get('Caliber')
        semi=guided and (token=='b7999ab7d9010000' or
                         (token=='b7999a1c00000000' and not a.get('IsFireAndForget')
                          and row['kind'] in ('IR_AA','RADAR_AA','RADAR_AAM')))
        ir=(guided and row['kind']=='IR_AA' and not semi and token!='92b5740000000000') or (aa_gun and not radar)
        laser=guided and (token=='92b5740000000000' or i in laser_bombs)
        assert ('SALH' in row['tags'])==laser,(i,row)
        assert ('SARH' in row['tags'])==semi,(i,row)
        assert ('ECM_EXEMPT_IR' in row['tags'])==ir,(i,row)
        assert (i in sensitive)==((guided or aa_gun or i in loiter) and not (semi or laser or ir)),(i,row)
        assert len(types)==int(a.get('TypeArme') in guns.GUN_TYPES and not a.get('ProjectileType')),i
        assert (i in limited)==(i in light),i
        if i in light:assert types & {'GUN_LMG','GUN_MMG'}
        if types:
            assert ('GUN_AUTOCANNON' in types)==(guns.CALIBER_MM[a['Caliber']]>=20),i
            if 'GUN_AUTOCANNON' not in types and guns.is_ap(a):
                assert a['TypeArme']==guns.HMG and 'GUN_HMG' in types,i
    for i in (82239,82240,82316,82317):
        assert d.read(i)['TypeArme']==guns.HMG and 'GUN_HMG' in ammo[i]['tags']
    assert 'GUN_MMG' in ammo[90546]['tags'] and 'GUN_AUTOCANNON' in ammo[89859]['tags']
    assert all('DIRECT' in ammo[i]['tags'] for i in limited)
    print('PASS: FPV-only interception on',len(limited),'light/medium MG records')
    assert {92265,r['full_salvo']['ammo'],r['c625']['aa'],r['c625']['gun']} <= sensitive
    assert not ({81234,81375,83200,85634,85146,85147,91867,133466}|laser_bombs) & sensitive
    print('PASS: ECM on',len(sensitive),'records, including both loitering payloads')
    tgs={pair[key] for pair in (r['missile'],r['missile']['hj8']) for key in ('ammo','top_ammo')}
    if 'tgs' in r['components']:
        gj={c['equipment'][0]['ammo'] for c in r['china']['cards'] if c['name'] in ('GJ-11 ATGM','GJ-11 LGB')}
        assert len(gj)==2 and all('DATALINK' in ammo[i]['tags'] and 'TOP_ATTACK' not in ammo[i]['tags'] for i in gj)
        tgs.update(gj)
    assert {i for i,a in ammo.items() if 'TGS' in a['tags']}==tgs
    assert {i for i,t in targets.items() if 'TGS' in t['tags']}=={ammo[i]['entity'] for i in tgs}
    assert set(ammo)=={i for i in range(len(d.o)) if d.cls(i)=='TAmmunition'}
    private_bodies={r['chi46']['ch901']} if 'chi46' in r else set()
    assert set(targets)==set(r['fpv_units'])|{a['missile'] for a in r['ammunition']}|private_bodies
    assert {i for i,a in ammo.items() if 'APS' in a['tags']}=={r['aps']['ammo']}
    assert {i for i,t in targets.items() if 'PROTECTED' in t['tags']}=={r['aps']['missile']}
    assert {i for i,t in targets.items() if 'FPV' in t['tags']}==set(r['fpv_units'])
    assert {i for i,t in targets.items() if 'FIXED_WING_AAM' in t['tags']}==set(r['fixed_wing'])
    assert {i for i,a in ammo.items() if 'PROXY' in a['tags']}=={
        row['ammo'] for row in r['ammunition'] if row['representation']=='native-shot-proxy'}
    for row in r['ammunition']:
        a=ammo[row['ammo']];t=targets[row['missile']]
        assert a['entity']==row['missile'] and a['kind']==t['kind']==Kind(row['kind']).name
        for item in a,t:
            assert ('TARGETABLE' in item['tags'])==(row['ammo']!=r['aps']['ammo'])
    for key in ('gun','aa'):
        assert 'DATALINK' in ammo[r['c625'][key]]['tags']
    direct=r['proxies']['direct_rocket']
    assert {'DIRECT','ROCKET'}<=set(targets[direct]['tags'])
    assert 'DIRECT' not in targets[r['proxies']['5']]['tags']
    assert all((a['entity']==direct)==({'DIRECT','ROCKET'}<=set(a['tags']))
               for a in ammo.values() if a['kind']=='INDIRECT')
    special={a['name']:set(a['tags']) for a in ammo.values() if 'name' in a}
    assert {'DATALINK','OWN_VISION','HE','BOMB'}<=special['LINK']
    assert {'SMOKE','FIREFIGHTING'}<=special['FIRE']
    for key in ('ILLUM order','ILLUM effect'):
        assert 'ILLUMINATION' in special[key] and not special[key]&{'HEAT','CLUSTER','SMOKE'}
    assert special['FPV stock']=={'NO_DIRECT_DAMAGE','INVENTORY'}
    assert 'HEAT' in special['FPV HEAT'] and 'HE' in special['FPV HE']
    loit=r['loitering']
    assert 'HE' in ammo[loit['ammo']]['tags'] and 'HEAT' in ammo[loit['heat_ammo']]['tags']
    shared=set(targets[loit['entity']]['tags'])
    if 'chi46' in r:
        ch=targets[r['chi46']['ch901']]
        assert ch['kind']=='LOITERING' and set(ch['tags'])==shared
        assert ch['guid']!=targets[loit['entity']]['guid']
        for p in r['chi46']['ground']:
            a=ammo[p['ammo']]
            assert a['kind']=='CRUISE' and a['entity']==p['entity']
            modules=dict(d.read(p['entity'])['Modules'])
            assert not {'Scanner','ScannerConfiguration','Visibility'}.intersection(modules)
            assert d.read(body(d,modules['Position']))['InGeoDb']
            assert d.read(body(d,modules['Damage']))['MaxDamages']==3
            assert ('DATALINK' in a['tags'])==(p['entity']!=r['cruise']['entity'])
    assert 'VARIABLE_PAYLOAD' in shared and not shared&{'HEAT','HE'}
    print(f'PASS: {len(ammo)} ammunition and {len(targets)} target profiles; legacy roles and proxies preserved')


def verify_integrated_missiles(d,r,index):
    assert (STAGE/'missile_data.h').read_bytes()==(STAGE/'missile/missile_data.h').read_bytes()
    for m in (r['missile'],r['missile']['hj8']):
        ammo=d.read(m['ammo']);top=d.read(m['top_ammo'])
        assert ammo['IsFireAndForget'] and top['IsFireAndForget']
        assert ammo['DescriptorId']==m['ammo_guid'] and top['DescriptorId']==m['top_ammo_guid']
        assert {k:v for k,v in ammo.items() if k!='DescriptorId'}=={k:v for k,v in top.items() if k!='DescriptorId'}
        for key in ('ammo','top_ammo'):
            entry=index[m[key]];assert entry['kind']==int(Kind.ATGM)
            assert entry['native_missile']==m['missile']
            mods=dict(d.read(entry['missile'])['Modules'])
            assert mods['MouvementHandler']=={'ref':m['movement']}
        wm=d.read(body(d,dict(d.read(m['unit'])['Modules'])['WeaponManager']))
        mounted=[d.read(mr['ref'])['Ammunition']['ref'] for tr in wm['TurretDescriptorList']
                 for mr in d.read(tr['ref'])['MountedWeaponDescriptorList']]
        assert m['ammo'] in mounted and m['top_ammo'] not in mounted
    assert r['missile']['terminal_multiplier']==r['missile']['hj8']['terminal_multiplier']==1.2


def verify_aps(old,d,r,c):
    uid=c['unit'];u=d.read(uid);before=old.read(uid);mods=dict(u['Modules']);om=dict(before['Modules'])
    from weapon_targets.china import RETIRED
    if uid in RETIRED.values():
        before=dict(before,ShowInMenu=[False]*5,MaxPacks=0,MaxDeployableAmount=[0]*5)
    assert {k:v for k,v in u.items() if k!='Modules'}=={k:v for k,v in before.items() if k!='Modules'}
    assert {k:v for k,v in mods.items() if k not in ('WeaponManager','ApparenceModel')}=={
        k:v for k,v in om.items() if k not in ('WeaponManager','ApparenceModel')}
    wm=d.read(body(d,mods['WeaponManager']));ow=old.read(body(old,om['WeaponManager']))
    stock=c['stock'];assert wm['Salves'][stock]==c['rounds']==4
    assert wm['Salves'][:stock]+wm['Salves'][stock+1:]==ow['Salves'][:stock]+ow['Salves'][stock+1:]
    assert {k:v for k,v in wm.items() if k not in ('TurretDescriptorList','Salves')}=={
        k:v for k,v in ow.items() if k not in ('TurretDescriptorList','Salves')}
    assert wm['TurretDescriptorList'][:-1]==ow['TurretDescriptorList']
    assert wm['TurretDescriptorList'][-1]=={'ref':r['turret']}
    turret=d.read(r['turret'])
    assert turret['TagIndex']==c['turret_index'] and turret['Tag']==f"tourelle{c['turret_index']}"
    for key,value in (('VitesseRotation',math.radians(c['rotation_deg_per_second'])),
        ('AngleRotationMax',2*math.pi),('AngleRotationMinPitch',math.radians(c['pitch_min_deg'])),
        ('AngleRotationMaxPitch',math.radians(c['pitch_max_deg']))):
        assert math.isclose(turret[key],value,rel_tol=1e-6)
    assert len(turret['MountedWeaponDescriptorList'])==1
    mount=d.read(r['mount']);assert turret['MountedWeaponDescriptorList'][-1]=={'ref':r['mount']}
    assert mount['SalvoStockIndex']==stock and mount['SalvoStockIndex_ForInterface']==-1
    assert mount['EffectTag']==c['effect_tag']
    a=d.read(r['ammo']);q=old.read(c['supply_donor_ammo'])
    for key in ('SupplyCost','NbTirParSalves','AffichageMunitionParSalve','HitRollRule',
                'TempsEntreDeuxTirs','TempsEntreDeuxFx','TempsEntreDeuxSalves',
                'IsFireAndForget','Arme','PhysicalDamages','MissileTimeBetweenCorrections'):
        assert a.get(key)==q.get(key),(key,a.get(key),q.get(key))
    assert a.get('Guidance',0)==0 and a['ProjectileType']==5 and not a['AffichageMenu']
    assert math.isclose(a['TempsDeVisee'],c['aim_seconds'],rel_tol=1e-6)
    assert r['range_m']==c['range_m']
    for key in ('PorteeMaximaleTBA','PorteeMaximaleProjectile'):
        assert math.isclose(a[key],c['range_m']*520./7.,rel_tol=1e-6)
    assert not any(a.get(k,0) for k in ('PorteeMaximale','PorteeMaximaleHA','PorteeMaximaleBateaux',
        'PorteeMinimale','PorteeMinimaleTBA','PorteeMinimaleHA','PorteeMinimaleProjectile','PorteeMinimaleBateaux'))
    mm=dict(d.read(r['missile'])['Modules']);qm=dict(old.read(q['MissileDescriptor']['ref'])['Modules'])
    assert not any(k in mm for k in ('ApparenceModel','GroupeCombat'))
    assert all(mm[k]==qm[k] for k in ('GuidedMissile','MouvementHandler'))
    assert mm=={k:v for k,v in qm.items() if k!='ApparenceModel'}
    assert 'Damage' not in mm and not d.read(body(d,mm['Position'])).get('InGeoDb')
    assert 57 not in d.read(body(d,mm['Flags']))['InitialFlagSet']
    assert a['MissileDescriptor']=={'ref':r['missile']} and r['missile']!=q['MissileDescriptor']['ref']
    source_app=old.read(body(old,om['ApparenceModel']));oc=old.read(source_app['Depiction']['ref'])
    old_template=old.read(oc['DepictionTemplate']['ref']);new_template=d.read(r['appearance_template'])
    assert {k:v for k,v in new_template.items() if k!='Actions'}=={k:v for k,v in old_template.items() if k!='Actions'}
    assert new_template['Actions'][:-1]==old_template['Actions']
    assert new_template['Actions'][-1]==[[c['effect_tag'],'tir','1'],{'ref':r['effect']}]
    parts=d.read(r['effect'])['SubHappenings'];assert parts[1]=={'ref':59045}
    firing=d.read(parts[0]['ref']);assert d.cls(parts[0]['ref'])=='TFiringHappening'
    for key in ('TargetPositionPhysicalPropertyName','FlyingTimeAndHitPhysicalPropertyName'):
        assert firing[key]==turret[key]
    assert firing['ActionDescriptor']=={'ref':r['launch']}
    assert d.read(r['launch'])['SousMobile']==c['anchor']=='Axe_Canon_01'
    old_fx=next(v['ref'] for k,v in old_template['Actions'] if k==['weapon_effet_tag1','tir','1'])
    old_seq=old.read(old_fx)['SubHappenings'][0]['ref']
    old_launch=old.read(old.read(old_seq)['ActionDescriptor']['ref'])
    assert d.read(r['fxcall'])['Action']==old.read(old_launch['EffetToLaunch']['ref'])['Action']
    assert r['target_kinds']==['SEAD','ATGM']


if __name__=='__main__': verify()
