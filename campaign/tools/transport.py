"""Read campaign transformation references from local retail data without executing scripts."""

import json
from collections import Counter

from business import Edat, PC, WORK, editor


def scan(archive, campaign):
    key = next(
        k for k in archive.entries if k.endswith("\\campdyn_" + campaign + "\\ndfscripting.ndfbin")
    )
    db = editor(archive.get(key)).template
    pawns = {i: db.read(i)[0] for i in range(len(db.objects)) if db.cls(i) == "TModularUnitDescriptor"}

    def ref(i, field):
        return dict(pawns[i]["Modules"]).get(field, {}).get("ref")

    def module(i, field):
        idx = ref(i, field)
        return db.read(idx)[0] if idx is not None else {}

    def form(i):
        order = module(i, "BattleGroupOrderable")
        t = module(i, "DynamicCampaignTransformableModule")
        return dict(
            id=i,
            name=pawns[i].get("_ShortDatabaseName"),
            module=ref(i, "DynamicCampaignTransformableModule"),
            result=t["TransformationResult"]["ref"],
            needed=t.get("TransformerNeeded"),
            type=t.get("TransformationType"),
            preserve=t.get("PreservePA"),
            alamo=t.get("TakeAlamoAfterTransformation"),
            cost=order.get("APCostTransformOrders"),
            allowed=order.get("CanTransformOrders"),
            movement=module(i, "BattleGroupMouvementHandler").get("MovementType"),
            deck=module(i, "BattleGroupUnitList").get("Deck"),
        )

    providers = []
    pairs = []
    for i, p in pawns.items():
        t = module(i, "DynamicCampaignTransformerModule")
        if t:
            providers.append(dict(id=i, name=p["_ShortDatabaseName"], type=t.get("TransformerType")))
        source = module(i, "DynamicCampaignTransformableModule")
        if "TransformerNeeded" not in source:
            continue
        start = form(i)
        dest = form(start["result"])
        pairs.append(
            dict(
                source=start,
                target=dest,
                returns=dest["result"] == i,
                sharedDeck=start["deck"] is not None and start["deck"] == dest["deck"],
            )
        )
    return dict(providers=providers, pairs=pairs)


def verify(skw):
    rows = skw["pairs"]
    assert Counter(r["source"]["needed"] for r in rows) == {1: 10, 2: 8}
    for r in rows:
        a, b = r["source"], r["target"]
        assert r["returns"] and r["sharedDeck"] and a["allowed"] and b["allowed"]
        assert a["movement"] == [1] and b["movement"] == [a["needed"] + 1]
        assert a["needed"] == b["type"] and a["cost"] == 1
        assert b["cost"] == (1 if b["type"] == 1 else None)


if __name__ == "__main__":
    archive = Edat(PC / "131544/NDF_Win.dat")
    campaigns = ["2nd_korean_war", "climbnarodnaia", "crown_jewel", "pusan_pocket", "proto1"]
    results = {name: scan(archive, name) for name in campaigns}
    verify(results["2nd_korean_war"])
    out = WORK.parent / "campaign-map-research/transport.json"
    out.parent.mkdir(exist_ok=True, parents=True)
    out.write_text(json.dumps(results, indent=2), encoding="utf8")
    for name, r in results.items():
        print(
            name,
            len(r["providers"]),
            len(r["pairs"]),
            Counter((p["returns"], p["sharedDeck"]) for p in r["pairs"]),
        )
