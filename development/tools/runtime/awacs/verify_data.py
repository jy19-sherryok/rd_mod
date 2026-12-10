"""Read back a built candidate, including native single-aircraft company rules."""
import json,math,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from awacs.build_data import STAGE,body
from fpv.build_data import Editor,Edat,MEMBER
from awacs.eligibility import radar_asm

def close(a,b):assert math.isclose(a,b,rel_tol=1e-6),(a,b)
def main():
    report=json.loads((STAGE/'report.json').read_text());d=Editor(Edat(STAGE/'NDF_Win.dat').get(MEMBER)).db
    unit=d.read(report['unit']);modules=dict(unit['Modules'])
    assert unit['Factory']==14 and unit['MotherCountry']=='CHI'
    assert 'AttacheAeroport' in modules and 'MissileCarriage' not in modules
    depiction=d.read(report['appearance_template'])
    children=[d.read(r['ref']) for r in depiction['SubDepictions']]
    assert not any(r.get('Anchor','').casefold() in ('pilot','pilote') for r in children)
    assert any(r.get('IdName')=='Landing Gear' for r in children)
    reactor=next(r['ref'] for keys,r in depiction['Actions'] if keys==['reactor'])
    events=d.read(reactor)['SubHappenings']
    anchors=[d.read(d.read(r['ref'])['ActionDescriptor']['ref'])['SousMobile'] for r in events]
    assert set(anchors)=={'FX_Reacteur','FX_Reacteur_02','FX_Reacteur_03','FX_Reacteur_04'} and len(anchors)==4
    company=d.read(report['company']);rows=[d.read(body(d,r)) for _,r in company['Modules']]
    limits=[r for r in rows if 'NbUniteInCompagnieMax' in r]
    assert len(limits)==1 and limits[0]['NbUniteInCompagnieMax']==limits[0]['NbUniteInCompagnieToSpawn']==1
    wm=d.read(body(d,modules['WeaponManager']))
    assert wm['Salves'][0]==1 and wm['HasMainSalvo'] and wm['SalvoIsMainSalvo']==[True]
    mounts=[d.read(m['ref']) for t in wm['TurretDescriptorList'] for m in d.read(t['ref'])['MountedWeaponDescriptorList']]
    assert len(mounts)==1 and mounts[0]['Ammunition']['ref']==report['radar']
    radar=d.read(report['radar'])
    assert radar['SupplyCost']>0, 'Native stock accounting divides by per-round cost'
    assert not radar['TirReflexe'] and radar['InterdireTirReflexe'] and 'MissileDescriptor' not in radar
    assert all(radar[k]==0 for k in ('PhysicalDamages','SuppressDamages','PorteeMaximale','PorteeMaximaleTBA','PorteeMaximaleHA','PorteeMaximaleBateaux'))
    for pair in report['ammo_pairs']:
        original,enhanced=d.read(pair['source']),d.read(pair['enhanced'])
        a,b=d.read(original['HitRollRule']['ref']),d.read(enhanced['HitRollRule']['ref'])
        assert original.get('Guidance')==enhanced.get('Guidance')
        assert pair['air_radar'] or pair['anti_ship']
        assert pair['anti_ship']==radar_asm(d,original)
        for k in ('PorteeMaximaleTBA','PorteeMaximaleHA','PorteeMaximaleProjectile'):
            if original.get(k,0)>0:close(enhanced[k],original[k]*(1.25 if pair['air_radar'] or k=='PorteeMaximaleProjectile' else 1))
        close(enhanced.get('PorteeMaximaleBateaux',0),original.get('PorteeMaximaleBateaux',0)*(1.25 if pair['anti_ship'] else 1))
        for k in ('HitProbability','HitProbabilityWhileMoving'):
            if k in a:close(b[k],min(.9,a[k]*1.5))
        for k in ('PorteeMaximale','PhysicalDamages','IsFireAndForget'):
            assert original.get(k)==enhanced.get(k)
    assert len({p['rule'] for p in report['ammo_pairs']})==len(report['ammo_pairs'])
    by_source={p['source']:p for p in report['ammo_pairs']}
    # Real catalog checks: ship/air/shore Harpoons and YJ-82K included;
    # infrared Penguin, anti-radar HARM and ATGMs excluded.
    assert all(by_source[i]['anti_ship'] for i in (89612,91415,85864,92734))
    assert not any(i in by_source for i in (91064,94046,91700,89828))
    print(f"Verified pilot-free single aircraft, native gear/four engine FX, SPECIAL/airport registration, radar stock/no-fire and {len(report['ammo_pairs'])} isolated radar-AA/ASM ammunition pairs")
if __name__=='__main__':main()
