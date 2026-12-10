"""Isolated, checkpointed country/coalition experiment on the active local mod.

Build, install and restore are separate. Retail countries, unit identifiers and
coalition entries remain in place; serializer entries are appended only.
"""
import argparse
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent/'fpv'))
from build_data import Editor, Edat, MEMBER, ROOT, dictionary, extend_dictionary
import deploy as fpv
import deck_layout as deck

STAGE = ROOT/'development/build/country-probe'
STATE = STAGE/'deployment.json'
NDF = fpv.ACTIVE/'131544/NDF_Win.dat'
LOC = fpv.ACTIVE/'130278/131544/ZZ_Win.dat'
UI_LOC = fpv.ACTIVE/'116084/130278/ZZ_Win.dat'
UI_LOC_SOURCE = fpv.GAME/'Data/WarGame/PC/116084/130278/ZZ_Win.dat'
UI = r'pc\ndf\patchable\ui\components.ndfbin'
COUNTRY, COALITION = 'RUS', 'SAHOL'
DONORS = (18758, 18760, 18761)  # BMP-1K, BMP-685, BMP-2


def name_token(value):
    # Retail 502770: a reversible six-bit name encoding, at most ten chars.
    alphabet = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_abcdefghijklmnopqrstuvwxyz'
    if not value or len(value) > 10:
        raise ValueError('Name token must contain 1..10 characters')
    result = 0
    for character in value:
        result = result*64 + alphabet.index(character)+1
    return result.to_bytes(8, 'little')


def add_map(row, key, value):
    if key in dict(row):
        raise ValueError(f'Already registered: {key}')
    return row + [[key, value]]


def recipe(e, include_russia=False):
    d = e.db
    find = lambda cls: next(i for i in range(len(d.o)) if d.cls(i) == cls)
    attributes = find('TDeckAttributes')
    rules = find('TShowRoomDeckRuleManager')
    serializer = find('TShowRoomDeckSerializer')
    a, r, s = (d.read(i) for i in (attributes, rules, serializer))
    countries = [[k, v+[COUNTRY] if k == 1 and include_russia else v] for k,v in a['MapFactionToCountry']]
    coalitions = [[k, v+[COALITION] if k == 0 else v] for k,v in a['MapFactionToCoalition']]
    assert COUNTRY not in s['CountriesPACT'] and COALITION not in s['Coalitions']
    assert len(s['CountriesPACT']) < 31 and len(s['Coalitions']) < 15
    e.patch(attributes, MapFactionToCountry=countries, MapFactionToCoalition=coalitions,
            MapCoalitionToCountry=add_map(a['MapCoalitionToCountry'], COALITION, ['SA','HOL']))
    country_modifiers = r['ModifiersForCountry']
    if include_russia:
        country_modifier = e.clone(dict(country_modifiers)['URSS']['ref'], 'country-probe/rules-rus')
        country_modifiers = add_map(country_modifiers, COUNTRY, e.ref(country_modifier))
    coalition_modifier = e.clone(dict(r['ModifiersForCoalition'])['NLGR']['ref'], 'country-probe/rules-sahol')
    constraints = list(r['ValidCombinations'])
    counts = {}
    variants = [('Coalition','NLGR',COALITION)]
    if include_russia:
        variants.append(('Country','URSS',COUNTRY))
    for field, old, new in variants:
        donors = [v['ref'] for v in r['ValidCombinations'] if d.read(v['ref']).get(field) == old]
        assert donors
        counts[new] = len(donors)
        for source in donors:
            oid = e.clone(source, f'country-probe/constraint-{new}-{source}')
            e.patch(oid, **{field:new})
            constraints.append(e.ref(oid))
    e.patch(rules, ValidCombinations=constraints,
            ModifiersForCountry=country_modifiers,
            ModifiersForCoalition=add_map(r['ModifiersForCoalition'], COALITION, e.ref(coalition_modifier)))
    ids = list(s['PactUnitIds'])
    unused = iter(i for i in range(1, 2048) if i not in dict(ids))
    units = []
    for source in DONORS if include_russia else ():
        row = d.read(source)
        assert row['MotherCountry'] == 'URSS' and row['Nationalite'] == 1
        key = f'country-probe/unit-{source}'
        unit = e.clone(source, key)
        modules = dict(row['Modules'])
        company_selector = d.read(modules['CompanyUnit']['ref'])
        company_source = d.read(company_selector['Default']['ref'])['CompanyDescriptor']['ref']
        company = e.clone(company_source, key+'/company')
        e.patch(company, ClassNameForDebug='Company_RD_RUS_'+str(source),
                _ShortDatabaseName='Descriptor_Company_RD_RUS_'+str(source))
        modules['CompanyUnit'] = e.ref(e.selector(modules['CompanyUnit']['ref'], key+'/company-link',
                CompanyDescriptor=e.ref(company))[0])
        modules['TypeUnit'] = e.ref(e.selector(modules['TypeUnit']['ref'], key+'/type',
                MotherCountry=COUNTRY)[0])
        for field in ('CompanyUnit', 'TypeUnit'):
            e.patch(modules[field]['ref'], Selection=[])
        e.patch(unit, MotherCountry=COUNTRY, Modules=list(modules.items()),
                ClassNameForDebug='Unit_RD_RUS_'+str(source),
                _ShortDatabaseName='Descriptor_Unit_RD_RUS_'+str(source))
        identifier = next(unused)
        ids.append([identifier, e.ref(unit)])
        units.append(dict(source=source, unit=unit, company=company,
                          serializer_id=identifier, name=row['AliasName']))
    e.patch(serializer, CountriesPACT=s['CountriesPACT']+([COUNTRY] if include_russia else []),
            Coalitions=s['Coalitions']+[COALITION], PactUnitIds=ids)
    return dict(include_russia=include_russia, units=units, constraint_counts=counts,
                attributes=attributes, rules=rules, serializer=serializer)


