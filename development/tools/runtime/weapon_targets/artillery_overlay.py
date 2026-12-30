"""Stage unit, campaign and plugin data offline. Never edit the installed archives.

From development/tools/runtime:
python -B -m weapon_targets.artillery_overlay HEADER_DIR NEW_BUILD_DIR
"""
import argparse
from copy import deepcopy
import csv
import json
from pathlib import Path
import shutil

from weapon_targets import ammo_tags, artillery, artillery_guidance, chi46, lift
from weapon_targets.aps import APSEditor
from weapon_targets.balance_overlay import (
    Edat, LOC, MEMBER, META, NDF, briefings, dictionary, extend_dictionary,
    guid, permissions, rounds, taipei, ub,
)
from weapon_targets.kinmen_repair import write_checked


def localize(data):
    current = dictionary(data)
    additions = {k: v.encode("utf-16le") for k, v in artillery.LABELS.items()}
    if current.keys() & additions.keys():
        assert additions.items() <= current.items()
        return data
    output = extend_dictionary(data, additions, {})
    assert dictionary(output) == current | additions
    return output


def archives(out, original, revised):
    folder = out / "campaign" / ub.TIER
    folder.mkdir(parents=True)
    live = ub.TARGET / ub.TIER
    write_checked(original, out / NDF.name, {MEMBER: revised})
    campaign = Edat(live / NDF.name)
    key, = [k for k in campaign.entries if k.endswith(r"\campdyn_ub\ndfscripting.ndfbin")]
    gfx = taipei.pawn_exports(taipei.gameplay(revised), campaign.get(key))
    if briefings.enabled(campaign.get(MEMBER)):
        gfx = briefings.register(gfx)
    write_checked(campaign, folder / NDF.name, {MEMBER: gfx})
    units = Edat(LOC)
    labels = {k: localize(units.get(k)) for k in units.entries
              if k.endswith(r"\unites.dic") and "deprecated" not in k}
    write_checked(units, out / LOC.name, labels)
    campaign = Edat(live / LOC.name)
    updates = {}
    taipei.add_labels(updates, Edat(out / LOC.name))
    sc = r"pc\localisation\sc\localisation\unites.dic"
    updates[sc] = localize(campaign.get(sc))
    write_checked(campaign, folder / LOC.name, updates)
    ub.check_unit_overlay(out / "campaign", out / NDF.name, out / LOC.name)


def headers(src, out, db, before, after):
    required = {
        "air_atgm_data.h", "air_ew_data.h", "awacs_data.h", "datalink_data.h",
        "engineer_data.h", "firefighter_data.h", "fpv_variants_data.h", "illumination_data.h",
        "infantry_armor_data.h", "infantry_pairs.h", "loitering_data.h", "missile_data.h",
        "showroom_purchases.h", "showroom_ships.h", "showroom_units.h", "spectrum_data.h",
        "water_speed_data.h", "weapon_targets_data.h",
    }
    missing = required - {p.name for p in src.glob("*.h") if p.is_file()}
    if missing:
        raise ValueError(f"Incomplete integrated headers: {sorted(missing)}")
    assert (src / "spectrum_data.h").read_text().count(rounds(db, before)) == 1

    def key(i):
        return guid(db, i)

    def sections(meta):
        return ("\n".join(ammo_tags.header(meta["ammo_tags"])),
                "\n".join(chi46.header(meta["chi46"], key)))

    path = src / "weapon_targets_data.h"
    text = path.read_text()
    assert text.count(permissions(db, before)) == 1, "Select headers matching the installed unit archive"
    for old, new in zip(sections(before), sections(after), strict=True):
        assert text.count(old) == 1, path
        text = text.replace(old, new)
    (out / path.name).write_text(text)
    link = src / "datalink_data.h"
    classes = lift.link_classes(link.read_text(), after, key)
    revised = artillery_guidance.link_header(classes, after, key)
    (out / link.name).write_text(revised)
    for f in src.glob("*.h"):
        if f not in (path, link):
            shutil.copyfile(f, out / f.name)
    assert all((out / path.name).read_text().count(part) == 1 for part in sections(after))
    assert artillery_guidance.link_header(lift.link_classes(revised, after, key), after, key) == revised


