"""Validate nested deployment bookkeeping using disposable files only."""
import contextlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('air_deploy', Path(__file__).with_name('deploy.py'))
deploy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deploy)


class AirDeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.stage = self.root/'air'
        self.stage.mkdir()
        self.game = self.root/'game'
        self.game.mkdir()
        self.profile = self.game/'profile.xml'
        self.profile.write_text('<profile/>', encoding='utf8')
        self.ndf = self.game/'NDF.dat'
        self.ndf.write_bytes(b'ndf baseline')
        self.plugin = self.game/'air.dll'
        runtime = self.stage/'runtime'
        runtime.mkdir()
        self.candidate = runtime/'air_command.wrgp.dll'
        self.candidate.write_bytes(b'candidate')
        self.manifest = runtime/'build.json'
        self.manifest.write_text(json.dumps({'dll_sha256': deploy.deck.digest(self.candidate),
            'ndf_sha256': deploy.deck.digest(self.ndf)}), encoding='utf8')
        self.paths = [self.root/'fpv.json', self.root/'development/build/deck-layout/deployment.json',
                      self.root/'country.json']
        tracked = [self.profile, self.ndf]
        for path in self.paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({'status':'installed', 'files':{
                str(p):{'installed':deploy.deck.digest(p)} for p in tracked}}), encoding='utf8')
            tracked.append(path)
        self.original = {p:p.read_bytes() for p in [self.profile, self.ndf, *self.paths]}
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.multiple(deploy, STAGE=self.stage, STATE=self.stage/'deployment.json',
            PLUGIN=self.plugin, NDF=self.ndf))
        stack.enter_context(patch.multiple(deploy.fpv, ROOT=self.root, GAME=self.game,
            PROFILE=self.profile, STATE=self.paths[0]))
        stack.enter_context(patch.object(deploy.country, 'STATE', self.paths[2]))
        stack.enter_context(patch.multiple(deploy.deck, STAGE=self.stage, STATE=self.stage/'deployment.json'))
        stack.enter_context(patch.object(deploy.subprocess, 'check_output', return_value='no game'))
        stack.enter_context(patch.object(deploy, 'executable_evidence'))

    def test_nested_ledgers_remain_consistent_and_restore_exactly(self):
        deploy.deploy('install')
        self.assertEqual(self.plugin.read_bytes(), b'candidate')
        for path in self.paths:
            ledger = json.loads(path.read_text(encoding='utf8'))
            for target, record in ledger['files'].items():
                self.assertEqual(deploy.deck.digest(Path(target)), record['installed'])
        deploy.deploy('restore')
        self.assertFalse(self.plugin.exists())
        for path, original in self.original.items():
            self.assertEqual(path.read_bytes(), original)

    def test_stale_descriptor_routing_rejected_before_install(self):
        self.ndf.write_bytes(b'new routing source')
        with self.assertRaisesRegex(RuntimeError, 'routing mismatch'):
            deploy.deploy('install')
        self.assertFalse(self.plugin.exists())
        self.assertEqual(self.profile.read_bytes(), self.original[self.profile])

    def test_restore_refuses_external_plugin_changes(self):
        deploy.deploy('install')
        self.plugin.write_bytes(b'external edit')
        with self.assertRaisesRegex(RuntimeError, 'External change'):
            deploy.deploy('restore')
        self.assertEqual(self.plugin.read_bytes(), b'external edit')


if __name__ == '__main__':
    unittest.main()
