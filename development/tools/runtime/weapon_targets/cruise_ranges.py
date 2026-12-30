"""Stage the five RD0563 ground cruise Fire Pos corrections, without installing.

From development/tools/runtime run python -B -m weapon_targets.cruise_ranges OUTPUT
where OUTPUT is a candidate directory under development/build.
"""
import argparse
from pathlib import Path

from weapon_targets.balance_overlay import Edat, MEMBER, NDF, briefings, taipei, ub
from weapon_targets.aps import APSEditor
from weapon_targets.chi46 import ROWS, cruise_min_pitch, cruise_sea_ranges
from weapon_targets.artillery import recipes
from weapon_targets.naval_salvos import installed_racks

# Private ammunition -> owner, loadout, expected Fire Pos limits in game metres.
# PHL-16 HE and cluster variants share the vehicle but not these rounds.
ROUNDS = {
    142365: (139183, "L_E4D38CE6B839", 3500, 10500),
    142368: (139204, "L_B3B644B8B6F2", 1400, 7000),
    142371: (139225, "L_B3B644B8B6F2_LINK", 1400, 7000),
    142500: (140121, "L_9AC3E3AB03F0", 1400, 7000),
    142503: (140142, "L_9AC3E3AB03F0_LINK", 1400, 7000),
}


def repair(raw):
    if not __debug__:
        raise RuntimeError("Enable archive validation")
    db = APSEditor(raw).db
    users = [(a, u, slot) for u, _, _, _, _, a, slot in installed_racks(db) if a in ROUNDS]
    assert sorted(users) == sorted((a, row[0], 0) for a, row in ROUNDS.items()), users
    edits = {}
    profiles = recipes()
    for aid, (uid, name, low, high) in ROUNDS.items():
        assert db.read(uid)["_ShortDatabaseName"] == "Descriptor_Unit_RD_SPECIAL_CHI_" + name
        a = db.read(aid)
        assert db.cls(aid) == "TAmmunition" and a["TirIndirect"] and a["WeaponCursorType"] == 7
        fields = cruise_sea_ranges(a)
        # Accept the pre-alignment ranges or the checked artillery recipe.
        sid = ROWS["L_" + name[2:].lower()][0]
        profile = profiles[sid]
        bounds = (a["PorteeMinimale"] * 7 / 520, a["PorteeMaximale"] * 7 / 520)
        assert bounds in ((low, high), (profile["low"], profile["high"]))
        current = {k: a[k] for k in fields}
        if current != fields:
            assert current == {"PorteeMinimaleBateaux": 104000., "PorteeMaximaleBateaux": 0.}, aid
            edits[aid] = fields
    if not edits:
        return raw
    # Fixed-width values only. Ndf.patch checks all other object records byte for byte.
    graph = ub.Ndf(bytes(ub.unpack_ndf(raw)[0]))
    result = ub.pack_ndf(graph.patch(edits))
    after = APSEditor(result).db
    for aid, fields in edits.items():
        assert after.read(aid) == db.read(aid) | fields
    return result


def pitch(raw):
    """Adjust only the private live turrets, after smoke reserve isolation."""
    editor = APSEditor(raw)
    db = editor.db
    racks = list(installed_racks(db))
    owners = {t: (u, a) for u, _, _, t, _, a, _ in racks if a in ROUNDS}
    assert sorted(owners.values()) == sorted((r[0], a) for a, r in ROUNDS.items())
    assert sum(t in owners for _, _, _, t, _, _, _ in racks) == len(owners)
    low = cruise_min_pitch(db)
    edits = {}
    for turret in owners:
        assert db.cls(turret) == "TTurretTwoAxisDescriptor"
        values = db.read(turret)
        if values.get("AngleRotationMinPitch") == low:
            continue
        assert "AngleRotationMinPitch" not in values, turret
        edits[turret] = values | {"AngleRotationMinPitch": low}
        editor.patch(turret, AngleRotationMinPitch=low)
    if not edits:
        return raw
    result, after = editor.finish()
    for turret, expected in edits.items():
        assert after.read(turret) == expected
    return result


def stage(output):
    unit = output / "unit" / NDF.name
    campaign = output / "campaign" / ub.TIER / NDF.name
    for target in (unit, campaign):
        if not target.resolve().is_relative_to((ub.ROOT / "development/build").resolve()):
            raise ValueError("Use a private build directory")
    base = Edat(NDF)
    overlay = Edat(ub.TARGET / ub.TIER / NDF.name)
    revised = pitch(repair(base.get(MEMBER)))
    strategic = pitch(repair(overlay.get(MEMBER)))
    script, = (k for k in overlay.entries if k.endswith(r"\campdyn_ub\ndfscripting.ndfbin"))
    expected = taipei.pawn_exports(taipei.gameplay(revised), overlay.get(script))
    if briefings.enabled(overlay.get(MEMBER)):
        expected = briefings.register(expected)
    assert strategic == expected, "Campaign GFX does not match unit GFX and campaign exports"
    for src, target, gfx in ((base, unit, revised), (overlay, campaign, strategic)):
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            src.write(target, {MEMBER: gfx})
        candidate = Edat(target)
        assert candidate.entries.keys() == src.entries.keys()
        for key in src.entries:
            assert candidate.get(key) == (gfx if key == MEMBER else src.get(key)), key
        assert pitch(repair(candidate.get(MEMBER))) == gfx, "Repeat pass changed GFX"
        print(f"PASS {len(src.entries)} members, {len(ROUNDS)} launchers, SHA256 {ub.sha(target)}  {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    stage(parser.parse_args().output)
