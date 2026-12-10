"""AWACS overlay transactions; all writes use disposable files."""
import contextlib,importlib.util,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('awacs_deploy',Path(__file__).with_name('deploy.py'))
deploy=importlib.util.module_from_spec(spec);spec.loader.exec_module(deploy)

class DeploymentTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name);self.stage=self.root/'stage';self.stage.mkdir()
        self.game=self.root/'game';self.active=self.game/'mods/test';self.active.mkdir(parents=True)
        self.ndf=self.active/'NDF.dat';self.ndf.write_bytes(b'original')
        self.dll=self.active/'awacs.dll';self.profile=self.root/'profile.xml'
        self.profile.write_text(f'<profile><check path="mods/test/NDF.dat" sha256="{deploy.deck.digest(self.ndf)}"/></profile>')
        self.candidate=self.stage/'NDF.dat';self.candidate.write_bytes(b'candidate')
        self.plugin=self.stage/'awacs.dll';self.plugin.write_bytes(b'plugin')
        self.report={'source':{str(self.ndf):deploy.deck.digest(self.ndf)},'candidates':{
            p.relative_to(self.game).as_posix():{'source':str(s),'sha256':deploy.deck.digest(s)}
            for p,s in [(self.ndf,self.candidate),(self.dll,self.plugin)]}}
        (self.stage/'candidate.json').write_text(json.dumps(self.report))
        self.ledgers=[]
        for name in deploy.LAYERS:
            path=self.root/f'development/build/{name}/deployment.json';path.parent.mkdir(parents=True)
            path.write_text(json.dumps({'status':'installed','files':{
                str(p):{'installed':deploy.deck.digest(p)} for p in [self.ndf,self.profile]}}))
            self.ledgers.append(path)
        self.original={p:p.read_bytes() for p in [self.ndf,self.profile,*self.ledgers]}
        stack=contextlib.ExitStack();self.addCleanup(stack.close)
        stack.enter_context(patch.multiple(deploy,STAGE=self.stage,STATE=self.stage/'deployment.json'))
        stack.enter_context(patch.multiple(deploy.fpv,ROOT=self.root,GAME=self.game,ACTIVE=self.active,PROFILE=self.profile))
        stack.enter_context(patch.multiple(deploy.deck,STAGE=self.stage,STATE=self.stage/'deployment.json'))
        stack.enter_context(patch.object(deploy.subprocess,'check_output',return_value='no game'))
        stack.enter_context(patch.object(deploy,'executable_evidence'))

    def test_install_preserves_history_and_restores_exactly(self):
        deploy.deploy('install')
        self.assertEqual(self.ndf.read_bytes(),b'candidate')
        self.assertEqual(self.dll.read_bytes(),b'plugin')
        for p in self.ledgers:self.assertEqual(p.read_bytes(),self.original[p])
        deploy.deploy('restore')
        self.assertFalse(self.dll.exists())
        for p,data in self.original.items():self.assertEqual(p.read_bytes(),data)

    def test_stale_lower_layer_rejected_before_writes(self):
        self.ndf.write_bytes(b'unknown')
        with self.assertRaisesRegex(RuntimeError,'Source changed'):deploy.deploy('install')
        self.assertFalse(self.dll.exists())
        self.assertEqual(self.profile.read_bytes(),self.original[self.profile])

    def test_external_change_blocks_restore(self):
        deploy.deploy('install');self.dll.write_bytes(b'unknown')
        with self.assertRaisesRegex(RuntimeError,'External change'):deploy.deploy('restore')
        self.assertEqual(self.ndf.read_bytes(),b'candidate')
        self.assertEqual(self.dll.read_bytes(),b'unknown')

    def test_unreceipted_shared_profile_change_rejected(self):
        self.profile.write_text('<profile><check path="mods/test/NDF.dat" sha256="'+deploy.deck.digest(self.ndf)+'"/><changed/></profile>')
        with self.assertRaisesRegex(RuntimeError,'Stale lower layer'):deploy.deploy('install')
        self.assertFalse(self.dll.exists())

if __name__=='__main__':unittest.main()
