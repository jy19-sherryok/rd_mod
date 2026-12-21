"""Read the installed platform's geometry for a render. No game icons copied."""
import sys,re,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from strait_read import OUT,WS,PRE,read
if __name__=='__main__':
    seen={}
    for code,f in json.loads((OUT/'donor.json').read_bytes()).items():
        if code=='US181':continue
        key=re.sub('[^a-z0-9_]', '_','_'.join(f.lower().split('/')[-2:]).split('.')[0])
        key=key.replace('super_chinook','chinook')
        folder=seen.setdefault(key,'portrait'+code)
        PRE[folder]=key
        if not (OUT/'in'/folder/'meta.json').exists():read(folder)
    (OUT/'card_sources.json').write_text(json.dumps(seen))
