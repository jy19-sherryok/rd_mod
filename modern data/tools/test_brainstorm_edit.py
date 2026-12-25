"""浏览器回归测试。仅操作临时草案副本。需要 Python Playwright 和本机 Chrome。"""

import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    sys.path.insert(0, str(ROOT / "brainstorm"))
    import tempfile
    import shutil
    import threading
    from playwright.sync_api import sync_playwright
    import server
    import model

    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as play:
        server.ROOT = Path(tmp)
        server.DATA = model.DATA = server.ROOT / "brainstorm.json"
        shutil.copyfile(ROOT / "data/brainstorm_0551.json", server.DATA)
        host = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=host.serve_forever, daemon=True).start()
        browser = play.chromium.launch(channel="chrome", headless=True)
        p = browser.new_page(viewport={"width": 1450, "height": 960})
        p.set_default_timeout(4200)
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto("http://127.0.0.1:" + str(host.server_port))
        loc = p.locator

        def click(sel):
            loc(sel).first.click()

        def field(k):
            return loc('[data-field="' + k + '"]')

        def apply():
            click("#applyEdit")
            if loc("#editDialog").is_visible():
                raise Exception(
                    loc("#editNote").inner_text(),
                    p.eval_on_selector_all(
                        "#editForm :invalid",
                        "els=>els.map(el=>[el.dataset.field,el.value])",
                    ),
                )

        def save():
            with p.expect_response("**/api/save", timeout=12000) as response:
                click("#save")
            assert response.value.ok, response.value.text()[:200]
            loc("#dirty").get_by_text("已保存").wait_for()

        def ready():
            loc(".weapon-title").first.wait_for(timeout=12000)
            assert not errors, errors

        ready()
        def select_card(query):
            loc('#search').fill(query)
            click('.unit-option')
            loc('#search').fill('')

        select_card('US001')
        assert loc('.weapon-card').count()==3
        loc('#loadoutSelect').select_option('1')
        assert loc('.weapon-card').count()==3 and loc('.rounds button').count()==3
        assert loc('.damage-grid b').all_inner_texts()[:4]==['4','3','2','1.5']
        assert '3 弹种共用' in loc('.campaign-info').inner_text()
        text='车体意见 & <确认>\n第二行'
        loc('[data-comment="unit"]').fill(text)
        loc('[data-comment="0"]').fill('霰弹共用库存')
        click('[data-action="round"][data-slot="4"]')
        assert 'CAN' in loc('.weapon-title').first.inner_text()
        assert loc('[data-comment="0"]').input_value()=='霰弹共用库存'
        assert loc('.weapon-card').first.locator('[data-edit="stock"]').count()==1
        loc('#loadoutSelect').select_option('0')
        assert loc('[data-comment="0"]').input_value()=='' and loc('[data-comment="unit"]').input_value()==text
        click('#notesOnly')
        assert loc('.unit-option').count()==1
        click('.unit-option')
        assert loc('#loadoutSelect').input_value()=='1'
        with p.expect_download() as capture:
            click('#exportNotes')
        brief=json.loads(capture.value.path().read_bytes())
        assert len(brief['units'])==1 and brief['units'][0]['comment']==text
        assert len(brief['units'][0]['weapons'][0]['rounds'])==3
        save()
        p.reload()
        ready()
        select_card('霰弹共用库存')
        assert loc('[data-comment="unit"]').input_value()==text
        assert loc('[data-comment="0"]').input_value()=='霰弹共用库存'
        loc('[data-comment="0"]').fill('temporary')
        click('#undo')
        assert loc('[data-comment="0"]').input_value()=='霰弹共用库存'
        click('#liveOnly')
        assert loc('.unit-option').count()==399
        click('#liveOnly')
        select_card('CHI047')
        click('#awacsPreview')
        assert '15,120' in loc('.weapon-effects').all_inner_texts()[-1]
        assert '10,080' in loc('.weapon-card').last.inner_text()
        assert '45,360' in loc('.weapon-effects').last.inner_text()
        assert loc('.weapon-card').last.locator('[data-key="accuracy"]').inner_text()=='84'
        click('[data-action="reset-ew"]')
        loc('[data-spectrum="0"]').fill('20')
        assert '10,500' in loc('.weapon-effects').last.inner_text()
        loc('[data-spectrum="0"]').press('Tab')
        assert loc('[data-spectrum="1"]').evaluate('el=>document.activeElement===el')
        assert '10,500' in loc('.weapon-effects').last.inner_text()
        assert '7,000' in loc('.weapon-card').last.inner_text()
        assert '21,875' in loc('.weapon-effects').last.inner_text()
        assert loc('#dirty').inner_text()=='已保存' and p.evaluate('JSON.stringify(doc)===JSON.stringify(initial)')
        click('#awacsPreview')
        select_card('AUX05')
        assert all(x in loc('.spectrum').inner_text() for x in ('30%','20%','4,000','2.5'))
        select_card('US138')
        assert all(x in loc('.armor-line').inner_text() for x in ('0.55','0.75'))
        assert 'M1278 JLTV' in loc('.unit-summary').inner_text()
        click('[data-tab="abilities"]')
        click('[data-action="edit-ability"]')
        field('level').fill('1')
        apply()
        click('[data-tab="card"]')
        assert '枪弹 ×0.1' in loc('.armor-line').inner_text()
        click('#undo')
        assert '枪弹 ×0.55' in loc('.armor-line').inner_text()
        select_card('CHI155')
        assert '武警盾牌' in loc('.armor-line').inner_text()
        assert '枪弹 ×0.1' in loc('.armor-line').inner_text()
        assert loc('#dirty').inner_text()=='已保存' and p.evaluate('JSON.stringify(doc)===JSON.stringify(initial)')
        click('[data-unit="CHI_41215edce1"]')
        assert "ZBD-04A" in loc(".unit-summary").inner_text()
        assert "受训 20 / 熟练 16" in loc(".unit-summary").inner_text()
        click('.unit-option:has(.unit-name:text-is("ZBD-04A"))')
        assert "1 班 · 不限班组人数" in loc(".unit-summary").inner_text()
        click('[data-unit="CHI_820f78522f"]')
        click('[data-tab="abilities"]')
        assert "无打击载荷" in loc("#content").inner_text()
        click('.ability:has(.fpv-list) [data-action="edit-ability"]')
        assert not field("heat_ap").count() and field("optics").input_value() == "220"
        field("optics").fill("210")
        apply()
        click('[data-unit="US_235bc3b8ba"]')
        click('.ability:has(.fpv-list) [data-action="edit-ability"]')
        assert field("heat_ap").count() and field("carried").input_value() == "12"
        click("#cancelEdit")
        click('[data-tab="card"]')
        loc("#alternatives").check()
        click('[data-unit="CHI_80482d86e9"]')
        click(".weapon-title")
        field("alias").fill("新名称 & 甲")
        field("library").fill("新共享名")
        apply()
        assert "新名称 & 甲" in loc(".weapon-title").first.inner_text()
        for k, v in [("shot_interval_s", "1.25"), ("salvo_interval_s", "15.5")]:
            loc('[data-key="' + k + '"]').first.dblclick()
            loc(".inline-input").fill(v)
            loc(".inline-input").press("Enter")
        click('[data-tab="abilities"]')

        click('.ability:has(.fpv-list) [data-action="edit-ability"]')
        assert field("carried").input_value() == "1"
        click("#cancelEdit")
        click('.ability:has(.fpv-list) [data-action="remove-ability"]')

        def add():
            loc("#abilityAdd").select_option("fpv")
            click('[data-action="add-ability"]')

        add()
        assert not loc("#editForm textarea").count()
        assert "分钟" in field("endurance_s").locator("..").inner_text()
        click("#cancelEdit")
        add()
        for k, v in [
            ("speed_kmh", "245"),
            ("endurance_s", "900"),
            ("armor_front", "3"),
            ("optics", "220"),
            ("air_optics", "301"),
            ("sea_vision_m", "4600"),
        ]:
            field(k).fill(v)
        assert "Exceptional" in field("optics").locator("..").inner_text()
        assert field("move_breaks_control").is_disabled()
        field("carried").fill("1")
        field("airborne_per_operator").fill("2")
        click("#applyEdit")
        assert "同时在空" in loc("#editNote").inner_text()
        field("airborne_per_operator").fill("1")
        apply()
        save()
        p.reload()
        ready()
        loc("#alternatives").check()
        click('[data-unit="CHI_80482d86e9"]')
        assert "新名称 & 甲" in loc(".weapon-title").first.inner_text()
        click('[data-tab="abilities"]')
        click('.ability:has(.fpv-list) [data-action="edit-ability"]')
        assert field("speed_kmh").input_value() == "245"
        assert field("armor_front").input_value() == "3"
        click("#cancelEdit")
        click('[data-unit="CHI_4663457c10"]')
        click('.ability:has(.fpv-list) [data-action="edit-ability"]')
        assert field("optics").input_value() == "220"
        assert field("armor_front").input_value() == "2"
        field("endurance_s").fill("1000")
        apply()
        click("#mechanisms")
        click('[data-mechanism="fpv"]')
        field("armor_top").fill("1")
        apply()
        click("#closeMechanisms")
        save()
        result = json.loads(server.DATA.read_bytes())
        scout = next(u for u in result["units"] if u["id"] == "CHI_820f78522f")
        assert "侦察FPV" in scout["tags"] and "打击FPV" not in scout["tags"]
        assert scout["abilities"][0]["overrides"]["optics"] == 210
        assert sum(u.get("transport_squads", 0) for u in result["units"]) == 127
        z = next(u for u in result["units"] if u["base_name"] == "ZTZ-100")
        s = z["loadouts"][0]["slots"][0]
        assert (
            s["overrides"]["shot_interval_s"] == 1.25
            and s["overrides"]["salvo_interval_s"] == 15.5
        )
        assert (
            next(w["name"] for w in result["weapons"] if w["id"] == s["weapon_id"])
            == "新共享名"
        )
        assert (
            next(a["overrides"] for a in z["abilities"] if a["mechanism_id"] == "fpv")[
                "strike_variant"
            ]["optical_strength"]
            == 220
        )
        click('[data-tab="card"]')
        loc("#alternatives").check()
        click('[data-unit="CHI_80482d86e9"]')
        click(".weapon-title")
        field("alias").fill("")
        apply()
        assert "新共享名" in loc(".weapon-title").first.inner_text()
        click('[data-tab="abilities"]')
        click('[data-unit="CHI_d140f06214"]')
        click('.ability:has(.fpv-list) [data-action="edit-ability"]')
        assert not field("carried").count()
        field("speed_kmh").fill("203")
        field("endurance_s").fill("840")
        apply()
        save()
        result = json.loads(server.DATA.read_bytes())
        drone = next(u for u in result["units"] if u["id"] == "CHI_d140f06214")
        assert drone["fields"]["speed"] == 203 and drone["fields"]["endurance_s"] == 840
        assert drone["abilities"][0]["overrides"]["can_launch"] is False
        assert not errors, errors
        assert not next(u for u in result["units"] if u["id"] == "CHI_80482d86e9")[
            "loadouts"
        ][0]["slots"][0].get("display_name")
        assert model.validate_fpv({}, {"armor_front": 0.5})
        assert model.validate_fpv({}, {"endurance_s": -1})
        checks = model.evaluate(result)["checks"]
        for weapon in result["weapons"]:
            weapon["name"] = "改名后"
        assert model.evaluate(result)["checks"] == checks
        # Add a named mount to a temporary Taiwanese command vehicle, then rebind it.
        click('[data-tab="card"]')
        click('[data-unit="TW_ST_002"]')
        click('[data-action="add-slot"]')
        field("query").fill("没有这种武器")
        assert loc("#applyEdit").is_disabled() and field("choice").locator("option").count() == 0
        click(".weapon-reset")
        assert field("choice").locator("option").count() >= len(result["weapons"])
        field("source").select_option(label="美台新增库")
        assert field("choice").locator("option").count() == 47
        field("source").select_option(label="现有挂载覆盖")
        field("type").select_option(label="机炮与榴弹发射器")
        field("damage").select_option(label="KE")
        field("target").select_option(label="地面")
        field("query").fill("tw034 mk44")
        assert field("choice").locator("option").count() == 1
        assert "Mk 44" in loc(".weapon-preview").inner_text()
        assert '共仓添加' not in loc('.weapon-preview').inner_text()  # CM-34 has separate AP/HE stocks.
        field("query").fill("us010 jav xm813")
        assert field("choice").locator("option").count()==1
        assert '共仓添加' in loc('.weapon-preview').inner_text()
        field("rounds").fill("37")
        apply()
        assert "XM813" in loc(".weapon-title").last.inner_text()
        gun=loc('.weapon-card').last
        assert gun.locator('.rounds button').count()==2
        assert gun.locator('[data-edit="stock"]').inner_text()=='37'
        gun.locator('.rounds button').last.click()
        assert gun.locator('[data-edit="stock"]').inner_text()=='37'
        loc('.weapon-card .advanced summary').last.click()
        loc('[data-action="rebind"]').last.click()
        assert not field("rounds").count()
        field("query").fill("w_st_aim120d")
        field("query").press("ArrowDown")
        field("choice").press("Enter")
        assert "AIM-120D" in loc(".weapon-title").last.inner_text()
        save()
        vehicle = next(u for u in json.loads(server.DATA.read_bytes())["units"] if u["id"] == "TW_ST_002")
        load = vehicle["loadouts"][0]
        slot = load["slots"][-1]
        assert slot["weapon_id"] == "W_ST_AIM120D" and not slot.get("display_name")
        assert load["magazines"][slot["magazine"]] == 37
        click('[data-action="add-slot"]')
        field("query").fill("没有这种武器")
        click("#cancelEdit")
        click(".weapon-title")
        assert loc("#applyEdit").is_enabled()
        click("#cancelEdit")
        assert not errors, errors
        print(
            "PASS comments, export, shared ammo, damage, name, timings, FPV add/cancel, limits, defaults, old SCV, save and reload"
        )
        browser.close()
        host.shutdown()


if __name__ == "__main__":
    main()
