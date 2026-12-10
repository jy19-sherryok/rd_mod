"""Exercise the aircraft wrapper against temporary SX250 ledgers and files."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from electronic_warfare.test_deploy import Deployment as GroundDeployment
import airborne_ew.deploy as aircraft
import electronic_warfare.deploy as layer

class Deployment(GroundDeployment):
    stage_name='airborne-ew'
    def setUp(self):
        super().setUp()
        lower=self.stage.parent/'electronic-warfare/deployment.json'
        lower.parent.mkdir(parents=True);lower.write_bytes(self.lower.read_bytes())
        original=self.original.pop(self.lower);self.lower=lower;self.original[lower]=original
        self.addCleanup(patch.stopall)
        patch.object(aircraft,'STAGE',self.stage).start()
        # Inherited tests exercise install/restore through the real wrapper.
        original_deploy=layer.deploy
        def wrapper(action):
            with patch.object(layer,'deploy',original_deploy):aircraft.deploy(action)
        patch.object(layer,'deploy',wrapper).start()

if __name__=='__main__':unittest.main()
