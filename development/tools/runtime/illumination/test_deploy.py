"""Illumination deployment and lower-layer protection use disposable files only."""
import json,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from electronic_warfare.test_deploy import Deployment as GroundDeployment
import illumination.deploy as illumination
import firefighter.deploy as fire
import electronic_warfare.deploy as layer
class Deployment(GroundDeployment):
    stage_name='illumination'
    def setUp(self):
        super().setUp()
        lower=self.stage.parent/'firefighter/deployment.json';lower.parent.mkdir(parents=True);lower.write_bytes(self.lower.read_bytes())
        original=self.original.pop(self.lower);self.lower=lower;self.original[lower]=original
        self.addCleanup(patch.stopall);patch.object(illumination,'STAGE',self.stage).start()
        original_deploy=layer.deploy
        def wrapper(action):
            with patch.object(layer,'deploy',original_deploy):illumination.deploy(action)
        patch.object(layer,'deploy',wrapper).start()
    def test_installed_upper_blocks_firefighter(self):
        (self.stage/'deployment.json').write_text(json.dumps({'status':'installed'}))
        with patch.object(fire,'STAGE',self.stage.parent/'firefighter'):
            for action in ('install','restore'):
                with self.assertRaisesRegex(SystemExit,'Restore illumination'):fire.deploy(action)
        for p,b in self.original.items():self.assertEqual(p.read_bytes(),b)
if __name__=='__main__':unittest.main()
