"""Revise only installed datalink equipment above equipment-polish."""
import json,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from airborne_ew.build_data import AircraftEditor,digest
from fpv.build_data import ROOT,Edat,MEMBER
from fpv.deploy import ACTIVE
from awacs.build_data import body
from datalink.build_data import CONFIG,profile_header,add_trail
STAGE=ROOT/'development/build/datalink-revision'

def tune(e,c,r,mesh_resource):
    d=e.db;ref=e.ref;key='datalink/revision-2';uid=r['unit'];u=d.read(uid);mods=dict(u['Modules'])
    donor=dict(d.read(c['altitude_donor'])['Modules'])
    old=d.read(body(d,mods['MouvementHandler']));alt=d.read(body(d,donor['MouvementHandler']))
    movement=e.clone(body(d,mods['MouvementHandler']),key+'/carrier-flight')
    e.patch(movement,FlyingAltitude=alt['FlyingAltitude'],MinimalAltitude=alt['MinimalAltitude'])
    mods['MouvementHandler']=ref(movement)
    pos=e.clone(body(d,mods['Position']),key+'/carrier-position')
    e.patch(pos,LowAltitudeFlyingAltitude=d.read(body(d,donor['Position']))['LowAltitudeFlyingAltitude']);mods['Position']=ref(pos)
    # A falling bomb must not ask the fighter missile mount to pitch the
    # aircraft towards a ground coordinate. Keep its horizontal envelope.
    weapons=e.clone(body(d,mods['WeaponManager']),key+'/carrier-weapons')
    turrets=list(d.read(body(d,mods['WeaponManager']))['TurretDescriptorList'])
    bomb_turret=e.clone(turrets[1]['ref'],key+'/drop-mount')
    e.patch(bomb_turret,AngleRotationMinPitch=-1.5707963267948966,AngleRotationMaxPitch=1.5707963267948966,
        OwnerTurnHisChassisVerticallyToAttack=False)
    turrets[1]=ref(bomb_turret);e.patch(weapons,TurretDescriptorList=turrets);mods['WeaponManager']=ref(weapons)
    e.patch(uid,Modules=list(mods.items()))
    e.patch(r['ammunition'],PorteeMaximale=c['release_range_metres']*520/7,PorteeMinimale=0.,
        PorteeMaximaleBateaux=c['release_range_metres']*520/7,PorteeMinimaleBateaux=0.,
        TempsEntreDeuxTirs=c['release_interval_seconds'],TempsEntreDeuxFx=c['release_interval_seconds'])
    projectile=r['projectile'];pm=dict(d.read(projectile)['Modules']);app=body(d,pm['ApparenceModel'])
    position=e.clone(body(d,pm['Position']),key+'/munition-position')
    # Native guided munitions are not gameplay units. Their observer inputs
    # are appended explicitly; registering them in the persistent unit spatial
    # index risks retaining references on the different destruction path.
    e.patch(position,InGeoDb=False,AddToHexagonMap=False);pm['Position']=ref(position)
    carrier=d.read(app)['Depiction']['ref'];template=d.read(carrier)['DepictionTemplate']['ref']
    alternatives=[]
    for index,item in enumerate(d.read(template)['DepictionAlternatives']):
        dep=e.clone(item['ref'],key+f'/depiction-{index}');mesh=e.clone(d.read(item['ref'])['MeshDescriptor']['ref'],key+f'/mesh-{index}')
        e.patch(mesh,FileName=mesh_resource);e.patch(dep,MeshDescriptor=ref(mesh));alternatives.append(ref(dep))
    typ=e.clone(template,key+'/template');e.patch(typ,DepictionAlternatives=alternatives)
    gfx=e.clone(carrier,key+'/gfx');e.patch(gfx,DepictionTemplate=ref(typ))
    private=e.clone(app,key+'/appearance');e.patch(private,Depiction=ref(gfx));pm['ApparenceModel']=ref(private)
    e.patch(projectile,Modules=list(pm.items()))
    path,gfx=add_trail(e,key)
    return {'carrier_movement':movement,'carrier_position':pos,'carrier_weapons':weapons,'bomb_turret':bomb_turret,'munition_position':position,'mesh_resource':mesh_resource,'path':path,'gfx':gfx,'altitude':alt['FlyingAltitude'],'speed_unchanged':old['Maxspeed']}

def main():
    STAGE.mkdir(parents=True,exist_ok=True);state=STAGE/'deployment.json'
    assert not state.exists() or json.loads(state.read_text())['status']!='installed','Restore datalink-revision first'
    lower=json.loads((STAGE.parent/'equipment-polish/deployment.json').read_text());assert lower['status']=='installed'
    for p,row in lower['files'].items():assert digest(Path(p))==row['installed'],p
    visual=json.loads((STAGE/'visuals.json').read_text());c=json.loads(CONFIG.read_text());r=json.loads((STAGE.parent/'datalink/report.json').read_text())
    source=ACTIVE/'131544/NDF_Win.dat';shutil.copy2(source,STAGE/'source-NDF_Win.dat');a=Edat(source);e=AircraftEditor(a.get(MEMBER))
    details=tune(e,c,r,visual['model_resource']);packed,final=e.finish();a.write(STAGE/'NDF_Win.dat',{MEMBER:packed})
    shutil.copy2(ACTIVE/'130278/131544/ZZ_Win.dat',STAGE/'ZZ_Win.dat')
    h,count=profile_header(r,c,final);(STAGE/'datalink_data.h').write_text(h)
    for name in ('illumination_data.h','firefighter_data.h','air_ew_data.h','awacs_data.h','engineer_data.h'):shutil.copy2(STAGE.parent/'engineer'/name,STAGE/name)
    r.update(details,source_sha256=digest(source),ndf_sha256=digest(STAGE/'NDF_Win.dat'),changed_objects=sorted(e.changes),class_count=count,visuals=visual)
    (STAGE/'report.json').write_text(json.dumps(r,indent=2));print(json.dumps({'ndf_sha256':r['ndf_sha256'],'altitude':r['altitude'],'objects':r['changed_objects']},indent=2))
if __name__=='__main__':main()
