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
    assert page.locator(".zone").count() == 64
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


def main():
    from playwright.sync_api import sync_playwright

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "plan.json"
        doc = template()
        extra = copy.deepcopy(doc["groups"][0])
        extra.update(id="stacked", name="同区预备", arrival="reserve")
        doc["groups"].insert(2, extra)
        save(path, doc, "")
        with server(path=path) as http, sync_playwright() as pw:
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            try:
                browser = pw.chromium.launch(channel="chrome", headless=True)
                page = browser.new_page(viewport={"width": 1280, "height": 820})
                exercise(page, f"http://127.0.0.1:{http.server_port}/", path)
                browser.close()
            finally:
                http.shutdown()
                thread.join()
    print("AI editor browser checks passed")


if __name__ == "__main__":
    main()
