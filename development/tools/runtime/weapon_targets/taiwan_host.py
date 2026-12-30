"""Stage the RD0562 integration's custom Taiwan cards in Norway's base slot.

Run from development/tools/runtime. Keep retail entitlements, catalogue keys,
the campaign's ROC graphics and all strategic and tactical identifiers intact.
"""
import json
from pathlib import Path
import sys

from weapon_targets.balance_overlay import ACTIVE, Edat, LOC, MEMBER, META, NDF, briefings, taipei, ub
from weapon_targets.aps import APSEditor
from weapon_targets.kinmen_repair import write_checked
from weapon_targets.strait import _clean

from edat_create import create

HOST = "NOR"
UNITS = {"TUniteAuSolDescriptor", "TUniteDescriptor"}
ART = Path("116084/130278/ZZ_4.dat")
SA_LOG = {19769, 18857, 18928, 19605, 19746, 19787, 19785, 20329, 20501}


def migrate_metadata(meta):
    info = meta["strait"]
    tw = {c["unit"] for c in info["cards"] if c["code"].startswith("TW")}
    assert len(tw) == 94
    for c in info["cards"]:
        if c["unit"] in tw:
            assert c["nation"] in {"SA", HOST}
            c["nation"] = HOST
    rows = {}
    for k, group in info["rows"].items():
        if k.startswith(("SA/", HOST + "/")):
            assert set(group) <= tw | SA_LOG
            group = [i for i in group if i in tw]
            k = HOST + k[k.index("/"):]
        if group:
            assert k not in rows
            rows[k] = group
    assert {i for k, group in rows.items() if k.startswith(HOST + "/") for i in group} == tw
    info["rows"] = rows
    return tw


def migrate_units(data, meta, stock):
    e = APSEditor(data)
    d = e.db
    tw = migrate_metadata(meta)
    serial, = (i for i in range(len(d.o)) if d.cls(i) == "TShowRoomDeckSerializer")
    ids = {index: ref["ref"] for index, ref in d.read(serial)["OtanUnitIds"]}
    assert {ids[i] for i in range(1712, 1806)} == tw and ids[1813] == 170591
    tw.add(ids[1813])
    names = {d.read(i)["NameInMenuToken"] for i in tw}
    assert len(names) == len(tw)
    for i in tw:
        u = d.read(i)
        assert d.cls(i) in UNITS and u["MotherCountry"] in ("SA", HOST)
        assert d.read(u["TextureMotherCountryForInterface"]["ref"])["FileName"] == taipei.FLAGS["Normal"]
        assert not u.get("Nationalite")
        if u["MotherCountry"] != HOST:
            e.patch(i, MotherCountry=HOST)
    # Include retained type descriptors from earlier private copies. Requiring
    # a Taiwan-specific name token also excludes the retail SA type selectors.
    types = {i for i in range(len(stock.o), len(d.o)) if d.cls(i) == "TTypeUnitModuleDescriptor"
             and d.read(i).get("NameInMenuToken") in names}
    assert len(types) == 304
    for i in types:
        assert d.read(i)["MotherCountry"] in ("SA", HOST)
        if d.read(i)["MotherCountry"] != HOST:
            e.patch(i, MotherCountry=HOST)
    # Undo the integrated deck's price interleaving with paid SA logistics.
    # Only restore their retail parent field, not other balance adjustments.
    parents = {i: stock.read(i).get("UpgradeRequire") for i in SA_LOG}
    for k, group in meta["strait"]["rows"].items():
        if k.startswith(HOST + "/LOG/"):
            for j, i in enumerate(group):
                parents[i] = e.ref(group[j-1]) if j else None
    for i, parent in parents.items():
        if d.read(i).get("UpgradeRequire") == parent:
            continue
        if parent:
            e.patch(i, UpgradeRequire=parent)
        else:
            _clean(e, {i: {"UpgradeRequire"}})
    result, out = e.finish() if e.changes else (data, d)
    for i in e.changes:
        expected = dict(d.read(i))
        if i in types or i in tw:
            expected["MotherCountry"] = HOST
        if i in parents:
            if parents[i]:
                expected["UpgradeRequire"] = parents[i]
            else:
                expected.pop("UpgradeRequire", None)
        assert out.read(i) == expected, i
    assert d.o[serial] == out.o[serial]
    selectors = set()
    for i in range(len(out.o)):
        if out.cls(i) not in UNITS:
            continue
        u = out.read(i)
        host = u.get("MotherCountry")
        if host == "SA":
            assert i < len(stock.o) and stock.read(i)["MotherCountry"] == "SA"
            assert u.get("UpgradeRequire") == stock.read(i).get("UpgradeRequire")
        if "UpgradeRequire" in u:
            assert (u["UpgradeRequire"]["ref"] in tw) == (i in tw), i
        if i in tw:
            assert u["DescriptorId"] == d.read(i)["DescriptorId"] and host == HOST
            sel = out.read(dict(u["Modules"])["TypeUnit"]["ref"])
            selectors.add(sel["Default"]["ref"])
            for link in sel.get("Selection", []):
                desc = out.read(link["ref"]).get("Descriptor")
                if desc:
                    selectors.add(desc["ref"])
    assert len(selectors) == 189 and selectors <= types
    print("95 custom cards, 189 live type links, 304 private types, stable deck IDs")
    return result


