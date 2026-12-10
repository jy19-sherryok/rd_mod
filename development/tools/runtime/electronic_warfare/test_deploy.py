"""Transactional EW installation uses disposable files, never the real game."""
import contextlib,json,tempfile,unittest,sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import electronic_warfare.deploy as deploy

class Deployment(unittest.TestCase):
    stage_name='electronic-warfare'
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name);self.stage=self.root/'development/build'/self.stage_name
        self.stage.mkdir(parents=True);(self.stage/'runtime').mkdir()
        self.game=self.root/'game';self.active=self.game/'mods/test';self.active.mkdir(parents=True)
        self.profile=self.root/'profile.xml';self.lower=self.root/'awacs.json'
        self.files=['131544/NDF_Win.dat','130278/131544/ZZ_Win.dat','smoke_capture.wrgp.dll','air_command.wrgp.dll']
        nodes=[];records={}
        for name in self.files:
            target=self.active/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(('original '+name).encode())
            h=deploy.deck.digest(target);records[str(target)]={'installed':h}
            nodes.append(f'<check path="mods/test/{name}" sha256="{h}"/>')
        self.profile.write_text('<modelLoader>'+''.join(nodes)+'</modelLoader>')
        records[str(self.profile)]={'installed':deploy.deck.digest(self.profile)}
        self.lower.write_text(json.dumps({'status':'installed','files':records}))
        (self.stage/'NDF_Win.dat').write_bytes(b'new ndf');(self.stage/'ZZ_Win.dat').write_bytes(b'new loc')
        (self.stage/'runtime/smoke_capture.wrgp.dll').write_bytes(b'new runtime')
        air=self.root/'development/build/air-command/runtime';air.mkdir(parents=True)
        (air/'air_command.wrgp.dll').write_bytes(b'new routing')
        (air/'build.json').write_text(json.dumps({'ndf_sha256':deploy.deck.digest(self.stage/'NDF_Win.dat'),
            'dll_sha256':deploy.deck.digest(air/'air_command.wrgp.dll')}))
        (self.stage/'report.json').write_text(json.dumps({'source_sha256':deploy.deck.digest(self.active/self.files[0])}))
        self.original={p:p.read_bytes() for p in [*(self.active/n for n in self.files),self.profile,self.lower]}
        stack=contextlib.ExitStack();self.addCleanup(stack.close)
        stack.enter_context(patch.multiple(deploy,STAGE=self.stage,STATE=self.stage/'deployment.json',LOWER=self.lower))
        stack.enter_context(patch.multiple(deploy.fpv,ROOT=self.root,GAME=self.game,ACTIVE=self.active,PROFILE=self.profile))
        stack.enter_context(patch.object(deploy.subprocess,'check_output',return_value='no game'))
        stack.enter_context(patch.object(deploy,'executable_evidence'))
    def test_round_trip_and_unchanged_history(self):
        deploy.deploy('install')
        self.assertEqual(self.lower.read_bytes(),self.original[self.lower])
        self.assertEqual((self.active/self.files[0]).read_bytes(),b'new ndf')
        deploy.deploy('restore')
        for p,value in self.original.items():self.assertEqual(p.read_bytes(),value)
    def test_stale_lower_layer_blocks_all_writes(self):
        target=self.active/self.files[0];target.write_bytes(b'unknown')
        with self.assertRaisesRegex(RuntimeError,'Stale AWACS'):deploy.deploy('install')
        self.assertEqual(self.profile.read_bytes(),self.original[self.profile])
    def test_changed_live_file_blocks_restore(self):
        deploy.deploy('install');target=self.active/self.files[0];target.write_bytes(b'unknown')
        with self.assertRaisesRegex(RuntimeError,'External change'):deploy.deploy('restore')
        self.assertEqual(target.read_bytes(),b'unknown')

if __name__=='__main__':unittest.main()
