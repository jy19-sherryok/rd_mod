"""Optional local end-to-end test. Requires Playwright and Chrome. Uses a disposable project."""

import copy
import json
from pathlib import Path
import tempfile
import threading
from campaign_editor import server, save
from project import template


def exercise(page, origin, path):
    page.set_default_timeout(4500)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(origin)

    def button(name, arg=None):
        selector = f'[data-do="{name}"]'
        if arg is not None:
            selector += f'[data-arg="{arg}"]'
        page.locator(selector).click()

    def click_zone(zone):
        # Find a point on the visible polygon, avoiding overlaid markers.
        x, y = page.locator(f'[data-zone="{zone}"]').evaluate("""el => {
          const b = el.getBoundingClientRect();
          for(let i=1;i<20;i++) for(let j=1;j<20;j++) {
            const x=b.left+b.width*i/20,y=b.top+b.height*j/20;
            if(document.elementFromPoint(x,y)===el)return [x,y];
          }
          throw Error("No clickable point");
        }""")
        page.mouse.click(x, y)

    page.locator("#island-water").wait_for()
    assert page.locator(".zone").count() == 65
    click_zone("z885defc8ac")
    button("mode", "link")
    click_zone("z7ebf119feb")
    ground = page.locator('[data-key="link/ground"]')
    ground.wait_for()
    assert ground.is_checked()
    ground.uncheck()
    cost = page.locator('[data-key="link/cost"]')
    assert cost.input_value() == "100"
    cost.fill("75")
    cost.press("Tab")
    button("mode", "navalRefit")
    click_zone("z0b6ffde27c")
    assert "海军修复点" in page.locator("#panel").inner_text()
    button("mode", "seaAirport")
    click_zone("z0b6ffde27c")
    assert "海上机场" in page.locator("#panel").inner_text()
    button("save")
    page.locator("#status").filter(has_text="已保存").wait_for()
    saved = json.loads(path.read_bytes())
    route = saved["links"][-1]
    assert route["kind"] == "sea" and not route["ground"] and route["cost"] == 75
    sites = saved["sites"]
    assert [s["kind"] for s in sites[-2:]] == ["navalRefit", "seaAirport"]
    assert all(s["zone"] == "z0b6ffde27c" for s in sites[-2:])
    # The physical water drawn between Iriomote and Ishigaki passes clicks
    # through to their continuous strategic area, even at the initial zoom.
    page.locator('[data-zone="z51"]').click()
    selector = page.locator('[data-key="zone"]')
    assert selector.input_value() == "z51"
    button("layers")
    coasts = page.locator('[value="coasts"]')
    coasts.uncheck()
    assert page.locator("#island-water").count() == 0
    coasts.check()
    # Multiple approaches and facilities now cover small islands at overview scale.
    for layer in ("links", "sites"):
        page.locator(f'[value="{layer}"]').uncheck()
    button("layers")
    selector.select_option("z52")
    board = page.locator("#board").bounding_box()
    page.mouse.move(board["x"] + board["width"]/2, board["y"] + board["height"]/2)
    assert "125.3" in page.locator("#pos").inner_text()
    button("in")
    click_zone("z52")
    assert selector.input_value() == "z52"
    for island, label in (("z54", "绿岛"), ("z55", "兰屿")):
        selector.select_option("z14")
        click_zone(island)
        assert selector.input_value() == island
        assert label in selector.locator("option:checked").inner_text()
    selector.select_option("z02")
    page.locator("#scale").click()
    page.locator('[data-key="side"]').select_option("neutral")
    button("paint", "neutral")
    click_zone("z885defc8ac")
    click_zone("z7ebf119feb")
    button("paint", "red")
    click_zone("z7ebf119feb")
    page.keyboard.press("Escape")
    button("tab", "ai")
    page.locator('[data-marker="g95"]').click()
    click_zone("z885defc8ac")
    page.locator('[data-marker="g152"]').click()
    button("aiFollow", "stacked")
    button("aiRepeat", 0)
    button("aiUp", 2)
    button("undo")
    button("redo")
    assert page.locator(".step").count() == 3
    page.locator('[data-key="ai/mode"]').fill("1")
    button("aiBuy")
    click_zone("z7ebf119feb")
    button("aiDropZone", "0/z15")
    page.locator('[data-key="ai/purchases/0/turn"]').fill("3")
    page.get_by_role("button", name="完成选区").click()
    button("save")
    page.locator("#status").filter(has_text="已保存").wait_for()
    ai = json.loads(path.read_bytes())["groups"][1]["ai"]
    owners = {z["id"]: z["side"] for z in json.loads(path.read_bytes())["zones"]}
    assert owners["z02"] == owners["z885defc8ac"] == "neutral" and owners["z7ebf119feb"] == "red"
    assert ai == dict(
        mode=1,
        targets=[
            dict(kind="zone", ref="z885defc8ac"),
            dict(kind="follow", ref="stacked"),
            dict(kind="zone", ref="z885defc8ac"),
        ],
        purchases=[dict(turn=3, zones=["z7ebf119feb"])],
    ), ai
    page.reload()
    page.locator("#island-water").wait_for()
    assert page.locator('[data-zone="z54"], [data-zone="z55"]').count() == 2
    click_zone("z885defc8ac")
    button("mark", route["id"])
    assert not ground.is_checked() and cost.input_value() == "75"
    button("tab", "ai")
    button("aiEditPurchase", "g95/0")
    assert page.locator(".purchase.editing").count() == 1
    button("aiSpawn")
    assert page.locator('[data-key="group"]').input_value() == "g95"
    button("tab", "ai")
    button("ai", "g95")
    assert page.locator(".ai-route text").count() == 3
    assert page.locator("#panel p.gold").count() == 1
    button("tab", "groups")
    # A long script order used to leave zero horizontal space for the name.
    row = page.locator('#panel .list[data-do="groups"][data-arg="stacked"]')
    assert row.locator("span").inner_text() == "第72集团军 两栖突击第124旅"
    name = row.locator("span").bounding_box()
    order = row.locator("small").bounding_box()
    assert name["y"] + name["height"] <= order["y"] and order["height"] > name["height"]
    assert row.evaluate("""b => {
      const text = b.querySelector("span");
      return text.clientHeight <= parseFloat(getComputedStyle(text).lineHeight) + 1 &&
        [text, b, b.querySelector("small")].every(e => e.scrollWidth <= e.clientWidth + 1);
    }""")
    button("groups", "stacked")
    button("delete", "groups/stacked")
    assert "AI 目标" in page.locator("#toast").inner_text()
    button("tab", "shop")
    button("new", "shop")
    button("aiOffer")
    assert page.locator(".purchase.editing").count() == 1
    page.keyboard.press("Control+s")
    page.locator("#status").filter(has_text="已保存").wait_for()
    assert json.loads(path.read_bytes())["groups"][2]["ai"]["purchases"] == [dict(turn=0, zones=["z02"])]
    with page.expect_download() as download:
        button("export")
    exported = download.value.path()
    assert json.loads(exported.read_bytes()) == json.loads(path.read_bytes())
    page.locator("#file").set_input_files(exported)
    page.get_by_text("已载入画布", exact=False).wait_for()
    button("tab", "ai")
    button("ai", "g95")
    assert page.locator(".step").count() == 3
    assert not errors, errors


