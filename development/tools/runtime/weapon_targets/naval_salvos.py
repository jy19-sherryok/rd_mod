"""Postprocess the verified integrated unit table, including active EW tiers.

Run once against a pre-revision install. Does not change the retail archives.
"""
import math
from collections import Counter, defaultdict
from fractions import Fraction
import struct

from airborne_ew.build_data import token
from awacs.build_data import body
from weapon_targets import ammo_tags, ew_balance as ew
from weapon_targets.strait import Private

# Game metres. The high channel is fixed-wing, TBA is rotary-wing.
# These are scenario loadout choices, not claims about real inventories.
CHINA = {
    139313: ("HHQ-9B", 6300, 4550),
    139332: ("HHQ-9B", 6300, 4550),
    139351: ("HHQ-9B", 6300, 4550),
    139370: ("HHQ-9", 5250, 3675),
    139389: ("HHQ-16B", 5075, 3850),
    139408: ("HHQ-16", 4550, 3500),
}
SAM = {
    172348: ("SM-6 Block I", 6300, 4550),
    172358: ("SM-2MR Block IIIB", 5600, 4025),
    172371: ("SM-2MR Block IIIB", 5600, 4025),
    172403: ("SM-2MR Block IIIB", 5600, 4025),
    159646: ("SM-2MR Block IIIA", 5425, 3850),
    159701: ("SM-1MR Block VI", 4025, 3500),
    172368: ("RIM-162 ESSM Block 2", 4900, 4200),
    172386: ("RIM-116 RAM Block 2", 3500, 3150),
    172378: ("RIM-116 RAM Block 2", 3500, 3150),
    159752: ("Sea Chaparral", 2800, 3150),
    **{i: ("TC-2N", 4550, 3850) for i in (159804, 159859, 159955)},
}
AIR = {
    "AGM-84D Harpoon": (91415, 7000),
    "YJ-83K": (92734, 7175),
    "AGM-65G Maverick": (91347, 3325),
    "CM-502KG": (92723, 3850),
    "AGM-114K Hellfire II": (91347, 3500),
}
HQ7 = 89778
HA, LOW = ew.AIR
PROJECTILE = "PorteeMaximaleProjectile"
SEA = "PorteeMaximaleBateaux"
AIM, RELOAD = "TempsDeVisee", "TempsEntreDeuxSalves"
BURST, DISPLAY = "NbTirParSalves", "AffichageMunitionParSalve"


def game(m):
    return m * 520. / 7


def installed_racks(d):
    for uid in range(len(d.o)):
        if d.cls(uid) != "TUniteAuSolDescriptor":
            continue
        u = d.read(uid)
        mods = dict(u.get("Modules", []))
        if "WeaponManager" not in mods:
            continue
        kind = "other"
        if u.get("UnitMovingType") == 9 and "Option" not in u.get("ClassNameForDebug", ""):
            kind = "ship"
        if "AttacheAeroport" in mods:
            kind = "plane"
        wm = body(d, mods["WeaponManager"])
        for tr in d.read(wm).get("TurretDescriptorList", []):
            for ref in d.read(tr["ref"])["MountedWeaponDescriptorList"]:
                mount = d.read(ref["ref"])
                yield (uid, kind, wm, tr["ref"], ref["ref"], mount["Ammunition"]["ref"],
                       mount.get("SalvoStockIndex", 0))


def variants(d, registry):
    result = defaultdict(list)
    for j in range(len(d.o)):
        if d.cls(j) != "TAmmunition":
            continue
        key = bytes.fromhex(d.read(j).get("DescriptorId", ""))
        if key.startswith(ew.PREFIX):
            index, level = struct.unpack("<II", key[8:])
            aid, role = registry["ammo"][index]
            ratio = ew.factor(role, Fraction(registry["tiers"][level]))
            result[aid].append((level, j, role, ratio))
    return result


