"""Asset-free regression checks for the localization inventory."""

import csv
import unittest

from inventory import TOOLS, UNITS, draft_text, rows, unit_terms


class InventoryTest(unittest.TestCase):
    def test_scope_and_grouping(self):
        live = {
            (UNITS, b"12345678"): {"us": " EW20% J-16D", "tc": " EW20% J-16D"},
            (UNITS, b"12345679"): {"us": " EW20% J-16D", "tc": " EW20% J-16D"},
            (UNITS, b"12345680"): {"us": "EW20% J-16D", "tc": "EW20% J-16D"},
            ("ui.dic", b"12345678"): {"us": "UNLOAD", "tc": "卸下"},
        }
        delta = list(rows({}, live, None))
        self.assertEqual(len(delta), 4)
        self.assertEqual(sorted(t["uses"] for t in unit_terms(delta)), [1, 2])
        self.assertEqual(delta[-1]["token_hex"], "0x3132333435363738")
        self.assertEqual(delta[-1]["tc"], "卸下")

    def test_stale_and_missing(self):
        key = ("ui.dic", b"11111111")
        base = {key: {"us": "old", "tc": "舊"}}
        for current, state in [
            ({"us": "new", "tc": "舊"}, "check_old_tc"),
            ({"us": "new"}, "missing"),
            ({"us": "", "tc": ""}, "empty"),
        ]:
            item = next(rows(base, {key: current}, None))
            self.assertEqual(item["comparison"], state)

    def test_preserve_controls(self):
        sample = "#3vs3 台灣\n%1 #lower{%2}"
        self.assertEqual(
            draft_text(sample, lambda s: s.replace("灣", "湾")),
            "#3vs3 台湾\n%1 #lower{%2}",
        )
        with self.assertRaises(ValueError):
            draft_text(sample, lambda s: s.replace("%2", "%3"))

    def test_terms(self):
        with (TOOLS.parents[1] / "localization/terms.csv").open(
            encoding="utf-8-sig", newline=""
        ) as src:
            terms = list(csv.DictReader(src))
        self.assertTrue(terms)
        self.assertEqual(len({t["key"] for t in terms}), len(terms))
        for term in terms:
            self.assertNotIn(None, term)
            self.assertTrue(all(term.values()))
            self.assertIn(term["policy"], ("review", "keep", "approved"))


if __name__ == "__main__":
    unittest.main()
