import json, subprocess
from pathlib import Path
WORKSPACE = Path('development/build/modeling/toolkit-workspace').resolve()
session = [p for p in WORKSPACE.glob('.cache/gui-mcp-*.json') if not p.name.endswith('.client.json')][0]
EXE = Path('development/tools/modeling/wgrd-toolkit-0.13.6/wgrd-gui.exe').resolve()
p = subprocess.Popen([str(EXE),'--internal-mcp-stdio','--internal-mcp-session',str(session)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',errors='replace')
seq=[0]
def send(method,params=None,notify=False):
    seq[0]+=1
    msg={'jsonrpc':'2.0','method':method,'params':params or {}}
    if not notify: msg['id']=seq[0]
    p.stdin.write(json.dumps(msg)+'\n'); p.stdin.flush()
    if notify: return None
    while True:
        line=p.stdout.readline()
        if not line: raise RuntimeError(p.stderr.read()[:1000])
        try: r=json.loads(line)
        except: continue
        if r.get('id')==seq[0]: return r
send('initialize',{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'rd-mod','version':'1'}})
send('notifications/initialized',{},notify=True)
cursor=None
names=[]
while True:
    params={'cursor':cursor} if cursor else {}
    r=send('tools/list',params).get('result',{})
    for t in r.get('tools',[]):
        names.append(t['name'])
        print(t['name'],'|',(t.get('description') or '')[:100])
    cursor=r.get('nextCursor')
    if not cursor: break
print('TOTAL',len(names))
