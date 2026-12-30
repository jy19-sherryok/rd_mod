"""Independent read-only roster check. Run under python -B, never -O."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
import sys

if not __debug__:
    raise RuntimeError("Assertions are required")
ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "campaign/tools"), str(ROOT / "development/tools/runtime")]
import business as ub
import taipei as tp
from korea_guide import imports
from weapon_targets.aps import APSEditor

UNLOCK = r"pc\ndf\patchable\unlockablecontent.ndfbin"
SCRIPT = r"\campdyn_ub\ndfscripting.ndfbin"
GFX = tp.GFX
NDF = "NDF_Win.dat"
BASE_ROSTER = "e0daa17de3b013bdfed9aaf466306ce97db832885fea02ba9a8df36ba4a1ae2c"
BASE_TAIWAN = "df318995b027dfd20ff6c17d250acf960d55b2372f77f9f19f2349a35255a975"
BASE_CAMPAIGN = "285e5da2aab8c6ba9fee8d4088b1db09ad704a6ebe4d50e3032ee250f9f2c3e8"


def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def inventory(d, cls):
    return [i for i in range(len(d.o)) if d.cls(i) == cls]


def single(d, cls):
    idx, = inventory(d, cls)
    return d.read(idx)


def variants(d, obj, name):
    selector = dict(obj.get("Modules", [])).get(name, {}).get("ref")
    if selector is None:
        return []
    value = d.read(selector)
    if "Default" not in value:
        return [selector]
    return [value["Default"]["ref"]] + [
        v["Descriptor"]["ref"] for row in value.get("Selection", [])
        if "Descriptor" in (v := d.read(row["ref"]))
    ]


def stock(db):
    return {k: db.read(k) for k in range(len(db.o))
            if db.cls(k) in ("TUniteDescriptor", "TUniteAuSolDescriptor")
            and db.read(k).get("MotherCountry")}


def graph(packed, retail, dlc, charge, country, label):
    d = APSEditor(packed).db
    units = stock(d)
    original = stock(retail)
    added = set(units) - set(original)
    roots = {i for i in added if units[i].get("ClassNameForDebug", "").startswith("Unit_RD_TW")
             or units[i].get("ClassNameForDebug") == "Unit_RD_SPECIAL_Support_ROC_LCU"}
    flag = {i for i, v in units.items() if "ref" in v.get("TextureMotherCountryForInterface", {})
            and d.read(v["TextureMotherCountryForInterface"]["ref"]).get("FileName", "").endswith("/ROC_FLAG.png")}
    assert roots == flag, ("ROC flag mismatch", roots ^ flag)
    assert len(roots) == 95 and {156372, 159367, 170591} <= roots, len(roots)
    assert set(original) <= units.keys()
    assert {i for i in added if units[i].get("MotherCountry") in ("NOR", "SA")} == roots
    assert {units[i]["MotherCountry"] for i in roots} == {country}, Counter(units[i]["MotherCountry"] for i in roots)
    paid = {i for i in units if dlc.get(units[i].get("DescriptorId")) in charge}
    assert not any(units[i].get("DescriptorId") in dlc for i in added), "custom unit matched retail DLC"
    for i, obj in original.items():
        for key in ("DescriptorId", "MotherCountry"):
            assert units[i].get(key) == obj.get(key), (i, key)
        if i in paid:
            assert units[i].get("ShowInMenu") == obj.get("ShowInMenu"), ("retail visibility", i)
        if obj["MotherCountry"] in ("SA", "NOR") and country == "NOR":
            assert units[i].get("UpgradeRequire") == obj.get("UpgradeRequire"), ("retail chain changed", i)
    serializer = single(d, "TShowRoomDeckSerializer")
    original_serializer = single(retail, "TShowRoomDeckSerializer")
    for key in ("CountriesNATO", "CountriesPACT", "Nationalities"):
        assert serializer[key] == original_serializer[key], key
    countries = single(d, "TDeckAttributes")["MapFactionToCountry"]
    assert countries == single(retail, "TDeckAttributes")["MapFactionToCountry"]
    available = {i["ref"] for i in single(d, "TAllUnits")["PlayableUnits"]}
    raw_ids = [(key, v["ref"]) for key, v in serializer["OtanUnitIds"]]
    assert len({k for k, _ in raw_ids}) == len(raw_ids)
    ids = {i: k for k, i in raw_ids}
    assert [k for k, i in sorted(raw_ids) if i in roots] == list(range(1712, 1806)) + [1813]
    assert all(i in available and units[i]["ShowInMenu"] == [True] * 5 for i in roots)
    assert {i for i in roots if units[i]["Factory"] == 15} == {159367}
    assert len([i for i in roots if units[i]["Factory"] == 14]) == 7
    links, transports, companies, modes = [], [], set(), set()
    signatures, private = [], []
    for i, obj in sorted(units.items()):
        sig = [i, obj.get("DescriptorId"), obj.get("ClassNameForDebug"), ids.get(i), i in available]
        signatures.append(sig)
        types = variants(d, obj, "TypeUnit")
        if i in roots:
            assert len(types) == (1 if i == 156372 else 2), (i, types)
            for t in types:
                assert d.read(t)["MotherCountry"] == country, ("mode", i, t)
                modes.add(t)
            company, = variants(d, obj, "CompanyUnit")
            comp = d.read(company)["CompanyDescriptor"]["ref"]
            value = d.read(comp)
            assert value["ClassNameForDebug"] == obj["ClassNameForDebug"].replace("Unit_", "Company_", 1)
            assert value.get("DescriptorId") not in dlc and comp not in available and comp not in ids
            companies.add(comp)
        rides = [(r["ref"]) for k in variants(d, obj, "Transportable")
                 for r in d.read(k).get("TransportListAvailableForSpawn", [])]
        for r in rides:
            if i in roots or r in roots:
                assert i in roots and (r in roots or r == 20269), ("transport", i, r)
                transports.append((i, r))
            if i in added:
                assert r not in paid, ("paid vehicle", i, r)
        if i in roots:
            private.append(sig + [obj["Factory"], comp, value["DescriptorId"], rides])
        prev = obj.get("UpgradeRequire", {}).get("ref")
        if prev is not None and ((i in roots) != (prev in roots) or
                                 i in paid and prev in added or i in added and prev in paid):
            links.append((i, prev))
    assert len(modes) == 189 and len(companies) == 95, (len(modes), len(companies))
    assert len(transports) == 73 and sum(r == 20269 for _, r in transports) == 17
    assert not {t for i, v in units.items() if i not in roots for t in variants(d, v, "TypeUnit")} & modes
    if country == "NOR":
        assert not links, ("cross-upgrades", links)
    for i in roots:
        seen = set()
        while i in units:
            assert i not in seen, ("upgrade cycle", i)
            seen.add(i)
            i = units[i].get("UpgradeRequire", {}).get("ref")
    leftovers = Counter(d.read(i).get("MotherCountry") for i in inventory(d, "TTypeUnitModuleDescriptor")
                        if i >= len(retail.o) and i not in modes and d.read(i).get("MotherCountry") in ("SA", "NOR"))
    assert leftovers == {country: 115}, ("retained private type modules", leftovers)
    checks = dict(roster=digest(signatures), taiwan=digest(private))
    print(label, json.dumps(dict(cards=len(units), new=len(added), tw=len(roots), modes=len(modes),
                                companies=len(companies), country=country, rides=len(transports),
                                cross=links, additional_type_modules=leftovers, **checks)))
    assert not BASE_ROSTER or checks["roster"] == BASE_ROSTER
    assert not BASE_TAIWAN or checks["taiwan"] == BASE_TAIWAN
    return roots, paid, units, checks


def campaign(dat, gfx, roots, paid, units, country):
    script_key, = [k for k in dat.entries if k.endswith(SCRIPT)]
    raw = dat.get(script_key)
    s = ub.editor(raw).template
    links = imports(s)
    exports = tp.symbols(gfx, "EXPR")
    names = tp.symbols(raw, "EXPR")
    script_decks = {i for i in range(len(s.objects)) if s.cls(i) == "TWargameNationDeck"}
    script_cards = {i for i in range(len(s.objects)) if s.cls(i) == "TLimitationPerUnit"}
    markers = Counter((s.cls(i), v["MotherCountry"]) for i in range(len(s.objects))
                      if (v := s.read(i)[0]).get("MotherCountry") in ("SA", "NOR", "ROC"))
    assert markers == {("TTypeUnitModuleDescriptor", country): 174,
                       ("TBattleGroupDescriptionModuleDescriptor", "ROC"): 174}, markers
    project = json.loads((ROOT / "campaign/projects/unfinished-business.json").read_bytes())
    groups = project["groups"]
    observed, tw, deck_ids, card_ids, rows = Counter(), Counter(), set(), set(), []

    def resolve(v):
        return exports[links[v["import"]]]

    def obj(i):
        return s.read(i)[0]

    for g in groups:
        token = "UB_D0_" + g["id"].replace("-", "_")
        entry = obj(names[token])
        module = dict(entry["Modules"])["BattleGroupUnitList"]["ref"]
        deck = obj(module)["Deck"]["ref"]
        deck_ids.add(deck)
        expected = Counter((v["unitId"], v.get("transportId"), v["level"], v["count"]) for v in g["units"])
        actual = Counter()
        for r in obj(deck)["UnitLimitations"]:
            idx = r["ref"]
            card_ids.add(idx)
            c = obj(idx)
            assert set(c) <= {"Descriptor", "Transporter", "NbUnitByLevel"}, (token, idx)
            unit = resolve(c["Descriptor"])
            ride = resolve(c["Transporter"]) if "Transporter" in c else None
            levels = c["NbUnitByLevel"]
            rows.append([token, unit, ride, levels])
            for level, count in enumerate(levels):
                if count:
                    actual[unit, ride, level, count] += 1
            for i in (unit, ride):
                if i is None:
                    continue
                assert i in units and i not in paid, (token, "paid or missing card", i)
                observed[i] += 1
                if g["nation"] == "TW":
                    assert i in roots, ("external TW stock", token, i)
                    tw[i] += 1
        assert expected == actual, (token, expected - actual, actual - expected)
    assert deck_ids == script_decks and card_ids == script_cards
    print("campaign", json.dumps(dict(decks=len(deck_ids), rows=len(rows), refs=sum(observed.values()),
                                       units=len(observed), tw_refs=sum(tw.values()), tw_cards=len(tw), hash=digest(rows))))
    assert not BASE_CAMPAIGN or digest(rows) == BASE_CAMPAIGN


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--units", type=Path, default=ub.BASE / "131544" / NDF)
    p.add_argument("--campaign", type=Path, default=ub.TARGET / ub.TIER / NDF)
    p.add_argument("--retail", type=Path, default=ub.PC / "131544" / NDF)
    p.add_argument("--expect", choices=["SA", "NOR"], default="NOR")
    p.add_argument("--units-only", action="store_true")
    opts = p.parse_args()
    retail_archive = ub.Edat(opts.retail)
    unlock = retail_archive.get(UNLOCK)
    retail = APSEditor(retail_archive.get(GFX)).db
    u = APSEditor(unlock).db
    meanings = [u.read(i) for i in range(len(u.o))]
    dlc = {k["Guid"]: k["DlcContent"]["ref"] for k in meanings if "DlcContent" in k}
    charge = {x for x in dlc.values() if not meanings[x].get("IsFree")}
    assert 7 in charge and 2 not in charge
    if opts.units.suffix.lower() == ".ndfbin":
        print("Raw GFX supplied, no main package DLC table to compare")
        packed = opts.units.read_bytes()
    else:
        a = ub.Edat(opts.units)
        assert a.get(UNLOCK) == unlock, "retail DLC data changed"
        packed = a.get(GFX)
    roots, paid, units, checks = graph(packed, retail, dlc, charge, opts.expect, "main")
    if not opts.units_only:
        c = ub.Edat(opts.campaign)
        if UNLOCK in c.entries:
            assert c.get(UNLOCK) == unlock, "campaign DLC data changed"
        gfx = c.get(GFX)
        roots2, paid2, units2, checks2 = graph(gfx, retail, dlc, charge, opts.expect, "overlay")
        assert roots2 == roots and paid2 == paid and checks == checks2
        for i in units:
            for key in ("UpgradeRequire", "MotherCountry", "DescriptorId", "Factory"):
                assert units2[i].get(key) == units[i].get(key), ("overlay", i, key)
        campaign(c, gfx, roots, paid, units, opts.expect)
    print("PASS", "NOR isolated upgrade chains" if opts.expect == "NOR" else "SA baseline only")


if __name__ == "__main__":
    main()
