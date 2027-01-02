"""Private single-barrel batteries, Type 056A point defence and Phalanx mounts."""
from collections import Counter
import math
import struct

from airborne_ew.build_data import token
from awacs.build_data import body
from weapon_targets import ciws, fleet, gun_balance, naval_salvos as naval, phalanx, ship_armament_icons as icons
from weapon_targets.aps import APSEditor
from weapon_targets.balance_overlay import dictionary, extend_dictionary
from weapon_targets.c625 import appearance


CORVETTE = 139426
RAM = 172378
NAME = "HHQ-10"
LABEL = token("naval-salvos/" + NAME)
# Private round -> display name, retail calibre reference, expected hulls.
GUNS = {
    216483: ("H/PJ-38 130mm", 89751, {139313, 139332, 139351}),
    216486: ("H/PJ-87 100mm", 89652, {139370}),
    216489: ("H/PJ-100 100mm", 89652, {139389}),
    216492: ("H/PJ-26 76mm", 89683, {139408}),
    216495: ("H/PJ-26 76mm", 89683, {CORVETTE}),
}
CIWS = (172332, 172335, 172337, 172339)
EFFECT = ["weapon_effet_tag8", "tir", "1"]
WM, ART = 172341, 146310


def labels(raw):
    addition = {LABEL: NAME.encode("utf-16le")}
    updated = extend_dictionary(raw, addition, {})
    assert dictionary(updated) == dictionary(raw) | addition
    return updated


def _guns(db, report):
    owners = {key: set() for key in GUNS}
    for uid, _, _, turret, _, aid, slot in naval.installed_racks(db):
        if aid in GUNS:
            assert slot == 0 and db.read(turret)["NbFX"] == 1
            assert db.read(aid)["DescriptorId"] == gun_balance.BATTERIES[uid][0]
            owners[aid].add(uid)
    variants = naval.variants(db, report["ew_balance"])
    for aid, (name, calibre, ships) in GUNS.items():
        assert owners[aid] == ships
        copies = variants.get(aid, [])
        assert len(copies) == (len(report["ew_balance"]["tiers"]) - 1 if aid == 216495 else 0)
        for i in [aid] + [v[1] for v in copies]:
            assert db.read(i)["Name"] == db.read(aid)["Name"]
            yield i, name, db.read(calibre)["Caliber"]


def _add_rack(e, report, textures):
    db, ref = e.db, e.ref
    mods = dict(db.read(CORVETTE)["Modules"])
    assert body(db, mods["WeaponManager"]) == WM and appearance(db, mods["ApparenceModel"]) == ART
    # Only alter the corvette's own records. Other hulls share the smoke
    # carriers, sound and missile resources, never write into those objects.
    for obj in (WM, ART, *CIWS):
        key = struct.pack("<III", 9, 0xBBBBBBBB, obj) + db.o[obj][:4]
        assert sum(key in raw for raw in db.o) == 1, obj
    w = db.read(WM)
    groups = w["TurretDescriptorList"]
    slots = list(w["Salves"])
    assert groups[-1] == ref(215969) and len(groups) == 8
    assert slots[:8] == [30, 4, 28, 4, 28, 28, 28, -1] and slots[28] == 8
    assert db.read(215972) == dict(db.read(215969), Tag="tourelle9", TagIndex=9)
    slots[7] = 8
    for i in CIWS:
        m = db.read(i)
        assert m["SalvoStockIndex_ForInterface"] == 2 and m["Ammunition"] == ref(172333)
        # Match the 054A: the four automatic gun channels keep their own
        # ammunition. Only the missile uses the third visible weapon card.
        e.patch(i, SalvoStockIndex_ForInterface=-1)

    # Model the short-range IR missile on the fleet's existing RAM profile.
    # It has no active-radar EW copies. Give the new round its own identity.
    aid = e.clone(RAM, "fleet/056a/hhq10")
    guid = e.changes[aid]["DescriptorId"]
    e.patch(aid, Name=LABEL.hex(), InterfaceWeaponTexture=ref(textures[NAME]))
    index = report["ammo_tags"]
    parent, = [x for x in index["ammo"] if x["id"] == RAM]
    assert parent["kind"] == "IR_AA" and not any(a == RAM for a, _ in report["ew_balance"]["ammo"])
    index["ammo"].append(dict(parent, id=aid, guid=guid))
    index["counts"] = dict(Counter(t for row in index["ammo"] for t in row["tags"]))
    permission, = [x for x in report["interceptors"] if x["ammo"] == RAM]
    report["interceptors"].append(dict(permission, ammo=aid))
    report["fleet"]["spec"]["loadouts"][str(CORVETTE)]["external"]["7"] = 8
    report["naval_salvos"]["sam_ships"] = sorted(report["naval_salvos"]["sam_ships"] + [CORVETTE])
    report["naval_salvos"]["rounds"].append([CORVETTE, "ship", WM, 7, aid, NAME, "IR_AA"])

    # Use the 054A discrete SAM launch event, not the RAM donor's inherited
    # continuous gun effect. The eighth rig exists in all three 056A LODs.
    mount = e.patch(e.clone(215982, "fleet/056a/mount"), Ammunition=ref(aid), SalvoStockIndex=7,
                    SalvoStockIndex_ForInterface=2, EffectTag=EFFECT[0])
    turret = e.patch(e.clone(172317, "fleet/056a/turret"), TagIndex=8, Tag="tourelle8",
                     AngleRotationBasePitch=db.read(172380)["AngleRotationBasePitch"],
                     MountedWeaponDescriptorList=[ref(mount)])
    e.patch(WM, Salves=slots, TurretDescriptorList=groups[:-1] + [ref(turret), ref(215972)])
    art = db.read(ART)
    assert not any(key[0] == EFFECT[0] for key, _ in art["Actions"])
    assert not any(db.read(o["ref"]).get("OperatorId") == "tourelle8" for o in art["Operators"])
    op = e.patch(e.clone(74401, "fleet/056a/operator"), MinZAngle=-math.pi, MaxZAngle=math.pi,
                 MaxYAngle=math.pi/2)
    assert db.cls(59045) == "TSoundHappening" and [["weapon_effet_tag4", "tir", "1"], ref(59045)] in db.read(146294)["Actions"]
    e.patch(ART, Actions=art["Actions"] + [[EFFECT, ref(59045)]], Operators=art["Operators"] + [ref(op)])
    return dict(ammo=aid, mount=mount, turret=turret, operator=op, textures=textures)


