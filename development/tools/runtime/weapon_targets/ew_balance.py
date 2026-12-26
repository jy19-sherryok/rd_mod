"""Last-stage EW registry. Real NDF ammunition owned by the game, never shared edits."""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations_with_replacement
import math
import struct

from awacs.build_data import body
from awacs.eligibility import radar_asm
from fpv.build_data import Edat, dictionary
from formats import extend_dictionary
from weapon_targets.aps import APSEditor

PREFIX = b'RDEW0530'
AIR = ('PorteeMaximaleHA', 'PorteeMaximaleTBA')
CHANNELS = dict(aam=AIR, defence=AIR, asm=('PorteeMaximaleBateaux',),
                sead=('PorteeMaximale', 'PorteeMaximaleBateaux'))


def levels(providers, protected=True):
    powers = sorted({p['ew'] for p in providers.values() if p['ew']})
    awacs = {0, *(p['awacs'] for p in providers.values())}
    result = set()
    for n in range(5):
        for fleet in combinations_with_replacement(powers, n):
            j = sum(Fraction(2*x, k*(k+1)) for k,x in enumerate(reversed(fleet), 1))
            for a in awacs:
                m = Fraction(100+a, 100+j)
                result.add(m)
                if protected and m < 1:
                    result.add((1+m)/2)
    return sorted(result)


def display(report, key, text):
    prefix = report.get('ew_balance', {}).get('labels', {}).get(key)
    if not prefix:
        return text
    # Keep both strengths and the loadout legible in the narrow armory tile.
    name = text.lstrip(' ').replace('EA-18G GROWLER ', 'EA-18G ')
    if name == 'TYPE 815A':
        name = '815A'
    return text[:len(text)-len(text.lstrip(' '))] + prefix + ' ' + name


def localize(data, report):
    lang = dictionary(data)
    changes = {}
    for key in report['ew_balance']['labels']:
        k = bytes.fromhex(key)
        old = lang[k].decode('utf-16le')
        changes[k] = display(report, key, old).encode('utf-16le')
    return extend_dictionary(data, {}, changes)


