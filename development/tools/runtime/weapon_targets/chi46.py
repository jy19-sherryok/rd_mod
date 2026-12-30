"""Explicit opt-in slice of the CHI draft. No inference from archive names."""

import json
from awacs.build_data import body
from fpv.build_data import ROOT
from weapon_targets.c625 import appearance
from weapon_targets.aps import APSEditor

MANIFEST = ROOT / "development/mod/chi46.json"
NEXT = MANIFEST.with_name("chi47.json")
NEW = json.loads(NEXT.read_bytes())
ROWS = {**json.loads(MANIFEST.read_bytes()), **NEW}
PLANES = set("SU35 BZK5 WZ7 GJ2 Y9EW Y9EL KJ3K KQ200 KJ500 VTU CH802".split())
HELICOPTERS = {"Z19H", "Z21H", "Z10H", "Z10AH", "MI171", "Z8G", "Z20F", "Z18F"}
KEYS = tuple(dict.fromkeys(v[2] for v in ROWS.values())) + (
    "LGKJ600",
    "LGAG600",
    "CHV",
    "DF17R",
    "AGI815A", "ORCA", "ORCAVT",
    *("LG" + k for k in sorted(PLANES)),
)
VERTICAL = {"D055", "D052D", "D052DL"}
TEL = {"S300C", "S400C", "HQ9", "HQ9B", "HQ11", "HQ16A", "HQ16B", "HQ16FE"}
# PHL-16 also has ordinary HE and cluster cards on the same chassis.
CRUISE = {"CJ100", "CJ1K"}
CRUISE_LOADOUTS = {"L_9ac3e3ab03f0", "L_9ac3e3ab03f0_link"}
SCALE = 520 / 7


def cruise_sea_ranges(ammo):
    """Use the same Fire Pos envelope on both surfaces for managed ground launchers."""
    low, high = ammo["PorteeMinimale"], ammo["PorteeMaximale"]
    if not 0 < low < high:
        raise ValueError("Invalid ground cruise range")
    return {"PorteeMinimaleBateaux": low, "PorteeMaximaleBateaux": high}


def cruise_min_pitch(db):
    """Reuse the stock VPM 120 Fire Pos depression limit in radians."""
    pitch = db.read(54744)["AngleRotationMinPitch"]
    assert -0.17454 < pitch < -0.17452
    return pitch


def extend(selected, weapons):
    from weapon_targets.china import catalog

    src = catalog()[0]
    taken = {c.get("serializer_id") for c in selected}
    for sid, (num, name, key) in ROWS.items():
        c = src[sid]
        assert c["name"] == name and num not in taken
        taken.add(num)
        c.update(serializer_id=num, asset46=key)
        if sid in NEW:
            c["asset47"] = key
            # LINK is rendered from the ammunition tags. Keep the projectile name
            # and silhouette independent of the generic HJ mount label.
            first_round = {"MSAT": "HJ-12", "ZBD04": "HJ-9", "ZBD86A": "HJ-9",
                           "Z10H": "AKD-10", "Z10AH": "AKD-10", "JARI": "USV 30"}
            if key in first_round:
                c["slots"][0]["label"] = first_round[key]
            if key in ("SU35", "GJ2"):
                c.update(flight=True)
                c.pop("visual", None)
            if key in ("WZ7", "BZK5", "CH802", "VTU", "GJ2", "CLAW", "JARI"):
                c["tags"] = sorted(set(c["tags"]) | {"UNMAN"})
        if key == "KJ600":
            c["visual"] = 133418
        if key == "DF17":
            # Base the single HE shot on the stock HE rocket, not the cluster bank.
            c["sources"] = {"0": 85339}
        if key in CRUISE or sid in CRUISE_LOADOUTS:
            c["cruise_ground"] = True
            # Keep the launcher variant name. Only the panel should label a round as LINK.
            c["slots"][0]["label"] = c["slots"][0]["label"].removesuffix(" LINK")
        if key == "CH901":
            del c["vehicle"]
        if key == "C625":
            c["vehicle"] = key
        for slot in c["slots"]:
            if slot["weapon"] is not None:
                slot["parameters"] = weapons[slot["weapon"]]["fields"]
        if key == "ZBD03":
            c["branch"] = "VHC"
        selected.append(c)
    assert len(set(c["id"] for c in selected)) == len(selected)


