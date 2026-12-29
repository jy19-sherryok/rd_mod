"""Local plan editor. Only the fixed workspace document and its backup are writable."""

import argparse
import hashlib
import json
import os
import sqlite3
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import NamedTemporaryFile

from project import KINDS, add_link, check, cut, merge, template, sh

HERE = Path(__file__).resolve().parent
DEV = HERE.parents[1] / "development"
SAVE = HERE.parent / "projects/unfinished-business.json"
CATALOG = DEV / "baseline/131544/RedDragon_131544.sqlite"
LIMIT = 16 * 1024 * 1024
LOCK = threading.Lock()


def encode(data, indent=None):
    return json.dumps(data, ensure_ascii=False, indent=indent, allow_nan=False).encode()


def catalog():
    from campaign_catalog import COUNTRIES, read_catalog

    try:
        return read_catalog()
    except (OSError, KeyError, ValueError, IndexError) as error:
        # A design document must remain editable away from the game PC.
        result = dict(units=[], models=[], presets=[], countries=COUNTRIES,
                      source="离线基线", warning=f"游戏目录读取失败，使用本地基线。{error}")
    if not CATALOG.is_file():
        return result
    with sqlite3.connect(CATALOG.as_uri() + "?mode=ro", uri=True) as db:
        rows = db.execute(
            "SELECT unit_id, country, name_en, debug FROM units WHERE factory_raw IS NOT NULL ORDER BY country, name_en"
        ).fetchall()
        result["units"] = [dict(id=i, country=c, name=n or debug or f"#{i}",
                                category="其他", playable=True) for i, c, n, debug in rows]
    return result


def revision(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else ""


def atomic(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as file:
        file.write(raw)
        file.flush()
        os.fsync(file.fileno())
    Path(file.name).replace(path)


def save(path, project, previous):
    raw = encode(check(project), 2)
    if len(raw) > LIMIT - 1024:
        raise ValueError("项目超过大小限制")
    with LOCK:
        if revision(path) != previous:
            raise ValueError("磁盘项目已更新，请先导出副本再刷新页面")
        if path.exists():
            atomic(path.with_suffix(".bak.json"), path.read_bytes())
        atomic(path, raw)
        if path.read_bytes() != raw:
            raise OSError("保存后回读不一致")
        return revision(path)


def api(action, data, path):
    if action == "battle-maps":
        from tactical import catalog
        from project import battle_links

        return dict(catalog(data["zones"], data.get("current"), data["zone"]), exits=battle_links(data, data["zone"]))
    if action == "battle-check":
        from project import check_battle

        check_battle(data)
        if data.get("previewRoads"):
            from entry_roads import exported

            battle = data["battle"]
            return dict(ok=True, snapped={s["id"]: s for src, s in
                        zip(battle["spawns"], exported(battle), strict=True) if src != s})
        return dict(ok=True)
    if action == "battle-layout":
        from tactical import layout

        return layout(data["id"])
    doc = data["project"]
    selected = data.get("id")
    if action == "save":
        return dict(revision=save(path, doc, data["revision"]))
    if action == "cut":
        selected = cut(doc, selected, data["points"])
    elif action == "merge":
        selected = merge(doc, selected, data["other"])
    elif action == "link":
        add_link(doc, selected, data["other"], data["xy"])
    elif action != "check":
        raise ValueError("未知操作")
    return dict(project=check(doc), id=selected)


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, status=200, mime="application/json"):
        data = body if isinstance(body, bytes) else encode(body)
        self.send_response(status)
        self.send_header("Content-Type", mime if mime == "image/png" else mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def serve(self, post):
        host = f"127.0.0.1:{self.server.server_port}"
        path = self.server.project_path
        if self.headers.get("Host") != host or (
            post
            and (
                self.headers.get("Origin") != "http://" + host
                or self.headers.get_content_type() != "application/json"
            )
        ):
            return self.reply(dict(error="只接受本机编辑器请求"), 403)
        try:
            if post:
                size = int(self.headers["Content-Length"])
                if not 0 < size <= LIMIT:
                    raise ValueError("文件大小无效")
                return self.reply(
                    api(
                        self.path.removeprefix("/"),
                        json.loads(self.rfile.read(size)),
                        path,
                    )
                )
            if self.path == "/open":
                with LOCK:
                    doc = check(json.loads(path.read_bytes())) if path.exists() else template()
                    rev = revision(path)
                return self.reply(dict(project=doc, revision=rev, catalog=catalog()))
            if self.path == "/template":
                return self.reply(template())
            if self.path.startswith("/battle-preview/"):
                from tactical import preview

                return self.reply(preview(self.path.removeprefix("/battle-preview/")), mime="image/png")
            files = {
                "/": ("index.html", "text/html"),
                "/app.js": ("app.js", "text/javascript"),
                "/formations.js": ("formations.js", "text/javascript"),
                "/command.js": ("command.js", "text/javascript"),
                "/battle.js": ("battle.js", "text/javascript"),
                "/battle.css": ("battle.css", "text/css"),
                "/ai.js": ("ai.js", "text/javascript"),
                "/style.css": ("style.css", "text/css"),
            }
            if self.path in files:
                name, mime = files[self.path]
                return self.reply((HERE / "web" / name).read_bytes(), mime=mime)
            self.reply({}, 404)
        except (
            KeyError,
            ValueError,
            TypeError,
            IndexError,
            AttributeError,
            OverflowError,
            RecursionError,
            sh.errors.ShapelyError,
            sqlite3.Error,
            OSError,
        ) as e:
            self.reply(dict(error=str(e)), 400)

    def do_GET(self):
        self.serve(False)

    def do_POST(self):
        self.serve(True)


def server(port=0, path=SAVE):
    http = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    http.project_path = path
    return http


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", type=Path)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    if args.check:
        doc = check(json.loads(args.check.read_bytes()))
        print(doc["title"], {key: len(doc[key]) for key in KINDS})
        for event in sorted(doc["events"], key=lambda r: (r["turn"], r["order"])):
            print(
                event["turn"],
                event["order"],
                event["name"],
                event["when"],
                event["action"],
            )
    else:
        with server(args.port) as http:
            url = f"http://127.0.0.1:{http.server_port}/"
            print("战役编辑器", url, "\n项目路径", SAVE, "\n按 Ctrl+C 退出", flush=True)
            if not args.no_browser:
                webbrowser.open(url)
            try:
                http.serve_forever()
            except KeyboardInterrupt:
                pass
