import sys, json, struct
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'tools/runtime/fpv'))
from build_data import Editor,Edat,MEMBER,ROOT
p=Path(r'D:/SteamLibrary/steamapps/common/Wargame Red Dragon/mods/ztz85iia_model_probe/131544/NDF_Win.dat')
e=Editor(Edat(p).get(MEMBER)); d=e.db
for i in ():
    row=d.read(i)
    if i==121517:row={k:v for k,v in row.items() if k!='ValidCombinations'}
    if i==122358:row={k:(str(v)[:400] if 'Ids' in k else v) for k,v in row.items()}
    print(i,d.cls(i),json.dumps(row))
for name in ():
    if name in e.sections:
        a,b=e.sections[name];print(name, bytes(e.raw[a:a+min(b,500)]).hex())
from reader import names
tr,sz=e.sections['TRAN']; strings=names(e.raw[tr:tr+sz])
a,b=e.sections['IMPR'];tree=e.raw[a:a+b]
def visit(offset,prefix):
    token,oid,count=struct.unpack_from('<III',tree,offset);path=prefix+[strings[token]]
    if oid in (69,313,322,323,324,325):print('IMPORT',oid,'/'.join(path))
    for rel in struct.unpack_from('<'+'I'*count,tree,offset+12):visit(offset+12+rel,path)
visit(0,[])
arc=Edat(p)
for member in arc.entries:
    if not ('\\ui\\' in member or 'interface' in member or 'userinterface' in member):continue
    ui=Editor(arc.get(member)).db
    print('UI',member,len(ui.o))
    for i in range(len(ui.o)):
        try:row=ui.read(i)
        except ValueError:continue
        if ui.cls(i).startswith('TUIWargame') or 'DeckConstraint' in ui.cls(i):
            print(i,ui.cls(i),str(row)[:3000])
    if 'components.ndfbin' in member:
        ed=Editor(arc.get(member));a,b=ed.sections['TRAN'];ts=names(ed.raw[a:a+b]);a,b=ed.sections['EXPR'];xt=ed.raw[a:a+b]
        def exports(off,prefix):
            token,oid,count=struct.unpack_from('<III',xt,off);path=prefix+[ts[token]]
            if oid!=0xffffffff and any(s in '/'.join(path) for s in ('CountryResource','CoalitionResource')):
                print('EXPORT',oid,'/'.join(path),ui.read(oid))
                for key,v in ui.read(oid).items():
                    if isinstance(v,list):
                        for x in v[:3]:
                            if isinstance(x,dict) and 'ref' in x:print('CHILD',x['ref'],ui.read(x['ref']))
            for rel in struct.unpack_from('<'+'I'*count,xt,off+12):exports(off+12+rel,path)
        exports(0,[])
