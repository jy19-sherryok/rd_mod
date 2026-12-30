"""Stage orders, aircraft physics and gun data on an existing integrated archive.

Run from development/tools/runtime via python -B -m weapon_targets.order_overlay OUTPUT.
Use --campaign after building the strategic candidate, before the paired install.
Neither step writes to the game directory.
"""
import argparse
from pathlib import Path

from weapon_targets.balance_overlay import Edat, LOC, MEMBER, NDF, briefings, ub, taipei
from weapon_targets import order_repair as orders, gun_balance
from weapon_targets.aps import APSEditor
from weapon_targets.kinmen_repair import write_checked
import sync_strategy as ss


def inspect(raw):
    db = APSEditor(raw).db
    gun_balance.verify(db)
    rows = list(orders.audit(db))
    assert len(rows) == 675 and not any(row["missing"] for row in rows)
    assert orders.repair(raw) == raw
    assert gun_balance.repair(raw) == raw
    return rows


def stage(out):
    if out.resolve().is_relative_to(ub.GAME.resolve()):
        raise ValueError("Use a private build directory")
    out.mkdir(exist_ok=True, parents=True)
    before = Edat(NDF)
    raw = before.get(MEMBER)
    rows = list(orders.audit(APSEditor(raw).db))
    fixed = gun_balance.repair(orders.repair(raw))
    write_checked(before, out / NDF.name, {MEMBER: fixed})
    after = inspect(Edat(out / NDF.name).get(MEMBER))
    assert [r["unit"] for r in rows] == [r["unit"] for r in after]
    for original, new in zip(rows, after):
        assert sorted(original["enabled"] + original["missing"]) == new["enabled"]
    ss.save(out / "orders.json", dict(source=ub.sha(NDF), result=ub.sha(out / NDF.name),
                                    before=rows, after=after))
    print(len(rows), "descriptors,", sum(bool(row["missing"]) for row in rows), "repaired")


def campaign(out):
    path = out / NDF.name
    report = ss.load(out / "orders.json")
    assert ub.sha(NDF) == report["source"] and ub.sha(path) == report["result"]
    ss.audit(ub.DIST)
    meta = ss.STAGE / "candidate.json"
    state = ss.load(meta)
    assert state["index"] == ss.load(ss.INDEX)
    dest = ub.DIST / ub.TIER / NDF.name
    db = Edat(dest)
    key, = (k for k in db.entries if k.endswith(r"\campdyn_ub\ndfscripting.ndfbin"))
    gameplay = taipei.pawn_exports(taipei.gameplay(Edat(path).get(MEMBER)), db.get(key))
    if briefings.enabled(db.get(MEMBER)):
        gameplay = briefings.register(gameplay)
    ss.patch(dest, {MEMBER: gameplay})
    ub.check_unit_overlay(ub.DIST, path, LOC)
    state["files"][dest.relative_to(ub.DIST).as_posix()] = ub.sha(dest)
    ss.save(ub.WORK / "build.json", state["files"])
    ss.save(meta, state)
    print("Paired campaign candidate", state["files"][dest.relative_to(ub.DIST).as_posix()])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable validation")
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--campaign", action="store_true")
    args = parser.parse_args()
    (campaign if args.campaign else stage)(args.output)
