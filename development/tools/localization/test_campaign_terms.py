"""Tests for campaign labels that need no game files."""

import unittest

from campaign_terms import sector, unit, weapon


class CampaignNames(unittest.TestCase):
    def test_sector_numbers(self):
        self.assertEqual(sector("STRAIT 2A"), "海峡 2A")
        self.assertEqual(sector("TAIWAN NORTH 2"), "台湾北部海域2")
        self.assertEqual(sector("淡水河口"), "淡水河口")

    def test_controls(self):
        self.assertEqual(unit(" #command ZSL-10 CV"), " #command ZSL-10 指挥")
        self.assertEqual(unit(" EW20% J-16D"), " EW20% 歼-16D")
        self.assertEqual(unit("JIXIEHUA '20 #reco2"), "机械化步兵 '20 #reco2")
        self.assertIn("[登陆]", unit("ZTZ-99A [Landing]"))
        self.assertIn("[空降]", unit("ZTQ-15 [Airborne]"))

    def test_distinct_variants(self):
        self.assertEqual(unit("FPV ZU"), "FPV飞手")
        self.assertEqual(unit("FPV"), "FPV穿越机")
        self.assertEqual(unit("JLTV"), "JLTV战术车")
        self.assertEqual(unit("AB 20 JLTV [Airborne]"), "伞兵 '20 JLTV [空降]")
        self.assertEqual(unit("625E TEST"), "625E弹炮系统测试型")
        self.assertEqual(unit("STRIKE DRONE"), "攻击无人机")
        self.assertEqual(unit("ZBD-04A"), "ZBD-04A步战车")
        self.assertNotEqual(unit("ZBD-04A"), unit("ZBD-04"))

    def test_weapon_model_and_ammunition(self):
        self.assertEqual(weapon("Dual PJ-33A"), "双联PJ-33A")
        self.assertEqual(weapon("YJ-82"), "鹰击-82")
        self.assertEqual(weapon("HQ-7"), "红旗-7")
        self.assertEqual(weapon("M256 120mm APFSDS"), "M256 120毫米尾稳穿甲")
        self.assertEqual(weapon("AIM-9X Sidewinder"), "AIM-9X响尾蛇")


if __name__ == "__main__":
    unittest.main()
