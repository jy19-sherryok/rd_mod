# -*- coding: utf-8 -*-
"""生成 modern data 的单位表、价格阶梯和锚点表。

数据是手工整理的草案：每个单位只给 类别/档位/年份/速度，价格由锚点 × 档位系数算出。
运行：python "modern data/tools/build_roster.py"
"""
import csv
import os
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

# 原版 131544 实测的类别天花板；无原版对应的无人类按同类有人平台折算
ANCHORS = {
    "MBT": 180, "LT": 110, "IFV": 60, "APC": 20,
    "SPG": 130, "MLRS": 150,
    "SAM_LR": 120, "SAM_MR": 85, "SHORAD": 90, "SPAAG": 70,
    "HEL_ATK": 150, "HEL_TRN": 45,
    "FIGHTER": 200, "MULTIROLE": 180, "ATTACKER": 200, "BOMBER": 150,
    "UCAV": 150, "UAV_ISR": 60,
    "DESTROYER": 500, "CRUISER": 500, "FRIGATE": 165, "CORVETTE": 110, "USV": 60,
    "UGV": 45,
}

FACTORS = {"S": 1.00, "A": 0.85, "B": 0.70, "C": 0.55,
           "D": 0.42, "E": 0.30, "F": 0.20, "G": 0.12}

# 用户指定的例外：IFV 天花板抬到 60，并把八档拉成更细的梯度。
# 原版真正的步战上限约 40（载人梅卡瓦除外），60 是刻意超出，用于给新步战留空间。
LADDER_OVERRIDE = {
    "IFV": {"S": 60, "A": 50, "B": 40, "C": 30,
            "D": 25, "E": 20, "F": 15, "G": 10},
}

BRANCH = {
    "MBT": "TNK", "LT": "TNK",
    "IFV": "VHC", "APC": "VHC", "UGV": "VHC",
    "SPG": "SUP", "MLRS": "SUP",
    "SAM_LR": "AA", "SAM_MR": "AA", "SHORAD": "AA", "SPAAG": "AA",
    "HEL_ATK": "HEL", "HEL_TRN": "HEL",
    "FIGHTER": "AIR", "MULTIROLE": "AIR", "ATTACKER": "AIR", "BOMBER": "AIR",
    "UCAV": "AIR", "UAV_ISR": "AIR",
    "DESTROYER": "NAV", "CRUISER": "NAV", "FRIGATE": "NAV",
    "CORVETTE": "NAV", "USV": "NAV",
}

DOMAIN = {"MBT": "ground", "LT": "ground", "IFV": "ground", "APC": "ground",
          "UGV": "ground",
          "SPG": "ground", "MLRS": "ground", "SAM_LR": "ground", "SAM_MR": "ground",
          "SHORAD": "ground", "SPAAG": "ground",
          "HEL_ATK": "heli", "HEL_TRN": "heli",
          "FIGHTER": "air", "MULTIROLE": "air", "ATTACKER": "air", "BOMBER": "air",
          "UCAV": "air", "UAV_ISR": "air",
          "DESTROYER": "sea", "CRUISER": "sea", "FRIGATE": "sea",
          "CORVETTE": "sea", "USV": "sea"}

DEFAULT_SPEED = {"MBT": 45, "LT": 55, "IFV": 55, "APC": 50, "UGV": 45,
                 "SPG": 45, "MLRS": 45,
                 "SAM_LR": 50, "SAM_MR": 50, "SHORAD": 55, "SPAAG": 50,
                 "HEL_ATK": 270, "HEL_TRN": 250,
                 "FIGHTER": 950, "MULTIROLE": 950, "ATTACKER": 850, "BOMBER": 900,
                 "UCAV": 700, "UAV_ISR": 650,
                 "DESTROYER": 30, "CRUISER": 30, "FRIGATE": 28,
                 "CORVETTE": 30, "USV": 30}

COMMAND = {"DESTROYER", "CRUISER", "FRIGATE"}

# 血量：地面沿用原版 10；直升机沿用 10/8/6/4；飞机按“新重战 10、老重战/新中战 8、轻战 6、大飞机 12–15”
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
NAV_HP = {"CRUISER": 250, "DESTROYER": 175, "FRIGATE": 120,
          "CORVETTE": 50, "USV": 10}
HP_OVERRIDE = {"F-15EX": 10, "Su-35S": 10, "AC-130J": 15, "AC-130W": 15}


def unit_hp(cls, tier, name):
    if name in HP_OVERRIDE:
        return HP_OVERRIDE[name]
    if cls in HP_TIER:
        return HP_TIER[cls][tier]
    if cls in NAV_HP:
        return NAV_HP[cls]
    return 10

WHEELED = {
    # CHI
    "ZTL-11", "ZBL-08", "ZBL-09", "ZSL-92B", "ZSL-92", "ZSL-93", "WZ-551",
    "PLL-09", "PLL-05", "SH-15", "PHL-11", "SR-5", "WS-2D", "HQ-17AE",
    "HQ-7B", "HQ-7A", "HQ-7", "HQ-12", "S-400 (CHI)",
    # US
    "M1126 Stryker", "M1127 RV", "M1129 MC", "M1130 CV", "M1296 Stryker Dragoon",
    "M1128 MGS", "M1134 ATGM", "M1117", "M1278 JLTV", "M-ATV",
    "M142 HIMARS", "M-SHORAD", "Sgt Stout", "Avenger", "NASAMS", "SLAMRAAM",
    # RU
    "BTR-82A", "BTR-82AM", "BTR-80", "BTR-90", "BTR-70", "BTR-60",
    "Typhoon-K", "Typhoon-VDV",
    "Pantsir-S2", "Pantsir-S1", "S-400", "S-350", "S-300PM2", "S-300PS",
    "Tornado-G", "BM-21", "BM-21-1", "TOS-2", "2S23 Nona-SVK",
    "Iskander-M", "Marker",
}

