"""Optional 40-point ZBD-04A for the ordinary JIXIEHUA squad."""
import json
import math

from awacs.build_data import body
from fpv.build_data import Edat
from weapon_targets.c625 import WORK, DIST, mesh, appearance

VEHICLE = 'CHI_155fc60704'
SQUAD = 'CHI_41215edce1'
ORDER = ('s2','gun100_HEAT','gun100_HE','s0','s1','s3')


def pair(units,weapons):
    from weapon_targets.china import MOD
    rows={v['platform']:v for v in json.loads(MOD.read_bytes())['cards']}
    for platform,number in ((VEHICLE,1028),(SQUAD,1029)):
        unit=units[platform]
        row=rows[platform]
        load,=[l for l in unit['loadouts'] if l['id']==row['id']]
        spec={k:row[k] for k in ('id','platform','name','price','donor','photo')}
        spec.update(fields=unit['fields'],role=unit['class'],domain=unit['domain'],branch=unit['branch'],
                    smoke=unit['active_smoke_count'],tags=[],slots=[],ground=True,serializer_id=number)
        if platform==VEHICLE:
            slots={s['id']:s for s in load['slots']}
            assert set(slots)==set(ORDER)
            ordered=[slots[k] for k in ORDER]
            assert ordered[1]['magazine']==ordered[2]['magazine']!=ordered[3]['magazine']==ordered[4]['magazine']
            spec.update(vehicle=row['vehicle'],frame=row['frame'],layout=['HJ-9','100mm','30mm','GPMG'],
                        mount_slots=list(range(6)))
            labels=['HJ-9','100mm','100mm','30mm','30mm','GPMG']
        else:
            spec.update(rides=['ZBD-04A'])
            ordered=load['slots']
            labels=['QBZ-191','GPMG','Light AT']
        for slot,label in zip(ordered,labels,strict=True):
            w=weapons[slot['weapon_id']]
            fields=w['fields']|slot['overrides']
            stock=load['magazines'][slot['magazine']]
            # A complete native stock unit must divide the actual round count.
            fields['display_rounds']=math.gcd(stock,fields['display_rounds'])
            spec['slots'].append(dict(anchor=w['retail_ammo_id'],label=label,ground_fields=fields,
                                      stock=stock,move=slot['fire_on_move']))
        yield spec


def station(d,turrets,clone,ref):
    tr,=turrets
    missile,he,ap30,he30=d.read(tr['ref'])['MountedWeaponDescriptorList']
    assert [d.read(x['ref'])['Ammunition']['ref'] for x in (missile,he,ap30,he30)]==[82053,82054,82055,82056]
    # Same barrel, effects and stock index for both 100 mm rounds. The coax
    # uses the last native inventory counter and the smaller gun's firing FX.
    mg=clone(ap30['ref'],'coax',Ammunition=ref(81730),SalvoStockIndex=3,SalvoStockIndex_ForInterface=3)
    return [ref(clone(tr['ref'],'station',MountedWeaponDescriptorList=[missile,he,he,ap30,he30,ref(mg)]))]


def verify_pair(d,cards,specs,spk_path):
    from weapon_targets.type100 import resource
    from weapon_targets.wz8 import check_airframe_buffer
    vehicle,inf=cards
    assert [x['serializer_id'] for x in cards]==[1028,1029]
    assert [x['name'] for x in cards]==['ZBD-04A','JIXIEHUA']
    def modules(i):
        return dict(d.read(i)['Modules'])
    def rides(i):
        return d.read(body(d,modules(i)['Transportable']))['TransportListAvailableForSpawn']
    assert rides(inf['unit'])[0]=={'ref':vehicle['unit']} and len(rides(inf['unit']))==2
    u=d.read(vehicle['unit'])
    mods=modules(vehicle['unit'])
    assert 'Transporter' in mods and set(u['ProductionPrice'])=={40}
    assert u['MaxDeployableAmount']==[16,12,8,6,4] and u['MaxPacks']==2
    damage=d.read(body(d,mods['Damage']))
    assert damage['MaxDamages']==10 and vehicle['smoke']==8
    props=d.read(d.read(damage['CommonDamageDescriptor']['ref'])['BlindageProperties']['ref'])
    assert [d.read(props['ArmorDescriptor'+side]['ref'])['BaseBlindage']-4
            for side in ('Front','Sides','Rear','Top')]==[7,4,2,2]
    drive=d.read(body(d,mods['MouvementHandler']))
    assert drive['Maxspeed']==65*52 and math.isclose(65*(1+drive['SpeedBonusOnRoad']),110,abs_tol=.001)
    art=d.read(appearance(d,mods['ApparenceModel']))
    assert not art.get('SubDepictions') and not art.get('SubDepictionGenerators')
    assert len(art['DepictionAlternatives'])==6
    assert d.read(mesh(d,art)['ref'])['FileName']==resource('ZBD04A')
    data=(DIST.parent/'assets/meshes/xju9_zbd04a_chi.fbx').read_bytes()
    assert (WORK/'imports/wz8/ZBD04A_paint.png').read_bytes() in data and b'woodland_hd.png' not in data
    assert b'\x89PNG' not in (WORK/'imports/chi-ground/ZBD04A/cargo.fbx').read_bytes()
    for key in (b'Deformer',b'Tourelle_01',b'Axe_Canon_01',b'Canon_01',b'Roue_G6',b'Roue_D6'):
        assert key in data,key
    check_airframe_buffer(Edat(spk_path).get(r'pc\mesh\pack\gfxdescriptor\mesh_all.spk'),b'zbd04a')
    wm=d.read(body(d,mods['WeaponManager']))
    tr,=wm['TurretDescriptorList']
    mounts=[d.read(m['ref']) for m in d.read(tr['ref'])['MountedWeaponDescriptorList']]
    for k in ('SalvoStockIndex','SalvoStockIndex_ForInterface'):
        assert [m.get(k,0) for m in mounts]==[0,1,1,2,2,3]
    ammo=[d.read(m['Ammunition']['ref']) for m in mounts]
    assert [wm['Salves'][m.get('SalvoStockIndex',0)]*a['AffichageMunitionParSalve']
            for m,a in zip(mounts,ammo)]==[4,22,22,500,500,2000]
    assert [a['Arme'] for a in ammo[:5]]==[62,51,3,7,3]
    assert ammo[2]['PhysicalDamages']==3
    for a in ammo[1:3]:
        assert math.isclose(d.read(a['HitRollRule']['ref'])['HitProbability'],.7,abs_tol=1e-6)
        assert math.isclose(60/a['TempsEntreDeuxSalves'],9,abs_tol=1e-5)
    print('PASS: JIXIEHUA + ZBD-04A, 40 points, shared 100 mm HEAT17 / HE3, 9 rpm, 70%, dedicated 2K livery')
