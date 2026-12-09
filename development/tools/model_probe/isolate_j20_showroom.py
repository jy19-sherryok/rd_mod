"""Install a reversible, bare-airframe J-20 appearance for armory diagnosis.

This is an isolation build, not a release configuration. It keeps the original
pose operator and the same mesh/LOD resources, but disables optional visual
children and actions. Gameplay modules and every other unit stay unchanged.
"""
from refinement_io import *

archive = Edat(ACTIVE / '131544/NDF_Win.dat')
source = archive.get(MEMBER)
db = database(source)
uid = next(i for i in range(len(db.o)) if db.cls(i) == 'TUniteAuSolDescriptor'
           and db.read(i).get('ClassNameForDebug') == 'Unit_XJU9_J20_CHI'
           and 'Modules' in db.read(i))
appearance = db.read(dict(db.read(uid)['Modules'])['ApparenceModel']['ref'])
dep = db.read(appearance['Depiction']['ref'])['DepictionTemplate']['ref']
template = db.read(dep)
pose = [item['ref'] for item in template['Operators']
        if db.cls(item['ref']) == 'TCosmeticSetToPoseOperatorDesc']
assert len(pose) == 1
changes = {field: encoded_field(db, dep, field)[:4] + struct.pack('<I', 0)
           for field in ('SubDepictions', 'SubDepictionGenerators', 'Actions')}
changes['Operators'] = struct.pack('<II', 17, 1) + struct.pack(
    '<IIII', 9, 0xbbbbbbbb, pose[0], db.c.index(db.cls(pose[0])))
patched = replace_fields(source, {dep: changes})
checked = database(patched)
assert checked.read(dep)['DepictionAlternatives'] == template['DepictionAlternatives']
assert all(checked.o[i] == db.o[i] for i in range(len(db.o)) if i != dep)
assert all(checked.read(dep)[field] == [] for field in ('SubDepictions', 'SubDepictionGenerators', 'Actions'))
output = STAGE / 'j20-bare-presentation-NDF_Win.dat'
archive.write(output, {MEMBER: patched})
if '--install' in sys.argv:
    install('11-j20-bare-presentation', {'131544/NDF_Win.dat': output})
(STAGE / 'j20-bare-presentation.json').write_text(json.dumps({
    'unit': uid, 'changed_depiction': dep, 'kept_pose_operator': pose[0],
    'main_meshes_and_lods_unchanged': True, 'gameplay_unchanged': True,
    'diagnostic_only': True, 'awaiting': ['armory_main_preview_center', 'retained_background_instances']
}, indent=2))
print('Prepared bare-airframe isolation build; original pose operator retained')
