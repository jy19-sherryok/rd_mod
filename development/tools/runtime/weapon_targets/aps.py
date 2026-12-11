"""Private ZTZ-99A fourth mount: QW-1 logic, cannon FX and RPG sound."""
from awacs.build_data import body
from airborne_ew.build_data import token
from airborne_ew.build_data import AircraftEditor
import struct
import math


class APSEditor(AircraftEditor):
    def encode(self, template, value):
        # Depiction Actions maps list<string> to ref. Keys have differing
        # lengths. Locate the value using the ORIGINAL first key's length,
        # rather than the size of each newly encoded key.
        kind=struct.unpack_from('<I',template)[0]
        offset={18:8,34:4}.get(kind)
        if offset is not None and len(template)>=offset+8 and struct.unpack_from('<I',template,offset)[0]==17:
            count=struct.unpack_from('<I',template,offset+4)[0]
            end=offset+8+count*8
            assert count and all(struct.unpack_from('<I',template,offset+8+i*8)[0] in (7,28) for i in range(count))
            pairs=value if kind==18 else [value]
            head=template[:4]+(struct.pack('<I',len(value)) if kind==18 else b'')
            return head+b''.join(self.encode(template[offset:end],k)+self.encode(template[end:],v) for k,v in pairs)
        return super().encode(template,value)


