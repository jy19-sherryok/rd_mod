"""Read the installed non-infantry additions without changing game files."""
import json
from fpv.build_data import Editor,Edat,MEMBER,ROOT,dictionary
from fpv.deploy import ACTIVE
from awacs.build_data import body

def inventory():
    d=Editor(Edat(ACTIVE/'131544/NDF_Win.dat').get(MEMBER)).db
    loc=Edat(ACTIVE/'130278/131544/ZZ_Win.dat')
    labels=dictionary(loc.get(next(n for n in loc.entries if n.endswith(r'\localisation\unites.dic'))))
    out=[]
    for i in range(len(d.o)):
        if d.cls(i)!='TUniteAuSolDescriptor':continue
        u=d.read(i);name=u.get('ClassNameForDebug','')
        if i not in (20061,20066,20067,20189) and not any(s in name for s in ('XJU9','Unit_RD_')):continue
        if 'FPV' in name or 'GroupeCombat' in dict(u.get('Modules',[])):continue
        mods={k:body(d,r) for k,r in u.get('Modules',[]) if d.cls(r['ref'])!='TModuleSelector' or 'Default' in d.read(r['ref'])}
        row={'id':i,'internal':name,'name':str(labels.get(bytes.fromhex(u['NameInMenuToken']),b'').decode('utf-16le',errors='replace')),'unit':{k:v for k,v in u.items() if k not in ('Modules',)}}
        row['modules']={k:{'id':oid,'class':d.cls(oid),'data':d.read(oid)} for k,oid in mods.items() if k in ('TypeUnit','ScannerConfiguration','Scanner','MouvementHandler','Damage','Fuel','WeaponManager','Visibility','Supply')}
        row['weapons']=[]
        if 'WeaponManager' in mods:
            for tr in d.read(mods['WeaponManager']).get('TurretDescriptorList',[]):
                for mr in d.read(tr['ref'])['MountedWeaponDescriptorList']:
                    m=d.read(mr['ref']);a=m['Ammunition']['ref'];row['weapons'].append({'mount':mr['ref'],'ammo':a,'data':d.read(a)})
        if 'TextureForInterface' in u:row['portrait']=d.read(u['TextureForInterface']['ref'])
        out.append(row)
    return out

if __name__=='__main__':
    out=inventory();path=ROOT/'development/build/equipment-audit';path.mkdir(exist_ok=True)
    (path/'inventory.json').write_text(json.dumps(out,indent=2),encoding='utf8')
    for r in out:
        u=r['unit'];print(r['id'],r['internal'],repr(r['name']),u.get('ProductionPrice'),u.get('ProductionYear'),u.get('VitesseCombat'),r.get('portrait'))
