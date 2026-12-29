"""Test the staged balance revision against its unchanged integrated baseline."""
import json
import unittest

from balance_overlay import (OUT, META, NDF, LOC, MEMBER, Edat, AircraftEditor,
                             weapon_icons, permissions, rounds, dictionary, ub)
from weapon_targets import naval_salvos as ns
from weapon_targets.modern_guns import HITS, LAND, DAMAGE


class Balance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = json.loads((OUT/"final.json").read_bytes())
        cls.db = AircraftEditor(Edat(OUT/NDF.name).get(MEMBER)).db
        original = NDF
        if json.loads(META.read_bytes()).get("naval_salvos"):
            state = json.loads((OUT/"deployment.json").read_bytes())
            original = type(NDF)(state["files"][str(NDF)]["backup"])
        cls.before = AircraftEditor(Edat(original).get(MEMBER)).db
        cls.tags = {x["id"]:x for x in cls.r["ammo_tags"]["ammo"]}

    def test_inventory(self):
        ns.verify(self.before, self.db, self.r)
        old = list(ns.installed_racks(self.before))
        new = list(ns.installed_racks(self.db))
        for x,y in zip(old,new,strict=True):
            u,k,w,tr,m,a,i = x
            self.assertEqual(x[:4],y[:4])
            if k=="plane" and u<126019 or k=="other" and self.before.read(u).get("UnitMovingType")==6:
                self.assertEqual(x,y)
                self.assertEqual(self.db.o[w], self.before.o[w])
                self.assertEqual(self.db.o[a], self.before.o[a])
            if k=="ship" and self.tags[a]["kind"]=="ANTISHIP" and u not in (162574,162927):
                self.assertEqual(self.db.read(w)["Salves"][i],self.before.read(w)["Salves"][i]*2)

    def test_variants(self):
        table = self.r["ew_balance"]
        variants = ns.variants(self.db,table)
        self.assertEqual(sum(map(len,variants.values())),26540)
        self.assertEqual(len(variants), len(table["ammo"]))
        for aid, items in variants.items():
            a = self.db.read(aid)
            for level,j,role,factor in items:
                v = self.db.read(j)
                for f in (ns.AIM,ns.RELOAD,ns.DISPLAY,ns.BURST,ns.PROJECTILE,"Name","TempsEntreDeuxTirs"):
                    self.assertEqual(v.get(f),a.get(f),(aid,j,f))
                for f in ns.ew.CHANNELS[role]:
                    self.assertAlmostEqual(v.get(f,0),a.get(f,0)*factor,delta=.15)
        for key,file in ((permissions,"weapon_targets_data.h"),(rounds,"spectrum_data.h")):
            self.assertIn(key(self.db,self.r),(OUT/file).read_text())
        ids = [x["guid"] for x in self.tags.values()]
        self.assertEqual(len(ids),len(set(ids)))

    def test_squad(self):
        for aid in self.r["modern_guns"]["ammo"]:
            x,y = self.before.read(aid),self.db.read(aid)
            self.assertAlmostEqual(y[LAND],x[LAND]*1.05,delta=.01)
            if self.tags[aid]["kind"]=="RPG":
                self.assertEqual(y["Arme"],x["Arme"]+1)
            else:
                self.assertAlmostEqual(y[DAMAGE],x[DAMAGE]*1.05,places=5)
            for k in HITS:
                a = self.before.read(x["HitRollRule"]["ref"]).get(k,0)
                b = self.db.read(y["HitRollRule"]["ref"]).get(k,0)
                self.assertAlmostEqual(b, min(.97,a+.02) if a else 0, places=5)

    def test_campaign(self):
        archive = Edat(OUT/"campaign"/ub.TIER/NDF.name)
        db = AircraftEditor(archive.get(MEMBER)).db
        self.assertEqual(len(db.o),len(self.db.o)+40)
        self.assertTrue(all(a==b for a,b in zip(db.o,self.db.o)))
        english = weapon_icons.names(OUT)
        chinese = dictionary(Edat(OUT/"campaign"/ub.TIER/LOC.name).get(
            r"pc\localisation\sc\localisation\unites.dic"))
        for key,name in json.loads((OUT/"names.json").read_bytes()).items():
            self.assertEqual(english[key], name)
            self.assertTrue(chinese[bytes.fromhex(key)])


if __name__ == "__main__":
    unittest.main()
