"""Anti-ship profiles for the mod's fleet, coastal batteries and aircraft."""

from collections import Counter
from fractions import Fraction
import math

from awacs.build_data import body
from weapon_targets.strait import Private
from weapon_targets.weapon_icons import mounted, names
from weapon_targets.classification import Kind

# Game metres, maximum speed relative to the retail ship Harpoon, displayed AP.
# Retain the game's HEAT 20 curve. PhysicalDamages scales that row.
PROFILES = {
    "RGM-84 Harpoon": (8750, 1, 80),
    "AGM-84D Harpoon": (5600, 1, 80),
    "YJ-7": (3500, 0.75, 30),
    "YJ-82": (8750, 1, 68),  # retail surface C802, not the submarine missile
    "YJ-83K": (7000, 1, 72),
    "YJ-18A": (14000, 3, 112),
    "HF-II": (8750, 1, 68),
    "HF-II/shore": (7700, 1, 68),
    "HF-III": (10500, 2.5, 96),
    "HF-III/shore": (9450, 2.5, 96),
    "NSM": (12250, 1, 60),
    "NSM/shore": (10500, 1, 60),
    "SM-6": (12250, 3.5, 72),
}
CHANNEL = "PorteeMaximaleBateaux"
MOTION = "MouvementHandler"


def units(metres):
    return metres * 520.0 / 7


def movement(d, missile):
    return body(d, dict(d.read(missile)["Modules"])[MOTION])


def selection(d, report, stage):
    labels = names(stage)
    roles = {
        row["ammo"] for row in report["ammunition"] if row["kind"] == Kind.ANTISHIP
    }
    selected = {}
    for c in report["china"]["cards"] + report["strait"]["cards"]:
        uid = c["unit"]
        for aid in roles.intersection(mounted(d, uid)):
            a = d.read(aid)
            name = labels[a["Name"]]
            if c["name"] in ("HF-II", "HF-III", "NMESIS"):
                name += "/shore"
            assert name in PROFILES and (aid >= 133672 or aid == 89764)
            assert a["Arme"] == 54 and a["ProjectileType"] == 5 and a[CHANNEL] > 0
            assert selected.setdefault(aid, name) == name
    assert len(selected) == 28 and set(selected.values()) == set(PROFILES), Counter(
        selected.values()
    )
    return selected


def variants(policy, ew):
    for index, level, clone in ew.get("variants", []):
        aid, role = ew["ammo"][index]
        if aid in policy:
            assert role == "asm"
            yield clone, aid, float(Fraction(ew["tiers"][level]))


def build(packed, report, stage):
    from weapon_targets import air_atgm

    editor = Private(packed)
    air_atgm.apply(editor, report, stage)
    payload, db = editor.finish()
    air_atgm.verify(db, report, stage)
    return apply(payload, report, stage)


