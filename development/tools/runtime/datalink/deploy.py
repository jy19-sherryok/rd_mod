"""Checkpointed datalink overlay above illumination."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from datalink.build_data import STAGE
import electronic_warfare.deploy as layer
def deploy(action):
    upper=STAGE.parent/'engineer/deployment.json'
    if upper.exists() and json.loads(upper.read_text())['status']=='installed':raise SystemExit('Restore engineer before changing datalink')
    layer.STAGE=STAGE;layer.STATE=STAGE/'deployment.json';layer.LOWER=STAGE.parent/'illumination/deployment.json'
    layer.deploy(action)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['install','restore']);deploy(p.parse_args().action)
