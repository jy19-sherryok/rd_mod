"""Exercise category transactions against temporary mod files and four ledgers."""
import contextlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('special_deploy',Path(__file__).with_name('deploy.py'))
deploy=importlib.util.module_from_spec(spec)
spec.loader.exec_module(deploy)

class CategoryDeploymentTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.stage=self.root/'stage'
        self.stage.mkdir()
        self.game=self.root/'game'
        self.active=self.game/'mods/test'
        self.active.mkdir(parents=True)
        self.ndf=self.active/'NDF.dat'
        self.ndf.write_bytes(b'old ndf')
        self.plugin=self.active/'special.dll'
        self.profile=self.root/'profile.xml'
        self.profile.write_text(f'<profile><check path="mods/test/NDF.dat" sha256="{deploy.deck.digest(self.ndf)}"/></profile>',encoding='utf8')
        self.candidate=self.stage/'NDF.dat'
        self.candidate.write_bytes(b'new ndf')
        self.dll=self.stage/'special.dll'
        self.dll.write_bytes(b'plugin')
        self.report={'source':{str(self.ndf):deploy.deck.digest(self.ndf)},'candidates':{
            p.relative_to(self.game).as_posix():{'source':str(s),'sha256':deploy.deck.digest(s)}
            for p,s in [(self.ndf,self.candidate),(self.plugin,self.dll)]}}
        self.save_report()
        self.paths=[self.root/f'development/build/{name}/deployment.json' for name in deploy.LAYERS]
        tracked=[self.profile,self.ndf]
        for path in self.paths:
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({'status':'installed','files':{
                str(p):{'installed':deploy.deck.digest(p)} for p in tracked}}),encoding='utf8')
            tracked.append(path)
        self.original={p:p.read_bytes() for p in [self.ndf,self.profile,*self.paths]}
        stack=contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.multiple(deploy,STAGE=self.stage,STATE=self.stage/'deployment.json'))
        stack.enter_context(patch.multiple(deploy.fpv,ROOT=self.root,GAME=self.game,ACTIVE=self.active,PROFILE=self.profile))
        stack.enter_context(patch.multiple(deploy.deck,STAGE=self.stage,STATE=self.stage/'deployment.json'))
        stack.enter_context(patch.object(deploy.subprocess,'check_output',return_value='no game'))
        stack.enter_context(patch.object(deploy,'executable_evidence'))

    def save_report(self):
        (self.stage/'candidate.json').write_text(json.dumps(self.report),encoding='utf8')

    def test_install_and_exact_restore_with_four_nested_ledgers(self):
        deploy.deploy('install')
        self.assertEqual(self.ndf.read_bytes(),b'new ndf')
        self.assertEqual(self.plugin.read_bytes(),b'plugin')
        for path in self.paths:
            for target,r in json.loads(path.read_text())['files'].items():
                self.assertEqual(deploy.deck.digest(Path(target)),r['installed'])
        deploy.deploy('restore')
        self.assertFalse(self.plugin.exists())
        for p,data in self.original.items():self.assertEqual(p.read_bytes(),data)

    def test_changed_source_refused_before_writes(self):
        self.ndf.write_bytes(b'external')
        with self.assertRaisesRegex(RuntimeError,'Source changed'):deploy.deploy('install')
        self.assertFalse(self.plugin.exists())
        self.assertEqual(self.profile.read_bytes(),self.original[self.profile])

    def test_changed_plugin_blocks_restore(self):
        deploy.deploy('install')
        self.plugin.write_bytes(b'external')
        with self.assertRaisesRegex(RuntimeError,'External change'):deploy.deploy('restore')
        self.assertEqual(self.plugin.read_bytes(),b'external')

    def test_target_cannot_escape_active_mod(self):
        self.report['candidates']={'../escape.dll':next(iter(self.report['candidates'].values()))}
        self.save_report()
        with self.assertRaisesRegex(RuntimeError,'outside active mod'):deploy.deploy('install')
        self.assertEqual(self.ndf.read_bytes(),self.original[self.ndf])

if __name__=='__main__':unittest.main()