UNITS = {
    "CHI": [
        # MBT
        ("ZTZ-100", "MBT", "S", 2025, 50, "新一代主力"),
        ("ZTZ-99A2", "MBT", "A", 2025, 50, "PPT 改进型"),
        ("ZTZ-99A", "MBT", "A", 2011, 50, "现役主力"),
        ("ZTZ-99", "MBT", "B", 2001, 50, "首代 99"),
        ("ZTZ-96B", "MBT", "B", 2016, 45, "96 系最新"),
        ("ZTZ-96A", "MBT", "C", 2006, 45, "96 系主力"),
        ("ZTZ-96", "MBT", "C", 2000, 45, "96 基础型"),
        ("ZTZ-88A", "MBT", "D", 1988, 45, "二代"),
        ("ZTZ-85-III", "MBT", "D", 1995, 50, "外贸血统"),
        ("ZTZ-79", "MBT", "E", 1979, 45, "一代改"),
        ("ZTZ-59D", "MBT", "E", 1990, 45, "59 大改"),
        ("ZTZ-69-II", "MBT", "F", 1982, 45, "一代"),
        ("ZTZ-59-II", "MBT", "F", 1982, 45, "59 系"),
        ("ZTZ-62", "MBT", "G", 1963, 40, "老轻坦"),
        # LT
        ("ZTQ-15", "LT", "A", 2018, 55, "高原轻坦"),
        ("ZTL-11", "LT", "A", 2011, 70, "轮式突击炮"),
        ("ZTD-05", "LT", "B", 2005, 55, "两栖突击炮"),
        ("ZTQ-15E", "LT", "B", 2020, 55, "外贸 VT-5"),
        ("Type 62G", "LT", "D", 1990, 50, "老轻坦"),
        # IFV
        ("ZBD-04A", "IFV", "S", 2010, 55, "履带步战"),
        ("ZBD-04", "IFV", "B", 2000, 55, "04 基础型"),
        ("ZBD-05", "IFV", "B", 2005, 55, "两栖步战"),
        ("ZBD-03", "IFV", "C", 2003, 55, "空降步战"),
        ("ZBL-08", "IFV", "A", 2009, 70, "轮式步战"),
        ("ZBL-09", "IFV", "A", 2009, 70, "轮式 30mm"),
        ("ZBD-86A", "IFV", "D", 1990, 50, "86 改"),
        ("ZBD-86", "IFV", "F", 1980, 50, "86 基础"),
        # APC
        ("ZSL-92B", "APC", "B", 1990, 60, "轮式输送"),
        ("ZSL-92", "APC", "C", 1990, 60, "92 系"),
        ("ZSL-93", "APC", "C", 1995, 60, "93 系"),
        ("ZSD-89", "APC", "D", 1989, 50, "履带输送"),
        ("WZ-551", "APC", "C", 1980, 60, "轮式"),
        ("ZSD-63", "APC", "F", 1963, 45, "老履带"),
        # SPG
        ("PLZ-05", "SPG", "S", 2007, 45, "155 自行炮"),
        ("PLZ-05B", "SPG", "A", 2020, 45, "改进型"),
        ("PLL-09", "SPG", "A", 2009, 60, "轮式 122"),
        ("SH-15", "SPG", "B", 2018, 60, "外贸 155"),
        ("PLZ-45", "SPG", "B", 1997, 45, "外贸 155"),
        ("PLZ-89", "SPG", "C", 1990, 45, "122 自行炮"),
        ("PLL-05", "SPG", "C", 2005, 60, "轮式迫榴"),
        ("PLZ-07", "SPG", "C", 2007, 45, "122 履带"),
        ("PLZ-83", "SPG", "D", 1983, 45, "152 自行炮"),
        # MLRS
        ("PHL-16", "MLRS", "S", 2019, 45, "370mm 远火"),
        ("PHL-16A", "MLRS", "A", 2022, 45, "增程型"),
        ("PHL-03", "MLRS", "A", 2004, 45, "300mm"),
        ("PHL-11", "MLRS", "B", 2011, 60, "122 模块化"),
        ("SR-5", "MLRS", "B", 2010, 60, "外贸模块化"),
        ("PHL-81", "MLRS", "C", 1980, 45, "273mm"),
        ("WS-2D", "MLRS", "C", 2010, 60, "外贸远火"),
        ("PHL-90", "MLRS", "D", 1990, 45, "122 履带"),
        # SAM_LR
        ("HQ-9B", "SAM_LR", "S", 2018, 50, "远程防空"),
        ("HQ-9", "SAM_LR", "A", 2000, 50, "首代"),
        ("S-400 (CHI)", "SAM_LR", "S", 2010, 50, "引进"),
        ("S-300PMU2", "SAM_LR", "B", 2000, 50, "引进"),
        ("HQ-19", "SAM_LR", "A", 2020, 50, "PPT 反导"),
        # SAM_MR
        ("HQ-16B", "SAM_MR", "S", 2016, 50, "中程"),
        ("HQ-16A", "SAM_MR", "A", 2010, 50, "首代"),
        ("HQ-12", "SAM_MR", "B", 2000, 50, "中近程"),
        ("HQ-6A", "SAM_MR", "C", 1990, 50, "老中程"),
        ("HQ-2J", "SAM_MR", "F", 1970, 45, "红旗 2"),
        # SHORAD
        ("HQ-17AE", "SHORAD", "S", 2018, 55, "野战近防"),
        ("HQ-17", "SHORAD", "A", 2010, 55, "履带近防"),
        ("HQ-7B", "SHORAD", "B", 2000, 50, "近程"),
        ("HQ-7A", "SHORAD", "C", 1990, 50, "近程"),
        ("HQ-7", "SHORAD", "C", 1988, 50, "原型"),
        # SPAAG
        ("PGZ-09", "SPAAG", "S", 2009, 50, "双 35"),
        ("PGZ-04A", "SPAAG", "A", 2000, 50, "弹炮合一"),
        ("PGZ-95", "SPAAG", "B", 1990, 50, "四 25"),
        ("PGZ-88", "SPAAG", "C", 1988, 50, "双 37"),
        ("PGZ-80", "SPAAG", "D", 1980, 45, "双 57"),
        # HEL_ATK
        ("Z-10ME", "HEL_ATK", "S", 2018, 260, "出口型"),
        ("Z-10", "HEL_ATK", "A", 2010, 260, "专用武直"),
        ("Z-19", "HEL_ATK", "B", 2012, 250, "轻型武直"),
        ("Z-19E", "HEL_ATK", "B", 2018, 250, "出口型"),
        ("Z-9WA", "HEL_ATK", "C", 2000, 250, "多用途"),
        ("Z-9WZ", "HEL_ATK", "C", 2000, 250, "侦察/武直"),
        # HEL_TRN
        ("Z-20", "HEL_TRN", "S", 2017, 250, "通用"),
        ("Z-8G", "HEL_TRN", "A", 2010, 250, "高原运输"),
        ("Z-8L", "HEL_TRN", "A", 2020, 250, "宽体"),
        ("Z-9", "HEL_TRN", "C", 1980, 250, "轻型"),
        ("Mi-171", "HEL_TRN", "B", 2000, 250, "引进"),
        ("Mi-8 (CHI)", "HEL_TRN", "D", 1970, 250, "引进老型"),
        # FIGHTER
        ("J-20A", "FIGHTER", "S", 2019, 1000, "五代"),
        ("J-20", "FIGHTER", "A", 2017, 1000, "首代"),
        ("J-11B", "FIGHTER", "B", 2007, 950, "重型"),
        ("J-11A", "FIGHTER", "C", 1998, 950, "国产化"),
        ("J-11", "FIGHTER", "C", 1998, 950, "引进组装"),
        ("J-10C", "FIGHTER", "A", 2017, 950, "中型"),
        ("J-10B", "FIGHTER", "B", 2013, 950, "DSI"),
        ("J-10A", "FIGHTER", "C", 2004, 950, "首代"),
        ("J-8F", "FIGHTER", "D", 2000, 950, "高空截击"),
        ("J-7G", "FIGHTER", "E", 2000, 900, "轻型"),
        ("Su-27SK", "FIGHTER", "D", 1990, 950, "引进"),
        ("Su-35 (CHI)", "FIGHTER", "A", 2016, 950, "引进"),
        # MULTIROLE
        ("J-16", "MULTIROLE", "S", 2015, 950, "重型多用途"),
        ("J-16D", "MULTIROLE", "A", 2021, 950, "电子战"),
        ("J-15", "MULTIROLE", "A", 2013, 950, "舰载"),
        ("Su-30MKK", "MULTIROLE", "C", 2000, 950, "引进"),
        ("JH-7A2", "MULTIROLE", "B", 2010, 900, "战斗轰炸"),
        ("JH-7A", "MULTIROLE", "C", 2000, 900, "基础型"),
        # ATTACKER
        ("Q-5D", "ATTACKER", "D", 1990, 800, "强击机"),
        ("Q-5L", "ATTACKER", "D", 2000, 800, "激光制导"),
        # BOMBER
        ("H-6K", "BOMBER", "S", 2011, 900, "巡航导弹"),
        ("H-6N", "BOMBER", "A", 2019, 900, "空射弹道"),
        ("H-6J", "BOMBER", "A", 2010, 900, "海航"),
        ("H-6M", "BOMBER", "B", 2000, 900, "二代"),
        # UCAV / UAV_ISR
        ("GJ-11", "UCAV", "S", 2019, 900, "隐身无人攻击机"),
        ("WZ-8", "UAV_ISR", "A", 2019, 1000, "高速侦察无人机"),
        ("WZ-7", "UAV_ISR", "A", 2010, 750, "高空长航时"),
        ("WZ-9", "UAV_ISR", "B", 2010, 700, "高空侦察"),
        ("CH-5", "UCAV", "B", 2015, 300, "察打一体"),
        ("Wing Loong II", "UCAV", "B", 2017, 300, "察打一体"),
        ("Jiu Tian", "UAV_ISR", "A", 2024, 700, "PPT 无人机母舰"),
        ("JARI-USV", "USV", "A", 2019, 42, "无人艇"),
        ("Sharp Claw", "UGV", "B", 2018, 45, "无人地面车"),
        # DESTROYER
        ("Type 055", "DESTROYER", "S", 2020, 30, "万吨大驱"),
        ("Type 052D", "DESTROYER", "A", 2014, 30, "通用"),
        ("Type 052DL", "DESTROYER", "A", 2020, 30, "加长"),
        ("Type 052C", "DESTROYER", "B", 2005, 30, "首代相控阵"),
        ("Type 051C", "DESTROYER", "C", 2006, 30, "俄式防空"),
        ("Type 956E", "DESTROYER", "C", 2000, 30, "引进"),
        # FRIGATE
        ("Type 054B", "FRIGATE", "S", 2023, 28, "新一代"),
        ("Type 054A", "FRIGATE", "A", 2008, 27, "主力"),
        ("Type 054", "FRIGATE", "B", 2005, 27, "首代"),
        ("Type 053H3", "FRIGATE", "C", 1990, 27, "老护卫"),
        ("Type 053H2G", "FRIGATE", "C", 1990, 27, "老护卫"),
        # CORVETTE
        ("Type 056A", "CORVETTE", "B", 2014, 25, "反潜"),
        ("Type 056", "CORVETTE", "C", 2013, 25, "轻护"),
        ("Type 022", "CORVETTE", "A", 2004, 40, "导弹艇"),
        ("Type 037-II", "CORVETTE", "D", 1990, 30, "导弹艇"),
    ],
    "US": [
        # MBT
        ("M1A2 SEPv3", "MBT", "S", 2017, 45, "现役主力"),
        ("M1A2 SEPv4", "MBT", "A", 2025, 45, "PPT 改进型"),
        ("M1A2 SEPv2", "MBT", "A", 2007, 45, "数字化"),
        ("M1A2C", "MBT", "B", 2019, 45, "重装改进"),
        ("M1A2", "MBT", "B", 1992, 45, "首代"),
        ("M1A1 SA", "MBT", "B", 2006, 45, "现役过渡"),
        ("M1A1 FEP", "MBT", "C", 2006, 45, "陆战队"),
        ("M1A1 AIM", "MBT", "C", 2000, 45, "翻新"),
        ("M1A1", "MBT", "D", 1985, 45, "冷战后"),
        ("M1A1 HC", "MBT", "D", 1990, 45, "重装甲"),
        # LT
        ("M10 Booker", "LT", "A", 2025, 45, "轻型坦克"),
        ("M8 AGS", "LT", "B", 2025, 45, "PPT 空降"),
        # IFV
        ("M2A4", "IFV", "S", 2018, 55, "最新步战"),
        ("XM30", "IFV", "S", 2030, 55, "PPT 新一代步战"),
        ("M2A3", "IFV", "A", 2000, 55, "数字化"),
        ("M2A2 ODS", "IFV", "B", 1990, 55, "沙漠改进"),
        ("M2A2", "IFV", "C", 1988, 55, "基础改进"),
        ("M2A1", "IFV", "C", 1986, 55, "基础型"),
        ("M2A0", "IFV", "E", 1981, 55, "最早型"),
        ("M3A3 CFV", "IFV", "B", 2000, 55, "骑兵型"),
        ("M3A2", "IFV", "C", 1990, 55, "骑兵型"),
        ("M1296 Stryker Dragoon", "IFV", "A", 2018, 70, "轮式 30mm"),
        ("M1128 MGS", "IFV", "C", 2002, 70, "轮式 105mm"),
        ("M1134 ATGM", "IFV", "C", 2003, 70, "轮式反坦克"),
        # APC
        ("M1126 Stryker", "APC", "B", 2002, 70, "轮式输送"),
        ("M1127 RV", "APC", "C", 2003, 70, "侦察型底盘"),
        ("M1129 MC", "APC", "C", 2003, 70, "迫击炮型"),
        ("M1130 CV", "APC", "C", 2003, 70, "指挥型"),
        ("M1135 NBC", "APC", "C", 2003, 70, "三防型"),
        ("M113A3", "APC", "C", 1987, 45, "履带输送"),
        ("M113A2", "APC", "D", 1979, 45, "老履带"),
        ("M113A1", "APC", "E", 1964, 45, "老履带"),
        ("M1117", "APC", "D", 1999, 60, "轮式装甲车"),
        ("M1278 JLTV", "APC", "C", 2015, 60, "轻型战术车"),
        ("M-ATV", "APC", "C", 2009, 60, "防雷车"),
        # SPG
        ("M109A7", "SPG", "S", 2013, 45, "155 自行炮"),
        ("M109A6", "SPG", "A", 1994, 45, "帕拉丁"),
        ("M109A5", "SPG", "B", 1979, 45, "老型"),
        # MLRS
        ("M270A2", "MLRS", "S", 2017, 45, "履带火箭炮"),
        ("M270A1", "MLRS", "A", 2000, 45, "改进型"),
        ("M142 HIMARS", "MLRS", "A", 2010, 70, "轮式火箭炮"),
        # SAM_LR
        ("Patriot PAC-3 MSE", "SAM_LR", "S", 2015, 45, "增程拦截"),
        ("Patriot PAC-3", "SAM_LR", "A", 2001, 45, "中段拦截"),
        ("Patriot PAC-2", "SAM_LR", "B", 1990, 45, "老弹"),
        ("THAAD", "SAM_LR", "A", 2008, 45, "PPT 末段反导"),
        # SAM_MR
        ("NASAMS", "SAM_MR", "A", 2005, 60, "中程防空"),
        ("SLAMRAAM", "SAM_MR", "B", 2025, 60, "PPT 轮式中程"),
        # SHORAD
        ("M-SHORAD", "SHORAD", "S", 2019, 60, "轮式近防"),
        ("Avenger", "SHORAD", "B", 1990, 45, "毒刺发射车"),
        ("M6 Linebacker", "SHORAD", "D", 1997, 55, "老近防"),
        ("M163 VADS", "SHORAD", "F", 1969, 45, "老高炮"),
        # SPAAG
        ("Sgt Stout", "SPAAG", "S", 2024, 60, "轮式 30mm"),
        ("C-RAM", "SPAAG", "A", 2005, 60, "PPT 反火箭"),
        # HEL_ATK
        ("AH-64E", "HEL_ATK", "S", 2011, 280, "阿帕奇守护者"),
        ("AH-64D", "HEL_ATK", "A", 1995, 270, "长弓"),
        ("AH-1Z", "HEL_ATK", "A", 2010, 270, "蝰蛇"),
        ("AH-1W", "HEL_ATK", "C", 1986, 260, "超级眼镜蛇"),
        ("AH-6M", "HEL_ATK", "D", 2000, 250, "小鸟"),
        # HEL_TRN
        ("UH-60M", "HEL_TRN", "S", 2006, 270, "通用"),
        ("UH-60L", "HEL_TRN", "B", 1989, 270, "老型"),
        ("UH-1Y", "HEL_TRN", "A", 2010, 260, "通用"),
        ("UH-72", "HEL_TRN", "B", 2006, 250, "轻型"),
        ("CH-47F", "HEL_TRN", "A", 2007, 260, "重型运输"),
        ("CH-53K", "HEL_TRN", "S", 2022, 270, "重型运输"),
        ("CH-53E", "HEL_TRN", "B", 1981, 260, "老重型"),
        ("V-22", "HEL_TRN", "A", 2007, 280, "倾转旋翼"),
        # FIGHTER
        ("F-22A", "FIGHTER", "S", 2005, 1000, "五代制空"),
        ("F-35A", "FIGHTER", "A", 2016, 950, "五代多用途"),
        ("F-15EX", "FIGHTER", "A", 2021, 950, "重型制空"),
        ("F-15C", "FIGHTER", "B", 1979, 950, "老制空"),
        ("F-15D", "FIGHTER", "C", 1984, 950, "双座"),
        ("F-16C Blk50", "FIGHTER", "B", 1991, 950, "轻型制空"),
        ("F-16C Blk52", "FIGHTER", "B", 1994, 950, "轻型制空"),
        ("F-16V", "FIGHTER", "B", 2015, 950, "改进型"),
        ("F-16A", "FIGHTER", "D", 1979, 950, "老轻型"),
        # MULTIROLE
        ("F-35B", "MULTIROLE", "A", 2015, 950, "短距起降"),
        ("F-35C", "MULTIROLE", "A", 2019, 950, "舰载"),
        ("F/A-18E/F", "MULTIROLE", "A", 2001, 950, "舰载多用途"),
        ("F/A-18F", "MULTIROLE", "A", 2001, 950, "双座舰载"),
        ("F/A-18C", "MULTIROLE", "C", 1987, 950, "老舰载"),
        ("EA-18G", "MULTIROLE", "A", 2009, 950, "电子战"),
        ("EA-6B", "MULTIROLE", "D", 1971, 900, "老电子战"),
        ("F-15E", "MULTIROLE", "B", 1989, 950, "打击鹰"),
        ("F-16C Blk30", "MULTIROLE", "C", 1987, 950, "老多用途"),
        # ATTACKER
        ("A-10C", "ATTACKER", "A", 2010, 700, "对地攻击"),
        ("A-10A", "ATTACKER", "C", 1977, 700, "老攻击机"),
        ("AC-130J", "ATTACKER", "B", 2017, 600, "炮艇机"),
        ("AC-130W", "ATTACKER", "B", 2010, 600, "炮艇机"),
        # BOMBER
        ("B-21", "BOMBER", "S", 2025, 900, "PPT 隐身轰炸机"),
        ("B-2A", "BOMBER", "S", 1997, 900, "隐身轰炸机"),
        ("B-1B", "BOMBER", "A", 1986, 900, "超音速"),
        ("B-52H", "BOMBER", "B", 1961, 900, "老轰炸机"),
        # UCAV / UAV_ISR
        ("MQ-9 Reaper", "UCAV", "A", 2007, 400, "察打一体"),
        ("MQ-1C Gray Eagle", "UCAV", "B", 2009, 300, "察打一体"),
        ("RQ-4 Global Hawk", "UAV_ISR", "A", 2001, 650, "高空侦察"),
        ("MQ-25 Stingray", "UAV_ISR", "A", 2024, 700, "舰载加油无人机"),
        ("XQ-58A Valkyrie", "UCAV", "A", 2019, 900, "忠诚僚机"),
        ("X-47B", "UCAV", "B", 2013, 900, "舰载验证机"),
        ("Sea Hunter", "USV", "A", 2016, 27, "反潜无人艇"),
        ("M5 Ripsaw", "UGV", "B", 2019, 60, "无人战车"),
        # CRUISER
        ("Ticonderoga", "CRUISER", "A", 1986, 30, "提康德罗加"),
        # DESTROYER
        ("Arleigh Burke Flight III", "DESTROYER", "S", 2018, 30, "伯克 III"),
        ("Arleigh Burke Flight IIA", "DESTROYER", "A", 2000, 30, "伯克 IIA"),
        ("Arleigh Burke Flight I", "DESTROYER", "B", 1991, 30, "伯克 I"),
        ("Zumwalt", "DESTROYER", "A", 2016, 30, "朱姆沃尔特"),
        # FRIGATE
        ("Constellation", "FRIGATE", "A", 2026, 26, "新一代护卫舰"),
        ("Perry", "FRIGATE", "C", 1977, 26, "老护卫舰"),
        # CORVETTE
        ("LCS Freedom", "CORVETTE", "B", 2010, 40, "濒海战斗舰"),
        ("LCS Independence", "CORVETTE", "B", 2010, 40, "濒海战斗舰"),
        ("Cyclone", "CORVETTE", "D", 1993, 35, "巡逻艇"),
    ],
    "URSS": [
        # MBT
        ("T-14 Armata", "MBT", "S", 2015, 50, "新一代"),
        ("T-90M", "MBT", "A", 2017, 45, "现役主力"),
        ("T-90A", "MBT", "B", 2005, 45, "现役"),
        ("T-80BVM", "MBT", "A", 2017, 50, "燃气轮机改"),
        ("T-80BV", "MBT", "C", 1985, 50, "老燃气轮机"),
        ("T-80U", "MBT", "C", 1985, 50, "老型"),
        ("T-80B", "MBT", "D", 1978, 50, "更老型"),
        ("T-72B3M", "MBT", "B", 2014, 45, "升级存量"),
        ("T-72B3", "MBT", "C", 2013, 45, "升级存量"),
        ("T-72B2", "MBT", "C", 2006, 45, "PPT 改进"),
        ("T-72B1", "MBT", "D", 1984, 45, "老型"),
        ("T-72B", "MBT", "D", 1985, 45, "老型"),
        ("T-72A", "MBT", "E", 1979, 45, "老型"),
        ("T-62M", "MBT", "F", 1983, 40, "库存改造"),
        ("T-55M", "MBT", "G", 1970, 40, "库存"),
        # LT
        ("2S25M", "LT", "A", 2018, 50, "空降反坦克炮"),
        ("2S25", "LT", "B", 2005, 50, "空降反坦克炮"),
        ("BMD-4M", "LT", "B", 2010, 50, "空降战车"),
        # IFV
        ("BMP-3M", "IFV", "S", 2010, 50, "履带步战"),
        ("T-15 Armata", "IFV", "S", 2020, 55, "重型步战"),
        ("BMP-3", "IFV", "A", 1987, 50, "履带步战"),
        ("BMP-2M", "IFV", "B", 2010, 50, "升级"),
        ("BMP-2", "IFV", "C", 1980, 50, "老型"),
        ("BMP-1AM", "IFV", "D", 2018, 50, "库存改造"),
        ("BMD-3", "IFV", "C", 1990, 50, "空降"),
        ("BMD-2", "IFV", "D", 1985, 50, "空降"),
        ("BMD-1", "IFV", "G", 1969, 50, "老空降"),
        ("Kurganets-25", "IFV", "A", 2015, 55, "新平台"),
        # APC
        ("BTR-82A", "APC", "S", 2011, 60, "轮式输送"),
        ("BTR-82AM", "APC", "B", 2013, 60, "升级"),
        ("BTR-80", "APC", "B", 1986, 60, "轮式输送"),
        ("BTR-90", "APC", "B", 2004, 60, "轮式"),
        ("BTR-70", "APC", "D", 1972, 60, "老轮式"),
        ("BTR-60", "APC", "F", 1960, 50, "老轮式"),
        ("Typhoon-K", "APC", "B", 2014, 60, "防雷车"),
        ("Typhoon-VDV", "APC", "B", 2015, 60, "空降防雷"),
        ("MT-LB", "APC", "D", 1970, 45, "履带输送"),
        # SPG
        ("2S35 Koalitsiya", "SPG", "S", 2015, 45, "152 自行炮"),
        ("2S19M2", "SPG", "A", 2012, 45, "改进型"),
        ("2S19", "SPG", "B", 1989, 45, "152 自行炮"),
        ("2S19M1", "SPG", "B", 2000, 45, "改进型"),
        ("2S34 Khosta", "SPG", "C", 2008, 60, "120 迫榴"),
        ("2S3M", "SPG", "C", 1975, 45, "152 老型"),
        ("2S1", "SPG", "D", 1972, 45, "122 老型"),
        ("2S7M", "SPG", "C", 1983, 45, "203 重炮"),
        ("2S31 Vena", "SPG", "C", 2010, 45, "120 迫榴"),
        ("2S23 Nona-SVK", "SPG", "D", 1990, 60, "轮式迫榴"),
        # MLRS
        ("Tornado-S", "MLRS", "S", 2019, 45, "300mm 远火"),
        ("Tornado-G", "MLRS", "A", 2010, 60, "122 模块化"),
        ("BM-30 Smerch", "MLRS", "A", 1989, 45, "300mm"),
        ("BM-27 Uragan", "MLRS", "B", 1977, 45, "220mm"),
        ("BM-21 Grad", "MLRS", "C", 1963, 45, "122mm"),
        ("BM-21-1", "MLRS", "C", 2000, 60, "轮式改进"),
        ("TOS-1A", "MLRS", "A", 2001, 45, "温压"),
        ("TOS-2", "MLRS", "A", 2020, 60, "PPT 轮式温压"),
        ("Iskander-M", "MLRS", "A", 2006, 60, "战术弹道"),
        # SAM_LR
        ("S-500", "SAM_LR", "S", 2025, 50, "PPT 远程"),
        ("S-400", "SAM_LR", "S", 2007, 50, "远程防空"),
        ("S-350", "SAM_LR", "A", 2019, 50, "中远程"),
        ("S-300V4", "SAM_LR", "A", 2014, 50, "陆军远程"),
        ("S-300PM2", "SAM_LR", "B", 2010, 50, "老型改进"),
        ("S-300V", "SAM_LR", "B", 1983, 50, "陆军远程"),
        ("S-300PS", "SAM_LR", "C", 1984, 50, "老型"),
        # SAM_MR
        ("Buk-M3", "SAM_MR", "S", 2016, 50, "中程"),
        ("Buk-M2", "SAM_MR", "A", 2008, 50, "中程"),
        ("Buk-M1-2", "SAM_MR", "A", 1998, 50, "中程"),
        ("Buk-M1", "SAM_MR", "B", 1983, 50, "老中程"),
        ("Kub-M4", "SAM_MR", "D", 2000, 50, "老中程"),
        # SHORAD
        ("Pantsir-S2", "SHORAD", "S", 2015, 60, "弹炮合一"),
        ("Pantsir-S1", "SHORAD", "A", 2012, 60, "弹炮合一"),
        ("Tor-M2", "SHORAD", "A", 2016, 55, "近程"),
        ("Tor-M1", "SHORAD", "B", 1991, 55, "近程"),
        ("OSA-AKM", "SHORAD", "C", 1975, 50, "老近程"),
        ("Strela-10M4", "SHORAD", "D", 2000, 50, "老近程"),
        # SPAAG
        ("2S38", "SPAAG", "S", 2023, 50, "PPT 57mm"),
        ("Tunguska-M1", "SPAAG", "A", 1990, 50, "弹炮合一"),
        ("Tunguska", "SPAAG", "B", 1982, 50, "老型"),
        ("Shilka", "SPAAG", "C", 1965, 45, "老高炮"),
        # HEL_ATK
        ("Ka-52M", "HEL_ATK", "S", 2020, 280, "重型武直"),
        ("Ka-52", "HEL_ATK", "A", 2011, 280, "共轴双旋翼"),
        ("Mi-28NM", "HEL_ATK", "A", 2016, 270, "重型武直"),
        ("Mi-28N", "HEL_ATK", "B", 2009, 270, "重型武直"),
        ("Mi-35M", "HEL_ATK", "B", 2005, 260, "多用途"),
        ("Ka-50", "HEL_ATK", "C", 1995, 270, "单座"),
        ("Mi-24P", "HEL_ATK", "D", 1981, 260, "老武直"),
        ("Mi-24V", "HEL_ATK", "D", 1976, 260, "老武直"),
        # HEL_TRN
        ("Mi-8AMTSh", "HEL_TRN", "A", 2010, 270, "突击运输"),
        ("Mi-17V-5", "HEL_TRN", "A", 2000, 260, "运输"),
        ("Mi-8MTV-5", "HEL_TRN", "A", 2000, 260, "运输"),
        ("Mi-26", "HEL_TRN", "B", 1983, 250, "重型运输"),
        ("Ka-27", "HEL_TRN", "C", 1980, 250, "舰载反潜"),
        ("Ka-60", "HEL_TRN", "C", 2010, 250, "轻型"),
        ("Mi-8MT", "HEL_TRN", "C", 1975, 250, "老型"),
        ("Mi-2", "HEL_TRN", "G", 1965, 200, "老轻型"),
        # FIGHTER
        ("Su-57", "FIGHTER", "S", 2020, 1000, "五代"),
        ("Su-35S", "FIGHTER", "A", 2014, 950, "重型"),
        ("Su-30SM2", "FIGHTER", "A", 2020, 950, "海军/改进"),
        ("Su-27SM3", "FIGHTER", "B", 2010, 950, "改进"),
        ("Su-27SM", "FIGHTER", "B", 2004, 950, "改进"),
        ("MiG-31BM", "FIGHTER", "B", 2011, 950, "高空截击"),
        ("MiG-31B", "FIGHTER", "C", 1990, 950, "老截击"),
        ("MiG-29SMT", "FIGHTER", "C", 2004, 950, "轻型"),
        ("MiG-29", "FIGHTER", "C", 1983, 950, "老轻型"),
        ("Su-27", "FIGHTER", "C", 1985, 950, "老重型"),
        # MULTIROLE
        ("Su-30SM", "MULTIROLE", "A", 2012, 950, "多用途"),
        ("Su-34", "MULTIROLE", "A", 2014, 900, "战斗轰炸"),
        ("MiG-29K", "MULTIROLE", "B", 2010, 950, "舰载"),
        ("Su-24M", "MULTIROLE", "C", 1983, 900, "老战斗轰炸"),
        ("Su-24MR", "MULTIROLE", "C", 1983, 900, "侦察改型"),
        ("Su-30M2", "MULTIROLE", "C", 2010, 950, "双座"),
        # ATTACKER
        ("Su-25SM3", "ATTACKER", "A", 2016, 800, "攻击机"),
        ("Su-25", "ATTACKER", "B", 1981, 800, "老攻击机"),
        ("Su-25UB", "ATTACKER", "D", 1985, 800, "双座"),
        # BOMBER
        ("Tu-160M", "BOMBER", "S", 2022, 900, "战略轰炸机"),
        ("Tu-95MS", "BOMBER", "A", 1984, 900, "老战略"),
        ("Tu-22M3", "BOMBER", "B", 1983, 900, "中程"),
        ("PAK DA", "BOMBER", "S", 2025, 900, "PPT 隐身"),
        # UCAV / UAV_ISR
        ("S-70 Okhotnik", "UCAV", "S", 2019, 1000, "隐身无人攻击机"),
        ("Orion", "UCAV", "B", 2020, 250, "察打一体"),
        ("Sirius", "UAV_ISR", "B", 2025, 600, "PPT 侦察无人机"),
        ("Uran-9", "UGV", "B", 2016, 40, "无人战车"),
        ("Marker", "UGV", "B", 2021, 60, "无人战车"),
        # CRUISER
        ("Kirov", "CRUISER", "S", 1980, 30, "核动力巡洋舰"),
        ("Slava", "CRUISER", "A", 1983, 30, "光荣级"),
        # DESTROYER
        ("Sovremenniy", "DESTROYER", "A", 1980, 30, "现代级"),
        ("Udaloy II", "DESTROYER", "A", 1991, 30, "无畏 II"),
        ("Udaloy I", "DESTROYER", "B", 1980, 30, "无畏 I"),
        # FRIGATE
        ("Admiral Gorshkov", "FRIGATE", "A", 2018, 28, "22350 型"),
        ("Admiral Grigorovich", "FRIGATE", "A", 2016, 28, "11356 型"),
        ("Neustrashimiy", "FRIGATE", "B", 1990, 28, "11540 型"),
        ("Krivak", "FRIGATE", "D", 1970, 28, "1135 型"),
        # CORVETTE
        ("Gremyashchiy", "CORVETTE", "A", 2020, 30, "20385 型"),
        ("Steregushchiy", "CORVETTE", "A", 2008, 30, "20380 型"),
        ("Karakurt", "CORVETTE", "B", 2018, 30, "22800 型"),
        ("Buyan-M", "CORVETTE", "B", 2010, 28, "21631 型"),
        ("Alexandrit", "CORVETTE", "C", 2016, 30, "12700 型"),
        ("Tarantul", "CORVETTE", "C", 1980, 40, "1241 型"),
        ("Nanuchka", "CORVETTE", "D", 1970, 30, "1234 型"),
    ],
}


