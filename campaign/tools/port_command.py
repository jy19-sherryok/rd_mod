"""One extra amphibious CV for PLA port transports with a land-only HQ."""

import taipei as tp

LAND, SWIM = 139489, 139566


def apply(plan):
    changed = {}
    for g in plan["groups"]:
        if (g["nation"], g["category"], g["transport"]["mode"]) != (
            "CHI",
            "ground",
            "sea",
        ):
            continue
        ids = {s["unitId"]: s for s in g["units"]}
        if LAND not in ids or {SWIM, 135731} & ids.keys():
            continue
        g["units"].append(
            dict(
                unitId=SWIM,
                unit="ZSL-10 CMD",
                transportId=None,
                count=1,
                level=ids[LAND]["level"],
            )
        )
        changed[tp.token("group/" + g["id"]).hex()] = ids[LAND]["level"]
    return changed
