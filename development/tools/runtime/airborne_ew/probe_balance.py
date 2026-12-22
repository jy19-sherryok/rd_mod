"""PvP EW proposal only. Run without -O. No build, installation or game launch."""

import argparse
import math
from fractions import Fraction as F
from itertools import combinations_with_replacement, product


def jamming(aircraft):
    """Each aircraft is rated in percent. Count the strongest four allied sources."""
    return sum(F(2 * power, rank * (rank + 1))
               for rank, power in enumerate(sorted(aircraft, reverse=True)[:4], 1))


def factor(awacs, hostile_ew):
    return F(100 + max(awacs, default=0), 100 + jamming(hostile_ew))


def effects(m, protected=False):
    # Protection applies to the observing/firing ground or surface unit only.
    if protected and m < 1:
        m = (1 + m) / 2
    return dict(vision=m*m, missile=m, sead=(1+m)/2, defence=(3+m)/4)


def accuracy(base, multiplier):
    return min(max(base, 90), base * multiplier)


def closest(distance, speed, radius, angle_deg, delay):
    """Flat geometry only. Fly straight for delay seconds then turn away at constant radius."""
    a = math.radians(angle_deg)
    x, y = distance * math.cos(a) - speed * delay, distance * math.sin(a)
    if x <= 0:
        return y
    return math.hypot(x, y + radius) - radius


def check():
    fleets = [team for n in range(5) for team in combinations_with_replacement((18, 20), n)]
    strengths = [jamming([20] * n) for n in range(6)]
    assert strengths == [0, 20, F(80, 3), 30, 32, 32]
    assert jamming([18, 20]) == jamming([20, 18]) == 26
    assert factor([20, 20], [20]) == factor([], []) == 1
    assert factor([20], []) == F(6, 5) and factor([], [20]) == F(5, 6)
    assert factor([20], [20]*4) == F(10, 11)
    assert accuracy(70, factor([20], [])) == 84
    assert 5250 * effects(factor([], [20]))["sead"] < 4900
    assert 5250 * effects(factor([20], [20]*4))["sead"] > 4900
    for team in fleets:
        for power in (18, 20):
            assert jamming((*team, power)) >= jamming(team)
        assert factor([18, 20], team) == factor([20], team)
        for awacs in ([], [20]):
            m = factor(awacs, team)
            e = effects(m)
            for key, value in effects(m, protected=True).items():
                assert e[key] <= value <= max(1, e[key])
            for p in range(101):
                assert 0 <= accuracy(p, m) <= max(p, 90)
    cases = 0
    for own, enemy, a, b in product(fleets, fleets, ([], [20]), ([], [20])):
        x, y = factor(a, enemy), factor(b, own)
        assert F(25, 33) <= x <= F(6, 5)
        assert 6300 * effects(x)["defence"] > 5250 * effects(y)["sead"]
        if all((own, enemy, a, b)):
            assert F(10, 11) <= x <= F(60, 59)
            assert 4900 * effects(x)["defence"] < 5250 * effects(y)["sead"]
            assert 5600 * effects(x)["defence"] > 5250 * effects(y)["sead"]
        cases += 1
    print(f"{cases} bilateral states passed. Distances are nominal metres.")
    print("AWACS | enemy EW | vision % | AAM | accuracy % | SAM | SEAD | ASM")
    for n, a in product(range(5), ([], [20])):
        m = factor(a, [20]*n)
        e = effects(m)
        values = (100*e["vision"], 8400*m, accuracy(70, m), 6300*e["defence"],
                  5250*e["sead"], 8750*m)
        print(len(a), n, *(f"{float(v):.2f}" for v in values), sep=" | ")
    print("J-16D geometry only, assumed 0.45 s delay. Launch | closest at 0, 40, 60 degrees")
    for m in (F(5, 6), F(10, 11), F(1)):
        launch = 5250 * effects(m)["sead"]
        nearest = [closest(launch, 700, 800, a, .45) for a in (0, 40, 60)]
        assert nearest[0] < nearest[1] < nearest[2] < launch
        if m == F(10, 11):
            assert nearest[1] < 4550 < nearest[2] < 4900
        print(round(float(launch), 1), *(round(v, 1) for v in nearest))


