"""Armory chains. Only the four LOG families may contain retail units."""
from awacs.build_data import body

# Visit the old chain heads first for stable same-price ties.
LOG = {"command_vehicle": (18898, 18841, 20161, 18916), "command_heli": (20454,),
       "supply_vehicle": (19832,), "supply_heli": (20478,)}
RETAIL = {i for row in LOG.values() for i in row}


def weapons(db, uid):
    modules = dict(db.read(uid)["Modules"])
    manager = db.read(body(db, modules["WeaponManager"]))
    for turret in manager["TurretDescriptorList"]:
        for mount in db.read(turret["ref"])["MountedWeaponDescriptorList"]:
            ammo = db.read(db.read(mount["ref"])["Ammunition"]["ref"])
            if ammo.get("AffichageMenu", True):
                yield ammo


def family(db, c):
    """Return row and sort tier. Only SAMs have a guidance tier before price."""
    uid, role = c["unit"], c["role"]
    unit = db.read(uid)
    tab = unit["Factory"]
    if tab == 3 and "GroupeCombat" not in dict(unit["Modules"]):
        if db.cls(uid) == "TUniteDescriptor":  # FOB
            return
        kind = {"COMMAND": "command", "SUPPLY": "supply"}[role]
        return kind + ("_heli" if unit.get("UnitMovingType") == 6 else "_vehicle"), 0
    if tab == 9:
        if c["name"] in ("ZTZ-96","ZTZ-96A","ZTZ-96B","ZTZ-99","ZTZ-99A","ZTZ-99B"):
            return "ztz96_99", 0
        if c["name"] in ("ZTQ-15","ZTL-11"):
            return "ztq15_ztl11", 0
    if tab == 13:
        if role in ("SHORAD", "SAM_MR", "SAM_LR", "SPAAG"):
            # A mixed gun/missile platform follows its gun, never its auxiliary SAM.
            aa = [a for a in weapons(db, uid) if a.get("PorteeMaximaleHA", 0) > 0]
            guns = [a for a in aa if not a.get("MissileDescriptor")]
            if guns:
                return ("radar_gun" if guns[0].get("Guidance") == 1 else "ir_gun"), 0
            assert aa and all(a.get("MissileDescriptor") for a in aa), c["name"]
            helo = any(a.get("PorteeMaximaleTBA", 0) > 0 for a in aa)
            return ("sam_helo" if helo else "sam_plane"), int(aa[0].get("Guidance") == 1)
        if role == "MORTAR" or c["name"].startswith("PLL-"):
            return "mortar", 0
        return {"MLRS": "mlrs", "SPG": "howitzer", "HEAVY_MISSILE_TEL": "heavy_missile"}[role], 0
    if tab == 8:
        if role in ("IFV", "APC"):
            return role, 0
        missile = any(a.get("MissileDescriptor") for a in weapons(db, uid))
        return ("vehicle_missile" if missile else "vehicle_gun"), 0
    if tab == 14 and role == "EW_GROUND":
        return "ew_ground", 0


def sort_key(tier, price):
    return tier, price


def plan(db, report):
    groups = {key: [(0, i) for i in row] for key, row in LOG.items()}
    for c in report["china"]["cards"]:
        entry = family(db, c)
        if entry:
            key, tier = entry
            groups.setdefault(key, []).append((tier, c["unit"]))
    def order(pair):
        tier, uid = pair
        return sort_key(tier, db.read(uid)["ProductionPrice"][0])
    return {key: [uid for _, uid in sorted(pairs, key=order)] for key, pairs in groups.items()}


# Only logistics crosses the retail/project boundary. Exclude hidden
# campaign proxies (notably Trabant01) and separate FOBs and command squads.
ALLIED_LOG = {
    'US': dict(command_vehicle=(19504, 19365, 19307, 19441, 19247, 18909, 19394),
               supply_vehicle=(19410, 19075), command_heli=(20521,), supply_heli=(20360, 20361)),
    # Keep Taiwan's logistics chains independent of both retail countries.
    'NOR': {}}
ALLIED_RETAIL = {i for nation in ALLIED_LOG.values() for row in nation.values() for i in row}
HULLS = {code: group for group, codes in {
    'Apache':'US033 US034 TW056', 'Blackhawk':'US037 US100 US165 US166 TW059',
    'Chinook':'US041 US101 TW060', 'LittleBird':'US036 US163',
    'Seahawk':'US175 US176 TW070', 'Osprey':'US103 US159', 'Stallion':'US042 US158',
    'F35':'US047 US048', 'F15':'US045 US051', 'F16':'TW061 TW062',
    'C130':'US161 US162', 'Burke':'US064 US065', 'Abrams':'US001 US002 US071'
}.items() for code in codes.split()}


