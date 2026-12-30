"""Stock supply craft for fleets and naval detachments in UB."""
CRAFT = {"CHI": (20272, "MUNA"), "US": (20270, "LCU 1610"), "JAP": (20270, "LCU 1610")}
BASIC = {"red": CRAFT["CHI"], "blue": CRAFT["US"]}


def equip_land(plan, graph):
    """Check both ends of each card, including landing craft carrying ground units."""
    from functools import lru_cache

    @lru_cache(None)
    def naval(uid):
        data = graph.read(uid)[0]
        # The NAVAL tab also contains deck aircraft and amphibious vehicles.
        if data.get("UnitMovingType") != 9:
            return False, False
        supply = dict(data["Modules"]).get("Supply")
        if not supply:
            return True, False
        config = graph.read(supply["ref"])[0]
        if "Default" in config:
            config = graph.read(config["Default"]["ref"])[0]
        return True, config.get("SupplyCapacity", 0) > 0

    changes = {"formationTemplates": [], "groups": []}
    for key, changed in changes.items():
        for g in plan[key]:
            if g.get("virtual") or g["category"] not in ("ground", "swim", "amphibious", "airborne"):
                continue
            flags = [naval(r[k]) for r in g["units"] if r["count"] > 0
                     for k in ("unitId", "transportId") if r.get(k) is not None]
            if not any(water for water, _ in flags) or any(supply for _, supply in flags):
                continue
            uid, name = BASIC[g["side"]]
            if naval(uid) != (True, True):
                raise ValueError(f"Missing stock supply boat {name}")
            g["units"].append(dict(unitId=uid, unit=name, transportId=None, count=1, level=1))
            changed.append(g["id"])
    return changes


def equip(plan):
    counts = {}
    for key in ("formationTemplates", "groups"):
        counts[key] = 0
        for group in plan[key]:
            if group.get("category") != "fleet" or group.get("virtual") or group.get("nation") not in CRAFT:
                continue
            units = group["units"]
            uid, name = CRAFT[group["nation"]]
            supply = dict(unitId=uid, unit=name, transportId=None, count=3, level=1)
            existing = [r for r in units if r["unitId"] in (20270, 20272)]
            if not units or (existing and existing != [supply]):
                raise ValueError(f"Review supply allocation for {group['id']}")
            if not existing:
                units.append(supply)
                counts[key] += 1
    return counts


if __name__ == "__main__":
    import sync_strategy as ss
    source = ss.SAVE.read_bytes()
    plan = ss.load(ss.SAVE)
    changes = equip(plan)
    print(changes)
    if any(changes.values()):
        ss.check(plan)
        if ss.SAVE.read_bytes() != source:
            raise RuntimeError("Project changed while updating fleets")
        ss.save(ss.SAVE, plan)
