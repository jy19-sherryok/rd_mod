"""Chinese riflemen and specialists. Each pair uses the same retail animation set."""

from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[3]
# Body, primary and secondary appearances, permanent deck ID for new squads.
ROWS = {
    "CHI_41215edce1": (14, "191", "201Y", "89A", None),
    "CHI_a49504d6e3": (22, "191", "201B", "89", None),
    "CHI_82e79bba01": (14, "191", "201Y", "89", None),
    "CHI_2760d4ea44": (2, "192", "191U", "", None),
    "CHI_59d09b8014": (2, "95", "201B", "89", 1135),
    "CHI_96666180fd": (32, "192", "202", "", 1136),
    "CHI_4f0bbbfd9a": (8, "191", "201B", "98", None),
    "CHI_f1eba530db": (17, "192", "201B", "89A", None),
    "CHI_bc97400909": (15, "171", "201B", "87", None),
    "CHI_820f78522f": (31, "191", "201B", "89", None),
    "CHI_5829dd99a4": (3, "95", "95", "69", 1138),
    "CHI_26728f7051": (12, "191", "191", "98T", None),
    "CHI_51f9219638": (12, "192", "192", "12", 1139),
    "CHI_c3f7119a45": (12, "192", "192", "6", None),
    "CHI_27210a3ba8": (1, "191", "191", "ENG", 1141),
    "CHI_e4f0308df5": (25, "191", "11", "89J", None),
    "CHI_7f2977ad23": (25, "191", "04", "", 1142),
    "CHI_bc7af5796f": (25, "191", "89J", "", 1143),
    "CHI_174b7fcd84": (2, "191", "201Y", "", None),
    "CHI_37805c9262": (2, "192", "192", "", 1144),
}


def key(n, hand, back=""):
    return f"S{n:02}{hand}" + ("X" + back if back else "")


def models(row):
    n, gun, special, back, _ = row
    return key(n, gun), key(n, special, back)


MESHES = {
    key(n, g, b): (n, g, b)
    for n, r, s, t, _ in ROWS.values()
    for g, b in ((r, ""), (s, t))
}
TRUCKS = ("MSAPC", "MSLOG")


def verify_skeletons(spk):
    """Compare raw hierarchy and inverse, local and world matrices in all LODs."""
    import struct
    from weapon_targets.apron import directory

    table, _, _, base, _ = struct.unpack_from("<5I", spk, 176)
    start, length = struct.unpack_from("<II", spk, 52)
    files = dict(directory(spk, start, start + length))

    def pose(path):
        index = struct.unpack_from("<H", spk, files[path] + 38)[0]
        offset, size = struct.unpack_from("<II", spk, table + 8 * index)
        block = spk[base + offset : base + offset + size]
        _, n, m, p, o, s = struct.unpack_from("<6I", block)
        assert n == 41 and sorted(struct.unpack_from("<41I", block, o)) == list(
            range(n)
        )
        lengths = struct.unpack_from("<41H", block, 36)
        labels = block[s : s + sum(lengths)]
        parents = struct.unpack_from("<41i", block, p)
        matrices = struct.unpack_from("<1476f", block, m)
        return (lengths, labels, parents), matrices

    ref, bank = pose(next(k for k in files if "lu_zhandui_75." in k))
    from weapon_targets.strait import SUITS
    for key in [*MESHES, *SUITS, "SRIOT"]:
        paths = [k for k in files if "zz_xju9_" + key.lower() + "_chi" in k]
        assert len(paths) == 3, key
        for path in paths:
            rig, matrices = pose(path)
            assert rig == ref and all(
                abs(a - b) < 0.001 for a, b in zip(bank, matrices)
            ), path


def verify_meshes(spk, check):
    from weapon_targets.apron import directory
    import struct

    start, length = struct.unpack_from("<II", spk, 52)
    files = {
        path.split("/")[-1]: i for path, i in directory(spk, start, start + length)
    }
    from weapon_targets.strait import SUITS
    for key in [*MESHES, *TRUCKS, *SUITS, "SRIOT"]:
        for lod in ("", "_mid", "_low"):
            pos = files["zz_xju9_" + key.lower() + "_chi" + lod + ".ase2ndfbin"]
            x, y, z, X, Y, Z = struct.unpack_from("<6f", spk, pos + 8)
            assert abs(z) < 3 and X > x and Y > y and Z > z, (key, lod, z)
            if key in TRUCKS:
                assert abs(X - x - 1273.45) < 3 and abs(Y - y - 609.93) < 3
                assert abs(Z - (552.44 if key == "MSAPC" else 479.10)) < 3
            else:
                assert 360 < Z < 540 and Y > 155 and y < -130, (key, lod, y, Y, Z)
            check(spk, key.lower().encode(), pos)


