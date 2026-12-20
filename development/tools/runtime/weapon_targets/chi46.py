"""Explicit opt-in slice of the CHI draft. No inference from archive names."""

import json
from awacs.build_data import body
from fpv.build_data import ROOT
from weapon_targets.c625 import appearance
from weapon_targets.aps import APSEditor

MANIFEST = ROOT / "development/mod/chi46.json"
ROWS = json.loads(MANIFEST.read_bytes())
KEYS = tuple(dict.fromkeys(v[2] for v in ROWS.values())) + ("LGKJ600", "LGAG600")
VERTICAL = {"D055", "D052D", "D052DL"}
TEL = {"S300C", "S400C", "HQ9", "HQ9B"}
CRUISE = {"CJ100", "CJ1K"}
SCALE = 520 / 7


def extend(selected, weapons):
    from weapon_targets.china import catalog

    src = catalog()[0]
    taken = {c.get("serializer_id") for c in selected}
    for sid, (num, name, key) in ROWS.items():
        c = src[sid]
        assert c["name"] == name and num not in taken
        taken.add(num)
        c.update(serializer_id=num, asset46=key)
        if key == "KJ600":
            c["visual"] = 133418
        if key in CRUISE:
            c["cruise_ground"] = True
        if key == "CH901":
            del c["vehicle"]
        if key == "C625":
            c["vehicle"] = key
        for slot in c["slots"]:
            slot["parameters"] = weapons[slot["weapon"]]["fields"]
        if key == "ZBD03":
            c["branch"] = "VHC"
        selected.append(c)
    assert len(set(c["id"] for c in selected)) == len(selected)


def apply_round(spec, slot, changes, src):
    # Preserve the ammunition's native guidance, penetration ladder, sound and damage class.
    p = slot["parameters"]
    if spec.get("air") or spec["asset46"] == "C625":
        return
    for field, kind in [("", "ground"), ("HA", "air"), ("TBA", "helo"), ("Bateaux", "ship")]:
        for bound, prop in [("min", "Minimale"), ("max", "Maximale")]:
            name = "Portee" + prop + field
            value = p[f"{kind}_{bound}_m"]
            if value is not None and (name in src or value):
                changes[name] = float(value) * SCALE
    if p["damage_type"] == "HE" and src.get("Arme") == 3:
        changes.update(PhysicalDamages=float(p["physical"]), SuppressDamages=float(p["suppression"]))
    if spec["asset46"] in TEL | {"HQ17", "HQ17A", "HQ12"}:
        changes.update(
            NbTirParSalves=1,
            AffichageMunitionParSalve=1,
            TempsEntreDeuxTirs=float(p["shot_interval_s"]),
            TempsEntreDeuxSalves=float(p["shot_interval_s"]),
        )


