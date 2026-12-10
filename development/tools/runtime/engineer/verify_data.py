"""Read back private SPECIAL engineers, transports and non-firing tools."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engineer.build_data import STAGE,CONFIG
from airborne_ew.build_data import AircraftEditor,digest
from fpv.build_data import Edat,MEMBER
from awacs.build_data import body
def main():
    r=json.loads((STAGE/'report.json').read_text());c=json.loads(CONFIG.read_text())
    d=AircraftEditor(Edat(STAGE/'NDF_Win.dat').get(MEMBER)).db;b=AircraftEditor(Edat(STAGE/'source-NDF_Win.dat').get(MEMBER)).db
    assert digest(STAGE/'NDF_Win.dat')==r['ndf_sha256']
    assert [i for i in range(len(b.o)) if d.o[i]!=b.o[i]]==[18632,122358]
    for copy in r['units']:
        u=d.read(copy['unit']);old=b.read(copy['donor'])
        assert u['Factory']==14 and u['MotherCountry']=='CHI'
        for key in ('ProductionPrice','UnitMovingType'):assert u[key]==old[key],key
        mods=dict(u['Modules']);om=dict(old['Modules'])
        for key in ('Damage','MouvementHandler','ApparenceModel'):assert mods.get(key)==om.get(key),key
        assert d.read(body(d,mods['CompanyUnit']))['CompanyDescriptor']=={'ref':copy['company']}
        assert [copy['serializer_id'],{'ref':copy['unit']}] in d.read(122358)['PactUnitIds']
    u=d.read(r['unit']);mods=dict(u['Modules']);wm=d.read(body(d,mods['WeaponManager']))
    assert len(wm['TurretDescriptorList'])==1 and wm['Salves']==[c['tools_stock']]+[-1]*28
    turret=d.read(wm['TurretDescriptorList'][0]['ref']);assert len(turret['MountedWeaponDescriptorList'])==1
    mount=d.read(turret['MountedWeaponDescriptorList'][0]['ref']);assert mount['Ammunition']=={'ref':r['ammunition']}
    ammo=d.read(r['ammunition'])
    assert ammo['PhysicalDamages']==0 and ammo['SuppressDamages']==0
    assert abs(ammo['PorteeMaximale']-c['contact_metres']*520/7)<.01
    assert all(v==0 for k,v in ammo.items() if k.startswith('PorteeMaximale') and k!='PorteeMaximale')
    assert ammo['TempsDeVisee']==c['aim_seconds'] and ammo['TempsEntreDeuxSalves']==c['interval_seconds']
    assert d.read(r['transports'])['TransportListAvailableForSpawn']==[{'ref':x['unit']} for x in r['units'][1:]]
    cm=dict(d.read(r['units'][0]['company'])['Modules']);orders=d.read(body(d,cm['ModernWarfareOrderable']))
    assert all(orders[k] is False for k in ('CanShoot','CanAttack','CanMoveAndAttack'))
    assert c['radius_metres']==500 and c['interval_seconds']==10 and r['naval_exclusions']>0
    print('PASS: private Chinese SPECIAL engineer + three transports, 5000 tools / 25m / 1s aim / 10s reload, isolated originals, unchanged HP/movement/model, naval exclusions')
if __name__=='__main__':main()
