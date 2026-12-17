"""Managed mortar-launched loitering entities, built inside the unified layer."""
import argparse
import json
from pathlib import Path
import struct
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fpv.build_data import ROOT, Edat, MEMBER
from airborne_ew.build_data import token, digest
from weapon_targets.aps import APSEditor
from awacs.build_data import body

CONFIG = ROOT/'development/mod/loitering.json'
FX_MEMBER = r'pc\ndf\patchable\gamefx.ndfbin'
KEY = 'loitering/vasilek/v1/'


class LoiteringEditor(APSEditor):
    def template(self,source,field):
        encoded=super().template(source,field)
        if len(encoded)==8 and struct.unpack_from('<I',encoded)[0] in (17,18):
            # The LINK depiction has Actions=[]; a nonempty same-class
            # template supplies the registered key/value wire types.
            for i in range(len(self.db.o)):
                if self.db.cls(i)==self.db.cls(source) and self.db.read(i).get(field):
                    candidate=super().template(i,field)
                    if len(candidate)>8:return candidate
        return encoded


def recipe(e,c):
    d=e.db;ref=e.ref;uid=c['launcher'];u=d.read(uid);mods=dict(u['Modules'])
    assert u['ClassNameForDebug']=='Unit_MTLB_Vasilek'
    original=c['he_ammunition'];a=d.read(original)
    assert a['ProjectileType']==1 and a['TirIndirect'] and a['NbTirParSalves']==4
    ammo=e.clone(original,KEY+'ammunition');label=token(KEY+c['name'])
    # The native mortar still needs its physical-flight eligibility solver.
    # Hide its flying cosmetic through the private launch action, not by
    # disabling physics on the ammunition itself.
    e.patch(ammo,Name=label.hex(),TypeName=label.hex(),Arme=3,PhysicalDamages=c['infantry_he'],Level=3)
    # Launch one physical round. At contact choose exactly one native payload,
    # after the loitering sensor has selected its actual target.
    heat=e.clone(original,KEY+'heat-payload')
    e.patch(heat,Name=label.hex(),TypeName=label.hex(),Arme=34+c['other_heat'],PhysicalDamages=1.,Level=2,EfficaciteSelonPortee=False,
            RadiusSplashPhysicalDamages=d.read(88703)['RadiusSplashPhysicalDamages'])
    for payload in (ammo,heat):
        if payload not in e.topo:e.topo.append(payload)
    # Keep the real mortar (including its native range-dependent release
    # solution and four-shot magazine); replace just its HE mount ammunition.
    wm=d.read(body(d,mods['WeaponManager']));turrets=[];replaced=0
    for index,tr in enumerate(wm['TurretDescriptorList']):
        mounts=[];changed=False
        for mi,mr in enumerate(d.read(tr['ref'])['MountedWeaponDescriptorList']):
            if d.read(mr['ref'])['Ammunition']==ref(original):
                mount=e.clone(mr['ref'],KEY+f'mount/{index}/{mi}')
                e.patch(mount,Ammunition=ref(ammo),EffectTag='weapon_effet_tag4')
                mounts.append(ref(mount));changed=True;replaced+=1
            else: mounts.append(mr)
        if changed:
            private=e.clone(tr['ref'],KEY+f'turret/{index}')
            e.patch(private,MountedWeaponDescriptorList=mounts);turrets.append(ref(private))
        else: turrets.append(tr)
    assert replaced==1
    mods['WeaponManager']=ref(e.selector(mods['WeaponManager']['ref'],KEY+'weapons',TurretDescriptorList=turrets)[0])
    # The owned entity is a munition, never a controllable company/helicopter.
    # Damage and visibility use native modules; the manager owns its movement.
    template=100026;mm={k:v for k,v in d.read(template)['Modules'] if k in ('Position','Flags','LinkTeam','Experience')}
    sensor=dict(d.read(c['sensor_donor'])['Modules'])
    scanner=e.clone(body(d,sensor['ScannerConfiguration']),KEY+'scanner')
    e.patch(scanner,OpticalStrength=c['optical_strength'],OpticalStrengthAltitude=c['optical_strength'],
            SpecializedOpticalStrengths=[[6,c['optical_strength']]])
    mm.update(ScannerConfiguration=ref(scanner),Scanner=ref(body(d,sensor['Scanner'])),Visibility=ref(body(d,sensor['Visibility'])))
    damage=e.clone(108789,KEY+'health');e.patch(damage,MaxDamages=float(c['health']),MaxHPForHUD=c['health']);mm['Damage']=ref(damage)
    flags=e.clone(body(d,mm['Flags']),KEY+'flags')
    fs=d.read(body(d,mm['Flags']))['InitialFlagSet']
    e.patch(flags,InitialFlagSet=[v for v in fs if v!=78]+[v for v in (10,57,109) if v not in fs]);mm['Flags']=ref(flags)
    position=e.clone(body(d,mm['Position']),KEY+'position')
    e.patch(position,InGeoDb=True,AddToHexagonMap=False,PorteurMustBeVisible=True,RelativeScanningPosition=[0.,0.,0.])
    mm['Position']=ref(position)
    typ=e.clone(102864,KEY+'role');e.patch(typ,TypeUnitValue=48,GenerateName=False);mm['TypeUnit']=ref(typ)
    visual_missile=d.read(c['visual_ammunition_donor'])['MissileDescriptor']['ref']
    assert d.read(visual_missile)['ClassNameForDebug']=='Missile_AGM114A'
    visual=dict(d.read(visual_missile)['Modules'])
    appid=body(d,visual['ApparenceModel']);app=d.read(appid);carrier=app['Depiction']['ref'];tid=d.read(carrier)['DepictionTemplate']['ref']
    appearance=e.clone(tid,KEY+'template')
    # Retail Hellfire mesh and propulsion on/off actions, without any FPV
    # mesh, rotor or custom aircraft-exhaust operator/property dependency.
    car=e.clone(carrier,KEY+'carrier');e.patch(car,DepictionTemplate=ref(appearance))
    appcopy=e.clone(appid,KEY+'appearance');e.patch(appcopy,Depiction=ref(car),PickableObject=False);mm['ApparenceModel']=ref(appcopy)
    entity=e.clone(template,KEY+'entity');e.patch(entity,Modules=list(mm.items()),WorldIndex=0,
        ClassNameForDebug='Projectile_RD_Vasilek_Loitering',_ShortDatabaseName='Descriptor_Projectile_RD_Vasilek_Loitering')
    if entity not in e.topo: e.topo.append(entity)
    # Keep the original mortar launch sound. The native HE shell's cosmetic
    # flight is replaced by the owned entity; smoke retains its original FX.
    launcher_app=d.read(body(d,mods['ApparenceModel']));launcher_car=launcher_app['Depiction']['ref'];launcher_tid=d.read(launcher_car)['DepictionTemplate']['ref']
    launcher_tp=d.read(launcher_tid);sound_only=e.clone(67192,KEY+'launch-sound');e.patch(sound_only,SubHappenings=[ref(81412)])
    private_tp=e.clone(launcher_tid,KEY+'launcher-template')
    e.patch(private_tp,Actions=launcher_tp['Actions']+[[['weapon_effet_tag4','tir','1'],ref(sound_only)]])
    private_car=e.clone(launcher_car,KEY+'launcher-carrier');e.patch(private_car,DepictionTemplate=ref(private_tp))
    src=mods['ApparenceModel']['ref']
    if d.cls(src)=='TModuleSelector':copy=e.selector(src,KEY+'launcher-appearance',Depiction=ref(private_car))[0]
    else:copy=e.clone(src,KEY+'launcher-appearance');e.patch(copy,Depiction=ref(private_car))
    mods['ApparenceModel']=ref(copy);e.patch(uid,Modules=list(mods.items()))
    return dict(unit=uid,ammo=ammo,heat_ammo=heat,entity=entity,scanner=scanner,appearance_template=appearance,
                visual_missile=visual_missile,original_appearance_template=tid,
                launcher_template=private_tp,name_token=label.hex(),original_ammo=original,
                name=c['name'],config=c,native_launch=dict(initial_speed=a['FX_vitesse_de_depart'],friction=a['FX_frottement'],
                gravity=-2150.,low_arc=a.get('FX_tir_tendu',False),solver='0xf26d90',interpolator=7083,gravity_constant=4198)),{label:c['name'].encode('utf-16le')}


