"""Build taxonomy and targetable ordnance above FPV variants. Never install."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from airborne_ew.build_data import AircraftEditor, digest, token
from fpv.build_data import ROOT, Edat, MEMBER, extend_dictionary
from fpv.deploy import ACTIVE
from awacs.build_data import body
from weapon_targets.classification import Kind, ROLE_FPV, ROLE_BASE, LABELS, classify_in_db, ROCKET_POD
from weapon_targets.aps import APSEditor, recipe as aps_recipe
from weapon_targets.interception import recipe as interception_recipe, separate_air_targets

STAGE = ROOT/'development/build/weapon-targets'
LOWER = STAGE.parent/'fpv-variants'
CONFIG = ROOT/'development/mod/weapon_targets.json'


def split_rockets(packed,result):
    # Append after the playable units to preserve the 0.25 object numbering.
    e=APSEditor(packed)
    common=result['proxies'][str(int(Kind.INDIRECT))]
    direct=e.clone(common,'weapon-targets/v1/proxy/DIRECT_ROCKET')
    e.patch(direct,ClassNameForDebug='Projectile_RD_WT_DIRECT_ROCKET',
            _ShortDatabaseName='Descriptor_Projectile_RD_WT_DIRECT_ROCKET')
    assert direct in e.topo
    result['proxies']['direct_rocket']=direct
    for row in result['ammunition']:
        if row['missile']!=common:continue
        a=e.db.read(row['ammo'])
        if a.get('TypeArme')==ROCKET_POD and not a.get('ProjectileType',0):
            row['missile']=direct
    return e.finish()


def recipe(e, config):
    d = e.db
    # The interception flags we add are not an original ASM signature. Refuse
    # classified input rather than re-inferring its types from those flags.
    if any('_WT_' in d.read(i).get('ClassNameForDebug','') or
           d.read(i).get('ClassNameForDebug')=='Projectile_RD_ZTZ99A_APS'
           for i in range(len(d.o)) if d.cls(i)=='TUniteDescriptor'):
        raise ValueError('Already classified input; rebuild from the fpv-variants baseline')
    labels = {}
    ammo = [(i, d.read(i)) for i in range(len(d.o)) if d.cls(i) == 'TAmmunition']
    records, copies, fpvs, proxies = [], {}, [], {}
    prefix = 'weapon-targets/v1/'

    def role(kind):
        name = 'FPV' if kind == 'fpv' else LABELS[kind]
        value = ROLE_FPV if kind == 'fpv' else ROLE_BASE+int(kind)
        label = token(prefix+name)
        labels[label] = name.encode('utf-16le')
        typ = e.clone(102864, prefix+'role/'+str(kind))
        e.patch(typ, TypeUnitValue=value, TypeUnitHintToken=label.hex(), GenerateName=False)
        return typ

    roles = {k: role(k) for k in Kind if k not in (Kind.OTHER,Kind.CRUISE)}
    fpv_hint = token(prefix+'FPV'); labels[fpv_hint] = 'FPV / DRONE'.encode('utf-16le')
    for uid in config['fpv_units']:
        u = d.read(uid)
        assert 'FPV' in u['ClassNameForDebug'], (uid, u['ClassNameForDebug'])
        mods = dict(u['Modules'])
        src = body(d, mods['TypeUnit'])
        typ = e.clone(src, prefix+f'fpv-role/{uid}')
        e.patch(typ, TypeUnitValue=ROLE_FPV, TypeUnitHintToken=fpv_hint.hex())
        # Spawned-unit selectors already use Selection=[]; preserve that gate.
        if d.cls(mods['TypeUnit']['ref']) == 'TModuleSelector':
            selector = e.clone(mods['TypeUnit']['ref'], prefix+f'fpv-selector/{uid}')
            e.patch(selector, Default=e.ref(typ)); mods['TypeUnit'] = e.ref(selector)
        else:
            mods['TypeUnit'] = e.ref(typ)
        e.patch(uid, Modules=list(mods.items()))
        fpvs.append(uid)

    damage = e.clone(108789, prefix+'damage')
    e.patch(damage, MaxDamages=float(config['new_projectile_health']), MaxHPForHUD=config['new_projectile_health'])
    # A class is independent of its native movement controller. Do not change
    # Guidance, IsFireAndForget or ProjectileType on any ammunition.
    for aid, a in ammo:
        kind = Kind.LOITERING if aid in config['loitering_ammunition'] else classify_in_db(d, a)
        if kind == Kind.OTHER:
            continue
        old = a.get('MissileDescriptor', {}).get('ref')
        if kind == Kind.LOITERING and aid in config.get('managed_loitering', {}):
            # The native mortar shot is replaced by one owned flying entity.
            # It must not receive a second generic shell proxy or late impact.
            mid=config['managed_loitering'][aid]
        elif old is not None:
            key = (old, kind)
            if key not in copies:
                m = d.read(old); mods = dict(m['Modules'])
                flags = e.clone(body(d, mods['Flags']), prefix+f'flags/{old}/{int(kind)}')
                original_flags = d.read(body(d, mods['Flags']))['InitialFlagSet']
                e.patch(flags, InitialFlagSet=[x for x in original_flags if x != 78]+
                        [x for x in (10, 57, 109) if x not in original_flags])
                position = e.clone(body(d, mods['Position']), prefix+f'position/{old}/{int(kind)}')
                e.patch(position, InGeoDb=True)
                mods.update(TypeUnit=e.ref(roles[kind]), Flags=e.ref(flags), Position=e.ref(position))
                if 'Damage' not in mods:
                    mods['Damage'] = e.ref(damage)
                mid = e.clone(old, prefix+f'missile/{old}/{int(kind)}')
                e.patch(mid, Modules=list(mods.items()),
                        ClassNameForDebug=m['ClassNameForDebug']+'_WT_'+kind.name,
                        _ShortDatabaseName=m.get('_ShortDatabaseName', '')+'_WT_'+kind.name)
                copies[key] = mid
            mid = copies[key]
            e.patch(aid, MissileDescriptor=e.ref(mid))
        else:
            # Keep retail shells/bombs/RPGs and their cosmetic trajectory unchanged.
            # An invisible world entity supplies their targeting/damage surface;
            # native shot sequence binds its death to impact cancellation.
            key,suffix = str(int(kind)),kind.name
            if key not in proxies:
                proxy = e.clone(100026, prefix+'proxy/'+suffix)
                mods = dict(d.read(100026)['Modules'])
                mods = {k: v for k, v in mods.items() if k in ('Position','Flags','LinkTeam','Experience')}
                mods.update(TypeUnit=e.ref(roles[kind]), Damage=e.ref(damage))
                e.patch(proxy, Modules=list(mods.items()), WorldIndex=0,
                        ClassNameForDebug='Projectile_RD_WT_'+suffix,
                        _ShortDatabaseName='Descriptor_Projectile_RD_WT_'+suffix)
                if proxy not in e.topo: e.topo.append(proxy)
                proxies[key] = proxy
            mid = proxies[key]
        records.append(dict(ammo=aid, kind=int(kind), missile=mid, native_missile=old,
                            representation='managed-loitering' if aid in config.get('managed_loitering',{})
                            else 'missile' if old is not None else 'native-shot-proxy'))
    qw=d.read(config['ztz99a_aps']['supply_donor_ammo'])
    # Use the private, non-targetable retail graph without changing its donor.
    aps=aps_recipe(e,config['ztz99a_aps'],dict(d.read(qw['MissileDescriptor']['ref'])['Modules']))
    records.append(dict(ammo=aps['ammo'],kind=int(Kind.IR_AA),missile=aps['missile'],
                        native_missile=qw['MissileDescriptor']['ref'],representation='missile'))
    for i in config['loitering_units']:
        assert d.cls(i) in ('TUniteDescriptor','TUniteAuSolDescriptor') and 'DescriptorId' in d.read(i)
        mods=dict(d.read(i)['Modules']);mods['TypeUnit']=e.ref(roles[Kind.LOITERING]);e.patch(i,Modules=list(mods.items()))
    fixed,splits=separate_air_targets(e,records,copies)
    counts=Counter(Kind(r['kind']).name for r in records)
    interceptors=interception_recipe(e,d,dict(ammunition=records,aps=aps),config['interception']['radar_multiplier'])
    return dict(ammunition=records, fpv_units=fpvs, roles={str(int(k)):v for k,v in roles.items()},aps=aps,
                interceptors=interceptors,interception=config['interception'],fixed_wing=fixed,
                platform_splits=splits,interceptor_permissions=config['interceptor_permissions'],
                loitering_units=config['loitering_units'],
                proxies=proxies,
                categories={k.name:counts[k.name] for k in Kind if k!=Kind.OTHER})


def main():
    STAGE.mkdir(parents=True, exist_ok=True)
    state = STAGE/'deployment.json'
    if state.exists() and json.loads(state.read_text())['status'] == 'installed':
        raise RuntimeError('Restore weapon-targets before rebuilding')
    lower = json.loads((LOWER/'deployment.json').read_text())
    assert lower['status'] == 'installed'
    for p,r in lower['files'].items():
        assert digest(Path(p)) == r['installed'], f'Stale lower layer: {p}'
    source = ACTIVE/'131544/NDF_Win.dat'
    shutil.copy2(source, STAGE/'source-NDF_Win.dat')
    archive = Edat(source); original = APSEditor(archive.get(MEMBER)).db
    config = json.loads(CONFIG.read_text()); result, labels = None, None
    assert config['integrate_top_attack'], 'Unified build must include HJ-9/HJ-8'
    missile_stage=STAGE/'missile'
    # First materialize the legacy private mechanism graph on the clean lower
    # input. Then classify that graph, preserving ammo GUIDs and movement.
    script=ROOT/'development/tools/runtime/missile/build_data.py'
    run=subprocess.run([sys.executable,str(script),'--ndf',str(STAGE/'source-NDF_Win.dat'),
                        '--out',str(missile_stage),'--runtime-source',str(ACTIVE/'smoke_capture.wrgp.dll')],
                       check=True,capture_output=True,text=True)
    (missile_stage/'build.log').write_text(run.stdout)
    mechanism=json.loads((missile_stage/'report.json').read_text())
    assert config['integrate_loitering']
    from loitering.build_data import build as build_loitering
    loitering_stage=STAGE/'loitering'
    loitering,loitering_labels=build_loitering(missile_stage/'NDF_Win.dat',loitering_stage)
    loitering_ammo=[loitering['ammo'],loitering['heat_ammo']]
    config=dict(config,loitering_units=[loitering['entity']],loitering_ammunition=loitering_ammo,
                managed_loitering={a:loitering['entity'] for a in loitering_ammo})
    archive=Edat(loitering_stage/'NDF_Win.dat')
    e=APSEditor(archive.get(MEMBER))
    # recipe carries labels through the token dictionary below.
    result = recipe(e, config)
    packed, _ = e.finish()
    labels = {token('weapon-targets/v1/'+v):v.encode('utf-16le') for v in LABELS.values()}
    labels[token('weapon-targets/v1/FPV')] = 'FPV / DRONE'.encode('utf-16le')
    labels[bytes.fromhex(result['aps']['name_token'])] = 'ZTZ-99A APS'.encode('utf-16le')
    labels.update(loitering_labels)
    from weapon_targets import c625
    packed, _ = c625.recipe(packed,result,config['c625'],labels)
    packed, after = split_rockets(packed,result)
    from weapon_targets import artillery_fx, bomb_fx
    from loitering.build_data import FX_MEMBER
    packed, after, effects = artillery_fx.build(packed,archive.get(FX_MEMBER),result)
    packed, after, effects = bomb_fx.build(packed,effects,result)
    # Saved skirmish decks resolve the EXPR path independently of PactUnitIds.
    from special_category.build import export_units
    packed=export_units(packed,[dict(result['c625'],source='C625E_CHI')])
    assert APSEditor(packed).db.o==after.o
    from weapon_targets import china
    packed, after = china.build(packed,result,labels,STAGE)
    from weapon_targets.unman import apply
    packed, after = apply(packed,after,result['china']['cards'])
    from weapon_targets import unarmed_air
    packed, after = unarmed_air.apply(packed,after,result)
    from weapon_targets.ammo_tags import catalog, header
    from weapon_targets import link_fx
    result.update(missile=mechanism,loitering=loitering)
    from weapon_targets import cruise, full_salvo
    packed,after=cruise.build(packed,result,config['cruise'],labels)
    if c625.ROSTER=='wz8':
        from weapon_targets import chi46
        packed,after=chi46.projectiles(packed,result)
    packed,after=full_salvo.build(packed,result,config['full_salvo'],labels)
    from weapon_targets import strait
    packed,after=strait.build(packed,result,labels,models=strait.ART)
    tags=catalog(after,result,config['ammo_tags'])
    if c625.ROSTER=='wz8':
        from weapon_targets import link_atgm_fx, wz8
        packed, after, effects = bomb_fx.link_trail(packed,effects,result,tags)
        packed, after, effects = link_atgm_fx.build(packed,effects,result)
        # The stock names are also used by unmodified cards. Give only the
        # existing one-shot variants private localisation keys.
        e=APSEditor(packed)
        wz8.sync_position_altitude(e,result['china']['cards'],json.loads((STAGE/'chi-plan.json').read_bytes()))
        for pair,name in [(mechanism,'HJ-9'),(mechanism['hj8'],'HJ-8B')]:
            t=token('weapon-targets/tgs/'+name)
            labels[t]=name.encode('utf-16le')
            for field in ('ammo','top_ammo'):
                e.patch(pair[field],Name=t.hex())
        packed,after=e.finish()
    print('Chinese cards:',len(result['china']['cards']),flush=True)
    if 'cruise' in result:
        from weapon_targets import cruise_fx
        packed,after,effects=cruise_fx.build(packed,effects,result)
    packed,after,effects,bank=link_fx.build(packed,effects,archive.get(link_fx.BANK),result,tags)
    if 'chi46' in result:
        projectiles={r['ammo']:r['missile'] for r in result['ammunition']}
        for p in result['chi46']['ground']:
            p['entity']=projectiles[p['ammo']]
    from weapon_targets.fpv_control import add_ring
    packed,after=add_ring(packed,config['fpv_control'])
    from weapon_targets import naval
    packed,after=naval.build(packed,result,config['naval'],labels)
    if c625.ROSTER=='wz8':
        from weapon_targets.type100 import add_reveal
        packed,after=add_reveal(packed,result)
    from special_category import airborne
    from weapon_targets import airdrop
    packed=airdrop.build(packed,result,config['airdrop'])
    from weapon_targets import landing
    packed=landing.build(packed,result,config['landing'],labels)
    editor=APSEditor(packed)
    from weapon_targets.gun_classes import reclassifications
    for aid, new_type in reclassifications(editor.db).items():
        editor.patch(aid,TypeArme=new_type)
    from weapon_targets.interception import platforms
    from weapon_targets.gun_classes import NAVAL_GUN
    # Append the naval shell proxy last to keep all existing descriptor IDs stable.
    _,ships=platforms(editor.db)
    naval_shells=sorted(i for i in ships if editor.db.read(i).get('TypeArme')==NAVAL_GUN)
    proxy=editor.clone(result['proxies'][str(int(Kind.INDIRECT))],'weapon-targets/v2/naval-shell')
    editor.patch(proxy,ClassNameForDebug='Projectile_RD_WT_NAVAL_SHELL',
                 _ShortDatabaseName='Descriptor_Projectile_RD_WT_NAVAL_SHELL')
    result['proxies']['naval_shell']=proxy
    for aid in naval_shells:
        result['ammunition'].append(dict(ammo=aid,kind=int(Kind.INDIRECT),missile=proxy,native_missile=None,
                                         representation='native-shot-proxy'))
    result['categories']['INDIRECT']+=len(naval_shells)
    result['interceptors']=interception_recipe(editor,original,result,config['interception']['radar_multiplier'])
    airborne.extend(editor,result['china']['cards']+result['strait']['cards']+result['airdrop']['cards'])
    china.retire_prototypes(editor,result)
    from weapon_targets import card_rows
    card_rows.apply(editor,result)
    names = china.menu_tokens(editor.db, result)
    for uid, (source_name, private_name) in names.items():
        if private_name != source_name:
            editor.patch(uid,NameInMenuToken=private_name)
    from weapon_targets import smoke_stock
    smoke_stock.prepare(editor,result)
    packed,after=editor.finish()
    from weapon_targets import ground055
    (STAGE/'before-ground055.ndfbin').write_bytes(packed)
    packed,after=ground055.Ground(packed,result,labels).run()
    (STAGE/'before-smoke.ndfbin').write_bytes(packed)
    (packed,after),smoke_units=smoke_stock.apply(packed,result)
    result['smoke_stock']['units']=len(smoke_units)
    guid = lambda i: '{{'+','.join(str(x) for x in bytes.fromhex(after.read(i)['DescriptorId']))+'}}'
    for inc in LOWER.glob('*.h'): shutil.copy2(inc, STAGE/inc.name)
    china.operators(STAGE,after,result,guid)
    from weapon_targets import elite_fire
    (STAGE/'before-infantry.ndfbin').write_bytes(packed)
    (packed,after),pairs=elite_fire.apply(packed,elite_fire.operators(STAGE))
    result['infantry_fire']=pairs
    (STAGE/'infantry_pairs.h').write_text(elite_fire.header(pairs,guid))
    from weapon_targets import apron
    (STAGE/'before-apron.ndfbin').write_bytes(packed)
    packed,after=apron.install(packed)
    from weapon_targets import deck_visitors
    (STAGE/'before-visitors.ndfbin').write_bytes(packed)
    (packed,after),visitors,_=deck_visitors.apply(packed,result)
    result['naval']['visitors']=visitors
    (STAGE/'before-craft.ndfbin').write_bytes(packed)
    packed=landing.build(packed,result,config['landing'],labels,extension=True)
    from weapon_targets import panel_tags
    labels.update(panel_tags.labels())
    from weapon_targets import fleet
    from weapon_targets import lift
    labels.update(lift.labels(after))
    labels[fleet.YJ18]='YJ-18A'.encode('utf-16le')
    loc = Edat(ACTIVE/'130278/131544/ZZ_Win.dat')
    loc.write(STAGE/'ZZ_Win.dat', {n:china.menu_labels(china.localize(loc.get(n), labels, result['china']), names, after) for n in loc.entries
                                  if n.endswith(r'\localisation\unites.dic')})
    from weapon_targets import weapon_icons
    (STAGE/'before-weapon-icons.ndfbin').write_bytes(packed)
    packed,after=weapon_icons.apply(packed,result,STAGE)
    from weapon_targets import deck_tabs
    (STAGE/'before-tabs.ndfbin').write_bytes(packed)
    packed,after=deck_tabs.apply(packed,result)
    from weapon_targets import ew_balance
    from weapon_targets import air055,road_speed
    (STAGE/'before-road.ndfbin').write_bytes(packed)
    packed,after=road_speed.apply(packed,result,config['road_speed'])
    (STAGE/'before-air055.ndfbin').write_bytes(packed)
    packed,after=air055.apply(packed,result,STAGE)
    (STAGE/'before-fleet.ndfbin').write_bytes(packed)
    packed,after=fleet.apply(packed,result)
    (STAGE/'before-lift.ndfbin').write_bytes(packed)
    packed,after=lift.apply(packed,result)
    lift.extend_operators(STAGE,result,guid)
    (STAGE/'infantry_pairs.h').write_text(elite_fire.header(lift.pairs(result,pairs),guid))
    # Add the new ordnance only after all playable unit indices are fixed.
    from weapon_targets import air_atgm, sea_strike
    (STAGE/'before-strike.ndfbin').write_bytes(packed)
    packed,after=sea_strike.build(packed,result,STAGE)
    (STAGE/'before-ew.ndfbin').write_bytes(packed)
    tags=result['ammo_tags']=catalog(after,result,config['ammo_tags'])
    packed,after=ew_balance.build(packed,result,STAGE,config['electronic_warfare'])
    archive.write(STAGE/'NDF_Win.dat', {MEMBER:packed,FX_MEMBER:effects,link_fx.BANK:bank})
    result['c625']['resources'] = c625.resources(STAGE,after,result['china']['cards']+result['strait']['cards'],result['weapon_icons']['textures'])
    # Use the final airframe bounds for every fixed wing regardless of country or deck tab.
    (STAGE/'showroom_units.h').write_text(apron.header(after,STAGE))
    (STAGE/'showroom_ships.h').write_text(apron.ship_header(after,STAGE))
    (STAGE/'showroom_purchases.h').write_text(card_rows.purchase_header(after,result))
    lines = ['#pragma once','#include <array>','#include <cstdint>',
             'namespace rd::weapon_targets::data {','using Guid=std::array<std::uint8_t,16>;']
    lines += header(tags)
    lines += panel_tags.header(after, result)
    lines.append(f'inline constexpr unsigned smoke_stock={smoke_stock.SLOT};')
    lines += cruise.header(result,guid)
    if 'chi46' in result:
        lines += chi46.header(result['chi46'],guid)
    lines += full_salvo.header(result['full_salvo'],guid)
    lines += landing.header(result['landing'],guid,result['lift']['sea'])
    lines += deck_visitors.header(visitors,guid)
    lines += airdrop.header(result['airdrop'],guid,result['landing']['tickets']+result['landing']['us_tickets'],result['lift'])
    lines.append('inline constexpr float deck_xyz[]={' + ','.join(f'{x}f' for x in naval.DECK) + '};')
    for kind in ('ship','heli','parked','main','option','solo'):
        lines.append(f'inline const Guid naval_{kind}{guid(result["naval"][kind])};')
    control, aura=config['fpv_control'],config['sx250_aura']
    result.update(fpv_control=control,sx250_aura=aura)
    operators=list(control['operators'])
    if 'recon' in result['china']:
        operators.extend(result['china']['recon'][k] for k in ('operator','armed'))
    operators+=lift.copies(result,operators)
    assert len(set(operators))==len(operators) and control['radius_m']>0
    assert 0<aura['ecm_points']<=100
    lines.append(f'inline const std::array<Guid,{len(operators)}> limited_operators{{{{'+
                 ','.join(guid(i) for i in operators)+'}};')
    lines.append(f'inline constexpr double control_radius_m={control["radius_m"]!r};')
    lines.append(f'inline constexpr float sx250_ecm={aura["ecm_points"]/100.0!r}f;')
    lines += china.registry(after,result,guid)
    lines += fleet.header(result,guid)
    for key,aid in result['ground055']['aft'].items():
        lines.append('inline const Guid aft_hj10_'+key+guid(aid)+';')
    lines.append('inline const Guid ztd05_unit'+guid(result['ground055']['units']['ZTD-05'])+';')
    lines += [f'inline const Guid aps_ammo{guid(result["aps"]["ammo"])};']
    artillery=result['proxies']['artillery']
    splits=result['link_fx']['splits']
    tracers=[artillery]+[a['missile'] for a in result['ammunition'] if splits.get(str(a['ammo']))==artillery]
    lines.append('inline bool artillery_proxy(const Guid& id){return '+
                 '||'.join('id==Guid'+guid(i) for i in tracers)+';}')
    lines += [f'inline const Guid bare_bomb_proxy{guid(result["proxies"]["6"])};']
    lines += [f'inline const Guid c625_unit{guid(result["c625"]["unit"])};',
              f'inline constexpr unsigned c625_smoke={result["c625"]["smoke"]};']
    policy=result['interception']
    assert policy['fallback']=='deny' and policy['protected']==['APS_PROJECTILE']
    rows=[r for r in result['interceptors'] if r['group']]
    rows.sort(key=lambda r:after.read(r['ammo'])['DescriptorId'])
    assert len({after.read(r['ammo'])['DescriptorId'] for r in rows})==len(rows)
    lines += ['struct Permission {Guid guid;unsigned mask;const char* group;bool radar,gun,link;float base,maximum,minimum;};',
              f'inline const std::array<Permission,{len(rows)}> permissions{{{{']
    bits={k.name:1<<int(k) for k in Kind if k!=Kind.OTHER}
    bits.update(FIXED_WING_AAM=bits['RADAR_AAM']|(1<<12),FPV=1<<13)
    for r in rows:
        group=r['group']
        mask=0
        for k in policy['native_pairs'][r['role']]:
            mask |= bits[k]
        radar=r['rule']=='radar'
        gun=group in ('C625_GUN','RADAR_GUN')
        link=group.startswith('C625_') and config['c625']['prefer_unassigned']
        minimum=after.read(r['ammo']).get('PorteeMinimaleProjectile',0.)
        flags=','.join(str(x).lower() for x in (radar,gun,link))
        ranges=','.join(repr(float(x))+'f' for x in (r['base_range'],r['range'],minimum))
        lines.append(f'Permission{{{guid(r["ammo"])},{mask},"{group}",{flags},{ranges}}},')
    lines += ['}};',f'inline const Guid naval_shell{guid(result["proxies"]["naval_shell"])};']
    for label,plane in [('planes',True),('helicopters',False)]:
        units=[i for i in range(len(after.o)) if after.cls(i)=='TUniteAuSolDescriptor'
               and after.read(i).get('UnitMovingType')==6 and ('AttacheAeroport' in dict(after.read(i)['Modules']))==plane]
        units.sort(key=lambda i:after.read(i)['DescriptorId'])
        lines.append(f'inline const std::array<Guid,{len(units)}> {label}{{{{'+','.join('Guid'+guid(i) for i in units)+'}};')
    lines += [f'inline constexpr char version[]="{config["version"]}";','}']
    (STAGE/'weapon_targets_data.h').write_text('\n'.join(lines)+'\n')
    (STAGE/'air_atgm_data.h').write_text(air_atgm.header(after,result))
    shutil.copy2(missile_stage/'missile_data.h',STAGE/'missile_data.h')
    shutil.copy2(loitering_stage/'loitering_data.h',STAGE/'loitering_data.h')
    result.update(version=config['version'],source_sha256=digest(source),ndf_sha256=digest(STAGE/'NDF_Win.dat'),
                  loc_sha256=digest(STAGE/'ZZ_Win.dat'), original_objects=len(original.o),
                  modified_original_objects=[i for i in range(len(original.o)) if original.o[i]!=after.o[i]],
                  taxonomy_input_sha256=digest(loitering_stage/'NDF_Win.dat'),
                  components=['full-salvo','naval-deck','models-and-equipment','deck-layout','sahol','anti-air-category','air-command','airborne-category',
                              'smoke-self','fpv','awacs','electronic-warfare','airborne-ew','firefighter',
                              'illumination','datalink-revision','engineer','fpv-variants',
                              'hj9-hj8-top-attack-retarget','weapon-targets','ztz99a-aps','vasilek-loitering','ammo-tags','c625e','artillery-fx','bomb-fx','link-fx','fpv-control-radius','sx250-ecm'],
                  status='offline-candidate',combat_tested=False)
    result['components'].extend(['airdrop','landing','infantry-fire','cruise','weapon-icons','ew-balance','ground055','air055','air-missiles','road-speed'])
    if 'chi46' in result:result['components'].extend(['chi46','vertical-launch','ground-cruise','mp045'])
    result['components'].extend(['mp050','fleet-defence','lift82','lift-cn','air-atgm','sea-strike'])
    result['components'].append('china-test-only' if c625.TEST_ONLY else 'china-cards')
    if c625.ROSTER=='wz8':
        result['components'].extend(['wz8','unman','tgs','native-blue-link-trail','native-blue-atgm','scv-reveal','z20','z8l','zbl09','sx2300','pcl161','armor','ecm-guidance'])
    from weapon_targets import infantry_armor
    result['infantry_armor'], armor_header = infantry_armor.generate(after,result,config['infantry_armor'])
    result['components'].append('infantry-armor')
    (STAGE/'infantry_armor_data.h').write_text(armor_header)
    from weapon_targets import water_speed
    if c625.ROSTER=='wz8':
        from weapon_targets import role_badges
        role_badges.build(STAGE,result)
        from weapon_targets import defence
        archive = Edat(STAGE/'NDF_Win.dat')
        before = archive.get(MEMBER)
        (STAGE/'before-defence.ndfbin').write_bytes(before)
        payload, _ = defence.apply(before,result)
        payload, _ = smoke_stock.isolate(payload,result)
        result['components'].append('isolated-smoke-stock')
        from weapon_targets import zubr_motion
        (STAGE/'before-zubr-motion.ndfbin').write_bytes(payload)
        payload = zubr_motion.build(payload,result,config['zubr_motion'])
        water_speed.build(APSEditor(payload).db,result,STAGE)
        from weapon_targets import strike_vision
        (STAGE/'before-strike-vision.ndfbin').write_bytes(payload)
        payload = strike_vision.build(payload,result,weapon_icons.names(STAGE),strike_vision.distance_factor(archive))
        with (STAGE/'weapon_targets_data.h').open('a') as generated:
            generated.write(strike_vision.header(after,result))
        result['components'].append('strike-vision')
        from weapon_targets import combat_update
        table = STAGE / combat_update.TABLE
        (STAGE/'before-combat-update.ndfbin').write_bytes(payload)
        (STAGE/'before-combat-update.h').write_bytes(table.read_bytes())
        payload, text = combat_update.build(payload, result, table.read_text())
        table.write_text(text)
        from weapon_targets import zsl_motion_fx
        (STAGE/'before-zsl-motion-fx.ndfbin').write_bytes(payload)
        payload = zsl_motion_fx.build(payload)
        result['components'].append('zsl-motion-fx')
        from weapon_targets import amphibious_fx
        (STAGE/'before-amphibious-fx.ndfbin').write_bytes(payload)
        payload = amphibious_fx.build(payload, config['road_speed'], result, STAGE/'c625', STAGE/'c625')
        result['components'].append('amphibious-fx')
        from weapon_targets import ship_movement
        (STAGE/ship_movement.HEADER).write_text(ship_movement.header(
            APSEditor(payload).db, STAGE/'c625/130278/131544/ZZ_1.dat'))
        result['components'].append('ship-movement')
        archive.write(STAGE/'NDF_Win.dat',{MEMBER:payload})
        result['ndf_sha256'] = digest(STAGE/'NDF_Win.dat')
        result['components'].append('type100-aps-z10-smoke')
    else:
        water_speed.build(after,result,STAGE)
    (STAGE/'report.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({k:result[k] for k in ('version','categories','original_objects','fpv_units')}))


if __name__ == '__main__': main()
