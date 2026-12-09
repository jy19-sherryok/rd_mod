# -*- coding: utf-8 -*-
"""用原版伤害矩阵 + 桌面公式表验算 modern data 的战斗阈值（只读）。

矩阵与桌面表（Desktop/Red Dragon/动能穿甲表.png、化学穿甲表.png、
KE,AP,HEAT伤害公式.jpg）互相校验；公式可外推到表格之外。
运行：python "modern data/tools/combat_math.py"
"""
import csv
import math
import os
import sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(os.path.dirname(ROOT), "development", "baseline", "131544",
                  "RedDragon_131544.sqlite")

HE_ROW = 3
DEFAULT_HP = 10

# 飞机/直升机血量梯度：新重战 10、老重战/新中战 8、轻战 6、大飞机 12–15
HP_TIER = {
    "FIGHTER": {"S": 10, "A": 8, "B": 8, "C": 6, "D": 6, "E": 6, "F": 4, "G": 4},
    "MULTIROLE": {"S": 10, "A": 10, "B": 8, "C": 6, "D": 4, "E": 4, "F": 4, "G": 4},
    "ATTACKER": {"S": 10, "A": 10, "B": 8, "C": 6, "D": 4, "E": 4, "F": 4, "G": 4},
    "BOMBER": {"S": 15, "A": 15, "B": 12, "C": 12, "D": 8, "E": 8, "F": 8, "G": 8},
    "UCAV": {"S": 8, "A": 8, "B": 6, "C": 4, "D": 4, "E": 4, "F": 4, "G": 4},
    "UAV_ISR": {"S": 10, "A": 8, "B": 6, "C": 6, "D": 4, "E": 4, "F": 4, "G": 4},
    "HEL_ATK": {"S": 10, "A": 8, "B": 8, "C": 6, "D": 4, "E": 4, "F": 4, "G": 4},
    "HEL_TRN": {"S": 10, "A": 10, "B": 8, "C": 6, "D": 4, "E": 4, "F": 4, "G": 4},
}

# 桌面公式图：HEAT 27-30 穿 vs 20-24 甲的特例（高穿值上翘 0.5）
HEAT_SPECIAL = {
    (27, 20): 4.5, (27, 21): 4.5, (27, 22): 3.5, (27, 23): 3.0, (27, 24): 2.5,
    (28, 20): 5.0, (28, 21): 5.0, (28, 22): 4.5, (28, 23): 3.5, (28, 24): 3.0,
    (29, 20): 5.5, (29, 21): 5.5, (29, 22): 5.0, (29, 23): 4.5, (29, 24): 3.5,
    (30, 20): 6.0, (30, 21): 6.0, (30, 22): 5.5, (30, 23): 5.0, (30, 24): 4.5,
}

# 新体系八档：正面装甲 / 主炮 AP / 反坦克导弹 (AP, Physical) / 防空 / 高炮 / 飞机装甲
ARMOR = {"S": 27, "A": 25, "B": 23, "C": 21, "D": 18, "E": 15, "F": 11, "G": 7}
GUN_AP = {"S": 28, "A": 26, "B": 24, "C": 22, "D": 18, "E": 15, "F": 12, "G": 9}
ATGM = {"S": (32, 1.5), "A": (30, 1.2), "B": (28, 1.0), "C": (26, 1.0),
        "D": (21, 1.0), "E": (18, 1.0), "F": (14, 1.0), "G": (10, 1.0)}
SAM = {"S": 20, "A": 16, "B": 13, "C": 10, "D": 8, "E": 6, "F": 4, "G": 3}
AAA = {"S": 3.5, "A": 3.0, "B": 2.5, "C": 2.0, "D": 1.5,
       "E": 1.2, "F": 1.0, "G": 0.8}
AIR_ARMOR = {"S": 2, "A": 2, "B": 2, "C": 0, "D": 0, "E": 0, "F": 0, "G": 0}


def load_matrix():
    con = sqlite3.connect(DB)
    rows = con.execute(
        "select row_code, column_index, value from damage_matrix "
        "where container=112746").fetchall()
    con.close()
    return {(r, c): v for r, c, v in rows}


DM = load_matrix()


