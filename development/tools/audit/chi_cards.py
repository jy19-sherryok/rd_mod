"""Check local portrait inputs or aggregate actual post-deployment snapshots."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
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


def evidence(directory, batch):
    r = json.loads((directory/'report.json').read_bytes())
    rows = r['china']['cards'][(batch-1)*20:batch*20]
    def samples():
        for path in sorted(directory.glob('chi-live-*.json')):
            recording = json.loads(path.read_bytes())
            if recording.get('ndf_sha256')!=r['ndf_sha256']:
                raise ValueError('Wrong NDF for '+path.name)
            for s in recording['samples']:
                yield path.name,s
    return r, rows, check(rows, samples())


def appearance_status(spec):
    if 'donor' not in spec:
        return ''
    if 'visual' in spec:
        return '游戏机体代用 '+str(spec['visual'])
    if spec['role'] in ('FIGHTER','STRIKE') and spec['name'].startswith(('J-36 ','J-XDS ')):
        return '概念机代用 '+str(spec.get('mesh','J20'))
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


def progress(stage, output):
    report = json.loads((stage/'report.json').read_bytes())
    raw = (stage/'chi-plan.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=report['china']['plan']:
        raise ValueError('Mismatched plan and report')
    specs = json.loads(raw)
    photos = json.loads((ROOT/'development/mod/china_cards.json').read_bytes())['photos']
    cards = {c['id']:(i,c) for i,c in enumerate(report['china']['cards'],1)}
    verified = {}
    for batch in range(1,(len(cards)+19)//20+1):
        folder = BUILD/('chi-evidence'+(str(batch) if batch>1 else ''))
        if not folder.is_dir():
            continue
        old, rows, checks = evidence(folder,batch)
        if len(checks)!=min(20,len(specs)-(batch-1)*20):
            raise ValueError('Incomplete batch '+str(batch))
        for c in rows:
            _,current = cards[c['id']]
            if any(c[k]!=current[k] for k in ('unit','company','serializer_id','source')):
                raise ValueError('Registration changed for '+c['id'])
            verified[c['id']] = old['ndf_sha256']
    with output.open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['批次','序号','状态','平台','挂载','兵牌','分类','角色','标签','价格','卡组编号',
                         '供体编号','照片','挂载ID','生成实测版本 SHA-256','当前外观来源','照片来源页'])
        for k,s in sorted(specs.items(),key=lambda item:cards.get(item[0],(9999,))[0]):
            index, c = cards.get(k,('',{}))
            status = '已构建' if c else '待制作'
            if k in verified:
                status = '当版生成通过' if verified[k]==report['ndf_sha256'] else '旧版生成通过'
            writer.writerow([(index+19)//20 if index else '',index,status,s['title'],s['variant'],c.get('name'),
                             s['branch'],s['role'],' '.join(s['tags']),c.get('price'),c.get('serializer_id'),
                             c.get('donor'),c.get('photo'),k,verified.get(k),appearance_status(s),
                             photos[c['photo']]['page'] if c else ''])
    print('Planned',len(specs),'built',len(cards),'spawned across versions',len(verified))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fetch',action='store_true',help='Retrieve missing registered photos only')
    p.add_argument('--evidence',type=Path,help='Archived report.json and chi-live-*.json directory')
    p.add_argument('--batch',type=int,default=1)
    p.add_argument('--progress',type=Path,help='Export card status including the tested NDF per loadout')
    args = p.parse_args()
    if args.batch<1:
        p.error('Batch starts at one')
    photos(args.fetch)
    if args.progress:
        progress(BUILD/'weapon-targets',args.progress)
    if args.evidence:
        r, _, results = evidence(args.evidence,args.batch)
        for row in results:
            print(*row)
        print('Live entities:',len(results),'NDF',r['ndf_sha256'])


if __name__=='__main__':
    main()
