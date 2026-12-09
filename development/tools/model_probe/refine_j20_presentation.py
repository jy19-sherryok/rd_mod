"""Remove the J-20's donor pilot and give its missiles independent names.

Only the clone's depiction and weapon mounts change. Retail AIM ammunition,
projectile models, flight controls, and deck serialization remain untouched.
"""
from refinement_io import *
from formats import dictionary, extend_dictionary


MISSILES = [(89905, 'PL-10', 'a110202612080001'),
            (91728, 'PL-15', 'a115202612080001')]


def patch_presentation(source):
    db = database(source)
    objects = list(db.o)
    raw, sections = unpack_ndf(source)
    roots = list(struct.unpack('<' + 'I' * (sections['TOPO'][1] // 4),
                               raw[sections['TOPO'][0]:sum(sections['TOPO'])]))

    def ref(oid):
        return struct.pack('<IIII', 9, 0xbbbbbbbb, oid, struct.unpack_from('<I', objects[oid])[0])

    def vector(values):
        return struct.pack('<II', 17, len(values)) + b''.join(values)

    def rewritten(oid, changes):
        spans = {}
        db.decode(oid, spans)
        result = bytearray(objects[oid])
        for field, encoded in sorted(changes.items(), key=lambda item: spans[item[0]][0], reverse=True):
            start, end = spans[field]
            result[start:end] = encoded
        return bytes(result)

    uid = next(i for i in range(len(db.o)) if db.cls(i) == 'TUniteAuSolDescriptor'
               and db.read(i).get('ClassNameForDebug') == 'Unit_XJU9_J20_CHI'
               and 'Modules' in db.read(i))
    modules = dict(db.read(uid)['Modules'])
    carriage = modules['MissileCarriage']['ref']
    while 'Default' in db.read(carriage):
        carriage = db.read(carriage)['Default']['ref']
    connoisseur = db.read(carriage)['Connoisseur']['ref']
    assert db.cls(connoisseur) == 'TMissileCarriageConnoisseur'
    # The retail connoisseur is a top-level resource. Preserve that status
    # for its clone, which is also referenced by the depiction generator.
    registration_added = []
    if 57425 in roots and connoisseur not in roots:
        roots.append(connoisseur)
        registration_added.append(connoisseur)
    appearance = db.read(modules['ApparenceModel']['ref'])
    dep = db.read(appearance['Depiction']['ref'])['DepictionTemplate']['ref']
    subdeps = db.read(dep).get('SubDepictions', [])
    pilots = [item['ref'] for item in subdeps if db.read(item['ref']).get('Anchor') == 'Pilot']
    retained = [ref(item['ref']) for item in subdeps if item['ref'] not in pilots]
    objects[dep] = rewritten(dep, {'SubDepictions': vector(retained)})

    manager = modules['WeaponManager']['ref']
    while 'Default' in db.read(manager):
        manager = db.read(manager)['Default']['ref']
    turrets = db.read(manager)['TurretDescriptorList']
    assert len(turrets) == 2
    ammo_ids = []
    for turret, (stock_id, name, token) in zip(turrets, MISSILES):
        mounts = db.read(turret['ref'])['MountedWeaponDescriptorList']
        assert len(mounts) == 1
        mount = mounts[0]['ref']
        current = db.read(mount)['Ammunition']['ref']
        identity = hashlib.sha256(('rd_mod/XJU9_J20_CHI/' + name).encode()).digest()[:16]
        matches = [i for i in range(len(db.o)) if db.cls(i) == 'TAmmunition'
                   and db.read(i).get('DescriptorId') == identity.hex()]
        assert len(matches) <= 1, 'Duplicate J-20 ammunition identity'
        if matches:
            ammo = matches[0]
            assert db.read(ammo)['Name'] == token
        else:
            # Preserve every gameplay field from the currently mounted ammo.
            objects.append(rewritten(current, {
                'DescriptorId': struct.pack('<I', 26) + identity,
                'Name': struct.pack('<I', 29) + bytes.fromhex(token)}))
            ammo = len(objects) - 1
        if ammo not in roots:
            roots.append(ammo)
        objects[mount] = rewritten(mount, {'Ammunition': ref(ammo)})
        ammo_ids.append(ammo)

    chunk = bytearray(raw[sections['CHNK'][0]:sum(sections['CHNK'])])
    struct.pack_into('<I', chunk, 4, len(objects))
    separator = b'\xab' * 4
    patched = pack_ndf(replace_sections(raw, sections, {
        'OBJE': separator.join(objects) + separator,
        'CHNK': bytes(chunk),
        'TOPO': struct.pack('<' + 'I' * len(roots), *roots)}))
    checked = database(patched)
    assert encoded_field(checked, uid, 'Modules') == encoded_field(db, uid, 'Modules')
    assert all(checked.read(item['ref']).get('Anchor') != 'Pilot'
               for item in checked.read(dep)['SubDepictions'])
    for ammo, (stock_id, name, token) in zip(ammo_ids, MISSILES):
        row = checked.read(ammo)
        assert row['Name'] == token
        assert row['MissileDescriptor'] == db.read(stock_id)['MissileDescriptor']
        assert checked.o[stock_id] == db.o[stock_id]
        assert ammo in roots
    from refine_j20_company import patch_company
    patched, company = patch_company(patched)
    return patched, {'unit': uid, 'depiction': dep, 'removed_pilot_subdepictions': pilots,
                     'ammo': ammo_ids, 'names': [item[1] for item in MISSILES],
                     'resource_registration_added': registration_added,
                     'company': company,
                     'native_unit_modules_preserved': True}


def localized_archive():
    archive = Edat(ACTIVE / '130278/131544/ZZ_Win.dat')
    edits = {}
    for entry in archive.entries:
        if not entry.endswith(r'\localisation\unites.dic'):
            continue
        additions = {bytes.fromhex(token): name.encode('utf-16-le') for _, name, token in MISSILES}
        present = dictionary(archive.get(entry))
        assert all(present.get(token, value) == value for token, value in additions.items())
        missing = {token: value for token, value in additions.items() if token not in present}
        if missing:
            edits[entry] = extend_dictionary(archive.get(entry), missing, {})
    output = STAGE / 'j20-presentation-ZZ_Win.dat'
    archive.write(output, edits)
    return output


if __name__ == '__main__':
    archive = Edat(ACTIVE / '131544/NDF_Win.dat')
    patched, report = patch_presentation(archive.get(MEMBER))
    output = STAGE / 'j20-presentation-NDF_Win.dat'
    archive.write(output, {MEMBER: patched})
    localization = localized_archive()
    if '--install' in sys.argv:
        install('09-j20-presentation', {'131544/NDF_Win.dat': output,
                                      '130278/131544/ZZ_Win.dat': localization})
    (STAGE / 'j20-presentation.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report))
