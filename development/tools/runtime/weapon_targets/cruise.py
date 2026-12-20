"""H-6N: Fire Pos carrier, independent managed cruise projectile, no seeker."""
from copy import deepcopy
from math import isclose
from airborne_ew.build_data import token
from awacs.build_data import body
from weapon_targets.aps import APSEditor
from weapon_targets.c625 import appearance
from weapon_targets.classification import Kind, LABELS, ROLE_BASE

SCALE = 520 / 7
KEY = 'weapon-targets/cruise/'
SLOT = 2


def extend(selected, spec):
    base, = [c for c in selected if c['name'] == 'H-6K LGB']
    card = deepcopy(base)
    card.update(id='H6N_AKD20', platform='CHI_H6N', title='H-6N', name=spec['name'],
                price=spec['price'], serializer_id=spec['serializer_id'], cruise=True,
                variant='AKD-20', tags=[], slots=[dict(name=spec['round'], label=spec['round'],
                stock=spec['count'], anchor=89034, source=89034, weapon=None, link=False, group='m0')])
    card['fields']['hardpoint_capacity'] = spec['count']
    selected.append(card)


def stores(d, plane):
    t = d.read(appearance(d, dict(d.read(plane)['Modules'])['ApparenceModel']))
    gen, = t['SubDepictionGenerators']
    for row in d.read(gen['ref'])['Missiles']:
        m = d.read(row['ref'])
        part = d.read(m['Depiction']['ref'])
        shown, hidden = part['DepictionAlternatives']
        assert d.read(hidden['ref']) == {'SelectorId': 'none'}
        yield m['WeaponIndex'], m['MissileIndex'], d.read(shown['ref'])['MeshDescriptor']


def build(packed, report, spec, labels):
    cards = [c for c in report['china']['cards'] if c['name'] == spec['name']]
    if not cards:
        return packed, APSEditor(packed).db
    card, = cards
    equipment, = card['equipment']
    e = APSEditor(packed)
    d = e.db
    def own(i, name, **changes):
        return e.ref(e.patch(e.clone(i, KEY+name), **changes))

    uid, aid = card['unit'], equipment['ammo']
    qty = spec['count']
    mods = dict(d.read(uid)['Modules'])
    wm = body(d, mods['WeaponManager'])
    tr, = d.read(wm)['TurretDescriptorList']
    card['stocks'][SLOT] = qty
    e.patch(wm, Salves=card['stocks'], HasMainSalvo=True, SalvoIsMainSalvo=[False,False,True,False])
    e.patch(tr['ref'], NbFX=1)
    # Physical indirect fire supplies Fire Pos, a native stock cursor and the
    # impact record. The runtime replaces the original arc with one live unit.
    display = token(KEY+'type')
    labels[display] = LABELS[Kind.CRUISE].encode('utf-16le')
    aim = token(KEY+'aim')
    labels[aim] = 'FIRE POS'.encode('utf-16le')
    he = d.read(92513)  # retail 30 HE 3000-2 blast and suppression
    e.patch(aid, TypeArme=display.hex(), TypeName=display.hex(), Caliber=aim.hex(),
            InterfaceWeaponTexture=d.read(91867)['InterfaceWeaponTexture'],
            TirIndirect=True, TirReflexe=False, InterdireTirReflexe=True, WeaponCursorType=7,
            PorteeMaximale=spec['maximum_m']*SCALE, PorteeMinimale=spec['minimum_m']*SCALE,
            PorteeMaximaleBateaux=0., PorteeMinimaleBateaux=0., TempsDeVisee=.2,
            TempsEntreDeuxTirs=float(spec['interval_s']), TempsEntreDeuxFx=float(spec['interval_s']),
            TempsEntreDeuxSalves=float(spec['interval_s']), NbrProjectilesSimultanes=1,
            NbTirParSalves=1, AffichageMunitionParSalve=1, SupplyCost=1000,
            FireTriggeringProbability=0., AngleDispersion=0., DispersionAtMinRange=0.,
            DispersionAtMaxRange=0., FX_frottement=0., FX_vitesse_de_depart=120000.,
            Arme=3, PhysicalDamages=float(spec['he']), **{k: he[k] for k in
            ('RadiusSplashPhysicalDamages','RadiusSplashSuppressDamages','RayonPinned','SuppressDamages')})
    base = report['loitering']['entity']
    parts = dict(d.read(base)['Modules'])
    # Match the retail interceptable missile profile. Inheriting just the
    # loitering observer's 4.0 stealth put these rounds behind a unit scan.
    for k in ('Scanner', 'ScannerConfiguration', 'Visibility'):
        parts.pop(k)
    role = own(102864, 'role', TypeUnitValue=ROLE_BASE+int(Kind.CRUISE),
               TypeUnitHintToken=display.hex(), GenerateName=False)
    report['roles'][str(int(Kind.CRUISE))] = role['ref']
    parts['TypeUnit'] = role
    parts['Damage'] = own(body(d, parts['Damage']), 'health',
                          MaxDamages=float(spec['hp']), MaxHPForHUD=spec['hp'])
    # Reuse the exact carriage mesh. No separate donor propeller, pylons or sensors.
    rack = list(stores(d, uid))
    assert len(rack) == qty and all(m == rack[0][2] for _,_,m in rack)
    app = body(d, parts['ApparenceModel'])
    dep = d.read(app)['Depiction']['ref']
    tid = d.read(dep)['DepictionTemplate']['ref']
    lod, = d.read(tid)['DepictionAlternatives']
    view = own(lod['ref'], 'view', MeshDescriptor=rack[0][2])
    template = own(tid, 'template', DepictionAlternatives=[view])
    carrier = own(dep, 'depiction', DepictionTemplate=template)
    parts['ApparenceModel'] = own(app, 'appearance', Depiction=carrier)
    entity = own(base, 'entity', Modules=list(parts.items()), NameInMenuToken=d.read(aid)['Name'],
                 ClassNameForDebug='Projectile_RD_AKD20', _ShortDatabaseName='Descriptor_Projectile_RD_AKD20')['ref']
    assert entity in e.topo and aid in e.topo
    report['cruise'] = dict(spec, unit=uid, ammo=aid, entity=entity, slot=SLOT)
    report['ammunition'].append(dict(ammo=aid, missile=entity, native_missile=None,
        kind=int(Kind.CRUISE), representation='managed-cruise'))
    report['categories']['CRUISE'] += 1
    return e.finish()


