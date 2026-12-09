"""Give only the J-20 clone two internal AIM-derived missile groups."""
from refinement_io import *
from formats import dictionary, extend_dictionary

archive = Edat(ACTIVE/'131544/NDF_Win.dat')
source = archive.get(MEMBER)
db = database(source)
unit_id = next(i for i in range(len(db.o)) if db.cls(i) == 'TUniteAuSolDescriptor'
               and db.read(i).get('ClassNameForDebug') == 'Unit_XJU9_J20_CHI' and 'Modules' in db.read(i))
objects = list(db.o)
strings = list(db.s)

# TypeUnit has its own name token, used by some game contexts and filters.
# Follow only this clone's selector tree to avoid renaming its retail donor.
def references(value):
    if isinstance(value, dict):
        if 'ref' in value:
            yield value['ref']
        else:
            for child in value.values():
                yield from references(child)
    elif isinstance(value, list):
        for child in value:
            yield from references(child)


type_names = []
pending = [dict(db.read(unit_id)['Modules'])['TypeUnit']['ref']]
seen = set()
while pending:
    oid = pending.pop()
    if oid in seen:
        continue
    seen.add(oid)
    if db.cls(oid) == 'TTypeUnitModuleDescriptor':
        type_names.append(oid)
    elif db.cls(oid) in ('TModuleSelector', 'TModuleSelectorFilter'):
        pending.extend(references(db.read(oid)))
assert type_names and all(oid >= unit_id for oid in type_names), 'TypeUnit naming must stay local to this clone'


def string(value):
    if value not in strings:
        strings.append(value)
    return struct.pack('<II', 7, strings.index(value))


def ref(oid):
    return struct.pack('<IIII', 9, 0xbbbbbbbb, oid, struct.unpack_from('<I', objects[oid])[0])


def vector(items):
    return struct.pack('<II', 17, len(items)) + b''.join(items)


def rewrite(oid, changes):
    spans = {}
    db.decode(oid, spans)
    value = bytearray(objects[oid])
    for name, encoded in sorted(changes.items(), key=lambda p: spans[p[0]][0], reverse=True):
        start, end = spans[name]
        value[start:end] = encoded
    return bytes(value)


def clone(oid, changes):
    objects.append(rewrite(oid, changes))
    return len(objects)-1


for oid in type_names:
    objects[oid] = rewrite(oid, {'NameInMenuToken': encoded_field(db, unit_id, 'NameInMenuToken')})


new_ammo = []
turrets = []
for ammo_id, mount_id, turret_id, token in [
        (89905, 78264, 57422, 'a110202612080001'),
        (91728, 78265, 57423, 'a115202612080001')]:
    # Keep retail ammo while fixing the unit's native module serialization.
    # Earlier custom-ammo experiments also had malformed Modules data, so
    # they did not isolate whether ammunition registration was sufficient.
    ammo = ammo_id
    mount = clone(mount_id, {'Ammunition': ref(ammo)})
    turrets.append(clone(turret_id, {'MountedWeaponDescriptorList': vector([ref(mount)])}))
    new_ammo.append(ammo)
wm_id = dict(db.read(unit_id)['Modules'])['WeaponManager']['ref']
while 'Default' in db.read(wm_id):
    wm_id = db.read(wm_id)['Default']['ref']
objects[wm_id] = rewrite(wm_id, {'TurretDescriptorList': vector([ref(i) for i in turrets]),
                                'Salves': encoded_field(db, 45795, 'Salves'),
                                'SalvoIsMainSalvo': encoded_field(db, 45795, 'SalvoIsMainSalvo')})


def depiction(uid):
    module = db.read(dict(db.read(uid)['Modules'])['ApparenceModel']['ref'])
    return db.read(db.read(module['Depiction']['ref'])['DepictionTemplate']['ref'])


unit_dep = depiction(unit_id)
donor_dep = depiction(20635)
high_mesh = db.read(unit_dep['DepictionAlternatives'][0]['ref'])['MeshDescriptor']['ref']
connoisseur = clone(57425, {'MeshDescriptor': ref(high_mesh)})
module = clone(45797, {'Connoisseur': ref(connoisseur)})
# Keep the retail selector that disables the simulation carriage controller
# in armory/display contexts. A bare controller descriptor bypasses this gate.
module_selector = clone(32898, {'Default': ref(module)})
modules = db.read(unit_id)['Modules']
assert 'MissileCarriage' not in dict(modules)
# Modules is a native list (17) of typed pairs (34), NOT a map (18).
# DB.read() renders both as Python pairs and therefore cannot detect this
# mismatch. The engine's module loader requires the retail wire types.
assert struct.unpack_from('<I', encoded_field(db, unit_id, 'Modules'))[0] == 17
encoded_modules = vector([struct.pack('<I', 34)+string(k)+ref(v['ref']) for k, v in modules]
                         + [struct.pack('<I', 34)+string('MissileCarriage')+ref(module_selector)])
