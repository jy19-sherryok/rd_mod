"""Private campaign cards, US landing craft and dedicated aircraft appearances."""
from awacs.build_data import body
from weapon_targets.naval import preview_route, verify_route

# Serializer, code, card name, donor, nation reference, points, year, rank bins, ECM
SUPPORT = [
    (1281, "CBRN", "MENGSHI CBRN", 139629, 139629, 35, 2020, [0, 6, 4, 0, 0], None),
    (1282, "AOR903", "TYPE 903A", 159962, 139408, 140, 2015, [0, 2, 0, 0, 0], None),
    (1283, "YY20", "YY-20", 155992, 135290, 115, 2022, [0, 2, 0, 0, 0], None),
    (1810, "JP-LCAC", "LCAC JMSDF", 152735, 20265, 70, 1998, [0, 4, 2, 0, 0], None),
    (1811, "TYPE12", "TYPE 12 SSM", 152467, 20074, 155, 2012, [0, 2, 1, 0, 0], None),
    (1812, "JP-AAV7", "AAV7 JGSDF", 152007, 20021, 15, 2018, [20, 16, 12, 8, 6], None),
    (1813, "ROC-LCU", "ROC LCU", 152779, 159654, 50, 2012, [0, 4, 2, 0, 0], None),
    (1814, "M777", "M777A2", 148168, 148168, 75, 2007, [0, 4, 0, 2, 0], None),
    (1815, "F15SE", "F-15SE STRIKE", 150866, 150866, 200, 2030, [0, 1, 0, 1, 0], -.5),
    (1816, "F47CAP", "F-47 CAP", 149196, 149196, 250, 2030, [0, 0, 0, 1, 0], -.7),
    (1817, "E7A", "E-7A", 155113, 155113, 190, 2030, [0, 0, 1, 0, 0], -.2),
    (1818, "B21", "B-21 RAIDER", 151124, 151124, 330, 2030, [0, 1, 0, 0, 0], -.6),
    (1819, "T-AO", "JOHN LEWIS", 159962, 151715, 145, 2022, [0, 2, 0, 0, 0], None),
]
# Existing US196 and MH-60R. Only the menu option and live hull/aircraft need new identities.
SAN, SEAHAWK, LCM = 156029, 155284, 20269
LANDING = [(1821, "M1A1HC", 19389), (1822, "M2A4", 147664), (1823, "LAV-25A2", 155722)]


SOF = (153276, 153224, 153172, 153328)


