"""Read the two candidate event graphs without launching the game."""
import json
import unittest
from collections import Counter

import business as ub
import day0_build
import korea_events
import korea_guide
import stage_events
from strait_stage import MAINLAND, OBJECTIVES


class StageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        project=ub.WORK/"built-project.json"
        if not project.exists():
            raise unittest.SkipTest("No candidate")
        cls.p=json.loads(project.read_bytes())
        if cls.p.get("straitStage")!=2:
            raise unittest.SkipTest("Phase two only")
        cls.g=cls.p["groups"]
        cls.zone={z["id"]:z["name"] for z in cls.p["zones"]}
        data=ub.Edat(ub.DIST/ub.TIER/"DataMap.dat")
        scene=korea_guide.entry(data,r"campdyn_ub\leveldesign.scenario")
        cls.sectors=stage_events.sector_guids(scene,cls.p)
        cls.labels=ub.Edat(ub.DIST/ub.TIER/"ZZ_Win.dat")
        cls.versions=[korea_events.descriptors(cls.labels.get(k)) for k in cls.labels.entries
                      if ub.NEW.lower() in k and k.endswith("effetmap.xyz")]

    def test_strategic_targets_survive_save(self):
        from taipei import symbols
        from fleet_policy import saved_orders
        ndf=ub.Edat(ub.DIST/ub.TIER/"NDF_Win.dat")
        raw=ndf.get(next(k for k in ndf.entries if ub.NEW.lower() in k and
                         k.endswith(r"\ndfscriptingforalternative1.ndfbin")))
        edit=ub.editor(raw)
        a=edit.template
        paths=symbols(raw,"EXPR")
        mgr=a.read(92)[0]
        names=day0_build.imports(a)
        for kind in ("Starting","Purchasable"):
            for _,items in mgr[kind+"BattleGroupDescriptorList"]:
                for item in items:
                    instance=a.read(item["ref"])[0]
                    params=a.read(instance["InitialisationParameters"]["ref"])[0]
                    pawn=names[instance["Descriptor"]["import"]]
                    for i,order in enumerate(params.get("ObjectivesList",[])):
                        for j,target in enumerate(order):
                            self.assertIn(target["ref"],edit.topos)
                            self.assertEqual(paths[f"obj_{pawn.removesuffix('_Rapid')}_{i}_{j}"],target["ref"])
        leader=dict(id="B",embarked=True,ai=dict(targets=[]))
        follower=dict(id="A",ai=dict(targets=[dict(kind="follow",ref="B"),dict(kind="zone",ref="z")]))
        forms=[(leader,"",""),(leader,"_Ship",""),(follower,"","")]
        self.assertEqual(list(saved_orders(forms,{"z":5})),[(2,0,3,-1,1),(2,1,3,-1,0),(2,2,3,5,-1)])

    def test_carrier_production_and_assignment(self):
        if self.p.get("fixedNodes")!=2:
            self.skipTest("Requires fixed nodes")
        from fleet_policy import ROTOR, refresh_deck_notes
        from taipei import symbols
        from copy import deepcopy
        ndf=ub.Edat(ub.DIST/ub.TIER/"NDF_Win.dat")
        raw=korea_guide.entry(ndf,r"campdyn_ub\ndfscripting.ndfbin")
        a=ub.editor(raw).template
        ids=symbols(raw,"EXPR")
        def module(i,k):
            return a.read(dict(a.read(i)[0]["Modules"])[k]["ref"])[0]
        gs={g["id"]:g for g in self.g}
        deck=[g for g in self.g if g.get("carrier")]
        self.assertEqual(Counter(g["category"] for g in deck),{"air":48,"helicopter":17})
        self.assertEqual(len({g["carrier"] for g in deck}),15)
        offers={o["group"]:o for o in self.p["shop"]}
        helo=[g for g in deck if g["category"]=="helicopter"]
        self.assertEqual(sum(g["id"] in offers for g in helo),8)
        self.assertEqual({g["origin"] for g in helo if g["carrier"]=="d0-CN-LHD75"},
                         {"CN-LHA75-AT","CN-LHA75-TR"})
        self.assertEqual(gs["d0-CN-U3"]["carrier"],"d0-CN-LHD75")
        self.assertEqual(gs["d0-CN-U3"]["category"],"air")
        for g in deck:
            pawn=ids[day0_build.symbol(g)]
            home=ids[day0_build.symbol(gs[g["carrier"]])]
            listing=module(home,"DynamicCampaignProducerModule")["ProductiblePawnList"]
            self.assertIn(pawn,{v["ref"] for v in listing})
            assigned=module(pawn,"Assignment")
            wing=g["category"]=="air"
            self.assertEqual((assigned["AutoAssignmentOnSpawn"], assigned["AssignmentOrderActive"],
                              assigned["AutoReturnToAssignmentCondition"],len(assigned["PawnAssignmentType"])),
                             (True,True,3,1) if wing else (False,False,0,0))
            if not wing:
                self.assertIn(ROTOR,g["scriptOrder"])
                self.assertFalse(any(t["kind"]=="follow" for t in g["ai"]["targets"]))
                if g["id"] in offers:
                    self.assertEqual(offers[g["id"]]["zones"],[])
        previous=deepcopy(self.p)
        refresh_deck_notes(previous)
        self.assertEqual(previous,self.p)

    def test_airlift_initiative(self):
        groups=[g for g in self.g if g.get("day0Airlift")]
        self.assertEqual(len(groups),44)
        for g in groups:
            heavy=g["origin"] in {"US-AB82-B1","US-AB82-B2","US-AB82-B3"}
            points=9 if heavy else 7
            self.assertEqual(day0_build.form_stats(g,""),g)
            self.assertEqual(g["airliftStats"],day0_build.airlift(g))
            for suffix in (["_Air","_Rapid"] if g.get("rapidAir") else ["_Air"]):
                values=day0_build.form_stats(g,suffix)
                self.assertEqual((values["ap"],values["maxAP"],values["moveCost"]),(points,points,2))
                self.assertEqual(values["model"]=="C-5M",heavy)

    def test_opening_cohesion(self):
        if self.p.get("fixedNodes")!=2:
            self.skipTest("Requires fixed nodes")
        from opening_strength import opening_strength
        from copy import deepcopy
        copy=deepcopy(self.p)
        for g in copy["groups"]:
            if g["arrival"]=="start":
                g["cohesion"]=0
        opening_strength(copy)
        self.assertEqual(copy["groups"],self.g)
        starting=[g for g in self.g if g["arrival"]=="start"]
        self.assertTrue(all(g["cohesion"]==g["maxCohesion"] for g in starting))
        reduced=[g for g in starting if g["nation"]=="TW" and g["role"]=="守备" and g["name"].endswith("旅")]
        self.assertEqual(len(reduced),11)
        self.assertTrue(all((g["cohesion"],g["maxCohesion"])==(2,2) for g in reduced))
        self.assertTrue(all((g["cohesion"],g["maxCohesion"])==(1,1) for g in self.g if g.get("wave")=="mobilizeTW"))
        self.assertEqual({g["origin"]:(g["cohesion"],g["maxCohesion"]) for g in starting
                          if g["nation"]=="US" and g["category"]=="fleet"},
                         {"US-CSG5":(6,6),"US-TF73":(5,5)})

    def test_fleet_and_event_index(self):
        if self.p.get("fixedNodes")!=2:
            self.skipTest("Requires fixed nodes")
        from fleet_policy import traits, ORDERS
        from event_index import render, generate
        from pathlib import Path
        import tempfile
        wings=[g for g in self.g if g["category"]=="air" and g["side"]=="blue"]
        self.assertEqual({g["origin"] for g in wings if traits(g)[1]},
                         {"US-BW509","US-BW2","US-BW5","US-BW7","US-BW28"})
        self.assertEqual({g["origin"] for g in wings if traits(g)[2]},
                         {"US-AF18","US-EFS4","US-FW354","US-FW388","US-FW3","US-FW1","US-FW15","US-MD1-AIR-DET"})
        self.assertTrue(all("【行动】" in g.get("scriptOrder","") for g in wings))
        for k in ORDERS:
            ship,=[g for g in self.g if g["origin"]==k]
            self.assertIn(ORDERS[k][1],ship["scriptOrder"])
        for g in self.g:
            if g["id"]=="d0-PJ-S" or (g.get("wave")=="marines" and g["category"]!="air"):
                self.assertEqual(len(g["ai"]["targets"]),2)
            if g.get("wave") in ("airborne","assault","assaultConvoy"):
                self.assertEqual(g["ap"],0)
        folders,body=render(self.p)
        messages=[e for e in self.p["events"] if e["action"]=="message"]
        self.assertEqual((len(messages),len(folders)),(22,19))
        self.assertFalse(any(e["turn"]==6 for e in messages))
        self.assertEqual([e["turn"] for e in self.p["events"] if e["action"]=="unlock"
                          and e.get("offer")=="buy-CN-NA12"],[6])
        self.assertEqual(render({"events":messages+messages[::-1]}),(folders,body))
        self.assertEqual(render({"events":[e for e in self.p["events"] if e["action"]!="message"]})[0],[])
        self.assertTrue(all(body.count(name)==1 for name in folders))
        from strait_timeline import NOTICE
        for keys,code in [(("stay","detour","flight"),"E020"),(("armed","peace"),"E026")]:
            subset=[e for e in messages if e["flag"] in {NOTICE[k] for k in keys}]
            self.assertEqual(len(subset),len(keys))
            self.assertEqual([name[:4] for name in render({"events":subset})[0]],[code])
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            generate(self.p,root)
            self.assertTrue(all(not list((root/k).iterdir()) for k in folders))
            resource=root/folders[0]/"text.txt"
            resource.write_bytes(b"artist")
            shared=root/"士兵"
            shared.mkdir()
            generate(self.p,root)
            self.assertEqual(resource.read_bytes(),b"artist")
            self.assertEqual({x.name for x in root.iterdir()},set(folders)|{"触发器.txt","士兵"})
            self.assertEqual((root/"触发器.txt").read_text("utf-8-sig"),body)

    def test_reserve(self):
        reserve=[g for g in self.g if g.get("wave")=="mobilizeTW"]
        counts=Counter(self.zone[g["zone"]] for g in reserve)
        self.assertEqual(set(counts),set(MAINLAND)-{"台北"})
        self.assertTrue(set(counts.values())<={1,2})
        for g in reserve:
            self.assertEqual((g["ap"],g["maxAP"],g["morale"],g["maxMorale"]),(1,1,2,2))
            self.assertGreater(g["moveCost"],g["maxAP"])
            self.assertFalse(any("M60" in r["unit"] for r in g["units"]))
        rec,=[g for g in self.g if g["origin"]=="US-SBCT-REC"]
        self.assertEqual((self.zone[rec["zone"]],rec["arrival"],rec["appearance"]["name"]),
                         ("淡水河口","start","M1127 RV"))
        self.assertFalse(any(g["origin"]=="TW-GD0" and g["arrival"]=="start" for g in self.g))

    def test_okinawa_guard(self):
        if self.p.get("fixedNodes")!=2:
            self.skipTest("Requires fixed nodes")
        expected={"JP-OKI-INF":(5,81,20021),"JP-OKI-ARM":(6,79,20076),"JP-OKI-AD":(5,88,170571)}
        templates={t["id"]:t for t in self.p["formationTemplates"]}
        shop={o["group"] for o in self.p["shop"]}
        guard=[g for g in self.g if g.get("stationaryGuard")]
        self.assertCountEqual([g["origin"] for g in guard],expected.keys())
        totals=Counter()
        for g in guard:
            key=g["origin"]
            cohesion,stock,model=expected[key]
            self.assertEqual((g["side"],g["nation"],g["category"]),("blue","JAP","ground"))
            self.assertEqual((self.zone[g["zone"]],g["arrival"],g["wave"]),("冲绳","start","start"))
            self.assertEqual(g["transport"]["mode"],"none")
            self.assertEqual(g["ai"],dict(mode=None,targets=[],purchases=[]))
            self.assertNotIn(g["id"],shop)
            self.assertFalse(any(g.get(k) for k in ("waitLanding","regroup","carrier","day0Airlift","rapidAir")))
            self.assertEqual((g["cohesion"],g["maxCohesion"]),(cohesion,cohesion))
            self.assertEqual(g["appearance"]["id"],model)
            self.assertEqual(templates[key]["parentId"],"JP-OKI")
            self.assertEqual(templates[key]["units"],g["units"])
            self.assertEqual(sum(r["count"] for r in g["units"]),stock)
            for row in g["units"]:
                totals[row["unitId"]]+=row["count"]
            for rows in self.versions:
                self.assertFalse(any(r.get("PawnName")==day0_build.entry(g) for r in rows.values()))
        self.assertEqual([totals[i] for i in (19145,20076,20049,170571,20012)],[60,24,12,20,36])
        self.assertEqual([totals[i] for i in (19130,19994,19150,20071,19423,19157,19156)],[4,10,6,16,4,10,4])

    def test_escort_gates(self):
        from us_escorts import NORTH, apply
        from copy import deepcopy
        self.assertEqual(apply(deepcopy(self.p)),self.p)
        self.assertEqual(Counter(g["arrival"] for g in self.g),{"start":227,"reserve":304})
        groups={g["id"]:g for g in self.g}
        offers={o["group"] for o in self.p["shop"]}
        for old,(key,_) in NORTH.items():
            added=groups["d0-"+key]
            source=groups["d0-"+old]
            self.assertEqual(added["units"],source["units"])
            self.assertNotEqual(day0_build.pawn_guid(added),day0_build.pawn_guid(source))
            self.assertNotIn(added["id"],offers)
            self.assertNotIn("extraProducer",added)
            if added["category"]!="fleet":self.assertEqual(added["carrier"],"d0-US-CSG-N")
        self.assertEqual(sum(g["origin"]=="US-MD3-LIFT" for g in self.g),1)
        for rows in self.versions:
            parallel=rows[rows["IR_536"]["SubActions"][-1]]["SubActions"]
            ready=[]
            gates=[]
            for wave,zone,size in (("northEscort","日本海",6),("america","关岛方向",4)):
                key="IR_UBEscort_"+wave
                self.assertIn(key,parallel)
                self.assertEqual(rows[key]["NbExecutions"],1)
                wait,spawn,record=[rows[i] for i in rows[key]["SubActions"]]
                gate=rows[wait["Condition"]]
                self.assertEqual(gate["type"],"ConditionOr")
                signal,date=gate["SousConditions"]
                gates.append(signal)
                self.assertEqual(rows[rows[date]["Operator"]]["Value"],7)
                ready.append(record["Variable1"])
                units=[g for g in self.g if g.get("wave")==wave]
                self.assertEqual(len(units),size)
                self.assertEqual({self.zone[g["zone"]] for g in units},{zone})
                hull,=[g for g in units if g.get("strategicHull")]
                spawned=[rows[i]["PawnName"] for i in spawn["SubActions"]]
                self.assertEqual(spawned[0],day0_build.entry(hull))
                self.assertCountEqual(spawned,[day0_build.entry(g) for g in units])
                self.assertTrue(any(r["type"]=="ConditionIsPawnDestroyed" and r["Pawn"]==spawned[0]
                                    for r in rows.values()))
            self.assertNotEqual(*gates)
            self.assertNotEqual(*ready)
            chains=[[rows[s] for s in rows[i]["SubActions"]] for i in parallel
                    if rows[i]["type"]=="DescriptorSequential" and len(rows[i]["SubActions"])==3]
            opening,=[c for c in chains if c[0].get("Condition")==date]
            guard=rows[opening[1]["Condition"]]
            self.assertEqual(guard["type"],"ConditionAnd")
            self.assertEqual([rows[k]["Variable"] for k in guard["SousConditions"]],ready)
            stryker,=[c for c in chains if c[0].get("Condition")==gates[1] and
                      c[1]["type"]=="DescriptorWaitCondition"]
            self.assertEqual(rows[stryker[1]["Condition"]]["Variable"],ready[1])
            self.assertEqual(stryker[2]["type"],"DescriptorIfThenElse")

    def test_spawns_and_unlocks(self):
        self.assertEqual(len(self.versions),2)
        shop={o["group"] for o in self.p["shop"]}
        expected={day0_build.entry(g):self.zone[g["zone"]] for g in self.g
                  if g["arrival"]=="reserve" and g["id"] not in shop}
        offers={day0_build.entry(g) for g in self.g if g["id"] in shop}
        expected=Counter(expected.items())
        for g in self.g:
            w=g.get("wave")
            key=day0_build.entry(g)
            if w in ("wasp","armorK","armorH","armorO"):
                expected[key,"关岛方向"]+=1
            if w=="intercept":
                expected[key,"夏威夷"]+=1 if g["origin"]=="US-FW3" else 2
            if g["origin"]=="US-EFS4":expected[key,"夏威夷"]+=1
        expected_unlocks=Counter(offers)
        expected_unlocks.update(day0_build.entry(g) for g in self.g
                                if g["id"] in {x.get("fallbackFor") for x in self.g})
        replacements={day0_build.symbol(g)+"_Rapid" for g in self.g if g.get("rapidAir")}
        self.assertEqual(len(replacements),15)
        for rows in self.versions:
            root=rows["ER_537"]
            initialized=set(root["PostInit"])
            tags={tuple(rows[k]["GUID"+str(i)] for i in range(1,5)):k for k in root["TagList"]}
            self.assertEqual(tags.keys(),set(self.sectors.values()))
            names={tags[v]:k for k,v in self.sectors.items()}
            spawn=Counter()
            unlock=[]
            for k,node in rows.items():
                t=node["type"]
                if t=="DescriptorDynamicCampaignSpawn":
                    self.assertIn(k,initialized)
                    spawn[node["PawnName"],names[node["SectorName"]]]+=1
                if t.startswith("Condition"): self.assertIn(k,initialized)
                if t=="DynamicCampaignUnlockPurchasableBattleGroup":unlock.append(node["BattleGroupName"])
            self.assertEqual(spawn,expected)
            self.assertEqual(Counter(unlock),expected_unlocks+Counter(replacements))
            fixed={2:[2,5,6,7,10],1:[2,5,6,10]}.get(self.p.get("fixedNodes"),[])
            self.assertCountEqual([rows[o["Operator"]]["Value"] for o in rows.values()
                                   if o["type"]=="ConditionDynamicCampaignCurrentTurn"],
                                  [1,2,14,21]+fixed)
            mass=[day0_build.entry(g) for g in self.g if g.get("wave")=="mass"]
            runs=[r for r in rows.values() if r["type"]=="DescriptorSequential"
                  and len(r["SubActions"])==len(mass)*2-1]
            run,=runs
            self.assertEqual([rows[i]["Duree"] for i in run["SubActions"][1::2]],[.5]*(len(mass)-1))
            control=[r for r in rows.values() if r["type"]=="DynamicCampaignChangeSectorControl"]
            self.assertCountEqual([names[r["Sectors"][0]] for r in control],
                                  MAINLAND+["金门","兰屿","绿岛","澎湖","澎湖","台北"])
            self.assertEqual({r["Ownership"] for r in control},{stage_events.OWNED})
            self.assertCountEqual([r["VisibilityLevel"] for r in rows.values()
                                   if r["type"]=="ConditionBGVisibilityStatus"],stage_events.VISIBLE*4)

    def test_unity(self):
        self.assertNotIn("unityTrial",self.p)
        self.assertFalse(any(g.get("unitySource") for g in self.g))
        original=[g for g in self.g if g["nation"]=="TW" and g["arrival"]=="start"]
        self.assertEqual(len(original),144)
        self.assertNotIn('TW-W6-TR',{g['origin'] for g in original})
        self.assertEqual(sum(g["role"]=="后备" for g in original),24)
        reserve={day0_build.symbol(g) for g in self.g if g.get("wave")=="mobilizeTW"}
        self.assertEqual(len(reserve),27)
        for rows in self.versions:
            tags=dict(zip(self.sectors,rows["ER_537"]["TagList"]))
            change=rows["IR_UBUnity"]
            self.assertEqual(change["NbExecutions"],1)
            mark,armed,remove,cleared,first,delay,second,areas,dialog,finish=[
                rows[k] for k in change["SubActions"]]
            self.assertEqual(rows[armed["Condition"]]["Variable"],mark["Variable1"])
            empty=rows[cleared["Condition"]]
            self.assertEqual(empty["type"],"ConditionNone")
            self.assertEqual([rows[k]["Condition"] for k in remove["SubActions"]],empty["SousConditions"])
            deleted=[]
            for k in remove["SubActions"]:
                gate=rows[k]
                present=rows[gate["Condition"]]
                delete=rows[gate["EffetIfTrue"]]
                self.assertEqual(gate["EffetIfFalse"],"None")
                self.assertEqual(present["type"],"ConditionIsPawnOnMap")
                self.assertEqual(delete["type"],"DynamicCampaignDeleteBattleGroup")
                self.assertEqual(present["Pawn"],delete["TagBattleGroup"])
                deleted.append(present["Pawn"])
            self.assertCountEqual(deleted,reserve)
            self.assertEqual(delay["Duree"],1.)
            for signal in (first,second):
                self.assertEqual((signal["type"],signal["Sectors"],signal["Allegiance"]),
                                 ("DynamicCampaignChangeSectorControl",[tags["澎湖"]],stage_events.PACT))
            self.assertCountEqual([rows[k]["Sectors"][0] for k in areas["SubActions"]],
                                  [tags[z] for z in MAINLAND+["金门","兰屿","绿岛"]])
            self.assertEqual(dialog["type"],"DynamicCampaignPostDialog")
            self.assertEqual(finish["Value"],1)

    def test_unity_requires_peace_then_landing(self):
        ground=("ground","amphibious","swim","airborne","helicopter")
        us={day0_build.symbol(g) for g in self.g if g["nation"]=="US" and g["category"] in ground}
        for rows in self.versions:
            tags=dict(zip(self.sectors,rows["ER_537"]["TagList"]))
            control="ConditionDynamicCampaignIsSectorControlledByAllegiance"
            self.assertFalse(any(r["type"]==control and tags["STRAIT 2A"] in r["Sectors"]
                                 for r in rows.values()))
            # Follow the sole route to the transfer back to the peaceful Taipei branch.
            def parent(child):
                key,=[k for k,r in rows.items() if child in r.get("SubActions",[])
                      or child in (r.get("EffetIfTrue"),r.get("EffetIfFalse"))]
                return key
            decision=parent("IR_UBUnity")
            follow=parent(decision)
            together=parent(follow)
            window=parent(together)
            peace=parent(window)
            self.assertEqual(rows[parent(peace)]["EffetIfTrue"],peace)
            self.assertEqual(rows[window]["EffetIfTrue"],together)
            self.assertEqual(rows[decision]["EffetIfTrue"],"IR_UBUnity")
            taipei=rows[rows[rows[peace]["SubActions"][-2]]["Condition"]]
            self.assertEqual((taipei["type"],taipei["Sectors"]),(control,[tags["台北"]]))
            opening=rows[rows[window]["Condition"]]
            self.assertEqual(opening["type"],"ConditionNone")
            landed,complete=opening["SousConditions"]
            self.assertEqual(rows[landed]["type"],"ConditionOr")
            checks=[rows[k] for k in rows[landed]["SousConditions"]]
            self.assertCountEqual([r["Pawn"] for r in checks],us)
            for r in checks:
                self.assertEqual(r["type"],"ConditionIsPawnInSector")
                self.assertCountEqual(r["Sectors"],[tags[z] for z in MAINLAND])
            self.assertEqual(rows[complete]["type"],"ConditionAnd")
            self.assertCountEqual([rows[k]["Sectors"][0] for k in rows[complete]["SousConditions"]],
                                  [tags[z] for z in MAINLAND])
            wait,then=rows[follow]["SubActions"]
            self.assertEqual(then,decision)
            race=rows[rows[wait]["Condition"]]
            self.assertEqual((race["type"],race["SousConditions"]),("ConditionOr",[landed,complete]))
            eligible=rows[rows[decision]["Condition"]]
            arrived,incomplete=eligible["SousConditions"]
            self.assertEqual((eligible["type"],arrived),("ConditionAnd",landed))
            self.assertEqual((rows[incomplete]["type"],rows[incomplete]["SousConditions"]),
                             ("ConditionNone",[complete]))

    def test_stage_reinforcement_routes(self):
        def units(wave):
            return [g for g in self.g if g.get("wave")==wave]
        for name,size,home,end in [("assault",4,"太平洋方向","台北"),("airborne",6,"冲绳","花莲"),
                                   ("mountain",6,"关岛方向","台东")]:
            self.assertEqual(len(units(name)),size)
            for g in units(name):
                self.assertEqual(self.zone[g["zone"]],home)
                targets=["花莲",end] if name=="mountain" and g.get("embarked") else [end]
                self.assertEqual([self.zone[t["ref"]] for t in g["ai"]["targets"]],targets)
                self.assertEqual(g["ap"]==0,name!="mountain")
                self.assertEqual(bool(g.get("day0Airlift")),name=="airborne")
        for rows in self.versions:
            parallel=rows[rows["IR_536"]["SubActions"][-1]]["SubActions"]
            def subtree(k):
                return set([k]).union(*(subtree(s) for s in rows[k].get("SubActions",[])))
            def batches(wave):
                return {key for key,r in rows.items() if r.get("PawnName") in
                        [day0_build.entry(x) for x in units(wave)]}
            def chains(wave,n):
                keys=batches(wave)
                return [rows[k]["SubActions"] for k in parallel if rows[k]["type"]=="DescriptorSequential"
                        and len(rows[k]["SubActions"])==n and keys<=subtree(rows[k]["SubActions"][-1])]
            def condition(wait):
                return rows[rows[wait]["Condition"]]
            def trigger(wait):
                flag=condition(wait)["Variable"]
                return next(condition(r["SubActions"][0]) for r in rows.values()
                    if r["type"]=="DescriptorSequential" and len(r["SubActions"])==2
                    and rows[r["SubActions"][1]].get("Variable1")==flag)
            stay,delay,both=chains("assault",3)[0]
            self.assertEqual(rows[delay]["NbTurn"],2)
            self.assertTrue(batches("mountain")<=subtree(both))
            self.assertEqual(len(trigger(stay)["SousConditions"]),len(MAINLAND))
            # Landing and capture have different clocks. Both start at the
            # opening parallel action, even if E068 is still waiting for day 2.
            landing,=[rows[k]["SubActions"] for k in parallel if len(rows[k].get("SubActions",[]))==4
                      and rows[rows[k]["SubActions"][2]].get("NbTurn")==1
                      and rows[rows[k]["SubActions"][1]]["type"]=="DynamicCampaignPostDialog"]
            self.assertEqual(len(trigger(landing[0])["SousConditions"]),2)
            start,_=chains("airborne",2)[0]
            flag=condition(start)["Variable"]
            cause=next(condition(r["SubActions"][0]) for r in rows.values()
                if r["type"]=="DescriptorSequential" and len(r["SubActions"])==2 and
                rows.get(rows[r["SubActions"][1]].get("EffetIfTrue"),{}).get("Variable1")==flag)
            self.assertCountEqual([rows[k]["Pawn"] for k in cause["SousConditions"]],
                [day0_build.entry(g) for g in self.g if g["category"]=="fleet" and g["nation"]=="TW"])

    def test_timeline(self):
        if not self.p.get("fixedNodes"):self.skipTest("Original phase two")
        from copy import deepcopy
        from strait_timeline import timeline
        self.assertEqual(self.p["events"],timeline(deepcopy(self.p))["events"])
        groups={g["id"]:g for g in self.g}
        for e in self.p["events"]:
            if e.get("group") and groups[e["group"]].get("wave")=="mobilizeTW":
                self.assertEqual(e["turn"],2)
                self.assertNotIn("原出场区",e["scriptRule"])
        expected=Counter((day0_build.entry(groups[e["group"]]),self.zone[e["target"]])
                         for e in self.p["events"] if e.get("scriptRule") and e["action"]=="spawn")
        for rows in self.versions:
            tags=dict(zip(rows["ER_537"]["TagList"],self.sectors))
            self.assertEqual(Counter((v["PawnName"],tags[v["SectorName"]]) for v in rows.values()
                                     if v["type"]=="DescriptorDynamicCampaignSpawn"),expected)
            sides={day0_build.entry(g):stage_events.PACT if g["side"]=="red" else stage_events.NATO
                   for g in self.g}
            for v in rows.values():
                name=v.get("BattleGroupName") or v.get("PawnName")
                if name in sides:self.assertEqual(v["Allegiance"],sides[name])
        for ship,wing in [("US-LHA6","US-MAG12"),("US-LHD1","US-MAG13")]:
            children=[g for g in self.g if g["origin"].startswith(wing+"-")]
            self.assertEqual(len(children),3)
            self.assertTrue(all(g.get("carrier")=="d0-"+ship for g in children))

    def test_remaining_forces(self):
        if self.p.get("fixedNodes")!=2:self.skipTest("Earlier roster")
        groups={g["origin"]:g for g in self.g}
        offers={o["group"]:o for o in self.p["shop"]}
        self.assertFalse([t["id"] for t in self.p["formationTemplates"]
                          if t.get("nation") and not t.get("virtual") and t["id"] not in groups])
        self.assertEqual({g["origin"] for g in self.g if g.get("carrier")=="d0-CN-LHD76"},
                         {"CN-U4","CN-LHA76-UCAV","CN-LHA76-TR","CN-LHA76-AT"})
        fourth=[g for g in self.g if g["origin"].startswith("US-ID4-")]
        self.assertEqual(len(fourth),6)
        for g in fourth+[groups["US-AB82-CAB"]]:
            o=offers[g["id"]]
            self.assertEqual(o["state"],"locked")
            if g in fourth:
                self.assertEqual(o["turn"],7)
                self.assertEqual({self.zone[z] for z in o["zones"]},{"太平洋方向","关岛方向"})
                self.assertEqual(bool(g.get("embarked")),g["category"]=="ground")
            else:self.assertEqual({self.zone[z] for z in o["zones"]},{"关岛","冲绳"})
        for k in ("US-AB101-ART","US-AB101-LOG","US-AB82-CAB"):
            g=groups[k]
            convoy=k.startswith("US-AB101")
            self.assertEqual(bool(g.get("embarked")),convoy)
            if convoy:self.assertEqual(g["ap"],0)
            targets=g["ai"]["targets"]
            self.assertEqual([s["ref"] for s in targets if s["kind"]=="follow"],
                ["d0-"+k.rsplit("-",1)[0]+"-B"+str(i) for i in (1,2,3)])
            self.assertEqual(self.zone[targets[-1]["ref"]],"台北" if convoy else "西表·石垣")
        for rows in self.versions:
            tags=dict(zip(rows["ER_537"]["TagList"],self.sectors))
            def direct_wait(name,field="BattleGroupName"):
                key,=[k for k,r in rows.items() if r.get(field)==day0_build.entry(groups[name])
                      and (field=="PawnName" or r["type"]=="DynamicCampaignUnlockPurchasableBattleGroup")]
                while True:
                    key,=[i for i,r in rows.items() if key in r.get("SubActions",[])]
                    children=[rows[n] for n in rows[key]["SubActions"]]
                    if children[0]["type"]=="DescriptorWaitCondition":
                        return rows[children[0]["Condition"]],children
            for n in range(1,4):
                c,actions=direct_wait("CN-AF"+str(n))
                self.assertEqual(tags[c["Sectors"][0]],"日本方向")
                self.assertEqual(actions[1]["type"],"DescriptorModifieVariableInteger")
            for g in fourth:
                c,_=direct_wait(g["origin"])
                self.assertEqual(rows[c["Operator"]]["Value"],7)
            for name in ("US-SOFA-SFG1","US-AF-STRIKE"):
                c,_=direct_wait(name,"PawnName")
                self.assertEqual({tags[rows[x]["Sectors"][0]] for x in c["SousConditions"]},
                                 {"新北东","新北西","基隆","淡水河口"})
            self.assertEqual(direct_wait("US-AB82-CAB")[0],direct_wait("US-AB82-B1","PawnName")[0])
            self.assertEqual(direct_wait("US-AB101-LOG","PawnName")[0],direct_wait("US-AB101-B1","PawnName")[0])
            self.assertEqual(direct_wait("CN-LHA76-UCAV")[0]["Pawn"],"UB_D0_d0_CN_LHD76")

    def test_mobilization_and_capital_race(self):
        eligible={z["name"] for z in self.p["zones"] if z["terrain"]=="land" and z["side"]=="blue"}
        self.assertEqual(len(eligible),28)
        for rows in self.versions:
            tags=dict(zip(rows["ER_537"]["TagList"],self.sectors))
            def sectors(node):
                self.assertEqual(node["type"],"ConditionOr")
                tests=[rows[k] for k in node["SousConditions"]]
                self.assertTrue(all(t["Allegiance"]==stage_events.PACT for t in tests))
                return [tags[t["Sectors"][0]] for t in tests]
            mobilize=rows["IR_UBMobilization"]
            decision=rows["IR_UBEvacDecision"]
            self.assertEqual((mobilize["NbExecutions"],decision["NbExecutions"]),(1,1))
            parallel=rows[rows["IR_536"]["SubActions"][-1]]["SubActions"]
            for name,cause,day in [("IR_UBSouth","IR_UBSightings",1),("IR_UBMobilization","IR_UBFirstLand",2)]:
                self.assertIn(name,parallel)
                self.assertIn(cause,parallel)
                self.assertEqual(rows[name]["NbExecutions"],1)
                date,trigger=map(rows.get,rows[name]["SubActions"][:2])
                check=rows[date["Condition"]]
                self.assertEqual(check["type"],"ConditionDynamicCampaignCurrentTurn")
                self.assertEqual(rows[check["Operator"]]["Value"],day)
                saved=rows[rows[cause]["SubActions"][1]]
                self.assertEqual(rows[trigger["Condition"]]["Variable"],saved["Variable1"])
            reveal,unlock=map(rows.get,rows["IR_UBSouth"]["SubActions"][2:])
            self.assertTrue(reveal["SubActions"])
            self.assertEqual(rows[unlock["DialogLines"][0]]["Line"],stage_events.text_id("south"))
            wait=rows[rows["IR_UBFirstLand"]["SubActions"][0]]
            delay,guard=map(rows.get,mobilize["SubActions"][2:])
            self.assertGreater(delay["Duree"],0)
            self.assertEqual(guard["EffetIfFalse"],"None")
            blocked,=rows[guard["Condition"]]["SousConditions"]
            self.assertEqual(rows[guard["Condition"]]["type"],"ConditionNone")
            self.assertEqual(rows[blocked]["Variable"],rows[rows["IR_UBUnity"]["SubActions"][0]]["Variable1"])
            wave,settle,report=map(rows.get,rows[guard["EffetIfTrue"]]["SubActions"])
            self.assertCountEqual(sectors(rows[wait["Condition"]]),eligible)
            self.assertEqual((wave["type"],wave["NbExecutions"]),("DescriptorSimultaneous",1))
            expected={day0_build.entry(g):self.zone[g["zone"]] for g in self.g
                      if g.get("wave")=="mobilizeTW"}
            homes={}
            for key in wave["SubActions"]:
                gate=rows[key]
                self.assertEqual((gate["type"],gate["EffetIfFalse"]),("DescriptorIfThenElse","None"))
                exclude=rows[gate["Condition"]]
                self.assertEqual(exclude["type"],"ConditionNone")
                owned,=map(rows.get,exclude["SousConditions"])
                self.assertEqual((owned["type"],owned["Allegiance"]),
                                 ("ConditionDynamicCampaignIsSectorControlledByAllegiance",stage_events.PACT))
                tag,=owned["Sectors"]
                sector=tags[tag]
                self.assertNotIn(sector,homes)
                local=rows[gate["EffetIfTrue"]]
                self.assertEqual((local["type"],local["NbExecutions"]),("DescriptorSimultaneous",1))
                homes[sector]=[]
                for spawn in map(rows.get,local["SubActions"]):
                    self.assertEqual((spawn["type"],spawn["SectorName"],spawn["Allegiance"]),
                                     ("DescriptorDynamicCampaignSpawn",tag,stage_events.NATO))
                    homes[sector].append(spawn["PawnName"])
            self.assertEqual(set(homes),set(MAINLAND)-{"台北"})
            self.assertCountEqual([(n,z) for z,local in homes.items() for n in local],expected.items())
            for complete,count in [(set(),27),({"淡水河口"},26),({"淡水河口","基隆"},24),(set(MAINLAND),0)]:
                self.assertEqual(sum(len(local) for z,local in homes.items() if z not in complete),count)
            self.assertGreater(settle["Duree"],0)
            self.assertEqual(report["EffetIfFalse"],"None")
            required=rows[report["Condition"]]
            self.assertEqual(required["type"],"ConditionAnd")
            allowed,any_present=required["SousConditions"]
            self.assertEqual(allowed,guard["Condition"])
            self.assertEqual(rows[any_present]["type"],"ConditionOr")
            present=[rows[i] for i in rows[any_present]["SousConditions"]]
            self.assertEqual({r["type"] for r in present},{"ConditionIsPawnOnMap"})
            self.assertCountEqual([r["Pawn"] for r in present],expected.keys())
            say=rows[report["EffetIfTrue"]]
            self.assertEqual(rows[say["DialogLines"][0]]["Line"],stage_events.text_id("phase"))
            race,branch=map(rows.get,decision["SubActions"])
            cond=rows[race["Condition"]]
            self.assertEqual(cond["type"],"ConditionOr")
            now,ever,near=cond["SousConditions"]
            self.assertEqual(tags[rows[now]["Sectors"][0]],"台北")
            self.assertIn("IR_UBEvacDecision",parallel)
            self.assertEqual(rows[near]["type"],"ConditionOr")
            if self.p.get("fixedNodes"):
                # America is now triggered by first capture, not the capital.
                nearby=[k for k in parallel if rows[k].get("SubActions")
                        and rows[rows[k]["SubActions"][0]].get("Condition")==near]
                self.assertEqual(len(nearby),int(any(g.get("wave")=="taipeiSupport" for g in self.g)))
            for event in self.p["events"]:
                self.assertNotIn("开启阶段二后生效",event.get("scriptRule",""))
            self.assertCountEqual(sectors(rows[near]),["基隆","新北东","新北西","淡水河口"])
            guard=rows[branch["Condition"]]
            self.assertEqual((guard["type"],guard["SousConditions"]),("ConditionNone",[now,ever]))
            self.assertEqual(branch["EffetIfFalse"],"None")
            self.assertNotEqual(branch["EffetIfTrue"],"None")
            capital,=[r for r in rows.values() if any(rows[k].get("NewPrimaryObjective")=="UB_D21"
                                                      for k in r.get("SubActions",[]))]
            first,remember=map(rows.get,capital["SubActions"][:2])
            self.assertEqual((first["Condition"],remember["Variable1"]),(now,rows[ever]["Variable"]))

    def test_endings(self):
        from strait_endings import COAST, FLEET, OUTER, RESULTS, TARGETS
        dates={self.zone[o["zone"]]:o["deadline"] for o in self.p["objectives"]}
        self.assertEqual(dates,{"金门":0,"澎湖":0,"台北":14,**dict.fromkeys(TARGETS,21)})
        self.assertEqual({v["rating"] for v in self.p["events"] if v["action"]=="settle"},set(RESULTS))
        self.assertEqual(set(COAST),{z["name"] for z in self.p["zones"] if z["terrain"]=="land"
                                     and z["side"]=="red"})
        carriers=[day0_build.entry(g) for g in self.g if g["origin"] in FLEET]
        self.assertEqual(len(carriers),7)
        for rows in self.versions:
            tags=dict(zip(rows["ER_537"]["TagList"],self.sectors))
            start=rows["IR_536"]["SubActions"]
            self.assertEqual({tags[rows[k]["Sector"]]:rows[k]["NewPrimaryObjective"]
                              for k in start if "Sector" in rows[k]},
                             {"台北":"UB_TPE","金门":"UB_KP","澎湖":"UB_KP"})
            parallel=rows[start[-1]]["SubActions"]
            self.assertIn("IR_UBVerdict",parallel)
            self.assertEqual(rows["IR_UBVerdict"]["NbExecutions"],1)
            wait,tree=rows["IR_UBVerdict"]["SubActions"]
            close={}
            for node in parallel:
                steps=rows[node].get("SubActions",[])
                if len(steps)==3 and rows[steps[1]]["type"]=="DescriptorWaitPlayerEndTurn":
                    self.assertTrue(rows[steps[1]]["Allegiance"].endswith("SpecialAllegiance.Otan"))
                    date=rows[rows[steps[0]]["Condition"]]
                    self.assertEqual(date["type"],"ConditionDynamicCampaignCurrentTurn")
                    close[rows[date["Operator"]]["Value"]]=steps[2]
                if any(rows[k].get("NewPrimaryObjective")=="UB_D21" for k in steps):
                    self.assertEqual(tags[rows[rows[steps[0]]["Condition"]]["Sectors"][0]],"台北")
                    self.assertCountEqual([tags[rows[k]["Sector"]] for k in steps
                                           if rows[k].get("NewPrimaryObjective")=="UB_D21"],TARGETS)
            self.assertEqual(set(close),{14,21})
            self.assertEqual(sum(r.get("NewPrimaryObjective")=="UB_D21" for r in rows.values()),5)
            self.assertEqual(rows["IR_1"]["EndGameEnabled_VictoryEvent"],"True")
            self.assertCountEqual([v["VictoryType"].split(".")[-1] for v in rows.values()
                                   if "VictoryType" in v],RESULTS.keys())

            def resolve(red,blue=(),ships=(),day=0,escape=False):
                flags=set()
                def condition(k):
                    r=rows[k]
                    t=r["type"]
                    if t=="ConditionVariableInteger":return r["Variable"] in flags
                    if t=="ConditionDynamicCampaignIsSectorControlledByAllegiance":
                        area=tags[r["Sectors"][0]]
                        return area in (red if r["Allegiance"]==stage_events.PACT else blue)
                    if t=="ConditionIsPawnOnMap":return r["Pawn"] in ships
                    if t=="ConditionIsPawnInSector":return escape
                    parts=(condition(a) for a in r["SousConditions"])
                    if t=="ConditionNone":return not any(parts)
                    if t=="ConditionAnd":return all(parts)
                    self.assertEqual(t,"ConditionOr")
                    return any(parts)
                def branch(key):
                    r=rows[key]
                    while r["type"]=="DescriptorIfThenElse":
                        key=r["EffetIfTrue" if condition(r["Condition"]) else "EffetIfFalse"]
                        if key=="None":return None
                        r=rows[key]
                    return r
                if day in close:
                    mark=branch(close[day])
                    if mark:flags.add(mark["Variable1"])
                if not condition(rows[wait]["Condition"]):return None
                end=branch(tree)
                dialog=[]
                while end["type"]=="DynamicCampaignPostDialog":
                    dialog.append(rows[end["DialogLines"][0]]["Line"])
                    self.assertLessEqual(len(dialog),3)
                    end=rows[end["Action0"]]
                expected=[]
                if rows["IR_227"]["GrandPortrait"].startswith("UBE_"):
                    import briefings
                    story=briefings.Script()
                    key=story.verdict(end["VictoryType"].split(".")[-1])
                    expected=[page[0] for page in story.lines[key]]
                if escape:
                    expected.append(stage_events.text_id("evacEnd"))
                self.assertEqual(dialog,expected)
                self.assertEqual(end["Allegiance"],stage_events.PACT)
                return end["VictoryType"].split(".")[-1]

            core=set(MAINLAND+["绿岛","兰屿"])
            complete=core.union(OUTER)
            self.assertIsNone(resolve(set(),day=13))
            self.assertIsNone(resolve({"台北"},day=14))
            self.assertIsNone(resolve(set(),day=15))
            self.assertEqual(resolve(set(),day=14),"TotalDefeat")
            self.assertEqual(resolve(set(),day=21),"MajorDefeat")
            for area in COAST:
                self.assertEqual(resolve(complete,blue={area}),"TotalDefeat")
            for area in core-{"台北"}:
                self.assertEqual(resolve(complete-{area},day=21),"Draw")
            for area in OUTER:
                self.assertIsNone(resolve(complete-{area}))
                self.assertEqual(resolve(complete-{area},day=21),"MinorVictory")
            for ship in carriers:
                self.assertIsNone(resolve(complete,ships={ship}))
                self.assertEqual(resolve(complete,ships={ship},day=21),"MajorVictory")
            amph={day0_build.entry(g) for g in self.g if g["origin"] in ("US-LHA6","US-LHD1")}
            self.assertEqual(resolve(complete,ships=amph),"TotalVictory")
            for red,day,ships,expected in [(set(),14,[],"TotalDefeat"),(set(),21,[],"MajorDefeat"),
                    ({"台北"},21,[],"Draw"),(core,21,[],"MinorVictory"),
                    (complete,21,carriers,"MajorVictory"),(complete,0,[],"TotalVictory")]:
                self.assertEqual(resolve(red,day=day,ships=ships,escape=True),expected)

    def test_briefing_pages(self):
        import briefings
        if not self.versions[0]["IR_227"]["GrandPortrait"].startswith("UBE_"):
            self.skipTest("No event portraits in this build")
        story=briefings.Script()
        for rows in self.versions:
            def pages(key):
                result=[]
                while key!="None" and rows[key]["type"]=="DynamicCampaignPostDialog":
                    post=rows[key]
                    result.append((rows[post["DialogLines"][0]]["Line"],post["Button1Text"],
                                   post["GrandPortrait"],post["GrandPortraitGauche"]))
                    key=post["Action0"]
                    self.assertLessEqual(len(result),6)
                return result
            self.assertEqual(pages("IR_227"),story.lines["open"])
            self.assertEqual([p[-1] for p in pages("IR_227")],["UBE_open","",""])
            self.assertEqual(pages(rows["IR_UBUnity"]["SubActions"][-2]),story.lines["unity"])
            checks=0
            for r in rows.values():
                if r["type"]!="DescriptorIfThenElse" or pages(r["EffetIfFalse"])!=story.lines["flight"]:
                    continue
                self.assertEqual(pages(r["EffetIfTrue"]),story.lines["flightHint"])
                gate=rows[r["Condition"]]
                self.assertEqual(gate["type"],"ConditionNone")
                test,=gate["SousConditions"]
                pawns={rows[k]["Pawn"] for k in rows[test]["SousConditions"]}
                for g in self.g:
                    if g["nation"]=="US":
                        self.assertEqual(day0_build.symbol(g) in pawns,g.get("wave") not in ("detour","escape"))
                checks+=1
            self.assertEqual(checks,3)

    def test_text(self):
        import briefings
        story=self.versions[0]["IR_227"]["GrandPortrait"].startswith("UBE_")
        words=briefings.Script().words if story else stage_events.dictionary()
        if story:
            sc=ub.dictionary(self.labels.get("pc\\localisation\\sc\\"+briefings.DIC))
            for key,pair in words.items():
                self.assertEqual(sc[key].decode("utf-16le"),pair[1])
        for lang,index in (("tc",1),("us",0)):
            def strings(suffix):
                key,=[k for k in self.labels.entries if ("\\"+lang+"\\") in k and k.endswith(suffix)]
                return ub.dictionary(self.labels.get(key))
            script=strings(r"campdyn_ub\scriptingforalternative1\localization.dic")
            for key,pair in words.items():
                self.assertEqual(script[key].decode("utf-16le"),pair[index])
            battle=strings(r"\battlegroup.dic")
            for name,pair in OBJECTIVES.items():
                self.assertEqual(battle[bytes.fromhex(korea_guide.token(name))].decode("utf-16le"),pair[index])
            from strait_endings import MENU
            self.assertEqual(strings(r"localisation\maps.dic")[ub.TOKENS["Length"]].decode("utf-16le"),MENU[index])
