"""Local private fixed wings. One named airframe per variant, one inventory per sortie."""

import math
import struct
import sys
from awacs.build_data import body
from fpv.build_data import ROOT
from weapon_targets.c625 import appearance, mesh

sys.path.insert(0, str(ROOT / "development/tools/model_probe"))
from flight_defs import fixed_socket, PLANES, M, STORES, GEAR
from flight_sources import files, root

MAPPING = {
    "J10": "F10C",
    "J11B": "F11B",
    "J15": "F15B",
    "J15T": "F15T",
    "J15D": "F15D",
    "J16": "F16B",
    "J16D": "F16D",
    "J20R": "F20B",
    "J35A": "F35A",
    "J35": "F35N",
    "J36": "F36",
    "JXDS": "F50",
    "H6K": "FH6K",
    "H6J": "FH6J",
    "KJ2R": "FKJ2",
    "GJ2": "FWL1",
}
KEYS = tuple(PLANES) + tuple("LG" + k for k in PLANES) + tuple(STORES)
FIXED = {
    "F10C": ["XFT"],
    "F15D": ["XEL", "XEW"],
    "F16D": ["XEL", "XEW"],
    "FH6J": ["XEL"],
}
NEXT_FLIGHTS = ("SU35", "GJ2")
EXTERNAL = {*NEXT_FLIGHTS, "F10C", "F11B", "F15B", "F15T", "F15D", "F16B", "F16D", "FWL1"}
LABELS = {
    "R-27R1": "R_27R_Vympel",
    "R-73M1": "R_73_Vympel",
    "PL-10": "XPL10",
    "PL-15": "XPL15",
    "CM-502KG": "ZCM502",
    "LGB": "XLGB",
    "CLU": "XLS6",
    "YJ-83K": "XYJ83",
    "AKD-20": "XYJ83",  # Reuse the existing cruise-store mesh on rack and in flight.
    "YJ-91": "XYJ91",
    "HE": "XHE",
}


def sources():
    return [next(root.glob(p)) for p in files.values()] + [
        ROOT / "development/tools/model_probe" / ("flight_" + s + ".py")
        for s in ("defs", "sources", "scan", "art", "stores", "rigs", "legacy")
    ]


def extend(selected):
    import json
    from weapon_targets.china import catalog, DRAFT

    weapons = {w["id"]: w["fields"] for w in json.loads(DRAFT.read_bytes())["weapons"]}

    ordered = sorted(
        (c for c in catalog()[1] if c.get("mesh") in MAPPING),
        key=lambda c: (list(MAPPING).index(c["mesh"]), c["platform"]),
    )
    for sid, c in enumerate(ordered, 1054):
        k = MAPPING[c["mesh"]]
        if k == "F20B" and c["name"].startswith("J-20A"):
            k = "F20A"
        if k == "FWL1":
            c.update(
                id="wl1_" + c["id"],
                platform="CHI_WL1",
                name=c["name"].replace("GJ-2", "WING LOONG I"),
                title="翼龙 I",
                tags=sorted(set(c["tags"]) | {"UNMAN"}),
            )
        if k == "F50":
            c["name"] = c["name"].replace("J-XDS", "J-50")
        for slot in c["slots"]:
            if slot["name"].startswith("PL-17"):
                assert k in ("F36", "F50") and slot["source"] == 127438
                slot.update(label="PL-17", long_range=weapons[slot["weapon"]])
        c.update(serializer_id=sid, mesh=k, flight=True)
        c.pop("visual", None)
        selected.append(c)
    assert {c["mesh"] for c in ordered} == set(PLANES)


def groups(spec):
    if not spec["slots"]:
        return []
    slots = spec["slots"]
    return [slots[0]] if spec["air"] == "MISSION" else [slots[-1], slots[-2]]


def exposed(k, slot):
    if k in EXTERNAL:
        return True
    if k in ("FH6K", "FH6J"):
        return slot["label"] != "HE"
    return k == "F35N" and slot["label"] == "YJ-83K"