def extend(e, r, mods, company, cp, sel, make, marker, name):
    d, ref = e.db, e.ref
    info = r["landing"]
    assert all(d.read(i)["AliasName"] == s for i, s in ((SAN, "SAN ANTONIO"), (SEAHAWK, "MH-60R")))
    index = info["support"] = {}

    def rename(i, code, label, country):
        modules, cm = mods(i), mods(company(i))
        params = dict(MotherCountry=country, NameInMenuToken=label)
        source = modules["TypeUnit"]
        choices = []
        for j, entry in enumerate(d.read(source["ref"]).get("Selection", [])):
            target = d.read(entry["ref"]).get("Descriptor")
            if target:
                linked = cp(target["ref"], f"{code}/style{j}", **params)
                entry = cp(entry["ref"], f"{code}/select{j}", Descriptor=linked)
            choices.append(entry)
        modules["TypeUnit"] = sel(source, code+"/type", GenerateName=False, **params)
        if choices:
            e.patch(modules["TypeUnit"]["ref"], Selection=choices)
        cm["Label"] = sel(cm["Label"], code+"/label", CompanyName=label)
        return modules, cm

    for sid, code, text, donor, nation, price, year, ranks, ecm in SUPPORT:
        target = d.read(nation)
        tok = name(code+"/name", " "+text)
        m, cm = rename(donor, code, tok, target["MotherCountry"])
        args = dict(NameInMenuToken=tok, AliasName=text, MotherCountry=target["MotherCountry"],
                    TextureMotherCountryForInterface=target["TextureMotherCountryForInterface"],
                    Nationalite=int(target["MotherCountry"] == "CHI"), MaxPacks=1,
                    ProductionPrice=[price]*5, ProductionYear=year, MaxDeployableAmount=ranks)
        if ecm is not None:
            args["HitRollECMModifier"] = ecm
        if code in ("TYPE12", "M777"):
            args["UnitMovingType"] = d.read(154440)["UnitMovingType"]
            # Treat movement as towing. The deployed battery has no tank armour.
            m["MouvementHandler"] = mods(154440)["MouvementHandler"]
        if code == "M777":
            m["Damage"] = mods(154440)["Damage"]
        if code == "JP-AAV7":
            args["TextureTransportForInterface"] = d.read(donor)["TextureForInterface"]
        index[code] = make(donor, "Support_"+code.replace("-", "_"), m, cm, sid, **args)["ref"]

    # Keep the four original choices on the Japanese line squad.
    jm = mods(19145)
    old = jm["Transportable"]["ref"]
    opts = d.read(old)["TransportListAvailableForSpawn"]
    jm["Transportable"] = cp(old, "jsdf/choices", TransportListAvailableForSpawn=opts+[ref(index["JP-AAV7"])])
    e.patch(19145, Modules=list(jm.items()))

    live, cm = mods(SAN), mods(company(SAN))
    live["Transporter"] = mods(info["ship"])["Transporter"]
    cm["TransporterCompany"] = mods(company(info["ship"]))["TransporterCompany"]
    cm["UnitListCompany"] = mods(company(info["ship"]))["UnitListCompany"]
    cm["ModernWarfareOrderable"] = mods(company(info["ship"]))["ModernWarfareOrderable"]
    ship = make(SAN, "SanAntonio_Sea", live, cm)
    hm, hc = mods(SEAHAWK), mods(company(SEAHAWK))
    heli = make(SEAHAWK, "SanAntonio_Rider", hm, hc)
    badge = d.read(body(d, hc["Label"]))["RTSTexture"]
    menu = mods(SEAHAWK)
    preview_route(menu, live)
    menu.pop("Transportable")
    choice = ["rd_san_choice"]
    menu.update(Transporter=sel(live["Transporter"], "san/choice", Categories=choice),
                ApparenceModel=cp(34313, "san/hidden", Selection=[ref(34410)], Default=hm["ApparenceModel"]))
    opt = make(SEAHAWK, "SanAntonio_Option", menu, dict(hc, Label=cm["Label"]), 1820,
               Factory=12, UnitMovingType=9, NameInMenuToken=name("san/option", " 2x MH-60R [DECK]"),
               ProductionPrice=[2*d.read(SEAHAWK)["ProductionPrice"][0]]*5,
               TextureTransportForInterface=d.read(SEAHAWK)["TextureForInterface"],
               MaxDeployableAmount=d.read(SAN)["MaxDeployableAmount"], ShowInMenu=[False, True, True, True, True])
    main = mods(SAN)
    main["Transportable"] = cp(22559, "san/slot", Categories=choice,
                               TransportListAvailableForSpawn=[opt], TransportedTexture=badge)
    e.patch(SAN, Modules=list(main.items()), TextureTransportForInterface=d.read(SAN)["TextureForInterface"])
    parked = next(x["parked"] for x in r["naval"]["visitors"] if x["heli"] == SEAHAWK)
    info["san"] = dict(main=SAN, ship=ship["ref"], heli=heli["ref"], option=opt["ref"], parked=parked)
    info["lcm"] = LCM
    info["lcm_fare"] = d.read(LCM)["ProductionPrice"][0]
    for key, i in [("us_barge", LCM), ("us_swimmer", LANDING[-1][2])]:
        app = d.read(body(d, mods(i)["ApparenceModel"]))
        tpl = d.read(d.read(app["Depiction"]["ref"])["DepictionTemplate"]["ref"])
        views = tpl["DepictionAlternatives"][:3]+[ref(100742)]
        info[key] = marker(key, cp(89825, key+"/view", DepictionAlternatives=views, Operators=[ref(58991)]))
    info["us_tickets"] = []
    for sid, text, i in LANDING:
        key = "USLanding"+str(sid)
        label = name(key+"/title", " "+text+" [Landing]")
        m, cm = rename(i, key, label, "US")
        swim = d.read(i)["UnitMovingType"] in (7, 8)
        m.pop("Transporter", None)
        cm.pop("TransporterCompany", None)
        cm["Label"] = sel(mods(company(i))["Label"], key+"/buy", CompanyName=label, IsTransporter=False)
        m["Transportable"] = cp(m["Transportable"]["ref"], key+"/load",
                                Categories=["barge"] if swim else ["infanterie", "barge"],
                                TransportListAvailableForSpawn=[] if swim else [ref(LCM)])
        src = d.read(i)
        card = make(i, key, m, cm, sid, Factory=12, MaxPacks=1, NameInMenuToken=label,
                    AliasName=text+" [Landing]", ShowInMenu=[True]*5)
        info["us_tickets"].append(dict(unit=card["ref"], donor=i, name=text, priority=sid-1821,
            amphibious=swim, helicopter=False, tank=False, water=None, wreck=None,
            price=src["ProductionPrice"][0]+(0 if swim else info["lcm_fare"])))


    label = name("mhx/name", " MH-X SILENT HAWK")
    m, cm = rename(152602, "mhx", label, "US")
    hawk = make(152602, "MHX", m, cm, 1824, NameInMenuToken=label,
                AliasName="MH-X SILENT HAWK", HitRollECMModifier=-.4, ProductionYear=2011,
                ProductionPrice=[55]*5, MaxPacks=2, MaxDeployableAmount=[10, 8, 6, 4, 3])
    index["MHX"] = hawk["ref"]
    for i in SOF:
        squad = mods(i)
        old = squad["Transportable"]["ref"]
        opts = d.read(old)["TransportListAvailableForSpawn"]
        assert ref(152602) in opts
        squad["Transportable"] = cp(old, f"mhx/{i}", TransportListAvailableForSpawn=opts+[hawk])
        e.patch(i, Modules=list(squad.items()))


