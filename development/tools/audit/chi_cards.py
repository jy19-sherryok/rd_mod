"""Check local portrait inputs or aggregate actual post-deployment snapshots."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT/'development/build'


def photos(fetch):
    directory = BUILD/'chi-source'
    spec = json.loads((ROOT/'development/mod/china_cards.json').read_bytes())
    for key, meta in spec['photos'].items():
        if not re.fullmatch('[a-zA-Z0-9_-]+',key):
            raise ValueError(key)
        dest = directory/(key+'.jpg')
        if not dest.exists() and fetch:
            if not meta['src'].startswith('https://'):
                raise ValueError(meta['src'])
            with urllib.request.urlopen(meta['src'],timeout=20) as response:
                data = response.read(16*1024**2)
            if hashlib.sha256(data).hexdigest()!=meta['sha256']:
                raise ValueError('Source changed: '+meta['page'])
            directory.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(data)
        if hashlib.sha256(dest.read_bytes()).hexdigest()!=meta['sha256']:
            raise ValueError('Unexpected local portrait: '+key)
    print('Verified portrait inputs:',len(spec['photos']))


def check(cards, samples):
    index = {c['unit']:c for c in cards}
    if not cards or len(index)!=len(cards) or len({c['id'] for c in cards})!=len(cards):
        raise ValueError('Expected distinct unit and loadout IDs')
    found = {}
    for src,sample in samples:
        if not sample.get('tick') or sample['tick']<1:
            continue
        for ent in sample['entities']:
            c = index.get(ent.get('object'))
            if not c or ent.get('name')!='Unit_RD_'+c['source']:
                continue
            pos = ent.get('position') or []
            hp = ent.get('hp') or 0
            if not (math.isfinite(hp) and hp>0 and len(pos)==3 and all(map(math.isfinite,pos)) and any(pos)):
                continue
            found.setdefault(c['id'],(src,sample['tick'],c['serializer_id'],c['name'],hp))
    missing = [c['id'] for c in cards if c['id'] not in found]
    if missing:
        raise ValueError('No live entity for '+', '.join(missing))
    return list(found.values())


def samples(directory, report):
    for path in sorted(directory.glob('chi-live-*.json')):
        recording = json.loads(path.read_bytes())
        if recording.get('ndf_sha256')!=report['ndf_sha256']:
            raise ValueError('Wrong NDF for '+path.name)
        for s in recording['samples']:
            yield path.name,s


def evidence(directory, batch):
    r = json.loads((directory/'report.json').read_bytes())
    rows = r['china']['cards'][(batch-1)*20:batch*20]
    return r, rows, check(rows, samples(directory, r))


def model_evidence(directory):
    """Test one purchased representative per distinct model, never all its variants implicitly."""
    report = json.loads((directory/'report.json').read_bytes())
    by_number = {c['serializer_id']:c for c in report['china']['cards']}
    numbers = json.loads((directory/'representatives.json').read_bytes())
    rows = [by_number[n] for n in numbers]
    models = independent_models(rows)
    if len(models)!=20 or len(rows)!=20:
        raise ValueError('Expected exactly 20 distinct model representatives')
    return check(rows, samples(directory,report))


def appearance_status(spec, card=None):
    if card and card.get('appearance'):
        return f"外部模型 CN{card['model_source']:03d} {card['appearance']} / {card['scheme']}"
    if 'donor' not in spec:
        return ''
    if spec.get('rotary'):
        return '自建直升机 '+spec['rotary']
    if spec.get('vehicle'):
        return '自建车辆 '+spec['vehicle']
    if spec.get('truck'):
        return '自建车辆 '+spec['truck']
    if spec.get('mesh')=='J20R':
        return '自建机体 J20R 与独立 GEAR20'
    if spec.get('mesh') and spec['mesh'] not in ('J10','J15','SU35','J35'):
        return '自建机体 '+spec['mesh']+' 与独立 LG'+spec['mesh']
    if spec.get('mesh')=='J10':
        return '外部机体 J10 与自建 GEAR10'
    if 'visual' in spec:
        return '游戏机体代用 '+str(spec['visual'])
    if spec['name'].startswith(('J-36 ','J-XDS ')):
        return '概念机代用 '+str(spec.get('mesh','J20'))
    if spec.get('air')=='MISSION' and spec['donor']==127538:
        return '项目空警-2000 代用'
    if spec.get('mesh'):
        return '外部机体 '+spec['mesh']+'（同族共用）'
    if spec.get('frame'):
        return '游戏外观代用 '+str(spec['frame'])
    if 'chassis' in spec:
        return '游戏底盘代用 '+str(spec['chassis'])
    if spec['role'].startswith('INF') or spec['donor']==18883:
        return '沿用游戏步兵'
    if spec['donor'] in (126387,126643,126813,134901):
        return '沿用项目模型 '+str(spec['donor'])
    if spec['donor']==20837:
        return '沿用游戏建筑'
    return '沿用供体外观 '+str(spec['donor'])


def index_checks(rows, checks):
    """Capture order can differ from recipe order, especially across decks."""
    by_number = {n:(file,tick,hp) for file,tick,n,_,hp in checks}
    if len(by_number)!=len(rows) or set(by_number)!={c['serializer_id'] for c in rows}:
        raise ValueError('Ambiguous or missing deck number in live evidence')
    return {c['id']:by_number[c['serializer_id']] for c in rows}


def slot_summary(manager, read, lang):
    """Group by actual stock pool, not by turret or the shared UI index."""
    visible, hidden = {}, {}
    for t in manager.get('TurretDescriptorList', []):
        for m in read(t['ref'])['MountedWeaponDescriptorList']:
            mount = read(m['ref'])
            idx = mount.get('SalvoStockIndex', 0)
            if not 0 <= idx < len(manager['Salves']):
                raise ValueError('Invalid salvo stock index '+str(idx))
            ammo = read(mount['Ammunition']['ref'])
            name = lang[bytes.fromhex(ammo['Name'])].decode('utf-16le')
            stock = manager['Salves'][idx] * ammo.get('AffichageMunitionParSalve', 1)
            group = hidden if mount.get('SalvoStockIndex_ForInterface', 0) < 0 else visible
            group.setdefault(idx, {})[f'{name} ×{stock}'] = None
    return tuple(' / '.join(f"#{idx} "+' | '.join(group[idx]) for idx in sorted(group))
                 for group in (visible, hidden))


def readback(stage, report):
    sys.path.insert(0, str(ROOT/'development/tools/runtime'))
    try:
        from weapon_targets.build_data import APSEditor, Edat, MEMBER, body, digest
        from formats import dictionary
    finally:
        sys.path.pop(0)
    ndf, loc = stage/'NDF_Win.dat', stage/'ZZ_Win.dat'
    if digest(ndf)!=report['ndf_sha256'] or digest(loc)!=report['loc_sha256']:
        raise ValueError('Mismatched current archives and report')
    db = APSEditor(Edat(ndf).get(MEMBER)).db
    lang = dictionary(Edat(loc).get(r'pc\localisation\us\localisation\unites.dic'))
    result = {}
    for c in report['china']['cards']:
        unit = db.read(c['unit'])
        if unit['ClassNameForDebug']!='Unit_RD_'+c['source']:
            raise ValueError('Unexpected unit for '+c['name'])
        mods = dict(unit['Modules'])
        wm = db.read(body(db, mods['WeaponManager'])) if 'WeaponManager' in mods else {}
        if wm.get('Salves', [])!=c['stocks']:
            raise ValueError('Unexpected stock for '+c['name'])
        result[c['id']] = slot_summary(wm, db.read, lang)
    return result


def draft_rows(draft):
    names = {w['id']:w['name'] for w in draft['weapons']}
    rows = {}
    for unit in draft['units']:
        if unit['country']!='CHI':
            continue
        for load in unit['loadouts']:
            slots = ' / '.join(f"{names[s['weapon_id']]} ×{load['magazines'][s['magazine']]}"
                               for s in load['slots'])
            key = unit['id'], load['id']
            if key in rows:
                raise ValueError('Ambiguous draft loadout '+load['id'])
            rows[key] = unit['branch'], unit['class'], slots
    return rows


def independent_models(cards):
    """Group new body meshes since 0.28.14. Old bodies with new accessories do not count."""
    prior = {'J10','J15','J35','SU35'}
    groups = {}
    for card in cards:
        key = card.get('vehicle') or card.get('truck') or card.get('mesh') or card.get('rotary')
        if not key or key in prior or card.get('armory_only'):
            continue
        groups.setdefault(key, []).append(card['name'])
    return groups


def model_history(root, report):
    """Retain the actual hash for prior purchases with unchanged registration."""
    seen = {}
    current = {c['id']:c for c in report['china']['cards']}
    for batch in sorted(root.glob('chi-vehicle-evidence*'), key=lambda p:p.stat().st_mtime):
        if not (batch/'verification.txt').is_file():
            continue
        archived = json.loads((batch/'report.json').read_bytes())
        sha = archived['ndf_sha256']
        if sha == report['ndf_sha256'] and archived['china']['cards'] != report['china']['cards']:
            raise ValueError('Inconsistent card registration for '+batch.name)
        checks = model_evidence(batch)
        selected = {n for _,_,n,_,_ in checks}
        rows = [c for c in archived['china']['cards'] if c['serializer_id'] in selected]
        prior = {c['id']:c for c in rows}
        for card,(src,tick,hp) in index_checks(rows, checks).items():
            if card not in current or any(current[card].get(k)!=prior[card].get(k)
                    for k in ('unit','company','serializer_id','source','vehicle','truck','mesh','rotary',
                              'appearance','model_source','scheme')):
                continue
            if card not in seen or seen[card][0]!=report['ndf_sha256']:
                seen[card] = (sha,(batch.name+'/'+src,tick,hp))
    return seen


def current_model_checks(root, report):
    return {card:sample for card,(sha,sample) in model_history(root,report).items()
            if sha==report['ndf_sha256']}


def progress(stage, output):
    report = json.loads((stage/'report.json').read_bytes())
    raw = (stage/'chi-plan.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=report['china']['plan']:
        raise ValueError('Mismatched plan and report')
    specs = json.loads(raw)
    photos = json.loads((ROOT/'development/mod/china_cards.json').read_bytes())['photos']
    cards = {c['id']:(i,c) for i,c in enumerate(report['china']['cards'],1)}
    current_slots = readback(stage, report)
    original = draft_rows(json.loads((ROOT/'modern data/data/brainstorm.json').read_bytes()))
    verified = {}
    captures = {}
    for batch in range(1,(len(cards)+19)//20+1):
        folder = BUILD/('chi-evidence'+(str(batch) if batch>1 else ''))
        if not folder.is_dir():
            continue
        old, rows, checks = evidence(folder,batch)
        if len(checks)!=min(20,len(old['china']['cards'])-(batch-1)*20):
            raise ValueError('Incomplete batch '+str(batch))
        captures.update(index_checks(rows, checks))
        for c in rows:
            _,current = cards[c['id']]
            if any(c[k]!=current[k] for k in ('unit','company','serializer_id','source')):
                raise ValueError('Registration changed for '+c['id'])
            verified[c['id']] = old['ndf_sha256']
    for card, (sha, capture) in model_history(BUILD, report).items():
        if verified.get(card)==report['ndf_sha256'] and sha!=report['ndf_sha256']:
            continue
        captures[card] = capture
        verified[card] = sha
    with output.open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['旧兵牌批次','序号','状态','平台','挂载','兵牌','分类','角色','标签','价格','卡组编号',
                         '供体编号','照片','挂载ID','生成实测版本 SHA-256','当前外观来源','照片来源页',
                         '单位编号','编队编号','实机快照','采样 tick','采样时生命值','计划槽位（非实测）',
                         '当前归档槽位与显示库存（离线）','当前归档隐藏槽位（离线）',
                         '当前草案分类','当前草案角色','当前草案槽位','当前编组权限'])
        for k,s in sorted(specs.items(),key=lambda item:cards.get(item[0],(9999,))[0]):
            index, c = cards.get(k,('',{}))
            status = '已构建' if c else '待制作'
            if k in verified:
                status = '当版生成通过' if verified[k]==report['ndf_sha256'] else '旧版生成通过'
            writer.writerow([(index+19)//20 if index else '',index,status,s['title'],s['variant'],c.get('name'),
                             s['branch'],s['role'],' '.join(s['tags']),c.get('price'),c.get('serializer_id'),
                             c.get('donor'),c.get('photo'),k,verified.get(k),appearance_status(s,c),
                             photos[c['photo']]['page'] if c else '',c.get('unit'),c.get('company'),
                             *captures.get(k,('','','')),
                             ' / '.join(f"{v.get('label') or v['name']} ×{v['stock']}" for v in s['slots']),
                             *current_slots.get(k, ('','')),
                             *original.get((s['platform'],k), ('未找到','','')),
                             ('仅展示，组卡编号停用' if c.get('armory_only') else '正常登记') if c else ''])
    print('Planned',len(specs),'built',len(cards),'spawned across versions',len(verified))
    models = independent_models(report['china']['cards'])
    with output.with_name(output.stem+'-models.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['独立模型','使用兵牌数','共用此模型的兵牌','当前版本归档 SHA-256'])
        for key, names in sorted(models.items()):
            writer.writerow([key,len(names),' / '.join(names),report['ndf_sha256']])
    print('Independent bodies since 0.28.14:',len(models),'milestones reached:',len(models)//20,
          'until next milestone:',20-len(models)%20)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fetch',action='store_true',help='Retrieve missing registered photos only')
    p.add_argument('--evidence',type=Path,help='Archived report.json and chi-live-*.json directory')
    p.add_argument('--model-evidence',type=Path,help='Model batch with representatives.json and snapshots')
    p.add_argument('--batch',type=int,default=1)
    p.add_argument('--progress',type=Path,help='Export card status including the tested NDF per loadout')
    args = p.parse_args()
    if args.batch<1:
        p.error('Batch starts at one')
    photos(args.fetch)
    if args.progress:
        progress(BUILD/'weapon-targets',args.progress)
    if args.model_evidence:
        for row in model_evidence(args.model_evidence):
            print(*row)
    if args.evidence:
        r, _, results = evidence(args.evidence,args.batch)
        for row in results:
            print(*row)
        print('Live entities:',len(results),'NDF',r['ndf_sha256'])


if __name__=='__main__':
    main()