def apply_round(spec, slot, changes, src):
    # Preserve the ammunition's native guidance, penetration ladder, sound and damage class.
    p = slot.get("parameters")
    if not p or spec.get("air") or spec["asset46"] == "C625":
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
        if not key or spec.get("air") or spec.get("rotary"):
            continue
        if key == "CH901":
            key = "CHV"
        mods = dict(d.read(row["unit"])["Modules"])
        if key == "FOB":
            # Retain the depot's Building, footprint and supply modules. Use a
            # static unit template instead of changing the shared map symbol.
            mods["ApparenceModel"] = dict(d.read(19832)["Modules"])["ApparenceModel"]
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
        fpv = key in {"FPVFO", "FPVR"}
        alternatives = src["DepictionAlternatives"][:1] if fpv else src["DepictionAlternatives"]
        for old, new in zip(template["DepictionAlternatives"], alternatives, strict=True):
            a = d.read(old["ref"])
            b = compiled.read(new["ref"])
            path = compiled.read(b["MeshDescriptor"]["ref"])["FileName"]
            assert q[5:] in path
            if path not in meshes:
                meshes[path] = own(a["MeshDescriptor"]["ref"], "mesh/" + str(len(meshes)), FileName=path)
            views.append(own(old["ref"], "view/" + str(len(views)), MeshDescriptor=meshes[path]))
        assert (len(views), len(meshes)) == ((1, 1) if fpv else (6, 3))
        high = next(iter(meshes.values()))
        changes = dict(DepictionAlternatives=views, SubDepictions=[])
        if fpv:
            changes["Operators"] = [
                own(
                    59061,
                    "rotor/" + str(j),
                    OperatorId=f"Prop{j}",
                    OperatedBone=f"Prop{j}",
                    RPM=480 if j in (1, 4) else -480,
                    WaitTimeInSeconds=0.0,
                )
                for j in range(1, 5)
            ]
        if key == "FOB":
            changes.update(
                Actions=[],
                Operators=[
                    o for o in template["Operators"] if d.cls(o["ref"]) == "TCosmeticSetToPoseOperatorDesc"
                ],
            )
        if key == "Z99":
            # The donor's fourth event was APS. Use the established coax event.
            changes["Actions"] = [
                [event, effect] for event, effect in template["Actions"]
                if event[0] != "weapon_effet_tag4"
            ] + [[["weapon_effet_tag5", "tir_c", "1"], e.ref(59386)]]
        if key == "JARI":
            changes["Operators"] = [
                op
                for op in template["Operators"]
                if d.cls(op["ref"]) != "TCosmeticTurretOperatorDesc"
                or d.read(op["ref"]).get("OperatorId") == "tourelle2"
            ]
        if "TurretSkeleton" in mods:
            mods["TurretSkeleton"] = own(mods["TurretSkeleton"]["ref"], "skeleton", MeshDescriptor=high)
        if "MissileCarriage" in mods:
            old = mods["MissileCarriage"]
            con = d.read(body(d, old))["Connoisseur"]
            gens = template.get("SubDepictionGenerators", [])
            if (
                key in {"HQ12", "C625", "HQ17", "HQ17A"} | TEL
                or "ship" in spec
                or spec.get("asset47")
                or key == "CHV"
            ):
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
        if key == "DF17":
            from weapon_targets.type100 import resource

            info = own(68155, "round", WeaponIndex=1, Count=1)
            con = own(52199, "inventory", MeshDescriptor=high, WeaponInfos=[info])
            mods["MissileCarriage"] = e.ref(e.selector(26883, "chi47/DF17/inventory", Connoisseur=con)[0])
            show, hide = d.read(97980)["DepictionAlternatives"]
            asset = own(d.read(show["ref"])["MeshDescriptor"]["ref"], "payload", FileName=resource("DF17R"))
            visible = own(show["ref"], "visible", MeshDescriptor=asset)
            flag = own(105065, "spent", PhysicalProperty="tourelle1_missile_1")
            choice = own(97980, "choice", DepictionAlternatives=[visible, hide], Selector=flag)
            item = own(86470, "item", WeaponIndex=1, MissileIndex=1, Depiction=choice)
            changes["SubDepictionGenerators"] = [
                own(68147, "display", Missiles=[item], MissileCarriageConnoisseur=con)
            ]
        if key == "HQ12":
            changes["Operators"] = [
                e.ref(58996) if d.cls(op["ref"]) == "TCosmeticCaterpillarTrackOperatorDesc" else op
                for op in template["Operators"]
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
        if key in ("HQ17", "HQ17A", "PGZ09", "PGZ04", "HQ11", "JARI") and not any(
            d.read(op["ref"]).get("OperatedBone") == "radar" for op in template["Operators"]
        ):
            changes["Operators"] = [
                *changes.get("Operators", template["Operators"]),
                own(59061, "search-radar", RPM=-25, WaitTimeInSeconds=0.0),
            ]
        if spec.get("asset47") or key == "CHV":
            tracked = {
                "Z89LOG",
                "ZSD89",
                "AFT8",
                "PPZ10",
                "PHZ89",
                "CLAW",
                "ZBD04",
                "ZBD86A",
                "Z96",
                "Z96A",
                "Z99",
                "PLZ05",
                "PLZ05B",
                "PLZ07",
                "PLZ89",
                "PGZ04",
            }
            if key not in {"FOB", "JARI", "FPVFO", "FPVR"}:
                base = 20067 if key in tracked else 19832
                drive = d.read(appearance(d, dict(d.read(base)["Modules"])["ApparenceModel"]))

                def rolling(op):
                    return op["ref"] < len(d.o) and d.read(op["ref"]).get("OperatorId") in (
                        "Wheels",
                        "Tracks",
                    )

                (wheel,) = [o for o in drive["Operators"] if rolling(o)]
                ops = changes.get("Operators", template["Operators"])
                changes["Operators"] = [wheel if rolling(o) else o for o in ops]
        new = own(tid, "body", **changes)
        mods["ApparenceModel"] = own(
            root, "appearance", Depiction=own(dep, "depiction", DepictionTemplate=new)
        )
        e.patch(row["unit"], Modules=list(mods.items()))
        row["hull" if "ship" in spec else "vehicle"] = key


def verify(d, report, specs, spk, check):
    rows = [c for c in report["china"]["cards"] if c["id"] in ROWS]
    assert len(rows) == len(ROWS)
    from weapon_targets.china import check_rotary, check_carriage, PROPS
    from weapon_targets.chi_visuals import cache

    by_key = {ROWS[c["id"]][2]: c["unit"] for c in rows}
    cfg = report["chi46"]
    assert set(cfg["tel"]) == {by_key[k] for k in TEL}
    assert set(cfg["vertical"]) == {by_key[k] for k in VERTICAL} | {report["landing"]["orca"]["ship"]}
    assert cfg["launcher"] == by_key["CH901"]
    # Each LINK loadout owns its projectile. Standard launchers share AKD-20.
    common = report["cruise"]["entity"]
    linked = {c["unit"] for c in rows if specs[c["id"]].get("cruise_ground")
              and "LINK" in specs[c["id"]]["tags"]}
    assert len(linked) == 2
    assert {x["unit"] for x in cfg["ground"] if x["entity"] != common} == linked
    assert len({x["entity"] for x in cfg["ground"]}) == 1 + len(linked)
    assert {x["unit"] for x in cfg["ground"]} == {c["unit"] for c in rows if ROWS[c["id"]][2] in CRUISE or c["id"] in CRUISE_LOADOUTS}
    for launcher in cfg["ground"]:
        ammo = d.read(launcher["ammo"])
        assert cruise_sea_ranges(ammo).items() <= ammo.items()
        wm = body(d, dict(d.read(launcher["unit"])["Modules"])["WeaponManager"])
        primary = d.read(d.read(wm)["TurretDescriptorList"][0]["ref"])
        assert primary["AngleRotationMinPitch"] == cruise_min_pitch(d)
    for row in rows:
        sid, name, key = ROWS[row["id"]]
        assert row["serializer_id"] == sid and row["name"] == name
        spec = specs[row["id"]]
        u = d.read(row["unit"])
        assert u["MotherCountry"] == "CHI" and (any(u["MaxDeployableAmount"]) or row["armory_only"])
        assert any(u["ShowInMenu"])
        mods = dict(u["Modules"])
        if key == "CH901":
            launcher = d.read(appearance(d, mods["ApparenceModel"]))
            assert all(
                "XJU9_CHV_CHI" in d.read(d.read(p["ref"])["MeshDescriptor"]["ref"])["FileName"]
                for p in launcher["DepictionAlternatives"]
            )
            mods = dict(d.read(cfg["ch901"])["Modules"])
        art = d.read(appearance(d, mods["ApparenceModel"]))
        ops = [d.read(v["ref"]) for v in art.get("Operators", [])]
        if key in ("HQ17", "HQ17A", "PGZ09", "C625", "PGZ04", "HQ11", "JARI"):
            assert sum(op.get("OperatedBone") == "radar" for op in ops) == 1
        if key in TEL:
            (turn,) = [op for op in ops if op.get("OperatorId") == "tourelle1"]
            assert turn["MaxYAngle"] > 1.57 and not turn.get("MinYAngle", 0)
        if key == "Z99":
            wm = d.read(body(d, mods["WeaponManager"]))
            primary = d.read(wm["TurretDescriptorList"][0]["ref"])
            coax = d.read(primary["MountedWeaponDescriptorList"][2]["ref"])
            assert coax["EffectTag"] == "weapon_effet_tag5" and coax["SalvoStockIndex"] == 2
            assert d.read(coax["Ammunition"]["ref"])["AffichageMunitionParSalve"] * wm["Salves"][2] == 4400
        if key == "JARI":
            # The USV keeps only the donor's second turret. Its game tag,
            # the animated axis pair and the muzzle sockets must agree.
            wm = d.read(body(d, mods["WeaponManager"]))
            (gun,) = wm["TurretDescriptorList"]
            assert d.read(gun["ref"])["TagIndex"] == 2
            (operator,) = [op for op in ops if op.get("OperatorId", "").startswith("tourelle")]
            assert (operator["OperatorId"], operator["ZAxisNode"], operator["YAxisNode"]) == (
                "tourelle2", "Tourelle_02", "Axe_Canon_02"
            )
            assert row["equipment"][0]["label"] == "USV 30"
        if key in ("FPVR", "FPVFO"):
            assert row["armory_only"] and not u["MaxPacks"] and not any(u["MaxDeployableAmount"])
            assert {op.get("OperatedBone") for op in ops} == {f"Prop{n}" for n in range(1,5)}
        if key in HELICOPTERS:
            check_rotary(d, mods, art, key, key)
        if key in ("HQ12", "DF17"):
            check_carriage(d, mods, art, cache(key).read_bytes())
        elif "MissileCarriage" in mods and not spec.get("rotary") and not spec.get("air"):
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
            if key == "MI171":
                assert "/FIN/Helicos/" in path and path.split("/")[-1].startswith("MI_8T"), (name, path)
            else:
                assert "XJU9_" + key + "_CHI" in path, (name, path)
        if spec.get("air"):
            assert not any(d.cls(op["ref"]) == "TCosmeticHingeOperatorDesc" for op in art["Operators"])
            assert [
                d.read(op["ref"]).get("OperatedBone")
                for op in art["Operators"]
                if d.cls(op["ref"]) == "TCosmeticMvtCarouselOperatorDesc"
            ] == ["Prop" + str(i + 1) for i in range(PROPS.get(key, 0))]
            (part,) = [p for p in art["SubDepictions"] if d.read(p["ref"]).get("IdName") == "Landing Gear"]
            gear = d.read(d.read(part["ref"])["Depiction"]["ref"])
            assert d.read(gear["Selector"]["ref"])["PhysicalProperty"] == "InShowRoom"
            assert d.read(gear["DepictionAlternatives"][1]["ref"]) == {"SelectorId": "none"}
    for k in KEYS:
        check(spk, k.lower().encode())
    uid = report["c625"]["unit"]
    assert not any(d.read(uid)["ShowInMenu"])
    assert 1003 not in dict(d.read(report["c625"]["serializer"])["PactUnitIds"])
    assert {"ref": uid} not in d.read(report["c625"]["catalog"])["PlayableUnits"]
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
        if not spec.get("cruise_ground"):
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
            **cruise_sea_ranges(d.read(aid)),
            Arme=3,
            IsSubAmmunition=False,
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
        assert d.cls(tr["ref"]) == "TTurretTwoAxisDescriptor"
        e.patch(tr["ref"], AngleRotationMinPitch=cruise_min_pitch(d))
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
    assert len(cfg["ground"]) == 3 + len(CRUISE_LOADOUTS)
    assert len(cfg["vertical"]) == 3 and len(cfg["tel"]) == len(TEL)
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
    keys = ("minimum", "maximum", "speed", "delay")
    accuracy = ""
    if any("error_m" in p for p in cfg["ground"]):
        out.append("#define RD_GROUND_CRUISE_ACCURACY 1")
        keys += ("error_m",)
        accuracy = "double error_m; "
    out += [
        "struct GroundCruise { Guid unit,ammo,entity; double minimum,maximum,speed; unsigned delay; " + accuracy + "};",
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
            + ",".join(str(p[k]) for k in keys)
            + "},"
        )
    return out + ["};"]
