"""Local registry regression against RD0566 and the final staged target table."""
from collections import Counter
import json
import unittest

from small_arms_stage import AircraftEditor, DLL, Edat, HEADERS, MEMBER, META, NDF, OUT, ub
from weapon_targets import link_registry
from weapon_targets.naval_salvos import installed_racks
from weapon_targets.test_lift_link import table


class LinkRegistry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = AircraftEditor(Edat(OUT / NDF.name).get(MEMBER)).db
        cls.meta = json.loads((OUT / META.name).read_bytes())
        cls.original = (HEADERS / "datalink_data.h").read_text()
        cls.result = link_registry.refresh(cls.original, cls.db, cls.meta)
        cls.rows = table(cls.result)

    def kind(self, uid):
        return self.rows.get(self.db.read(uid)["DescriptorId"])

    def test_late_targets_and_exclusions(self):
        before = table(self.original)
        self.assertEqual(len(self.rows.keys() - before.keys()), 51)
        self.assertEqual(len(before.keys() - self.rows.keys()), 9)
        self.assertEqual(Counter(self.rows.values()), {0: 376, 1: 1532, 2: 470})
        for i in (170345, 170459, 170467, 170541, 170660, 170725):
            self.assertEqual(self.kind(i), 1)
        for i in (162574, 162765, 162927, 170474, 170667, 136868):
            self.assertIsNone(self.kind(i))
        for frame in self.meta["fpv_profiles"]["airframes"]:
            self.assertIsNone(self.kind(frame["unit"]))
        for operator in self.meta["fpv_profiles"]["operators"]:
            self.assertIsNotNone(self.kind(operator["unit"]))
        self.assertEqual(self.kind(173120), 2)  # airborne FPV operators

    def test_landing_and_airborne_donor_priority(self):
        cargo = [c for c in self.meta["lift"]["cards"] if c["role"] == "AIR_CARGO"]
        self.assertEqual(len(cargo), 31)
        for card in cargo:
            self.assertIsNotNone(self.kind(card["unit"]))
            self.assertEqual(self.kind(card["unit"]), self.kind(card["donor"]))
        for i in (172850, 170689, 162786):
            self.assertEqual(self.kind(i), 0)

    def test_only_the_target_block_changes(self):
        link_registry.verify(self.result, self.db, self.meta)
        self.assertEqual(link_registry.refresh(self.result, self.db, self.meta), self.result)
        self.assertEqual(self.original.split("inline const std::array<TargetClass,")[0],
                         self.result.split("inline constexpr std::array<TargetClass,")[0])
        self.assertEqual(self.original.rsplit("}};", 1)[1], self.result.rsplit("}};", 1)[1])
        with self.assertRaises(ValueError):
            link_registry.verify(self.original, self.db, self.meta)
        lines = self.result.splitlines()
        index = next(i for i, line in enumerate(lines) if line.startswith("TargetClass{"))
        lines[index:index+2] = reversed(lines[index:index+2])
        with self.assertRaises(ValueError):
            link_registry.verify("\n".join(lines), self.db, self.meta)

    def test_staged_plugin_inputs(self):
        link_registry.verify((OUT / "datalink_data.h").read_text(), self.db, self.meta)

    def test_campaign_overlay(self):
        archive = Edat(OUT / "campaign" / ub.TIER / NDF.name)
        campaign = AircraftEditor(archive.get(MEMBER)).db
        link_registry.verify((OUT / "datalink_data.h").read_text(), campaign, self.meta)

    def test_gj2_and_low_air_permissions(self):
        rows = {r["id"]: r for r in self.meta["ammo_tags"]["ammo"]}
        archive = Edat(OUT / "campaign" / ub.TIER / NDF.name)
        for db in (self.db, AircraftEditor(archive.get(MEMBER)).db):
            mounts = {(u, a) for u, _, _, _, _, a, _ in installed_racks(db) if u in (140858, 140902)}
            self.assertEqual(mounts, {(140858, 142663), (140902, 142669)})
            for _, a in mounts:
                ammo = db.read(a)
                self.assertEqual(ammo["DescriptorId"], rows[a]["guid"])
                self.assertEqual(rows[a]["kind"], "ATGM")
                self.assertEqual("DATALINK" in rows[a]["tags"], a == 142669)
                self.assertEqual(ammo["PorteeMaximale"], 286000)
                self.assertEqual(ammo.get("PorteeMaximaleTBA", 0), 0)
            # Direct and top-attack HJ-10 records retain the low-air channel.
            for a in (141386, 141388, 142255, 163091):
                self.assertGreater(db.read(a)["PorteeMaximaleTBA"], 0)
        # A transport or attack helicopter remains a potential LINK target.
        for uid in (135407, 140669):
            self.assertEqual(self.kind(uid), 1)

    def test_compiled_table(self):
        link_registry.verify_plugin((OUT / "runtime" / DLL).read_bytes(), self.db, self.meta)
        with self.assertRaises(ValueError):
            link_registry.verify_plugin(b"MZ", self.db, self.meta)


if __name__ == "__main__":
    unittest.main()