def extend(selected, units, weapons):
    from weapon_targets.z20 import ammunition
    from weapon_targets.china import MOD

    records = json.loads(MOD.read_bytes())["cards"]
    roster = {s["id"]: s for s in selected}
    for r in records:
        platform = r["platform"]
        if platform not in ROWS:
            continue
        u = units[platform]
        (load,) = [l for l in u["loadouts"] if l["id"] == r["id"]]
        labels = [(s.get("display_name") or "Tools").split()[0] for s in load["slots"]]
        if platform == "CHI_5829dd99a4":
            labels[1] = "Type 69"
        if platform == "CHI_26728f7051":
            labels[1] = "PF-98A"
        spec = roster.get(r["id"])
        if not spec:
            sid = ROWS[platform][-1]
            assert sid
            spec = {
                k: r[k] for k in ("name", "id", "platform", "donor", "price", "photo")
            }
            spec.update(
                fields=u["fields"],
                role=u["class"],
                domain="ground",
                branch="INF",
                serializer_id=sid,
                rides=[],
                ground=True,
                smoke=u["active_smoke_count"],
                tags=[],
            )
            selected.append(spec)
            if sid == 1136:
                spec.update(
                    donor=18890, passenger=True, sources={"1": 81782}, symbol=18889
                )
            elif sid == 1138:
                spec.update(passenger=True)
            elif sid == 1139:
                spec.update(passenger=True, sources={"1": 89986}, tags=["TOP"])
                if "link_slot" in r:
                    labels[1] = "HJ-12"
                    spec.update(serializer_id=1140, tags=["TOP", "LINK"], link_slot=1)
            elif sid == 1141:
                spec.update(tags=["ENG"], mapping={"1": 0}, layout=labels)
            elif sid in (1142, 1143):
                spec.update(
                    donor=18890,
                    passenger=True,
                    sources={"1": 89965 if sid == 1142 else 81464},
                )
            elif sid == 1144:
                (fpv,) = [
                    a
                    for a in u["abilities"]
                    if a["mechanism_id"] == "fpv" and a["enabled"]
                ]
                spec.update(
                    tags=["FPV"], strike=fpv["overrides"]["carried"], layout=labels
                )
        spec.update(
            soldiers=list(models(ROWS[platform])),
            slots=list(ammunition(load, weapons, labels)),
        )
        spec["rides"].append("MENGSHI APC")
        if platform == "CHI_e4f0308df5":
            spec["layout"] = labels
        if platform == "CHI_bc97400909":
            spec["sources"] = {"1": 89965}
    for r in records:
        if r["name"] not in ("MENGSHI APC", "MENGSHI LOG"):
            continue
        u = units[r["platform"]]
        armed = "vehicle" in r
        spec = dict(
            r,
            fields=dict(u["fields"]),
            domain="ground",
            role=u["class"],
            branch=u["branch"],
            slots=[],
            tags=[],
            smoke=u["active_smoke_count"],
            serializer_id=1133 if armed else 1134,
        )
        if armed:
            (load,) = u["loadouts"]
            hmg, _ = ammunition(load, weapons, ["QJC-89", "GPMG"])
            spec.update(ground=True, slots=[hmg], layout=["QJC-89"])
            spec["fields"]["transport_capacity"] = 15
        selected.append(spec)
    assert sum("soldiers" in s for s in selected) == 21


SQUAD_TABS = {"FPV ZU": "SPECIAL", "GONG BING": "SPECIAL", "WU ZHEN": "REC",
              "SHANDI": "REC", "LV ZHIHUI": "LOG"}
FACTORIES = {"INF": 6, "SPECIAL": 14, "REC": 10, "LOG": 3}


def organize(selected, assignments):
    """Run after all carrier batches. The shopping list never limits boarding in battle."""
    squads = {s["name"]: s for s in selected if "soldiers" in s}
    fleet = {s["name"]: s for s in selected
             if s["role"] in ("APC", "IFV", "HEL_TRN") or s["name"] == "Type-100 SCV"}
    assigned = {name for s in squads.values() for name in s["rides"]}
    assert set(assignments) == fleet.keys() - assigned and len(squads) == 21
    for vehicle, riders in assignments.items():
        assert riders and len(set(riders)) == len(riders)
        for name in riders:
            squads[name]["rides"].append(vehicle)
    for name, spec in squads.items():
        spec["branch"] = SQUAD_TABS.get(name, "INF")
        spec["rides"].sort(key=lambda v: (fleet[v]["domain"] == "heli", fleet[v]["price"]))
    for spec in selected:
        if "UNMAN" in spec["tags"] and (spec.get("air") or spec["role"] == "UGV"):
            spec["branch"] = "SPECIAL"


