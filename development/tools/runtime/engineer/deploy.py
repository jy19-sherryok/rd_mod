"""Checkpointed engineer overlay above datalink."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engineer.build_data import STAGE
import electronic_warfare.deploy as layer
def deploy(action):
    upper=STAGE.parent/'equipment-polish/deployment.json'
    if upper.exists() and json.loads(upper.read_text())['status']=='installed':raise SystemExit('Restore equipment-polish before changing engineer')
    layer.STAGE=STAGE;layer.STATE=STAGE/'deployment.json';layer.LOWER=STAGE.parent/'datalink/deployment.json';layer.deploy(action)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['install','restore']);deploy(p.parse_args().action)
