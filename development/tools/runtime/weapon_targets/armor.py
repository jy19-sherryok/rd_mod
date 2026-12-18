"""Production tanks use separate models, keeping the old templates private."""
import json
import math
import struct
from awacs.build_data import body
from weapon_targets.c625 import DIST, appearance, mesh
from weapon_targets.type100 import resource

KEYS=('Q15','Z99A','Z99B','Z96B','ZTL11','ZTD05')
LIGHT=('Q15','ZTL11','ZTD05')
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
        assert len(spec['slots'])==len(load['slots'])==(3 if row['vehicle'] in LIGHT else 4)
        if row['vehicle']=='Z99B':
            agl,=[v for v in scv['slots'] if v['label']=='AGL']
            spec['slots'][2]=dict(agl)
            spec['sources']={'1':81981}
        elif row['vehicle'] in ('Z99A','Z96B','ZTL11','ZTD05'):
            spec['sources']={'1':81464}
            if row['vehicle']=='Z96B':
                spec['sources']['2']=81730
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


def verify_scale(spk):
    # Packed revision 7 stores the six AABB floats 33 bytes before the asset name.
    def footprint(name):
        address=spk.index(name.encode()+b'.ase2ndfbin')
        bounds=struct.unpack_from('<6f',spk,address-33)
        return tuple(bounds[i+3]-bounds[i] for i in (0,1))

    assert spk[:8]==b'MESHPCPC' and struct.unpack_from('<I',spk,8)==(7,)
    length,width=footprint('m1a2_abrams')
    scale=(length/(387*.0254)+width/(144*.0254))*.5
    assert abs(scale-219.561)<.1,scale
    # Overall extent. The 99 smoke banks are now inside the hull width.
    expected={'Z100':(9.485,3.675),'Z100FS':(7.39,3.675),
              'Q15':(9.20,3.30),'Z99A':(11,3.50),'Z99B':(11,3.50),
              'Z96B':(10.65,3.45),'ZTL11':(9.716,3.017),'ZTD05':(9.5,3.37),
              'ZBD04A':(7.2,3.2),'ZBL09':(8,3.01),'Z09CMD':(8,3.01)}
    for key,target in expected.items():
        actual=footprint('zz_xju9_'+key.lower()+'_chi')
        assert all(abs(a/scale-b)<.012 for a,b in zip(actual,target)),(key,actual,target)
    for key,part in [('z100',b'Bow'),('z100fs',b'Bow'),('q15',b'GunSleeve'),
                     ('z99a',b'Bow'),('z99b',b'Bow'),('q15',b'Bow')]:
        assert part in (DIST.parent/f'assets/meshes/xju9_{key}_chi.fbx').read_bytes()
    print('PASS: eleven packed armour models at %.3f units/m relative to M1A2'%scale)


def verify(d,report,specs,spk):
    verify_scale(spk)
    from weapon_targets.wz8 import check_airframe_buffer
    roster={c['serializer_id']:c for c in report['china']['cards']}
    scv=next(i for i in roster[1009]['equipment'] if i['label']=='AGL')
    for sid,key in enumerate(KEYS,1048):
        c=roster[sid]
        unit=d.read(c['unit'])
        assert c['vehicle']==key and unit['Factory']==9 and c['smoke']==8
        assert c['price']==unit['ProductionPrice'][0]==[85,180,195,130,70,65][sid-1048]
        mods=dict(unit['Modules'])
        art=d.read(appearance(d,mods['ApparenceModel']))
        assert not art.get('SubDepictions') and len(art['DepictionAlternatives'])==6
        assert d.read(mesh(d,art)['ref'])['FileName']==resource(key)
        check_airframe_buffer(spk,key.lower().encode())
        data=(DIST.parent/f'assets/meshes/xju9_{key.lower()}_chi.fbx').read_bytes()
        if key in ('Z96B','ZTL11','ZTD05'):
            spec=specs[c['id']]
            moving={'Z96B':5,'ZTL11':3,'ZTD05':8}[key]
            drive=d.read(body(d,mods['MouvementHandler']))
            assert drive['UnitMovingType']==unit['UnitMovingType']==moving
            assert math.isclose(drive['Maxspeed'],spec['fields']['speed']*52.)
            assert 'Transporter' not in mods and spec['fields']['transport_capacity']==0
            assert spec['fields']['amphibious']==(key=='ZTD05')
            assert d.read(body(d,mods['ScannerConfiguration']))['OpticalStrength']==spec['fields']['optics']
            operator='Wheels' if key=='ZTL11' else 'Tracks'
            assert any(d.read(i['ref']).get('OperatorId')==operator for i in art['Operators'])
        light=key in LIGHT
        wheels=4 if key=='ZTL11' else 6
        assert all(s in data for s in (b'Deformer',f'Roue_D{wheels}'.encode(),f'Roue_G{wheels}'.encode(),b'Tourelle_02',b'Axe_Canon_02',b'Fx_Tourelle2_Tir_01'))
        manager=d.read(body(d,mods['WeaponManager']))
        turrets=[d.read(r['ref']) for r in manager['TurretDescriptorList']]
        assert len(turrets)==(3 if key in ('Z99A','Z99B') else 2)
        assert math.isclose(turrets[1]['AngleRotationMax'],math.tau,rel_tol=1e-6)
        for n,turret in enumerate(turrets[:2],1):
            assert any(o.get('ZAxisNode')==f'Tourelle_0{n}' and o.get('YAxisNode')==f'Axe_Canon_0{n}'
                       and o.get('ZAxisPhysicalPropertyName')==turret['Tag']
                       and o.get('YAxisPhysicalPropertyName')==turret['Tag']+'axe'
                       for o in (d.read(v['ref']) for v in art['Operators']))
        assert manager['Salves'][0]==(38 if light else 40)
        groups=[[d.read(m['ref']) for m in t['MountedWeaponDescriptorList']] for t in turrets]
        assert [m.get('SalvoStockIndex',0) for m in groups[0]]==([0,0] if light else [0,0,2])
        assert [d.read(m['Ammunition']['ref'])['Arme'] for m in groups[0][:2]]==[25 if light else 30,3]
        if key in ('Z99A','Z99B'):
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
        if key in ('Z96B','ZTL11','ZTD05'):
            assert slot['stock']==spec['slots'][2]['stock']
            if key=='Z96B':
                coax=d.read(groups[0][2]['Ammunition']['ref'])
                assert manager['Salves'][2]*coax['AffichageMunitionParSalve']==4400
        if key=='Z99B':
            assert slot['label']=='AGL' and slot['stock']==scv['stock']==360 and slot['ammo']!=scv['ammo']
            for k in ('Arme','Caliber','PhysicalDamages','PorteeMaximale','NbTirParSalves','SuppressDamages'):
                assert ammo[k]==d.read(scv['ammo'])[k],k
        else:
            assert slot['label']=='QJC-89'
        donor=specs[c['id']]['donor']
        assert mods['ApparenceModel']!=dict(d.read(donor)['Modules'])['ApparenceModel']
    print('PASS: independent ZTQ-15, ZTZ-99A and 99B, 96B, ZTL-11, ZTD-05, SCV AGL, APS and coax')
