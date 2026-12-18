"""Production tanks use separate models, leaving the original TEST units intact."""
import json
import math
from awacs.build_data import body
from weapon_targets.c625 import DIST, appearance, mesh
from weapon_targets.type100 import resource

KEYS=('Q15','Z99A','Z99B')
REFRESH=('Z100','Z100FS','ZBD04A')


def extend(selected,units,weapons,config):
    from weapon_targets.china import MOD
    records={v['platform']:v for v in json.loads(MOD.read_bytes())['cards']}
    scv,=[s for s in selected if s.get('vehicle')=='Z100FS']
    for row in config:
        unit=units[row['platform']]
        card=records[unit['id']]
        spec={k:card[k] for k in ('id','name','price','photo','gun','donor')}
        spec.update(row)
        fields=unit['fields']|card['tuning']
        spec.update(fields=fields,role=unit['class'],domain=unit['domain'],branch='TNK',
                    tags=['APS'] if card['donor']==126813 and card.get('aps',True) else [],
                    smoke=unit['active_smoke_count'],slots=[],ground=True)
        load,=[l for l in unit['loadouts'] if l['id']==spec['id']]
        for s,label in zip(load['slots'],[card['gun'],card['gun'],'QJC-89','7.62mm GPMG']):
            w=weapons[s['weapon_id']]
            spec['slots'].append(dict(anchor=w['retail_ammo_id'],label=label,
                stock=load['magazines'][s['magazine']],ground_fields=w['fields']|s['overrides'],move=s['fire_on_move']))
        assert len(spec['slots'])==len(load['slots'])==(3 if row['vehicle']=='Q15' else 4)
        if row['vehicle']=='Z99B':
            agl,=[v for v in scv['slots'] if v['label']=='AGL']
            spec['slots'][2]=dict(agl)
            spec['sources']={'1':81981}
        elif row['vehicle']=='Z99A':
            spec['sources']={'1':81464}
        selected.append(spec)


def mounts(d,turrets,clone,ref,key):
    # Copy the in-line MG station from the 100's original frame. Keep
    # stock 3 and the fourth event available for APS on both vehicles.
    src=dict(d.read(20067)['Modules'])['WeaponManager']
    first=d.read(body(d,src))['TurretDescriptorList'][0]
    mg=d.read(first['ref'])['MountedWeaponDescriptorList'][2]['ref']
    coax=ref(clone(mg,'coax',EffectTag='weapon_effet_tag5'))
    main=turrets[0]['ref']
    pair=d.read(main)['MountedWeaponDescriptorList']
    turrets[0]=ref(clone(main,'main',MountedWeaponDescriptorList=pair+[coax]))
    if key=='Z99B':
        turrets[1]=ref(clone(turrets[1]['ref'],'rws',AngleRotationMax=math.tau,
                              AngleRotationMinPitch=math.radians(-10),AngleRotationMaxPitch=math.radians(45)))
    return turrets


def actions(original,key):
    events=[]
    for path,event in original['Actions']:
        if path==['weapon_effet_tag3','tir_c','1'] and key=='Z99B':
            event={'ref':60211}
        events.append([path,event])
    events.append([['weapon_effet_tag5','tir_c','1'],{'ref':59386}])
    return events


def verify(d,report,specs,spk):
    from weapon_targets.wz8 import check_airframe_buffer
    roster={c['serializer_id']:c for c in report['china']['cards']}
    scv=next(i for i in roster[1009]['equipment'] if i['label']=='AGL')
    for sid,key in enumerate(KEYS,1048):
        c=roster[sid]
        unit=d.read(c['unit'])
        assert c['vehicle']==key and unit['Factory']==9 and c['smoke']==8
        assert c['price']==unit['ProductionPrice'][0]==[85,180,195][sid-1048]
        mods=dict(unit['Modules'])
        art=d.read(appearance(d,mods['ApparenceModel']))
        assert not art.get('SubDepictions') and len(art['DepictionAlternatives'])==6
        assert d.read(mesh(d,art)['ref'])['FileName']==resource(key)
        check_airframe_buffer(spk,key.lower().encode())
        data=(DIST.parent/f'assets/meshes/xju9_{key.lower()}_chi.fbx').read_bytes()
        assert all(s in data for s in (b'Deformer',b'Roue_D6',b'Roue_G6',b'Tourelle_02',b'Axe_Canon_02',b'Fx_Tourelle2_Tir_01'))
        manager=d.read(body(d,mods['WeaponManager']))
        turrets=[d.read(r['ref']) for r in manager['TurretDescriptorList']]
        assert len(turrets)==(2 if key=='Q15' else 3)
        assert math.isclose(turrets[1]['AngleRotationMax'],math.tau,rel_tol=1e-6)
        for n,turret in enumerate(turrets[:2],1):
            assert any(o.get('ZAxisNode')==f'Tourelle_0{n}' and o.get('YAxisNode')==f'Axe_Canon_0{n}'
                       and o.get('ZAxisPhysicalPropertyName')==turret['Tag']
                       and o.get('YAxisPhysicalPropertyName')==turret['Tag']+'axe'
                       for o in (d.read(v['ref']) for v in art['Operators']))
        assert manager['Salves'][0]==(38 if key=='Q15' else 40)
        groups=[[d.read(m['ref']) for m in t['MountedWeaponDescriptorList']] for t in turrets]
        assert [m.get('SalvoStockIndex',0) for m in groups[0]]==([0,0] if key=='Q15' else [0,0,2])
        assert [d.read(m['Ammunition']['ref'])['Arme'] for m in groups[0][:2]]==[25 if key=='Q15' else 30,3]
        if key!='Q15':
            for tag,turret in ((3,2),(5,1)):
                effect,=[v for path,v in art['Actions'] if path==[f'weapon_effet_tag{tag}','tir_c','1']]
                shot=d.read(d.read(effect['ref'])['SubHappenings'][0]['ref'])
                assert shot['TargetPositionPhysicalPropertyName']==f'TargetPositionTurret{turret}'
                assert d.read(shot['ActionDescriptor']['ref'])['SousMobile'].lower()==f'fx_tourelle{turret}_tir_01'
            assert groups[2][0]['Ammunition']['ref']==report['aps']['ammo'] and manager['Salves'][3]==4
        roof,=groups[1]
        slot=next(i for i in c['equipment'] if i['slot']==1)
        assert roof['SalvoStockIndex']==1 and slot['ammo']==roof['Ammunition']['ref']
        ammo=d.read(slot['ammo'])
        assert slot['stock']==manager['Salves'][1]*ammo['AffichageMunitionParSalve']
        if key=='Z99B':
            assert slot['label']=='AGL' and slot['stock']==scv['stock']==360 and slot['ammo']!=scv['ammo']
            for k in ('Arme','Caliber','PhysicalDamages','PorteeMaximale','NbTirParSalves','SuppressDamages'):
                assert ammo[k]==d.read(scv['ammo'])[k],k
        else:
            assert slot['label']=='QJC-89'
        donor=specs[c['id']]['donor']
        assert mods['ApparenceModel']!=dict(d.read(donor)['Modules'])['ApparenceModel']
    print('PASS: independent ZTQ-15, ZTZ-99A and 99B, SCV AGL, APS and coax')
