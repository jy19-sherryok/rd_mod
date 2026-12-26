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
                  if g["arrival"]=="reserve" and g["id"] not in shop}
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