def allied_plan(db, cards):
    result = {}
    for nation, retail in ALLIED_LOG.items():
        groups = {}
        def insert(tab, key, tier, uid):
            groups.setdefault(f'{nation}/{tab}/{key}', []).append((tier, uid))
        for c in cards:
            if c['nation'] != nation:
                continue
            tab, role, code, uid = c['branch'], c['role'], c['code'], c['unit']
            key, tier = HULLS.get(code, code), 0
            if c['rides']:
                # A squad already occupies one whole row of transport choices.
                key = c['source']
            elif tab == 'LOG':
                entry = family(db, c)
                if entry:
                    key, tier = entry
            elif tab == 'AA':
                key, tier = family(db, c)
            elif tab == 'SUP':
                key = {'MORTAR':'mortar','MLRS':'mlrs','SPG':'howitzer',
                       'HEAVY_MISSILE_TEL':'heavy_missile','AWACS':'awacs',
                       'EW_AIR':'ew_air','ISR_AIR':'isr_air','TANKER':'tanker'}[role]
                if code in ('US094','TW047','TW048'):
                    key = 'coastal_missile'
            elif tab == 'VHC':
                if role in ('EW_GROUND', 'LOITERING'):
                    key = role
                else:
                    key, tier = family(db, c)
            insert(tab, key, tier, uid)
        for key, grouping in retail.items():
            for uid in grouping:
                insert('LOG', key, 0, uid)
        for name, pairs in groups.items():
            pairs.sort(key=lambda p: sort_key(p[0], db.read(p[1])['ProductionPrice'][0]))
            result[name] = [i for tier, i in pairs]
    return result


def verify_allied(old, db, report):
    info = report['strait']
    groups = allied_plan(db, info['cards'])
    assert groups == info['rows']
    records = {c['unit'] for c in info['cards']} | ALLIED_RETAIL
    assert {u for row in groups.values() for u in row} == records
    assert sum(map(len, groups.values())) == len(records)
    changed = set()
    for name, row in groups.items():
        nation, tab, _ = name.split('/')
        assert len({db.read(i)['Factory'] for i in row}) == 1
        for j, uid in enumerate(row):
            unit = db.read(uid)
            parent = {'ref': row[j-1]} if j else None
            assert unit.get('UpgradeRequire') == parent and unit['MotherCountry'] == nation, (name, uid)
            if uid in ALLIED_RETAIL:
                assert tab == 'LOG' and all(unit['ShowInMenu'])
                before = old.read(uid)
                expected = dict(before)
                if parent:
                    expected['UpgradeRequire'] = parent
                assert unit == expected, uid
                if before != unit:
                    changed.add(uid)
    for item in db.read(report['c625']['catalog'])['PlayableUnits']:
        uid = item['ref']
        if uid not in records:
            assert db.read(uid).get('UpgradeRequire',{}).get('ref') not in records, uid
    print('PASS: US/NOR country, tab, row, price and logistics isolation',len(groups))
    return changed


def apply(editor, report):
    # Run after the airdrop and landing copies: none may inherit a purchase
    # parent from the ordinary vehicle, support or logistics tab.
    groups = plan(editor.db, report)
    report["china"]["ground_rows"] = groups
    more = report["strait"]["rows"] = allied_plan(editor.db, report["strait"]["cards"])
    for row in [*groups.values(), *more.values()]:
        assert "UpgradeRequire" not in editor.db.read(row[0])
        for parent, child in zip(row, row[1:]):
            if editor.db.read(child).get("UpgradeRequire") != editor.ref(parent):
                editor.patch(child, UpgradeRequire=editor.ref(parent))


def purchase_rows(db, report):
    # The armory also enumerates upgrade siblings of a listed vehicle. An
    # armed variant may have no Transporter at all. Restrict the preview to
    # the same exact choices used by the serializer, before the barge check.
    rows = {}
    for card in report['china']['cards'] + report['airdrop']['cards'] + report.get('strait',{}).get('cards',[]) + report.get('lift',{}).get('cards',[]):
        uid = card['unit']
        modules = dict(db.read(uid)['Modules'])
        if 'GroupeCombat' not in modules:
            continue
        rider = db.read(body(db, modules['Transportable']))
        choices = [v['ref'] for v in rider['TransportListAvailableForSpawn']]
        assert choices and len(set(choices)) == len(choices)
        for vehicle in choices:
            transport = dict(db.read(vehicle)['Modules'])['Transporter']
            assert set(db.read(body(db, transport))['Categories']).intersection(rider['Categories'])
        rows[uid] = choices
    return rows


