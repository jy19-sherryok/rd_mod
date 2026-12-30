"""Check the deployed cargo descriptors against the original LINK target types."""
import json
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from weapon_targets import lift
from weapon_targets.balance_overlay import Edat, MEMBER, META, NDF, ub


def table(header):
    rows = []
    for line in header.splitlines():
        if line.startswith("TargetClass{"):
            *key, kind = map(int, re.findall(r"\d+", line))
            assert len(key) == 16
            rows.append((bytes(key).hex(), kind))
    assert rows == sorted(rows) and len(rows) == len(dict(rows))
    assert f"array<TargetClass,{len(rows)}>" in header
    return dict(rows)


class CargoClasses(unittest.TestCase):
    def test_all_managed_lift_variants(self):
        report = json.loads(META.read_bytes())
        db = lift.APSEditor(Edat(NDF).get(MEMBER)).db
        def guid(i):
            return "{{" + ",".join(map(str, bytes.fromhex(db.read(i)["DescriptorId"]))) + "}}"
        header = (ub.ROOT / "development/build/weapon-targets/datalink_data.h").read_text()
        before = table(header)
        cards = report["lift"]["cards"]
        cargo = {c["guid"]: before[db.read(c["donor"])["DescriptorId"]]
                 for c in cards if c["role"] == "AIR_CARGO"}
        self.assertEqual(len(cargo), 31)
        self.assertEqual(cargo[db.read(172850)["DescriptorId"]], 0)
        # Recreate the pre-lift generator output even on a patched installation.
        hidden = {"TargetClass{" + guid(c["unit"]) + "," for c in cards if c["guid"] in cargo}
        lines = [line for line in header.splitlines() if not line.startswith(tuple(hidden))]
        base = re.sub(r"<TargetClass,\d+>", f"<TargetClass,{len(before.keys() - cargo.keys())}>",
                      "\n".join(lines) + "\n")
        fixed = lift.link_classes(base, report, guid)
        self.assertEqual(table(fixed), table(base) | cargo)
        self.assertEqual(lift.link_classes(fixed, report, guid), fixed)
        if cargo.keys() <= before.keys():
            self.assertEqual(header, fixed)


if __name__ == "__main__":
    unittest.main()
