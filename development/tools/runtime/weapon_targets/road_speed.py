"""Normalize maximum road speeds without changing off-road movement or terrain access."""
from collections import Counter
from math import isclose
from awacs.build_data import body
from weapon_targets.aps import APSEditor

MOVEMENT={2:'wheeled',3:'wheeled',7:'wheeled',5:'tracked',8:'tracked'}
# These four naval descriptors borrow the amphibious land controller.
BOATS={'Unit_Barge_OTAN','Unit_Barge_PACT','Unit_ProtoBatal_OTAN','Unit_ProtoBatal_PACT'}


def vehicles(db,r,spec):
    names={c['unit']:c['name'] for section in ('china','strait') for c in r[section]['cards']}
    # A doomed paradrop over the sea briefly borrows another vehicle's movement.
    splash={c['water'] for c in r['airdrop']['cards'] if c.get('water')}
    exceptions={name:k for k in ('tracked','wheeled') for name in spec.get(k+'_models',[])}
    touched=set()
    excluded=set()
    for i in range(len(db.o)):
        if db.cls(i)!='TUniteAuSolDescriptor':continue
        row=db.read(i)
        mtype=row.get('UnitMovingType')
        if mtype not in MOVEMENT:continue
        debug=row['ClassNameForDebug']
        if debug in BOATS:
            excluded.add(debug)
            continue
        if i in splash:continue
        m=body(db,dict(row['Modules'])['MouvementHandler'])
        motion=db.read(m)
        assert db.cls(m)=='TMouvementHandlerLandVehicleDescriptor'
        assert motion['UnitMovingType']==mtype and motion['Maxspeed']>0,(i,debug)
        name=names.get(i,debug)
        kind=exceptions.get(name,MOVEMENT[mtype])
        if name in exceptions:touched.add(name)
        land=motion['Maxspeed']/52.
        yield i,m,name,mtype,kind,land,land*(1+motion.get('SpeedBonusOnRoad',0))
    assert excluded==BOATS and touched==set(exceptions),(excluded,set(exceptions)-touched)


def plan(db,r,spec):
    desired={}
    totals=Counter()
    edits=[]
    for i,m,name,mtype,kind,land,road in vehicles(db,r,spec):
        target=spec[kind]
        assert 0<land<=target and desired.setdefault(m,target)==target,(i,name,m)
        totals[kind]+=1
        if not isclose(road,target,abs_tol=1e-4):
            edits.append([i,m,name,mtype,kind,land,round(road,4),target])
    assert totals['tracked']>800 and totals['wheeled']>500
    return dict(totals=dict(totals),modules=len(desired),edits=edits)


def apply(data,r,spec):
    e=APSEditor(data)
    meta=r['road_speed']=plan(e.db,r,spec)
    for _,mid,_,_,_,land,_,target in meta['edits']:
        e.patch(mid,SpeedBonusOnRoad=target/land-1.)
    return e.finish()


def verify(before,after,final,r,spec):
    a,b=(APSEditor(blob).db for blob in (before,after))
    meta=r['road_speed']
    assert plan(a,r,spec)==meta and len(a.o)==len(b.o)
    changed={v[1] for v in meta['edits']}
    assert changed=={i for i in range(len(a.o)) if a.o[i]!=b.o[i]}
    for i in changed:
        assert a.cls(i)=='TMouvementHandlerLandVehicleDescriptor'
        assert a.read(i)|{'SpeedBonusOnRoad':b.read(i)['SpeedBonusOnRoad']}==b.read(i)==final.read(i)
    assert plan(b,r,spec)==dict(meta,edits=[])
    # Airborne copies add vehicles but reuse the original movement modules.
    totals=Counter(meta['totals'])
    for card in r.get('lift',{}).get('cards',[]):
        row=final.read(card['unit'])
        if row.get('UnitMovingType') not in MOVEMENT:continue
        source=final.read(card['donor'])
        assert dict(row['Modules'])['MouvementHandler']==dict(source['Modules'])['MouvementHandler']
        totals[MOVEMENT[row['UnitMovingType']]]+=1
    result=plan(final,r,spec)
    modules=meta['modules']
    if 'zubr_motion' in r:
        # The naval purchase card keeps type 9. Only its deployed hull gets
        # a private amphibious controller after the regular road-speed pass.
        totals['tracked']+=1
        modules+=1
    assert result==dict(meta,totals=dict(totals),modules=modules,edits=[]),result['edits'][:5]
    print('PASS road speeds',meta['totals'],len(meta['edits']),'vehicle changes',len(changed),'modules')
    return changed
