"""Read a sealed build report or installed weapon_targets.json without touching the game."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DEFAULT = ROOT/'development/build/weapon-targets/report.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--file',type=Path,default=DEFAULT)
    parser.add_argument('--targets',action='store_true',help='List entity profiles instead of ammo')
    parser.add_argument('--id',type=int)
    parser.add_argument('--kind',type=str.upper,help='Primary category, e.g. GUIDED_BOMB')
    parser.add_argument('--all',nargs='+',default=[],type=str.upper,metavar='TAG')
    parser.add_argument('--any',nargs='+',default=[],type=str.upper,metavar='TAG')
    parser.add_argument('--exclude',nargs='+',default=[],type=str.upper,metavar='TAG')
    parser.add_argument('--list',action='store_true',help='Show the tag dictionary')
    parser.add_argument('--limit',type=int,default=20)
    args = parser.parse_args()
    data = json.loads(args.file.read_text(encoding='utf-8-sig'))
    catalog = data.get('ammo_tags')
    if not catalog or catalog.get('schema')!=1:
        parser.error('Expected an ammo_tags schema 1 report or deployment')
    groups = catalog['groups']
    if args.list:
        for name,keys in groups.items():
            print(name, ' '.join(keys))
        return
    required,optional,excluded = map(set,(args.all,args.any,args.exclude))
    unknown = (required|optional|excluded)-set().union(*groups.values())
    if unknown:
        parser.error('Unknown tags: '+', '.join(sorted(unknown)))
    if required & excluded or args.limit<0:
        parser.error('Conflicting filter or negative limit')
    table = 'targets' if args.targets else 'ammo'
    rows = catalog[table]
    if args.kind and not any(row['kind']==args.kind for row in rows):
        parser.error('Unknown category: '+args.kind)
    count = 0
    for row in rows:
        if args.id is not None and row['id']!=args.id:
            continue
        if args.kind and row['kind']!=args.kind:
            continue
        tags = set(row['tags'])
        if not required<=tags or (optional and not optional&tags) or excluded&tags:
            continue
        count += 1
        if count<=args.limit:
            print(row['id'],row['guid'],row['kind'],row.get('name',''),*row['tags'])
    print(data['version'],table,f'{count}/{len(rows)} matches')


if __name__=='__main__':
    main()
