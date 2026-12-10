"""Retire Shoreline registration using exact pre-map backups; retain tools/docs.

Resource deletion is a separate, explicitly bounded filesystem step.
"""
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime'))
import deck_layout as deck
import fpv.deploy as fpv

ROOT=Path(__file__).resolve().parents[3]
STAGE=ROOT/'development/build/map-retirement'

def main():
    import subprocess
    assert 'wargame3.exe' not in subprocess.check_output(['tasklist','/FI','IMAGENAME eq WarGame3.exe','/FO','CSV'],text=True).lower()
    for name in ('electronic-warfare','awacs'):
        assert json.loads((ROOT/f'development/build/{name}/deployment.json').read_text())['status']!='installed',f'Restore {name} first'
    paths=[ROOT/f'development/build/{n}/deployment.json' for n in ('fpv','deck-layout','country-probe','air-command','special-category')]
    ledgers=[json.loads(p.read_text()) for p in paths]
    assert all(d['status']=='installed' for d in ledgers)
    profile=ROOT/'development/build/special-category/profile.xml'
    order=fpv.GAME/'mods/load_order.txt'
    baseline_order=ROOT/'development/build/fpv/checkpoints/20261209T152530278624Z/load_order.txt'
    wanted={str(fpv.PROFILE):profile,str(order):baseline_order}
    for ledger in ledgers:
        for p,r in ledger['files'].items():
            source=wanted.get(p,Path(p))
            assert deck.digest(source)==r['installed'],f'Unverified pre-map state: {p}'
    receipt=ROOT/'development/build/shoreline-lab/install-1796868839146341000/receipt.json'
    observed=json.loads(receipt.read_text())
    assert observed['enabled']
    for p,r in observed['files'].items():
        assert deck.digest(Path(p))==r['sha256'],f'Stale map receipt: {p}'
    STAGE.mkdir(parents=True,exist_ok=True)
    (STAGE/'removed-install-receipt.json').write_bytes(receipt.read_bytes())
    history={str(p):deck.digest(p) for p in paths}
    deck.STAGE,deck.STATE=STAGE,STAGE/'deployment.json'
    deck.transaction({fpv.PROFILE:profile,order:baseline_order},'removed-map-registration')
    assert all(deck.digest(Path(p))==h for p,h in history.items())
    print('Restored exact pre-map profile and load order; all five gameplay ledgers unchanged')

if __name__=='__main__':main()