def plan(d, r, cfg):
    cards = {c['unit']: c for g in ('china','strait') for c in r[g]['cards']}
    kinds = {t['id']: t['kind'] for t in r['ammo_tags']['ammo']}
    passive = {q['ammo'] for c in cards.values() for q in c.get('equipment', [])
               if q.get('name', q.get('label')) in cfg['passive_asm']}
    ship = r['landing']['agi815']['unit']
    providers = {r['landing']['support']['E7A']: dict(awacs=cfg['awacs'], ew=0, ship=False), ship: dict(awacs=cfg['agi815']['awacs'], ew=cfg['agi815']['jammer'], ship=True)}
    for i, c in list(cards.items()) + [(127538,dict(role='AWACS',name='KJ-2000')),
                                        (128060,dict(role='EW_AIR',name='J-16D')),
                                        (128077,dict(role='EW_AIR',name='J-15D'))]:
        if c['role'] == 'AWACS':
            providers[i] = dict(awacs=cfg['awacs'], ew=0, ship=False)
        elif c['role'] == 'EW_AIR':
            x = cfg['jammer_by_airframe'].get(c['name'].split()[0], cfg['jammer'])
            providers[i] = dict(awacs=0, ew=x, ship=False)
    labels = {}
    for i, p in providers.items():
        key = d.read(i)['NameInMenuToken']
        labels[key] = ' '.join(f'{tag}{p[field]}%' for tag,field in
                               [('EW','ew'),('AEW','awacs')] if p[field])
    units, rounds, modern = {}, {}, {}
    turret_users = defaultdict(set)
    local = set()
    for i in range(len(d.o)):
        if d.cls(i) != 'TUniteAuSolDescriptor':
            continue
        u = d.read(i)
        mods = dict(u.get('Modules', []))
        kind = 1 if 'AttacheAeroport' in mods else {9:2, 6:3, 7:3}.get(u.get('UnitMovingType'),0)
        radar = False
        eligible = False
        if 'WeaponManager' in mods:
            wm = d.read(body(d, mods['WeaponManager']))
            for turret in wm.get('TurretDescriptorList', []):
                tr = turret['ref']
                turret_users[tr].add(i)
                for m in d.read(tr)['MountedWeaponDescriptorList']:
                    aid = d.read(m['ref'])['Ammunition']['ref']
                    a = d.read(aid)
                    g = a.get('Guidance')
                    category = kinds.get(aid)
                    if g == 2 and category == 'SEAD':
                        role = 'sead'
                        if i in cards and kind == 1:
                            modern[tr] = body(d, mods['WeaponManager'])
                    elif category == 'ANTISHIP' and aid not in passive and (g == 1 or radar_asm(d,a)):
                        role = 'asm'
                    elif g == 1 and category == 'RADAR_AAM':
                        role = 'aam'
                    elif g == 1 and any(a.get(k,0)>0 for k in AIR) and category in ('RADAR_AA','OTHER'):
                        role = 'defence'
                        radar = True
                    else:
                        continue
                    if not any(a.get(k,0)>0 for k in CHANNELS[role]):
                        continue
                    assert 'HitRollRule' in a
                    assert rounds.setdefault(aid,role) == role
                    if kind in (0,2):
                        local.add(aid)
                    eligible = True
        if eligible or kind==1 or i in providers:
            units[i] = (kind, kind==1 or (kind in (0,2) and (radar or i==ship)))
    for tr in modern:
        assert turret_users[tr] <= cards.keys() and d.cls(tr)=='TTurretUnitDescriptor'
    assert modern and providers.keys() <= units.keys()
    assert all(d.read(i).get('NameInMenuToken') not in labels for i in range(len(d.o))
               if d.cls(i)=='TUniteAuSolDescriptor' and i not in providers)
    return providers, units, rounds, modern, labels, local


def factor(role, m):
    return float(1+(m-1)/dict(aam=1,asm=1,defence=4,sead=2)[role])


def key(index, level):
    return (PREFIX + struct.pack('<II',index,level)).hex()


def header(d, providers, units, ammo, tiers):
    def guid(i):
        return '{{'+','.join(map(str,bytes.fromhex(d.read(i)['DescriptorId'])))+'}}'
    lines = ['#pragma once','#include <array>','#include <cstdint>',
             'namespace rd::spectrum::data {','using Guid=std::array<std::uint8_t,16>;',
             'struct Source {Guid guid; unsigned awacs, ew; bool ship;};',
             'struct Platform {Guid guid; unsigned kind; bool provider, scanner;};',
             'struct Round {Guid guid; bool defence;};',
             f'inline constexpr std::array<Source,{len(providers)}> sources{{{{']
    for i,p in providers.items():
        lines.append('Source{'+guid(i)+',%s,%s,%s},'%(p['awacs'],p['ew'],str(p['ship']).lower()))
    lines += ['}};',f'inline constexpr std::array<Platform,{len(units)}> units{{{{']
    for i in sorted(units,key=lambda i:d.read(i)['DescriptorId']):
        kind,scan = units[i]
        lines.append('Platform{'+guid(i)+',%s,%s,%s},'%(kind,str(i in providers).lower(),str(scan).lower()))
    lines += ['}};',f'inline constexpr std::array<Round,{len(ammo)}> rounds{{{{']
    for i,role in ammo:
        lines.append('Round{'+guid(i)+','+str(role=='defence').lower()+'},')
    lines += ['}};', 'inline constexpr float tiers[]={'+','.join(f'{float(x):.10f}f' for x in tiers)+'};','}']
    return '\n'.join(lines)+'\n'


