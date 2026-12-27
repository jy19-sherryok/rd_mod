"""Names only. Keep model numbers, years and game text commands in the same order."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "localization"


def table(name):
    rows = [s.split("\t") for s in (ROOT / name).read_text(encoding="utf8").splitlines() if s]
    assert all(len(r) == 2 for r in rows) and len(dict(rows)) == len(rows)
    return dict(rows)


UNITS = table("campaign_units.tsv")
WEAPONS = table("campaign_weapons.tsv")
PREFIXES = dict(
    KJ="空警",
    WZ="无侦",
    GJ="攻击",
    YY="运油",
    Y="运",
    J="歼",
    Z="直",
    H="轰",
    Su="苏",
    HQ="红旗",
    HJ="红箭",
    YJ="鹰击",
    PL="霹雳",
    HN="红缨",
    QW="前卫",
    TY="天燕",
    CJ="长剑",
    DF="东风",
    HF="雄风",
)
VEHICLES = dict(
    ZTZ="主战坦克",
    ZTQ="轻坦",
    ZBD="步战车",
    ZBL="轮式步战车",
    ZSD="装甲车",
    ZSL="装甲车",
    ZTD="两栖突击车",
    ZTL="突击车",
    PCL="卡车炮",
    PLZ="自行炮",
    PHL="火箭炮",
    PHZ="火箭炮",
    PGZ="自行高炮",
    PLL="迫榴炮",
    PCP="迫击炮",
    PPZ="迫击炮",
)
WORDS = {
    "CMD": "指挥",
    "CV": "指挥",
    "LOG": "补给",
    "Cargo": "补给",
    "APC": "装甲车",
    "CBRN": "防化",
    "REC": "侦察",
    "SCOUT": "侦察",
    "FSV": "火力支援",
    "TOW": "陶式",
    "HMMWV": "悍马",
    "CAN": "霰弹",
    "MP": "多用途",
    "MIX": "混装",
    "AA": "防空",
    "STRIKE": "打击",
    "ESCORT": "护航",
    "AT": "反坦克",
    "ATGM": "反坦克",
    "ASM": "反舰",
    "ASHM": "反舰",
    "CAP": "制空",
    "CAP+": "强化制空",
    "CAS": "近支",
    "SEAD": "压制",
    "EW": "电战",
    "ISR": "侦察",
    "JDAM": "卫导",
    "SDB": "小直径弹",
    "CLU": "子母弹",
    "CLUSTER": "子母弹",
    "HE": "高爆",
    "HEAT": "破甲",
    "LGB": "激光制导",
    "SMK": "烟幕",
    "BOMB": "轰炸",
    "STANDOFF": "防区外",
    "LINK": "链路",
    "AB": "空爆",
    "FO": "光纤",
    "RF": "无线",
    "RAPTOR": "猛禽",
    "LANCER": "枪骑兵",
    "SPIRIT": "幽灵",
    "VIPER": "蝰蛇",
    "GUARDIAN": "守护者",
    "PRSM": "精确打击",
    "GMLRS": "制导",
    "ATACMS": "战术弹",
    "P": "精确",
    "JLTV": "JLTV",
    "[Landing]": "[登陆]",
    "[Airborne]": "[空降]",
    "[DECK]": "[舰载]",
}
SEAS = {"NORTH": "台湾北部", "EAST": "台湾东部", "SOUTH": "台湾南部", "SOUTHWEST": "台湾西南"}


def sector(s):
    if s.startswith("STRAIT "):
        return "海峡 " + s.split()[1]
    if s.startswith("TAIWAN "):
        _, direction, *number = s.split()
        return SEAS[direction] + "海域" + "".join(number)
    return s


def model(s):
    if s in ("HF-II", "HF-III"):
        return "雄风二型" if s == "HF-II" else "雄风三型"
    family, _, num = s.partition("-")
    if num and num[0].isdigit():
        if family in PREFIXES:
            return PREFIXES[family] + "-" + num
        if family in VEHICLES:
            return s + VEHICLES[family]
    return s


def unit(s):
    # Match longest phrases before task/transport suffixes. Preserve #command and #reco.
    lead = re.match(r"(?:\s+|#command |(?:AEW|EW)\d+% |2x )*", s)[0]
    tail = re.search(r"(?: #reco\d)?\s*$", s)[0]
    raw = s[len(lead) : len(s) - len(tail)]
    words = raw.split()
    out = []
    while words:
        for n in range(len(words), 0, -1):
            key = " ".join(words[:n])
            if key in UNITS:
                out.append(UNITS[key])
                del words[:n]
                break
        else:
            key = words.pop(0)
            if key in ("JLTV", "FPV") and not out:
                out.append(key if words else {"JLTV": "JLTV战术车", "FPV": "FPV穿越机"}[key])
            elif key.split("-")[0] in VEHICLES and (out or words):
                out.append(key)
            else:
                out.append(WORDS.get(key, model(key)))
    return lead + " ".join(out) + tail


def weapon(s):
    s = s.strip()
    if s in WEAPONS:
        return WEAPONS[s]
    if "mm" in s:
        s = s.replace("mm", "毫米").replace("MORTAR HE", "迫击炮榴弹").replace("SMK (HC/RP)", "烟幕弹")
        s = s.replace("毫米CAN", "毫米霰弹").replace(" GMLRS ", " 制导 ")
        for key, value in {
            "ILLUM": "照明弹",
            "GLATGM": "炮射导弹",
            "GPMG": "通用机枪",
            "APFSDS": "尾稳穿甲",
            "HE": "榴弹",
            "MP": "多用途",
            "AP": "穿甲",
        }.items():
            if s.endswith(" " + key):
                return s[: -len(key) - 1] + value
        return s.replace("Centurion", "百夫长")
    first, *tail = s.split()
    return " ".join([model(first)] + [WORDS.get(w, w) for w in tail])
