"""离线检查中美台班组、武器挂载与七方地面运兵规则。"""
from collections import Counter
from pathlib import Path
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brainstorm"))
import model


def main():
    current = model.load_document()
    assert model.evaluate(current)['valid']
    live = [u for u in current['units'] if u['status']=='live_partial' and u['fields']['squad_size']]
    assert Counter(u['country'] for u in live)=={'CHI':25,'US':27,'TW':19}
    assert all(l['live_rides'] for u in live for l in u['loadouts'])
    by_code = {u['campaign']['code']:u for u in live}
    assert by_code['US138']['loadouts'][0]['live_rides']==['M1151 HMMWV','M1278 JLTV']
    assert by_code['CHI155']['loadouts'][0]['live_rides']==['MENGSHI APC']
    for u in live:
        armor=next((a['overrides']['level'] for a in u['abilities'] if a['mechanism_id']=='infantry_armor'),0)
        for l in u['loadouts']:
            assert armor=={None:0,'heavy':.5,'special':.5,'shield':1}[l['protection']]
    # Retain the planning tests for the frozen design, including speculative units.
    doc = json.loads((model.ROOT/'data/brainstorm_2030.json').read_bytes())
    for u in doc['units']:
        if model.ground_squads(u):u.setdefault('transport_squads',1)
    report = model.evaluate(doc)
    assert report["valid"], report["errors"]
    units = doc["units"]
    weapons = {w["id"]: w for w in doc["weapons"]}
    passengers = [u for u in units if u["fields"]["squad_size"]]
    carriers = [u for u in units if u.get("transport_squads")]
    assert {u["country"] for u in carriers} == set(model.COUNTRIES)
    assert Counter(u["class"] for u in carriers) == {"APC": 72, "IFV": 54, "FIRE_SUPPORT": 2}
    assert {u["campaign"]["code"] for u in carriers if u["country"] == "TW"} == {
        "TW031", "TW033", "TW034", "TW035", "TW036", "TW037"
    }
    tw = [u for u in passengers if u["country"] == "TW"]
    assert len(tw) == 19
    for u in tw:
        f = u["fields"]
        assert u["recommended_transports"] and f["hp"] == f["squad_size"]
        assert f["speed"] == dict(reserve=15, regular=20, shock=25, elite=30)[f["training"]]
        assert all(1 <= len(l["slots"]) <= 3 for l in u["loadouts"])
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
    print("PASS 中美台班组编成、FPV 分工、武器与七方地面整班运兵")


if __name__ == "__main__":
    main()
