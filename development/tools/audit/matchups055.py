"""Rebuild deterministic game-only 0.55 matchups from the verified local snapshot."""
from pathlib import Path
from math import ceil, comb
from collections import Counter
from itertools import combinations
import csv
import json

ROOT=Path(__file__).resolve().parents[3]
BASE=ROOT/'modern data'
OUT=BASE/'.local/matchups0553'


def chance(n,needed,p):
    if needed is None or needed>n:
        return 0.
    return sum(comb(n,k)*p**k*(1-p)**(n-k) for k in range(needed,n+1))


def shots(f,capacity,seconds):
    size=f['shots_per_salvo']
    period=(size-1)*f['shot_interval_s']+f['salvo_interval_s']
    return [round(f['aim_s']+j//size*period+j%size*f['shot_interval_s'],5)
            for j in range(capacity)
            if f['aim_s']+j//size*period+j%size*f['shot_interval_s']<=seconds+1e-6]


def write(filename,rows):
    with (OUT/filename).open('w',encoding='utf-8-sig',newline='') as stream:
        table=csv.DictWriter(stream,fieldnames=rows[0])
        table.writeheader()
        table.writerows(rows)
    print(filename,len(rows))


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    doc=json.loads((BASE/'.local/sync0553/brainstorm_0553.json').read_bytes())
    report=json.loads((ROOT/'development/build/weapon-targets/report.json').read_bytes())
    assert doc['sync']['ndf']==report['ndf_sha256'] and doc['sync']['version']=='0.55.3-air'
    mat=json.loads((BASE/'references/retail.json').read_bytes())['damage_matrix']
    weapons={w['id']:w for w in doc['weapons']}
    units={u['campaign']['code']:u for u in doc['units'] if u['status']=='live_partial'}
    assert len(units)==399
    def fields(s):
        return weapons[s['weapon_id']]['fields']|s['overrides']
    def card(code):
        return units[code]['loadouts'][0]
    def hit(f,target,top=False):
        armor=target['armor_top' if top else 'armor_front']
        damage=round(mat[f"{f['arme_code']}:{armor}"]*(f['top_physical'] if top else f['physical']),6)
        return damage,ceil(target['hp']/damage-1e-8) if damage else None
    tanks='US071 CHI001 US001 US002 CHI069 CHI002 CHI003 CHI004 CHI005 CHI006 CHI007 TW026 TW028 CHI009'.split()
    aircraft='TW064 US044 US043 CHI047 CHI052 CHI093 CHI055 US057 US056 US055'.split()
    air_targets={label:units[code]['fields'] for label,code in [
        ('轻型','TW064'),('中型','US044'),('重型','US043'),('六代','CHI093'),('重轰','US057')]}
    assert [(u['hp'],u['armor_front']) for u in air_targets.values()]==[(10,0),(12,1),(13,1),(15,2),(15,2)]
    air_hits=[]
    rows=[]
    ground=tanks+['US005','CHI010','CHI070','US010']
    air_damage={aid:he for aid,_,he in report['air055']['missiles']}
    for code,u in units.items():
        for l in u['loadouts']:
            for slot in l['slots']:
                f=fields(slot)
                mode=f['damage_type']
                if f.get('air_max_m',0)>0 and f.get('physical',0)>0:
                    air_row=dict(编号=code,平台=l['name'],武器=slot['display_name'],
                                 弹药ID=slot['live_ammo'],矩阵行=f['arme_code'],HE=f['physical'])
                    for label,target in air_targets.items():
                        damage,need=hit(f,target)
                        air_row[label+'命中数']=need
                        air_row[label+'首发后余血']=max(0,round(target['hp']-damage,4))
                    assert air_row['六代命中数']==air_row['重轰命中数']
                    air_hits.append(air_row)
                if mode=='HEAT' and (f['ap_rung'] or 0)>=20 and f['ground_max_m'] and 'MISSILE' in slot['live_tags']:
                    group='反坦克导弹' if f['ew_role']!='sead' else '反辐射'
                    targets=ground if group=='反坦克导弹' else ['CHI028','US026','US192']
                elif code in tanks and mode=='KE':
                    group,targets='主炮',ground
                elif slot.get('sam_tier') or slot['live_ammo'] in air_damage:
                    group,targets=('重防' if slot.get('sam_tier') else
                                   '雷达空空' if f['ew_role']=='aam' else '红外空空'),aircraft
                else:
                    continue
                capacity=l['magazines'][slot['magazine']]
                if not f['accuracy'] or not capacity:continue
                for victim in targets:
                    target=units[victim]['fields']
                    for top in ([False,True] if 'TOP_ATTACK' in slot['live_tags'] and f.get('top_physical') else [False]):
                        dmg,n=hit(f,target,top)
                        p=f['accuracy']/100
                        pct=lambda count:round(100*chance(count,n,p),4)
                        rows.append(dict(类别=group,编号=code,发射平台=l['name'],价格=l['price'],武器=slot['display_name'],
                            弹药ID=slot['live_ammo'],结算='顶甲' if top else '正甲',矩阵行=f['arme_code'],
                            等级=f.get('ap_rung'),倍率=f['top_physical'] if top else f['physical'],
                            射程米=f['air_max_m' if targets is aircraft else 'ground_max_m'],命中率=f['accuracy'],
                            目标=card(victim)['name'],目标编号=victim,血量=target['hp'],
                            甲值=target['armor_top' if top else 'armor_front'],标称ECM=target['ecm'],
                            APS='APS' in card(victim)['features'],单发伤害=dmg,所需命中=n or '无伤',
                            库存=capacity,一轮发数=f['shots_per_salvo'],两发击毁百分比=pct(min(2,capacity)),
                            四发击毁百分比=pct(min(4,capacity)),首轮击毁百分比=pct(min(capacity,f['shots_per_salvo'])),
                            三十秒击毁百分比=pct(len(shots(f,capacity,30))),全库存击毁百分比=pct(capacity)))
    assert len({x['弹药ID'] for x in rows if x['类别']=='重防'})==len(report['air055']['defence'])
    platforms={l['unit']:(l,u['fields']) for u in units.values() for l in u['loadouts']}
    bombers=[platforms[i] for i,name,*_ in report['air055']['airframes']
             if name.split()[0] in ('H-6K','H-6J','H-6N','B-1B','B-52H','B-2A')]
    assert len(bombers)==16
    table=[]
    for uid,name,hp,_,_,_ in report['air055']['airframes']:
        if hp not in (13,15) or ' CAP' not in name:
            continue
        load,_=platforms[uid]
        radar=[s for s in load['slots'] if fields(s)['ew_role']=='aam']
        assert len(radar)==1,name
        s=radar[0]
        f=fields(s)
        capacity=load['magazines'][s['magazine']]
        assert f['physical']==air_damage[s['live_ammo']]
        for target,defender in bombers:
            damage,need=hit(f,defender)
            assert need<=capacity,(name,target['name'])
            table.append(dict(平台=name,雷达弹=s['display_name'],备弹=capacity,目标=target['name'],
                              单发伤害=damage,所需命中=need,容许脱靶=capacity-need,
                              全中伤害=round(capacity*damage,3),标称命中率=f['accuracy'],
                              标称全库存击毁百分比=round(100*chance(capacity,need,f['accuracy']/100),4)))
    assert len(table)==15*16 and min(x['全中伤害'] for x in table)==16
    for weapon in ('AIM-120D AMRAAM','PL-15'):
        for target in ('US043','CHI047','CHI052','US044'):
            assert {x['所需命中'] for x in rows if x['武器']==weapon and x['目标编号']==target}=={2}
    assert len(air_hits)==379
    for row in air_hits:
        if row['HE']==12:
            assert row['中型命中数']==1 and row['重型命中数']==2 and row['重型首发后余血']==1
        if row['HE']==11:
            assert row['中型命中数']==row['重型命中数']==2 and row['轻型命中数']==1
    write('air_hits.csv',air_hits)
    write('heavy_cap.csv',table)
    write('damage.csv',rows)
    print(Counter(x['类别'] for x in rows))
    # P(first kill at t) = delta of cumulative binomial tail over [previous t,t].
    # Independent simultaneous fire, so ties at an identical firing time are separate.
    def cdf(a,b,bonus):
        l=card(a)
        s=l['slots'][0]
        f=fields(s)
        assert f['damage_type']=='KE'
        _,n=hit(dict(f,arme_code=f['arme_code']+bonus),units[b]['fields'])
        times=shots(f,l['magazines'][s['magazine']],60)
        return {t:chance(i+1,n,f['accuracy']/100) for i,t in enumerate(times)}
    table=[]
    for a,b in combinations(tanks,2):
        for bonus in (0,1,2):
            A,B=cdf(a,b,bonus),cdf(b,a,bonus)
            x=y=win=lose=tie=0.
            for t in sorted(A.keys()|B.keys()):
                xx,yy=A.get(t,x),B.get(t,y)
                win+=(xx-x)*(1-yy)
                lose+=(yy-y)*(1-xx)
                tie+=(xx-x)*(yy-y)
                x,y=xx,yy
            neither=(1-x)*(1-y)
            assert abs(win+lose+tie+neither-1)<1e-8
            table.append(dict(双方穿深加成=bonus,甲方=card(a)['name'],乙方=card(b)['name'],甲先击毁=round(100*win,3),
                              乙先击毁=round(100*lose,3),同刻击毁=round(100*tie,3),双方存活=round(100*neither,3)))
    write('duels60.csv',table)
    # A short sequence with a fixed number of missiles removed is a
    # sensitivity check only. It is not the in-game APS firing policy.
    sensitivity=[]
    for code,index,slot,defender,top in [
        ('CHI077',0,0,'US071',True),('CHI070',0,3,'US071',True),
        ('US010',2,2,'CHI001',False),('US005',0,2,'CHI002',False),
        ('US043',0,1,'CHI047',False),('CHI052',0,2,'US043',False),
        ('CHI093',0,1,'US043',False),('CHI028',0,0,'US043',False),
        ('CHI029',0,0,'US044',False),('CHI131',0,1,'US033',False)]:
        l=units[code]['loadouts'][index]
        s=l['slots'][slot]
        f=fields(s)
        dmg,n=hit(f,units[defender]['fields'],top)
        count=l['magazines'][s['magazine']]
        for loss in (0,1,2):
            for reduction in (0,15,30):
                p=max(0,f['accuracy']-reduction)/100
                sensitivity.append(dict(发射平台=l['name'],武器=s['display_name'],目标=card(defender)['name'],
                    单发伤害=dmg,所需命中=n,库存=count,假定失效数=loss,假定命中率百分比=round(p*100),
                    四发内击毁百分比=round(100*chance(max(0,min(count,4)-loss),n,p),4),
                    全库存击毁百分比=round(100*chance(max(0,count-loss),n,p),4)))
    write('sensitivity.csv',sensitivity)
    m=next(x for x in doc['mechanisms'] if x['id']=='spectrum')['parameters']
    sam=max(v[3] for v in report['air055']['defence'] if 'THAAD' not in v[1])
    arm=max(v[3] for v in report['air055']['sead'])
    assert (sam,arm)==(6300,6650)
    ew=[]
    for a in (0,20):
        for count in range(5):
            jam=sum(20/d for d in [1,3,6,10][:count])
            gain=(100+a)/(100+jam)
            reach=arm*(1+(gain-1)*m['sead_share'])
            ew.append(dict(己方预警强度=a,敌方电战机数=count,干扰合计=round(jam,3),
                            视野系数=round(gain**m['vision_exponent'],4),空空射程系数=round(gain,4),
                            反辐射米=round(reach,2),相对中性防空余量米=round(reach-sam,2),
                            己方顶级防空米=round(sam*(1+(gain-1)*m['defence_share']),2)))
    write('ew.csv',ew)
    (OUT/'source.txt').write_text(doc['sync']['ndf']+'\n',encoding='ascii')
    assert abs(chance(4,3,.8)-.8192)<1e-9
    assert abs(chance(4,2,.75)-.94921875)<1e-9


if __name__=='__main__':
    run()
