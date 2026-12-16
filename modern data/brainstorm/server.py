"""隔离brainstorm服务。仅监听127.0.0.1，仅允许保存固定草案文件。

python -B "modern data/brainstorm/server.py" --port 18731
"""
import argparse
import copy
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import socket
import sys
import threading
import time
from urllib.parse import urlsplit
from model import ROOT,DATA,REFERENCE,evaluate,load_document
from schema import UNIT_FIELDS,WEAPON_FIELDS,FPV_FIELDS

WEB=Path(__file__).resolve().parent/'web'
LOCK=threading.Lock()
TOKEN=secrets.token_urlsafe(32)
LIMIT=20*1024*1024
INSTANCE=hashlib.sha256(str(ROOT).casefold().encode('utf-8')).hexdigest()[:20]

def mechanism_reference(document):
    """开发目录刷新来源；独立分发版使用随包参考。"""
    source_root=ROOT.parent/'development'
    if (source_root/'mod/datalink.json').is_file():
        sys.path.insert(0,str(ROOT/'tools'))
        from retail_reference import mechanics
        refreshed=mechanics();mode='project'
    else:
        snapshot=json.loads(DATA.read_text(encoding='utf-8'))
        refreshed=copy.deepcopy(snapshot['mechanisms']);mode='bundled'
    previous={m['id']:m for m in document['mechanisms']}
    for m in refreshed:
        if m['id'] in previous:m['parameters']=copy.deepcopy(previous[m['id']]['parameters'])
    return refreshed,mode


def revision():return hashlib.sha256(DATA.read_bytes()).hexdigest()


def save_document(document,expected):
    with LOCK:
        if expected!=revision():raise RuntimeError('草案已经变化，请刷新后再编辑；未覆盖其他修改。')
        report=evaluate(document)
        if not report['valid']:raise ValueError('\n'.join(report['errors'][:30]))
        # 原子写入与备份都固定在modern data；客户端不能指定路径。
        backup=ROOT/'.local/saves'
        backup.mkdir(parents=True,exist_ok=True)
        old=DATA.read_bytes(); digest=hashlib.sha256(old).hexdigest()
        (backup/f'{time.time_ns()}-{digest[:12]}.json').write_bytes(old)
        temp=DATA.with_name('brainstorm.pending.json')
        encoded=(json.dumps(document,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8')
        try:
            with temp.open('wb') as f:
                f.write(encoded);f.flush();os.fsync(f.fileno())
            os.replace(temp,DATA)
        finally:
            if temp.exists():temp.unlink()
        return revision(),report


class Handler(BaseHTTPRequestHandler):
    server_version='ModernBrainstorm/1'

    def log_message(self,fmt,*args):pass

    def allowed_host(self):return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'

    def respond(self,status,body,ctype='application/json; charset=utf-8'):
        if not isinstance(body,bytes):body=json.dumps(body,ensure_ascii=False,allow_nan=False).encode('utf-8')
        self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers();self.wfile.write(body)

    def do_GET(self):
        if not self.allowed_host():return self.respond(403,{'error':'Host rejected'})
        path=urlsplit(self.path).path
        if path=='/api/bootstrap':
            doc=load_document()
            return self.respond(200,{'document':doc,'revision':revision(),'token':TOKEN,
                'schema':{'unit':UNIT_FIELDS,'weapon':WEAPON_FIELDS,'fpv':FPV_FIELDS},'report':evaluate(doc),
                'reference':json.loads(REFERENCE.read_text(encoding='utf-8'))})
        if path=='/api/health':return self.respond(200,{'application':'modern-data-brainstorm','isolated':True,'schema':1,'instance':INSTANCE,'vision_fields':True,'spawn_altitude':True,'pid':os.getpid()})
        static={'/':'index.html','/app.js':'app.js','/ratings.js':'ratings.js','/style.css':'style.css'}
        if path not in static:return self.respond(404,{'error':'Not found'})
        target=WEB/static[path]
        ctype={'.html':'text/html','.js':'text/javascript','.css':'text/css'}[target.suffix]+'; charset=utf-8'
        self.respond(200,target.read_bytes(),ctype)

    def do_POST(self):
        origin=f'http://127.0.0.1:{self.server.server_port}'
        if not self.allowed_host() or self.headers.get('Origin')!=origin or self.headers.get('X-Brainstorm-Token')!=TOKEN:
            # 读取有界请求体再回403，避免Windows在大草案尚在发送时关闭连接而丢失响应。
            try:length=int(self.headers.get('Content-Length',0))
            except ValueError:length=0
            if 0<length<=LIMIT:self.rfile.read(length)
            return self.respond(403,{'error':'Origin/Host/token rejected'})
        path=urlsplit(self.path).path
        if path not in ('/api/save','/api/validate','/api/refresh-reference'):return self.respond(404,{'error':'Not found'})
        try:
            length=int(self.headers.get('Content-Length',0))
            if not 0<length<=LIMIT:raise ValueError('请求大小无效')
            payload=json.loads(self.rfile.read(length))
            if not isinstance(payload,dict) or set(payload)-{'document','revision'}:raise ValueError('请求包含未知字段/路径')
            doc=payload['document']
            if path=='/api/validate':return self.respond(200,evaluate(doc))
            if path=='/api/refresh-reference':
                refreshed,mode=mechanism_reference(doc)
                return self.respond(200,{'mechanisms':refreshed,'reference_mode':mode,'saved':False})
            rev,report=save_document(doc,payload.get('revision'))
            return self.respond(200,{'revision':rev,'report':report})
        except RuntimeError as exc:return self.respond(409,{'error':str(exc)})
        except (ValueError,KeyError,TypeError,OverflowError,RecursionError) as exc:return self.respond(400,{'error':str(exc)})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int,default=18731);a=p.parse_args()
    class LocalServer(ThreadingHTTPServer):
        # SO_REUSEADDR lets different Windows copies serve the same port.
        allow_reuse_address=False

        def server_bind(self):
            if os.name=='nt':
                self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            super().server_bind()
    for port in range(a.port,min(a.port+30,65536)):
        try:server=LocalServer(('127.0.0.1',port),Handler);break
        except OSError:
            if port==min(a.port+29,65535):raise
    local=ROOT/'.local';local.mkdir(exist_ok=True)
    state=local/'server.json';temp=local/('server-'+str(os.getpid())+'.pending.json')
    temp.write_text(json.dumps({'port':server.server_port,'pid':os.getpid(),'instance':INSTANCE}),encoding='utf-8');os.replace(temp,state)
    print(f'BRAINSTORM http://127.0.0.1:{server.server_port} · local draft only',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

if __name__=='__main__':main()
