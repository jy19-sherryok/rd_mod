# -*- coding: utf-8 -*-
"""校验 9 台试点的武器表与伤害阈值（只读）。

运行：python "modern data/tools/weapon_check.py"
"""
import csv
import os

import combat_math as cm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

# 目标：顶级坦克正面 / 顶级飞机 / 轻甲
TARGETS = {
    "tank": (27, 10),      # armor, hp
    "air": (2, 10),
    "light": (2, 6),
    "soft": (0, 10),
}


def damage(w, target_armor):
    t = w["type"]
    fam = w["family"]
    phys = float(w["physical"] or 0)
    ap = int(w["ap"] or 0)
    if fam == "KE":
        return cm.ke(ap, target_armor)
    if fam == "HEAT":
        return cm.heat(ap, target_armor) * phys
    return cm.he(target_armor, phys)


def main():
    with open(os.path.join(DATA, "weapons.csv"), encoding="utf-8") as f:
        weapons = list(csv.DictReader(f))
    with open(os.path.join(DATA, "loadouts.csv"), encoding="utf-8") as f:
        loadouts = list(csv.DictReader(f))

    print(f"weapons {len(weapons)} / loadouts {len(loadouts)}")
    print()
    for w in weapons:
        if w["type"] in ("GUN", "HMG", "MMG") or w["family"] == "HE":
            key = "soft" if w["type"] in ("HMG", "MMG") else "air"
        elif w["type"] == "SAM" or w["type"] == "AAM":
            key = "air"
        else:
            key = "tank"
        armor, hp = TARGETS[key]
        d = damage(w, armor)
        hits = cm.hits(d, hp) if d > 0 else 99
        print(f"{w['weapon_id']:<18} {w['type']:<5} vs {key:<5} "
              f"dmg={d:5.2f} hits={hits:>2}")


if __name__ == "__main__":
    main()
