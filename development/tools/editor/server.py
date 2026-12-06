"""Local-only Red Dragon data editor. Python 3.11; no web dependencies."""
from __future__ import annotations
import argparse
import copy
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import threading
import traceback
from urllib.parse import urlsplit, parse_qs
import urllib.request
import webbrowser

from model import (Catalogue, DEV, EDIT_PATH, FIELDS, WEAPON_FIELDS, CATEGORIES, COUNTRIES, RED,
                   EditError, read_document, revision, save_document,
                   preview_document, ref)

HERE = Path(__file__).resolve().parent
from arsenal import (WEAPON_FIELDS, AMMO_FIELDS, validate_library,
                     library_labels)
from arsenal_project import ResourceLibrary


def publish_package(package, release, archive):
    """Keep the previous release usable if any destination is locked."""
    archive.mkdir(parents=True)
    release.mkdir(parents=True, exist_ok=True)
    for f in release.iterdir():
        if f.is_file():
            shutil.copy2(f, archive / f.name)
    published, temporaries = [], []
    try:
        for f in sorted(package.iterdir(), key=lambda f: f.name == 'manifest.xml'):
            tmp = release / (f.name + '.new')
            temporaries.append(tmp)
            shutil.copy2(f, tmp)
            os.replace(tmp, release / f.name)
            published.append(f.name)
    except Exception:
        for name in reversed(published):
            old = archive / name
            if old.exists():
                tmp = release / (name + '.new')
                shutil.copy2(old, tmp)
                os.replace(tmp, release / name)
            else:
                (release / name).unlink()
        raise
    finally:
        for tmp in temporaries:
            tmp.unlink(missing_ok=True)