def apply(packed, report, stage, *, existing_ew=False):
    """Normal build precedes EW. An installed overlay already has its EW copies."""
    e = Private(packed)
    d = e.db
    policy = selection(d, report, stage)
    rows = {row["ammo"]: row for row in report["ammunition"]}
    assert d.read(89612)[CHANNEL] == units(8750) and d.read(91415)[CHANNEL] == units(
        5600
    )
    assert d.read(85864)[CHANNEL] == units(7700)
    harpoon = d.read(89612)["MissileDescriptor"]["ref"]
    cruise = movement(d, harpoon)
    assert d.read(cruise)["Maxspeed"] == 104000
    entities = {}
    updates = {}
    for aid, name in sorted(policy.items()):
        family = name.split("/")[0]
        metres, speed, ap = PROFILES[name]
        mid = d.read(aid)["MissileDescriptor"]["ref"]
        modules = dict(d.read(mid)["Modules"])
        if family in ("SM-6", "HF-III"):
            # Both inherited a Harpoon. Split the flight entity, not its art or flags.
            assert mid == harpoon
            if family not in entities:
                token = "sea-strike/" + family
                drive = e.clone(cruise, token + "/motion")
                e.patch(
                    drive, Maxspeed=104000.0 * speed, MaxAcceleration=20800.0 * speed
                )
                modules[MOTION] = e.ref(drive)
                entity = e.clone(mid, token + "/entity")
                debug = "Missile_RD_" + family.replace("-", "") + "_WT_ANTISHIP"
                entities[family] = e.patch(
                    entity,
                    Modules=list(modules.items()),
                    ClassNameForDebug=debug,
                    _ShortDatabaseName="Descriptor_" + debug,
                )
            mid = entities[family]
            rows[aid]["missile"] = mid
        elif family == "YJ-18A":
            assert aid == report["fleet"]["yj18"]
            e.patch(
                movement(d, mid),
                Maxspeed=104000.0 * speed,
                MaxAcceleration=20800.0 * speed,
            )
        elif family == "YJ-82":
            # Its dedicated classified projectile belongs only to this family.
            assert aid == 89764 and mid != harpoon
            assert all(
                r["ammo"] == aid or d.read(r["ammo"])["Name"] == d.read(aid)["Name"]
                for r in rows.values()
                if r["missile"] == mid
            )
            modules[MOTION] = e.ref(cruise)
            e.patch(mid, Modules=list(modules.items()))
        fields = {
            CHANNEL: units(metres),
            "PhysicalDamages": ap / 20.0,
            "MissileDescriptor": e.ref(mid),
        }
        updates[aid] = fields
        if not fields.items() <= d.read(aid).items():
            e.patch(aid, **fields)

    ew = report["ew_balance"] if existing_ew else {}
    for clone, aid, fraction in variants(policy, ew):
        fields = updates[aid]
        e.patch(clone, **dict(fields, PorteeMaximaleBateaux=fields[CHANNEL] * fraction))
    report["fleet"]["strike"] = [
        [aid, name, rows[aid]["missile"]] for aid, name in sorted(policy.items())
    ]
    out, db = e.finish()
    verify(d, db, report, stage, ew)
    return out, db


def verify(old, db, report, stage, ew):
    policy = selection(db, report, stage)
    missiles = {aid: mid for aid, _, mid in report["fleet"]["strike"]}
    allowed = set()
    for aid, name in policy.items():
        metres, multiplier, ap = PROFILES[name]
        a = db.read(aid)
        assert a[CHANNEL] == units(metres) and math.isclose(
            a["PhysicalDamages"] * 20, ap, abs_tol=1e-4
        )
        mid = a["MissileDescriptor"]["ref"]
        assert mid == missiles[aid]
        assert db.read(movement(db, mid))["Maxspeed"] == 104000 * multiplier
        donor = old.read(aid)["MissileDescriptor"]["ref"]
        for field, value in dict(old.read(donor)["Modules"]).items():
            if field != MOTION:
                assert dict(db.read(mid)["Modules"])[field] == value
        assert (
            old.read(aid)
            | {k: a[k] for k in (CHANNEL, "PhysicalDamages", "MissileDescriptor")}
            == a
        )
        allowed.add(aid)
    for clone, aid, fraction in variants(policy, ew):
        v, a = db.read(clone), db.read(aid)
        assert (
            v["PhysicalDamages"] == a["PhysicalDamages"]
            and v["MissileDescriptor"] == a["MissileDescriptor"]
        )
        assert math.isclose(v[CHANNEL], a[CHANNEL] * fraction, rel_tol=1e-6)
        assert (
            old.read(clone)
            | {k: v[k] for k in (CHANNEL, "PhysicalDamages", "MissileDescriptor")}
            == v
        )
        allowed.add(clone)
    allowed.update((missiles[89764], movement(db, missiles[report["fleet"]["yj18"]])))
    assert {i for i in range(len(old.o)) if old.o[i] != db.o[i]} <= allowed
    assert len(db.o) == len(old.o) + 4