def ui_recipe(e, include_russia=False):
    # Reuse existing flags in the mechanics probe; no unlicensed new assets.
    d = e.db
    for i in range(len(d.o)):
        cls = d.cls(i)
        if cls == 'TUIWargame2CommonFlagResource':
            r = d.read(i)
            if include_russia:
                for field in ('MapCountryFlag_Long','MapCountryFlag_Normal'):
                    e.patch(i, **{field:add_map(r[field], COUNTRY, dict(r[field])['URSS'])})
            for field in ('MapCoalitionFlag_Long','MapCoalitionFlag_Normal'):
                e.patch(i, **{field:add_map(r[field], COALITION, dict(r[field])['NLGR'])})
        elif include_russia and 'TextFormat' in cls:
            r = d.read(i)
            commands = r.get('Commands')
            if commands and isinstance(commands, list) and 'URSS' in dict(commands):
                e.patch(i, Commands=add_map(commands, COUNTRY, dict(commands)['URSS']))


def build(include_russia=False):
    archive = Edat(NDF)
    e = Editor(archive.get(MEMBER))
    report = recipe(e, include_russia)
    packed, after = e.finish()
    ui = Editor(archive.get(UI))
    ui_recipe(ui, include_russia)
    ui_packed, _ = ui.finish()
    archive.write(STAGE/'NDF_Win.dat', {MEMBER:packed, UI:ui_packed})
    readback = Edat(STAGE/'NDF_Win.dat')
    assert all(readback.get(n) == archive.get(n) for n in archive.entries if n not in (MEMBER, UI))
    assert readback.get(MEMBER) == packed and readback.get(UI) == ui_packed
    # Check original units and all serializer ordinals are preserved.
    old_serializer = e.db.read(report['serializer'])
    new_serializer = after.read(report['serializer'])
    for field in ('CountriesNATO','CountriesPACT','Coalitions','OtanUnitIds','PactUnitIds'):
        assert new_serializer[field][:len(old_serializer[field])] == old_serializer[field]
    for unit in report['units']:
        assert after.o[unit['source']] == e.db.o[unit['source']]
        assert after.read(unit['unit'])['MotherCountry'] == COUNTRY
    loc = Edat(LOC)
    additions = {name_token(COALITION): '#SA #HOL SOUTH AFRICA - NETHERLANDS'.encode('utf-16le')}
    if include_russia:
        additions[name_token(COUNTRY)] = 'RUSSIA'.encode('utf-16le')
    replacements = {n:extend_dictionary(loc.get(n), additions, {}) for n in loc.entries
                    if n.endswith(r'\localisation\unites.dic')}
    assert replacements
    loc.write(STAGE/'ZZ_Win.dat', replacements)
    loc_after = Edat(STAGE/'ZZ_Win.dat')
    for name in replacements:
        data = dictionary(loc_after.get(name))
        assert all(data[t] == text for t,text in additions.items())
        assert all(data[t] == text for t,text in dictionary(loc.get(name)).items())
    assert all(loc.get(n) == loc_after.get(n) for n in loc.entries if n not in replacements)
    # Menu names use interface_outgame.dic, not the units dictionary. Supply
    # an override at its existing retail archive path rather than renaming it.
    ui_loc = Edat(UI_LOC_SOURCE)
    ui_changes = {n:extend_dictionary(ui_loc.get(n), additions, {}) for n in ui_loc.entries
                  if n.endswith(r'\localisation\interface_outgame.dic')}
    assert ui_changes and not UI_LOC.exists(), 'Restore previous country probe before rebuilding'
    ui_loc.write(STAGE/'UI_ZZ_Win.dat', ui_changes)
    ui_after = Edat(STAGE/'UI_ZZ_Win.dat')
    assert all(ui_after.get(n) == ui_loc.get(n) for n in ui_loc.entries if n not in ui_changes)
    for n in ui_changes:
        assert all(dictionary(ui_after.get(n))[t] == text for t,text in additions.items())
    report.update(status='offline-candidate-not-installed',
                  source={str(p):deck.digest(p) for p in (NDF,LOC,UI_LOC_SOURCE)},
                  candidates={p.name:deck.digest(p) for p in (STAGE/'NDF_Win.dat',STAGE/'ZZ_Win.dat',STAGE/'UI_ZZ_Win.dat')},
                  modified_original_objects=sorted(i for i in e.changes if i < len(e.db.o)),
                  added_objects=len(after.o)-len(e.db.o))
    (STAGE/'report.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(json.dumps(report, indent=2))


def deploy(action):
    import subprocess
    awacs=ROOT/'development/build/awacs/deployment.json'
    if awacs.exists() and json.loads(awacs.read_text(encoding='utf8'))['status']=='installed':
        raise RuntimeError('Restore awacs first, then change the country layer')
    special_state = ROOT/'development/build/special-category/deployment.json'
    if special_state.exists() and json.loads(special_state.read_text(encoding='utf8'))['status'] == 'installed':
        raise RuntimeError('Restore special_category first, then change the country layer')
    air_state = ROOT/'development/build/air-command/deployment.json'
    if air_state.exists() and json.loads(air_state.read_text(encoding='utf8'))['status'] == 'installed':
        raise RuntimeError('Restore air_command first, then change the country layer')
    if 'wargame3.exe' in subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV'], text=True).lower():
        raise RuntimeError('Exit game before deployment')
    if deck.digest(fpv.GAME/'WarGame3.exe') != fpv.EXE_HASH:
        raise RuntimeError('Unsupported executable')
    deck.STAGE, deck.STATE = STAGE, STATE
    if action == 'restore':
        state = json.loads(STATE.read_text(encoding='utf8'))
        if state['status'] != 'installed':
            raise RuntimeError('No installed country probe')
        for target, info in state['files'].items():
            if (deck.optional_digest(Path(target)) != info['installed'] or
                    deck.optional_digest(Path(info['backup']) if info['backup'] else None) != info['original']):
                raise RuntimeError(f'External change: {target}')
        deck.transaction({Path(p):Path(r['backup']) if r['backup'] else None for p,r in state['files'].items()}, 'restored')
        return
    if STATE.exists() and json.loads(STATE.read_text(encoding='utf8'))['status'] == 'installed':
        raise RuntimeError('Restore country probe before reinstalling')
    report = json.loads((STAGE/'report.json').read_text(encoding='utf8'))
    for path, expected in report['source'].items():
        if deck.digest(Path(path)) != expected:
            raise RuntimeError('Input changed; rebuild candidate')
    for name, expected in report['candidates'].items():
        if deck.digest(STAGE/name) != expected:
            raise RuntimeError('Candidate changed; rebuild candidate')
    # Maintain the two existing deployment layers so restoring this experiment
    # restores their exact ledgers too. All originals are checkpointed together.
    deck_state_path = ROOT/'development/build/deck-layout/deployment.json'
    ledgers = {p:json.loads(p.read_text(encoding='utf8')) for p in (fpv.STATE, deck_state_path)}
    for state in ledgers.values():
        if state['status'] != 'installed':
            raise RuntimeError('Expected active FPV and deck layers')
        for target, info in state['files'].items():
            if deck.digest(Path(target)) != info['installed']:
                raise RuntimeError(f'Stale deployment ledger: {target}')
    if UI_LOC.exists():
        raise RuntimeError('Country UI override already exists')
    mapping = {NDF:STAGE/'NDF_Win.dat', LOC:STAGE/'ZZ_Win.dat', UI_LOC:STAGE/'UI_ZZ_Win.dat'}
    tree = ET.parse(fpv.PROFILE)
    for target, source in mapping.items():
        node = tree.getroot().find(f"check[@path='{target.relative_to(fpv.GAME).as_posix()}']")
        if node is None and not target.exists():
            node = ET.SubElement(tree.getroot(), 'check', path=target.relative_to(fpv.GAME).as_posix())
        elif node is None or node.get('sha256').lower() != deck.digest(target):
            raise RuntimeError(f'Stale controller registration: {target}')
        node.set('sha256', deck.digest(source))
    tree.write(STAGE/'profile.xml', encoding='utf-8', xml_declaration=True)
    mapping[fpv.PROFILE] = STAGE/'profile.xml'
    for path in (fpv.STATE, deck_state_path):
        ledger = ledgers[path]
        for target, source in mapping.items():
            if str(target) in ledger['files']:
                ledger['files'][str(target)]['installed'] = deck.digest(source)
        source = STAGE/('fpv-state.json' if path == fpv.STATE else 'deck-state.json')
        source.write_text(json.dumps(ledger, indent=2), encoding='utf8')
        mapping[path] = source
    deck.transaction(mapping, 'installed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['build','install','restore'])
    parser.add_argument('--with-russia', action='store_true',
                        help='Build the known-incomplete RUS native-index experiment')
    args = parser.parse_args()
    STAGE.mkdir(parents=True, exist_ok=True)
    if args.with_russia and args.action != 'build':
        parser.error('--with-russia applies only to build')
    build(args.with_russia) if args.action == 'build' else deploy(args.action)


if __name__ == '__main__':
    main()