def revise(raw, feature, names):
    assert not feature.get("naval_salvos"), "Already applied"
    e = Private(raw)
    d = e.db
    tags = feature["ammo_tags"]
    tags_by_id = {a["id"]: a for a in tags["ammo"]}
    registry = feature["ew_balance"]
    copies = variants(d, registry)
    permissions = {a["ammo"]: a for a in feature["interceptors"]}
    units = {u["unit"] for k in ("china", "strait") for u in feature[k]["cards"]}
    racks = list(installed_racks(d))
    stocks, updates, labels, hhq, new_mounts = {}, {}, {}, {}, {}
    ships, planes, aa, touched = set(), set(), set(), set()
    report = []

    def adjust_stock(manager, index, amount):
        current = stocks.setdefault(manager, list(d.read(manager)["Salves"]))
        assert amount > 0
        assert current[index] in (amount, d.read(manager)["Salves"][index])
        current[index] = amount

    def anti_air(aid, src, profile):
        label, high, low = profile
        loc = token("naval-salvos/" + label)
        labels[loc] = label
        fields = {"Name": loc.hex(), HA: game(high), LOW: game(low)}
        if src in permissions:
            row = permissions[src]
            if aid != src:
                row = dict(row, ammo=aid, group="NAVAL_AA", role="NAVAL_AA")
                feature["interceptors"].append(row)
            distance = max(fields[HA], fields[LOW])
            fields[PROJECTILE] = distance * (1.5 if row["rule"] == "radar" else 1.)
            row.update(base_range=distance, range=fields[PROJECTILE], changed=True)
        else:
            assert not d.read(src).get(PROJECTILE)
        return fields

    # Reference explicitly named retail rounds. Keep guidance, damage and flight entities.
    assert d.read(91415)[SEA] == d.read(92734)[SEA] == game(5600)
    assert d.read(91347)["PorteeMaximale"] == game(3325)
    for uid, platform, wm, turret, mount, aid, idx in racks:
        role = tags_by_id.get(aid, {}).get("kind")
        if role not in ("ANTISHIP", "ATGM", "RADAR_AA", "IR_AA"):
            continue
        a = d.read(aid)
        label = names[a["Name"]]
        if platform == "ship" and role == "ANTISHIP":
            # Deck visitors are helicopter purchase proxies, sharing a live helicopter rack.
            if uid in (162574, 162927):
                continue
            assert a[AIM] == 4 and a[RELOAD] in (10, 20, 30)
            adjust_stock(wm, idx, d.read(wm)["Salves"][idx] * 2)
            updates[aid] = {AIM: a[AIM]/2, RELOAD: a[RELOAD]/2}
            ships.add(uid)
        elif platform == "plane" and uid in units and role in ("ATGM", "ANTISHIP"):
            if label == "Switchblade 600":
                continue
            donor, metres = AIR[label]
            ref = d.read(donor)
            total = d.read(wm)["Salves"][idx] * a[BURST]
            assert total in (2, 4)
            assert a[BURST] == a[DISPLAY] or label == "AGM-114K Hellfire II"
            adjust_stock(wm, idx, 1)
            fields = {k: ref.get(k, 0.) for k in (AIM, RELOAD, "TempsEntreDeuxTirs", "TempsEntreDeuxFx")}
            fields.update({BURST: total, DISPLAY: total, SEA: game(metres)})
            if role == "ATGM":
                fields["PorteeMaximale"] = game(metres)
            assert updates.setdefault(aid, fields) == fields
            planes.add(uid)
        elif platform == "ship" and uid in CHINA and aid == HQ7:
            profile = CHINA[uid]
            if profile not in hhq:
                key = "naval-sam/" + profile[0]
                new = hhq[profile] = e.clone(aid, key)
                # Use reserved, ordered GUIDs after the last existing EW row,
                # so pre-existing electronic warfare indices never move.
                guid = "ff53414d0000000000000000" + f"{len(hhq):08x}"
                assert guid not in e.identities and guid > d.read(registry["ammo"][-len(hhq)][0])["DescriptorId"]
                e.patch(new, DescriptorId=guid)
                updates[new] = anti_air(new, aid, profile)
                tags["ammo"].append(dict(tags_by_id[aid], id=new, guid=guid))
                new_mounts[profile] = e.patch(e.clone(mount, key+"/mount"), Ammunition=e.ref(new))
                registry["ammo"].append([new, "defence"])
            assert d.read(turret)["MountedWeaponDescriptorList"] == [e.ref(mount)]
            e.patch(turret, MountedWeaponDescriptorList=[e.ref(new_mounts[profile])])
            aa.add(uid)
        elif platform == "ship" and aid in SAM:
            updates[aid] = anti_air(aid, aid, SAM[aid])
            aa.add(uid)
        else:
            continue
        touched.add((uid, mount))
        report.append([uid, platform, wm, idx, aid, label, role])
    assert len(ships) == 38 and len(planes) == 44 and len(hhq) == 4
    assert SAM.keys() <= updates.keys()
    for uid, _, wm, _, mount, aid, idx in racks:
        if (uid, mount) not in touched:
            assert aid not in updates and stocks.get(wm, d.read(wm)["Salves"])[idx] == d.read(wm)["Salves"][idx]
    for wm, values in stocks.items():
        e.patch(wm, Salves=values)
    nvariants = 0
    for aid, values in updates.items():
        e.patch(aid, **values)
        source = HQ7 if aid in hhq.values() else aid
        for level, vid, role, ratio in copies[source]:
            fields = dict(values)
            for field in ew.CHANNELS[role]:
                if field in fields:
                    fields[field] *= ratio
            # Interception uses the same absolute maximum as the native permission table.
            if aid != source:
                slot = registry["ammo"].index([aid, "defence"])
                vid = e.clone(vid, f"naval-sam/ew/{slot}/{level}")
                fields["DescriptorId"] = ew.key(slot, level)
            e.patch(vid, **fields)
            nvariants += 1
    packed, out = e.finish()
    tags["counts"] = dict(Counter(t for row in tags["ammo"] for t in row["tags"]))
    feature["naval_salvos"] = dict(ships=sorted(ships), planes=sorted(planes), sam_ships=sorted(aa),
                                   ew_copies=nvariants, rounds=report)
    verify(d, out, feature)
    return packed, out, labels