def verify(d, info):
    def mod(i, k):
        return d.read(body(d, dict(d.read(i)["Modules"])[k]))
    verify_route(d, info["san"])
    pair = info["san"]
    assert mod(SAN, "Transportable")["TransportListAvailableForSpawn"] == [{"ref":pair["option"]}]
    assert mod(pair["ship"], "Transporter")["Categories"] == mod(pair["heli"], "Transportable")["Categories"]
    assert mod(pair["ship"], "ApparenceModel") == mod(SAN, "ApparenceModel")
    assert d.read(pair["option"])["ProductionPrice"] == [2*d.read(SEAHAWK)["ProductionPrice"][0]]*5
    for rec in info["us_tickets"]:
        opts = mod(rec["unit"], "Transportable").get("TransportListAvailableForSpawn", [])
        assert opts == ([] if rec["amphibious"] else [{"ref":LCM}])
        assert "barge" in mod(rec["donor"], "Transportable")["Categories"]
    for _, code, text, _, nat, price, _, ranks, _ in SUPPORT:
        i = info["support"][code]
        u = d.read(i)
        assert u["MotherCountry"] == mod(i, "TypeUnit")["MotherCountry"] == d.read(nat)["MotherCountry"]
        assert u["ProductionPrice"] == [price]*5 and u["MaxDeployableAmount"] == ranks and u["AliasName"] == text
        assert "UpgradeRequire" not in u
    assert {"ref":info["support"]["JP-AAV7"]} in mod(19145, "Transportable")["TransportListAvailableForSpawn"]
    for i in SOF:
        options = mod(i, "Transportable")["TransportListAvailableForSpawn"]
        assert {"ref":152602} in options and {"ref":info["support"]["MHX"]} in options

AIR = {"B21": "B21", "F47CAP": "F47", "MHX": "MHX"}