def ke(ap, armor):
    """动能公式：0 甲 2AP，1 甲 AP，甲 > AP 为 0，其余 (AP-甲)/2+1。"""
    if armor == 0:
        return 2.0 * ap
    if armor == 1:
        return float(ap)
    if armor > ap:
        return 0.0
    return (ap - armor) / 2.0 + 1.0


def heat(ap, armor):
    """化学公式：0 甲 2AP，1 甲 AP，穿-甲 >=14 秒杀，10-13 每点 -1，1-9 每点 -0.5。"""
    if armor == 0:
        return 2.0 * ap
    if armor == 1:
        return float(ap)
    if (ap, armor) in HEAT_SPECIAL:
        return HEAT_SPECIAL[(ap, armor)]
    d = ap - armor
    if d <= 0:
        return 1.0          # HEAT 保底 1 点
    if d <= 9:
        return d / 2.0 + 1.0
    return float(d - 4)     # 10-13 -> 6-9；>=14 -> >=10


def he(armor, physical):
    """HE：0-1 甲 100%，2 甲 40%……14+ 1%。矩阵只到 25 甲，26+ 按 1%。"""
    col = min(armor, 25) + 4
    return DM.get((HE_ROW, col), 0.01) * physical


def dmg(kind, ap, armor, physical=1.0):
    if kind == "KE":
        return ke(ap, armor) * physical
    if kind == "HEAT":
        return heat(ap, armor) * physical
    return he(armor, physical)


def hits(d, hp=DEFAULT_HP):
    if d <= 0:
        return 99
    return math.ceil(hp / d)


def validate():
    bad_ke = bad_heat = 0
    for ap in range(1, 31):
        for ar in range(0, 26):
            if abs(DM.get((ap + 4, ar + 4), 0) - ke(ap, ar)) > 1e-6:
                bad_ke += 1
            if abs(DM.get((ap + 34, ar + 4), 0) - heat(ap, ar)) > 1e-6:
                bad_heat += 1
    print(f"公式 vs 矩阵：KE 不符 {bad_ke} 项，HEAT 不符 {bad_heat} 项（65x30 全表）")


TARGET_FIELDS = ["country", "unit", "class", "tier", "armor_front", "armor_side",
                 "armor_rear", "armor_top", "hp", "gun_ap", "atgm_ap",
                 "atgm_phys", "sam_phys", "aaa_phys", "air_armor",
                 "gun_range_m", "atgm_range_m", "sam_range_m", "note"]