def purchase_header(db, report):
    # Only suppress upgrade expansion for new, explicitly listed transports.
    # No change to retail vehicles or the top-level vehicle/helo card groups.
    choices = purchase_rows(db, report)
    vehicles = sorted({v for row in choices.values() for v in row})
    own = {c['unit'] for c in report['china']['cards'] + report['airdrop']['cards'] + report.get('strait',{}).get('cards',[])}
    ids = [bytes.fromhex(db.read(i)['DescriptorId']) for i in vehicles if i in own]
    assert len(ids) == len(set(ids))
    navy_units = [c['unit'] for c in report.get('strait', {}).get('cards', []) if c['branch'] == 'NAV']
    # ROC LCU is added by campaign_cards after the strait roster. Without
    # its own GUID the NAV renderers bypass its flag and show the NATO badge.
    lcu = report.get('landing', {}).get('support', {}).get('ROC-LCU')
    if lcu is not None:
        craft = db.read(lcu)
        assert craft['Factory'] == 12 and craft['AliasName'] == 'ROC LCU'
        navy_units.append(lcu)
    naval = sorted(bytes.fromhex(db.read(i)['DescriptorId']) for i in navy_units)
    assert len(set(naval)) == len(naval)

    def table(name, keys):
        rows = ['{{' + ','.join(map(str, key)) + '}}' for key in keys]
        return (f'constexpr std::array<Guid,{len(rows)}> {name}'
                + '{{\n' + ',\n'.join(rows) + '\n}};\n')

    return table('exactVehicles', ids) + table('nationalNavy', naval)


def verify_upgrade_sides(db, playable):
    # Check the full catalog, including rows outside the generated families.
    # Missing Nationalite defaults to NATO even when MotherCountry is CHI.
    for uid in playable:
        card = db.read(uid)
        if card.get("UpgradeRequire"):
            parent = card["UpgradeRequire"]["ref"]
            side = card.get("Nationalite", 0)
            parent_side = db.read(parent).get("Nationalite", 0)
            assert side == parent_side, ("cross-side UpgradeRequire", uid, side, parent, parent_side)


def verify(old, db, report):
    info = report["china"]
    groups = plan(db, report)
    assert groups == info["ground_rows"]
    assert groups["ztz96_99"] == [139911,139871,135995,139892,135946,135972]
    assert groups["ztq15_ztl11"] == [136018,135921]
    assert all("UpgradeRequire" not in db.read(i) for i in (135087,136041))
    ids = {c["id"]: c["unit"] for c in info["cards"]}
    rows = list(groups.values()) + [[ids[key] for key in row] for row in info["loadout_rows"]]
    members = {uid for row in rows for uid in row}
    assert len(members) == sum(map(len, rows))
    parents = {b: {"ref": a} for row in rows for a, b in zip(row, row[1:])}
    for row in rows:
        assert len({db.read(i)["Factory"] for i in row}) == 1
        assert all(db.read(i)["MotherCountry"] == "CHI" for i in row)
        if set(row) & RETAIL:
            assert db.read(row[0])["Factory"] == 3
    changed = verify_allied(old, db, report)
    for uid in RETAIL:
        unit = dict(old.read(uid))
        if uid in parents:
            unit["UpgradeRequire"] = parents[uid]
        assert unit == db.read(uid)
        if unit != old.read(uid):
            changed.add(uid)
    playable = {r["ref"] for r in db.read(report["c625"]["catalog"])["PlayableUnits"]}
    verify_upgrade_sides(db, playable)
    assert members <= playable
    for uid in playable:
        upgrade = db.read(uid).get("UpgradeRequire")
        if uid in ids.values() or uid in members or (upgrade and upgrade["ref"] in members):
            assert upgrade == parents.get(uid), uid
    for c in info["cards"]:
        unit = db.read(c["unit"])
        if "UNMAN" in c["tags"] and ("AttacheAeroport" in dict(unit["Modules"]) or c["role"] == "UGV"):
            assert unit["Factory"] == 14
    print("PASS: mixed logistics only, sorted production chains", {k: len(v) for k, v in groups.items()})
    return changed