def appearances(e, info):
    """Keep inventory IDs stable by appending private visuals after all purchases."""
    from weapon_targets.landing import mesh_path
    d = e.db
    for code, key in AIR.items():
        def own(i, suffix, **fields):
            return e.ref(e.patch(e.clone(i, "campaign/"+key+"/"+suffix), **fields))

        uid = info["support"][code]
        modules = dict(d.read(uid)["Modules"])
        app = body(d, modules["ApparenceModel"])
        dep = d.read(app)["Depiction"]["ref"]
        tpl = d.read(dep)["DepictionTemplate"]["ref"]
        old = d.read(tpl)
        meshes = [own(89780, "mesh"+str(j), FileName=mesh_path(key, j)) for j in range(3)]
        views = [own(v["ref"], "lod"+str(j), MeshDescriptor=meshes[j % 3])
                 for j, v in enumerate(old["DepictionAlternatives"])]
        fields = dict(DepictionAlternatives=views)
        if key != "MHX":
            leg, runway = (v["ref"] for v in old["SubDepictions"])
            assert d.read(leg)["IdName"] == "Landing Gear"
            sel = d.read(leg)["Depiction"]["ref"]
            show, hide = d.read(sel)["DepictionAlternatives"]
            gear = own(89780, "gear", FileName=mesh_path("LG"+key))
            display = own(show["ref"], "show", MeshDescriptor=gear)
            branch = own(sel, "conditional", DepictionAlternatives=[display, hide])
            fields["SubDepictions"] = [own(leg, "wheels", Depiction=branch),
                                       own(runway, "runway", Anchor="Runway_"+key)]
        else:
            visibility = modules["Visibility"]
            modules["Visibility"] = e.ref(e.selector(visibility["ref"], "campaign/mhx/stealth",
                                                      UnitStealthBonus=2.5)[0]) if d.cls(visibility["ref"]) == "TModuleSelector" else own(
                visibility["ref"], "stealth", UnitStealthBonus=2.5)
            assert not old.get("SubDepictions")
            ops = old["Operators"]
            tail = own(100173, "tail", NbBlade=5)
            pack = own(89837, "pack", ListeRotor=[e.ref(100172), tail])
            fields["Operators"] = ops[:-1]+[own(74534, "rotors", RotorPack=pack)]
        art = own(tpl, "template", **fields)
        modules["ApparenceModel"] = own(app, "model", Depiction=own(dep, "depiction", DepictionTemplate=art))
        e.patch(uid, Modules=list(modules.items()))


def verify_air(d, info):
    from weapon_targets.landing import mesh_path
    from weapon_targets.apron import gear_file, stands
    from weapon_targets.c625 import appearance

    anchors = stands(d)
    for code, key in AIR.items():
        mods = dict(d.read(info["support"][code])["Modules"])
        tid = appearance(d, mods["ApparenceModel"])
        t = d.read(tid)
        paths = [d.read(d.read(v["ref"])["MeshDescriptor"]["ref"])["FileName"]
                 for v in t["DepictionAlternatives"]]
        assert paths == [mesh_path(key, j) for j in range(3)] * 2
        children = [d.read(v["ref"]) for v in t.get("SubDepictions", [])]
        if key == "MHX":
            assert not children and d.read(body(d, mods["Visibility"]))["UnitStealthBonus"] == 2.5
            pack = d.read(t["Operators"][-1]["ref"])["RotorPack"]
            assert [d.read(v["ref"])["NbBlade"] for v in d.read(pack["ref"])["ListeRotor"]] == [5, 5]
        else:
            wheels, runway = children
            assert runway["Anchor"] == anchors[tid]
            assert gear_file(d, tid) == mesh_path("LG"+key).lower()
            layer = d.read(wheels["Depiction"]["ref"])
            assert d.read(layer["Selector"]["ref"])["PhysicalProperty"] == "InShowRoom"
            assert d.read(layer["DepictionAlternatives"][1]["ref"]) == {"SelectorId":"none"}