TARGETS = [
    ("CHI", "ZTZ-100", "MBT", "S", dict(armor_front=27, armor_side=13, armor_rear=6,
     armor_top=4, hp=10, gun_ap=28, atgm_ap=32, atgm_phys=1.5,
     gun_range_m=2625, atgm_range_m=3500, note="顶级坦克")),
    ("CHI", "ZTZ-99A", "MBT", "A", dict(armor_front=25, armor_side=12, armor_rear=6,
     armor_top=4, hp=10, gun_ap=26, atgm_ap=30, atgm_phys=1.2,
     gun_range_m=2450, atgm_range_m=3150, note="上一代主力")),
    ("CHI", "ZTZ-96B", "MBT", "B", dict(armor_front=23, armor_side=11, armor_rear=6,
     armor_top=4, hp=10, gun_ap=24, atgm_ap=28, atgm_phys=1.0,
     gun_range_m=2275, atgm_range_m=2800, note="低成本主力")),
    ("CHI", "ZTZ-59D", "MBT", "E", dict(armor_front=15, armor_side=7, armor_rear=4,
     armor_top=2, hp=10, gun_ap=15, atgm_ap=18, atgm_phys=1.0,
     gun_range_m=1750, atgm_range_m=2100, note="存量")),
    ("CHI", "J-20A", "FIGHTER", "S", dict(hp=10, air_armor=2, note="顶级固定翼")),
    ("CHI", "J-16", "MULTIROLE", "S", dict(hp=10, air_armor=2, note="重型多用途")),
    ("CHI", "J-10C", "FIGHTER", "B", dict(hp=8, air_armor=2, note="新型中型")),
    ("CHI", "J-7G", "FIGHTER", "E", dict(hp=6, air_armor=0, note="轻型")),
    ("CHI", "H-6K", "BOMBER", "S", dict(hp=15, air_armor=2, note="大型飞机")),
    ("CHI", "GJ-11", "UCAV", "S", dict(hp=8, air_armor=2, note="隐身无人")),
    ("CHI", "HQ-9B", "SAM_LR", "S", dict(hp=10, sam_phys=20, sam_range_m=6000,
     note="顶级防空")),
    ("CHI", "PGZ-09", "SPAAG", "S", dict(hp=10, aaa_phys=3.5, note="顶级高炮")),
    ("CHI", "Z-10ME", "HEL_ATK", "A", dict(hp=8, atgm_ap=30, atgm_phys=1.2,
     atgm_range_m=3150, note="武装直升机")),
    ("US", "M1A2 SEPv4", "MBT", "S", dict(armor_front=27, armor_side=13, armor_rear=6,
     armor_top=4, hp=10, gun_ap=28, atgm_ap=32, atgm_phys=1.5,
     gun_range_m=2625, atgm_range_m=3500, note="顶级坦克")),
    ("US", "M1A2 SEPv3", "MBT", "A", dict(armor_front=25, armor_side=12, armor_rear=6,
     armor_top=4, hp=10, gun_ap=26, atgm_ap=30, atgm_phys=1.2,
     gun_range_m=2450, atgm_range_m=3150, note="现役主力")),
    ("US", "M1A1 SA", "MBT", "B", dict(armor_front=23, armor_side=11, armor_rear=6,
     armor_top=4, hp=10, gun_ap=24, atgm_ap=28, atgm_phys=1.0,
     gun_range_m=2275, atgm_range_m=2800, note="过渡车")),
    ("US", "F-22A", "FIGHTER", "S", dict(hp=10, air_armor=2, note="顶级固定翼")),
    ("US", "F-35A", "FIGHTER", "A", dict(hp=8, air_armor=2, note="五代中型")),
    ("US", "F-15E", "MULTIROLE", "B", dict(hp=8, air_armor=2, note="四代重型")),
    ("US", "B-2A", "BOMBER", "S", dict(hp=15, air_armor=2, note="大型隐身")),
    ("US", "RQ-4 Global Hawk", "UAV_ISR", "A", dict(hp=8, air_armor=0, note="大型无人机")),
    ("US", "Patriot PAC-3 MSE", "SAM_LR", "S", dict(hp=10, sam_phys=20,
     sam_range_m=6000, note="顶级防空")),
    ("US", "AH-64E", "HEL_ATK", "S", dict(hp=10, atgm_ap=32, atgm_phys=1.5,
     atgm_range_m=3500, note="顶级 ATGM 平台")),
    ("US", "Sgt Stout", "SPAAG", "S", dict(hp=10, aaa_phys=3.0, note="顶级高炮")),
    ("URSS", "T-14 Armata", "MBT", "S", dict(armor_front=27, armor_side=13,
     armor_rear=6, armor_top=4, hp=10, gun_ap=28, atgm_ap=32, atgm_phys=1.5,
     gun_range_m=2625, atgm_range_m=3500, note="顶级坦克")),
    ("URSS", "T-90M", "MBT", "A", dict(armor_front=25, armor_side=12, armor_rear=6,
     armor_top=4, hp=10, gun_ap=26, atgm_ap=30, atgm_phys=1.2,
     gun_range_m=2450, atgm_range_m=3150, note="现役主力")),
    ("URSS", "T-72B3M", "MBT", "B", dict(armor_front=23, armor_side=11, armor_rear=6,
     armor_top=4, hp=10, gun_ap=24, atgm_ap=28, atgm_phys=1.0,
     gun_range_m=2275, atgm_range_m=2800, note="升级存量")),
    ("URSS", "Su-57", "FIGHTER", "S", dict(hp=10, air_armor=2, note="顶级固定翼")),
    ("URSS", "Su-34", "MULTIROLE", "A", dict(hp=10, air_armor=2, note="战斗轰炸")),
    ("URSS", "Tu-160M", "BOMBER", "S", dict(hp=15, air_armor=2, note="大型飞机")),
    ("URSS", "S-400", "SAM_LR", "S", dict(hp=10, sam_phys=20, sam_range_m=6000,
     note="顶级防空")),
    ("URSS", "Ka-52M", "HEL_ATK", "S", dict(hp=10, atgm_ap=32, atgm_phys=1.5,
     atgm_range_m=3500, note="顶级 ATGM 平台")),
    ("URSS", "2S38", "SPAAG", "S", dict(hp=10, aaa_phys=3.5, note="顶级高炮")),
]