def visual(e, compiled, units, result, specs):
    d, ref = e.db, e.ref
    # Keep stock showroom selector, idle/flight pose and missile visibility controller.
    base = dict(d.read(126387)["Modules"])
    app = body(d, base["ApparenceModel"])
    dep = d.read(app)["Depiction"]["ref"]
    tid = appearance(d, base["ApparenceModel"])
    tpl = d.read(tid)
    gen = tpl["SubDepictionGenerators"][0]["ref"]
    missile = d.read(gen)["Missiles"][0]["ref"]
    con = d.read(body(d, base["MissileCarriage"]))["Connoisseur"]["ref"]
    weapon = d.read(con)["WeaponInfos"][0]["ref"]
    slot = tpl["SubDepictions"][0]["ref"]
    gear = d.read(slot)["Depiction"]["ref"]
    show, hide = d.read(gear)["DepictionAlternatives"]

    def asset(k):
        u = compiled.read(units["Unit_XJU9_" + k + "_CHI"])
        source = compiled.read(
            appearance(compiled, dict(u["Modules"])["ApparenceModel"])
        )
        assert not any(
            compiled.read(p["ref"]).get(a, "").lower().startswith("pilot")
            for p in source.get("SubDepictions", [])
            for a in ("Anchor", "IdName")
        )
        name = compiled.read(mesh(compiled, source)["ref"])["FileName"]
        assert "XJU9_" + k + "_CHI" in name
        return ref(
            e.patch(
                e.clone(
                    d.read(show["ref"])["MeshDescriptor"]["ref"], "wing/asset/" + k
                ),
                FileName=name,
            )
        )

    assets = {k: asset(k) for k in (*KEYS, "ZCM502", *NEXT_FLIGHTS, "LGSU35", "LGGJ2")}
    flank = d.read(appearance(d, dict(d.read(20807)["Modules"])["ApparenceModel"]))
    for item in d.read(flank["SubDepictionGenerators"][0]["ref"])["Missiles"]:
        origin = d.read(d.read(item["ref"])["Depiction"]["ref"])
        model = d.read(origin["DepictionAlternatives"][0]["ref"])["MeshDescriptor"]
        assets[d.read(model["ref"])["FileName"].split("/")[-1].split(".")[0]] = model
    bases = {}
    for k in (*PLANES, *NEXT_FLIGHTS):

        def own(i, n, **changes):
            return ref(e.patch(e.clone(i, "wing/" + k + "/" + n), **changes))

        choices = [
            own(r["ref"], "lod" + str(i), MeshDescriptor=assets[k])
            for i, r in enumerate(tpl["DepictionAlternatives"])
        ]
        lg = own(show["ref"], "gear-visible", MeshDescriptor=assets["LG" + k])
        gear_dep = own(gear, "gear", DepictionAlternatives=[lg, hide])
        parts = [own(slot, "leg", Depiction=gear_dep)]
        for pod in FIXED.get(k, []):
            view = own(107170, pod + "-high", MeshDescriptor=assets[pod])
            mid = own(94632, pod + "-mid", MeshDescriptor=assets[pod])
            fixed = own(
                81681,
                pod + "-template",
                DepictionAlternatives=[view, mid, ref(94633), ref(94254)],
                Operators=[],
            )
            for j in range(1 if pod == "XFT" else 2):
                parts.append(
                    own(
                        59727,
                        pod + str(j),
                        Depiction=fixed,
                        Anchor=fixed_socket(k, pod, j),
                    )
                )
        ops = [
            v
            for v in tpl["Operators"]
            if d.cls(v["ref"])
            in ("TCosmeticSetToPoseOperatorDesc", "TCosmeticMovementSoundOperatorDesc")
        ]
        if k in ("FWL1","GJ2"):
            ops.append(
                own(
                    59061,
                    "prop",
                    OperatorId="Prop1",
                    OperatedBone="Prop1",
                    RPM=242,
                    WaitTimeInSeconds=0.0,
                )
            )
        events = [
            [path, v]
            for path, v in tpl["Actions"]
            if not path[0].startswith("weapon_effet_")
            and not (k in ("FWL1","GJ2") and path == ["reactor"])
        ]
        bases[k] = dict(
            DepictionAlternatives=choices,
            SubDepictions=parts,
            Operators=ops,
            Actions=events,
        )
    for c in result["cards"]:
        spec = specs[c["id"]]
        if not spec.get("flight"):
            continue
        k = spec["mesh"]
        c["mesh"] = k
        for slot in spec["slots"]:
            if "long_range" in slot:
                c["long_range"] = slot["long_range"]

        def own(i, n, **changes):
            return ref(
                e.patch(e.clone(i, "wing/sortie/" + c["id"] + "/" + n), **changes)
            )

        mods = dict(d.read(c["unit"])["Modules"])
        rounds = []
        infos = []
        generators = []
        for idx, item in enumerate(groups(spec), 2):
            label = item["label"]
            count = item["stock"]
            infos.append(
                own(
                    weapon,
                    "info" + str(idx),
                    WeaponIndex=idx,
                    Count=count,
                    MissileType=2 if label in ("LGB", "CLU", "HE") else 1,
                )
            )
            if not exposed(k, item):
                continue
            for n in range(1, count + 1):
                prefix = f"rack/{idx}/{n}/"
                visible = own(
                    107170, prefix + "visible", MeshDescriptor=assets[LABELS[label]]
                )
                selector = own(
                    105065,
                    prefix + "selector",
                    PhysicalProperty=f"tourelle{idx}_missile_{n}",
                )
                child = own(
                    101363,
                    prefix + "store",
                    Selector=selector,
                    DepictionAlternatives=[visible, ref(100742)],
                )
                rounds.append(
                    own(
                        missile,
                        prefix + "item",
                        WeaponIndex=idx,
                        MissileIndex=n,
                        Depiction=child,
                    )
                )
        if infos and (rounds or spec["air"] != "MISSION"):
            manager = own(con, "inventory", MeshDescriptor=assets[k], WeaponInfos=infos)
            mods["MissileCarriage"] = ref(
                e.selector(
                    base["MissileCarriage"]["ref"],
                    "wing/controller/" + c["id"],
                    Connoisseur=manager,
                )[0]
            )
            if rounds:
                generators = [
                    own(
                        gen,
                        "racks",
                        Missiles=rounds,
                        MissileCarriageConnoisseur=manager,
                    )
                ]
        else:
            mods.pop("MissileCarriage", None)
        template = own(tid, "body", SubDepictionGenerators=generators, **bases[k])
        carrier = own(dep, "depiction", DepictionTemplate=template)
        mods["ApparenceModel"] = own(app, "visual", Depiction=carrier)
        e.patch(c["unit"], Modules=list(mods.items()))


