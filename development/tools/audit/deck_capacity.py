"""Probe general deck slots in memory. Do not install, launch or save decks."""
import argparse
import base64
from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
from awacs.build_data import body
from fpv.build_data import Edat, MEMBER, ROOT
from special_category.deck_code import decode
from weapon_targets.aps import APSEditor


def single(db, name):
    (index,) = (i for i in range(len(db.o)) if db.cls(i) == name)
    return index


def trial(editor, width, verify=False):
    db = editor.db
    index = single(db, "TShowRoomDeckRuleManager")
    rule = db.read(index)
    defaults = dict(rule["DefaultSlotMatrix"])
    assert len(defaults) == 11 and len(set(defaults.values())) == 1
    costs = rule["DefaultCostMatrix"]
    assert len(costs) == 11 and all(len(line) == defaults[k] in (9, 12) for k, line in costs)
    if verify:
        assert set(defaults.values()) == {width}, "Archive has a different slot count"
        assert all(line[9:] == [line[8]] * (width - 9) for _, line in costs)
        print("Verified input archive before any in-memory edits")
    editor.patch(index, DefaultSlotMatrix=[[k, width] for k in defaults],
                 DefaultCostMatrix=[[k, line[:9] + [line[8]] * (width - 9)] for k, line in costs])
    types = {ref["ref"] for _, ref in rule["ModifiersForUnitType"]}
    assert len(types) == 7
    for i in types:
        old = dict(db.read(i)["SlotsAvailable"])
        editor.patch(i, SlotsAvailable=[[k, old[k] + base - width] for k, base in defaults.items()])
    packed, _ = editor.finish()
    check = APSEditor(packed).db
    new = check.read(index)
    assert new["DefaultSlotMatrix"] == [[k, width] for k in defaults]
    for k, line in new["DefaultCostMatrix"]:
        prev = dict(costs)[k]
        assert len(line) == width and line[:len(prev)] == prev[:width]
        assert all(x == prev[-1] for x in line[len(prev):])
    for i in types:
        old = dict(db.read(i)["SlotsAvailable"])
        now = dict(check.read(i)["SlotsAvailable"])
        for k, base in defaults.items():
            assert base + old[k] == width + now[k]
    assert all(db.o[i] == check.o[i] for i in range(len(db.o)) if i != index and i not in types)
    print(f"11 x {width} slots, {width * 11} prices, 77 specialized totals preserved")
    return check


def catalogue(db, width):
    units = db.read(single(db, "TAllUnits"))["PlayableUnits"]
    visible = {u["ref"]: c for u in units if any((c := db.read(u["ref"])).get("ShowInMenu", [True]))}
    groups = defaultdict(list)
    rides = 0
    for uid, unit in visible.items():
        root = uid
        seen = set()
        while root in visible and "UpgradeRequire" in visible[root]:
            assert root not in seen
            seen.add(root)
            root = visible[root]["UpgradeRequire"]["ref"]
        groups[unit["MotherCountry"], unit.get("Factory"), root].append(uid)
        modules = dict(unit["Modules"])
        if "Transportable" in modules:
            rider = db.read(body(db, modules["Transportable"]))
            rides = max(rides, len(rider.get("TransportListAvailableForSpawn", [])))
    print("Longest same-category upgrade family", max(map(len, groups.values())),
          "largest single transport list", rides)
    # Exercise record boundaries only. No player profile, deck legality or UI test.
    serializer = db.read(single(db, "TShowRoomDeckSerializer"))
    ids = [n for n, u in serializer["PactUnitIds"] if u["ref"] in visible
           and visible[u["ref"]]["MotherCountry"] == "CHI"
           and visible[u["ref"]].get("Factory") == 7][:width]
    assert len(set(ids)) == width
    country = serializer["CountriesPACT"].index("CHI")
    bits = f"01{country:05b}1111111111" + "0" * 9 + "".join(f"010{n:011b}" for n in ids)
    bits += "0" * (-len(bits) % 8)
    code = base64.b64encode(int(bits, 2).to_bytes(len(bits) // 8, "big")).decode()
    assert [c["unit"] for c in decode("@" + code)["cards"]] == ids
    print("Standalone records decoded", width, "UI and native saves untested")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="?",
                        default=ROOT / "development/build/weapon-targets/NDF_Win.dat")
    parser.add_argument("--width", type=int, choices=(9, 12), default=12)
    parser.add_argument("--verify", action="store_true", help="Require the input to already have the requested width")
    args = parser.parse_args()
    catalogue(trial(APSEditor(Edat(args.archive).get(MEMBER)), args.width, args.verify), args.width)