def header(report, guid):
    c = report.get('cruise')
    if not c:
        return []
    lines = ['#define RD_CRUISE 1']
    for key in ('unit','ammo','entity'):
        lines.append('inline constexpr Guid cruise_'+key+guid(c[key])+';')
    for key in ('slot','count','minimum_m','maximum_m','speed_kmh','radius_m','clearance_m','terminal_m','interval_s'):
        lines.append(f'inline constexpr unsigned cruise_{key}={c[key]}u;')
    from weapon_targets.cruise_fx import RACK
    assert c['count'] == len(RACK)
    lines.append('inline constexpr double cruise_rails[][3]={'+
                 ','.join('{'+','.join(map(str,v))+'}' for v in RACK)+'};')
    return lines


def verify(d, r, spec):
    if 'cruise' not in r:
        assert not any(c['mesh']=='FH6K' for c in r['china']['cards'] if 'mesh' in c)
        return
    c = r['cruise']
    assert all(c[k] == v for k,v in spec.items())
    unit = d.read(c['unit'])
    assert unit['Factory']==7 and unit['ProductionPrice'][0]==250 and sum(unit['MaxDeployableAmount'])==1
    mods = dict(unit['Modules'])
    wm = d.read(body(d,mods['WeaponManager']))
    assert wm['HasMainSalvo'] and wm['SalvoIsMainSalvo']==[False,False,True,False]
    assert wm['Salves'][SLOT]==6 and sum(n for n in wm['Salves'] if n>0)==6
    rack = list(stores(d,c['unit']))
    assert [(a,b) for a,b,_ in rack] == [(2,i) for i in range(1,7)]
    a = d.read(c['ammo'])
    assert a['TypeArme']==a['TypeName']==token(KEY+'type').hex()
    assert a['Caliber']==token(KEY+'aim').hex()
    assert a['TirIndirect'] and not a['TirReflexe'] and a['InterdireTirReflexe']
    assert a['PhysicalDamages']==30 and a['Arme']==3
    assert isclose(a['PorteeMaximale']/SCALE,30000,abs_tol=.01)
    assert isclose(a['PorteeMinimale']/SCALE,5000,abs_tol=.01)
    assert a['TempsEntreDeuxTirs']==a['NbTirParSalves']==a['AffichageMunitionParSalve']==1
    mm = dict(d.read(c['entity'])['Modules'])
    assert not {'Scanner','ScannerConfiguration','Visibility','GuidedMissile','MouvementHandler','CompanyUnit'} & mm.keys()
    assert d.read(body(d,mm['Position']))['InGeoDb']
    assert d.read(body(d,mm['Flags']))['InitialFlagSet']==d.read(body(d,dict(d.read(100026)['Modules'])['Flags']))['InitialFlagSet']
    assert d.read(body(d,mm['Damage']))['MaxDamages']==3
    assert d.read(body(d,mm['TypeUnit']))['TypeUnitValue']==ROLE_BASE+int(Kind.CRUISE)
    t = d.read(appearance(d,mm['ApparenceModel']))
    assert d.read(t['DepictionAlternatives'][0]['ref'])['MeshDescriptor']==rack[0][2]
    for name, key in [('ammo','ammo'),('targets','entity')]:
        row, = [x for x in r['ammo_tags'][name] if x['id']==c[key]]
        assert row['kind']=='CRUISE' and set(row['tags'])=={'MISSILE','CRUISE','HE','TARGETABLE'}
    print('PASS H-6N 6 individual AKD-20, Fire Pos, 3 HP, 30 HE, no LINK or scanner')
