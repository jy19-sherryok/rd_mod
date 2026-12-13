"""Temporary-file transaction, rollback, stale state and upper-layer guard tests."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from electronic_warfare.test_deploy import Deployment as Base
import electronic_warfare.deploy as common
import weapon_targets.deploy as layer
import weapon_targets.seal as seal
import fpv_variants.deploy as lower


class Deployment(Base):
    stage_name='weapon-targets'
    def setUp(self):
        super().setUp();self.addCleanup(patch.stopall)
        patch.object(layer,'STAGE',self.stage).start();patch.object(layer,'executable_evidence').start()
        patch.object(seal,'validate').start()
        data=self.original.pop(self.lower);self.lower=self.stage.parent/'fpv-variants/deployment.json'
        self.lower.parent.mkdir();self.lower.write_bytes(data);self.original[self.lower]=data
        patch.object(layer,'LOWER',self.lower.parent).start();patch.object(common,'deploy',layer.deploy).start()
        r=json.loads((self.stage/'report.json').read_text())
        r.update(version='test',categories={},aps={'unit':126813,'rounds':4},ndf_sha256=layer.deck.digest(self.stage/'NDF_Win.dat'),loc_sha256=layer.deck.digest(self.stage/'ZZ_Win.dat'))
        r['ammo_tags']={'schema':1,'ammo':[],'targets':[]}
        r['artillery_fx']={'effect':1}
        r['bomb_fx']={'trail':2,'groups':{}}
        (self.stage/'report.json').write_text(json.dumps(r))
        (self.stage/'verification.json').write_text(json.dumps({'status':'passed','ndf_sha256':r['ndf_sha256'],'loc_sha256':r['loc_sha256']}))
        controller=self.root/'release/RDController.exe';controller.parent.mkdir();controller.write_bytes(b'old controller')
        (self.stage/'controller').mkdir();(self.stage/'controller/RDController.exe').write_bytes(b'new controller')
        (self.stage/'sealed.json').write_text(json.dumps({'source_controller_sha256':layer.deck.digest(controller)}))
        self.original[controller]=controller.read_bytes()
    def test_registered_catalog_roundtrip(self):
        layer.deploy('install')
        data=json.loads((self.active/'weapon_targets.json').read_text())
        report=json.loads((self.stage/'report.json').read_text())
        for key in ('ammo_tags','artillery_fx','bomb_fx'):
            self.assertEqual(data[key],report[key])
        layer.deploy('restore')
        self.assertFalse((self.active/'weapon_targets.json').exists())
    def test_stale_lower_layer_blocks_all_writes(self):
        (self.active/self.files[0]).write_bytes(b'unknown')
        with self.assertRaisesRegex(RuntimeError,'Stale fpv-variants'):layer.deploy('install')
        self.assertEqual(self.profile.read_bytes(),self.original[self.profile])
    def test_partial_failure_rolls_back(self):
        original=layer.deck.fpv_deploy.replace;calls=[0]
        def fail(source,target):
            calls[0]+=1
            if calls[0]==4:raise OSError('injected')
            return original(source,target)
        with patch.object(layer.deck.fpv_deploy,'replace',fail):
            with self.assertRaisesRegex(OSError,'injected'):layer.deploy('install')
        for p,data in self.original.items():self.assertEqual(p.read_bytes(),data)
        self.assertFalse((self.active/'weapon_targets.json').exists())
    def test_upper_guard(self):
        (self.stage/'deployment.json').write_text('{"status":"installed"}')
        with patch.object(lower,'STAGE',self.lower.parent):
            for action in ('install','restore'):
                with self.assertRaisesRegex(RuntimeError,'Restore weapon-targets'):lower.deploy(action)


if __name__=='__main__': unittest.main()
