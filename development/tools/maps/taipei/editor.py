"""Loopback-only read-only map viewer and append-only JSON change writer."""

import argparse
import datetime
import json
import math
import re
import webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from workspace import WORK, OUT
import shapely as geom
from shapely.ops import split

WEB = Path(__file__).parent / "web"
EDITS = WORK / "edits"
FILES = {
    "/": WEB / "index.html",
    "/style.css": WEB / "style.css",
    "/editor.js": WEB / "editor.js",
    "/bridge.js": WEB / "bridge.js",
    "/three.module.js": WORK / "sources/three.module.js",
    "/three.core.js": WORK / "sources/three.core.js",
}
MAPS = {
    "taipei": OUT,
    **{name: OUT / name for name in ("kinmen", "penghu", "penghu-core")},
}


def frame_keys(level):
    keys = ["crs", "origin", "axes", "width", "height", "grid"]
    if "toUTM" in level:
        keys += ["toUTM", "north", "realMetresPerMapMetre"]
    return keys


def map_files(name):
    return FILES | {
        "/" + s: MAPS[name] / s
        for s in ("terrain.jpg", "satellite.jpg", "terrain.f32", "map.json")
    }


MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css",
    ".jpg": "image/jpeg",
    ".json": "application/json",
}
MAX_BYTES = 12 * 1024 * 1024


def check(cond, message="无效的修改文件"):
    if not cond:
        raise ValueError(message)


def number(n, lo, hi):
    check(type(n) in (int, float) and lo <= n <= hi, "数值超出范围")


def points(level, a, minimum=2, maximum=4096):
    check(isinstance(a, list) and minimum <= len(a) <= maximum, "检查顶点数量")
    for p in a:
        check(isinstance(p, list) and len(p) == 2)
        number(p[0], 0, level["width"])
        number(p[1], 0, level["height"])
    return a


def polygon(level, pts):
    p = geom.Polygon(points(level, pts, 3))
    check(p.is_valid and p.area >= 40, "房区不能自交，面积至少为 40 平方米")
    return p


def divide(level, data):
    cells = data["cells"]
    check(1 <= len(cells) < 256, "单个房区最多划分 256 个驻扎区")
    a, b = points(level, data["line"], 2, 2)
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    check(length > 1, "切线的两个端点过近")
    k = 2 * math.hypot(level["width"], level["height"]) / length
    blade = geom.LineString(
        [(a[0] - k * dx, a[1] - k * dy), (b[0] + k * dx, b[1] + k * dy)]
    )
    result = []
    index = data["index"]
    check(type(index) is int and 0 <= index < len(cells))
    for i, cell in enumerate(cells):
        p = polygon(level, cell)
        if i != index:
            result.append(cell)
            continue
        parts = split(p, blade)
        check(len(parts.geoms) > 1, "切线未穿过选中的驻扎区")
        for piece in parts.geoms:
            check(piece.area >= 40, "切出的驻扎区过小，请调整切线")
            result.append([list(x) for x in list(piece.exterior.coords)[:-1]])
    check(len(result) <= 256)
    return {"cells": result}


def validate(level, doc):
    check(
        doc["schema"] == "rd.map-edits/1" and doc["baseId"] == level["id"],
        "底图版本不同，请载入匹配的修改文件",
    )
    check(
        doc["frame"] == {k: level[k] for k in frame_keys(level)},
        "坐标范围不符",
    )
    check(isinstance(doc["strokes"], list) and len(doc["strokes"]) <= 10000)
    for s in doc["strokes"]:
        check(s["mode"] in ("raise", "lower", "smooth", "flatten"))
        number(s["radius"], 60, 1200)
        number(s["amount"], 1, 100)
        number(s["target"], 0, 1000)
        points(level, s["points"], 1, 100000)
    for key in ("roads", "blocks"):
        table = doc[key]
        ids = {o["id"] for o in level[key]}
        removed = set(table["remove"])
        check(removed <= ids and len(removed) == len(table["remove"]))
        seen = set()
        for obj in table["upsert"]:
            idx = obj["id"]
            check(
                idx not in seen | removed
                and (idx in ids or re.fullmatch("user-[a-z0-9-]{1,48}", idx))
            )
            seen.add(idx)
            if key == "roads":
                number(obj["width"], 4, 80)
                check(
                    geom.LineString(points(level, obj["points"])).length >= 1,
                    "道路过短",
                )
            else:
                p = polygon(level, obj["points"])
                if "cells" in obj:
                    check(1 <= len(obj["cells"]) <= 256)
                    cells = [polygon(level, c) for c in obj["cells"]]
                    check(
                        abs(sum(c.area for c in cells) - p.area) < 0.01
                        and geom.symmetric_difference(p, geom.union_all(cells)).area
                        < 0.01,
                        "驻扎区重叠或超出了房区边界",
                    )
    return doc


def write_edits(level, doc, directory=EDITS):
    validate(level, doc)
    directory.mkdir(parents=True, exist_ok=True)
    key = level["id"].rsplit("-", 1)[0]
    prefix = key.title().replace("-", "") if key in MAPS else "Taipei"
    name = prefix + datetime.datetime.now().strftime("_%Y%m%d_%H%M%S_%f.json")
    with (directory / name).open("x", encoding="utf8") as stream:
        json.dump(doc, stream, ensure_ascii=False, indent=2, allow_nan=False)
    return {"path": "edits/" + name}


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.server.files.get(self.path)
        if not path or not path.is_file():
            self.send_error(404)
            return
        self.send(
            200, path.read_bytes(), MIME.get(path.suffix, "application/octet-stream")
        )

    def do_POST(self):
        port = self.server.server_address[1]
        if (
            self.headers.get("Host") != f"127.0.0.1:{port}"
            or self.headers.get("Origin") != f"http://127.0.0.1:{port}"
            or self.headers.get_content_type() != "application/json"
        ):
            self.send_error(403)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            check(0 < size <= MAX_BYTES, "文件超出 12 MB 限制")
            data = json.loads(self.rfile.read(size))
            level = self.server.level
            if self.path == "/split":
                result = divide(level, data)
            elif self.path == "/save":
                result = write_edits(level, data)
            elif self.path == "/validate":
                validate(level, data)
                result = {"valid": True}
            elif self.path == "/polygon":
                result = {"area": polygon(level, data["points"]).area}
            else:
                self.send_error(404)
                return
            self.send(200, json.dumps(result).encode())
        except (
            KeyError,
            ValueError,
            TypeError,
            IndexError,
            geom.errors.GEOSException,
            RecursionError,
            OverflowError,
        ) as e:
            self.send(
                400,
                json.dumps(
                    {
                        "error": str(e)
                        if isinstance(e, ValueError)
                        else "文件格式或几何数据有误"
                    }
                ).encode(),
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--port", default=0, type=int)
    parser.add_argument("--map", choices=MAPS, default="taipei")
    args = parser.parse_args()
    files = map_files(args.map)
    for file in files.values():
        if not file.is_file():
            raise SystemExit(f"Missing {file}. See map creation/README.md")
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.files = files
    server.level = json.loads(files["/map.json"].read_text(encoding="utf-8"))
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(url, flush=True)
    if args.open:
        webbrowser.open(url)
    server.serve_forever()