def migrate_script(raw):
    b = ub.editor(raw)
    before = b.template
    changed = []
    for i in range(len(before.objects)):
        if before.read(i)[0].get("MotherCountry") != "SA":
            continue
        assert before.cls(i) == "TTypeUnitModuleDescriptor"
        b.objects[i] = ub.edit(b, i, {"MotherCountry": taipei.string(b, HOST)})
        changed.append(i)
    assert len(changed) in (0, 174)
    result = ub.emit(b) if changed else raw
    after = ub.editor(result).template
    count = 0
    for i in range(len(before.objects)):
        old = before.read(i)[0]
        new = after.read(i)[0]
        assert new == ({**old, "MotherCountry": HOST} if i in changed else old), i
        count += new.get("MotherCountry") == HOST
    assert count == 174
    print("174 strategic country selectors, all other campaign properties unchanged")
    return result


def flags(out):
    def archive(path, name):
        file = out / name
        file.write_bytes(Edat(path).get(taipei.PACK))
        return Edat(file)
    orig = archive(ub.PC / ART, "base.ppk")
    a = archive(ACTIVE / ART, "integrated.ppk")
    entries = {k: a.get(k) for k in a.entries}
    for branch, sa, host, roc in (("long", "sa", "norvege", "roc"), ("normal", "sa_flag", "nor_flag", "roc_flag")):
        def key(label):
            return rf"pc\texture\assets\2d\interface\common\flags\{branch}\{label}.tgv"
        assert entries[key(sa)] in (orig.get(key(sa)), entries[key(roc)])
        assert entries[key(host)] in (orig.get(key(host)), entries[key(roc)])
        assert entries[key(host)][8:16] == entries[key(roc)][8:16]
        entries[key(sa)] = orig.get(key(sa))
        entries[key(host)] = entries[key(roc)]
    create(out / "flags.ppk", entries, out / "integrated.ppk")
    check = Edat(out / "flags.ppk")
    assert check.entries.keys() == entries.keys()
    assert all(check.get(k) == v for k, v in entries.items())
    return (out / "flags.ppk").read_bytes()


def build(out):
    if not __debug__ or out.resolve().is_relative_to(ub.GAME.resolve()):
        raise ValueError("Use a separate build directory with validation enabled")
    out.mkdir(parents=True, exist_ok=True)
    unit = out / "unit"
    camp = out / "campaign" / ub.TIER
    unit.mkdir(exist_ok=True)
    camp.mkdir(parents=True, exist_ok=True)
    primary = Edat(NDF)
    meta = json.loads(META.read_bytes())
    stock = APSEditor(Edat(ub.PC / "131544/NDF_Win.dat").get(MEMBER)).db
    data = migrate_units(primary.get(MEMBER), meta, stock)
    assert migrate_units(data, meta, stock) == data
    write_checked(primary, unit / NDF.name, {MEMBER: data})
    (unit / META.name).write_text(json.dumps(meta, indent=2), encoding="utf8")
    current = ub.TARGET / ub.TIER
    live = Edat(current / NDF.name)
    key, = (k for k in live.entries if k.endswith(r"\campdyn_ub\ndfscripting.ndfbin"))
    script = migrate_script(live.get(key))
    gfx = taipei.pawn_exports(taipei.gameplay(data), script)
    if briefings.enabled(live.get(MEMBER)):
        gfx = briefings.register(gfx)
    write_checked(live, camp / NDF.name, {MEMBER: gfx, key: script})
    pack = flags(out)
    prior = Edat(ACTIVE / ART).get(taipei.PACK)
    for src, folder in ((ACTIVE / ART, unit), (current / ART.name, camp)):
        file = Edat(src)
        assert file.get(taipei.PACK) == prior
        write_checked(file, folder / ART.name, {taipei.PACK: pack})
    print("Paired NDF and flags staged", out)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
