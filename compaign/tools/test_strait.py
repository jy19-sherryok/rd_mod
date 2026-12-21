"""Check the scenario design tables without local game or map assets."""

import csv
import unittest
from collections import Counter, defaultdict
from pathlib import Path


def read(name):
    path = Path(__file__).resolve().parents[1] / "story" / (name + ".csv")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class StraitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pawns = read("strait_pawns")
        cls.units = defaultdict(list)
        for row in read("strait_units"):
            cls.units[row["棋号"]].append(row)

    def test_stock(self):
        keys = [p["棋号"] for p in self.pawns]
        # The retail _TR form switches modes on an existing inventory.
        self.assertEqual(len(keys), len({k.removesuffix("_TR") for k in keys}))
        self.assertFalse(any(k.endswith("_TR") for k in keys))
        self.assertEqual(set(keys), set(self.units))
        refs = {f["编号"] for f in read("formations")} | {"剧本"}
        cards = defaultdict(set)
        for r in read("tactical_cards"):
            cards[r["单位编号"]].add(r["游戏兵牌"])
        for r in read("china_equipment"):
            cards[r["编号"]].update(r["游戏内名称"].split("、"))
        for p in self.pawns:
            self.assertIn(p["原型索引"], refs)
            stock = []
            for u in self.units[p["棋号"]]:
                for field in ("棋子名称", "批次", "部队"):
                    self.assertEqual(u[field], p[field])
                if u["状态"] not in ("拟增", "日韩规划", "战略专用"):
                    self.assertIn(u["兵牌或用途"], cards[u["单位编号"]])
                self.assertGreater(int(u["数量"]), 0)
                self.assertEqual(bool(u["搭乘编号"]), bool(u["配属载具"]))
                ride = f'〔{u["配属载具"]}〕' if u["搭乘编号"] else ""
                stock.append(f'{u["单位名称"]}{ride}×{u["数量"]}')
            self.assertEqual("、".join(stock), p["单位与初始库存"], p["棋号"])

    def test_command(self):
        for p in self.pawns:
            key = p["棋号"]
            commanders = [u for u in self.units[key] if u["指挥单位"] == "是"]
            count = sum(int(u["数量"]) for u in commanders)
            self.assertEqual(count, int(p["指挥数"]), key)
            if p["职能"] in ("侦察", "陆航"):
                self.assertGreater(count, 0, key)
            if p["职能"] == "陆航":
                helos = {"CN-Z20C", "TW-UHC", "US-UHC", "US-UYC", "US-MHC"}
                self.assertTrue(all(u["单位编号"] in helos for u in commanders), key)
            if p["指挥编制"] == "拆分无指挥" or (
                p["职能"] in ("炮兵", "火箭炮", "火力", "后勤")
                and p["指挥编制"] != "独立部队指挥"
            ):
                self.assertEqual(count, 0, key)

    def test_arrivals(self):
        for side, minimum in (("红", 106), ("蓝", 90)):
            main = {
                p["单位与初始库存"] for p in self.pawns
                if p["阵营"] == side and p["批次"] in ("开局在场", "开局购买", "双岛达成", "第三天")
            }
            self.assertGreaterEqual(len(main), minimum)
        reserves = [p for p in self.pawns if p["职能"] == "后备"]
        cities = "台北 新北 基隆 桃园 新竹 苗栗 台中 彰化 南投 云林 嘉义 台南 高雄 屏东 宜兰 花莲 台东"
        expected = Counter(cities.split() + "台北 新北 桃园 台中 台南 高雄".split())
        self.assertEqual(Counter(p["战区"] for p in reserves), expected)
        for p in reserves:
            self.assertEqual((p["批次"], p["入场"]), ("第三天", "生成"))
            rows = self.units[p["棋号"]]
            self.assertEqual({u["单位编号"] for u in rows}, {"TW011", "TW-RHQ"})
            self.assertIn({u["搭乘编号"] for u in rows}, ({"TW-TRK"}, {"TW-M113"}))
        waves = Counter(p["批次"] for p in self.pawns if p["部队"] == "海自")
        self.assertEqual(waves, {"首次登陆": 2, "登陆后1回合": 2, "登陆后2回合": 2})


if __name__ == "__main__":
    unittest.main()
