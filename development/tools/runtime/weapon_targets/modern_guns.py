"""Private main battery and modern squad adjustments for the integrated roster."""
from collections import Counter
import math

from airborne_ew.build_data import token
from weapon_targets.strait import Private
from weapon_targets.naval_salvos import installed_racks, variants, ew, game, SEA, PROJECTILE

LAND = "PorteeMaximale"
DAMAGE = "PhysicalDamages"
HITS = ("HitProbability", "HitProbabilityWhileMoving")
# surface range, HE, stationary / moving hit chance
MAIN = {
    89777: {
        139313: ("H/PJ-38 130mm", 6650, 9., .45, .40),
        139332: ("H/PJ-38 130mm", 6650, 9., .45, .40),
        139351: ("H/PJ-38 130mm", 6650, 9., .45, .40),
        139370: ("H/PJ-87 100mm", 5600, 7., .40, .35),
        139389: ("H/PJ-100 100mm", 5775, 7., .42, .37),
        139408: ("H/PJ-26 76mm", 4900, 6.25, .40, .35),
    },
    # Keep the corvette's rapid-fire mount and the four distinct CIWS.
    89763: {139426: ("H/PJ-26 76mm", 3150, 1.25, .38, .33)},
}
PRIVATE = {
    **{i: (6475, 8.5, .45, .40) for i in (151750, 151802, 156158, 159637)},
    **{i: (4200, 2.5, .40, .35) for i in (151906, 156110)},
    **{i: (4900, 4., .40, .35) for i in (159689, 159743, 159795, 159847, 159949)},
    172363: (2975, 1.65, .63, .53),
    172383: (2975, 1.65, .63, .53),
}


