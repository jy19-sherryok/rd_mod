"""Add the three independent Okinawa garrisons to an existing UB project."""
from copy import deepcopy


CARDS = {
    18919: "HACHI-NI SHIKI CV", 19145: "SYOUJYŪ-BUNTAI '90", 20021: "KYU-ROKU WAPC",
    20075: "HACHI-KYU SHIKI", 19149: "CHU-MAT", 19146: "HMV", 19157: "PSAM",
    19154: "JSDF RANGERS", 19829: "81 MSP", 20071: "GUNTANK", 20012: "CHUGATA CARGO",
    20045: "NANA-YON SHIKI A CV", 20076: "KYU-MARU SHIKI", 20049: "NANA-YON SHIKI G",
    20072: "HACHI-NANA SHIKI", 20053: "155 SP", 19994: "TAN-SAM SHORT ARROW",
    170571: "TYPE 12 SSM", 19130: "KAIRYOU HAWK", 19150: "KIN-SAM CLOSED ARROW",
    19423: "M42 AAG", 19156: "STINGER", 20845: "FOB",
}

# (unit, stock, optional transport). Transports are attached to their squads.
GARRISONS = {
    "JP-OKI-INF": ("冲绳 普通科守备群", "轻步", 5, 20021, [
        (18919, 3), (19145, 24, 20021), (19145, 16, 20075), (19149, 8, 19146),
        (19157, 6, 19146), (19154, 4, 19146), (19829, 6), (20071, 4), (20012, 10)]),
    "JP-OKI-ARM": ("冲绳 装甲守备群", "装甲", 6, 20076, [
        (20045, 3), (20076, 24), (20049, 12), (19145, 12, 20075), (20072, 4),
        (20053, 6), (19994, 4), (20071, 4), (20012, 10)]),
    "JP-OKI-AD": ("冲绳 岸防防空群", "岸防", 5, 170571, [
        (18919, 3), (170571, 20), (19130, 4), (19994, 6), (19150, 6), (20071, 8),
        (19423, 4), (19157, 4, 19146), (19156, 4, 19146), (19145, 8, 20021),
        (20072, 4), (20012, 16), (20845, 1)]),
}


def _row(uid, count, ride=None):
    name = CARDS[uid] + (" ＋ " + CARDS[ride] if ride else "")
    level = 0 if uid == 20845 else 1 if uid in (18919, 20012, 20076, 19423) else 2
    return dict(unitId=uid, unit=name, count=count, transportId=ride, level=level)


def apply(plan):
    """Migrate once. Keep subsequent editor changes to either templates or pawns."""
    templates, groups = plan["formationTemplates"], plan["groups"]
    keys = {"JP-OKI", *GARRISONS}
    pawns = {"d0-" + key for key in GARRISONS}
    found = keys.intersection(t["id"] for t in templates)
    placed = pawns.intersection(g["id"] for g in groups)
    if found or placed:
        if found != keys or placed != pawns:
            raise ValueError("冲绳守备编制或部署不全")
        return plan

    zone, = [z["id"] for z in plan["zones"] if z["name"] == "冲绳"]
    root = deepcopy(next(t for t in templates if t["id"] == "JP-ARDB"))
    root.update(id="JP-OKI", name="陆上自卫队 冲绳守备队", role="轻步", category="ground",
                cohesion=5, maxCohesion=5, notes="开局驻冲绳。独立于水陆机动团增援。")
    root["transport"].update(mode="none", initial="base", loadCost=None, unloadCost=None,
                             loadAP="default", unloadAP="default")
    templates.append(root)
    for key, (name, role, cohesion, model, inventory) in GARRISONS.items():
        leaf = deepcopy(root)
        leaf.update(id=key, name=name, role=role, parentId=root["id"], virtual=False,
                    cohesion=cohesion, maxCohesion=cohesion, units=[_row(*r) for r in inventory],
                    appearance=dict(kind="unit", id=model, name=CARDS[model]))
        templates.append(leaf)
        g = deepcopy(leaf)
        del g["parentId"], g["virtual"]
        g.update(id="d0-" + key, origin=key, zone=zone, arrival="start", wave="start",
                 ai=dict(mode=None, targets=[], purchases=[]), stationaryGuard=True,
                 scriptOrder="冲绳常驻，不主动离区。战后可被迫撤退。")
        groups.append(g)
    return plan
