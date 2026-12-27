"""Inventory the installed UB campaign via both native event tables and its NDF."""
from collections import Counter
import json

import business as ub
import korea_events
import taipei
from campaign_editor import SAVE
from day0_build import entry, symbol, site_key, producer_sites
from korea_guide import imports
from strait_revision import mixed, flight_types


def inventory(folder):
    plan=json.loads((ub.WORK/"built-project.json").read_bytes())
    assert plan==json.loads(SAVE.read_bytes()),"Editor differs from build"
    groups={g["id"]:g for g in plan["groups"]}
    templates={t["id"]:t for t in plan["formationTemplates"] if not t.get("virtual")}
    archive=ub.Edat(folder/ub.TIER/"NDF_Win.dat")
    def script(name):
        return archive.get(next(k for k in archive.entries if ub.NEW.lower() in k and k.endswith("\\"+name+".ndfbin")))
    table=ub.editor(script("ndfscriptingforalternative1")).template
    manager=table.read(92)[0]
    names=imports(table)
    def records(key):
        return {names[table.read(r["ref"])[0]["Descriptor"]["import"]]
                for _,values in manager[key+"BattleGroupDescriptorList"] for r in values}
    initial,reserve=records("Starting"),records("Purchasable")
    assert initial=={entry(g) for g in groups.values() if g["arrival"]=="start"}
    assert not mixed(plan,flight_types(ub.editor(archive.get(taipei.GFX)).template))
    raw=script("ndfscripting")
    db=ub.editor(raw).template
    exports=taipei.symbols(raw,"EXPR")
    from strait_stage import MAINLAND
    island={v["id"] for v in plan["zones"] if v["name"] in MAINLAND}
    full=Counter()
    mobilized=0
    for g in groups.values():
        if entry(g) not in initial and g.get("wave")!="mobilizeTW":
            continue
        fields=dict(db.read(exports[entry(g)])[0]["Modules"])
        battle=db.read(fields["BattleGroupBattle"]["ref"])[0]
        current,cap=battle["BaseCohesion"],battle["CohesionMax"]
        assert (current,cap)==(g["cohesion"],g["maxCohesion"]),g["id"]
        if g.get("wave")=="mobilizeTW":
            assert (current,cap)==(1,1) and "TransformToCadavre" not in fields,g["id"]
            mobilized+=1
            continue
        if g["nation"]=="TW" and g["role"] in ("守备","后备"):
            assert "TransformToCadavre" in fields,g["id"]
        if g["zone"] in island or (g["nation"]=="US" and g["category"]!="fleet"):
            assert current==cap,g["id"]
            full[g["nation"]]+=1
    assert mobilized==27
    print("Mobilized reserves at 1/1 without wrecks",mobilized)
    print("Day 0 full cohesion (island and US non-fleet)",full)
    def products(key):
        fields=dict(db.read(exports[key])[0]["Modules"])
        module=db.read(fields["DynamicCampaignProducerModule"]["ref"])[0]
        return {val["ref"] for val in module["ProductiblePawnList"]}
    producers={site_key(s) for s,_ in producer_sites(plan)}
    producers.update(symbol(g) for g in groups.values() if g.get("strategicHull"))
    produced=set().union(*(products(k) for k in producers))
    labels=ub.Edat(folder/ub.TIER/"ZZ_Win.dat")
    paths=[k for k in labels.entries if ub.NEW.lower() in k and k.endswith("effetmap.xyz")]
    assert len(paths)==2
    from strait_endings import RESULTS
    sets=[]
    for path in paths:
        rows=korea_events.descriptors(labels.get(path))
        assert rows["IR_1"]["EndGameEnabled_VictoryEvent"]=="True"
        assert rows["IR_UBVerdict"]["NbExecutions"]==1
        assert Counter(r["VictoryType"].split(".")[-1] for r in rows.values()
                       if "VictoryType" in r)==Counter(RESULTS.keys())
        assert Counter(r["NewPrimaryObjective"] for r in rows.values() if r.get("NewPrimaryObjective")
                       )=={"UB_KP":2,"UB_TPE":1,"UB_D21":5}
        ends=[]
        for r in rows.values():
            steps=r.get("SubActions",[])
            if len(steps)!=3 or rows[steps[1]]["type"]!="DescriptorWaitPlayerEndTurn":continue
            assert rows[steps[1]]["Allegiance"].endswith("SpecialAllegiance.Otan")
            date=rows[rows[steps[0]]["Condition"]]
            ends.append(rows[date["Operator"]]["Value"])
        assert sorted(ends)==[14,21]
        spawned={v["PawnName"] for v in rows.values() if v["type"]=="DescriptorDynamicCampaignSpawn"}
        unlocked={v["BattleGroupName"] for v in rows.values() if v["type"]=="DynamicCampaignUnlockPurchasableBattleGroup"}
        assert all(exports[k] in produced for k in unlocked)
        assert unlocked|spawned==reserve
        sets.append((spawned,unlocked))
    assert sets[0]==sets[1]
    print("Both scripts: 3 opening objectives, 5 extra objectives, 14/21 AI turn ends, 6 outcomes")
    present={g["origin"] for g in groups.values() if entry(g) in initial|spawned|unlocked}
    assert present<=templates.keys()
    unused=[t for k,t in templates.items() if k not in present]
    print("Start / script / unlocked / overlap",len(initial),len(spawned),len(unlocked),len(spawned&unlocked))
    print("Used",len(present),"Unused",Counter(t.get("nation","generic") for t in unused))
    for t in unused:print(t["id"],t["name"])
    return unused


if __name__=="__main__":
    inventory(ub.TARGET)