def verify(db, report):
    plan = report["ship_armament"]
    phalanx.verify(db, report)
    assert ciws.audit(db, report) == plan["ciws"]
    icons.verify(db, plan["textures"])
    for i, name, calibre in _guns(db, report):
        a = db.read(i)
        assert a["NbrProjectilesSimultanes"] == 1 and a["Caliber"] == calibre
        assert a["InterfaceWeaponTexture"] == {"ref": plan["textures"][name]}
    w = db.read(WM)
    assert [db.read(t["ref"])["TagIndex"] for t in w["TurretDescriptorList"]] == list(range(1, 10))
    assert w["Salves"][:8] == [30, 4, 28, 4, 28, 28, 28, 8] and w["Salves"][28] == 8
    mounts = list(fleet.mounts(db, CORVETTE))
    assert sorted(m.get("SalvoStockIndex", 0) for _, m, _ in mounts) == [*range(8), 28]
    assert [a for _, m, a in mounts if m.get("SalvoStockIndex_ForInterface", 0) == 2] == [plan["ammo"]]
    assert {m["SalvoStockIndex"] for _, m, a in mounts if a == 172333} == {2, 4, 5, 6}
    assert mounts[-1][1]["SalvoStockIndex"] == 28 and mounts[-1][2] == report["fleet"]["ammo"]
    tid, m, aid = mounts[-2]
    assert tid == plan["turret"] and aid == plan["ammo"] and m == db.read(plan["mount"])
    assert m["TirEnMouvement"] and not m.get("TirContinu") and m["EffectTag"] == EFFECT[0]
    assert m["SalvoStockIndex"] == 7 and m["SalvoStockIndex_ForInterface"] == 2
    assert math.isclose(db.read(tid)["AngleRotationMax"], math.tau, abs_tol=1e-6)
    assert math.isclose(db.read(tid)["AngleRotationMaxPitch"], math.pi/2, abs_tol=1e-6)
    op = db.read(plan["operator"])
    assert (op["ZAxisNode"], op["YAxisNode"]) == ("Tourelle_08", "Axe_Canon_08")
    assert {"ref": plan["operator"]} in db.read(ART)["Operators"]
    assert [EFFECT, {"ref": 59045}] in db.read(ART)["Actions"]
    a = db.read(aid)
    assert a == dict(db.read(RAM), Name=LABEL.hex(), DescriptorId=a["DescriptorId"],
                     InterfaceWeaponTexture={"ref": plan["textures"][NAME]})
    assert a["AffichageMenu"] and a["TirReflexe"] and a["IsFireAndForget"]
    assert a["NbTirParSalves"] == a["AffichageMunitionParSalve"] == 1
    assert (a[naval.HA], a[naval.LOW], a[naval.PROJECTILE]) == tuple(map(naval.game, (3500, 3150, 3500)))
    role, = [p for p in report["interceptors"] if p["ammo"] == aid]
    assert role["role"] == role["group"] == "SHIP_DEF" and role["rule"] == "standard"
    assert role["range"] == a[naval.PROJECTILE]
    assert set(report["interception"]["native_pairs"][role["role"]]) == {"ANTISHIP", "ATGM", "CRUISE", "SEAD"}
    tag, = [t for t in report["ammo_tags"]["ammo"] if t["id"] == aid]
    assert tag["guid"] == a["DescriptorId"] and tag["kind"] == "IR_AA"
    assert tag["entity"] == a["MissileDescriptor"]["ref"] and "ECM_EXEMPT_IR" in tag["tags"]
    for uid, ammo in ((139408, 215981), (139389, 215979)):
        rack, = [m for _, m, x in fleet.mounts(db, uid) if x == ammo]
        assert rack["SalvoStockIndex_ForInterface"] == 2
        assert fleet.wm(db, uid)["Salves"][rack["SalvoStockIndex"]] * db.read(ammo)[naval.BURST] == 32


def build(packed, report):
    if not __debug__ or "ship_armament" in report:
        raise ValueError("Use the original RD0566 armament with assertions enabled")
    e = APSEditor(packed)
    textures = icons.apply(e)
    for i, name, calibre in _guns(e.db, report):
        a = e.db.read(i)
        assert a["NbrProjectilesSimultanes"] == (2 if i in GUNS and i != 216495 else 1)
        e.patch(i, NbrProjectilesSimultanes=1, Caliber=calibre, InterfaceWeaponTexture=e.ref(textures[name]))
    report["ship_armament"] = _add_rack(e, report, textures)
    phalanx.apply(e)
    ciws.apply(e)
    result, db = e.finish()
    report["ship_armament"]["ciws"] = ciws.audit(db, report)
    verify(db, report)
    print("PASS seven single-barrel batteries, 056A HHQ-10, CIWS and smoke, 054A/B SAM stocks, three Phalanx mounts")
    return result
