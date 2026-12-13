"""Check local portrait inputs or aggregate actual post-deployment snapshots."""
import argparse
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


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fetch',action='store_true',help='Retrieve missing registered photos only')
    p.add_argument('--evidence',type=Path,help='Archived report.json and chi-live-*.json directory')
    p.add_argument('--batch',type=int,default=1)
    args = p.parse_args()
    if args.batch<1:
        p.error('Batch starts at one')
    photos(args.fetch)
    if args.evidence:
        r = json.loads((args.evidence/'report.json').read_bytes())
        rows = r['china']['cards'][(args.batch-1)*20:args.batch*20]
        results = check(rows, ((f.name,s) for f in sorted(args.evidence.glob('chi-live-*.json'))
                               for s in json.loads(f.read_bytes())['samples']))
        for row in results:
            print(*row)
        print('Live entities:',len(results),'NDF',r['ndf_sha256'])


if __name__=='__main__':
    main()
