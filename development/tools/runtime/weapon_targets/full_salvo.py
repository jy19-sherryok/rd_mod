"""Isolated LINK rounds for eligible aircraft, sharing each real radar rack."""

import json
import math
from awacs.build_data import body
from fpv.build_data import ROOT
from weapon_targets.aps import APSEditor
from weapon_targets.classification import Kind

PL15 = 127438
EXCLUDE = {"F10C", "F11B"}


def loadout(d, unit):
    mods = dict(d.read(unit)["Modules"])
    wm = d.read(body(d, mods["WeaponManager"]))
    flight = d.read(body(d, mods["MouvementHandler"]))
    radius = d.read(flight["PhysicsConfiguration"]["ref"])["AgilityRadiusInMeter"]
    assert math.isfinite(radius) and radius > 0
    return mods, wm, radius


def racks(d, report, config):
    excluded = {c["unit"] for c in report["china"]["cards"] if c.get("mesh") in EXCLUDE}
    from weapon_targets.china import RETIRED
    excluded.update(RETIRED.values())
    sources = {PL15, *config.get("higher_ammo", [])}
    for unit in [config["unit"]] + [
        i
        for i in range(len(d.o))
        if d.cls(i) == "TUniteAuSolDescriptor" and i != config["unit"]
    ]:
        if unit in excluded:
            continue
        m = dict(d.read(unit).get("Modules", []))
        if not {"AttacheAeroport", "WeaponManager"} <= m.keys():
            continue
        mods, wm, radius = loadout(d, unit)
        for tr in wm.get("TurretDescriptorList", []):
            items = d.read(tr["ref"])["MountedWeaponDescriptorList"]
            for mr in items:
                mount = d.read(mr["ref"])
                source = mount["Ammunition"]["ref"]
                if source not in (sources if unit != config["unit"] else {93213}):
                    continue
                assert len(items) == 1 and mount["SalvoStockIndex"] == 3
                yield unit, mods, wm, radius, tr, mr, source