def recipe(e, c, missile_modules):
    d=e.db;ref=e.ref;key='weapon-targets/ztz99a-aps/v1/'
    uid=c['unit'];u=d.read(uid);mods=dict(u['Modules'])
    assert u['ClassNameForDebug']=='Unit_XJU9_ZTZ_99A_CHI'
    wm=d.read(body(d,mods['WeaponManager']));trs=wm['TurretDescriptorList']
    turret=d.read(trs[0]['ref']);main=turret['MountedWeaponDescriptorList'][0]['ref']
    main_mount=d.read(main);gun=d.read(main_mount['Ammunition']['ref'])
    stock=c['stock'];stocks=list(wm['Salves']);assert stock>=3 and stocks[stock]<0
    stocks[stock]=c['rounds']
    donor=c['supply_donor_ammo'];qw=d.read(donor);assert qw['ProjectileType']==5 and qw.get('Guidance',0)==0
    missile=e.clone(qw['MissileDescriptor']['ref'],key+'missile')
    # A native guided entity is retained for QW-1 guidance and damage. Its
    # cosmetic missile mesh is removed; cannon FX supplies the visible shot.
    mm={k:v for k,v in missile_modules.items() if k!='ApparenceModel'}
    e.patch(missile,Modules=list(mm.items()),ClassNameForDebug='Projectile_RD_ZTZ99A_APS',
            _ShortDatabaseName='Descriptor_Projectile_RD_ZTZ99A_APS')
    ammo=e.clone(donor,key+'ammunition');name=token(key+'name')
    distance=c['range_m']*(520./7.)
    fields={k:0. for k in ('PorteeMaximale','PorteeMinimale','PorteeMaximaleTBA','PorteeMinimaleTBA',
        'PorteeMaximaleHA','PorteeMinimaleHA','PorteeMaximaleBateaux','PorteeMinimaleBateaux','PorteeMinimaleProjectile')}
    fields.update(PorteeMaximaleProjectile=distance,PorteeMaximaleTBA=distance,
        TempsDeVisee=c['aim_seconds'],Name=name.hex(),Guidance=0,MissileDescriptor=ref(missile),
        AffichageMenu=False,NeedModelChange=False,FX_tir_sans_physic=False,
        FX_vitesse_de_depart=gun['FX_vitesse_de_depart'],FX_frottement=gun['FX_frottement'],FX_tir_tendu=True)
    e.patch(ammo,**fields)
    mount=e.clone(main,key+'mount')
    e.patch(mount,Ammunition=ref(ammo),EffectTag=c['effect_tag'],SalvoStockIndex=stock,
            SalvoStockIndex_ForInterface=-1,TirContinu=False)
    private_turret=e.clone(trs[0]['ref'],key+'turret')
    index=c['turret_index'];target_property=f'TargetPositionTurret{index}';flight_property=f'FlyingTimeAndHit{index}'
    assert index not in [d.read(t['ref']).get('TagIndex',0) for t in trs]
    e.patch(private_turret,MountedWeaponDescriptorList=[ref(mount)],Tag=f'tourelle{index}',TagIndex=index,
        TargetPositionPhysicalPropertyName=target_property,FlyingTimeAndHitPhysicalPropertyName=flight_property,
        VitesseRotation=math.radians(c['rotation_deg_per_second']),AngleRotationMax=2*math.pi,
        AngleRotationMinPitch=math.radians(c['pitch_min_deg']),AngleRotationMaxPitch=math.radians(c['pitch_max_deg']))
    outer,private_wm=e.selector(mods['WeaponManager']['ref'],key+'weapons',
        TurretDescriptorList=trs+[ref(private_turret)],Salves=stocks)
    mods['WeaponManager']=ref(outer)

    app=d.read(body(d,mods['ApparenceModel']));carrier=d.read(app['Depiction']['ref'])
    tid=carrier['DepictionTemplate']['ref'];template=d.read(tid)
    actions=template['Actions'];event=[main_mount['EffectTag'],'tir','1']
    original_fx=next(v['ref'] for k,v in actions if k==event)
    composite=d.read(original_fx);parts=composite['SubHappenings']
    assert len(parts)==2 and d.cls(parts[0]['ref'])=='TSequencingActionHappening'
    action_source=d.read(parts[0]['ref'])['ActionDescriptor']['ref'];action=d.read(action_source)
    # The cannon Y-axis pivot is the mantlet. No launcher, crew or mesh is added.
    # Remap private variables in both the declaration and its FX ActionCall.
    replacements={};variables=[]
    values={'parShotCount':1.,'parWaitBetweenShot':qw['TempsEntreDeuxFx'],
            'parInitialSpeed':gun['FX_vitesse_de_depart'],'parShotOnGround':False,'parImpactOnGround':False}
    for vr in action['LocalVariables']:
        v=d.read(vr['ref']);n=v['_ShortDatabaseName']
        if n not in values:variables.append(vr);continue
        const=e.clone(v['InitialValue']['ref'],key+n+'-value');e.patch(const,Value=values[n])
        private=e.clone(vr['ref'],key+n);e.patch(private,InitialValue=ref(const))
        replacements[vr['ref']]=private;variables.append(ref(private))
    call_source=action['EffetToLaunch']['ref'];call=d.read(call_source)
    fxcall=e.clone(call_source,key+'cannon-fx-call')
    e.patch(fxcall,NamedParams=[[k,ref(replacements.get(v.get('ref'),v.get('ref')))
                              if 'ref' in v else v] for k,v in call['NamedParams']])
    launch=e.clone(action_source,key+'mantlet-launch')
    e.patch(launch,LocalVariables=variables,EffetToLaunch=ref(fxcall),SousMobile=c['anchor'])
    # Independent turret properties must feed the effect destination/duration.
    # The retail tank's AA-MG firing happening provides this native bridge.
    assert d.cls(127002)=='TFiringHappening'
    sequence=e.clone(127002,key+'sequence')
    e.patch(sequence,ActionDescriptor=ref(launch),WorldImpact=[],WaitBetweenShot=qw['TempsEntreDeuxFx'],
        TargetPositionPhysicalPropertyName=target_property,FlyingTimeAndHitPhysicalPropertyName=flight_property)
    # Retail Type 69-I RPG uses this exact launch sound (also its far sound).
    sound=59045;assert d.cls(sound)=='TSoundHappening'
    stream=d.read(d.read(d.read(sound)['SoundDesc']['ref'])['TheSoundStream']['ref'])
    assert stream['FileName'].endswith('/Missile/SFX_Tir_Missile_Medium.wav')
    combined=e.clone(original_fx,key+'cannon-with-rpg-sound')
    e.patch(combined,SubHappenings=[ref(sequence),ref(sound)])
    assert not any(k[0]==c['effect_tag'] for k,v in actions)
    template_copy=e.clone(tid,key+'appearance-template')
    e.patch(template_copy,Actions=actions+[[[c['effect_tag'],'tir','1'],ref(combined)]])
    depiction=e.clone(app['Depiction']['ref'],key+'appearance-carrier')
    e.patch(depiction,DepictionTemplate=ref(template_copy))
    src=mods['ApparenceModel']['ref']
    if d.cls(src)=='TModuleSelector':app_copy=e.selector(src,key+'appearance',Depiction=ref(depiction))[0]
    else:app_copy=e.clone(src,key+'appearance');e.patch(app_copy,Depiction=ref(depiction))
    mods['ApparenceModel']=ref(app_copy);e.patch(uid,Modules=list(mods.items()))
    return dict(unit=uid,ammo=ammo,missile=missile,donor_ammo=donor,mount=mount,turret=private_turret,
        weapon_manager=private_wm,appearance_template=template_copy,effect=combined,launch=launch,
        fxcall=fxcall,sound=sound,stock=stock,rounds=c['rounds'],range_m=c['range_m'],
        aim_seconds=c['aim_seconds'],name_token=name.hex(),anchor=c['anchor'],
        rotation_deg_per_second=c['rotation_deg_per_second'],pitch_min_deg=c['pitch_min_deg'],
        pitch_max_deg=c['pitch_max_deg'],turret_index=index,
        target_kinds=['RPG','FPV','LOITERING','SEAD','ATGM'])
