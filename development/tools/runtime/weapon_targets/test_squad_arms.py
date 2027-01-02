"""Regression against the unpacked RD0566 install and the separate candidate."""
from collections import Counter
from copy import copy
import json
import math
import unittest

from small_arms_stage import (
    AircraftEditor, Edat, LOC, MEMBER, META, NDF, OUT, TABLE, digest, elite_fire, sections, sources, ub,
)
from weapon_targets import ciws, loiter_trails, phalanx, projectile_visuals, ship_armament as ships, squad_arms as sa
from weapon_targets.balance_overlay import dictionary
from weapon_targets.naval_salvos import game


class SquadArms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sources()
        cls.meta = json.loads((OUT / META.name).read_bytes())
        cls.live = json.loads(META.read_bytes())
        cls.src = AircraftEditor(Edat(NDF).get(MEMBER)).db
        cls.db = AircraftEditor(Edat(OUT / NDF.name).get(MEMBER)).db
        cls.report = cls.meta["small_arms"]
        cls.cards = {p["unit"]: p for p in cls.report["primary"]}

    def test_three_families_and_compact_rifles(self):
        cfg = json.loads(sa.CONFIG.read_bytes())["primary"]
        for family, levels in cfg["profiles"].items():
            for grade, pair in levels.items():
                with self.subTest(family=family, grade=grade):
                    reach, fields, hit = sa.profile(self.db, cfg, family, pair, {})
                    self.assertEqual(reach, game({"smg": 477.75, "battle": 624.75}.get(family, 551.25)))
                    if family == "battle":
                        self.assertGreater(hit[0][0], hit[1][0])
                        self.assertEqual(fields["SuppressDamages"], 50)
                    elif family == "assault":
                        self.assertEqual(hit[0], hit[1])
                    else:
                        self.assertLess(hit[0][0], hit[1][0])
        # No modern squad in this roster has a full-power battle rifle as its main arm.
        self.assertEqual(Counter(p["profile"] for p in self.cards.values()),
                         {"smg": 2, "assault": 43, "compact": 25})

    def test_ranges_aim_and_cqb(self):
        sa.verify(self.db, self.meta)
        for row in self.cards.values():
            gun = self.db.read(row["primary"])
            self.assertEqual(gun[sa.LAND], game(477.75 if row["weapon"] == "QCQ-171" else 551.25))
            if row["training"] in ("elite", "shock"):
                self.assertAlmostEqual(gun[sa.AIM], .2 if row["training"] == "elite" else .6)
            self.assertEqual(gun[sa.INTERVAL], gun["TempsEntreDeuxFx"])
            self.assertEqual(bool(gun.get(sa.SEA)), row["unit"] == 141344)
            self.assertEqual(self.db.read(row["close"]).get(sa.SEA, 0), 130 if gun.get(sa.SEA) else 0)
            self.assertLessEqual(abs(row["rounds"] - row["previous_rounds"]), 20)
        for uid, expected in {
            135898: [[47, 47], [82, 82]], 141344: [[32, 22], [62, 52]],
            153328: [[47, 47], [82, 82]], 153276: [[62, 42], [82, 82]],
            135268: [[47, 25], [47, 25]], 135585: [[47, 32], [62, 62]],
        }.items():
            self.assertEqual(self.cards[uid]["accuracy"], expected)
        self.assertEqual(self.cards[138524]["stock"], 1)
        self.assertIn(173048, self.cards[135898]["units"])
        self.assertEqual(self.cards[135898]["rounds"], 1600)
        self.assertEqual(self.db.read(141622)[sa.INTERVAL], 1)
        self.assertEqual(self.db.read(141622)[sa.RELOAD], 2)
        self.assertEqual(self.db.read(141632)[sa.BURST], 20)
        self.assertEqual(self.db.read(141632)[sa.DISPLAY], 200)
        self.assertEqual(self.db.read(141632)[sa.RELOAD], 5)

    def test_specialists_and_interception(self):
        allowed = {r["ammo"] for r in self.meta["interceptors"]}
        old = {r["ammo"] for r in self.live["interceptors"]}
        self.assertEqual(allowed - old, {141450, 141542, 141618, 141632, self.meta["ship_armament"]["ammo"]})
        grenades = self.report["grenades"]
        self.assertEqual(old - allowed, set(grenades["support"] + grenades["assault"]))
        for aid in old - allowed:
            a = self.db.read(aid)
            self.assertEqual(a["TypeArme"], self.db.read(88893)["TypeArme"])
            self.assertFalse(a.get(sa.PROJECTILE) or a.get(sa.LOW))
            self.assertEqual(a["PhysicalDamages"], self.src.read(aid)["PhysicalDamages"])
            self.assertEqual(a["RadiusSplashSuppressDamages"],
                             game(63 if aid in grenades["assault"] else 26.25))
        rifles = self.report["precision"]
        for aid in rifles["marksman"] + rifles["sniper"]:
            a = self.db.read(aid)
            self.assertEqual(a["TypeArme"], self.db.read(82469)["TypeArme"])
            self.assertFalse(a["AffecteParNombre"])
            self.assertEqual(a[sa.MIN], game(87.5))
            if aid in rifles["marksman"]:
                self.assertEqual((a[sa.LAND], a[sa.LOW]), (game(1050), game(595)))
            else:
                self.assertEqual(a[sa.LAND], self.src.read(aid)[sa.LAND])
                self.assertFalse(a.get(sa.LOW))

    def test_only_private_objects_and_slots(self):
        old, db = self.src, self.db
        changed = {i for i, obj in enumerate(old.o) if db.o[i] != obj}
        self.assertGreaterEqual(min(changed), 126019)
        # Account separately for the five naval rounds, their EW copies
        # and the private managers, appearances and corvette gun mounts.
        ship_guns = {i for i, _, _ in ships._guns(old, self.live)}
        self.assertEqual(len(ship_guns), 130)
        fleet = ship_guns | {ships.WM, ships.ART, *ships.CIWS}
        for wm, _, _, _, art, _ in phalanx.HULLS.values():
            fleet.update((wm, art))
        for uid, hull, wm, art in ciws.ships(old):
            if hull in ciws.PROFILES:
                fleet.add(uid if art in ciws.RETAIL_ART else art)
        fleet.update(ciws.ciws_ram.HULLS)
        fleet.update({169193, 169196, 169199, 169594, 169597, 172351, 172361, 172374,
                      172381, 172389, 172406, 172417, 172434, 172438, 172510, 172515, 172521})
        self.assertTrue(fleet <= changed)
        changed -= fleet
        self.assertEqual(Counter(db.cls(i) for i in changed),
                         {"TAmmunition": 140, "TTurretInfanterieDescriptor": 48,
                          "TWeaponManagerModuleDescriptor": 30, "TDepictionDescriptor": 1,
                          "TDepictionTemplate": 4, "TApparenceModelModuleDescriptor": 2})
        self.assertEqual(Counter(db.cls(i) for i in range(len(old.o), len(db.o))),
                         {"TModernWarfareHitRollRule": 140, "TAmmunition": 49, "TMountedWeaponDescriptor": 71,
                          "TActionDescriptorLaunchEffetOnSousMobile": 23, "TSequencingActionHappening": 2,
                          "TTurretTwoAxisDescriptor": 22, "TCosmeticTurretOperatorDesc": 3, "TUIResourceTexture": 5,
                          "TFiringHappening": 22, "TCompositeHappening": 22, "TTurretSkeletonModuleDescriptor": 3,
                          "TApparenceModelModuleDescriptor": 2, "TTimelyReceiverFactoryCarrier": 2,
                          "TDepictionTemplate": 2})
        tags = {r["id"]: r["kind"] for r in self.live["ammo_tags"]["ammo"]}
        original = set(self.live["modern_guns"]["ammo"])
        affected = {a for a in original if tags[a] != "RPG"} - set(self.report["mg"]["heavy"])
        self.assertEqual(affected, {a for a in changed if db.cls(a) == "TAmmunition"})
        units = {u for row in self.cards.values() for u in row["units"]}
        for uid, _, wm, turret, _, aid, stock in sa.installed_racks(old):
            if uid not in units:
                self.assertTrue(changed.isdisjoint((wm, turret, aid)))
            if aid not in affected:
                self.assertEqual(old.read(wm)["Salves"][stock], db.read(wm)["Salves"][stock])
        for key in ("infantry_fire", "infantry_armor", "fpv_control", "fpv_profiles", "ew_balance"):
            self.assertEqual(self.meta[key], self.live[key])
        ops = elite_fire.operators(OUT)
        pairs = list(elite_fire.candidates(db, ops))
        self.assertEqual(pairs, list(elite_fire.candidates(old, ops)))
        self.assertEqual((len(ops), len(pairs)), (14, 61))
        self.assertTrue(all(not row["split"] for row in pairs))

    def test_phalanx_isolation(self):
        old, db = self.src, self.db
        def arc(t):
            base = t.get("AngleRotationBase", 0)
            half = t["AngleRotationMax"] / 2
            return sum(abs(math.remainder(math.radians(i + .5) - base, math.tau)) <= half
                       for i in range(360))
        for wm, launcher, mount, ammo, art, _ in phalanx.HULLS.values():
            groups = list(old.read(wm)["TurretDescriptorList"])
            self.assertEqual(groups[2], {"ref": launcher})
            groups[2] = db.read(wm)["TurretDescriptorList"][2]
            self.assertGreaterEqual(groups[2]["ref"], len(old.o))
            self.assertEqual(arc(old.read(launcher)), 60)
            self.assertEqual(arc(db.read(groups[2]["ref"])), 360)
            self.assertEqual(db.read(wm), dict(old.read(wm), TurretDescriptorList=groups))
            for obj in (launcher, mount, ammo, 172199, 74158, 81414, 74154, 94432, 73960):
                self.assertEqual(old.o[obj], db.o[obj])
            source = old.read(art)
            operators = [op for op in source["Operators"] if op != {"ref": 73960}]
            actions = list(source["Actions"])
            slot = actions.index([[phalanx.TAG, "tir", "1"], {"ref": 60087}])
            actions[slot] = db.read(art)["Actions"][slot]
            self.assertEqual(db.read(art), dict(source, Operators=operators, Actions=actions))

    def test_phalanx_ports(self):
        fx = phalanx.fx
        sockets = phalanx.sockets(Edat(META.parent / fx.BANK))
        self.assertEqual(len(sockets), 6)
        for rel, banks in fx.BANKS.items():
            src, out = Edat(META.parent / rel), Edat(OUT / rel)
            self.assertEqual(digest(OUT / rel), self.meta["c625"]["resources"][rel]["sha256"])
            for bank in banks:
                key = fx.SKELETONS.replace("_all", "_" + bank)
                files, block = phalanx.apron.skeleton_index(out.get(key))
                ciws.verify_bank(out.get(key), self.meta["ship_armament"]["ciws"], bank)
                for path, addition in sockets.items():
                    phalanx.apron.append_roots(block(files[path]), addition, verify=True)
            # All regional skeletons share mesh_all.spk. Preserve the whole
            # bank, including any overridden skeletons in the lower tier.
            touched = {fx.SKELETONS.replace("_all", "_" + bank) for bank in banks}
            self.assertEqual(src.entries.keys(), out.entries.keys())
            self.assertIn(fx.SKELETONS.replace("skeleton", "mesh"), src.entries)
            self.assertEqual({k for k in src.entries if src.get(k) != out.get(k)}, touched)

    def test_close_in_channels(self):
        old, db = self.src, self.db
        rows = ciws.audit(db, self.meta)
        self.assertEqual(Counter(r["kind"] for r in rows), {"gun": 88, "launcher": 4})
        def mounts(source, wm):
            for tr in source.read(wm)["TurretDescriptorList"]:
                turret = source.read(tr["ref"])
                for mr in turret["MountedWeaponDescriptorList"]:
                    yield turret, source.read(mr["ref"])
        def without(row, fields):
            return {k: v for k, v in row.items() if k not in fields}
        # Compare even the guns and missiles sharing one physical turret.
        # The only new stock on these cards is the existing 056A HHQ-10 fix.
        for uid, hull, wm, art in ciws.ships(old):
            if hull not in ciws.PROFILES:
                continue
            with self.subTest(uid=uid):
                mods = dict(db.read(uid)["Modules"])
                expected = dict(old.read(uid)["Modules"])
                if uid in ciws.ciws_ram.HULLS:
                    expected["TurretSkeleton"] = mods["TurretSkeleton"]
                if art in ciws.RETAIL_ART:
                    self.assertGreaterEqual(mods["ApparenceModel"]["ref"], len(old.o))
                    expected["ApparenceModel"] = mods["ApparenceModel"]
                self.assertEqual(db.read(uid), dict(old.read(uid), Modules=[[k, v] for k, v in expected.items()]))
                orig, new = old.read(wm), db.read(wm)
                if uid == ships.CORVETTE:
                    orig = dict(orig, Salves=new["Salves"])
                self.assertEqual(new, dict(orig, TurretDescriptorList=new["TurretDescriptorList"]))
                before, after = list(mounts(old, wm)), list(mounts(db, wm))
                if uid == ships.CORVETTE:
                    before, after = before[:-1], after[:-2]
                for (ot, om), (nt, nm) in zip(before, after, strict=True):
                    allowed = {"MountedWeaponDescriptorList", *ciws.track(1)}
                    self.assertEqual(without(ot, allowed), without(nt, allowed))
                    allowed = {"EffectTag", "TirContinu"}
                    if uid == ships.CORVETTE and om["Ammunition"]["ref"] == 172333:
                        allowed.add("SalvoStockIndex_ForInterface")
                    self.assertEqual(without(om, allowed), without(nm, allowed))
        for i in (20262, 20270, 55306, 55390, 30638, 30598, 59045, 74154, 74314, 74378):
            self.assertEqual(db.o[i], old.o[i])
        cb = next(art for uid, _, _, art in ciws.ships(db) if uid == 152706)
        ops = [db.read(r["ref"]) for r in db.read(cb)["Operators"]]
        self.assertEqual({op["ZAxisPhysicalPropertyName"]: op["ZAxisNode"] for op in ops if "ZAxisNode" in op},
                         {"tourelle1": "Tourelle_02", "tourelle2": "Tourelle_05"})

    def test_close_in_regressions_rejected(self):
        # Reintroduce one shared 056A trigger, the Yema target mix-up,
        # Burke's sound-only event or a stale Perry launcher, one at a time.
        for oid in (172337, 170324, 151746, 151871):
            with self.subTest(oid=oid), self.assertRaises(AssertionError):
                bad = copy(self.db)
                bad.o = list(self.db.o)
                bad.o[oid] = self.src.o[oid]
                ciws.audit(bad, self.meta)

    def test_fleet(self):
        old, db = self.src, self.db
        ships.verify(db, self.meta)
        campaign = Edat(OUT / "campaign" / ub.TIER / NDF.name)
        ships.verify(AircraftEditor(campaign.get(MEMBER)).db, self.meta)
        for i, key, calibre in ships._guns(old, self.live):
            texture = self.meta["ship_armament"]["textures"][key]
            self.assertEqual(db.read(i), dict(old.read(i), NbrProjectilesSimultanes=1, Caliber=calibre,
                                              InterfaceWeaponTexture={"ref": texture}))
        for i in (89777, 89751):
            self.assertEqual(old.o[i], db.o[i])
            self.assertEqual(db.read(i)["NbrProjectilesSimultanes"], 2)
        for n, i in enumerate(ships.CIWS, 4):
            self.assertEqual(db.read(i), dict(old.read(i), SalvoStockIndex_ForInterface=-1,
                                               EffectTag=f"weapon_effet_tag{n}"))
        for i in (172333, 215969, 215972, 172378, 172317, 215982, 215979, 215981, 89764):
            self.assertEqual(old.o[i], db.o[i])
        for loc, revised in ((LOC, OUT / LOC.name),
                             (ub.TARGET / ub.TIER / LOC.name, OUT / "campaign" / ub.TIER / LOC.name)):
            source, result = Edat(loc), Edat(revised)
            for name in source.entries:
                if name.endswith(r"\unites.dic") and "deprecated" not in name:
                    self.assertEqual(dictionary(result.get(name)), dictionary(source.get(name)) |
                                     {ships.LABEL: ships.NAME.encode("utf-16le")})

    def test_projectile_bodies_and_trails(self):
        old, db = self.src, self.db
        projectile_visuals.verify(db, self.meta)
        campaign = Edat(OUT / "campaign" / ub.TIER / NDF.name)
        projectile_visuals.verify(AircraftEditor(campaign.get(MEMBER)).db, self.meta)
        info = self.meta["bomb_fx"]["generic_body"]
        self.assertEqual(len(info["ammo"]), 32)
        for aid in info["ammo"]:
            self.assertEqual(db.o[aid], old.o[aid])
            self.assertEqual(db.read(aid)["MissileDescriptor"], {"ref": 134808})
        for i in (133641, 161991):
            self.assertEqual(db.read(i)["Actions"], old.read(i)["Actions"])
            self.assertNotIn("Operators", db.read(i))
        self.assertEqual(db.read(133639), old.read(134959))  # Mk 82
        for i in (133643, 161993):
            self.assertNotIn("GameplayBBoxBoneName", db.read(i))
        for i in (133699, 147192):
            self.assertEqual(db.read(i)["DepictionAlternatives"], old.read(i)["DepictionAlternatives"])
        for i in (133461, 134808, 141355, 141357, 161990, 133702, 147195, 111808, 112722, 112723):
            self.assertEqual(db.o[i], old.o[i])
        self.assertEqual(self.meta["full_salvo"], self.live["full_salvo"])
        self.assertEqual(self.meta["bomb_fx"]["blue"], self.live["bomb_fx"]["blue"])

    def test_visual_regressions_rejected(self):
        # Reintroduce the FPV mesh or just one former Hellfire selector.
        for oid in (133639, 133699, 147192):
            with self.subTest(oid=oid), self.assertRaises(AssertionError):
                bad = copy(self.db)
                bad.o = list(self.db.o)
                bad.o[oid] = self.src.o[oid]
                if oid == 133639:
                    projectile_visuals.verify(bad, self.meta)
                else:
                    loiter_trails.verify(bad, self.meta)

    def test_archives_and_runtime_tables(self):
        self.assertEqual(digest(OUT / NDF.name), self.meta["ndf_sha256"])
        self.assertNotEqual(digest(OUT / LOC.name), digest(LOC))
        self.assertFalse(self.meta["combat_tested"])
        for part in sections(self.db, self.meta):
            self.assertEqual((OUT / TABLE).read_text().count(part), 1)
        ub.check_unit_overlay(OUT / "campaign", OUT / NDF.name, OUT / LOC.name)
        with self.assertRaises(ValueError):
            sa.build(b"", self.meta, {})


if __name__ == "__main__":
    unittest.main()