def target_kind(d,row):
    mods=dict(row['Modules'])
    if 'MouvementHandler' not in mods: return None
    move=body(d,mods['MouvementHandler']);fields=d.read(move)
    if 'PhysicsConfiguration' in fields:return None
    if 'HeliApparence' in mods or d.cls(move)=='TMouvementHandlerHelicopterDescriptor':return 1
    return 2 if 'Ship' in d.cls(move) or 'Naval' in d.cls(move) else 0


def header(d,r):
    c=r['config'];guid=lambda i:'{{'+','.join(str(v) for v in bytes.fromhex(d.read(i)['DescriptorId']))+'}}'
    lines=['#pragma once','#include <array>','#include <cstdint>','namespace rd::loitering::data {',
           'using Guid=std::array<std::uint8_t,16>;',f'inline const Guid ammo={guid(r["ammo"])};',
           f'inline const Guid heat_ammo={guid(r["heat_ammo"])};',f'inline const Guid entity={guid(r["entity"])};']
    for key in ('launch_speed_factor','native_elevation_factor','sensor_delay_seconds','search_radius_m','sensor_half_angle_deg','cruise_speed_mps','cruise_clearance_m',
                'vertical_speed_mps','terrain_lookahead_m','turn_radius_m','terminal_speed_factor','terminal_accel_seconds','terrain_collision_step_m','maximum_lifetime_seconds'):
        lines.append(f'inline constexpr double {key}={float(c[key]):.12g};')
    ammo=d.read(r['ammo'])
    assert ammo['DispersionAtMaxRange']==ammo['DispersionAtMinRange']>0
    lines.append(f'inline constexpr double dispersion_m={ammo["DispersionAtMaxRange"]*7/520:.12g};')
    for key in ('initial_speed','friction','gravity'):lines.append(f'inline constexpr float native_{key}={float(r["native_launch"][key]):.9f}f;')
    lines.append(f'inline constexpr bool native_low_arc={str(r["native_launch"]["low_arc"]).lower()};')
    classes=sorted((bytes.fromhex(d.read(i)['DescriptorId']),target_kind(d,d.read(i)),
                    'GroupeCombat' in dict(d.read(i)['Modules'])) for i in range(len(d.o)) if d.cls(i)=='TUniteAuSolDescriptor')
    classes=[(g,k,inf) for g,k,inf in classes if k is not None]
    lines+=['struct TargetClass {Guid guid;unsigned kind;bool infantry;};',f'inline const std::array<TargetClass,{len(classes)}> targets{{{{']
    lines+=['TargetClass{{{'+','.join(str(v) for v in g)+'}},'+str(k)+','+str(inf).lower()+'},' for g,k,inf in classes]
    lines+=['}};','}']
    return '\n'.join(lines)+'\n'


