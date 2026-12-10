"""Audit final EW graph, attribute preservation and isolated SEAL inventory."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from electronic_warfare.build_data import STAGE,SOURCE,DONOR,SEALS
from fpv.build_data import Editor,Edat,MEMBER
from awacs.build_data import body

def main():
    r=json.loads((STAGE/'report.json').read_text());d=Editor(Edat(STAGE/'NDF_Win.dat').get(MEMBER)).db
    original=Editor(Edat(STAGE/'source-NDF_Win.dat').get(MEMBER)).db
    before,after=original.read(DONOR),d.read(r['unit'])
    changed={k for k in set(before)|set(after) if before.get(k)!=after.get(k)}
    assert changed=={'DescriptorId','Modules','Factory','Category','NameInMenuToken','ClassNameForDebug','_ShortDatabaseName'},changed
    bm,am=dict(before['Modules']),dict(after['Modules'])
    assert after['Factory']==14 and after['MotherCountry']=='CHI' and after['Category']==3
    assert set(am)-set(bm)=={'WeaponManager'}
    assert set(bm)-set(am)=={'Transporter'}
    assert {k for k in bm if k in am and bm[k]!=am[k]}=={'CompanyUnit','TypeUnit','Halo'}
    assert d.read(body(d,am['TypeUnit']))['TypeUnitValue']==2
    assert after['UnitTypeTokens']==before['UnitTypeTokens']
    assert d.o[DONOR]==original.o[DONOR]
    wm=d.read(body(d,am['WeaponManager']));assert wm['Salves'][0]==1 and wm['HasMainSalvo']
    assert d.read(r['radar'])['SupplyCost']>0
    halo=d.read(r['halo']);circle=d.read(r['circle'])
    assert halo['Property']=='haloElectronicSuppression' and halo['DefaultRadius']==2000*52
    assert circle['MeshMaterialOneCircle']==d.read(4)['MeshMaterialOneCircle']
    assert circle['Color']==[220,65,190,255]
    assert [i for i in range(len(d.o)) if d.cls(i)=='TCosmeticHaloDesc' and d.read(i).get('DefaultRadius')==104000]==[r['halo']]
    old=d.read(body(d,dict(original.read(SEALS)['Modules'])['WeaponManager']))
    new=d.read(body(d,dict(d.read(SEALS)['Modules'])['WeaponManager']))
    assert new['TurretDescriptorList'][:-1]==old['TurretDescriptorList']
    slot=r['seals_inventory_slot'];assert slot==3 and new['Salves'][slot]==2
    assert new['Salves'][:slot]==old['Salves'][:slot] and new['Salves'][slot+1:]==old['Salves'][slot+1:]
    mount=d.read(d.read(new['TurretDescriptorList'][-1]['ref'])['MountedWeaponDescriptorList'][0]['ref'])
    assert mount['SalvoStockIndex']==mount['SalvoStockIndex_ForInterface']==slot
    assert mount['Ammunition']=={'ref':json.loads((STAGE.parents[0]/'fpv/data/report.json').read_text())['aliases']['rd_mod/fpv/v1/inventory-ammo']}
    for i in range(len(original.o)):
        if i not in {18632,SEALS,122358}:assert d.o[i]==original.o[i],i
    print('Verified preserved SX250 attributes, SPECIAL registration, dummy radar, private purple 2000m supply halo and SEAL FPV stock without removing existing weapons')

if __name__=='__main__':main()
