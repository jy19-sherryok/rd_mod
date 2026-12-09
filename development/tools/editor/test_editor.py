"""Regression checks for project isolation and independently copied weapons."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import os

from model import Catalogue, DEV, EditError, Planner, empty_document, preview_document, ref
from server import Project, publish_package
from arsenal import target_object, library_labels


class EditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalogue = Catalogue()

    def project(self):
        return self.catalogue.project()

    def test_existing_recipe_is_visible(self):
        g, names, _, tokens, _ = self.project()
        v = self.catalogue.values(g, 20067, names)
        self.assertEqual((names[20067], v['price'], v['speed'], v['road_speed']), ('ZTZ-100', 220, 50, 80))
        ztz_weapons = self.catalogue.weapons(g, 20067, tokens)
        self.assertEqual([w['key'] for w in ztz_weapons], ['0:0', '0:1', '0:2', '1:0'])
        self.assertFalse(any(w['smoke'] for w in ztz_weapons))
        self.assertEqual(names[20061], 'DF-17')
        perry = self.catalogue.weapons(g, 20275, tokens)
        self.assertEqual((perry[0]['ground'], perry[1]['ground'], perry[1]['ap']), (3150, 8750, 80))
        self.assertEqual(len(perry), 4)

    def test_all_units_can_be_read(self):
        g, names, _, tokens, _ = self.project()
        for uid in self.catalogue.units:
            self.catalogue.values(g, uid, names)
            self.catalogue.weapons(g, uid, tokens)
        self.assertEqual(len(self.catalogue.units), 2227)

    def test_shared_modules_are_isolated(self):
        g, names, _, _, _ = self.project()
        source = copy.deepcopy(g.read(g.module(20061, 'Damage')))
        doc = empty_document()
        doc['units']['20061'] = {'hp': 19, 'armor_front': 12, 'speed': 75, 'road_speed': 155}
        result, _ = preview_document(self.catalogue, g, names, doc)
        self.assertEqual(result.read(result.module(20061, 'Damage'))['MaxDamages'], 19)
        self.assertEqual(g.read(g.module(20061, 'Damage')), source)
        self.assertNotEqual(result.module(20061, 'Damage'), g.module(20061, 'Damage'))
        self.assertEqual(self.catalogue.values(result, 20061, names)['road_speed'], 155)

    def test_weapon_copy_uses_original_variant(self):
        g, names, _, tokens, _ = self.project()
        doc = empty_document()
        doc['loadouts']['20061'] = {'add': [{'id': '012345abcdef', 'source': '20067:0:0', 'turret': 0, 'stock': 4}], 'remove': ['0:0']}
        self.catalogue.validate_loadout(20061, doc['loadouts']['20061'], g)
        result, _ = preview_document(self.catalogue, g, names, doc)
        weapons = self.catalogue.weapons(result, 20061, tokens)
        self.assertEqual(len(weapons), 1)
        ammo = result.read(weapons[0]['ammo_id'])
        self.assertEqual(ammo['TempsEntreDeuxTirs'], 8.5)
        self.assertEqual(ammo['PorteeMaximale'], 169000)
        self.assertNotEqual(weapons[0]['ammo_id'], 88703)
        self.assertEqual(len(self.catalogue.weapons(g, 20061, tokens)), 1)

    def test_weapon_limits_and_validation(self):
        g, names, _, _, _ = self.project()
        for values in [{'hp': float('nan')}, {'price': -1}, {'packs': 1.5}, {'ecm': 20}]:
            with self.assertRaises(EditError):
                self.catalogue.validate(20067, values, g, names)
        with self.assertRaises(EditError):
            self.catalogue.validate_loadout(20067, {'add': [], 'remove': ['9:9']}, g)

    def test_weapon_and_projectile_edits_are_isolated(self):
        g, names, _, tokens, _ = self.project()
        doc = empty_document()
        doc['loadouts']['20067'] = {'add': [], 'remove': [], 'edit': {'0:0': {
            'weapon': {'land_range': 3000, 'accuracy': 90, 'rate': 20},
            'ammo': {'initial_speed': 123456, 'blast_radius': 80}}}}
        result, _ = preview_document(self.catalogue, g, names, doc)
        w = self.catalogue.weapons(result, 20067, tokens)
        self.assertAlmostEqual(w[0]['rate'], 20)
        self.assertEqual((w[0]['land_range'], w[0]['accuracy'], w[0]['ammo_values']['blast_radius']), (3000, 90, 80))
        self.assertEqual(w[0]['ammo_values']['initial_speed'], 123456)
        self.assertEqual(w[1]['accuracy'], 80)
        self.assertEqual(g.read(88703)['PorteeMaximale'], 195000)

    def test_guided_missile_motion_is_cloned(self):
        donor = next(d for d in self.catalogue.donors() if d['weapon_subclass'] == '空射反坦克导弹')
        uid, key = donor['source_id'], f"{donor['turret']}:{donor['mount']}"
        g, names, _, tokens, _ = self.project()
        before = next(w for w in self.catalogue.weapons(g, uid, tokens) if w['key'] == key)
        motion = target_object(g, before['ammo_id'], 'motion')
        old = copy.deepcopy(g.read(motion))
        doc = empty_document()
        doc['loadouts'][str(uid)] = {'add': [], 'remove': [], 'edit': {key: {'weapon': {}, 'ammo': {'acceleration': 1234567, 'max_speed': 7654321}}}}
        result, _ = preview_document(self.catalogue, g, names, doc)
        w = next(w for w in self.catalogue.weapons(result, uid, tokens) if w['key'] == key)
        self.assertEqual(w['ammo_values']['acceleration'], 1234567)
        self.assertNotEqual(target_object(result, w['ammo_id'], 'motion'), motion)
        self.assertEqual(g.read(motion), old)

    def test_library_round_trip_rebind_and_copy(self):
        root = DEV / 'build/editor/tests'
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            p = Project(Path(tmp) / 'library.json')
            d = p.detail(20067)
            body = dict(unit=20067, mount='0:0', revision=p.version, name='Library Cannon',
                        values={k:v for k,v in d['values'].items() if v is not None},
                        loadout={'add': [], 'remove': [], 'edit': {'0:0': {'weapon': {'land_range': 3333, 'accuracy': 91}, 'ammo': {'initial_speed': 99999, 'blast_radius': 45, 'damage_type':'HEAT'}}}})
            weapon = p.save_resource('weapons', body)
            self.assertFalse(p.doc['units'])
            self.assertFalse(p.doc['loadouts'])
            self.assertEqual(p.resources('weapons', 'Library Cannon')['rows'][0]['key'], weapon['key'])
            body.update(revision=p.version, name='Library Shell')
            ammo = p.save_resource('ammo', body)
            self.assertEqual(p.resources('ammo', 'Library Shell')['total'], 1)
            # Reuse both snapshots on another unit, then save/reload.
            d = p.detail(20061)
            loadout = {'add': [{'id':'abcdef123456', 'source':weapon['key'], 'turret':0, 'stock':3}],
                       'remove': [], 'edit': {'0:0': {'weapon': {}, 'ammo': {}, 'ammo_source': ammo['key']}}}
            saved = p.save(20061, dict(revision=p.version, values={}, loadout=loadout))
            weapons = saved['detail']['weapons']
            self.assertEqual(weapons[0]['ammo_label'], 'Library Shell')
            self.assertEqual((weapons[0]['land_range'], weapons[1]['land_range']), (3333,3333))
            self.assertEqual(weapons[1]['name'], 'Library Cannon')
            self.assertEqual(weapons[1]['damage_type'], 'HEAT')
            again = Project(p.path)
            self.assertEqual(again.detail(20061)['weapons'][1]['ammo_values']['initial_speed'],99999)
            self.assertEqual(len(library_labels(again.doc)), 2)
            # Editing the rebound instance leaves the library and copied mount intact.
            loadout['edit']['0:0']['ammo']['blast_radius'] = 99
            preview = again.preview(20061,dict(values={},loadout=loadout))['weapons']
            self.assertEqual((preview[0]['ammo_values']['blast_radius'],preview[1]['ammo_values']['blast_radius']), (99,45))

    def test_weapon_validation_and_indirect_search(self):
        g, names, _, _, _ = self.project()
        for edit in [{'weapon': {'accuracy': 101}}, {'ammo': {'acceleration': float('nan')}}, {'ammo_source':'retail:9999999'}]:
            with self.assertRaises(EditError):
                self.catalogue.validate_loadout(20067, {'edit': {'0:0':edit}}, g)
        doc = empty_document()
        doc['loadouts']['20067'] = {'edit': {'0:0':{'ammo':{'acceleration':10}}}}
        with self.assertRaises(EditError):
            preview_document(self.catalogue,g,names,doc)
        donor = next(x for x in self.catalogue.donors() if x['name']=='M39')
        self.assertIn('散布',donor['precision'])
        self.assertIsNotNone(donor['primary_damage'])

    def test_target_channels_and_damage_family(self):
        donor = next(x for x in self.catalogue.donors() if x['name']=='AGM-114A Hellfire')
        uid,key=donor['source_id'],f"{donor['turret']}:{donor['mount']}"
        g,names,_,tokens,_=self.project()
        doc=empty_document()
        edit={'weapon':{},'ammo':{'target_helo':True,'helo':2100,'target_ground':False,'damage_type':'KE'}}
        doc['loadouts'][str(uid)]={'add':[],'remove':[],'edit':{key:edit}}
        self.catalogue.validate_loadout(uid,doc['loadouts'][str(uid)],g)
        result,_=preview_document(self.catalogue,g,names,doc)
        w=next(x for x in self.catalogue.weapons(result,uid,tokens) if x['key']==key)
        self.assertEqual((w['helo'],w['land_range'],w['damage_type'],w['ap']), (2100,0,'KE',26))
        self.assertEqual(result.read(w['ammo_id'])['Arme'],30)
        self.assertNotIn('PorteeMaximaleTBA',g.read(donor['ammo_id']))
        edit['ammo'].update(damage_type='HEAT',penetration=23)
        result,_=preview_document(self.catalogue,g,names,doc)
        w=next(x for x in self.catalogue.weapons(result,uid,tokens) if x['key']==key)
        self.assertEqual((result.read(w['ammo_id'])['Arme'],w['ap']), (57,23))
        edit['ammo'].update(damage_type='HE')
        result,_=preview_document(self.catalogue,g,names,doc)
        self.assertIsNone(next(x for x in self.catalogue.weapons(result,uid,tokens) if x['key']==key)['ap'])
        edit['ammo']={'target_air':True}
        with self.assertRaises(EditError):
            preview_document(self.catalogue,g,names,doc)

    def test_save_reload_and_external_revision_conflict(self):
        root = DEV / 'build/editor/tests'
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            p = Project(Path(tmp) / 'project.json')
            body = {'revision': p.version, 'values': {'price': 225, 'name': 'ZTZ-100 TEST'}, 'loadout': {'add': [], 'remove': ['0:2']}}
            result = p.save(20067, body)
            self.assertEqual(result['detail']['values']['price'], 225)
            self.assertEqual([w['key'] for w in result['detail']['weapons']], ['0:0', '0:1', '1:0'])
            self.assertEqual(Project(p.path).detail(20067)['name'], 'ZTZ-100 TEST')
            with self.assertRaises(EditError):
                p.save(20067, body)

    def test_publication_rolls_back_locked_controller(self):
        root = DEV / 'build/editor/tests'
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            tmp = Path(tmp)
            release, package, archive = tmp/'release', tmp/'package', tmp/'archive'
            release.mkdir(); package.mkdir()
            for name in ['NDF_Win.delta', 'RDController.exe', 'manifest.xml']:
                (release/name).write_text('old '+name)
                (package/name).write_text('new '+name)
            real_replace = os.replace
            def replace(src, dest):
                if Path(dest).name == 'RDController.exe':
                    raise PermissionError('controller is open')
                return real_replace(src, dest)
            with patch('server.os.replace', side_effect=replace):
                with self.assertRaises(PermissionError):
                    publish_package(package, release, archive)
            for name in ['NDF_Win.delta', 'RDController.exe', 'manifest.xml']:
                self.assertEqual((release/name).read_text(), 'old '+name)
            self.assertFalse(list(release.glob('*.new')))
            publish_package(package, release, tmp/'archive-next')
            self.assertEqual((release/'manifest.xml').read_text(), 'new manifest.xml')


if __name__ == '__main__':
    unittest.main(verbosity=2)
