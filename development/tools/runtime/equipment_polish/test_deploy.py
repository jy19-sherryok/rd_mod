"""Exercise equipment archive transactions on disposable files only."""
import json,sys,unittest,xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from electronic_warfare.test_deploy import Deployment as Base
import equipment_polish.deploy as polish
import engineer.deploy as engineer
class Deployment(Base):
    stage_name='equipment-polish'
    def setUp(self):
        super().setUp();self.addCleanup(patch.stopall)
        patch.object(polish,'STAGE',self.stage).start();patch.object(polish,'executable_evidence').start()
        original=self.original.pop(self.lower);lower=self.stage.parent/'engineer/deployment.json';lower.parent.mkdir();lower.write_bytes(original);self.lower=lower;self.original[lower]=original
        target=self.active/polish.ART_REL;target.parent.mkdir(parents=True);target.write_bytes(b'old art');self.original[target]=target.read_bytes()
        tree=ET.parse(self.profile);ET.SubElement(tree.getroot(),'check',path='mods/test/'+polish.ART_REL,sha256=polish.deck.digest(target));tree.write(self.profile);self.original[self.profile]=self.profile.read_bytes()
        old=json.loads(self.lower.read_text());old['files'][str(self.profile)]['installed']=polish.deck.digest(self.profile);self.lower.write_text(json.dumps(old));self.original[self.lower]=self.lower.read_bytes()
        (self.stage/'ZZ_4.dat').write_bytes(b'new art');r=json.loads((self.stage/'report.json').read_text());r.update(art_source_sha256=polish.deck.digest(target),ndf_sha256=polish.deck.digest(self.stage/'NDF_Win.dat'),art_sha256=polish.deck.digest(self.stage/'ZZ_4.dat'));(self.stage/'report.json').write_text(json.dumps(r))
        # Reuse the established lower-layer tests with this deploy function.
        import electronic_warfare.deploy as common
        patch.object(common,'deploy',polish.deploy).start()
    def test_stale_lower_layer_blocks_all_writes(self):
        target=self.active/self.files[0];target.write_bytes(b'unknown')
        with self.assertRaisesRegex(RuntimeError,'Stale engineer'):polish.deploy('install')
        self.assertEqual(self.profile.read_bytes(),self.original[self.profile])
    def test_art_registration_blocks_before_any_write(self):
        target=self.active/polish.ART_REL;target.write_bytes(b'external art')
        with self.assertRaises(AssertionError):polish.deploy('install')
        self.assertEqual((self.active/self.files[0]).read_bytes(),self.original[self.active/self.files[0]])
    def test_upper_layer_protects_engineer(self):
        (self.stage/'deployment.json').write_text(json.dumps({'status':'installed'}))
        with patch.object(engineer,'STAGE',self.stage.parent/'engineer'):
            for action in ('install','restore'):
                with self.assertRaisesRegex(SystemExit,'Restore equipment-polish'):engineer.deploy(action)
    def test_partial_write_rolls_back_art_and_data(self):
        original=polish.deck.fpv_deploy.replace;counter=[0]
        def failing(source,target):
            counter[0]+=1
            if counter[0]==3:raise OSError('injected write failure')
            return original(source,target)
        with patch.object(polish.deck.fpv_deploy,'replace',failing):
            with self.assertRaisesRegex(OSError,'injected'):polish.deploy('install')
        for p,value in self.original.items():self.assertEqual(p.read_bytes(),value)
if __name__=='__main__':unittest.main()