def visuals(e, compiled, units, result, cards):
    d = e.db
    for row in result["cards"]:
        spec = cards[row["id"]]
        key = spec.get("asset46")
        if not key or spec.get("air") or spec.get("rotary") or key == "CH901":
            continue
        mods = dict(d.read(row["unit"])["Modules"])
        root = body(d, mods["ApparenceModel"])
        dep = d.read(root)["Depiction"]["ref"]
        tid = d.read(dep)["DepictionTemplate"]["ref"]
        template = d.read(tid)
        q = "Unit_XJU9_" + key + "_CHI"
        cm = dict(compiled.read(units[q])["Modules"])
        src = compiled.read(appearance(compiled, cm["ApparenceModel"]))
        assert not any("pilot" in str(compiled.read(x["ref"])).lower() for x in src.get("SubDepictions", []))

        def own(i, label, **kw):
            return e.ref(e.patch(e.clone(i, "chi46/" + row["id"] + "/" + label), **kw))

        views = []
        meshes = {}
        for old, new in zip(template["DepictionAlternatives"], src["DepictionAlternatives"], strict=True):
            a = d.read(old["ref"])
            b = compiled.read(new["ref"])
            path = compiled.read(b["MeshDescriptor"]["ref"])["FileName"]
            assert q[5:] in path
            if path not in meshes:
                meshes[path] = own(a["MeshDescriptor"]["ref"], "mesh/" + str(len(meshes)), FileName=path)
            views.append(own(old["ref"], "view/" + str(len(views)), MeshDescriptor=meshes[path]))
        assert len(views) == 6 and len(meshes) == 3
        high = next(iter(meshes.values()))
        changes = dict(DepictionAlternatives=views, SubDepictions=[])
        if "TurretSkeleton" in mods:
            mods["TurretSkeleton"] = own(mods["TurretSkeleton"]["ref"], "skeleton", MeshDescriptor=high)
        if "MissileCarriage" in mods:
            old = mods["MissileCarriage"]
            con = d.read(body(d, old))["Connoisseur"]
            gens = template.get("SubDepictionGenerators", [])
            if key in {"HQ12", "C625", "HQ17", "HQ17A"} | TEL or "ship" in spec:
                inventory = {}
                if key == "HQ12":
                    (info,) = d.read(con["ref"])["WeaponInfos"]
                    inventory["WeaponInfos"] = [own(info["ref"], "ready-rails", Count=2)]
                # Closed launchers have no external AA sockets. The engine also
                # resolves unused inventory lookups during the startup pass.
                lookup = high if key == "HQ12" else d.read(con["ref"])["MeshDescriptor"]
                private = own(con["ref"], "carriage", MeshDescriptor=lookup, **inventory)
                mods["MissileCarriage"] = e.ref(
                    e.selector(old["ref"], "chi46/" + row["id"] + "/inventory", Connoisseur=private)[0]
                )
                if key == "HQ12":
                    (gen,) = gens
                    rails = d.read(gen["ref"])["Missiles"][:2]
                    changes["SubDepictionGenerators"] = [
                        own(gen["ref"], "slots", Missiles=rails, MissileCarriageConnoisseur=private)
                    ]
                elif gens:
                    changes["SubDepictionGenerators"] = []
            elif gens:
                changes["SubDepictionGenerators"] = []
        if key == "HQ12":
            changes["Operators"] = [
                e.ref(58996) if d.cls(op["ref"]) == "TCosmeticCaterpillarTrackOperatorDesc" else op
                for op in template["Operators"]
            ]
        if key in ("HQ17", "HQ17A", "PGZ09") and not any(
            d.read(op["ref"]).get("OperatedBone") == "radar" for op in template["Operators"]
        ):
            changes["Operators"] = [
                *template["Operators"],
                own(59061, "search-radar", RPM=-25, WaitTimeInSeconds=0.0),
            ]
        if key in TEL:
            # Use the native idle/stow positions. Restrict only the visual traverse,
            # leaving acquisition and all target sectors available to the seeker.
            wm = body(d, mods["WeaponManager"])
            (tr,) = d.read(wm)["TurretDescriptorList"]
            arm = own(
                tr["ref"],
                "erector",
                AngleRotationBasePitch=1.5707963,
                AngleRotationMaxPitch=1.5707963,
                AngleRotationMinPitch=0.0,
                VitesseRotation=3.1415926,
            )
            e.patch(wm, TurretDescriptorList=[arm])
            ops = []
            for op in template["Operators"]:
                if d.cls(op["ref"]) == "TCosmeticTurretOperatorDesc":
                    op = own(
                        op["ref"],
                        "pitch",
                        MinYAngle=0.0,
                        MaxYAngle=1.57079632679,
                        MinZAngle=0.0,
                        MaxZAngle=0.0,
                    )
                ops.append(op)
            changes["Operators"] = ops
        new = own(tid, "body", **changes)
        mods["ApparenceModel"] = own(
            root, "appearance", Depiction=own(dep, "depiction", DepictionTemplate=new)
        )
        e.patch(row["unit"], Modules=list(mods.items()))
        row["hull" if "ship" in spec else "vehicle"] = key


