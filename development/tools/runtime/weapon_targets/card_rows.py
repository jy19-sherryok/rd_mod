"""Chinese armory chains. Only the four LOG families may contain retail units."""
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


def apply(editor, report):
    # Run after the airdrop and landing copies: none may inherit a purchase
    # parent from the ordinary vehicle, support or logistics tab.
    groups = plan(editor.db, report)
    report["china"]["ground_rows"] = groups
    for row in groups.values():
        assert "UpgradeRequire" not in editor.db.read(row[0])
        for parent, child in zip(row, row[1:]):
            if editor.db.read(child).get("UpgradeRequire") != editor.ref(parent):
                editor.patch(child, UpgradeRequire=editor.ref(parent))


def purchase_rows(db, report):
    # The armory also enumerates upgrade siblings of a listed vehicle. An
    # armed variant may have no Transporter at all. Restrict the preview to
    # the same exact choices used by the serializer, before the barge check.
    rows = {}
    for card in report['china']['cards'] + report['airdrop']['cards'] + report.get('strait',{}).get('cards',[]):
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
    rows = ['{{' + ','.join(map(str, key)) + '}}' for key in ids]
    return (f'constexpr std::array<Guid,{len(rows)}> exactVehicles'
            + '{{\n' + ',\n'.join(rows) + '\n}};\n')


def verify(old, db, report):
    info = report["china"]
    groups = plan(db, report)
    assert groups == info["ground_rows"]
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
    changed = set()
    for uid in RETAIL:
        unit = dict(old.read(uid))
        if uid in parents:
            unit["UpgradeRequire"] = parents[uid]
        assert unit == db.read(uid)
        if unit != old.read(uid):
            changed.add(uid)
    playable = {r["ref"] for r in db.read(report["c625"]["catalog"])["PlayableUnits"]}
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
