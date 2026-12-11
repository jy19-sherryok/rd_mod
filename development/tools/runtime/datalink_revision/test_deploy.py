"""Disposable-file revision deployment, rollback and lower-layer protection."""
import json,sys,unittest,xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from electronic_warfare.test_deploy import Deployment as Base
import datalink_revision.deploy as revision
import equipment_polish.deploy as polish
class Deployment(Base):
    stage_name='datalink-revision'
    def setUp(self):
        super().setUp();self.addCleanup(patch.stopall)
        patch.object(revision,'STAGE',self.stage).start();patch.object(revision,'executable_evidence').start()
        original=self.original.pop(self.lower);lower=self.stage.parent/'equipment-polish/deployment.json';lower.parent.mkdir();lower.write_bytes(original);self.lower=lower;self.original[lower]=original
        special=self.active/'special_category.wrgp.dll';special.write_bytes(b'old categories');self.original[special]=special.read_bytes()
        runtime=self.stage.parent/'special-category/runtime';runtime.mkdir(parents=True);(runtime/'special_category.wrgp.dll').write_bytes(b'ordered categories')
        tree=ET.parse(self.profile);ET.SubElement(tree.getroot(),'check',path='mods/test/special_category.wrgp.dll',sha256=revision.deck.digest(special));tree.write(self.profile)
        rel='130278/131544/ZZ_1.dat';self.mesh=self.active/rel;self.mesh.write_bytes(b'old mesh');self.original[self.mesh]=self.mesh.read_bytes()
        source=self.stage/'mesh.dat';source.write_bytes(b'new mesh')
        tree=ET.parse(self.profile);ET.SubElement(tree.getroot(),'check',path='mods/test/'+rel,sha256=revision.deck.digest(self.mesh));tree.write(self.profile);self.original[self.profile]=self.profile.read_bytes()
        old=json.loads(self.lower.read_text());old['files'][str(self.profile)]['installed']=revision.deck.digest(self.profile);self.lower.write_text(json.dumps(old));self.original[self.lower]=self.lower.read_bytes()
        r=json.loads((self.stage/'report.json').read_text());r.update(ndf_sha256=revision.deck.digest(self.stage/'NDF_Win.dat'),visuals={'resources':{rel:{'candidate':str(source),'source_sha256':revision.deck.digest(self.mesh),'sha256':revision.deck.digest(source)}}});(self.stage/'report.json').write_text(json.dumps(r))
        import electronic_warfare.deploy as common
        patch.object(common,'deploy',revision.deploy).start()
    def test_stale_lower_layer_blocks_all_writes(self):
        target=self.active/self.files[0];target.write_bytes(b'unknown')
        with self.assertRaisesRegex(RuntimeError,'Stale equipment-polish'):revision.deploy('install')
        self.assertEqual(self.profile.read_bytes(),self.original[self.profile])
    def test_mesh_change_blocks_before_write(self):
        self.mesh.write_bytes(b'external')
        with self.assertRaises(AssertionError):revision.deploy('install')
        self.assertEqual(self.profile.read_bytes(),self.original[self.profile])
    def test_upper_guard(self):
        (self.stage/'deployment.json').write_text(json.dumps({'status':'installed'}))
        with patch.object(polish,'STAGE',self.stage.parent/'equipment-polish'):
            for action in ('install','restore'):
                with self.assertRaisesRegex(RuntimeError,'Restore datalink-revision'):polish.deploy(action)
    def test_partial_failure_rollback(self):
        original=revision.deck.fpv_deploy.replace;calls=[0]
        def fail(source,target):
            calls[0]+=1
            if calls[0]==4:raise OSError('injected')
            return original(source,target)
        with patch.object(revision.deck.fpv_deploy,'replace',fail):
            with self.assertRaisesRegex(OSError,'injected'):revision.deploy('install')
        for p,data in self.original.items():self.assertEqual(p.read_bytes(),data)
if __name__=='__main__':unittest.main()
