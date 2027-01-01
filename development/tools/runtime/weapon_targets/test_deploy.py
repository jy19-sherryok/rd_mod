"""Temporary-file transaction, rollback, stale state and upper-layer guard tests."""
import json
import sys
import unittest
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from electronic_warfare.test_deploy import Deployment as Base
import electronic_warfare.deploy as common
import weapon_targets.deploy as layer
import weapon_targets.seal as seal
import fpv_variants.deploy as lower


class CampaignOrder(unittest.TestCase):
    def test_only_verified_overlay(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            mod=root/'mods/unfinished_business'
            mod.mkdir(parents=True)
            order=root/'mods/load_order.txt'
            original=root/'order.original'
            original.write_bytes(b'base\r\n')
            order.write_bytes(b'base\r\nunfinished_business\r\n')
            xml=ET.Element('profile')
            node=ET.SubElement(xml,'check',path='mods/load_order.txt',sha256=layer.deck.digest(original))
            (mod/'mod.json').write_text('{"packs":["campaign.dat"]}')
            pack=mod/'campaign.dat'
            pack.write_bytes(b'campaign')
            (root/'installed.json').write_text(json.dumps({p.name:layer.deck.digest(p) for p in mod.iterdir()}))
            pack.write_bytes(b'changed')
            with self.assertRaisesRegex(RuntimeError,'Stale campaign'):
                layer.register_order(xml,root,root)
            pack.write_bytes(b'campaign')
            layer.register_order(xml,root,root)
            self.assertEqual(node.get('sha256'),layer.deck.digest(order))
            order.write_bytes(order.read_bytes()+b'wz8_chi\r\n')
            with self.assertRaisesRegex(RuntimeError,'Unregistered load order'):
                layer.register_order(xml,root,root)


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
        r['components']=['airborne-category']
        routing=self.stage.parent/'air-command/runtime/build.json'
        routing.write_text(json.dumps(dict(json.loads(routing.read_text()),airborne=1)))
        (self.stage/'runtime/special_category.wrgp.dll').write_bytes(b'eleven categories')
        r.update(version='test',categories={},aps={'unit':126813,'rounds':4},ndf_sha256=layer.deck.digest(self.stage/'NDF_Win.dat'),loc_sha256=layer.deck.digest(self.stage/'ZZ_Win.dat'))
        r['ammo_tags']={'schema':1,'ammo':[],'targets':[]}
        r['artillery_fx']={'effect':1}
        r['bomb_fx']={'trail':2,'groups':{}}
        r.update(naval={'cards':[]},fpv_control={'operators':[]},sx250_aura={'bonus':20},full_salvo={'unit':20809},
                 fleet={'cards':[]},lift={'cards':[]},infantry_armor={},ground055={},air055={},
                 infantry_fire={'test':True},cruise={'test':True},
                 china={'cards':[{'name':'Type-100 SCV'}],'drone':{'unit':123}})
        (self.stage/'report.json').write_text(json.dumps(r))
        (self.stage/'verification.json').write_text(json.dumps({'status':'passed','ndf_sha256':r['ndf_sha256'],'loc_sha256':r['loc_sha256']}))
        controller=self.root/'release/RDController.exe';controller.parent.mkdir();controller.write_bytes(b'old controller')
        (self.stage/'controller').mkdir();(self.stage/'controller/RDController.exe').write_bytes(b'new controller')
        (self.stage/'sealed.json').write_text(json.dumps({'source_controller_sha256':layer.deck.digest(controller)}))
        self.original[controller]=controller.read_bytes()
    def test_registered_catalog_roundtrip(self):
        layer.deploy('install')
        plugin=self.active/'special_category.wrgp.dll'
        self.assertEqual(plugin.read_bytes(),b'eleven categories')
        data=json.loads((self.active/'weapon_targets.json').read_text())
        report=json.loads((self.stage/'report.json').read_text())
        for key in ('ammo_tags','artillery_fx','bomb_fx','naval','fpv_control','sx250_aura','china','full_salvo','infantry_fire','cruise',
                    'fleet','lift','infantry_armor','ground055','air055'):
            self.assertEqual(data[key],report[key])
        layer.deploy('restore')
        self.assertFalse(plugin.exists())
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
