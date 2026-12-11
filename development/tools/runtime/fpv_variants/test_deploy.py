"""Disposable deployment, partial rollback and lower-layer protection."""
import json,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from electronic_warfare.test_deploy import Deployment as Base
import electronic_warfare.deploy as common
import fpv_variants.deploy as variant
import datalink_revision.deploy as lower

class Deployment(Base):
    stage_name='fpv-variants'
    def setUp(self):
        super().setUp();self.addCleanup(patch.stopall)
        patch.object(variant,'STAGE',self.stage).start();patch.object(variant,'executable_evidence').start()
        before=self.original.pop(self.lower);self.lower=self.stage.parent/'datalink-revision/deployment.json'
        self.lower.parent.mkdir();self.lower.write_bytes(before);self.original[self.lower]=before
        patch.object(variant,'LOWER',self.lower.parent).start();patch.object(common,'deploy',variant.deploy).start()
        r=json.loads((self.stage/'report.json').read_text());r.update(ndf_sha256=variant.deck.digest(self.stage/'NDF_Win.dat'),loc_sha256=variant.deck.digest(self.stage/'ZZ_Win.dat'))
        (self.stage/'report.json').write_text(json.dumps(r))
    def test_stale_lower_layer_blocks_all_writes(self):
        (self.active/self.files[0]).write_bytes(b'unknown')
        with self.assertRaisesRegex(RuntimeError,'Stale datalink-revision'):variant.deploy('install')
        self.assertEqual(self.profile.read_bytes(),self.original[self.profile])
    def test_partial_failure_rolls_back(self):
        original=variant.deck.fpv_deploy.replace;calls=[0]
        def fail(source,target):
            calls[0]+=1
            if calls[0]==3:raise OSError('injected')
            return original(source,target)
        with patch.object(variant.deck.fpv_deploy,'replace',fail):
            with self.assertRaisesRegex(OSError,'injected'):variant.deploy('install')
        for p,data in self.original.items():self.assertEqual(p.read_bytes(),data)
    def test_upper_guard(self):
        (self.stage/'deployment.json').write_text(json.dumps({'status':'installed'}))
        with patch.object(lower,'STAGE',self.lower.parent):
            for action in ('install','restore'):
                with self.assertRaisesRegex(RuntimeError,'Restore fpv-variants'):lower.deploy(action)
if __name__=='__main__':unittest.main()
