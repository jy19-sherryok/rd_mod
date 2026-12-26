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
            tags={tuple(rows[k]["GUID"+str(i)] for i in range(1,5)):k for k in root["TagList"]}
            self.assertEqual(tags.keys(),set(self.sectors.values()))
            names={tags[v]:k for k,v in self.sectors.items()}
            spawn={}
            unlock=[]
            for k,node in rows.items():
                t=node["type"]
                if t=="DescriptorDynamicCampaignSpawn":
                    self.assertIn(k,root["PostInit"])
                    self.assertNotIn(node["PawnName"],spawn)
                    spawn[node["PawnName"]]=names[node["SectorName"]]
                if t.startswith("Condition"): self.assertIn(k,root["PostInit"])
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
            self.assertEqual(sum(r["type"]=="DynamicCampaignChangeSectorControl" for r in rows.values()),1)
            self.assertEqual(sum(r["type"]=="ConditionBGVisibilityStatus" for r in rows.values()),8)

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
