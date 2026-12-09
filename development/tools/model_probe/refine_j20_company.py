"""Match the J-20 clone's company size to its native aircraft donor."""
from refinement_io import *


def company_list(db, uid):
    oid = dict(db.read(uid)['Modules'])['CompanyUnit']['ref']
    while db.cls(oid) == 'TModuleSelector':
        oid = db.read(oid)['Default']['ref']
    company = db.read(oid)['CompanyDescriptor']['ref']
    return dict(db.read(company)['Modules'])['UnitListCompany']['ref']


def patch_company(source):
    db = database(source)
    uid = next(i for i in range(len(db.o)) if db.cls(i) == 'TUniteAuSolDescriptor'
               and db.read(i).get('ClassNameForDebug') == 'Unit_XJU9_J20_CHI')
    target = company_list(db, uid)
    donor = company_list(db, 20690)
    assert target != donor, 'The clone must have its own company list'
    fields = ('NbUniteInCompagnieToSpawn', 'NbUniteInCompagnieMax')
    assert all(db.read(donor)[field] == 1 for field in fields)
    patched = replace_fields(source, {target: {
        field: encoded_field(db, donor, field) for field in fields}})
    checked = database(patched)
    assert all(checked.read(target)[field] == 1 for field in fields)
    assert all(checked.o[i] == db.o[i] for i in range(len(db.o)) if i != target)
    return patched, dict(unit=uid, company_list=target, native_company_list=donor,
                         before={k: db.read(target)[k] for k in fields},
                         after={k: checked.read(target)[k] for k in fields},
                         other_objects_unchanged=True)


if __name__ == '__main__':
    # Restore the complete appearance discarded by the bare diagnostic, then
    # change only the two company-size fields. This is a controlled comparison
    # against candidate 10, not a combination with the untested bare build.
    source_path = (STAGE / '11-j20-bare-presentation/before-0-NDF_Win.dat'
                   if '--restore-full-appearance' in sys.argv else
                   ACTIVE / '131544/NDF_Win.dat')
    archive = Edat(source_path)
    patched, report = patch_company(archive.get(MEMBER))
    output = STAGE / 'j20-native-company-NDF_Win.dat'
    archive.write(output, {MEMBER: patched})
    report['source'] = str(source_path)
    report['full_presentation_restored'] = '--restore-full-appearance' in sys.argv
    if '--install' in sys.argv:
        install('12-j20-native-company', {'131544/NDF_Win.dat': output})
    (STAGE / 'j20-native-company.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report))