def build(packed, report, stage, cfg):
    from weapon_targets.strait import Private
    e = Private(packed)
    d = e.db
    providers, units, rounds, modern, labels, local = plan(d,report,cfg)
    tiers = levels(providers)
    primary = set(levels(providers, False))
    ammo = sorted(rounds.items(),key=lambda row:d.read(row[0])['DescriptorId'])
    assert not any(bytes.fromhex(t['guid']).startswith(PREFIX) for group in ('ammo','targets')
                   for t in report['ammo_tags'][group])
    splits = {}
    for tr, manager in modern.items():
        # The Growler inherits Raven's single turret. Its AMRAAM must keep
        # the original arc, effect tag, carriage index and ammunition stock.
        mounts = d.read(tr)['MountedWeaponDescriptorList']
        guided = [m for m in mounts if rounds.get(d.read(m['ref'])['Ammunition']['ref'])=='sead']
        if guided != mounts:
            assert d.read(manager)['TurretDescriptorList']==[e.ref(tr)] and guided==mounts[:1]
            other = e.clone(tr, f'ew/retained/{tr}')
            e.patch(other,MountedWeaponDescriptorList=mounts[1:],Tag='tourelle3',TagIndex=3)
            e.patch(tr,MountedWeaponDescriptorList=guided)
            e.patch(manager,TurretDescriptorList=[e.ref(tr),e.ref(other)])
            splits[tr]=other
        e.patch(tr,AngleRotationMax=math.radians(2*cfg['modern_sead_half_angle_deg']))
    rules = {}
    variants = []
    for index,(aid,role) in enumerate(ammo):
        a = d.read(aid)
        source = a['HitRollRule']['ref']
        rule = d.read(source)
        assert aid in e.original_topo
        for level,m in enumerate(tiers):
            if m==1 or (aid not in local and m not in primary):
                continue
            f = factor(role,m)
            if (source,f) not in rules:
                new = e.clone(source,'ew/hit/'+str(len(rules)))
                e.patch(new,**{k:min(max(.9,rule[k]),rule[k]*f) for k in
                               ('HitProbability','HitProbabilityWhileMoving') if k in rule})
                rules[source,f] = new
            variant = e.clone(aid,f'ew/{index}/{level}')
            e.patch(variant,DescriptorId=key(index,level),HitRollRule=e.ref(rules[source,f]),
                    **{k:a[k]*f for k in CHANNELS[role] if a.get(k,0)>0})
            variants.append([index,level,variant])
    packed,after = e.finish()
    report['ew_balance'] = dict(labels=labels, sources=providers, turrets=sorted(modern), splits=splits,
                                ammo=ammo, variants=variants, tiers=list(map(str,tiers)))
    (stage/'spectrum_data.h').write_text(header(d,providers,units,ammo,tiers))
    loc = stage/'ZZ_Win.dat'
    archive = Edat(loc)
    out = stage/'ew-localized.dat'
    archive.write(out, {n:localize(archive.get(n),report) for n in archive.entries
                        if n.endswith(r'\localisation\unites.dic')})
    out.replace(loc)
    print('EW:',len(providers),'sources,',len(modern),'SEAD arcs,',Counter(rounds.values()),
          len(tiers),'factors,',len(variants),'variants',flush=True)
    return packed,after


