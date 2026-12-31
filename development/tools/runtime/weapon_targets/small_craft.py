"""Give small landing craft and USVs the retail Yuqing engagement channel.

For the supported game build, the native target snapshot B4CFE0 -> B54A60
stores DA5B90's result in +64. DA5CC5..DA5CE9 demotes a flag-110 vessel
without Damage.IsTargetableAsBoat to channel 2. DA2C70 checks for a positive
C2BA70 maximum on this channel (PorteeMaximale, instead of the channel-1
PorteeMaximaleBateaux). This applies both to weapon orders and to the snapshot
in missile/native_targeting.h::legal. Its bound_target and retail CED810
also query this channel for an existing lock. See WEAPON_TARGET_SYSTEM.md §3.

Preserve flag 57, collision, armor, splash damage, sensors and transport.
This grants no damage immunity. A weapon with a ground channel can still
engage subject to its ordinary rules, just as against the retail barge.
"""

from collections import defaultdict

from awacs.build_data import body
from weapon_targets.aps import APSEditor
from weapon_targets.strait import _clean


FIELD = "IsTargetableAsBoat"
YUQING = "Unit_Type_068_Yuqing"
CRAFT = {
    "Unit_RD_CHI_L_E728CEB161B5",  # Sea Knight
    "Unit_RD_US062_1",             # Sea Hunter
    "Unit_RD_SPECIAL_ORCA",
    "Unit_RD_SPECIAL_ORCA_Sea",
    "Unit_RD_SPECIAL_YEMA726",
    "Unit_RD_SPECIAL_ZUBR",
    "Unit_RD_SPECIAL_ZUBR_Sea",
    "Unit_RD_US109_1",             # US LCAC
    "Unit_RD_US110_1",             # US LCU-1700
    "Unit_RD_SPECIAL_Support_JP_LCAC",
    "Unit_RD_SPECIAL_Support_ROC_LCU",
}


def _plan(db):
    # The menu and at-sea variants can share one Damage selector. Validate
    # every owner before changing its default, including non-boat owners.
    owners = defaultdict(set)
    found = {}
    for uid in range(len(db.o)):
        if db.cls(uid) not in ("TUniteAuSolDescriptor", "TUniteDescriptor"):
            continue
        unit = db.read(uid)
        modules = dict(unit.get("Modules", []))
        if "Damage" not in modules:
            continue
        damage = body(db, modules["Damage"])
        owners[damage].add(uid)
        key = unit.get("ClassNameForDebug")
        if key != YUQING and key not in CRAFT:
            continue
        # The spawned hovercraft may use amphibious movement while retaining
        # the same naval flags, targeting rules and boat purchase descriptor.
        allowed = (8, 9) if key == "Unit_RD_SPECIAL_ZUBR_Sea" else (9,)
        assert key not in found and unit["UnitMovingType"] in allowed, (key, uid)
        assert db.cls(damage) == "TModernWarfareDamageModuleDescriptor"
        flags = db.read(body(db, modules["Flags"]))["InitialFlagSet"]
        assert {57, 110}.issubset(flags) and not {98, 99, 101, 109}.intersection(flags)
        found[key] = (uid, damage)

    assert found.keys() == CRAFT | {YUQING}, CRAFT.difference(found)
    donor, reference = found.pop(YUQING)
    assert FIELD not in db.read(reference)
    craft = {uid for uid, _ in found.values()}
    changed = sorted({damage for _, damage in found.values() if FIELD in db.read(damage)})
    for damage in changed:
        if not owners[damage] <= craft:
            raise ValueError(f"Non-craft owners of Damage {damage}: {owners[damage] - craft}")
    return dict(reference=donor, changed=changed, units=[
        dict(unit=uid, name=key, damage=damage, changed=damage in changed)
        for key, (uid, damage) in sorted(found.items())
    ])


def repair(packed: bytes) -> tuple[bytes, dict]:
    """Remove only the optional ship-targeting property in the integrated NDF."""
    if not __debug__:
        raise RuntimeError("NDF validation requires assertions")
    editor = APSEditor(packed)
    report = _plan(editor.db)
    if not report["changed"]:
        return packed, report
    _clean(editor, {i: {FIELD} for i in report["changed"]})
    return editor.finish()[0], report


def verify(before_bytes: bytes, after_bytes: bytes, report: dict):
    """Prove that every byte outside the selected optional fields is unchanged."""
    if not __debug__:
        raise RuntimeError("NDF validation requires assertions")
    before, after = APSEditor(before_bytes), APSEditor(after_bytes)
    db, out = before.db, after.db
    assert report == _plan(db)
    assert not _plan(out)["changed"]
    for i, (old, new) in enumerate(zip(db.o, out.o, strict=True)):
        if i not in report["changed"]:
            assert old == new, i
            continue
        spans = {}
        expected = db.decode(i, spans)
        expected.pop(FIELD)
        start, end = spans[FIELD]
        assert new == old[:start - 4] + old[end:] and out.read(i) == expected, i
    assert before.sections.keys() == after.sections.keys()
    for key, (start, size) in before.sections.items():
        if key != "OBJE":
            offset, length = after.sections[key]
            assert before.raw[start:start + size] == after.raw[offset:offset + length], key
