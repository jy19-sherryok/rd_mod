"""Restore the Type 85-III stock mesh paths while retaining modern unit data."""
from refinement_io import *

archive = Edat(ACTIVE / '131544/NDF_Win.dat')
source = archive.get(MEMBER)
db = database(source)
retail = database(Edat(GAME / 'Data/WarGame/PC/131544/NDF_Win.dat').get(MEMBER))


def alternatives(database):
    module = database.read(dict(database.read(20067)['Modules'])['ApparenceModel']['ref'])
    depiction = database.read(module['Depiction']['ref'])
    template = database.read(depiction['DepictionTemplate']['ref'])
    result = {}
    for ref in template['DepictionAlternatives']:
        item = database.read(ref['ref'])
        mesh_id = item['MeshDescriptor']['ref']
        result[item['SelectorId']] = (mesh_id, database.read(mesh_id)['FileName'])
    return result


stock = alternatives(retail)
current = alternatives(db)
paths = list(dict.fromkeys(path for _, path in stock.values()))
changes = {}
for selector, (oid, _) in current.items():
    path = stock[selector][1]
    encoded = bytearray(encoded_field(db, oid, 'FileName'))
    struct.pack_into('<I', encoded, 4, len(db.s) + paths.index(path))
    changes[oid] = {'FileName': bytes(encoded)}
patched = replace_fields(source, changes, paths)
verified = database(patched)
assert {k: v[1] for k, v in alternatives(verified).items()} == {k: v[1] for k, v in stock.items()}
for key in ('WeaponManager', 'MissileCarriage', 'Supply', 'CompanyUnit'):
    assert dict(verified.read(20067)['Modules']).get(key) == dict(db.read(20067)['Modules']).get(key)
output = STAGE / 'ztz100-restored.dat'
archive.write(output, {MEMBER: patched})
install('02-ztz100-stock', {'131544/NDF_Win.dat': output})
print('Restored stock Type 85-III paths', stock)
