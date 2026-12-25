"""Independent Chinese auxiliary and uncrewed deck pair. Model files are local inputs."""

from awacs.build_data import body
from weapon_targets.naval import preview_route, verify_route, CATEGORY as DECK

CHOICE = ["rd_orca_choice"]


def build(e, r, cfg, mods, company, cp, sel, make, marker, name):
    d, ref = e.db, e.ref
    cards = r["china"]["cards"]
    z20 = next(c for c in cards if c.get("rotary") == "Z20F")
    heli = z20["unit"]
    cannon = next(c for c in cards if c["name"] == "JARI-USV")["equipment"][0]["ammo"]

    def template(i):
        art = d.read(body(d, mods(i)["ApparenceModel"]))
        return d.read(art["Depiction"]["ref"])["DepictionTemplate"]["ref"]

    # Use the same real high, mid and low Toolkit selectors as the helicopter.
    source = d.read(template(heli))

    def assets(key, old):
        meshes = {}
        views = []
        for j, (view, donor) in enumerate(zip(old, source["DepictionAlternatives"], strict=True)):
            idx = d.read(donor["ref"])["MeshDescriptor"]["ref"]
            path = d.read(idx)["FileName"]
            assert "XJU9_Z20F_CHI" in path
            if idx not in meshes:
                meshes[idx] = cp(
                    idx, f"{key}/mesh/{j}", FileName=path.replace("XJU9_Z20F_CHI", f"XJU9_{key}_CHI")
                )
            views.append(cp(view["ref"], f"{key}/view/{j}", MeshDescriptor=meshes[idx]))
        assert len(meshes) == 3
        return next(iter(meshes.values())), views

    def vessel(key, title, attr, serial, year, hp):
        agi = key == "AGI815A"
        mesh, views = assets(key, [ref(i) for i in range(74415, 74421)])
        base = 20287
        m, cm = mods(base), mods(company(base))
        stations = (
            [(20287, 55531, 89763), (20292, 55582, 89675), (20292, 55583, 89675)]
            if agi
            else [(20287, 55531, cannon), (20287, 55532, 89764)]
        )
        turrets, actions, ops = [], [], [ref(58991)]
        for slot, (donor, turret, ammo) in enumerate(stations):
            tr = d.read(turret)
            tag = tr["TagIndex"]
            (mount,) = tr["MountedWeaponDescriptorList"]
            arm = d.read(mount["ref"])
            assert (not agi and slot == 0) or arm["Ammunition"] == ref(ammo)
            weapon = cp(
                mount["ref"],
                f"{key}/gun/{tag}",
                Ammunition=ref(ammo),
                SalvoStockIndex=slot,
                SalvoStockIndex_ForInterface=min(1, slot),
            )
            art = d.read(template(donor))
            (op,) = [a for a in art["Operators"] if d.read(a["ref"]).get("OperatorId") == f"tourelle{tag}"]
            (event,) = [a for a in art["Actions"] if a[0][0] == arm["EffectTag"]]
            changes = {}
            if not agi and slot == 1:
                # The fire-control solution can traverse. The closed launch
                # cells and their four release positions stay on the deck.
                changes.update(AngleRotationMax=6.2831853, NbFX=4)
                op = cp(op["ref"], key + "/fixed", MinYAngle=0.0, MaxYAngle=0.0, MinZAngle=0.0, MaxZAngle=0.0)
                actions.extend([[[*event[0][:2], str(i)], event[1]] for i in range(2, 5)])
            elif not slot:
                changes.update(AngleRotationBasePitch=0.0)
            elif agi:
                # Port and starboard swap after the source Y-axis conversion.
                changes.update(AngleRotationBase=-tr["AngleRotationBase"])
            turrets.append(cp(turret, f"{key}/station/{tag}", MountedWeaponDescriptorList=[weapon], **changes))
            ops.append(op)
            actions.append(event)

        def art(label, sub):
            dep = cp(
                55563,
                label + "/tpl",
                DepictionAlternatives=views,
                Operators=ops,
                SubDepictions=sub,
                Actions=actions,
            )
            return cp(30758, label + "/art", Depiction=cp(43659, label + "/dep", DepictionTemplate=dep))

        label = name(key + "/name", " " + title)
        stocks = [20, 20, 20] if agi else [25, 4]
        m.update(
            TypeUnit=sel(m["TypeUnit"], key + "/type", GenerateName=False, NameInMenuToken=label),
            Damage=sel(m["Damage"], key + "/damage", MaxDamages=float(hp), IsTargetableAsBoat=True),
            TurretSkeleton=cp(30727, key + "/skeleton", MeshDescriptor=mesh),
            WeaponManager=sel(
                m["WeaponManager"],
                key + "/weapons",
                TurretDescriptorList=turrets,
                Salves=stocks + [-1] * (29 - len(stocks)),
                SalvoIsMainSalvo=[agi, not agi, False, False],
            ),
            ApparenceModel=art(key, []),
        )
        cm["Label"] = sel(cm["Label"], key + "/label", CompanyName=label)
        fields = dict(
            AliasName=title,
            NameInMenuToken=label,
            ProductionYear=year,
            ProductionPrice=[attr["price"]] * 5,
            ShowInMenu=[True] * 5,
            MaxDeployableAmount=attr["available"],
            MaxPacks=1,
            TextureTransportForInterface=d.read(base)["TextureForInterface"],
        )
        if agi:
            m.pop("MissileCarriage")
            m["Halo"] = mods(128043)["Halo"]
            m["ScannerConfiguration"] = sel(
                m["ScannerConfiguration"], key + "/sensor", OpticalStrength=220.0, OpticalStrengthAltitude=120.0
            )
            return make(base, key, m, cm, serial, **fields)["ref"]
        con = cp(55536, key + "/vls", MeshDescriptor=mesh, WeaponInfos=[cp(74367, key + "/cells", Count=4)])
        m["MissileCarriage"] = sel(m["MissileCarriage"], key + "/rack", Connoisseur=con)
        slot = mods(20290)["Transporter"]
        sailing = dict(m, Transporter=sel(slot, key + "/slot", Categories=DECK))
        co = dict(
            cm,
            TransporterCompany=sel(
                mods(company(20290))["TransporterCompany"], key + "/load", LoadRadius=26000.0
            ),
            Label=sel(
                mods(company(base))["Label"], key + "/active_label", CompanyName=label, IsTransporter=True
            ),
            ModernWarfareOrderable=sel(
                cm["ModernWarfareOrderable"],
                key + "/orders",
                CanUnloadFromTransport=True,
                CanLoadUnit=True,
                CanMerge=False,
            ),
        )
        ship = make(base, key + "_Sea", sailing, co, **fields)["ref"]
        r["chi46"]["vertical"].append(ship)
        option, flyer, parked, badge = aviation(attr, sailing, cm, slot)
        m.update(
            Transportable=cp(
                22559,
                key + "/choice",
                Categories=CHOICE,
                TransportListAvailableForSpawn=[option],
                TransportedTexture=badge,
            ),
            ApparenceModel=art(
                key + "/show", [cp(74519, key + "/preview", Anchor="HeliSpot", Depiction=parked)]
            ),
        )
        main = make(base, key, m, cm, serial, **fields)["ref"]
        return dict(
            main=main,
            option=option["ref"],
            ship=ship,
            heli=flyer,
            parked=marker("OrcaParked", parked),
            cannon=cannon,
            asm=z20["equipment"][0]["ammo"],
        )

    def aviation(attr, sailing, cm, slot):
        hm, hc = mods(heli), mods(company(heli))
        badge = d.read(body(d, hc["Label"]))["RTSTexture"]
        label = name("vt/title", " ORCA UAV")
        mesh, views = assets("ORCAVT", source["DepictionAlternatives"])
        con = d.read(body(d, hm["MissileCarriage"]))["Connoisseur"]
        stock = cp(con["ref"], "vt/stores", MeshDescriptor=mesh)
        (generator,) = source["SubDepictionGenerators"]
        gen = cp(generator["ref"], "vt/gen", MissileCarriageConnoisseur=stock)
        rotors = [cp(100172 + i, f"vt/rotor/{i}", NbBlade=n) for i, n in enumerate([4, 2])]
        pack = cp(74534, "vt/motion", RotorPack=cp(89837, "vt/pack", ListeRotor=rotors))
        ops = [pack if d.read(op["ref"]).get("OperatorId") == "Rotors" else op for op in source["Operators"]]
        assert pack in ops
        tpl = cp(
            template(heli),
            "vt/template",
            DepictionAlternatives=views,
            Operators=ops,
            SubDepictionGenerators=[gen],
            SubDepictions=[],
        )
        parked = cp(89825, "vt/parked", DepictionAlternatives=views[:3] + [ref(100742)], Operators=[ref(58991)])
        wm = d.read(body(d, hm["WeaponManager"]))
        (turret,) = wm["TurretDescriptorList"]
        arms = [
            a
            for a in d.read(turret["ref"])["MountedWeaponDescriptorList"]
            if d.read(a["ref"])["Ammunition"] == ref(z20["equipment"][0]["ammo"])
        ]
        assert len(arms) == 1
        tr = cp(turret["ref"], "vt/turret", MountedWeaponDescriptorList=arms)
        hm.update(
            TypeUnit=sel(hm["TypeUnit"], "vt/type", NameInMenuToken=label, GenerateName=False),
            Damage=sel(hm["Damage"], "vt/hp", MaxDamages=3.0),
            WeaponManager=sel(hm["WeaponManager"], "vt/wm", TurretDescriptorList=[tr], Salves=[1] + [-1] * 28),
            ApparenceModel=cp(32229, "vt/model", Depiction=cp(45126, "vt/dep", DepictionTemplate=tpl)),
            MissileCarriage=sel(hm["MissileCarriage"], "vt/rack", Connoisseur=stock),
            Transportable=cp(
                22559, "vt/slot", Categories=DECK, TransportListAvailableForSpawn=[], TransportedTexture=badge
            ),
        )
        hc.update(
            Label=sel(hc["Label"], "vt/label", CompanyName=label),
            UnitListCompany=cp(74508, "vt/single", NbUniteInCompagnieMax=1),
            ModernWarfareOrderable=sel(
                hc["ModernWarfareOrderable"], "vt/load", CanLoadIntoTransport=True, CanMerge=False
            ),
        )
        price = [attr["heli_price"]] * 5
        live = make(heli, "ORCAVT", hm, hc, NameInMenuToken=label, AliasName="ORCA UAV", ProductionPrice=price)
        menu = dict(hm)
        menu.pop("Transportable")
        preview_route(menu, sailing)
        menu.update(
            Transporter=sel(slot, "vt/choice", Categories=CHOICE),
            ApparenceModel=cp(34313, "vt/hidden", Selection=[ref(34410)], Default=hm["ApparenceModel"]),
        )
        option = make(
            heli,
            "ORCAVT_Option",
            menu,
            dict(hc, Label=cm["Label"]),
            1270,
            Factory=12,
            UnitMovingType=9,
            ProductionPrice=price,
            NameInMenuToken=name("vt/option", "ORCA UAV [DECK]"),
            AliasName="ORCA UAV",
            ShowInMenu=[False, True, True, True, True],
            TextureTransportForInterface=d.read(heli)["TextureForInterface"],
            MaxDeployableAmount=attr["available"],
        )
        return option, live["ref"], parked, badge

    agi = cfg["agi815"]
    unit = vessel("AGI815A", "TYPE 815A", agi, 1268, 2017, 140)
    orca = vessel("ORCA", "ORCA", cfg["orca"], 1269, 2024, 55)
    return dict(agi815=dict(unit=unit, **agi), orca=orca)


