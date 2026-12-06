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
        self.assertEqual(len(self.catalogue.weapons(g, 20067, tokens)), 5)
        self.assertEqual(names[20061], 'DF-17')
        perry = self.catalogue.weapons(g, 20275, tokens)
        self.assertEqual((perry[0]['ground'], perry[1]['ground'], perry[1]['ap']), (3150, 8750, 80))
        self.assertEqual(len(perry), 4)
        smoke = next(w for w in self.catalogue.weapons(g, 20067, tokens) if w['smoke'])
        self.assertEqual(smoke['ground'], 17.5)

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

    def test_save_reload_and_external_revision_conflict(self):
        root = DEV / 'build/editor/tests'
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            p = Project(Path(tmp) / 'project.json')
            body = {'revision': p.version, 'values': {'price': 225, 'name': 'ZTZ-100 TEST'}, 'loadout': {'add': [], 'remove': ['0:3']}}
            result = p.save(20067, body)
            self.assertEqual(result['detail']['values']['price'], 225)
            self.assertEqual(len(result['detail']['weapons']), 4)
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
