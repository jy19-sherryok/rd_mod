"""有意义的离线回归：约束、原版锚点、库存、局部覆盖、HTTP写入隔离。"""
import copy
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import urllib.error
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'brainstorm'))
import model
import server


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    doc=model.load_document();ref=json.loads(model.REFERENCE.read_text(encoding='utf-8'))
    report=model.evaluate(doc,ref)
    assert report['valid'],report['errors']
    # 625E's 2,800 m anti-helicopter channel is below the old draft target.
    reviews={c['name']:c['detail'] for c in report['checks'] if not c['passed']}
    assert reviews=={'伴随防空对直升机射程优势':dict(minimum_companion_sam_helo_range=2800,
                  maximum_helo_atgm_ground_range=3150,ratio=.889)},reviews
    assert doc['sync']['version']=='0.55.3-air'
    print('REVIEW',reviews)
    from collections import Counter
    rows=[(u,l) for u in doc['units'] for l in u['loadouts'] if l.get('unit')]
    assert len({l['unit'] for _,l in rows})==574
    assert Counter(u['country'] for u,l in rows)=={'CHI':264,'TW':94,'US':216}
    assert Counter(l['protection'] for u,l in rows)=={None:544,'heavy':20,'special':9,'shield':1}
    assert sum('✪' in l['name'] for u,l in rows)==32
    assert all(('✪' in l['name'])==u['fields']['command'] for u,l in rows)
    roads={l['unit']:(l['name'],(u['fields']|l['variant_fields']).get('road_speed'))
           for u,l in rows}
    assert Counter(v for _,v in roads.values())=={None:359,110:81,150:134}
    assert all(v==150 for n,v in roads.values() if n.startswith(('M1296 ','M142 ','CM-33','ACV-')))
    assert all(v==110 for n,v in roads.values() if n.startswith(('M992A3','ZTD-05','M1A2')))
    ztd=next((u,l) for u,l in rows if l['name']=='ZTD-05')
    assert (ztd[0]['fields']['speed'],ztd[1]['water_speed_kmh'])==(65,45)
    slots=[s for _,l in rows for s in l['slots']]
    assert Counter(s.get('sam_tier') for s in slots if s.get('sam_tier'))=={
        'top':6,'advanced':4,'standard':6,'medium':13}
    planes=Counter((u['fields']['hp'],u['fields']['armor_front']) for u,l in rows
                   if u['fields'].get('aircraft_weight_class') in ('heavy','medium','light','sixth','bomber'))
    assert planes=={(10,0):2,(12,1):50,(13,1):65,(15,2):26},planes
    assert sum(s.get('arc_deg')==60 for s in slots)==7
    assert sum(bool(s.get('full_salvo')) for s in slots)==11
    assert all('OWN_VISION' in s['live_tags'] and s['observer']['air_vision_m']>0 for s in slots if s.get('full_salvo'))
    assert all(s['live_ammo']==a['ammo'] and s['display_name']==a['name'] and l['magazines'][s['magazine']]==a['stock']
               for _,l in rows for s,a in zip(l['slots'],l['equipment'],strict=True))
    sea=next(u for u,l in rows if u['campaign']['code']=='AUX05')
    effects={a['mechanism_id']:a['overrides'] for a in sea['abilities']}
    assert effects['awacs']['strength_pct']==20 and effects['air_ew']['strength_pct']==30
    assert effects['ground_ew']==dict(radius_m=4000,local_multiplier=2.5)
    for key,field,bad in [('infantry_armor','level',1.1),('awacs','strength_pct',-1),('spectrum','defence_share',2)]:
        clone=copy.deepcopy(doc)
        next(m for m in clone['mechanisms'] if m['id']==key)['parameters'][field]=bad
        assert not model.evaluate(clone,ref)['valid']
    by_name={u.get('base_name',u['name']):u for u in doc['units']};weapons={w['id']:w for w in doc['weapons']}
    assert set(u['country'] for u in doc['units'])==set(model.COUNTRIES)
    for s in slots:
        if s.get('sam_tier'):
            assert model.effective_weapon(s,weapons)['fields']['physical']=={
                'top':12,'advanced':11,'standard':10,'medium':9}[s['sam_tier']]
    catalog=json.loads((ROOT/'data/catalog_2030.json').read_text(encoding='utf-8'))
    assert set(u['id'] for u in doc['units'] if not u['id'].startswith('CHI_AUX') and u['id']!='CHI_CHI155')=={u['id'] for u in catalog['units']}
    campaign={u['campaign']['code']:u for u in doc['units'] if u.get('campaign')}
    assert len(campaign)==448
    for side,planned,reserves in [('CHI',169,0),('US',157,45),('TW',77,0)]:
        units=[u for u in campaign.values() if u['country']==side]
        assert len(units)==planned+reserves and sum(u['planning_roster'] for u in units)==planned
    live=[l for u in campaign.values() if u['country']=='CHI' for l in u['loadouts'] if l.get('unit')]
    assert len(live)==len({l['unit'] for l in live})==264
    assert sum(k.startswith('AUX') for k in campaign)==14
    # Review the scenario draft and retail snapshot separately. A weapon alias can
    # override more than its name, so check the values after merging the slot.
    def arm(code, index=0, load=0):
        entry=campaign[code]['loadouts'][load]
        s=entry['slots'][index]
        return model.effective_weapon(s,weapons)['fields'],entry['magazines'][s['magazine']]
    for s in slots:
        f=model.effective_weapon(s,weapons)['fields']
        tags=s['live_tags']
        if 'DATALINK' in tags:
            mode=next(label for t,label in [('CRUISE','cruise_missile'),('MISSILE','missile'),('BOMB','guided_bomb'),
                    ('SHELL','shell'),('DIRECT','direct_fire')] if t in tags)
            assert f['datalink_enabled'] and f['datalink_mode']==mode
        if 'SARH' in tags:assert f['guidance']=='SARH'
        if 'GUN_AUTOCANNON' in tags:assert f['guidance'] in ('原版继承','RADAR')
        if 'TOP_ATTACK' in tags:assert 'top' in f['attack_profile']
        if s.get('display_name')=='625E AA':
            assert f['helo_max_m']==2800 and f['ew_role']=='defence' and f['effect_kind']=='blast'
    for u in campaign.values():
        if u['country'] not in ('US','TW'):continue
        assert u['status']!='roster_only' and all(u['fields'][k] is not None for k in ('hp','speed','year','optics','armor_front'))
        assert u['fields']['hp']>0 and any(v for k,v in u['fields'].items() if k.startswith('available_'))
        for l in u['loadouts']:
            assert l['status']!='pending' and l['name']!='待配置'
            assert set(l['magazines'])=={s['magazine'] for s in l['slots']}
            for s in l['slots']:
                f=model.effective_weapon(s,weapons)['fields']
                if f['damage_type'] in ('KE','HEAT') and f['ap_rung'] is not None:
                    assert f['arme_code']==f['ap_rung']+(4 if f['damage_type']=='KE' else 34)
    for a,b in [('US005','CHI010'),('US043','CHI047'),('US044','CHI092')]:
        for field in ('hp','armor_front'):
            assert campaign[a]['fields'][field]==campaign[b]['fields'][field]
    for code,front,ap in [('US001',24,26),('CHI002',22,24),('US071',25,27),('TW026',17,26),('TW028',12,19)]:
        assert campaign[code]['fields']['armor_front']==front and arm(code)[0]['ap_rung']==ap
    assert campaign['US071']['fields']['packs']==1 and campaign['US071']['fields']['available_trained']==2
    assert campaign['CHI070']['fields']['transport_capacity']==0 and len(campaign['US010']['loadouts'])==3
    assert all(arm(code,n)[0][t+'_max_m']==2800 for code,n in [('CHI070',3),('CHI077',0)] for t in ['ground','helo'])
    assert arm('CHI077')[0]['shots_per_salvo']==2 and arm('CHI077',1)[0]['physical']==8
    for key in ('physical','air_max_m'):
        assert arm('US043',1)[0][key]==arm('CHI047',1)[0][key]
        assert arm('US026')[0][key]==arm('CHI028')[0][key]
    assert arm('US043',1)[1]==6 and arm('US043',2)[1]==2
    assert arm('US088')[0]['damage_type']=='HMG' and arm('US089')[0]['caliber']=='40mm'
    assert arm('US029')[1]==arm('TW055')[1]==6
    assert [arm('TW046',0,i)[1] for i in (0,1)]==[6,1]
    assert arm('TW034')[1]==arm('TW034',1)[1]==210
    assert arm('TW064',1)[0]['guidance']=='ARH'
    assert [arm('US192')[0][t+'_max_m'] for t in ('ground','air','ship','helo')]==[0,7000,0,0]
    assert not any(u['branch']=='SPECIAL' for u in doc['units'])
    assert all(v['campaign']['code'] in campaign for v in catalog['units'] if 'campaign' in v)
    story=ROOT.parent/'compaign/story'
    if story.is_dir():
        import csv
        def table(name):
            with (story/name).open(encoding='utf-8-sig',newline='') as source:
                return list(csv.DictReader(source))
        formations={r['编号'] for r in table('formations.csv')}
        main=table('equipment.csv')
        assert len(main)==232 and len({r['编号'] for r in main})==232
        for r in main:
            u=campaign[r['编号']]
            assert u['planning_roster'] and u['id']==r['Brainstorm_ID']
            assert u['campaign']['formation']==r['编制编号'] and r['编制编号'] in formations
        missing=table('model_gaps_tactical.csv')
        assert len(missing)==48
        assert {key for row in missing for key in row['单位编号'].split('、')}=={r['编号'] for r in main if r['模型判断']=='需新主体'}
    for country in ('URSS','EUR','JKR','NK'):
        assert 170<=sum(u['planning_roster'] and u['country']==country for u in doc['units'])<=206
        assert any(u['country']==country and any(a['mechanism_id']=='ground_ew' for a in u['abilities']) for u in doc['units'])
    assert all(u['name'].endswith(' ⌖')==((u['fields']['optics'] or 0)>=170) for u in doc['units'])
    assert by_name['KJ-600']['branch']=='NAV' and by_name['J-15D（舰载电子战）']['branch']=='SUP'
    assert all(u['branch']==('VHC' if u['class']=='EW_GROUND' else 'SUP') for u in doc['units'] if u['class'] in ('EW_GROUND','EW_AIR','FIREFIGHTER'))
    assert all(u['active_smoke_count']==8 for u in doc['units'] if u['class'].startswith('INF') and u['status']!='roster_only' and u['id']!='CHI_CHI155')
    assert all(u['fields']['hp']==5 and all(u['fields']['armor_'+s]==1 for s in ('front','sides','rear','top')) for u in doc['units'] if u['class']=='FPV' and u['country']=='NK')
    for country in model.COUNTRIES:
        if country=='TW':continue
        assert any(u['country']==country and u['class']=='FIREFIGHTER' for u in doc['units'])
        assert any(u['country']==country and '打击FPV' in u['tags'] for u in doc['units'])
        assert any(u['country']==country and '双向数据链' in u['tags'] for u in doc['units'])
    for w in doc['weapons']:
        if w['fields']['datalink_enabled']:
            assert w['fields']['datalink_share_allies'] and w['fields']['datalink_keep_last_position']
    for u in doc['units']:
        for l in u['loadouts']:
            fs=[model.effective_weapon(s,weapons)['fields'] for s in l['slots']]
            if u['class']=='MORTAR':assert all(f['effect_kind']!='smoke' for f in fs)
            for f in fs:
                assert all(f[k] is not None and f[k]>=0 for k in ('blast_radius_m','suppression_radius_m','pinned_radius_m','effect_radius_m','smoke_radius_m','fire_radius_m'))
                if f['effect_kind']=='thermobaric':assert f['fire_probability_pct']==0 and f['effect_duration_s']==0
    assert any('榴霰' in u['tags'] for u in doc['units']) and any('集束' in u['tags'] for u in doc['units'])
    for name,source in [('M1A2',19391),('AH-64D',20316)]:
        for k in ['hp','armor_front','armor_sides','armor_rear','armor_top','speed','fuel','endurance_s','air_optics','stealth']:
            assert by_name[name]['fields'][k]==ref['units'][str(source)]['fields'][k],(name,k)
    for w in doc['weapons']:
        if w['status']=='retail_exact':
            for k,v in ref['weapons'][str(w['retail_ammo_id'])]['fields'].items():assert w['fields'][k]==v,(w['name'],k)
    ah=by_name['AH-64D'];hellfire=[s for s in ah['loadouts'][0]['slots'] if weapons[s['weapon_id']]['retail_ammo_id']==89986][0]
    assert ah['loadouts'][0]['magazines'][hellfire['magazine']]==8
    assert by_name['Patriot PAC-2']['loadouts'][0]['magazines']['m0']==4
    m1=by_name['M1A2']['loadouts'][0]
    assert m1['slots'][0]['magazine']==m1['slots'][1]['magazine']=='gun' and m1['magazines']['gun']==30
    for u in doc['units']:
        if u['domain']=='air' and u['class']!='AWACS' and not any(k in u['name'] for k in ['J-36','J-XDS','F-47']):assert (u['fields']['air_optics'] or 0)<=450
    assert any(a['mechanism_id']=='air_ew' for a in by_name['J-16D']['abilities'])
    assert all(m['parameters']==m['reference_parameters'] for m in doc['mechanisms'])
    # 挂载局部覆盖不修改共享武器，也不影响另一个挂载。
    a=copy.deepcopy(m1['slots'][0]);a['overrides']={'physical':0.25}
    assert model.effective_weapon(a,weapons)['fields']['physical']==0.25
    assert weapons[a['weapon_id']]['fields']['physical']==1
    changed=copy.deepcopy(doc)
    for u in changed['units']:
        for load in u['loadouts']:
            for s in load['slots']:
                if '固定翼顶级直攻' in weapons[s['weapon_id']]['name']:s['overrides']['physical']=0.1
    assert not next(c for c in model.evaluate(changed,ref)['checks'] if c['name'].startswith('顶级固定翼'))['passed']
    changed=copy.deepcopy(doc);changed['mechanisms'][0]['parameters']['capacity']=float('nan')
    assert not model.evaluate(changed,ref)['valid']
    # 直接回读SQLite关键格，防止参考快照误用社区公式覆盖原生高AP特例。
    db=ROOT.parent/'development/baseline/131544/RedDragon_131544.sqlite'
    with sqlite3.connect(f'file:{db.as_posix()}?mode=ro',uri=True) as con:
        for code,armor in [(64,25),(64,24),(64,4),(3,2),(1,1),(1,2)]:
            actual=con.execute('select value from damage_matrix where container=112746 and row_code=? and column_index=?',(code,armor+4)).fetchone()[0]
            assert actual==ref['damage_matrix'][f'{code}:{armor}']
    local=ROOT/'.local/tests';local.mkdir(parents=True,exist_ok=True)
    external=[ROOT.parent/'development/mod/editor_changes.json',ROOT.parent/'development/mod/airborne_ew.json',db,
              Path('D:/SteamLibrary/steamapps/common/Wargame Red Dragon/mods/load_order.txt'),
              Path('D:/SteamLibrary/steamapps/common/Wargame Red Dragon/mods/ztz85iia_model_probe/smoke_capture.wrgp.dll')]
    before={str(p):digest(p) for p in external if p.exists()}
    production_before=digest(model.DATA)
    with tempfile.TemporaryDirectory(dir=local) as temporary:
        workspace=Path(temporary);target=workspace/'data/brainstorm_0553.json';target.parent.mkdir()
        assert ROOT in workspace.resolve().parents
        target.write_text(json.dumps(doc,ensure_ascii=False),encoding='utf-8')
        original_root,original_data=server.ROOT,server.DATA
        server.ROOT,server.DATA=workspace,target
        http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
        url=f'http://127.0.0.1:{http.server_port}'
        def request(path,payload=None,token=server.TOKEN,origin=None):
            data=None if payload is None else json.dumps(payload,ensure_ascii=False).encode()
            r=urllib.request.Request(url+path,data=data,headers={'Content-Type':'application/json','Origin':origin or url,'X-Brainstorm-Token':token})
            try:
                with urllib.request.urlopen(r) as response:return response.status,json.load(response)
            except urllib.error.HTTPError as error:return error.code,json.load(error)
        try:
            status,boot=request('/api/bootstrap');assert status==200 and boot['report']['valid']
            candidate=copy.deepcopy(doc);candidate['units'][0]['fields']['fuel']+=1
            status,saved=request('/api/save',{'document':candidate,'revision':boot['revision']});assert status==200
            assert json.loads(target.read_text(encoding='utf-8'))['units'][0]['fields']['fuel']==candidate['units'][0]['fields']['fuel']
            assert request('/api/save',{'document':doc,'revision':boot['revision']})[0]==409
            assert request('/api/save',{'document':doc,'revision':saved['revision']},token='bad')[0]==403
            assert request('/api/save',{'document':doc,'revision':saved['revision']},origin='http://example.com')[0]==403
            assert request('/api/save',{'document':doc,'revision':saved['revision'],'path':'../escape'})[0]==400
            assert request('/api/build',{'document':doc})[0]==404
            assert request('/api/deploy',{'document':doc})[0]==404
            assert request('/../development/mod/editor_changes.json')[0]==404
            changed=copy.deepcopy(doc);changed['units'][0]['fields']['hp']=-1
            assert request('/api/save',{'document':changed,'revision':saved['revision']})[0]==400
            assert not (workspace.parent/'escape').exists()
        finally:http.shutdown();http.server_close();thread.join();server.ROOT,server.DATA=original_root,original_data
    assert digest(model.DATA)==production_before
    assert before=={str(p):digest(p) for p in external if p.exists()}
    (ROOT/'VALIDATION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(f'PASS: {len(doc["units"])}个平台、七方覆盖、用途分栏、侦察图标、数据链模式、原版锚点、{len(report["checks"])}项约束、共享库存与HTTP保存隔离；外部参考及游戏文件哈希未变。')

if __name__=='__main__':main()