def visual(d, visual, spec, clone, ref):
    from weapon_targets.type100 import resource

    origin = visual["GfxWeaponModels"]["ref"]
    models = d.read(origin)
    updates = {}
    for field, k in zip(
        ("GfxWeaponModel", "GfxSecondaryWeaponModel"), spec["soldiers"], strict=True
    ):
        obj = models[field]["ref"]
        template = d.read(obj)["DepictionTemplate"]["ref"]
        choices = []
        for row in d.read(template)["DepictionAlternatives"]:
            item = d.read(row["ref"])
            if "MeshDescriptor" not in item:
                choices.append(row)
                continue
            prefix = field + "/" + item["SelectorId"]
            filename = resource(k)
            mesh = clone(
                item["MeshDescriptor"]["ref"], prefix + "/mesh", FileName=filename
            )
            choices.append(ref(clone(row["ref"], prefix, MeshDescriptor=ref(mesh))))
        dep = clone(template, field + "/template", DepictionAlternatives=choices)
        updates[field] = ref(clone(obj, field, DepictionTemplate=ref(dep)))
    return ref(clone(origin, "uniforms", **updates))


def stations(spec, d, turrets, stocks, clone, ref):
    from awacs.build_data import body

    if "strike" in spec:
        # Strike controller reads its inventory at the same index as 127509.
        tr = turrets[1]["ref"]
        _, stock = d.read(tr)["MountedWeaponDescriptorList"]
        stocks[1:3] = [-1, spec["strike"]]
        return [
            turrets[0],
            ref(clone(tr, "drone", MountedWeaponDescriptorList=[stock])),
        ]
    if spec["donor"] == 133474:
        # The engineer tool consumes slot zero. Keep it intact and add rifles.
        manager = body(d, dict(d.read(18881)["Modules"])["WeaponManager"])
        tr = d.read(manager)["TurretDescriptorList"][0]["ref"]
        pair = [
            ref(
                clone(
                    x["ref"],
                    "rifles" + str(i),
                    SalvoStockIndex=1,
                    SalvoStockIndex_ForInterface=1,
                )
            )
            for i, x in enumerate(d.read(tr)["MountedWeaponDescriptorList"])
        ]
        return turrets + [
            ref(clone(tr, "rifle-group", MountedWeaponDescriptorList=pair))
        ]
    return turrets


def verify(d, group, card, spec, cards):
    import math
    from awacs.build_data import body
    from weapon_targets.type100 import resource, DISTANCE

    m = dict(d.read(card["unit"])["Modules"])
    purchase = d.read(body(d, m["Transportable"]))
    assert purchase["Categories"] == ["infanterie", "barge"]
    names = {c["unit"]: c["name"] for c in cards}
    actual = [names[r["ref"]] for r in purchase["TransportListAvailableForSpawn"]]
    assert actual == spec["rides"] and actual.count("MENGSHI APC") == 1
    vehicles = [d.read(r["ref"]) for r in purchase["TransportListAvailableForSpawn"]]
    keys = [(t["UnitMovingType"] == 6, t["ProductionPrice"][0]) for t in vehicles]
    assert keys == sorted(keys), (card["name"], keys)
    model = d.read(group["GfxWeaponModels"]["ref"])
    from weapon_targets import wujing
    if spec["id"] == wujing.ID:
        assert spec["soldiers"] == ["SRIOT", "SRIOT"] and actual == ["MENGSHI APC"]
    else:
        assert spec["soldiers"] == list(models(ROWS[spec["platform"]]))
    for field, k in zip(
        ("GfxWeaponModel", "GfxSecondaryWeaponModel"), spec["soldiers"], strict=True
    ):
        template = d.read(d.read(model[field]["ref"])["DepictionTemplate"]["ref"])
        visible = [
            d.read(r["ref"])
            for r in template["DepictionAlternatives"]
            if "MeshDescriptor" in d.read(r["ref"])
        ]
        assert len(visible) == 3
        assert all(
            d.read(t["MeshDescriptor"]["ref"])["FileName"] == resource(k)
            for t in visible
        )
        assert not template.get("SubDepictions")
        assert d.read(template["Operators"][0]["ref"])["OperatorId"] == "biped"
    if card["serializer_id"] == 1038:
        (shell,) = [e for e in card["equipment"] if e["label"] == "QLU-11"]
        a = d.read(shell["ammo"])
        assert math.isclose(a["PorteeMaximale"], 1975 * DISTANCE, rel_tol=1.0e-6)
        assert a["PhysicalDamages"] == 5 and a["Arme"] == 3
        assert a["NbTirParSalves"] == a["AffichageMunitionParSalve"] == 1
        assert any(e["label"] == "QJZ-89" for e in card["equipment"])
    if "strike" in spec:
        assert card["stocks"][2] == 12