def build(source,out):
    out.mkdir(parents=True,exist_ok=True);c=json.loads(CONFIG.read_text())
    assert c['launch_speed_factor']==1 and c['native_elevation_factor']==2
    archive=Edat(source);assert c['exhaust_enabled'] is True
    fxdb=APSEditor(archive.get(FX_MEMBER)).db
    assert fxdb.cls(7083)=='TProjectileInterpolatorActionDescriptor'
    assert fxdb.read(7083)['Gravity']=={'ref':4198} and fxdb.read(4198)['Value']==-2150
    e=LoiteringEditor(archive.get(MEMBER));r,labels=recipe(e,c);packed,d=e.finish()
    archive.write(out/'NDF_Win.dat',{MEMBER:packed})
    r.update(source_sha256=digest(source),ndf_sha256=digest(out/'NDF_Win.dat'),
             exhaust=dict(enabled=True,method='retail-Hellfire-propulsion-actions',on='fx_propulsion_on',off='fx_propulsion_off'),
             modified_original_objects=[i for i in range(len(e.db.o)) if e.db.o[i]!=d.o[i]])
    (out/'report.json').write_text(json.dumps(r,indent=2));(out/'loitering_data.h').write_text(header(d,r))
    return r,labels

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--ndf',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();r,_=build(args.ndf,args.out);print(json.dumps(r,indent=2))