def exercise_formations(page, origin, path):
    page.set_default_timeout(6000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(origin)
    loc = page.locator

    def button(name, arg=None):
        selector = f'[data-do="{name}"]'
        if arg is not None:
            selector += f'[data-arg="{arg}"]'
        loc(selector).first.click()

    def control(key):
        return loc(f'[data-key="{key}"]')

    def select(text, match, secondary=False):
        loc("#picker-query").fill(text)
        choices = loc(".choice").filter(has_text=match)
        assert choices.count() == 1, (text, choices.all_inner_texts())
        choices.locator(f'[data-secondary="{str(secondary).lower()}"]').click()

    button("tab", "groups")
    button("groups", "g152")
    button("formationArrange")
    assert loc(".roster-line").count() and "模板只读" in loc(".roster-summary").inner_text()
    assert loc("button.roster-line").count() == 0
    button("formationArrange")
    button("tab", "groups")
    button("new", "groups")
    symbols = set()
    for category in ("ground", "helicopter", "air", "fleet", "amphibious", "swim"):
        control("category").select_option(category)
        symbol = loc(".group-kind svg")
        assert symbol.get_attribute("data-type") == category
        shape = symbol.locator("path").get_attribute("d")
        assert loc(f'.mark [data-type="{category}"] path[d="{shape}"]').count()
        symbols.add(shape)
        modes = control("transport/mode")
        eligible = category in {"ground", "helicopter", "amphibious", "swim"}
        assert modes.locator('option[value="dual"]').count() == int(eligible)
        if category == "swim":
            assert modes.input_value() == "none"
        if eligible:
            modes.select_option("dual")
            assert "相邻海区上船" in loc("#panel").inner_text()
            modes.select_option("none")
    assert len(symbols) == 6
    control("category").select_option("ground")
    assert control("health").input_value() == control("maxHealth").input_value() == "3"
    assert control("canSurviveWithoutUC").input_value() == "true"
    assert loc("#total-points").inner_text() == "棋子总分 0"
    button("formationDesign")
    assert loc(".choice").count() == 19
    select("旅属拆分炮兵", "炮兵")
    assert control("canSurviveWithoutUC").input_value() == "true"
    assert control("maxAP").input_value() == "3"
    control("canSurviveWithoutUC").select_option("false")
    control("visionRange").fill("-1")
    control("defaultVisibilityLevel").fill("2")
    control("minUnitPoints").fill("0")
    control("minUnitPoints").press("Tab")
    button("unit")
    country = loc("#picker-country")
    country.select_option("TW")
    loc("#picker-query").fill("M998 CV")
    assert loc(".choice").count() > 0
    for other in ("SA", "NOR"):
        country.select_option(other)
        assert loc(".choice").count() == 0
    country.select_option("CHI")
    loc("#picker-load").select_option("loaded")
    select("#18881 WZ-551", "LÙ ZHÀNDUÌ '90 ＋ WZ-551")
    button("unit", "")
    assert country.input_value() == "CHI"
    loc("#picker-load").select_option("loaded")
    select("Z-9 HJ-8", "TYPE 071 ＋ 2x Z-9 HJ-8 [DECK]")
    control("units/1/count").fill("4")
    control("units/1/level").select_option("3")
    total = loc("#total-points").inner_text()
    button("formationArrange")
    assert "5 个主单位" in loc(".roster-summary").inner_text()
    assert loc(".roster-section h3").all_inner_texts() == ["步兵 · 1", "海军 · 4"]
    rows = loc(".roster-line")
    assert "LÙ ZHÀNDUÌ '90 ＋ WZ-551" in rows.first.inner_text()
    assert all(s in rows.last.inner_text() for s in ("×4", "老练", "TYPE 071 ＋ 2x Z-9 HJ-8"))
    assert loc("#total-points").inner_text() == total
    rows.last.click()
    assert control("units/1/count").evaluate("input => input === document.activeElement")
    button("formationModel")
    loc("#picker-load").select_option("loaded")
    select("Z-9 HJ-8", "TYPE 071 ＋ 2x Z-9 HJ-8 [DECK]", True)
    assert "2x Z-9 HJ-8 [DECK]" in loc(".model-title").inner_text()
    deck_id = int(loc(".model-title").inner_text().rsplit("#", 1)[1])
    button("formationModel")
    country.select_option("US")
    select("尼米兹", "尼米兹号")
    button("save")
    loc("#status").filter(has_text="已保存").wait_for()
    g = json.loads(path.read_bytes())["groups"][-1]
    assert g["appearance"] == {"kind": "mesh", "id": 114319, "name": "尼米兹号"}
    assert g["minUnitPoints"] == 0 and g["canSurviveWithoutUC"] is False
    assert g["visionRange"] == -1 and g["defaultVisibilityLevel"] == 2
    assert [(u["unitId"], u["transportId"], u["count"], u["level"]) for u in g["units"]] == [
        (18881, 20160, 1, 1), (g["units"][1]["unitId"], deck_id, 4, 3)]
    assert g["units"][1]["unitId"] != deck_id
    page.reload()
    button("tab", "groups")
    button("groups", g["id"])
    assert "TYPE 071 ＋ 2x Z-9 HJ-8" in loc("#panel").inner_text()
    assert "尼米兹号" in loc(".model-title").inner_text()
    assert control("canSurviveWithoutUC").input_value() == "false"
    group_count = len(json.loads(path.read_bytes())["groups"])
    button("formationSave")
    loc("#design-name").fill("混编测试")
    loc("#design-submit").click()
    loc("#library").wait_for(state="hidden")
    saved = json.loads(path.read_bytes())
    preset, = saved["formationTemplates"]
    assert preset["name"] == "混编测试" and preset["units"] == g["units"]
    assert preset["appearance"] == g["appearance"] and preset["canSurviveWithoutUC"] is False
    assert not {"zone", "arrival", "ai"}.intersection(preset)
    assert len(saved["groups"]) == group_count
    page.reload()
    button("tab", "groups")
    button("formationNew")
    loc("[data-apply]").click()
    assert control("name").input_value() == "混编测试"
    assert control("visionRange").input_value() == "-1"
    assert control("defaultVisibilityLevel").input_value() == "2"
    assert control("canSurviveWithoutUC").input_value() == "false"
    control("units/1/count").fill("7")
    button("save")
    loc("#status").filter(has_text="已保存").wait_for()
    saved = json.loads(path.read_bytes())
    assert saved["groups"][-1]["id"] not in (g["id"], preset["id"])
    assert saved["groups"][-1]["units"][1]["count"] == 7
    assert saved["formationTemplates"][0]["units"][1]["count"] == 4
    assert saved["groups"][-2]["units"][1]["count"] == 4
    button("formationLibrary")
    loc("[data-apply]").click()
    assert control("units/1/count").input_value() == "4"
    button("formationLibrary")
    page.once("dialog", lambda d: d.accept())
    loc("[data-drop]").click()
    loc("#library-close").click()
    button("save")
    loc("#status").filter(has_text="已保存").wait_for()
    assert not json.loads(path.read_bytes())["formationTemplates"]
    button("undo")
    assert "我的模板 · 1" in loc("#panel").inner_text()
    total = loc("#total-points")
    points = control("minUnitPoints")
    percent = control("minUnitPercent")
    assert total.inner_text() == "棋子总分 1,715"
    assert loc("#main-points").inner_text() == "主单位 1,220"
    percent.fill("25")
    assert points.input_value() == "429"
    control("units/1/count").fill("5")
    assert total.inner_text() == "棋子总分 2,135"
    assert points.input_value() == "534"
    control("survivalBase").select_option("main")
    assert points.input_value() == "380" and percent.input_value() == "25"
    button("save")
    loc("#status").filter(has_text="已保存").wait_for()
    result = json.loads(path.read_bytes())["groups"][-1]
    assert result["minUnitPoints"] == 380 and result["minUnitPercent"] == 25 and result["survivalBase"] == "main"
    page.reload()
    button("tab", "groups")
    button("groups", result["id"])
    assert percent.input_value() == "25" and points.input_value() == "380"
    points.fill("760")
    assert percent.input_value() == "50"
    control("units/1/count").fill("4")
    assert points.input_value() == "760" and percent.input_value() == "62.2951"
    percent.fill("10")
    button("removeUnit", "1")
    assert total.inner_text() == "棋子总分 35" and points.input_value() == "2"
    button("formationManual")
    control("units/1/unit").fill("UNPRICED")
    assert "未计价" in loc("#points-hint").inner_text() and points.input_value() == ""
    button("removeUnit", "1")
    assert points.input_value() == "2"
    button("save")
    loc("#status").filter(has_text="已保存").wait_for()
    page.reload()
    button("tab", "groups")
    button("groups", g["id"])
    button("formationStock")
    assert "214" in loc("#picker-count").inner_text()
    loc("#copy-roster").check()
    select("#1268", "64. Panzer Rgt.")
    assert control("minUnitPoints").input_value() == "1"
    assert control("morale").input_value() == "6"
    assert loc(".roster-card").count() > 2
    assert "尼米兹号" in loc(".model-title").inner_text()
    button("undo")
    assert loc(".roster-card").count() == 2
    button("formationClear")
    assert "沿用" in loc(".model-title").inner_text()
    control("canSurviveWithoutUC").select_option("")
    control("minUnitPoints").fill("")
    button("save")
    loc("#status").filter(has_text="已保存").wait_for()
    restored = next(r for r in json.loads(path.read_bytes())["groups"] if r["id"] == g["id"])
    assert all(restored[k] is None for k in ("appearance", "minUnitPoints", "canSurviveWithoutUC"))
    assert not errors, errors


def exercise_candidates(page, origin, path):
    """Round-trip installed maps in a disposable campaign, without rewriting defaults."""
    import tactical
    from collections import Counter

    page.goto(origin)
    loc = page.locator
    titles = [*tactical.COASTS.values(), "端川"]
    zones = json.loads(path.read_bytes())["zones"]
    targets = [next(z["id"] for z in zones if tactical.LOCAL_MAPS.get(z["name"]) == title)
               for title in titles[:-1]] + ["z03"]
    selected = {}
    for title, zone in zip(titles, targets, strict=True):
        loc('[data-key="zone"]').first.select_option(zone)
        loc('[data-do="battle"]').click()
        assert loc("#bt-map option").filter(has_text="台北 /").count() == 0
        loc("#bt-search").fill(title)
        match = loc('#bt-map option:not([value=""])')
        assert match.count() == 1, title
        uid = match.get_attribute("value")
        selected[zone] = uid
        with page.expect_response(lambda r: r.url.endswith("/battle-preview/" + uid)) as preview:
            loc("#bt-map").select_option(uid)
        assert preview.value.ok and preview.value.body().startswith(b"\x89PNG")
        loc('[data-battle="import"]').click()
        loc("#bt-canvas polygon").first.wait_for()
        assert loc("#bt-canvas polygon").count() == (6 if title == "端川" else 5)
        assert "未能匹配" not in loc("#bt-hint").inner_text()
        loc('[data-battle="apply"]').click()
        loc("#battle").wait_for(state="hidden")
    loc('[data-do="save"]').first.click()
    loc("#status").filter(has_text="已保存").wait_for()
    saved = {z["id"]: z.get("battle") for z in json.loads(path.read_bytes())["zones"]}
    for zone, uid in selected.items():
        assert saved[zone]["map"] == uid
        counts = Counter(s["kind"] for s in saved[zone]["spawns"])
        if tactical.maps()[uid]["path"] == "WG3_CampDyn_2KW_6":
            assert counts["start"] == 4 and counts["alamo"] == 1
        else:
            assert counts == dict(start=2, ground=2, air=2, sea=2, fob=6, command=6)


def exercise_battle(page, origin, path):
    page.goto(origin)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    loc = page.locator

    def open_zone(zone):
        loc('[data-key="zone"]').first.select_option(zone)
        loc('[data-do="battle"]').click()
        loc("#bt-map").wait_for()

    def action(cmd):
        loc(f'[data-battle="{cmd}"]').first.click()

    open_zone("z25")
    assert "TO 基隆" in loc("#bt-routes").inner_text()
    assert loc("#bt-routes button").count() == 4
    action("import")
    loc("#bt-canvas polygon").first.wait_for()
    assert loc("#bt-canvas polygon").count() == 8
    action("exit")
    loc("#bt-bind").select_option("a0")
    assert "1 / 4" in loc("#bt-required").inner_text()
    action("undo")
    action("undo")
    assert loc("#bt-canvas polygon").count() == 0
    action("exit")
    box = loc("#bt-canvas").bounding_box()

    angle = 0
    def screen(x, y):
        import math
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        x, y = .5+c*(x-.5)-s*(y-.5), .5+s*(x-.5)+c*(y-.5)
        size = (min(box["width"], box["height"]) - 18)/(abs(c)+abs(s))
        return box["x"] + box["width"]/2 + size * (x-.5), box["y"] + box["height"]/2 + size * (y-.5)

    def click(x, y):
        page.mouse.click(*screen(x,y))

    def drag(start, end):
        page.mouse.move(*screen(*start))
        page.mouse.down()
        page.mouse.move(*screen(*end), steps=6)
        page.mouse.up()

    angle = 32.5
    loc("#bt-degrees").fill(str(angle))
    loc("#bt-degrees").press("Enter")
    assert loc("#bt-canvas image").get_attribute("transform").startswith("rotate(32.5 ")
    for xy in [(.2,.2),(.75,.2),(.75,.7),(.2,.7)]:
        click(*xy)
    action("finish")
    loc("#bt-points").wait_for()
    click(.85,.85)
    assert "区域内" in loc("#bt-hint").inner_text()
    click(.31,.37)
    loc("#bt-angle").fill("35")
    loc("#bt-angle").press("Tab")
    loc("#bt-points").fill("7")
    loc("#bt-points").press("Tab")
    loc("#bt-kind").select_option("ground")
    click(.08,.41)
    click(.58,.41)
    loc("#bt-canvas .bt-arrow").wait_for()
    action("snap")
    loc("#bt-hint").filter(has_text="导出时").wait_for()
    for kind, y in [("sea", .49), ("air", .57)]:
        loc("#bt-kind").select_option(kind)
        drag((.09,y),(.60,y))
        loc('#bt-spawn-kind option:checked').filter(has_text="海" if kind=="sea" else "空").wait_for(state="attached")
    for kind, y in [("command", .30), ("fob", .34)]:
        loc("#bt-kind").select_option(kind)
        click(.50,y)
    with page.expect_response(lambda r:r.url.endswith("/battle-check")):
        drag((.68,.64),(.73,.67))
    action("north")
    angle = 0
    assert loc("#bt-turn").input_value() == "0"
    action("undo")
    action("redo")
    with page.expect_response(lambda r:r.url.endswith("/battle-check")):
        drag((.73,.67),(.98,.69))
    loc("#bt-hint.gold").wait_for()
    assert "1 / 4" in loc("#bt-required").inner_text()
    selected = "76b66d26-5c99-414f-a079-437575465a85"
    loc("#bt-map").select_option(selected)
    assert loc("#bt-canvas polygon").count() == 1
    assert "1 / 4" in loc("#bt-required").inner_text()
    assert "+7" in loc("#bt-canvas .bt-label").first.text_content()
    action("apply")
    loc("#battle").wait_for(state="hidden")
    open_zone("z56")
    assert loc("#bt-routes button").count() == 0
    loc("#bt-search").fill("WG3_CampDyn_CN_1")
    assert loc('#bt-map option:not([value=""])').count() == 0
    loc("#bt-search").fill("端川")
    loc("#bt-map").select_option(selected)
    assert loc("#bt-canvas polygon").count() == 0
    action("apply")
    loc("#battle").wait_for(state="hidden")
    loc('[data-do="save"]').first.click()
    loc("#status").filter(has_text="已保存").wait_for()
    data = {r["id"]: r.get("battle") for r in json.loads(path.read_bytes())["zones"]}
    assert data["z56"] == dict(map=selected, areas=[], spawns=[])
    saved = data["z25"]
    assert saved["map"] == selected
    assert saved["areas"][0]["points"] == 7 and saved["areas"][0]["link"]
    assert [(s["kind"], s["angle"]) for s in saved["spawns"]] == [
        ("start", 35), ("ground", 0), ("sea", 0), ("air", 0), ("command", 0), ("fob", 0)]
    def moved(actual, x, y):
        assert abs(actual[0] - x - 500) < 40 and abs(actual[1] - y - 300) < 40, actual
    moved(saved["areas"][0]["polygon"][0], 2000, 2000)
    for s, (x,y) in zip(saved["spawns"], [(3100,3700),(5800,4100),(6000,4900),
                                            (6000,5700),(5000,3000),(5000,3400)], strict=True):
        moved(s["xy"], x, y)
        if s["kind"] in ("ground", "sea", "air"):
            moved(s["tail"], 800 if s["kind"]=="ground" else 900, y)
    legacy = json.loads(path.read_bytes())
    next(z for z in legacy["zones"] if z["id"]=="z56")["battle"]["map"] = "8e66c881-c7b4-4a0d-898f-07e2f2a83684"
    path.write_bytes(json.dumps(legacy).encode())
    page.reload()
    open_zone("z25")
    assert "1 / 4" in loc("#bt-required").inner_text()
    assert "+7" in loc("#bt-canvas .bt-label").first.text_content()
    action("cancel")
    open_zone("z56")
    assert "当前沿用" in loc("#bt-map option:checked").inner_text()
    action("import")
    loc('#bt-cores [data-battle="locateCore"]').nth(1).wait_for()
    action("locateCore")
    assert loc("#bt-edge").is_disabled()
    assert loc("#bt-order").input_value() == "0"
    loc("#bt-order").select_option("1")
    assert loc("#bt-order").input_value() == "1"
    action("undo")
    action("locateCore")
    assert loc("#bt-name").input_value() == "Alamo · 3"
    action("redo")
    action("locateCore")
    assert loc("#bt-name").input_value() == "Alamo · 0"
    point = loc('#bt-canvas [data-spawn]').filter(has_text="A1").locator("circle").bounding_box()
    action("removeSpawn")
    assert loc("#bt-order").count() == 0
    action("central")
    assert "中央出生点" in loc("#bt-hint").inner_text()
    page.mouse.click(point["x"]+point["width"]/2, point["y"]+point["height"]/2)
    assert loc("#bt-order").input_value() == "1"
    assert loc("#bt-edge").is_disabled()
    action("undo")
    action("undo")
    action("apply")
    loc("#battle").wait_for(state="hidden")
    loc('[data-do="save"]').first.click()
    loc("#status").filter(has_text="已保存").wait_for()
    page.reload()
    open_zone("z56")
    action("locateCore")
    assert loc("#bt-name").input_value() == "Alamo · 0"
    assert loc("#bt-canvas [data-spawn] text").all_text_contents().count("A2") == 1
    action("cancel")
    assert not errors, errors


def exercise_command(page, origin, path):
    from command_roster import install, read_designs

    doc = install(path, read_designs(), write=True)
    page.goto(origin)
    loc = page.locator
    loc("#status").filter(has_text="已保存").wait_for(timeout=12000)
    loc('[data-do="formationCommand"]').click()
    assert loc(".cmd-stats b").all_text_contents() == ["207", "99", "15,890", "0"]
    assert loc(".cmd-sub").count() == 9
    loc("#cmd-search").fill("ZUBR")
    assert loc("#cmd-tree .cmd-node:not([aria-expanded])").count() == 3
    loc("#cmd-search").fill("F-47")
    assert loc("#cmd-tree .active").get_attribute("data-node") == "US-FW3"
    before = loc(".cmd-stats b").all_text_contents()
    loc('[data-bucket="units"][data-index="2"]').fill("3")
    loc('[data-bucket="units"][data-index="2"]').press("Tab")
    assert loc(".cmd-stats b").all_text_contents() == ["11", before[1], f"{int(before[2].replace(chr(44), ''))+250:,}", "0"]
    loc("#cmd-search").fill("")
    loc("#cmd-nation").select_option("TW")
    loc("#cmd-tree [data-node=TW-ART21]").click()
    assert loc(".cmd-sub").count() == 3
    loc("#cmd-nation").select_option("CHI")
    loc("#cmd-tree [data-node=CN-AB]").click()
    assert loc(".cmd-sub").count() == 8
    assert loc(".cmd-stats b").first.inner_text() == "510"
    loc("#cmd-detail [data-node=CN-AB-134]").click()
    assert "PCP-001" in loc("#cmd-detail").inner_text()
    loc("#cmd-search").fill("雷神突击队")
    loc("#cmd-tree [data-node=CN-AB-LS]").click()
    assert loc(".cmd-stats b").first.inner_text() == "10"
    loc("#cmd-search").fill("")
    loc("#cmd-ships").check()
    loc("#cmd-tree [data-node=CN-LHD75]").click()
    assert "战略舰体" in loc("#cmd-detail").inner_text()
    loc("#cmd-detail [data-node=CN-LHA75]").click()
    loc("#cmd-detail [data-node=CN-LHD75]").click()
    loc("#cmd-detail [data-node=CN-GA74-LIFT]").click()
    assert "TYPE 054A" in loc("#cmd-detail").inner_text()
    loc("#cmd-detail [data-node=CN-LHD75]").click()
    loc("#cmd-detail [data-apply=CN-LHD75]").click()
    loc('[data-do="formationCommand"]').click()
    loc("#cmd-nation").select_option("US")
    loc("#cmd-detail [data-apply=US-MD1]").click()
    # The applied group must include every attachment counted in the command view.
    assert "15,890" in loc("#total-points").inner_text()
    loc('[data-do="save"]').click()
    loc("#status").filter(has_text="已保存").wait_for()
    data = json.loads(path.read_bytes())
    assert len(data["groups"]) == len(doc["groups"]) + 2
    ship = data["groups"][-2]
    assert ship["strategicHull"] == {"name": "075型两栖攻击舰", "count": 1}
    assert {u["unitId"]: u["count"] for u in ship["units"]} == {
        139408: 1, 141187: 2, 141204: 2, 20272: 3,  # MUNA flotilla
    }
    assert len(data["groups"][-1]["units"]) == 42
    templates = {p["id"]: p for p in data["formationTemplates"]}
    assert templates["US-MD1"]["units"] == []
    assert templates["US-FW3"]["units"][2]["count"] == 3


def main():
    import tactical
    from playwright.sync_api import sync_playwright

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "plan.json"
        doc = template()
        extra = copy.deepcopy(doc["groups"][0])
        extra.update(id="stacked", name="第72集团军 两栖突击第124旅", arrival="reserve",
                     scriptOrder="本岛集结。按开局位置选择最近据点，被迫进入南投后停止。")
        doc["groups"].insert(2, extra)
        save(path, doc, "")
        with server(path=path) as http, sync_playwright() as pw:
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            try:
                browser = pw.chromium.launch(channel="chrome", headless=True)
                page = browser.new_page(viewport={"width": 1280, "height": 820})
                exercise(page, f"http://127.0.0.1:{http.server_port}/", path)
                exercise_formations(page, f"http://127.0.0.1:{http.server_port}/", path)
                exercise_battle(page, f"http://127.0.0.1:{http.server_port}/", path)
                exercise_command(page, f"http://127.0.0.1:{http.server_port}/", path)
                if any(m.get("terrain") == "amphibious" for m in tactical.maps().values()):
                    http.project_path = Path(tmp) / "maps.json"
                    save(http.project_path, template(), "")
                    exercise_candidates(page, f"http://127.0.0.1:{http.server_port}/", http.project_path)
                browser.close()
            finally:
                http.shutdown()
                thread.join()
    print("AI, formation, tactical map and command hierarchy browser checks passed")


if __name__ == "__main__":
    main()
