"""Local game-data regression; no installed files or user profiles are written."""
import json
import unittest
from pathlib import Path
import build


class SpecialRecipeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state=build.STAGE/'deployment.json'
        if not state.is_file():raise unittest.SkipTest('Local SPECIAL checkpoint required')
        ledger=json.loads(state.read_text())
        record=ledger.get('files',{}).get(str(build.NDF),{})
        baseline=Path(record.get('backup') or '')
        if not baseline.is_file():raise unittest.SkipTest('Local baseline archive required')
        cls.editor=build.Editor(build.Edat(baseline).get(build.MEMBER))
        cls.manager,cls.serializer,cls.units=build.recipe(cls.editor)
        packed,cls.after=cls.editor.finish()
        cls.packed=build.export_units(packed,cls.units)

    def test_all_five_transports_are_private_and_remapped(self):
        e,after=self.editor,self.after
        self.assertEqual(len(self.units),7)
        copies={row['source']:row['unit'] for row in self.units}
        old_module=dict(e.db.read(build.DONORS[0])['Modules'])['Transportable']['ref']
        new_module=dict(after.read(copies[build.DONORS[0]])['Modules'])['Transportable']['ref']
        self.assertNotEqual(old_module,new_module)
        old=e.db.read(old_module)['TransportListAvailableForSpawn']
        new=after.read(new_module)['TransportListAvailableForSpawn']
        self.assertEqual(len(new),5)
        self.assertEqual(new,[e.ref(copies[row['ref']]) for row in old])
        for row in self.units:
            self.assertEqual(after.read(row['unit'])['Factory'],14)
            self.assertEqual(after.o[row['source']],e.db.o[row['source']])

    def test_existing_serial_ids_and_catalog_entries_preserved(self):
        old=self.editor.db.read(self.serializer)['PactUnitIds']
        new=self.after.read(self.serializer)['PactUnitIds']
        self.assertEqual(new[:len(old)],old)
        self.assertEqual(new[len(old):],[[row['serializer_id'],self.editor.ref(row['unit'])] for row in self.units])
        self.assertEqual(len({row['serializer_id'] for row in self.units}),7)
        catalog=next(i for i in range(len(self.editor.db.o)) if self.editor.db.cls(i)=='TAllUnits')
        old=self.editor.db.read(catalog)['PlayableUnits']
        self.assertEqual(self.after.read(catalog)['PlayableUnits'],old+[self.editor.ref(row['unit']) for row in self.units])

    def test_export_registration_does_not_change_object_data(self):
        readback=build.Editor(self.packed).db
        self.assertEqual(readback.o,self.after.o)


if __name__=='__main__':unittest.main()
