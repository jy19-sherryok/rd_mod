"""离线检查中美班组、武器挂载与六国地面运兵规则。"""
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brainstorm"))
import model


def main():
    doc = model.load_document()
    report = model.evaluate(doc)
    assert report["valid"], report["errors"]
    units = doc["units"]
    weapons = {w["id"]: w for w in doc["weapons"]}
    passengers = [u for u in units if u["fields"]["squad_size"]]
    carriers = [u for u in units if u.get("transport_squads")]
    assert {u["country"] for u in carriers} == set(model.COUNTRIES) - {'TW'}
    assert Counter(u["class"] for u in carriers) == {"APC": 68, "IFV": 54, "FIRE_SUPPORT": 1}
    for vehicle in units:
        eligible = vehicle["domain"] == "ground" and (vehicle["fields"]["transport_capacity"] or 0) > 0
        assert vehicle.get("transport_squads", 0) == int(eligible)
        for squad in passengers:
            if squad["country"] != vehicle["country"]:
                continue
            assert model.can_embark(vehicle, squad) == eligible
            assert not model.can_embark(vehicle, squad, occupied=1)

    for country, count in [("CHI", 20), ("US", 32)]:
        group = [u for u in passengers if u["country"] == country]
        assert len(group) == count
        roles = Counter(u["infantry_role"] for u in group)
        assert all(roles[r] >= 2 for r in ("机械化", "摩托化", "侦察", "反坦克"))
        assert all(roles[r] == 1 for r in ("预备役", "冲击大班", "反人员特种", "专业飞手",
                                            "精英狙击", "火力支援", "空降", "指挥"))
        assert roles["蛙人特种"] == (1 if country=="US" else 0)
        assert roles["防空"] >= 1
        for u in group:
            role, f = u["infantry_role"], u["fields"]
            assert role in u["tags"] and u["recommended_transports"]
            assert f["squad_size"] == f["hp"] and f["packs"] > 0
            assert any(v for k, v in f.items() if k.startswith("available_"))
            assert (f["training"] == "reserve") == (role == "预备役")
            assert f["command"] == (role == "指挥")
            if role == "蛙人特种":
                assert f["amphibious"] and f["training"] == "elite"
            fpv = [a["overrides"] for a in u["abilities"] if a["enabled"] and a["mechanism_id"] == "fpv"]
            if role in ("侦察", "专业飞手"):
                p, = fpv
                assert p["airborne_per_operator"] == 1
                if role == "侦察":
                    assert p["variant"] == "recon" and p["optics"] >= 170 and "侦察FPV" in u["tags"]
                    assert p["he"] == p["heat_ap"] == 0 and "打击FPV" not in u["tags"]
                    assert model.validate_fpv({}, dict(p, he=1))
                else:
                    assert p["variant"] == "strike" and p["carried"] >= 10 and "打击FPV" in u["tags"]
            else:
                assert not fpv
            for load in u["loadouts"]:
                slots = load["slots"]
                assert 1 <= len(slots) <= 3
                assert all(load["magazines"][s["magazine"]] > 0 for s in slots)
                arms = [model.effective_weapon(s, weapons)["fields"] for s in slots]
                for w in arms:
                    if w["damage_type"] == "HEAT":
                        assert w["arme_code"] == 34 + w["ap_rung"]
                if role == "冲击大班":
                    assert f["hp"] == 15 and f["training"] == "shock"
                    assert any(w["guidance"] == "UNGUIDED" and (w["ap_rung"] or 0) >= 24 for w in arms)
                if role == "反人员特种":
                    assert f["training"] == "elite" and not any(w["ap_rung"] for w in arms)
                if role == "精英狙击":
                    assert f["hp"] == 2 and f["training"] == "elite" and f["stealth"] == 3
                    assert any(w["ground_max_m"] >= 1400 and w["accuracy"] >= 90 for w in arms)
                if role == "火力支援":
                    assert any(w["damage_type"] == "HMG" for w in arms)
                    assert any(w["damage_type"] == "HE" and w["ground_max_m"] >= 1400 for w in arms)
                if role == "防空":
                    assert any(w["air_max_m"] and w["helo_max_m"] for w in arms)
    print("PASS 中美班组编成、FPV 分工、武器与六国地面整班运兵")


if __name__ == "__main__":
    main()