def build(packed, report, config, labels):
    from airborne_ew.build_data import token

    long_range = {
        c["unit"]: c["long_range"]
        for c in report["china"]["cards"]
        if "long_range" in c
    }
    name17 = token("PL-17")
    if long_range:
        labels[name17] = "PL-17".encode("utf-16le")
    e = APSEditor(packed)
    d, ref = e.db, e.ref
    records = {r["ammo"]: r for r in report["ammunition"]}
    pairs = json.loads(
        (ROOT / "development/build/awacs/data/report.json").read_bytes()
    )["ammo_pairs"]
    tiers = json.loads(
        (ROOT / "development/build/airborne-ew/report.json").read_bytes()
    )["tiers"]
    planes = []
    families = {}
    links = []
    key = "full-salvo/"
    for unit, mods, wm, radius, tr, mr, source in racks(d, report, config):
        assert records[source]["kind"] == Kind.RADAR_AAM
        original = d.read(source)
        assert (
            original["Guidance"] == 1
            and original["NbTirParSalves"] == 1
            and original["IsFireAndForget"]
        )
        draft = long_range.get(unit)
        family_key = (source, bool(draft))
        if family_key not in families:
            (index,) = [j for j, p in enumerate(pairs) if p["source"] == source]
            family = []
            for a in [source] + [t["ammunition"][index] for t in tiers]:
                prefix = key + ("pl17/" if draft else "") + str(a) + "/"
                donor = d.read(a)["MissileDescriptor"]["ref"]
                missile = e.clone(donor, prefix + "entity")
                mm = dict(d.read(donor)["Modules"])
                scan = e.clone(
                    body(d, mods["ScannerConfiguration"]), prefix + "scanner"
                )
                air = dict(
                    d.read(body(d, mods["ScannerConfiguration"]))[
                        "SpecializedDetections"
                    ]
                )[4]
                e.patch(
                    scan,
                    OpticalStrengthAltitude=float(config["air_optics"]),
                    OpticalStrength=0.0,
                    PorteeVision=0.0,
                    DetectionTBA=0.0,
                    PorteeVisionTBA=0.0,
                    SpecializedDetections=[[4, air]],
                    SpecializedOpticalStrengths=[[6, 0.0]],
                )
                mm.update(
                    ScannerConfiguration=ref(scan),
                    Scanner=ref(body(d, mods["Scanner"])),
                    Visibility=ref(body(d, mods["Visibility"])),
                )
                name = ("Missile_RD_PL17_" if draft else "Missile_RD_FullSalvo_") + str(
                    a
                )
                e.patch(
                    missile,
                    Modules=list(mm.items()),
                    ClassNameForDebug=name,
                    _ShortDatabaseName="Descriptor_" + name,
                )
                ammo = e.patch(
                    e.clone(a, prefix + "link"), MissileDescriptor=ref(missile)
                )
                effective = d.read(a)["PorteeMaximaleHA"]
                if draft:
                    base = original["PorteeMaximaleHA"]
                    # Same AWACS and interference tier, applied to the PL-17 base stats.
                    boost = effective / base
                    effective = boost * draft["air_max_m"] * 520 / 7
                    ratio = (boost - 1) / 0.25
                    p = draft["accuracy"] / 100
                    probability = p + ratio * (min(0.9, 1.5 * p) - p)
                    hit = e.patch(
                        e.clone(original["HitRollRule"]["ref"], prefix + "hit"),
                        HitProbability=probability,
                        HitProbabilityWhileMoving=probability,
                    )
                    e.patch(
                        ammo,
                        Name=name17.hex(),
                        PorteeMaximaleHA=effective,
                        PorteeMinimaleHA=draft["air_min_m"] * 520 / 7,
                        PhysicalDamages=float(draft["physical"]),
                        SuppressDamages=float(draft["suppression"]),
                        HitRollRule=ref(hit),
                        SupplyCost=draft["supply_cost"],
                        TempsDeVisee=float(draft["aim_s"]),
                        TempsEntreDeuxTirs=float(draft["shot_interval_s"]),
                        TempsEntreDeuxSalves=float(draft["salvo_interval_s"]),
                    )
                assert ammo in e.topo
                report["ammunition"].append(
                    dict(records[a], ammo=ammo, missile=missile)
                )
                report["fixed_wing"].append(missile)
                report["categories"][Kind.RADAR_AAM.name] += 1
                family.append(ammo)
                links.append(
                    dict(
                        source=a,
                        ammo=ammo,
                        missile=missile,
                        pl17=bool(draft),
                        effective=effective,
                    )
                )
            families[family_key] = family
        planes.append(
            dict(
                unit=unit,
                stock=3,
                capacity=wm["Salves"][3],
                source=source,
                ammo=families[family_key][0],
                minimum=2 * radius * 520 / 7,
                original=mods["WeaponManager"]["ref"],
                base_mount=mr["ref"],
                base_turret=tr["ref"],
            )
        )
    assert len({p["unit"] for p in planes}) == len(planes)
    # A single hidden smoke-position command. Range is checked on the live sibling
    # cursor during eligibility and again for every round. Never use this as ammo.
    first = planes[0]
    command = e.clone(first["source"], key + "point-order")
    smoke = d.read(89035)
    maximum = max(v["effective"] for v in links) * 1.5
    e.patch(
        command,
        SmokeDescriptor=smoke["SmokeDescriptor"],
        WeaponCursorType=smoke["WeaponCursorType"],
        TirIndirect=True,
        TirReflexe=False,
        InterdireTirReflexe=True,
        AffichageMenu=False,
        PorteeMaximale=maximum,
        PorteeMinimale=min(v["minimum"] for v in planes),
        PorteeMaximaleHA=0.0,
        PorteeMinimaleHA=0.0,
        PorteeMaximaleProjectile=0.0,
    )
    for p in planes:
        unit = p["unit"]
        mods, wm, _ = loadout(d, unit)
        prefix = key + "owner/" + str(unit) + "/"
        main = e.patch(
            e.clone(p["base_mount"], prefix + "main"), Ammunition=ref(p["ammo"])
        )
        order = e.patch(
            e.clone(p["base_mount"], prefix + "order"),
            Ammunition=ref(command),
            EffectTag="weapon_effet_tag_salvo",
        )
        turret = e.patch(
            e.clone(p["base_turret"], prefix + "turret"),
            MountedWeaponDescriptorList=[ref(main), ref(order)],
        )
        turrets = [
            ref(turret) if t["ref"] == p["base_turret"] else t
            for t in wm["TurretDescriptorList"]
        ]
        mods["WeaponManager"] = ref(
            e.selector(p["original"], prefix + "weapons", TurretDescriptorList=turrets)[
                0
            ]
        )
        e.patch(unit, Modules=list(mods.items()))
        p.update(turret=turret, mount=order)
    report["full_salvo"] = dict(
        first,
        command=command,
        planes=planes,
        links=links,
        families=list(families.values()),
        maximum=maximum,
    )
    return e.finish()


def header(info, guid):
    lines = [
        f"inline const Guid salvo_{k}{guid(info[k])};"
        for k in ("unit", "source", "ammo", "command")
    ]
    lines += [
        "struct SalvoPlane {Guid unit; unsigned stock,capacity; double minimum;};",
        "inline const std::array<SalvoPlane,"
        + str(len(info["planes"]))
        + "> salvo_planes{{",
    ]
    for p in info["planes"]:
        lines.append(
            "SalvoPlane{"
            + guid(p["unit"])
            + ","
            + ",".join(str(p[k]) for k in ("stock", "capacity", "minimum"))
            + "},"
        )
    return lines + [
        "}};",
        "inline const std::array<Guid," + str(len(info["links"])) + "> salvo_links{{",
        ",".join("Guid" + guid(x["ammo"]) for x in info["links"]),
        "}};",
    ]


