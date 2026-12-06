"""Desktop/CLI launcher with explicit interpreter, logs and readiness checks."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
import urllib.error
import urllib.request
import webbrowser

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LOGS = ROOT / 'development/logs/editor'


def health(url):
    # Local readiness checks must not inherit an HTTP proxy from either launch
    # environment. GUI double-click and shell startup use this same function.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url + '/api/health', timeout=0.8) as response:
            value = json.load(response)
        expected = os.path.normcase(str(ROOT))
        actual = os.path.normcase(os.path.abspath(value.get('root', '')))
        if value.get('app') != 'rd-data-editor' or actual != expected:
            raise RuntimeError('端口已被其他服务占用，请使用 --port 指定其他端口。')
        return value
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=18710)
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error('端口范围为 1024–65535。')
    LOGS.mkdir(parents=True, exist_ok=True)
    url = f'http://127.0.0.1:{args.port}'
    context = dict(utc=datetime.now(timezone.utc).isoformat(), interpreter=sys.executable,
                   launcher=str(Path(__file__).resolve()), working_directory=os.getcwd(),
                   project_root=str(ROOT), local_app_data=os.environ.get('LOCALAPPDATA'), url=url)
    instance = health(url)
    process = None
    if not instance and not args.check:
        if not (ROOT / 'development/baseline/131544/RedDragon_131544.sqlite').is_file():
            raise RuntimeError('缺少本地单位数据库，请先运行 python development/tools/bootstrap.py。')
        log = LOGS / 'server.log'
        with log.open('a', encoding='utf-8') as output:
            process = subprocess.Popen([sys.executable, str(HERE / 'server.py'), '--port', str(args.port)],
                cwd=ROOT, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            instance = health(url)
            if instance:
                break
            if process.poll() is not None:
                detail = log.read_text(encoding='utf-8', errors='replace')[-2500:]
                raise RuntimeError('编辑器启动失败：\n' + detail)
            time.sleep(0.15)
        if not instance:
            raise RuntimeError('编辑器未在 20 秒内就绪，请查看 ' + str(log))
    if not instance:
        raise RuntimeError('编辑器当前未运行。')
    context.update(server=instance, reused=process is None, started_pid=process.pid if process else None)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    (LOGS / 'launches').mkdir(exist_ok=True)
    text = json.dumps(context, ensure_ascii=False, indent=2)
    (LOGS / 'launches' / (stamp + '.json')).write_text(text, encoding='utf-8')
    (LOGS / 'last-launch.json').write_text(text, encoding='utf-8')
    if not args.no_browser and not args.check:
        if not webbrowser.open(url):
            print('浏览器未自动打开，请访问：' + url)
    print('数据编辑器已就绪：' + url)
    print('启动日志：' + str(LOGS / 'last-launch.json'))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        LOGS.mkdir(parents=True, exist_ok=True)
        (LOGS / 'launcher-error.log').write_text(traceback.format_exc(), encoding='utf-8')
        print(str(error), file=sys.stderr)
        sys.exit(1)