def price(cls, tier):
    if cls in LADDER_OVERRIDE:
        return LADDER_OVERRIDE[cls][tier]
    raw = ANCHORS[cls] * FACTORS[tier]
    return max(5, int(round(raw / 5.0)) * 5)


def build():
    os.makedirs(DATA, exist_ok=True)
    rows = []
    for country, units in UNITS.items():
        for item in units:
            name, cls, tier, year = item[0], item[1], item[2], item[3]
            speed = item[4] if len(item) > 4 and item[4] is not None else DEFAULT_SPEED[cls]
            note = item[5] if len(item) > 5 else ""
            domain = DOMAIN[cls]
            road = ""
            bonus = ""
            unit = "km/h"
            if domain == "ground":
                road = 150 if name in WHEELED else 110
                bonus = round(road / float(speed) - 1, 2)
            elif domain == "sea":
                unit = "kt"
            rows.append({
                "country": country, "unit": name, "branch": BRANCH[cls],
                "class": cls, "tier": tier, "year": year,
                "hp": unit_hp(cls, tier, name),
                "price": price(cls, tier),
                "command": 1 if cls in COMMAND else 0, "domain": domain,
                "speed_base": speed, "speed_unit": unit,
                "road_kmh": road, "road_bonus": bonus, "note": note,
            })

    fields = ["country", "unit", "branch", "class", "tier", "year", "hp", "price",
              "command", "domain", "speed_base", "speed_unit", "road_kmh",
              "road_bonus", "note"]
    with open(os.path.join(DATA, "roster.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    with open(os.path.join(DATA, "price_ladder.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["class", "S", "A", "B", "C", "D", "E", "F", "G"])
        for cls in ANCHORS:
            w.writerow([cls] + [price(cls, t) for t in "SABCDEFG"])

    anchors = {
        "MBT": ("M1A2 ABRAMS", 180, "TNK", "Main Gun"),
        "LT": ("CHIMERA", 110, "VHC", "Main Gun"),
        "IFV": ("", 60, "VHC", "Autocannon"),
        "APC": ("", 20, "VHC", "MMG"),
        "SPG": ("2S19 MSTA-S", 130, "SUP", "Howitzer"),
        "MLRS": ("M270 ATACMS", 150, "SUP", "MLRS"),
        "SAM_LR": ("PATRIOT", 120, "SUP", "SAM"),
        "SAM_MR": ("9K37 BUK-M1", 85, "SUP", "SAM"),
        "SHORAD": ("2K22 TUNGUSKA-M", 90, "SUP", "Twin Autocannon"),
        "SPAAG": ("", 70, "SUP", "Quad Autocannon"),
        "HEL_ATK": ("Ka-50 AKULA", 150, "HEL", "Autocannon"),
        "HEL_TRN": ("", 45, "HEL", "MMG"),
        "FIGHTER": ("Su-27M", 200, "PLN", "Autocannon"),
        "MULTIROLE": ("RAFALE C F1", 180, "PLN", "Autocannon"),
        "ATTACKER": ("Su-25T", 200, "PLN", "Autocannon"),
        "BOMBER": ("F-117 NIGHTHAWK", 150, "PLN", "HE Bomb"),
        "UCAV": ("", 150, "PLN", "无人攻击机"),
        "UAV_ISR": ("", 60, "PLN", "无人侦察机"),
        "DESTROYER": ("#command SOVREMENNIY", 500, "NAV", "Naval Gun"),
        "CRUISER": ("#command SOVREMENNIY", 500, "NAV", "Naval Gun"),
        "FRIGATE": ("#command OLIVER HAZARD PERRY", 165, "NAV", "Naval Gun"),
        "CORVETTE": ("HUJIAN", 110, "NAV", "Naval Auto-cannon"),
        "USV": ("", 60, "NAV", "无人艇"),
        "UGV": ("", 45, "VHC", "无人地面车"),
    }
    with open(os.path.join(DATA, "price_anchors.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["class", "branch", "anchor_unit", "anchor_price",
                    "game_category", "primary_weapon", "evidence"])
        for cls, (unit, value, cat, weapon) in anchors.items():
            if cls in ("UCAV", "UAV_ISR", "USV", "UGV"):
                ev = "无原版对应，按同类有人平台折算"
            else:
                ev = "原版 131544 同类最高价"
            w.writerow([cls, BRANCH[cls], unit, value, cat, weapon, ev])

    print("units:", len(rows))
    print("by country:", dict(Counter(r["country"] for r in rows)))
    print("by branch:", dict(Counter(r["branch"] for r in rows)))
    print("by class:", dict(Counter(r["class"] for r in rows)))


if __name__ == "__main__":
    build()
