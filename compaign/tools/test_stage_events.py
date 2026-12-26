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

    def test_spawns_and_unlocks(self):
        self.assertEqual(len(self.versions),2)
        shop={o["group"] for o in self.p["shop"]}
        expected={day0_build.entry(g):self.zone[g["zone"]] for g in self.g
                  if g["arrival"]=="reserve" and g["id"] not in shop and not g.get("unitySource")}
        transfers={k for g in self.g if g.get("unitySource") for k in day0_build.instance_names(g)}
        offers={day0_build.entry(g) for g in self.g if g["id"] in shop}
        replacements={day0_build.symbol(g)+"_Rapid" for g in self.g if g.get("rapidAir")}
        self.assertEqual(len(replacements),15)
        for rows in self.versions:
            root=rows["ER_537"]
            initialized=set(root["PostInit"])
            tags={tuple(rows[k]["GUID"+str(i)] for i in range(1,5)):k for k in root["TagList"]}
            self.assertEqual(tags.keys(),set(self.sectors.values()))
            names={tags[v]:k for k,v in self.sectors.items()}
            spawn={}
            unlock=[]
            for k,node in rows.items():
                t=node["type"]
                if t=="DescriptorDynamicCampaignSpawn":
                    self.assertIn(k,initialized)
                    if node["PawnName"] in transfers:continue
                    self.assertNotIn(node["PawnName"],spawn)
                    spawn[node["PawnName"]]=names[node["SectorName"]]
                if t.startswith("Condition"): self.assertIn(k,initialized)
                if t=="DynamicCampaignUnlockPurchasableBattleGroup":unlock.append(node["BattleGroupName"])
                self.assertNotEqual(t,"DynamicCampaignSetVictoryOrDefeatForGivenAllegiance")
            self.assertEqual(spawn,expected)
            self.assertCountEqual(unlock,offers|replacements)
            self.assertEqual([o["Value"] for o in rows.values()
                              if o["type"]=="OperatorIntegerCompare" and o["Value"]>1],[3,11])
            mass=[day0_build.entry(g) for g in self.g if g.get("wave")=="mass"]
            runs=[r for r in rows.values() if r["type"]=="DescriptorSequential"
                  and len(r["SubActions"])==len(mass)*2-1]
            run,=runs
            self.assertEqual([rows[i]["Duree"] for i in run["SubActions"][1::2]],[.5]*(len(mass)-1))
            control=[r for r in rows.values() if r["type"]=="DynamicCampaignChangeSectorControl"]
            self.assertEqual(len(control),len(names)+1 if "IR_UBUnity" in rows else len(MAINLAND)+7)
            self.assertEqual({r["Ownership"] for r in control},{stage_events.OWNED})
            self.assertCountEqual([r["VisibilityLevel"] for r in rows.values()
                                   if r["type"]=="ConditionBGVisibilityStatus"],stage_events.VISIBLE*4)

    def test_unity(self):
        original={g["id"]:g for g in self.g if g["nation"]=="TW" and g["arrival"]=="start"}
        copies={g["unitySource"]:g for g in self.g if g.get("unitySource")}
        self.assertEqual(original.keys(),copies.keys())
        self.assertEqual(len(original),145)
        self.assertEqual(sum(g["role"]=="后备" for g in copies.values()),24)
        self.assertFalse({g["id"] for g in copies.values()} & {o["group"] for o in self.p["shop"]})
        targets={}
        for k,g in copies.items():
            self.assertEqual((g["side"],g["nation"],g["arrival"],g["ai"]["targets"]),("red","CHI","reserve",[]))
            self.assertEqual(day0_build.label(g),day0_build.label(original[k]))
            for attr in ("units","name","appearance","morale","ap","cohesion","health","transport"):
                self.assertEqual(g[attr],original[k][attr])
            for new in day0_build.instance_names(g):
                targets[day0_build.symbol(original[k])+new[len(day0_build.symbol(g)):]]=new
        self.assertEqual(len(targets),148)
        reserve={day0_build.symbol(g) for g in self.g if g.get("wave")=="mobilizeTW"}
        for rows in self.versions:
            if "IR_UBUnity" not in rows:
                self.check_trial(rows,targets)
                continue
            scopes=rows["IR_UBUnity"]["SubActions"]
            self.assertEqual(len(scopes),len(self.zone))
            actual=set()
            for scope in scopes:
                outer=rows[scope]
                present=rows[outer["Condition"]]
                self.assertEqual(present["type"],"ConditionOr")
                transfer,*branches=rows[outer["EffetIfTrue"]]["SubActions"]
                wait,take,release=[rows[k] for k in rows[transfer]["SubActions"]]
                empty=rows[wait["Condition"]]
                self.assertEqual((empty["type"],empty["SousConditions"]),("ConditionNone",[outer["Condition"]]))
                self.assertEqual((take["type"],take["Allegiance"]),("DynamicCampaignChangeSectorControl",stage_events.PACT))
                sector,=take["Sectors"]
                self.assertEqual([rows[k]["Condition"] for k in branches],present["SousConditions"])
                for key in branches:
                    branch=rows[key]
                    condition=rows[branch["Condition"]]
                    self.assertEqual((condition["type"],condition["Sectors"]),("ConditionIsPawnInSector",[sector]))
                    old=condition["Pawn"]
                    self.assertEqual(branch["EffetIfFalse"],"None")
                    action=rows[branch["EffetIfTrue"]]
                    if old not in reserve:
                        action,resume,spawn=[rows[k] for k in action["SubActions"]]
                        self.assertEqual(rows[resume["Condition"]]["Variable"],release["Variable1"])
                        self.assertEqual((spawn["PawnName"],spawn["SectorName"],spawn["Allegiance"]),
                                         (targets[old],sector,stage_events.PACT))
                    self.assertEqual((action["type"],action["TagBattleGroup"]),("DynamicCampaignDeleteBattleGroup",old))
                    self.assertNotIn((sector,old),actual)
                    actual.add((sector,old))
            expected={(tag,day0_build.symbol(g)) for tag,z in zip(rows["ER_537"]["TagList"],self.p["zones"])
                      for g in self.g if g["nation"]=="TW" and
                      (z["terrain"]=="land" or g["category"] not in ("ground","amphibious"))}
            expected.update((tag,k) for tag in rows["ER_537"]["TagList"] for k in targets if k.endswith("_Ship"))
            self.assertEqual(actual,expected)
            self.assertEqual(sum(r["type"]=="DescriptorDynamicCampaignSpawn" and r["PawnName"] in targets.values()
                                 for r in rows.values()),sum(k in targets for _,k in expected))

    def check_trial(self,rows,targets):
        # This build changes team on the existing mobile pawn. A script spawn
        # would erase battle losses and is never expected during the trial.
        self.assertFalse(any(r["type"]=="DescriptorDynamicCampaignSpawn" and r["PawnName"] in targets.values()
                             for r in rows.values()))
        tags=dict(zip(self.sectors,rows["ER_537"]["TagList"]))
        trigger=tags["STRAIT 2A"]
        signals=[key for key,r in rows.items() if r["type"]=="DynamicCampaignChangeSectorControl"
                 and r["Sectors"]==[trigger] and r["Allegiance"]==stage_events.PACT]
        self.assertEqual(len(signals),2)
        change,=[k for k,r in rows.items() if r["type"]=="DescriptorSequential"
                 and r["SubActions"][::2]==signals]
        children=rows[change]["SubActions"]
        self.assertEqual(rows[children[1]]["Duree"],1.)
        self.assertCountEqual([rows[k]["Sectors"][0] for k in rows[children[-1]]["SubActions"]],
                              [tags[z] for z in MAINLAND+["金门","澎湖","兰屿","绿岛"]])
        launch,=[r for r in rows.values() if r["type"]=="DescriptorSequential"
                 and change in r["SubActions"] and rows[r["SubActions"][0]]["type"]=="DescriptorWaitCondition"]
        condition=rows[rows[launch["SubActions"][0]]["Condition"]]
        self.assertEqual((condition["type"],condition["Sectors"],condition["Allegiance"]),
                         ("ConditionDynamicCampaignIsSectorControlledByAllegiance",[trigger],stage_events.PACT))

    def test_text(self):
        for lang,index in (("tc",1),("us",0)):
            def strings(suffix):
                key,=[k for k in self.labels.entries if ("\\"+lang+"\\") in k and k.endswith(suffix)]
                return ub.dictionary(self.labels.get(key))
            script=strings(r"campdyn_ub\scriptingforalternative1\localization.dic")
            for key,pair in stage_events.dictionary().items():
                self.assertEqual(script[key].decode("utf-16le"),pair[index])
            battle=strings(r"\battlegroup.dic")
            for name,pair in OBJECTIVES.items():
                self.assertEqual(battle[bytes.fromhex(korea_guide.token(name))].decode("utf-16le"),pair[index])
            self.assertIn("10",strings(r"localisation\maps.dic")[ub.TOKENS["Length"]].decode("utf-16le"))
