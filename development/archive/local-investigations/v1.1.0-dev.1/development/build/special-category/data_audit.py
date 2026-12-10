import sys,json,re
from pathlib import Path
from collections import defaultdict
sys.path.insert(0,str(Path.cwd()/'development/tools/runtime'))
from country_probe import name_token
from fpv.build_data import Editor,Edat,MEMBER,dictionary
from fpv.deploy import GAME,ACTIVE
stage=Path(__file__).parent
archive=Edat(ACTIVE/'131544/NDF_Win.dat')
report={}
db=Editor(archive.get(MEMBER)).db
factories=defaultdict(list)
for i in range(len(db.o)):
    if db.cls(i)=='TUniteAuSolDescriptor':
        r=db.read(i)
        if 'Factory' in r: factories[r['Factory']].append([i,r.get('AliasName'),r.get('ClassNameForDebug')])
report['factories']={k:{'count':len(v),'examples':v[:8]} for k,v in factories.items()}
report['mechanics']=[{'object':i,'class':db.cls(i),'fields':db.read(i)} for i in range(len(db.o)) if db.cls(i) in ('TDeckAttributes','TShowRoomDeckRuleManager','TShowRoomDeckSerializer')]
for n in [r'pc\ndf\patchable\ui\components.ndfbin',r'pc\ndf\patchable\ui\ingame.ndfbin',r'pc\ndf\patchable\ui\outgame.ndfbin']:
    if n not in archive.entries:continue
    d=Editor(archive.get(n)).db
    rows=[]
    for i in range(len(d.o)):
        r=d.read(i)
        if re.search('factory|recon|categorie|category|showroom|deck',d.cls(i)+' '+json.dumps(r),re.I):rows.append({'object':i,'class':d.cls(i),'fields':r})
    report[n]=rows
report['ui_members']=[n for n in archive.entries if '\\ui\\' in n]
locs={}
tokens={name_token(n):n for n in ['RECON','Reco','RECO','REC','INF','SUP','TNK','LOG','HEL','AIR','NAV','VEH','VHC','SPECIAL']}
for p in [ACTIVE/'116084/130278/ZZ_Win.dat',ACTIVE/'130278/131544/ZZ_Win.dat']:
    a=Edat(p)
    for n in a.entries:
        if not n.endswith('.dic'):continue
        matches=[]
        for k,v in dictionary(a.get(n)).items():
            text=v.decode('utf-16le')
            if k in tokens or re.search(r'(^|\W)(RECON|RECO|INFANTRY|LOGISTICS)(\W|$)',text,re.I):matches.append([k.hex(),tokens.get(k),text])
        if matches:locs[str(p)+'::'+n]=matches
report['localisation']=locs
(stage/'initial.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'factories':report['factories'],'ui_members':report['ui_members'],'loc':locs},ensure_ascii=False,indent=2))
