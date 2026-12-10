"""Checkpointed firefighter overlay; keep the air EW install ledger intact."""
import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from firefighter.build_data import STAGE
import electronic_warfare.deploy as layer
def deploy(action):
    layer.STAGE=STAGE;layer.STATE=STAGE/'deployment.json';layer.LOWER=STAGE.parent/'airborne-ew/deployment.json'
    layer.deploy(action)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['install','restore']);deploy(p.parse_args().action)