def apply(raw, r, labels):
    editor = Private(raw)
    d = editor.db
    index = r["ammo_tags"]
    tags = {x["id"]: x for x in index["ammo"]}
    intercept = {x["ammo"]: x for x in r["interceptors"]}
    cards = {x["unit"] for side in ("china", "strait") for x in r[side]["cards"]}
    infantry = {i for i in cards if d.read(i).get("UnitMovingType") == 1}
    racks = list(installed_racks(d))
    arsenal = {a for u, _, _, _, _, a, _ in racks if u in infantry and
               "DIRECT" in tags[a]["tags"] and "NO_DIRECT_DAMAGE" not in tags[a]["tags"]}
    assert len(infantry) == 70 and len(arsenal) == 174
    assert all(d.read(u).get("UnitMovingType") == 1 and u >= 126019
               for u, _, _, _, _, a, _ in racks if a in arsenal)
    registry = r["ew_balance"]
    copies = variants(d, registry)
    assert not (copies.keys() & (arsenal | PRIVATE.keys()))
    new_guns = {}
    gun_units = set()
    tuned = set()

    def adjust(aid, src, fields, probabilities, name):
        old = d.read(src)
        if src in intercept:
            row = intercept[src]
            if aid != src:
                row = dict(row, ammo=aid)
                r["interceptors"].append(row)
            reach = max(fields[LAND], fields.get(SEA, 0), old.get("PorteeMaximaleTBA", 0),
                        old.get("PorteeMaximaleHA", 0))
            # A shorter point-defence radius stays proportionally shorter.
            if src in PRIVATE and row["base_range"] < old[SEA]:
                reach = fields[SEA] * row["base_range"] / old[SEA]
            cap = reach * (1.5 if row["rule"] == "radar" else 1.)
            fields[PROJECTILE] = cap
            row.update(base_range=reach, range=cap)
        rule = old["HitRollRule"]["ref"]
        hit = editor.clone(rule, name + "/accuracy")
        editor.patch(hit, **probabilities)
        editor.patch(aid, **fields, HitRollRule=editor.ref(hit))
        if src in copies:
            assert src == 89763 and aid != src
            slot = len(registry["ammo"])
            registry["ammo"].append([aid, "defence"])
            for level, oid, role, factor in copies[src]:
                assert role == "defence"
                key = name + f"/tier/{level}"
                vid = editor.clone(oid, key)
                roll = editor.clone(d.read(oid)["HitRollRule"]["ref"], key+"/hit")
                editor.patch(roll, **{k: min(max(.9, v), v*factor) for k,v in probabilities.items()})
                editor.patch(vid, **{k:v for k,v in fields.items() if k!="DescriptorId"}, HitRollRule=editor.ref(roll), DescriptorId=ew.key(slot,level))

    for u, platform, wm, tr, mr, a, slot in racks:
        if a in MAIN and u in MAIN[a]:
            title, metres, damage, still, moving = MAIN[a][u]
            # The 056A uses a rapid-fire radar mount. Its name matches the
            # 054A's main battery, but its stock, cadence and permissions differ.
            if (title, a) not in new_guns:
                key = f"gun/{a}/" + title
                aid = editor.clone(a, key)
                guid = "ff5447554e00000000000000" + f"{len(new_guns):08x}"
                assert guid not in editor.identities
                index["ammo"].append(dict(tags[a], id=aid, guid=guid))
                ident = token(key)
                labels[ident] = title
                adjust(aid, a, {LAND:game(metres), SEA:game(metres), DAMAGE:damage,
                                "Name":ident.hex(),"DescriptorId":guid},
                       dict(zip(HITS, (still, moving))), key)
                new_guns[title, a] = editor.patch(editor.clone(mr,key+"/mount"), Ammunition=editor.ref(aid))
            assert d.read(tr)["MountedWeaponDescriptorList"] == [editor.ref(mr)]
            editor.patch(tr, MountedWeaponDescriptorList=[editor.ref(new_guns[title, a])])
            gun_units.add(u)
        elif a in PRIVATE:
            assert platform=="ship" and u>=126019
            gun_units.add(u)
            if a in tuned:
                continue
            tuned.add(a)
            metres, damage, still, moving = PRIVATE[a]
            adjust(a,a,{LAND:game(metres) - (d.read(a)[SEA]-d.read(a)[LAND]),
                        SEA:game(metres), DAMAGE:damage},dict(zip(HITS,(still,moving))),f"ship/{a}")
    assert tuned == PRIVATE.keys()
    for aid in sorted(arsenal):
        old = d.read(aid)
        assert old[LAND] and old[DAMAGE] and aid >= 126019
        hit = d.read(old["HitRollRule"]["ref"])
        new = {k: old[k]*1.05 for k in (LAND, SEA) if old.get(k)}
        if tags[aid]["kind"] == "RPG":
            assert 35 <= old["Arme"] < 64
            new["Arme"] = old["Arme"]+1
        else:
            new[DAMAGE] = old[DAMAGE]*1.05
        accuracy = {k:min(.97,hit[k]+.02) for k in HITS if hit.get(k)}
        assert accuracy and all(accuracy[k]>=hit[k] for k in accuracy)
        adjust(aid,aid,new,accuracy,f"squad/{aid}")
    index["counts"] = dict(Counter(t for row in index["ammo"] for t in row["tags"]))
    r["modern_guns"] = dict(ships=sorted(gun_units), infantry=sorted(infantry), ammo=sorted(arsenal))
    result, after = editor.finish()
    assert registry["ammo"][-1][0] >= len(d.o)
    for u, _, _, _, _, a, idx in installed_racks(after):
        if idx != 0 or u not in MAIN[89777] and u not in MAIN[89763]:
            continue
        src = 89763 if u == 139426 else 89777
        assert after.read(a)[SEA] == game(MAIN[src][u][1])
        assert after.read(a)["NbTirParSalves"] == d.read(src)["NbTirParSalves"]
        assert after.read(a).get("Guidance") == d.read(src).get("Guidance")
    for uid in (20287,20289):
        assert d.read(uid)==after.read(uid)
    for a in MAIN:
        assert after.read(a)==d.read(a)
    for record in r["interceptors"]:
        if record["ammo"] in arsenal | tuned or record["ammo"]>=len(d.o):
            assert math.isclose(after.read(record["ammo"])[PROJECTILE],record["range"],rel_tol=1e-6)
    return result, after
