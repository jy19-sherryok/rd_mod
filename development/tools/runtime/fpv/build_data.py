"""Build an isolated FPV NDF candidate; never install or launch the game.

Read the current model mod so its custom meshes and units remain intact. All
retail donor graphs are cloned. Only Lie Ren's weapon-manager selector is edited.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[4]
os.environ.setdefault('WGRD_GAME_DIR', str(ROOT / 'development/build/source-game'))
sys.path[:0] = [str(ROOT / 'development/tools/controller'), str(ROOT / 'development/tools/audit')]
from formats import Edat, unpack_ndf, pack_ndf, replace_sections, dictionary, extend_dictionary
from reader import DB
from deck_rules import armored_deck_patches

MEMBER = r'pc\ndf\patchable\gfx\everything.ndfbin'
LIE_REN = 18889
DONOR = 20484  # Kiowa: real helicopter, independent company.
PREFIX = 'rd_mod/fpv/v1/'
TOKEN = hashlib.sha256((PREFIX + 'name').encode()).digest()[:8]
TOKEN = (int.from_bytes(TOKEN, 'little') & ((1 << 60) - 1)).to_bytes(8, 'little')


class Editor:
    def __init__(self, source):
        self.raw, self.sections = unpack_ndf(source)
        self.db = DB({n: bytes(self.raw[o:o+s]) for n, (o, s) in self.sections.items()})
        self.objects = list(self.db.o)
        self.strings = list(self.db.s)
        self.sources = {}
        self.aliases = {}
        self.changes = {}
        o, s = self.sections['TOPO']
        self.topo = list(struct.unpack('<' + 'I' * (s // 4), self.raw[o:o+s]))
        self.original_topo = set(self.topo)

    def clone(self, source, key):
        key = PREFIX + key
        assert key not in self.aliases
        oid = len(self.objects)
        self.objects.append(self.db.o[source])
        self.sources[oid] = source
        self.aliases[key] = oid
        if source in self.original_topo:
            self.topo.append(oid)
        if 'DescriptorId' in self.db.read(source):
            identity = hashlib.sha256(key.encode()).digest()[:16]
            assert not any(struct.pack('<I',26)+identity in obj for obj in self.objects)
            self.patch(oid, DescriptorId=identity.hex())
        return oid

    def patch(self, oid, **fields):
        self.changes.setdefault(oid, {}).update(fields)
        return oid

    def ref(self, oid):
        return {'ref': oid}

    def selector(self, source, key, **fields):
        """Clone the simulation default and its selector, keeping context gates."""
        row = self.db.read(source)
        assert self.db.cls(source) == 'TModuleSelector'
        body = self.clone(row['Default']['ref'], key + '/body')
        self.patch(body, **fields)
        outer = self.clone(source, key + '/selector')
        self.patch(outer, Default=self.ref(body))
        return outer, body

    def string_id(self, value):
        if value not in self.strings:
            self.strings.append(value)
        return self.strings.index(value)

    def encode(self, template, value):
        kind = struct.unpack_from('<I', template)[0]
        head = struct.pack('<I', kind)
        if kind == 9:
            oid = value['ref']
            return head + struct.pack('<III', 0xbbbbbbbb, oid, struct.unpack_from('<I', self.objects[oid])[0])
        if kind in (7, 28):
            return head + struct.pack('<I', self.string_id(value))
        if kind == 8:
            encoded = value.encode('utf-16le')
            return head + struct.pack('<I', len(encoded)) + encoded
        if kind in (26, 29):
            return head + bytes.fromhex(value)
        if kind == 17:
            if not value:
                return head + struct.pack('<I', 0)
            assert len(template) > 8, 'Cannot infer children from an empty template'
            return head + struct.pack('<I', len(value)) + b''.join(self.encode(template[8:], v) for v in value)
        if kind == 34:
            # Native module list: list(17) of pair(34), string(7) + ref(9).
            assert struct.unpack_from('<I', template, 4)[0] in (7, 28)
            return head + self.encode(template[4:12], value[0]) + self.encode(template[12:], value[1])
        if kind == 18:
            if not value:
                return head + struct.pack('<I', 0)
            assert len(template) > 8
            pairs = []
            for left, right in value:
                first = self.encode(template[8:], left)
                # UTF-16 map keys have variable byte lengths. Locate the
                # value in the original template, not after the new key.
                key_kind = struct.unpack_from('<I', template, 8)[0]
                key_size = (8 + struct.unpack_from('<I', template, 12)[0]
                            if key_kind == 8 else len(first))
                pairs.append(first + self.encode(template[8+key_size:], right))
            return head + struct.pack('<I', len(value)) + b''.join(pairs)
        fmt = {0: '?', 1: 'B', 2: 'i', 3: 'I', 4: 'Q', 5: 'f', 6: 'd', 11: '3f', 13: '4B'}[kind]
        return head + struct.pack('<' + fmt, *(value if kind in (11,13) else [value]))

    def template(self, source, field):
        spans = {}
        self.db.decode(source, spans)
        if field in spans:
            a, b = spans[field]
            return self.db.o[source][a:b]
        cls = self.db.cls(source)
        for oid in range(len(self.db.o)):
            if self.db.cls(oid) == cls and field in self.db.read(oid):
                return self.template(oid, field)
        raise ValueError(f'No registered field template: {cls}.{field}')

    def finish(self):
        expected = []
        for oid, fields in self.changes.items():
            source = self.sources.get(oid, oid)
            spans = {}
            self.db.decode(source, spans)
            raw = bytearray(self.objects[oid])
            missing = []
            for field, value in sorted(fields.items(), key=lambda kv: spans.get(kv[0], (-1, 0))[0], reverse=True):
                encoded = self.encode(self.template(source, field), value)
                if field in spans:
                    a, b = spans[field]
                    raw[a:b] = encoded
                else:
                    prop = self.db.p.index((field, self.db.c.index(self.db.cls(source))))
                    missing.append(struct.pack('<I', prop) + encoded)
                expected.append((oid, field, value))
            self.objects[oid] = bytes(raw) + b''.join(missing)
        strg = b''.join(struct.pack('<I', len(s.encode('latin1'))) + s.encode('latin1') for s in self.strings)
        o, s = self.sections['CHNK']
        chnk = bytearray(self.raw[o:o+s])
        struct.pack_into('<I', chnk, 4, len(self.objects))
        packed = pack_ndf(replace_sections(self.raw, self.sections, {
            'STRG': strg, 'OBJE': b''.join(o + b'\xab' * 4 for o in self.objects),
            'CHNK': chnk, 'TOPO': struct.pack('<' + 'I' * len(self.topo), *self.topo)}))
        raw, sections = unpack_ndf(packed)
        verified = DB({n: bytes(raw[o:o+s]) for n, (o, s) in sections.items()})
        for oid, field, value in expected:
            actual = verified.read(oid)[field]
            if isinstance(value, float):
                assert abs(actual - value) < max(1e-5, abs(value)*1e-6), (oid, field, actual, value)
            else:
                assert actual == json.loads(json.dumps(value)), (oid, field, actual, value)
        changed = set(self.changes)
        assert all(verified.o[i] == self.db.o[i] for i in range(len(self.db.o)) if i not in changed)
        return packed, verified


def recipe(e, test_profile=False, visuals=None):
    db = e.db
    config = json.loads((ROOT / 'development/mod/combat_changes.json').read_text(encoding='utf8'))
    if 'armored_deck' in config:
        for change in armored_deck_patches(db, config['armored_deck']):
            e.patch(change['object'], **{k: v['after'] for k, v in change['fields'].items()})
    speed = 300.0 if test_profile else 200.0
    optics = 220.0 if test_profile else 170.0
    health = 10 if test_profile else 1
    fuel_seconds = 100.0 * 3600.0 / speed
    assert db.read(LIE_REN)['ClassNameForDebug'] == 'Unit_CHI_Rangers'
    assert db.read(DONOR)['ClassNameForDebug'] == 'Unit_OH58D_Kiowa_Warrior'
    assert not any(db.read(i).get('ClassNameForDebug') == 'Unit_RD_FPV_CHI'
                   for i in range(len(db.o)) if db.cls(i) == 'TUniteAuSolDescriptor'), 'Already patched input'
    ref = e.ref
    unit = e.clone(DONOR, 'unit')
    company = e.clone(56500, 'company')
    e.patch(company, ClassNameForDebug='Company_RD_FPV_CHI', _ShortDatabaseName='Descriptor_Company_RD_FPV_CHI')
    cm = dict(db.read(56500)['Modules'])
    # Single independently controlled craft: disable player formation/group
    # orders below. Keep the native GroupableUnit state module: BE4C2A's
    # company behavior predicate dereferences it even with grouping disabled.
    order, order_body = e.selector(cm['ModernWarfareOrderable']['ref'], 'orders',
        CanLand=False, CanGoUp=False, CanGoDown=False, CanMerge=False,
        CanSplitCompany=False, CanFollowFormation=False, CanSpread=False,
        CanAskForSupply=False, CanGoGetSupply=False,
        CanLoadIntoTransport=False)
    cm['ModernWarfareOrderable'] = ref(order)
    company_list = e.clone(cm['UnitListCompany']['ref'], 'company-list')
    e.patch(company_list, NbUniteInCompagnieMax=1, CanBeSupplied=False)
    cm['UnitListCompany'] = ref(company_list)
    # Use the retail Apache's label textures for the temporary attack-helicopter
    # card icon. The model remains the cloned Hellfire depiction.
    apache_company = dict(db.read(55738)['Modules'])
    label, _ = e.selector(apache_company['Label']['ref'], 'company-label', CompanyName=TOKEN.hex())
    cm['Label'] = ref(label)
    e.patch(company, Modules=list(cm.items()))
    modules = dict(db.read(DONOR)['Modules'])
    movement = db.read(db.read(modules['MouvementHandler']['ref'])['Default']['ref'])
    # LateralSpeed/UpwardSpeed are speed limits, not acceleration or turning
    # rates. Multiplying them caused NaN native launch physics (fpv.md 3.26).
    agility = {name:movement[name]*5 for name in (
        'MaxAcceleration','MaxDeceleration','CyclicManoeuvrability',
        'TorqueManoeuvrability','GFactorLimit')}
    agility['TempsDemiTour'] = movement['TempsDemiTour']/5
    for name, fields in {
        'CompanyUnit': {'CompanyDescriptor': ref(company)},
        'TypeUnit': {'NameInMenuToken': TOKEN.hex(), 'MotherCountry': 'CHI', 'GenerateName': False,
                     'TypeUnitValue': 27, 'TypeUnitHintToken': 'b5dbe225f6450000'},
        'Selection': {},
        'Damage': {'MaxDamages': float(health), 'MaxHPForHUD': health},
        'MouvementHandler': {'Maxspeed': speed * 52, **agility},
        'Fuel': {'FuelCapacity': 100.0, 'FuelMoveDuration': fuel_seconds},
        'Visibility': {'UnitStealthBonus': 4.0},
        'ScannerConfiguration': {'OpticalStrength': optics, 'OpticalStrengthAltitude': 170.0,
                                 'SpecializedOpticalStrengths': [[6, optics]]},
        'Position': {'Radius': 130.0, 'LowAltitudeFlyingAltitude': 80.0 * 520/7,
                     'NearGroundFlyingAltitude': 80.0 * 520/7},
    }.items():
        selector, _ = e.selector(modules[name]['ref'], name, **fields)
        # CreateSpawnedUnit uses the spawned-object context (ParamId 11 = 1),
        # where retail subordinate objects omit these modules. An FPV must
        # register its own selectable company and keep its explicit FPV name.
        if name in ('CompanyUnit', 'TypeUnit', 'Selection'):
            e.patch(selector, Selection=[])
        modules[name] = ref(selector)
    # No rotor, crash or corpse controllers may retain a Kiowa mesh reference.
    del modules['HeliApparence']
    del modules['Cadavre']
    missile = db.read(89966)['MissileDescriptor']['ref']
    appearance = dict(db.read(missile)['Modules'])['ApparenceModel']['ref']
    carrier_src = db.read(appearance)['Depiction']['ref']
    depiction_src = db.read(carrier_src)['DepictionTemplate']['ref']
    depiction = e.clone(depiction_src, 'hellfire-depiction')
    e.patch(depiction, Actions=[])
    carrier = e.clone(carrier_src, 'hellfire-carrier')
    e.patch(carrier, DepictionTemplate=ref(depiction))
    app = e.clone(appearance, 'appearance')
    e.patch(app, Depiction=ref(carrier), PickableObject=True)
    modules['ApparenceModel'] = ref(app)
    # HE/HEAT share a single salvo. Retail target effectiveness chooses the
    # appropriate round just as for a tank main gun; AP=Arme-34 for HEAT.
    hit = e.clone(95524, 'hit-rule')
    e.patch(hit, HitProbability=0.5, HitProbabilityWhileMoving=0.5, MinimalCritProbability=0.0)
    ammo = []
    for key, donor, arme, damage, level in [('heat', 88703, 44, 1.0, 2), ('he', 88704, 3, 5.0, 3)]:
        aid = e.clone(donor, key)
        e.patch(aid, Name=TOKEN.hex(), TypeName=TOKEN.hex(), Arme=arme, PhysicalDamages=damage, Level=level,
            EfficaciteSelonPortee=False, PorteeMaximale=750.0*520/7,
            PorteeMaximaleBateaux=750.0*520/7, PorteeMaximaleTBA=750.0*520/7,
            PorteeMinimale=0.0, PorteeMinimaleTBA=0.0,
            TempsDeVisee=0.0, TempsEntreDeuxTirs=3600.0, TempsEntreDeuxSalves=3600.0,
            NbTirParSalves=1, AffichageMunitionParSalve=1, NbrProjectilesSimultanes=1,
            NoiseDissimulationMalus=0.0, HitRollRule=ref(hit), SupplyCost=1,
            # Preserve the tank HE donor's native small-area blast and falloff.
            # HEAT remains contact-sized. Zero disables even direct-hit HP.
            FireTriggeringProbability=0.0,
            RadiusSplashPhysicalDamages=(db.read(donor)['RadiusSplashPhysicalDamages']
                                         if key == 'he' else 1.0*520/7),
            SuppressDamages=121.0)
        mount = e.clone(72208, key + '/mount')
        e.patch(mount, Ammunition=ref(aid), SalvoStockIndex=0, SalvoStockIndex_ForInterface=0,
                TirEnMouvement=True)
        ammo.append(mount)
    # Kiowa's unit-fixed mount aims by turning the entire aircraft. An internal
    # two-axis mount can acquire within the forward hemisphere while the native
    # helicopter keeps moving; the drone has no cosmetic weapon turret.
    turret = e.clone(52834, 'collision-turret')
    e.patch(turret, MountedWeaponDescriptorList=[ref(a) for a in ammo],
            AngleRotationMax=3.141592653589793, AngleRotationMinPitch=-1.5707963267948966,
            AngleRotationMaxPitch=1.5707963267948966, AngleRotationBasePitch=0.0,
            VitesseRotation=31.41592653589793)
    salves = [1] + [-1]*28
    wm, _ = e.selector(modules['WeaponManager']['ref'], 'weapon-manager',
                       TurretDescriptorList=[ref(turret)], Salves=salves)
    modules['WeaponManager'] = ref(wm)
    death = e.clone(db.read(DONOR)['DeathExplosionAmmo']['ref'], 'death-no-damage')
    e.patch(death, PhysicalDamages=0.0, SuppressDamages=0.0, RadiusSplashPhysicalDamages=0.0,
            RadiusSplashSuppressDamages=0.0, RayonPinned=0.0, FireTriggeringProbability=0.0)
    e.patch(unit, Modules=list(modules.items()), ClassNameForDebug='Unit_RD_FPV_CHI',
        _ShortDatabaseName='Descriptor_Unit_RD_FPV_CHI', NameInMenuToken=TOKEN.hex(),
        MotherCountry='CHI', Nationalite=1, UnitMovingType=6, VitesseCombat=speed*52,
        Factory=11, MaxPacks=1, MaxDeployableAmount=[0]*5, ShowInMenu=[False]*5,
        ProductionPrice=[0]*5, ProductionTime=0, DeathExplosionAmmo=ref(death))
    # Lie Ren: retain assault-rifle and AT weapons, replace only the MG mount.
    hunter_modules = dict(db.read(LIE_REN)['Modules'])
    original_wm = db.read(hunter_modules['WeaponManager']['ref'])['Default']['ref']
    hunter_ammo = e.clone(89966, 'inventory-ammo')
    e.patch(hunter_ammo, Name=TOKEN.hex(), TypeName=TOKEN.hex(), PorteeMaximale=0.0, PorteeMinimale=0.0,
        PorteeMaximaleBateaux=0.0, PorteeMinimaleBateaux=0.0, InterdireTirReflexe=True,
        NoiseDissimulationMalus=0.0, SupplyCost=1, TirReflexe=False,
        HitRollRule=ref(hit), Arme=44, PhysicalDamages=1.0)
    mount = e.clone(61516, 'inventory-mount')
    e.patch(mount, Ammunition=ref(hunter_ammo), TirContinu=False, TirEnMouvement=True)
    turrets = list(db.read(original_wm)['TurretDescriptorList'])
    assert db.read(turrets[1]['ref'])['MountedWeaponDescriptorList'] == [ref(61515), ref(61516)]
    hunter_turret = e.clone(turrets[1]['ref'], 'hunter-turret')
    e.patch(hunter_turret, MountedWeaponDescriptorList=[ref(61515), ref(mount)])
    turrets[1] = ref(hunter_turret)
    stock = list(db.read(original_wm)['Salves'])
    stock[2] = 2
    hunter_wm, _ = e.selector(hunter_modules['WeaponManager']['ref'], 'hunter-weapon-manager',
                             TurretDescriptorList=turrets, Salves=stock)
    hunter_modules['WeaponManager'] = ref(hunter_wm)
    e.patch(LIE_REN, Modules=list(hunter_modules.items()))
    # Private native path style. The existing order path remains byte-identical;
    # only append our bank entry to the shared drawing manager.
    link_state = e.clone(115045, 'link-state')
    link_gfx = e.clone(115046, 'link-gfx')
    e.patch(link_gfx, UseCurvature=False, Width=125.0, ArrowLength=0.0,
            ArrowWidth=0.0, EndPathShapeMode=0)
    link_path = e.clone(115039, 'link-path')
    e.patch(link_path, PathStateDescriptor=ref(link_state), GfxPath=ref(link_gfx),
            NearClipOffset=0.0, FarClipOffset=0.0, Opacity=0.22,
            GrowingDuration=0.0, WaitingDuration=-2.0, FadingOffDuration=0.0)
    bank = list(db.read(115032)['PathDrawerBank'])
    bank.append(['rd_fpv_link', ref(link_path)])
    e.patch(115032, PathDrawerBank=bank)
    if visuals:
        # Keep the gameplay graph and identities intact. The model is a
        # compiled private Toolkit resource; the retail Hellfire is untouched.
        mesh = e.clone(112544, 'quad-mesh')
        e.patch(mesh, FileName=visuals['model_resource'])
        visible = e.clone(112168, 'quad-depiction')
        e.patch(visible, MeshDescriptor=ref(mesh))
        rotors = []
        for index, direction in enumerate((-1, 1, 1, -1), 1):
            rotor = e.clone(100161, f'quad-rotor/{index}')
            e.patch(rotor, NbBlade=3, RotationAxis=[0.0,0.0,1.0],
                RotationSpeed=direction*visuals['rotation_speed'],
                BladesBoneName=f'FPV_Rotor_{index}', RotorBoneName=f'FPV_Motor_{index}',
                BlurActionId=[])
            rotors.append(ref(rotor))
        pack = e.clone(89824, 'quad-rotor-pack')
        e.patch(pack, ListeRotor=rotors)
        operator = e.clone(74518, 'quad-rotor-operator')
        e.patch(operator, RotorPack=ref(pack))
        e.patch(depiction, DepictionAlternatives=[ref(visible)], Operators=[ref(operator)])
        modules['HeliApparence'] = ref(30805)
        e.patch(unit, Modules=list(modules.items()))
        e.patch(app, GameplayBBoxBoneName='Chassis')
    return {'unit': unit, 'company': company, 'hunter': LIE_REN, 'inventory_stock_index': 2,
            'inventory_mount': mount, 'order_body': order_body, 'missile_donor': missile,
            'profile': 'test' if test_profile else 'normal', 'cruise_kmh': speed,
            'optical_strength': optics, 'health': health, 'fuel_move_seconds': fuel_seconds,
            'visual_model': visuals, 'cruise_height_m':80.0, 'launch_height_m':25.0, 'launch_seconds':1.0,
            'attack_range_m':750.0, 'agility_multiplier':5.0,
            'armored_deck': config.get('armored_deck')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    active = Path(r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon\mods\ztz85iia_model_probe')
    parser.add_argument('--ndf', type=Path, default=active/'131544/NDF_Win.dat')
    parser.add_argument('--loc', type=Path, default=active/'130278/131544/ZZ_Win.dat')
    parser.add_argument('--out', type=Path, default=ROOT/'development/build/fpv/data')
    parser.add_argument('--test-profile', action='store_true',
                        help='Temporary combat testing: 10 HP, 300 km/h, exceptional ground optics; keep 100 km endurance')
    parser.add_argument('--visuals', type=Path, default=ROOT/'development/mod/assets/fpv/visuals.json',
                        help='Private compiled quadcopter model manifest; absent keeps the Hellfire placeholder')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    archive = Edat(args.ndf)
    editor = Editor(archive.get(MEMBER))
    visuals = json.loads(args.visuals.read_text(encoding='utf8')) if args.visuals.exists() else None
    report = recipe(editor, args.test_profile, visuals)
    packed, verified = editor.finish()
    output = args.out/'NDF_Win.dat'
    archive.write(output, {MEMBER: packed})
    readback = Edat(output)
    assert readback.get(MEMBER) == packed
    assert all(readback.get(n) == archive.get(n) for n in archive.entries if n != MEMBER)
    loc = Edat(args.loc)
    replacements = {}
    for name in loc.entries:
        if name.endswith(r'\localisation\unites.dic'):
            existing = dictionary(loc.get(name))
            assert TOKEN not in existing, 'FPV token already exists'
            replacements[name] = extend_dictionary(loc.get(name), {TOKEN: 'FPV'.encode('utf-16le')}, {})
    assert replacements
    loc.write(args.out/'ZZ_Win.dat', replacements)
    report.update(aliases=editor.aliases, source_sha256=hashlib.sha256(args.ndf.read_bytes()).hexdigest(),
        source_path=str(args.ndf.resolve()), localisation_source_path=str(args.loc.resolve()),
        ndf_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
        localisation_sha256=hashlib.sha256((args.out/'ZZ_Win.dat').read_bytes()).hexdigest(),
        original_objects=len(editor.db.o), added_objects=len(verified.o)-len(editor.db.o),
        modified_original_objects=sorted(i for i in editor.changes if i < len(editor.db.o)),
        unit_guid=verified.read(report['unit'])['DescriptorId'],
        company_guid=verified.read(report['company'])['DescriptorId'],
        he_guid=verified.read(editor.aliases[PREFIX+'he'])['DescriptorId'],
        heat_guid=verified.read(editor.aliases[PREFIX+'heat'])['DescriptorId'],
        inventory_guid=verified.read(editor.aliases[PREFIX+'inventory-ammo'])['DescriptorId'],
        hunter_guid=verified.read(LIE_REN)['DescriptorId'], status='offline-candidate-not-installed')
    (args.out/'report.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    header = '#pragma once\n#include <array>\n#include <cstdint>\nnamespace rd::fpv::data {\n'
    header += 'inline constexpr double fuel_move_seconds = '+str(report['fuel_move_seconds'])+';\n'
    header += 'inline constexpr double cruise_kmh = '+str(report['cruise_kmh'])+';\n'
    for key in ('cruise_height_m','launch_height_m','launch_seconds','attack_range_m'):
        header += 'inline constexpr double '+key+' = '+str(report[key])+';\n'
    for key in ('unit', 'company', 'hunter', 'he', 'heat', 'inventory'):
        guid = bytes.fromhex(report[key+'_guid'])
        header += 'inline constexpr std::array<std::uint8_t,16> '+key+'_guid{'+','.join(str(v) for v in guid)+'};\n'
    header += '}\n'
    (args.out/'fpv_data.h').write_text(header, encoding='utf8')
    print(json.dumps({k: v for k, v in report.items() if k != 'aliases'}, indent=2))


if __name__ == '__main__':
    main()