def verify(d, report, specs, spk, stage):
    from weapon_targets import wz8, china
    from flight_sources import art

    db = report["china"]
    cards = {c["id"]: c for c in db["cards"] if specs[c["id"]].get("flight")}
    assert {c["mesh"] for c in cards.values()} == set(PLANES) | set(NEXT_FLIGHTS)
    by_id = {c["id"]: c["unit"] for c in db["cards"]}
    parents = {b: by_id[a] for row in db["loadout_rows"] for a, b in zip(row, row[1:])}

    def bounds(k):
        return struct.unpack_from(
            "<6f",
            spk,
            spk.index(("zz_xju9_" + k.lower() + "_chi.ase2ndfbin").encode()) - 33,
        )

    reference = struct.unpack_from("<6f", spk, spk.index(b"su30.ase2ndfbin") - 33)
    baseline = (
        (reference[3] - reference[0]) / 21.935 + (reference[4] - reference[1]) / 14.7
    ) / 200
    assert math.isclose(M, baseline, abs_tol=0.00005)
    for k in KEYS:
        wz8.check_airframe_buffer(spk, k.lower().encode())

    def check_mesh(t, k):
        assert "XJU9_" + k + "_CHI" in d.read(mesh(d, t)["ref"])["FileName"], k

    for k, (src, length, span) in PLANES.items():
        b = bounds(k)
        assert (
            max(
                abs((b[i + 3] - b[i]) / (100 * M) - m)
                for i, m in enumerate((length, span))
            )
            < 0.3
        ), (k, b)
        assert abs(bounds("LG" + k)[2] / (100 * M) - GEAR[src][4]) < 0.12, (
            k,
            bounds("LG" + k),
        )
    for name, c in cards.items():
        k = c["mesh"]
        s = specs[name]
        unit = d.read(c["unit"])
        mods = dict(unit["Modules"])
        assert unit["Factory"] == china.AIR_FACTORY[s["branch"]]
        assert unit.get("UpgradeRequire") == (
            {"ref": parents[name]} if name in parents else None
        ), name
        tpl = d.read(appearance(d, mods["ApparenceModel"]))
        check_mesh(tpl, k)
        gear, *parts = [d.read(p["ref"]) for p in tpl["SubDepictions"]]
        assert gear["IdName"] == "Landing Gear"
        t = d.read(gear["Depiction"]["ref"])
        check_mesh(t, "LG" + k)
        assert d.read(t["Selector"]["ref"])["PhysicalProperty"] == "InShowRoom"
        assert d.read(t["DepictionAlternatives"][1]["ref"]) == {"SelectorId": "none"}
        assert [v["Anchor"] for v in parts] == [
            fixed_socket(k, pod, j)
            for pod in FIXED.get(k, [])
            for j in range(1 if pod == "XFT" else 2)
        ]
        assert [
            d.read(p["ref"])["OperatedBone"]
            for p in tpl["Operators"]
            if "RPM" in d.read(p["ref"])
        ] == (["Prop1"] if k in ("FWL1","GJ2") else [])
        wm = d.read(body(d, mods["WeaponManager"]))
        mounted = {
            m.get("SalvoStockIndex", 0): m
            for tr in wm.get("TurretDescriptorList", [])
            for v in d.read(tr["ref"])["MountedWeaponDescriptorList"]
            for m in [d.read(v["ref"])]
            if "SmokeDescriptor" not in d.read(m["Ammunition"]["ref"])
        }
        wanted = {}
        for idx, item in enumerate(groups(s), 2):
            a = d.read(mounted[idx]["Ammunition"]["ref"])
            assert (
                wm["Salves"][idx] * a["AffichageMunitionParSalve"] == item["stock"]
            ), (name, idx)
            if exposed(k, item):
                for i in range(1, item["stock"] + 1):
                    wanted[idx, i] = LABELS[item["label"]]
        gens = tpl.get("SubDepictionGenerators", [])
        assert len(gens) == int(bool(wanted))
        if not wanted:
            continue
        fbx = (art / "bridge" / (k + ".fbx")).read_bytes()
        assert all(v["Anchor"].encode() in fbx for v in parts)
        gen = d.read(gens[0]["ref"])
        assert (
            gen["MissileCarriageConnoisseur"]
            == d.read(body(d, mods["MissileCarriage"]))["Connoisseur"]
        )
        for r in gen["Missiles"]:
            m = d.read(r["ref"])
            idx, i = m["WeaponIndex"], m["MissileIndex"]
            assert f"AA_{idx - 1}_{i}".encode() in fbx, (name, idx, i)
            t = d.read(m["Depiction"]["ref"])
            assert (
                d.read(t["Selector"]["ref"])["PhysicalProperty"]
                == f"tourelle{idx}_missile_{i}"
            )
            assert d.read(t["DepictionAlternatives"][1]["ref"]) == {
                "SelectorId": "none"
            }
            key = wanted.pop((idx, i))
            if key.endswith("_Vympel"):
                assert key in d.read(mesh(d, t)["ref"])["FileName"]
            else:
                check_mesh(t, key)
        assert not wanted
