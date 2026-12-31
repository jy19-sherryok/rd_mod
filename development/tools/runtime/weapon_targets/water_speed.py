"""Resolve optional amphibious speed profiles from the final game descriptors."""
from math import isfinite
from awacs.build_data import body

SURFACES={115232:('Eau',54),115235:('HauteMer',34),115236:('Littoral',22)}


def profiles(db,report):
    for i,(name,mask) in SURFACES.items():
        terrain=db.read(i)
        assert (terrain['Name'],terrain['SDBMask'])==(name,mask)
        assert terrain['SpeedModifierTrack']==terrain['SpeedModifierAllTerrainWheel']==.5
    g=report['ground055']
    rows=[]
    for name,spec in g['config'].items():
        if 'water_kmh' not in spec:continue
        uid=g['units'][name]
        unit=db.read(uid)
        motion=db.read(body(db,dict(unit['Modules'])['MouvementHandler']))
        land=motion['Maxspeed']/52.
        guid=unit['DescriptorId']
        water=spec['water_kmh']
        moving=motion['UnitMovingType']
        assert moving==unit['UnitMovingType'] and moving in (7,8),name
        assert land==spec['speed']>0 and water>0 and isfinite(water),name
        assert len(bytes.fromhex(guid))==16 and not any(row['guid']==guid for row in rows)
        rows.append(dict(unit=uid,name=name,guid=guid,moving=moving,land=land,water=water))
    if 'zubr_motion' in report:
        from weapon_targets.zubr_motion import profile
        boat=profile(db,report['zubr_motion'])
        assert all(row['guid']!=boat['guid'] for row in rows)
        rows.append(boat)
    return rows


def header(rows):
    lines=['#pragma once','namespace rd::water {','inline constexpr Profile profiles[]{']
    for row in rows:
        guid=','.join(str(b) for b in bytes.fromhex(row['guid']))
        lines.append('    {{%s},%d,%.6ff,%.6ff},'%(guid,row['moving'],row['land'],row['water']))
    return '\n'.join(lines+['};','}',''])


def build(db,r,stage):
    r['water_speed']=profiles(db,r)
    r['components'].append('water-speed')
    (stage/'water_speed_data.h').write_text(header(r['water_speed']))


def verify(db,r,stage):
    rows=profiles(db,r)
    assert rows==r['water_speed'] and 'water-speed' in r['components']
    assert (stage/'water_speed_data.h').read_text()==header(rows)
    ztd=next(v for v in rows if v['name']=='ZTD-05')
    assert (ztd['moving'],ztd['land'],ztd['water'])==(8,65,45)
    print('PASS water profiles, amphibious water masks and final descriptor identities',rows)