class Project(ResourceLibrary):
    def __init__(self, edit_path=EDIT_PATH):
        self.catalogue = Catalogue()
        self.path = Path(edit_path)
        self.lock = threading.RLock()
        self.token = secrets.token_hex(24)
        self.build = {'state': 'idle'}
        self.original_donors = self.catalogue.donors()
        self.reload()

    def reload(self):
        self.version = revision(self.path)
        self.doc = read_document(self.path)
        validate_library(self.doc, self.catalogue)
        self.graph, self.names, self.modified, self.tokens, self.recipe = self.catalogue.project()
        self.tokens.update({x['token']: x['text'] for x in library_labels(self.doc)})
        self.project_values = {uid: self.catalogue.values(self.graph, uid, self.names) for uid in self.catalogue.units}
        for uid, values in self.doc['units'].items():
            self.catalogue.validate(int(uid), values, self.graph, self.names)
        for uid, loadout in self.doc.get('loadouts', {}).items():
            self.catalogue.validate_loadout(int(uid), loadout, self.graph, self.doc['library'])
        self.effective, self.effective_names = preview_document(self.catalogue, self.graph, self.names, self.doc)

    def fresh(self):
        if revision(self.path) != self.version:
            self.reload()

    def catalogue_data(self):
        rows = []
        for uid, row in self.catalogue.units.items():
            edits = self.doc['units'].get(str(uid), {})
            u = self.effective.read(uid)
            rows.append(dict(id=uid, name=self.effective_names[uid], original=row['name_en'], country=row['country'],
                side='RED' if row['country'] in RED else 'BLUE', category=row['category'], price=(u.get('ProductionPrice') or [None])[0],
                year=u.get('ProductionYear'), debug=row['debug'], modified=uid in self.modified or bool(edits) or str(uid) in self.doc['loadouts'],
                editor=bool(edits) or str(uid) in self.doc['loadouts'], visible=bool(row['show_any'])))
        return rows

    def changes(self):
        changes = []
        labels = {x['key']: x['label'] for x in FIELDS}
        for uid, fields in self.doc['units'].items():
            for key, after in fields.items():
                changes.append(dict(unit=int(uid), name=self.effective_names[int(uid)], field=labels[key],
                                    before=self.project_values[int(uid)][key], after=after))
        for uid, loadout in self.doc['loadouts'].items():
            for key, edit in loadout.get('edit', {}).items():
                changes.append(dict(unit=int(uid), name=self.effective_names[int(uid)], field='武器 / 弹药 ' + key,
                                    before='原挂载', after=json.dumps(edit, ensure_ascii=False)))
            for a in loadout.get('add', []):
                changes.append(dict(unit=int(uid), name=self.effective_names[int(uid)], field='新增武器', before='—', after=a['source']))
            for key in loadout.get('remove', []):
                changes.append(dict(unit=int(uid), name=self.effective_names[int(uid)], field='移除挂载', before=key, after='—'))
        for kind, entries in self.doc['library'].items():
            for item in entries.values():
                changes.append(dict(unit=item['summary']['source_id'], name=item['name'], field='新武器' if kind == 'weapons' else '新弹药', before='库中无此项', after='已保存'))
        return changes

    def detail(self, uid, effective=None, effective_names=None, document=None):
        if uid not in self.catalogue.units:
            raise EditError('未知单位。')
        g = effective or self.effective
        names = effective_names or self.effective_names
        document = document or self.doc
        values = self.catalogue.values(g, uid, names)
        baseline_names = {i: u['name_en'] for i, u in self.catalogue.units.items()}
        vanilla = self.catalogue.values(self.catalogue.graph(), uid, baseline_names)
        weapons = self.catalogue.weapons(g, uid, self.tokens)
        original_weapons = self.catalogue.weapons(self.graph, uid, self.tokens)
        loadout = document['loadouts'].get(str(uid), {'add': [], 'remove': []})
        keys = {}
        for w in original_weapons:
            if w['key'] not in loadout['remove']:
                keys.setdefault(w['turret'], []).append(w['key'])
        for item in loadout['add']:
            keys.setdefault(item['turret'], []).append('added:' + item['id'])
        for w in weapons:
            w['key'] = keys[w['turret']][w['mount']]
            w['added'] = w['key'].startswith('added:')
            w['edit'] = loadout.get('edit', {}).get(w['key'], {})
            source = w['edit'].get('ammo_source', '')
            w['ammo_label'] = document['library']['ammo'][source.split(':', 1)[1]]['name'] if source.startswith('custom:') else w['name']
        manager = self.graph.module(uid, 'WeaponManager')
        turrets = []
        if manager is not None:
            for i, t in enumerate(self.graph.read(manager).get('TurretDescriptorList', [])):
                oid = ref(t)
                trow = self.graph.read(oid)
                tag = trow.get('Tag', trow.get('TurretName', ''))
                kind = self.graph.cls(oid)
                turrets.append(dict(id=i, name=f'挂点 {i + 1}' + (' · ' + str(tag) if tag else ''), type=kind,
                                    hint='双轴炮塔' if 'TwoAxis' in kind else '步兵挂载' if 'Infanterie' in kind else '单位固定 / 单轴挂载'))
        return dict(id=uid, name=names[uid], country=self.catalogue.units[uid]['country'],
                    category=self.catalogue.units[uid]['category'], values=values, vanilla=vanilla, project=self.project_values[uid],
                    edits=document['units'].get(str(uid), {}), loadout=loadout, weapons=weapons, turrets=turrets,
                    revision=self.version, ship=g.read(uid).get('UnitMovingType') == 9)

    def preview(self, uid, body):
        values = self.catalogue.validate(uid, body.get('values'), self.graph, self.names)
        loadout = self.catalogue.validate_loadout(uid, body.get('loadout', {}), self.graph, self.doc['library'])
        doc = copy.deepcopy(self.doc)
        doc['units'][str(uid)] = values
        doc['loadouts'][str(uid)] = loadout
        graph, names, _, _, _ = self.catalogue.project()
        g, names = preview_document(self.catalogue, graph, names, doc)
        return self.detail(uid, g, names, doc)

    def save(self, uid, body):
        self.fresh()
        if body.get('revision') != self.version:
            raise EditError('配方已在其他窗口或程序中变化，请重新载入后再保存。')
        values = self.catalogue.validate(uid, body.get('values'), self.graph, self.names)
        loadout = self.catalogue.validate_loadout(uid, body.get('loadout', {}), self.graph, self.doc['library'])
        document = copy.deepcopy(self.doc)
        for key, value in [('units', values), ('loadouts', loadout if loadout['add'] or loadout['remove'] or loadout.get('edit') else {})]:
            if value:
                document[key][str(uid)] = value
            else:
                document[key].pop(str(uid), None)
        # Plan before writing: invalid mount slots/variant paths cannot become a
        # saved project. This also validates preserving the existing overlay.
        graph, names, _, _, _ = self.catalogue.project()
        preview_document(self.catalogue, graph, names, document)
        save_document(document, self.path)
        self.reload()
        return dict(detail=self.detail(uid), changes=self.changes(), catalogue=self.catalogue_data())

    def start_build(self):
        if self.build['state'] == 'running':
            raise EditError('构建正在进行。')
        self.fresh()
        if not (DEV / 'build/source-game/Data/WarGame/PC/131544/NDF_Win.dat').exists():
            raise EditError('缺少原版构建源，请先准备 development/build/source-game。')
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        job = DEV / 'build/editor/jobs' / stamp
        job.mkdir(parents=True)
        snapshot = job / 'editor_changes.json'
        snapshot.write_text(json.dumps(self.doc, ensure_ascii=False, indent=2), encoding='utf-8')
        self.build = dict(state='running', revision=self.version, log=str(job / 'build.log'))

        def run():
            env = dict(os.environ, WGRD_GAME_DIR=str(DEV / 'build/source-game'), PYTHONIOENCODING='utf-8')
            cmd = [sys.executable, str(DEV / 'tools/controller/build_release.py'), '--editor', str(snapshot),
                   '--build-dir', str(job / 'build'), '--output', str(job / 'package')]
            try:
                with (job / 'build.log').open('w', encoding='utf-8') as f:
                    result = subprocess.run(cmd, env=env, stdout=f, stderr=subprocess.STDOUT, creationflags=0x08000000 if os.name == 'nt' else 0)
                if result.returncode:
                    raise EditError((job / 'build.log').read_text(encoding='utf-8')[-3500:])
                # Publish only a complete, validated package. Manifest is last;
                # the controller independently verifies all payload digests.
                release = DEV.parent / 'release'
                archive = DEV / 'logs/editor/releases' / stamp
                if revision(self.path) != self.build['revision']:
                    raise EditError('构建期间配方已被外部程序修改，请重新构建。')
                package = job / 'package'
                publish_package(package, release, archive)
                with self.lock:
                    self.build.update(state='done', output=str(release), message='发布包已生成，可通过控制器注入。')
            except Exception as e:
                with self.lock:
                    self.build.update(state='error', message=str(e))
        threading.Thread(target=run, daemon=True).start()
        return dict(self.build)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    @property
    def project(self):
        return self.server.project

    def send(self, payload, status=200, content_type='application/json; charset=utf-8'):
        raw = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode('utf-8') if isinstance(payload, (dict, list)) else payload
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-store' if 'json' in content_type else 'no-cache')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def host_ok(self):
        return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

    def do_GET(self):
        if not self.host_ok():
            return self.send({'error': '无效主机。'}, 403)
        path = urlsplit(self.path).path
        query = parse_qs(urlsplit(self.path).query)
        try:
            with self.project.lock:
                self.project.fresh()
                if path == '/api/health':
                    return self.send(dict(app='rd-data-editor', version='0.2.0', root=str(DEV.parent),
                                          pid=os.getpid(), interpreter=sys.executable,
                                          working_directory=os.getcwd()))
                if path == '/api/bootstrap':
                    return self.send(dict(token=self.project.token, revision=self.project.version, fields=FIELDS, weapon_fields=WEAPON_FIELDS, ammo_fields=AMMO_FIELDS, categories=CATEGORIES,
                        countries=COUNTRIES, catalogue=self.project.catalogue_data(), changes=self.project.changes(), build=self.project.build))
                if path.startswith('/api/units/'):
                    return self.send(self.project.detail(int(path.rsplit('/', 1)[1])))
                if path in ('/api/weapons', '/api/ammo'):
                    q = query.get('q', [''])[0].casefold().strip()
                    start = max(0, int(query.get('offset', ['0'])[0]))
                    return self.send(self.project.resources('ammo' if path == '/api/ammo' else 'weapons', q, start))
                if path == '/api/build':
                    return self.send(dict(self.project.build))
                if path.startswith('/api/raw/'):
                    uid = int(path.rsplit('/', 1)[1])
                    if uid not in self.project.catalogue.units:
                        raise EditError('未知单位。')
                    g = self.project.effective
                    modules = []
                    for name, val in g.read(uid)['Modules']:
                        oid = g.base(ref(val))
                        try:
                            modules.append(dict(name=name, object=oid, type=g.cls(oid), fields=g.read(oid)))
                        except (KeyError, TypeError):
                            modules.append(dict(name=name, object=oid, fields={}))
                    weapons = []
                    for w in self.project.catalogue.weapons(g, uid, self.project.tokens):
                        a = g.read(w['ammo_id'])
                        hit = ref(a.get('HitRollRule'))
                        weapons.append(dict(name=w['name'], mount=g.read(w['mount_id']), ammo=a, hit_rule=g.read(hit) if hit is not None else {}))
                    return self.send(dict(unit=g.read(uid), modules=modules, weapons=weapons))
                if path.startswith('/portraits/'):
                    uid = int(Path(path).stem)
                    # Read only whitelisted project images, not client paths.
                    for group in self.project.recipe.get('portraits', []):
                        for item in group['items']:
                            if item['unit_id'] == uid:
                                f = DEV / 'mod/assets' / item['image']
                                if f.is_file():
                                    return self.send(f.read_bytes(), content_type=mimetypes.guess_type(f.name)[0])
                    f = DEV / 'build/editor/assets' / f'{uid}.webp'
                    if f.is_file():
                        return self.send(f.read_bytes(), content_type='image/webp')
                    return self.send((HERE / 'web/unit.svg').read_bytes(), content_type='image/svg+xml')
                files = {'/': 'index.html', '/app.js': 'app.js', '/weapon_editor.js': 'weapon_editor.js', '/style.css': 'style.css', '/unit.svg': 'unit.svg'}
                if path in files:
                    f = HERE / 'web' / files[path]
                    return self.send(f.read_bytes(), content_type=mimetypes.guess_type(f.name)[0] + '; charset=utf-8')
                self.send({'error': '未找到。'}, 404)
        except (ValueError, KeyError, EditError) as e:
            self.send({'error': str(e)}, 400)
        except Exception:
            traceback.print_exc()
            self.send({'error': '读取失败，请检查编辑器日志。'}, 500)

    def do_POST(self):
        origin = self.headers.get('Origin')
        expected = f'http://127.0.0.1:{self.server.server_port}'
        if not self.host_ok() or origin != expected or self.headers.get('X-RD-Token') != self.project.token:
            return self.send({'error': '请求来源无效，请从本机编辑器页面操作。'}, 403)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if size > 262144 or self.headers.get_content_type() != 'application/json':
                raise EditError('请求格式或大小无效。')
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise EditError('请求内容必须是对象。')
            path = urlsplit(self.path).path
            with self.project.lock:
                if self.project.build['state'] == 'running' and path != '/api/controller':
                    raise EditError('请等待当前构建结束后再保存。')
                if path.startswith('/api/units/'):
                    return self.send(self.project.save(int(path.rsplit('/', 1)[1]), data))
                if path.startswith('/api/preview/'):
                    return self.send(self.project.preview(int(path.rsplit('/', 1)[1]), data))
                if path in ('/api/library/weapons', '/api/library/ammo'):
                    return self.send(self.project.save_resource(path.rsplit('/', 1)[1], data))
                if path == '/api/build':
                    if data.get('revision') != self.project.version:
                        raise EditError('配方版本已变化，请重新载入。')
                    return self.send(self.project.start_build())
                if path == '/api/controller':
                    exe = DEV.parent / 'release/RDController.exe'
                    subprocess.Popen([str(exe)], cwd=exe.parent)
                    return self.send({'ok': True})
                self.send({'error': '未找到。'}, 404)
        except (EditError, ValueError, KeyError, TypeError) as e:
            self.send({'error': str(e)}, 400)
        except Exception:
            traceback.print_exc()
            self.send({'error': '操作失败，请检查编辑器日志。'}, 500)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=18710)
    parser.add_argument('--open', action='store_true')
    parser.add_argument('--project-file', type=Path, default=EDIT_PATH)
    args = parser.parse_args()
    url = f'http://127.0.0.1:{args.port}'
    try:
        with urllib.request.urlopen(url + '/api/health', timeout=1) as r:
            prior = json.load(r)
            if prior.get('app') == 'rd-data-editor' and prior.get('root') == str(DEV.parent):
                if args.open:
                    webbrowser.open(url)
                return
    except Exception:
        pass
    project = Project(args.project_file)
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    server.project = project
    if args.open:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    print(url, flush=True)
    server.serve_forever()


if __name__ == '__main__':
    try:
        main()
    except Exception:
        log = DEV / 'logs/editor/startup-error.log'
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(traceback.format_exc(), encoding='utf-8')
        raise
