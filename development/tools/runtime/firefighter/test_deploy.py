"""Firefighter overlay rollback and foreign-file protection in temporary files."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from electronic_warfare.test_deploy import Deployment as GroundDeployment
import firefighter.deploy as firefighter
import electronic_warfare.deploy as layer

class Deployment(GroundDeployment):
    stage_name='firefighter'
    def setUp(self):
        super().setUp()
        lower=self.stage.parent/'airborne-ew/deployment.json'
        lower.parent.mkdir(parents=True);lower.write_bytes(self.lower.read_bytes())
        original=self.original.pop(self.lower);self.lower=lower;self.original[lower]=original
        self.addCleanup(patch.stopall)
        patch.object(firefighter,'STAGE',self.stage).start()
        original_deploy=layer.deploy
        def wrapper(action):
            with patch.object(layer,'deploy',original_deploy):firefighter.deploy(action)
        patch.object(layer,'deploy',wrapper).start()

if __name__=='__main__':unittest.main()
