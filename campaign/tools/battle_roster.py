"""Campaign battle filters shared by the strategic preview and combat list."""

import shutil
import sys
import time

import business as ub

KEY = r"pc\ndf\patchable\gfx\gdconstanteoriginal.ndfbin"
SCENE = r"map\scenario\campdyn_ub\leveldesign.scenario"
FILTER = "FightingUnitesByDeckUnitesType"
LOSSES = "AutoResolveBattleKillRatio"
LAND = [3, 6, 13, 9, 10, 8, 11, 7]
RETAIL = {0: LAND, 1: [12, 11, 7], 2: LAND + [12]}
# Same fallback factories as the native production queues in special_category.
# The two additional buckets must also be present when auto-resolving battles.
FALLBACK = {14: 13, 15: 7}


def patch(member):
    b = ub.editor(member)
    a = b.template
    obj, = [i for i in range(len(a.objects)) if a.cls(i) == "TModernWarfareTunableConstante"]
    record = a.read(obj)[0]
    allowed, losses = record[FILTER], record[LOSSES]
    expected = [[k, v + (list(FALLBACK) if k != 1 else [])] for k, v in RETAIL.items()]
    if allowed not in ([[k, v] for k, v in RETAIL.items()], expected):
        raise ValueError("Unknown campaign battle filters")
    if sorted(k for k, _ in losses) != [0, 1, 2, 4, 6, 7, 8]:
        raise ValueError("Unexpected auto-resolve outcomes")
    updated = []
    for result, weights in losses:
        native = [[k, v] for k, v in weights if k not in FALLBACK]
        if sorted(k for k, _ in native) != sorted(RETAIL[2]):
            raise ValueError("Unknown auto-resolve factory list")
        fixed = native + [[k, dict(native)[base]] for k, base in FALLBACK.items()]
        if weights not in (native, fixed):
            raise ValueError("Conflicting auto-resolve overrides")
        updated.append([result, fixed])
    if allowed == expected and losses == updated:
        return member

    def table(rows, encode_value):
        return ub.integer(18, len(rows)) + b"".join(
            b.encode((2, key)) + encode_value(value) for key, value in rows
        )

    edits = {
        FILTER: table(expected, lambda v: b.encode((17, [(2, i) for i in v]))),
        LOSSES: table(updated, lambda v: table(v, lambda weight: b.encode((5, weight)))),
    }
    b.objects[obj] = ub.edit(b, obj, edits)
    result = ub.emit(b)
    check_db = ub.editor(result).template
    assert check_db.read(obj)[0] == {**record, FILTER: expected, LOSSES: updated}
    assert all(a.objects[i] == check_db.objects[i] for i in range(len(a.objects)) if i != obj)
    return result


def check(overlay, base):
    if KEY not in overlay.entries or overlay.get(KEY) != patch(base.get(KEY)):
        raise ValueError("Campaign battle filters do not match the active unit build")


def prepare():
    """Upgrade an installed UB export without rebuilding maps, events or decks."""
    import battle_export
    import sync_strategy as ss

    ss.audit(ub.TARGET)
    ss.audit(ub.DIST)
    before = ss.load(ss.INDEX)
    candidate = ss.STAGE / "candidate.json"
    build = ub.WORK / "build.json"
    assert before == ss.load(build) == ss.load(candidate)["files"]
    assert ub.sha(ub.GAME / "WarGame3.exe") == ub.ENGINE
    original = ub.sha(ss.SAVE)
    plan = ss.load(ub.WORK / "built-project.json")
    tier = ub.DIST / ub.TIER
    game = ub.TARGET / ub.TIER
    base = ub.Edat(next(iter(ub.SOURCES)))
    backup = ss.STAGE / f"before-roster-{time.time_ns()}"
    backup.mkdir()
    changed = [tier / "DataMap.dat", tier / "NDF_Win.dat", build, candidate]
    for path in changed:
        shutil.copy2(path, backup / path.name)
    print(backup, flush=True)
    try:
        data, ndf = changed[:2]
        old = ub.Edat(data).get(SCENE)
        scene, _ = battle_export.strategic(old, plan)
        assert battle_export.strategic(scene, plan)[0] == scene
        ss.patch(data, {SCENE: scene})
        source = ub.Edat(game / ndf.name)
        members = {k: source.get(k) for k in source.entries}
        members[KEY] = patch(base.get(KEY))
        ub.create(ndf, members, game / ndf.name)
        check(ub.Edat(ndf), base)
        assert ub.sha(ss.SAVE) == original and before == ss.load(ss.INDEX)
        hashes = {k: ub.sha(ub.DIST / k) for k in before}
        assert {k for k in hashes if before[k] != hashes[k]} <= {
            path.relative_to(ub.DIST).as_posix() for path in (data, ndf)
        }
        ss.save(build, hashes)
        ss.save(candidate, dict(index=before, project=original, files=hashes))
        ss.audit(ub.DIST)
    except BaseException:
        for path in changed:
            shutil.copy2(backup / path.name, path)
        raise


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] != ["prepare"]:
        raise ValueError("Run with validation enabled and the prepare argument")
    prepare()
