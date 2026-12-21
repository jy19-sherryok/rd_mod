"""Use a shared physical landing category without adding any deck purchase options."""
from awacs.build_data import body
from weapon_targets.aps import APSEditor
from weapon_targets.naval import CATEGORY


def singles(db, report):
    for entry in db.read(report["c625"]["catalog"])["PlayableUnits"]:
        uid = entry["ref"]
        unit = db.read(uid)
        modules = dict(unit.get("Modules", []))
        if (unit.get("Factory") == 12 and unit.get("UnitMovingType") == 6
                and "HeliApparence" in modules and "AttacheAeroport" not in modules):
            yield uid


def apply(packed, report):
    e = APSEditor(packed)
    db, ref = e.db, e.ref
    def modules(i):
        return dict(db.read(i)["Modules"])
    def module(m, key):
        return db.read(body(db, m[key]))
    def copy(i, key, **fields):
        return ref(e.patch(e.clone(i, prefix + key), **fields))

    rows = []
    changed = set()
    marker = report["naval"]["parked"]
    for uid in sorted(singles(db, report)):
        prefix = "visitor/" + db.read(uid)["DescriptorId"] + "/"
        m = modules(uid)
        co = module(m, "CompanyUnit")["CompanyDescriptor"]["ref"]
        assert co not in changed and "Transportable" not in m
        if "Transporter" in m:
            # Native helicopter passenger categories stay on the carrier. The
            # separate ship-rider category never offers a purchase on a ship.
            assert uid in {c['unit'] for c in report.get('strait',{}).get('cards',[]) if c['branch']=='NAV'}
            assert not set(module(m, "Transporter")["Categories"]).intersection(CATEGORY)
        cm = modules(co)
        # The native alignment query addresses one rider company at a time.
        cm["UnitListCompany"] = copy(cm["UnitListCompany"]["ref"], "single", NbUniteInCompagnieMax=1)
        cm["ModernWarfareOrderable"] = ref(e.selector(
            cm["ModernWarfareOrderable"]["ref"], prefix + "orders",
            CanLoadIntoTransport=True, CanMerge=False)[0])
        m["Transportable"] = copy(22559, "cargo", Categories=CATEGORY, TransportListAvailableForSpawn=[],
                                  TransportedTexture=module(cm, "Label")["RTSTexture"])
        e.patch(uid, Modules=list(m.items()))
        e.patch(co, Modules=list(cm.items()))
        changed.update((uid, co))

        # Native aircraft remain the sole health, fuel and weapons owner. Reuse
        # only the actual visitor's three intact views for the inert deck marker.
        dep = module(m, "ApparenceModel")["Depiction"]["ref"]
        template = db.read(db.read(dep)["DepictionTemplate"]["ref"])
        lods = template["DepictionAlternatives"][:3]
        assert [db.read(x["ref"])["SelectorId"] for x in lods] == ["high", "mid", "low"]
        view = copy(89825, "lod", DepictionAlternatives=lods + [ref(100742)], Operators=[ref(58991)])
        app = copy(31397, "art", PickableObject=False, Depiction=copy(44294, "view", DepictionTemplate=view))
        marker_modules = dict(modules(marker), ApparenceModel=app)
        key = "Marker_RD_Visitor_" + str(uid)
        parked = copy(marker, "marker", Modules=list(marker_modules.items()),
                      ClassNameForDebug=key, _ShortDatabaseName="Descriptor_" + key)
        rows.append(dict(heli=uid, parked=parked["ref"]))
    return e.finish(), rows, changed


def header(rows, guid):
    lines = ["struct Visitor { Guid heli,parked; };",
             "inline const std::array<Visitor," + str(len(rows)) + "> naval_visitors{{"]
    lines.extend("    Visitor{" + guid(r["heli"]) + "," + guid(r["parked"]) + "}," for r in rows)
    return lines + ["}};"]


def verify(before, after, report, stage):
    (rebuilt, db), rows, changed = apply(before, report)
    assert rebuilt == after and rows == report["naval"]["visitors"]
    assert {r["heli"] for r in rows} == set(singles(db, report))
    wh = (stage / "weapon_targets_data.h").read_text()
    def guid(i):
        return "{{" + ",".join(map(str, bytes.fromhex(db.read(i)["DescriptorId"]))) + "}}"
    assert "\n".join(header(rows, guid)) in wh
    def module(i, key):
        return db.read(body(db, dict(db.read(i)["Modules"])[key]))
    def art(i):
        view = module(i, "ApparenceModel")["Depiction"]["ref"]
        return db.read(db.read(view)["DepictionTemplate"]["ref"])
    pairs = [report["naval"], report["landing"], report["landing"]["orca"]]
    active = rows + pairs
    assert len({x["parked"] for x in active}) == len(active)
    for pair in pairs:
        assert module(pair["ship"], "Transporter")["Categories"] == CATEGORY
        menu = module(pair["main"], "Transportable")
        assert menu["TransportListAvailableForSpawn"] == [{"ref": pair["option"]}]
        assert not set(menu["Categories"]).intersection(CATEGORY)
    for row in active:
        uid = row["heli"]
        rider = module(uid, "Transportable")
        assert rider["Categories"] == CATEGORY and not rider["TransportListAvailableForSpawn"]
        co = module(uid, "CompanyUnit")["CompanyDescriptor"]["ref"]
        order = module(co, "ModernWarfareOrderable")
        assert order["CanLoadIntoTransport"] and not order.get("CanMerge")
        assert module(co, "UnitListCompany")["NbUniteInCompagnieMax"] == 1
        if row in rows:
            assert art(uid)["DepictionAlternatives"][:3] == art(row["parked"])["DepictionAlternatives"][:3]
            assert not module(row["parked"], "ApparenceModel")["PickableObject"]
    print("PASS: independent naval purchases and deck visitors", len(pairs), "x", len(active))
    return changed