def verify(d, report, specs, spk, check):
    rows = [c for c in report["china"]["cards"] if c["id"] in ROWS]
    assert len(rows) == len(ROWS)
    from weapon_targets.china import check_rotary, check_carriage
    from weapon_targets.chi_visuals import cache

    by_key = {ROWS[c["id"]][2]: c["unit"] for c in rows}
    cfg = report["chi46"]
    assert set(cfg["tel"]) == {by_key[k] for k in TEL}
    assert set(cfg["vertical"]) == {by_key[k] for k in VERTICAL}
    assert cfg["launcher"] == by_key["CH901"]
    assert len({x["entity"] for x in cfg["ground"]}) == 2
    assert {x["unit"] for x in cfg["ground"]} == {c["unit"] for c in rows if ROWS[c["id"]][2] in CRUISE}
    for row in rows:
        sid, name, key = ROWS[row["id"]]
        assert row["serializer_id"] == sid and row["name"] == name
        spec = specs[row["id"]]
        u = d.read(row["unit"])
        assert u["MotherCountry"] == "CHI" and any(u["MaxDeployableAmount"])
        assert any(u["ShowInMenu"])
        mods = dict(u["Modules"])
        if key == "CH901":
            mods = dict(d.read(cfg["ch901"])["Modules"])
        art = d.read(appearance(d, mods["ApparenceModel"]))
        ops = [d.read(v["ref"]) for v in art.get("Operators", [])]
        if key in ("HQ17", "HQ17A", "PGZ09", "C625"):
            assert sum(op.get("OperatedBone") == "radar" for op in ops) == 1
        if key in TEL:
            (turn,) = [op for op in ops if op.get("OperatorId") == "tourelle1"]
            assert turn["MaxYAngle"] > 1.57 and not turn.get("MinYAngle", 0)
        if key in ("Z19H", "Z21H"):
            check_rotary(d, mods, art, key, key)
        if key == "HQ12":
            check_carriage(d, mods, art, cache(key).read_bytes())
        elif "MissileCarriage" in mods and not spec.get("rotary"):
            from weapon_targets.c625 import mesh
            con = d.read(body(d, mods["MissileCarriage"]))["Connoisseur"]
            assert d.read(con["ref"])["MeshDescriptor"] != mesh(d, art), key
            assert not art.get("SubDepictionGenerators"), key
        if key in ("D055", "D052D", "D052DL", "D052C", "F054A", "F054B", "C056A"):
            manager = d.read(body(d, mods["WeaponManager"]))
            assert cfg["asm"] in {
                d.read(w["ref"])["Ammunition"]["ref"]
                for t in manager["TurretDescriptorList"]
                for w in d.read(t["ref"])["MountedWeaponDescriptorList"]
            }
        assert all("pilot" not in str(d.read(x["ref"])).lower() for x in art.get("SubDepictions", []))
        for p in art["DepictionAlternatives"]:
            path = d.read(d.read(p["ref"])["MeshDescriptor"]["ref"])["FileName"]
            assert "XJU9_" + key + "_CHI" in path, (name, path)
        if spec.get("air"):
            assert [
                d.read(op["ref"]).get("OperatedBone")
                for op in art["Operators"]
                if d.cls(op["ref"]) == "TCosmeticMvtCarouselOperatorDesc"
            ] == ["Prop" + str(i + 1) for i in range(2 if key == "KJ600" else 4)]
            (part,) = [p for p in art["SubDepictions"] if d.read(p["ref"]).get("IdName") == "Landing Gear"]
            gear = d.read(d.read(part["ref"])["Depiction"]["ref"])
            assert d.read(gear["Selector"]["ref"])["PhysicalProperty"] == "InShowRoom"
            assert d.read(gear["DepictionAlternatives"][1]["ref"]) == {"SelectorId": "none"}
    for k in KEYS:
        check(spk, k.lower().encode())
    uid = report["c625"]["unit"]
    assert not any(d.read(uid)["ShowInMenu"])
    assert dict(d.read(report["c625"]["serializer"])["PactUnitIds"])[1003] == {"ref": uid}
    print("PASS: CHI production roster, six selectors and hidden 625E test", len(rows))