def verify(original, final, r, stage, cfg):
    before, after = APSEditor(original), APSEditor(final)
    d, out = before.db, after.db
    info = r['ew_balance']
    providers, units, rounds, modern, labels, local = plan(d,r,cfg)
    ammo = sorted(rounds.items(),key=lambda row:d.read(row[0])['DescriptorId'])
    tiers = levels(providers)
    assert labels==info['labels'] and sorted(modern)==info['turrets']
    assert {int(k):v for k,v in info['sources'].items()}==providers
    assert list(map(list,ammo))==info['ammo'] and list(map(str,tiers))==info['tiers']
    assert header(d,providers,units,ammo,tiers)==(stage/'spectrum_data.h').read_text()
    assert {i for i in range(len(d.o)) if d.o[i]!=out.o[i]} == set(modern)|{
        modern[int(tr)] for tr in info['splits']}
    assert not any(tr < r['original_objects'] for tr in modern)
    for tr, manager in modern.items():
        t, new = d.read(tr), out.read(tr)
        assert math.isclose(math.degrees(new['AngleRotationMax']),cfg['modern_sead_half_angle_deg']*2,abs_tol=.001)
        mounts = list(new['MountedWeaponDescriptorList'])
        assert all(rounds[out.read(m['ref'])['Ammunition']['ref']]=='sead' for m in mounts)
        if str(tr) in info['splits']:
            extra = info['splits'][str(tr)]
            assert out.read(manager)==dict(d.read(manager),TurretDescriptorList=[{'ref':tr},{'ref':extra}])
            assert out.read(extra)['AngleRotationMax']==t['AngleRotationMax']
            mounts.extend(out.read(extra)['MountedWeaponDescriptorList'])
        assert t==dict(new,AngleRotationMax=t['AngleRotationMax'],MountedWeaponDescriptorList=mounts)
    topo=set(after.topo)
    seen=set()
    for idx,lvl,oid in info['variants']:
        aid,role=ammo[idx]
        assert oid in topo and (idx,lvl) not in seen
        seen.add((idx,lvl))
        x=d.read(aid)
        y=out.read(oid)
        assert y['DescriptorId']==key(idx,lvl)
        mult=factor(role,tiers[lvl])
        expected=dict(x,DescriptorId=y['DescriptorId'],HitRollRule=y['HitRollRule'])
        for k in CHANNELS[role]:
            if x.get(k,0)>0:
                assert math.isclose(y[k],x[k]*mult,rel_tol=1e-6)
                expected[k]=y[k]
        assert y==expected
        old_hit=d.read(x['HitRollRule']['ref'])
        new_hit=out.read(y['HitRollRule']['ref'])
        expected=dict(old_hit)
        for k in ('HitProbability','HitProbabilityWhileMoving'):
            if k in old_hit:
                assert math.isclose(new_hit[k],min(max(.9,old_hit[k]),old_hit[k]*mult),rel_tol=1e-6)
                expected[k]=new_hit[k]
        assert new_hit==expected
    primary = set(levels(providers, False))
    assert seen=={(idx,l) for idx,(aid,_) in enumerate(ammo) for l,m in enumerate(tiers)
                  if m!=1 and (aid in local or m in primary)}
    # The order envelope is shared. Its hard ceiling must accommodate the
    # best real round at full support, including the 1.5x point extension.
    fs=r['full_salvo']
    assert fs['command'] not in rounds
    for plane in fs['planes']:
        aid=plane['ammo']
        assert rounds[aid]=='aam' and units[plane['unit']]==(1,True)
        assert aid in {x['ammo'] for x in fs['links']}
        assert out.read(fs['command'])['PorteeMaximale'] >= 1.5*float(max(primary))*out.read(aid)['PorteeMaximaleHA']
        projectile=out.read(out.read(aid)['MissileDescriptor']['ref'])
        modules=dict(projectile['Modules'])
        scanner=out.read(body(out,modules['ScannerConfiguration']))
        assert 'Scanner' in modules and dict(scanner['SpecializedDetections'])[4]>0 and scanner['OpticalStrengthAltitude']>0
    print('PASS EW Full Salvo envelope, hit rules and LINK observers:',len(fs['planes']))
    loc=Edat(stage/'ZZ_Win.dat')
    langs=[dictionary(loc.get(n)) for n in loc.entries if n.endswith(r'\localisation\unites.dic')]
    assert langs and all(lang[bytes.fromhex(token)].decode('utf-16le').strip().startswith(label+' ')
                         for lang in langs for token,label in labels.items())
    print('PASS EW registry, individual arcs, round and hit-rule checks:',len(ammo),len(seen),len(langs))