def extend_awacs(stage, info, guid):
    # The native booster indexes both arrays with the same key.
    families = info["families"]
    path = stage / "awacs_data.h"
    lines = path.read_text().splitlines()
    (start,) = [i for i, s in enumerate(lines) if " ammunition{{" in s]
    end = lines.index("}};", start)
    old = end - start - 1
    lines[start] = lines[start].replace(
        f"<Ammo,{old}>", f"<Ammo,{old + len(families)}>"
    )
    lines[end:end] = [
        "    Ammo{" + guid(f[0]) + "," + guid(f[1]) + ",true,false}," for f in families
    ]
    path.write_text("\n".join(lines) + "\n")
    path = stage / "air_ew_data.h"
    lines = (
        path.read_text()
        .replace(f"ammo_count={old};", f"ammo_count={old + len(families)};")
        .splitlines()
    )
    rows = [i for i, s in enumerate(lines) if s.startswith("Tier{")]
    for n, i in enumerate(rows, 1):
        assert lines[i].endswith("}}},")
        lines[i] = lines[i][:-4] + "," + ",".join(guid(f[n]) for f in families) + "}}},"
    assert all(len(f) == len(rows) + 1 for f in families)
    path.write_text("\n".join(lines) + "\n")


def verify(old, d, report, config):
    info = report["full_salvo"]
    assert (
        "full-salvo" in report["components"] and info["unit"] == config["unit"] == 20809
    )
    cmd = d.read(info["command"])
    assert (
        cmd["SmokeDescriptor"] == d.read(89035)["SmokeDescriptor"]
        and cmd["TirIndirect"]
    )
    assert (
        not cmd["TirReflexe"]
        and not cmd["AffichageMenu"]
        and not cmd["PorteeMaximaleHA"]
    )
    assert math.isclose(cmd["PorteeMaximale"], info["maximum"], rel_tol=1e-6)
    owners = {p["unit"] for p in info["planes"]}
    for p in info["planes"]:
        u = p["unit"]
        mods, wm, radius = loadout(d, u)
        assert p["minimum"] == 2 * radius * 520 / 7 and p["stock"] == 3
        base = d.read(body(d, {"ref": p["original"]}))
        assert wm == dict(
            base,
            TurretDescriptorList=[
                {"ref": p["turret"]} if a["ref"] == p["base_turret"] else a
                for a in base["TurretDescriptorList"]
            ],
        )
        assert wm["Salves"][3] == p["capacity"] > 0
        main, order = d.read(p["turret"])["MountedWeaponDescriptorList"]
        assert d.read(main["ref"]) == dict(
            d.read(p["base_mount"]), Ammunition={"ref": p["ammo"]}
        )
        assert d.read(order["ref"]) == dict(
            d.read(p["base_mount"]),
            Ammunition={"ref": info["command"]},
            EffectTag="weapon_effet_tag_salvo",
        )
        if u < len(old.o):
            before = dict(old.read(u)["Modules"])
            assert before["WeaponManager"]["ref"] == p["original"]
            assert mods == dict(
                before,
                WeaponManager=mods["WeaponManager"],
                ApparenceModel=mods["ApparenceModel"],
            )
    for c in report["china"]["cards"]:
        if c.get("mesh") in EXCLUDE:
            assert c["unit"] not in owners
    assert not [u for u, *_ in racks(d, report, config)]
    tags = {row["id"]: set(row["tags"]) for row in report["ammo_tags"]["ammo"]}
    for x in info["links"]:
        src, ammo = d.read(x["source"]), d.read(x["ammo"])
        if x["pl17"]:
            from airborne_ew.build_data import token

            assert (
                ammo["Name"] == token("PL-17").hex() and ammo["PhysicalDamages"] == 13
            )
            assert math.isclose(
                ammo["PorteeMaximaleHA"],
                src["PorteeMaximaleHA"] * 9800 / 8400,
                rel_tol=1e-6,
            )
            assert ammo["MissileDescriptor"] == {"ref": x["missile"]}
        else:
            assert ammo == dict(
                src,
                DescriptorId=ammo["DescriptorId"],
                MissileDescriptor={"ref": x["missile"]},
            ), x
        mm = dict(d.read(x["missile"])["Modules"])
        native = dict(d.read(src["MissileDescriptor"]["ref"])["Modules"])
        assert mm.keys() - native.keys() == {
            "ScannerConfiguration",
            "Scanner",
            "Visibility",
        }
        assert all(mm[k] == v for k, v in native.items() if k != "ApparenceModel")
        scanner = d.read(mm["ScannerConfiguration"]["ref"])
        assert (
            scanner["OpticalStrengthAltitude"] == config["air_optics"]
            and not scanner["OpticalStrength"]
            and not scanner["DetectionTBA"]
        )
        assert {"DATALINK", "OWN_VISION", "AUTO_ACQUIRE", "FIXED_WING_AAM"} <= tags[
            x["ammo"]
        ]
        assert "DATALINK" not in tags[x["source"]] | tags[info["command"]]
    print("PASS Full Salvo", len(owners), "planes,", len(info["links"]), "native tiers")