def audit():
    """Read final mounts, the generated AWACS index and retail flight data."""
    import json
    import re
    import sys
    from collections import Counter
    from pathlib import Path

    tools = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(tools / sub) for sub in (".", "runtime", "audit", "model_probe")]
    from weapon_targets.build_data import APSEditor, Edat, MEMBER, STAGE, body, digest
    from fpv.deploy import GAME

    report = json.loads((STAGE / "report.json").read_bytes())
    archive = STAGE / "NDF_Win.dat"
    if digest(archive) != report["ndf_sha256"]:
        raise ValueError("Build report and archive differ")
    db = APSEditor(Edat(archive).get(MEMBER)).db
    current = "ew_balance" in report
    header = (STAGE / ("spectrum_data.h" if current else "awacs_data.h")).read_text()
    entry = "Round" if current else "Ammo"
    # Full Salvo uses a second pair of braces around each GUID.
    bases = {
        bytes(map(int, re.search(r"\{([0-9,]+)\}", row)[1].split(","))).hex()
        for row in header.splitlines() if row.strip().startswith(entry + "{")
    }
    assert len(bases) == int(re.search(r"array<" + entry + r",\s*(\d+)>", header)[1])
    if current:
        assert bases == {db.read(i)["DescriptorId"] for i,_ in report["ew_balance"]["ammo"]}
    kinds = {t["id"]: t["kind"] for t in report["ammo_tags"]["ammo"]}
    print(report["version"], len(bases), "AWACS base GUIDs")

    def mounts(data, unit):
        modules = dict(data.read(unit)["Modules"])
        if "WeaponManager" not in modules:
            return
        manager = data.read(body(data, modules["WeaponManager"]))
        for turret in manager.get("TurretDescriptorList", []):
            for mount in data.read(turret["ref"])["MountedWeaponDescriptorList"]:
                yield data.read(mount["ref"])["Ammunition"]["ref"]

    for group in ("china", "strait"):
        mounted = {a for card in report[group]["cards"] for a in mounts(db, card["unit"])}
        counts = Counter()
        for index in mounted:
            ammo = db.read(index)
            kind = kinds.get(index)
            if ammo.get("Guidance") not in (1, 2) or kind not in (
                "RADAR_AAM", "RADAR_AA", "ANTISHIP", "SEAD"
            ):
                continue
            counts[kind, ammo["DescriptorId"] in bases] += 1
        print(group, "table matches / distinct mounted descriptors")
        for name in sorted({key[0] for key in counts}):
            n = counts[name, True]
            print(f"  {name} {n}/{n + counts[name, False]}")

    def flight_data(data, plane, missile):
        unit = data.read(plane)
        modules = dict(unit["Modules"])
        movement = data.read(body(data, modules["MouvementHandler"]))
        optics = data.read(body(data, modules["ScannerConfiguration"]))
        visibility = data.read(body(data, modules["Visibility"]))
        assert missile in mounts(data, plane)
        ammo = data.read(missile)
        speed = movement["Maxspeed"] * 7 / 520
        reach = ammo["PorteeMaximaleHA"] * 7 / 520
        aim = ammo["TempsDeVisee"]
        p = data.read(ammo["HitRollRule"]["ref"])["HitProbability"]
        print(plane, missile, f"{speed:g} m/s, {reach:g} m, {p:.0%}, aim {aim:g} s, "
              f"air optics {optics['OpticalStrengthAltitude']}, stealth {visibility['UnitStealthBonus']}, "
              f"ECM {-unit['HitRollECMModifier']:.0%}")
        return speed, reach, aim

    if current or report["version"] == "0.52.0-strait":
        flight_data(db, 136868, 147213)
        flight_data(db, 149139, 149180)
    retail = GAME / "Data/WarGame/PC/131544/NDF_Win.dat"
    base = APSEditor(Edat(retail).get(MEMBER)).db

    def sead_data(data, unit):
        mods = dict(data.read(unit)["Modules"])
        mv = data.read(body(data, mods["MouvementHandler"]))
        radius = data.read(mv["PhysicsConfiguration"]["ref"])["AgilityRadiusInMeter"]
        wm = data.read(body(data, mods["WeaponManager"]))
        for turret in wm["TurretDescriptorList"]:
            tr = data.read(turret["ref"])
            for mt in tr["MountedWeaponDescriptorList"]:
                a = data.read(data.read(mt["ref"])["Ammunition"]["ref"])
                if a.get("Guidance") == 2:
                    yaw = math.degrees(tr["AngleRotationMax"])
                    print(unit, f"SEAD {a['PorteeMaximale']*7/520:g} m,"
                          f" speed {mv['Maxspeed']*7/520:g} m/s, radius field {radius:g},"
                          f" horizontal arc {yaw:.1f} degrees")

    sead_data(base, 20596)
    if current or report["version"] == "0.52.0-strait":
        for unit in (137100, 136810, 150734):
            sead_data(db, unit)
    assert 81406 in mounts(base, 18658)
    print("BUK-M1", base.read(81406)["PorteeMaximaleHA"]*7/520)
    v1, r1, t1 = flight_data(base, 20614, 91878)
    v2, r2, t2 = flight_data(base, 20809, 93213)
    delta = (r1 - r2) / (v1 + v2)
    print(f"Head-on only: entry gap {delta:g} s, aiming from entry {delta+t2-t1:.2f} s,"
          f" Phoenix fired at limit {delta+t2:.2f} s")

    # Isolate the ECM multiplier in the game's interpolated hit-roll scale.
    # Other modifiers, visibility and actual launch/impact timing are excluded.
    from bisect import bisect_right
    import struct
    from fpv.deploy import EXE_HASH

    executable = GAME / "WarGame3.exe"
    if digest(executable) != EXE_HASH:
        print("Skipping hit-roll interpolation for a different executable")
        return
    data = executable.read_bytes()
    pe = struct.unpack_from("<I", data, 0x3c)[0]
    section_count = struct.unpack_from("<H", data, pe+6)[0]
    headers = pe + 24 + struct.unpack_from("<H", data, pe+20)[0]
    rva = 0x19b43b0 - 0x400000
    for i in range(section_count):
        va, size, offset = struct.unpack_from("<III", data, headers+40*i+12)
        if va <= rva < va+size:
            table = struct.unpack_from("<24f", data, offset+rva-va)
            break
    else:
        raise ValueError("Missing hit-roll interpolation table")

    def encode(p):
        i = bisect_right(table, p) - 1
        return (i + (p-table[i]) / (table[i+1]-table[i])) / 10

    def decode(z):
        i = int(z*10)
        return table[i] + (z*10-i)*(table[i+1]-table[i])

    match = decode(encode(.70)*.55/.40)
    print(f"ECM only, 70% against 45% vs {match:.3%} against 60%."
          f" Exact support rating {(match/.70-1):.3%}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", action="store_true", help="read local mod and retail data")
    args = parser.parse_args()
    check()
    if args.audit:
        audit()