def verify(d, r, cfg):
    rows = r["landing"]
    info = rows["orca"]
    verify_route(d, info)
    agi = rows["agi815"]["unit"]
    registrations = dict(d.read(r["c625"]["serializer"])["PactUnitIds"])
    catalog = d.read(r["c625"]["catalog"])["PlayableUnits"]
    assert [c["unit"] for c in rows["cards"] if 1268 <= c["serializer_id"] <= 1270] == [agi, info["main"], info["option"]]
    for n, i in enumerate((agi, info["main"], info["option"]), 1268):
        assert registrations[n] == {"ref": i} and registrations[n] in catalog
        assert d.read(i)["Factory"] == 12 and d.read(i)["UnitMovingType"] == 9

    def mods(i):
        return dict(d.read(i)["Modules"])

    def mod(i, label):
        return d.read(body(d, mods(i)[label]))

    def company(i):
        return mod(i, "CompanyUnit")["CompanyDescriptor"]["ref"]

    def tpl(i):
        dep = mod(i, "ApparenceModel")["Depiction"]["ref"]
        return d.read(d.read(dep)["DepictionTemplate"]["ref"])

    def inventory(uid, weapon, count):
        rack = d.read(mod(uid, "MissileCarriage")["Connoisseur"]["ref"])
        (row,) = rack["WeaponInfos"]
        desc = d.read(row["ref"])
        assert desc["WeaponIndex"] == weapon and desc["Count"] == count
        assert rack["MeshDescriptor"] == d.read(tpl(uid)["DepictionAlternatives"][0]["ref"])["MeshDescriptor"]

    ship, main, option, heli, parked = (info[k] for k in ["ship", "main", "option", "heli", "parked"])
    assert ship in r["chi46"]["vertical"]
    assert mod(agi, "Halo") == mod(128043, "Halo") and "MissileCarriage" not in mods(agi)
    assert rows["agi815"] == dict(unit=agi, **cfg["agi815"])
    assert mod(ship, "Transporter")["Categories"] == mod(heli, "Transportable")["Categories"] == DECK
    assert mod(main, "Transportable")["Categories"] == mod(option, "Transporter")["Categories"] == CHOICE
    assert mod(main, "Transportable")["TransportListAvailableForSpawn"] == [{"ref": option}]
    assert "Transporter" not in mods(main) and "Transportable" not in mods(option)
    assert "TransporterCompany" not in mods(company(main)) and "TransporterCompany" in mods(company(ship))
    assert mod(company(ship), "ModernWarfareOrderable")["CanUnloadFromTransport"]
    assert mod(company(heli), "ModernWarfareOrderable")["CanLoadIntoTransport"]
    assert mod(company(heli), "UnitListCompany")["NbUniteInCompagnieMax"] == 1
    for uid in [heli, option]:
        assert d.read(uid)["ProductionPrice"] == [cfg["orca"]["heli_price"]] * 5
    for i in (agi, ship, main, heli, parked):
        view = tpl(i)
        key = "ORCAVT" if i in (heli, parked) else "AGI815A" if i == agi else "ORCA"
        paths = [
            d.read(d.read(a["ref"])["MeshDescriptor"]["ref"])["FileName"]
            for a in view["DepictionAlternatives"][:3]
        ]
        assert len(set(paths)) == 3 and all("XJU9_" + key + "_CHI" in path for path in paths)
        if i != main:
            assert not view.get("SubDepictions")
        if i in (heli, parked):
            continue
        assert (
            mod(i, "TurretSkeleton")["MeshDescriptor"]
            == d.read(view["DepictionAlternatives"][0]["ref"])["MeshDescriptor"]
        )
        wm = mod(i, "WeaponManager")
        expected = [89763, 89675, 89675] if i == agi else [info["cannon"], 89764]
        mounts = [d.read(tr["ref"]) for tr in wm["TurretDescriptorList"]]
        assert [a["TagIndex"] for a in mounts] == ([1, 2, 4] if i == agi else [1, 2])
        assert wm["Salves"] == ([20] * 3 + [-1] * 26 if i == agi else [25, 4] + [-1] * 27)
        assert d.read(i)["ProductionPrice"] == [cfg["agi815" if i == agi else "orca"]["price"]] * 5
        for j, t in enumerate(mounts):
            (item,) = t["MountedWeaponDescriptorList"]
            arm = d.read(item["ref"])
            assert arm.get("SalvoStockIndex", 0) == j and arm["Ammunition"]["ref"] == expected[j]
            if i == agi:
                assert d.read(expected[j])["PorteeMaximaleProjectile"] > 0
                if j:
                    assert (t["AngleRotationBase"] > 0) == (j == 1)
            op = d.read(view["Operators"][j + 1]["ref"])
            assert op["ZAxisNode"] == f"Tourelle_{t['TagIndex']:02}"
            assert sum(a[0][0] == arm["EffectTag"] for a in view["Actions"]) == t["NbFX"]
        if i != agi:
            inventory(i, 2, 4)
            assert not view.get("SubDepictionGenerators")
    (parked_part,) = tpl(main)["SubDepictions"]
    assert d.read(parked_part["ref"])["Anchor"] == "HeliSpot"
    assert not tpl(parked).get("SubDepictionGenerators") and tpl(parked)["Operators"] == [{"ref": 58991}]
    inventory(heli, 1, 2)
    from weapon_targets.china import check_carriage
    from weapon_targets.chi_visuals import cache

    flight = tpl(heli)
    check_carriage(d, mods(heli), flight, cache("ORCAVT").read_bytes())
    hull = cache("ORCA").read_bytes()
    for p in [b"HeliSpot", *(f"AA_1_{j}".encode() for j in range(1, 5))]:
        assert p in hull and (p == b"HeliSpot" or p + b"_geometry" not in hull)
    (generator,) = flight["SubDepictionGenerators"]
    gen = d.read(generator["ref"])
    assert gen["MissileCarriageConnoisseur"] == mod(heli, "MissileCarriage")["Connoisseur"]
    assert [(d.read(a["ref"])["WeaponIndex"], d.read(a["ref"])["MissileIndex"]) for a in gen["Missiles"]] == [
        (1, 1),
        (1, 2),
    ]
    (pack,) = [
        d.read(op["ref"])["RotorPack"]
        for op in flight["Operators"]
        if d.read(op["ref"]).get("OperatorId") == "Rotors"
    ]
    assert [d.read(v["ref"])["NbBlade"] for v in d.read(pack["ref"])["ListeRotor"]] == [4, 2]
    wm = mod(heli, "WeaponManager")
    (tr,) = wm["TurretDescriptorList"]
    (arm,) = d.read(tr["ref"])["MountedWeaponDescriptorList"]
    assert d.read(arm["ref"])["Ammunition"] == {"ref": info["asm"]}
    mun = d.read(info["asm"])
    assert wm["Salves"] == [1] + [-1] * 28 and mun["NbTirParSalves"] == 2 and mun["PorteeMaximaleBateaux"] > 0
    print("PASS: 815A CIWS & EW, ORCA single deck + 4 closed cells, 2 independent YJ-7 stations and rotor rig")
