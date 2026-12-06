"""Read back weapon/library edits in a temporary NDF; never publishes or injects."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
DEV = HERE.parents[1]
os.environ['WGRD_GAME_DIR'] = str(DEV / 'build/source-game')
sys.path[:0] = [str(HERE), str(DEV / 'tools/controller'), str(DEV / 'tools/audit')]
from model import Catalogue, Graph, apply_binary_editor, ref
from server import Project
from arsenal import library_labels
from formats import Edat, unpack_ndf
from reader import DB
from build_release import edit_names


def main():
    output = DEV / 'build/editor/arsenal-binary-check'
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        p = Project(Path(tmp) / 'recipe.json')
        d = p.detail(20067)
        edits = {'add': [], 'remove': [], 'edit': {'0:0': {'weapon': {'land_range': 3333, 'accuracy': 91, 'rate': 21}, 'ammo': {'blast_radius': 45, 'initial_speed': 99999, 'damage_type':'HEAT'}}}}
        body = dict(unit=20067, mount='0:0', revision=p.version, values={}, loadout=edits, name='Binary Test Cannon')
        weapon = p.save_resource('weapons', body)
        body.update(revision=p.version, name='Binary Test Shell')
        ammo = p.save_resource('ammo', body)
        document = copy.deepcopy(p.doc)
        document['loadouts']['20067'] = edits
        document['loadouts']['20061'] = {'add': [{'id':'012345abcdef','source':weapon['key'],'turret':0,'stock':3}], 'remove': [], 'edit': {'0:0': {'ammo_source':ammo['key'], 'weapon':{}, 'ammo':{}}}}
        donor = next(x for x in p.original_donors if x['name'] == 'AGM-114A Hellfire')
        uid = donor['source_id']
        mount = f"{donor['turret']}:{donor['mount']}"
        document['loadouts'][str(uid)] = {'add': [], 'remove': [], 'edit': {mount: {'weapon':{},'ammo':{'max_speed':7654321,'acceleration':1234567,'target_helo':True,'helo':2100,'target_ground':False,'damage_type':'KE'}}}}
        source = DEV / 'build/controller/NDF_Win.dat'
        member = Edat(source).get(r'pc\ndf\patchable\gfx\everything.ndfbin')
        log = []
        binary = apply_binary_editor(member, document, log)
        (output/'everything-test.ndfbin').write_bytes(binary)
        raw, parts = unpack_ndf(binary)
        db = DB({n:bytes(raw[o:o+s]) for n,(o,s) in parts.items()})
        graph = Graph(db.read,db.cls)
        catalogue = p.catalogue
        tokens = {**p.tokens, **{x['token']:x['text'] for x in library_labels(document)}}
        cannon = catalogue.weapons(graph,20067,tokens)[0]
        assert abs(cannon['land_range']-3333)<0.01 and abs(cannon['accuracy']-91)<0.01 and abs(cannon['rate']-21)<0.01
        copied = catalogue.weapons(graph,20061,tokens)
        assert copied[0]['name']=='Binary Test Shell' and copied[1]['name']=='Binary Test Cannon'
        assert copied[0]['damage_type']=='HEAT' and copied[1]['damage_type']=='HEAT'
        assert abs(copied[1]['ammo_values']['blast_radius']-45)<0.01
        missile = next(x for x in catalogue.weapons(graph,uid,tokens) if x['key']==mount)
        assert missile['ammo_values']['acceleration']==1234567 and missile['ammo_values']['max_speed']==7654321
        assert missile['land_range']==0 and missile['helo']==2100 and missile['damage_type']=='KE' and missile['ap']==26
        archive = Edat(DEV/'build/source-game/Data/WarGame/PC/130278/131544/ZZ_Win.dat')
        dictionaries = edit_names(archive, {}, log, library_labels(document))
        assert len(dictionaries)==12
        report = dict(result='PASS', dictionaries=len(dictionaries), changes=len(log),
                      cannon_range=cannon['land_range'], cannon_accuracy=cannon['accuracy'], cannon_rate=cannon['rate'],
                      rebound_name=copied[0]['name'], copied_name=copied[1]['name'],
                      acceleration=missile['ammo_values']['acceleration'], max_speed=missile['ammo_values']['max_speed'],
                      hellfire_helo_range=missile['helo'], hellfire_damage=missile['damage_type'],
                      game_written=False, release_published=False)
        (output/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        print(json.dumps(report,ensure_ascii=True))


if __name__ == '__main__':
    main()