def verify(old, out, feature):
    data = feature["naval_salvos"]
    for uid, kind, wm, idx, aid, name, role in data["rounds"]:
        x, y = old.read(aid), out.read(aid)
        before = old.read(wm)["Salves"][idx] * x[BURST]
        after = out.read(wm)["Salves"][idx] * y[BURST]
        assert before * (2 if kind == "ship" and role == "ANTISHIP" else 1) == after
        if role == "ANTISHIP" and kind == "ship":
            assert x[AIM] == 2*y[AIM] and x[RELOAD] == 2*y[RELOAD]
        if kind == "plane":
            assert after == y[DISPLAY] == y[BURST] and y["NbrProjectilesSimultanes"] == 1
            assert y[SEA] == game(AIR[name][1])
            if role == "ANTISHIP":
                assert 700 <= y[SEA]*7/520 - 6300 <= 875
    assert old.read(HQ7) == out.read(HQ7)
    permissions = {r["ammo"]: r for r in feature["interceptors"]}
    clones = variants(out, feature["ew_balance"])
    for u, _, _, _, _, a, _ in installed_racks(out):
        if a not in SAM and not (u in CHINA and out.cls(a)=="TAmmunition" and
                                 out.read(a).get("DescriptorId","").startswith("ff53414d")):
            continue
        v = out.read(a)
        _, ha, lo = CHINA[u] if u in CHINA else SAM[a]
        assert (v[HA],v[LOW]) == (game(ha),game(lo))
        if a in permissions:
            assert permissions[a]["range"] == v[PROJECTILE]
        for _, j, role, factor in clones[a]:
            assert out.read(j).get(PROJECTILE) == v.get(PROJECTILE)
            assert math.isclose(out.read(j)[HA], v[HA]*factor, rel_tol=1e-6)
    assert {u for u, _, _, _, _, a, _ in installed_racks(out) if a == HQ7} == {20289}
