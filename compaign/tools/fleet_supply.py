"""Add three stock supply craft to concrete fleets, including reinforcement copies."""
CRAFT = {"CHI": (20272, "MUNA"), "US": (20270, "LCU 1610"), "JAP": (20270, "LCU 1610")}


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