def write_targets():
    path = os.path.join(ROOT, "data", "combat_targets.csv")
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=TARGET_FIELDS)
        w.writeheader()
        for country, unit, cls, tier, extra in TARGETS:
            row = {k: "" for k in TARGET_FIELDS}
            row["country"] = country
            row["unit"] = unit
            row["class"] = cls
            row["tier"] = tier
            row.update(extra)
            w.writerow(row)
    print("wrote", path, len(TARGETS), "rows")


def show(label, d, hp=DEFAULT_HP):
    print(f"{label:<50} dmg={d:5.2f}  hits={hits(d, hp):>2}")


if __name__ == "__main__":
    validate()
    print()
    show("S ATGM (32/1.5) vs S tank front 27", dmg("HEAT", 32, 27, 1.5))
    show("S ATGM vs A tank front 25", dmg("HEAT", 32, 25, 1.5))
    show("A ATGM (30/1.2) vs S tank front 27", dmg("HEAT", 30, 27, 1.2))
    show("S ATGM vs S tank side 13", dmg("HEAT", 32, 13, 1.5))
    show("S gun (AP28) vs S tank front 27", dmg("KE", 28, 27))
    show("A gun (AP26) vs S tank front 27", dmg("KE", 26, 27))
    show("S gun vs S tank side 13", dmg("KE", 28, 13))
    print()
    show("S SAM (20) vs S aircraft armor 2 / HP10", dmg("HE", 0, AIR_ARMOR["S"], SAM["S"]), 10)
    show("S SAM (20) vs new medium armor 2 / HP8", dmg("HE", 0, AIR_ARMOR["A"], SAM["S"]), 8)
    show("S SAM (20) vs light fighter armor 2 / HP6", dmg("HE", 0, AIR_ARMOR["B"], SAM["S"]), 6)
    show("S SAM (20) vs large aircraft armor 2 / HP15", dmg("HE", 0, AIR_ARMOR["S"], SAM["S"]), 15)
    show("A SAM (16) vs S aircraft armor 2 / HP10", dmg("HE", 0, AIR_ARMOR["S"], SAM["A"]), 10)
    show("B SAM (13) vs S aircraft armor 2 / HP10", dmg("HE", 0, AIR_ARMOR["S"], SAM["B"]), 10)
    show("S SAM (20) vs legacy aircraft armor 0 / HP8", dmg("HE", 0, 0, SAM["S"]), 8)
    show("S AAA (3.5) vs S aircraft armor 2 / HP10", dmg("HE", 0, AIR_ARMOR["S"], AAA["S"]), 10)
    show("S AAA (3.5) vs new medium armor 2 / HP8", dmg("HE", 0, AIR_ARMOR["S"], AAA["S"]), 8)
    show("C AAA (2.0) vs S aircraft armor 2 / HP10", dmg("HE", 0, AIR_ARMOR["S"], AAA["C"]), 10)
    print()
    print("阈值1 顶级ATGM两发击毁顶级坦克正面:",
          "PASS" if hits(dmg("HEAT", 32, 27, 1.5)) <= 2 else "FAIL")
    print("阈值2 顶级防空一发不能击毁顶级固定翼:",
          "PASS" if dmg("HE", 0, AIR_ARMOR["S"], SAM["S"]) < DEFAULT_HP else "FAIL",
          f"（一发后剩 {DEFAULT_HP - dmg('HE', 0, AIR_ARMOR['S'], SAM['S']):.1f} 点）")
    print()
    # 如果引擎把装甲截到 25、AP 截到 30，阈值是否仍然成立
    print("截断回 25/30 后：",
          f"{dmg('HEAT', 30, 25, 1.5):.2f}",
          "PASS" if hits(dmg("HEAT", 30, 25, 1.5)) <= 2 else "FAIL")
    print()
    for t in "SABCDEFG":
        print(t, "armor", ARMOR[t], "gun", GUN_AP[t], "atgm", ATGM[t],
              "sam", SAM[t], "aaa", AAA[t], "air_armor", AIR_ARMOR[t])
    print()
    write_targets()