objects[unit_id] = rewrite(unit_id, {'Modules': encoded_modules})
donor_generator = donor_dep['SubDepictionGenerators'][0]['ref']
generator = clone(donor_generator, {'MissileCarriageConnoisseur': ref(connoisseur)})
dep_id = db.read(db.read(dict(db.read(unit_id)['Modules'])['ApparenceModel']['ref'])['Depiction']['ref'])['DepictionTemplate']['ref']
objects[dep_id] = rewrite(dep_id, {
    'SubDepictionGenerators': vector([ref(generator)]),
    'Actions': encoded_field(db, db.read(db.read(dict(db.read(20635)['Modules'])['ApparenceModel']['ref'])['Depiction']['ref'])['DepictionTemplate']['ref'], 'Actions')})

# Run the same exhaust effect on two distinct nozzle anchors.
actions = donor_dep['Actions']
reactor = next(value['ref'] for keys, value in actions if keys == ['reactor'])
descriptor = db.read(reactor)['ActionDescriptor']['ref']
second_descriptor = clone(descriptor, {'SousMobile': string('FX_Reacteur_02')})
second_reactor = clone(reactor, {'ActionDescriptor': ref(second_descriptor)})
composite_class = db.c.index('TCompositeHappening')
subhappenings = db.p.index(('SubHappenings', composite_class))
objects.append(struct.pack('<II', composite_class, subhappenings) + vector([ref(reactor), ref(second_reactor)]))
both_reactors = len(objects)-1
encoded_actions = struct.pack('<II', 18, len(actions))
encoded_actions += b''.join(vector([string(key) for key in keys]) + ref(both_reactors if keys == ['reactor'] else value['ref'])
                            for keys, value in actions)
# rewrite() starts from the existing object buffer, retaining the generator edit.
spans = {}
db.decode(dep_id, spans)
start, end = spans['Actions']
value = objects[dep_id]
objects[dep_id] = value[:start] + encoded_actions + value[end:]

# The donor firing actions use their carriage slots and the missile descriptors
# retain their retail AIM projectile models. Internal bone groups AA_1 and AA_2
# provide side-bay and main-bay stations in the new skeleton.
raw, sections = unpack_ndf(source)
strg = raw[sections['STRG'][0]:sum(sections['STRG'])]
for value in strings[len(db.s):]:
    encoded = value.encode('utf8')
    strg += struct.pack('<I', len(encoded)) + encoded
chunk = bytearray(raw[sections['CHNK'][0]:sum(sections['CHNK'])])
struct.pack_into('<I', chunk, 4, len(objects))
separator = b'\xab'*4
patched = pack_ndf(replace_sections(raw, sections, {'STRG': strg, 'OBJE': separator.join(objects)+separator, 'CHNK': bytes(chunk)}))
verified = database(patched)
assert struct.unpack_from('<I', encoded_field(verified, unit_id, 'Modules'))[0] == 17
assert len(verified.read(wm_id)['TurretDescriptorList']) == 2
assert [verified.read(i)['MissileDescriptor'] for i in new_ammo] == [db.read(i)['MissileDescriptor'] for i in (89905, 91728)]
assert verified.read(20635) == db.read(20635)
from refine_j20_presentation import patch_presentation
patched, presentation = patch_presentation(patched)
new_ammo = presentation['ammo']
out = STAGE/'j20-missiles.dat'
archive.write(out, {MEMBER: patched})
loc = Edat(ACTIVE/'130278/131544/ZZ_Win.dat')
edits = {}
for name in loc.entries:
    if name.endswith(r'\localisation\unites.dic'):
        additions = {bytes.fromhex('a110202612080001'): 'PL-10'.encode('utf-16-le'),
                     bytes.fromhex('a115202612080001'): 'PL-15'.encode('utf-16-le')}
        existing = dictionary(loc.get(name))
        missing = {token: value for token, value in additions.items() if token not in existing}
        assert all(existing.get(token, value) == value for token, value in additions.items())
        edits[name] = extend_dictionary(loc.get(name), missing, {})
assert edits
locout = STAGE/'j20-missiles-ZZ_Win.dat'
loc.write(locout, edits)
if '--install' in sys.argv:
    install('04-j20-missiles', {'131544/NDF_Win.dat': out, '130278/131544/ZZ_Win.dat': locout})
(STAGE/'j20-missiles.json').write_text(json.dumps({'unit':unit_id,'weapon_manager':wm_id,'turrets':turrets,'ammo':new_ammo,'stations':['AA_1_1','AA_1_2','AA_2_1','AA_2_2','AA_2_3','AA_2_4']},indent=2))
print('Verified PL-10 / PL-15 with retail AIM gameplay and no pilot subdepiction')