def audit(db, meta, row):
    a = db.read(row["ammo"])
    stock = db.read(row["manager"])["Salves"][row["slot"]]
    managed = {x["ammo"]: x for x in meta["chi46"]["ground"]}
    def metres(k):
        return round(a[k] * 7 / 520, 2)
    speed = a["FX_vitesse_de_depart"]
    if row["ammo"] in managed:
        p = managed[row["ammo"]]
        speed = p["speed"]
        precision = f'±{p["error_m"]} m' if "error_m" in p else "±5°"
    elif a.get("MissileDescriptor"):
        missile = db.read(a["MissileDescriptor"]["ref"])
        speed = db.read(dict(missile["Modules"])["MouvementHandler"]["ref"])["Maxspeed"]
        precision = f'{db.read(a["HitRollRule"]["ref"])["HitProbability"]:.0%}'
    else:
        precision = "–".join(f"{metres(k):g}" for k in artillery.SPREAD) + " m"
    damage = f'HE {a.get("PhysicalDamages", 0):g}'
    if a.get("SmokeDescriptor"):
        damage = "ILLUM" if a.get("SuppressDamages") else "SMK"
    elif a.get("IsSubAmmunition"):
        damage = f'AP {a["Arme"] - 34}'
    return dict(min_m=metres("PorteeMinimale"), max_m=metres("PorteeMaximale"),
                aim_s=a["TempsDeVisee"], precision=precision, rounds=stock * a["AffichageMunitionParSalve"],
                shots=stock * a["NbTirParSalves"], salvo=a["NbTirParSalves"], damage=damage,
                suppression=a.get("SuppressDamages", 0), radius_m=metres(artillery.RADIUS[0]),
                suppression_m=metres(artillery.RADIUS[1]), speed_raw=speed)


def comparison(out, original, before, db, after):
    rows = []
    for item in after["artillery"]:
        old, new = audit(original, before, item), audit(db, after, item)
        assert new["rounds"] == new["shots"] == item["rounds"]
        for owner in item["owners"]:
            card = item["card"]
            if owner != item["unit"]:
                card = artillery.SHARED[card][0]
            row = dict(card=card, name=db.read(owner)["AliasName"], unit=owner, slot=item["slot"],
                       ammo=item["ammo"], profile=item["profile"])
            for k in new:
                row["old_" + k] = old[k]
                row[k] = new[k]
            rows.append(row)
    with (out / "comparison.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: (r["card"], r["ammo"])))
    return len({r["unit"] for r in rows})


def stage(previous, out):
    if not __debug__:
        raise RuntimeError("Enable archive validation")
    if not out.resolve().is_relative_to((ub.ROOT / "development/build").resolve()):
        raise ValueError("Use a fresh directory under development/build")
    out.mkdir(parents=True, exist_ok=False)
    ub.check_unit_overlay(ub.TARGET, NDF, LOC)
    original = Edat(NDF)
    raw = original.get(MEMBER)
    before = json.loads(META.read_bytes())
    after = deepcopy(before)
    revised, db = artillery.apply(raw, after)
    headers(previous, out, db, before, after)
    archives(out, original, revised)
    (out / META.name).write_text(json.dumps(after, indent=2))
    check = json.loads((out / META.name).read_bytes())
    fixed, db = artillery.apply(Edat(out / NDF.name).get(MEMBER), check)
    assert fixed == revised and check == after
    units = comparison(out, APSEditor(raw).db, before, db, after)
    print(f'PASS {units} cards, {len(after["artillery"])} rounds, repeat pass, paired campaign and dictionaries')
    print("NDF", ub.sha(out / NDF.name), "campaign", ub.sha(out / "campaign" / ub.TIER / NDF.name))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("headers", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    stage(args.headers, args.output)