def projectiles(packed, report):
    """Only the new launchers opt in. Preserve the original loitering source and ASM ammunition."""
    from weapon_targets import type100
    from weapon_targets.classification import Kind
    from weapon_targets.wz8 import plan

    specs = plan()[0]
    e = APSEditor(packed)
    d = e.db
    cfg = report["chi46"] = dict(ground=[], vertical=[], tel=[])

    def own(i, k, **kw):
        return e.ref(e.patch(e.clone(i, "chi46/loitering/" + k), **kw))

    ch = report["loitering"]["entity"]
    mods = dict(d.read(ch)["Modules"])
    mods["ApparenceModel"] = type100.appearance_for(e, mods["ApparenceModel"], own, type100.resource("CH901"))
    cfg["ch901"] = own(
        ch,
        "body",
        Modules=list(mods.items()),
        ClassNameForDebug="Projectile_RD_CH901",
        _ShortDatabaseName="Descriptor_Projectile_RD_CH901",
    )["ref"]
    assert cfg["ch901"] in e.topo
    report["loitering_units"].append(cfg["ch901"])
    stock = d.read(report["cruise"]["ammo"])
    for row in report["china"]["cards"]:
        spec = specs[row["id"]]
        key = spec.get("asset46")
        uid = row["unit"]
        if key == "CH901":
            cfg["launcher"] = uid
        if key in VERTICAL:
            cfg["vertical"].append(uid)
        if key in TEL:
            cfg["tel"].append(uid)
        if key not in CRUISE:
            continue
        (part,) = row["equipment"]
        aid = part["ammo"]
        assert part["slot"] == 0 and part["stock"] == 2
        fields = spec["slots"][0]["parameters"]
        interval = int(fields["shot_interval_s"])
        # Keep burst timing, ammo supply and case-specific splash from the draft.
        changes = {
            k: stock[k]
            for k in (
                "TypeArme",
                "TypeName",
                "Caliber",
                "InterfaceWeaponTexture",
                "TirIndirect",
                "TirReflexe",
                "InterdireTirReflexe",
                "WeaponCursorType",
                "FireTriggeringProbability",
                "AngleDispersion",
                "DispersionAtMinRange",
                "DispersionAtMaxRange",
                "FX_frottement",
                "FX_vitesse_de_depart",
            )
        }
        e.patch(
            aid,
            **changes,
            Arme=3,
            PhysicalDamages=float(fields["physical"]),
            SuppressDamages=float(fields["suppression"]),
            SupplyCost=int(fields["supply_cost"]),
            RadiusSplashPhysicalDamages=float(fields["blast_radius_m"]) * SCALE,
            RadiusSplashSuppressDamages=float(fields["suppression_radius_m"]) * SCALE,
            TempsDeVisee=float(fields["aim_s"]),
            TempsEntreDeuxFx=float(interval),
            TempsEntreDeuxTirs=float(interval),
            TempsEntreDeuxSalves=float(interval),
            NbrProjectilesSimultanes=1,
            NbTirParSalves=1,
            AffichageMunitionParSalve=1,
        )
        wm = body(d, dict(d.read(uid)["Modules"])["WeaponManager"])
        (tr,) = d.read(wm)["TurretDescriptorList"]
        assert len(d.read(tr["ref"])["MountedWeaponDescriptorList"]) == 1
        e.patch(wm, HasMainSalvo=True, SalvoIsMainSalvo=[True, False, False, False])
        cfg["ground"].append(
            dict(
                unit=uid,
                ammo=aid,
                minimum=fields["ground_min_m"],
                maximum=fields["ground_max_m"],
                speed=fields["max_speed_raw"],
                delay=5 * interval,
            )
        )
        report["ammunition"].append(
            dict(
                ammo=aid,
                missile=report["cruise"]["entity"],
                native_missile=None,
                kind=int(Kind.CRUISE),
                representation="managed-cruise",
            )
        )
        report["categories"]["CRUISE"] += 1
    assert len(cfg["ground"]) == len(cfg["vertical"]) == 3 and len(cfg["tel"]) == 4
    cfg["asm"] = 89764
    return e.finish()


def header(cfg, guid):
    out = ["#define RD_CHI46 1"]
    for k in ("launcher", "ch901", "asm"):
        out.append("inline constexpr Guid chi_" + k + guid(cfg[k]) + ";")
    for k in ("vertical", "tel"):
        out.append(
            "inline constexpr Guid chi_" + k + "[]={" + ",".join("Guid" + guid(i) for i in cfg[k]) + "};"
        )
    out += [
        "struct GroundCruise { Guid unit,ammo,entity; double minimum,maximum,speed; unsigned delay; };",
        "inline constexpr GroundCruise ground_cruise[]={",
    ]
    for p in cfg["ground"]:
        out.append(
            "{Guid"
            + guid(p["unit"])
            + ",Guid"
            + guid(p["ammo"])
            + ",Guid"
            + guid(p["entity"])
            + ","
            + ",".join(str(p[k]) for k in ("minimum", "maximum", "speed", "delay"))
            + "},"
        )
    return out + ["};"]
