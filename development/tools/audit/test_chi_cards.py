import json
import struct
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from chi_cards import (check, current_model_checks, evidence, independent_models,
                       index_checks, model_evidence, slot_summary)


class SpawnCheck(unittest.TestCase):
    def test_model_guid_next_to_object_separator(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'controller'))
        try:
            from ndf_objects import scan_objects, ambiguous_split
        finally:
            sys.path.pop(0)
        # Include class 171 because a shifted class-zero header also reads as 171.
        def u(n):
            return struct.pack('<I',n)
        for suffix,second in [(1,171),(1,0),(4,0),(0,171)]:
            guid = bytes(16-suffix)+b'\xab'*suffix
            objects = [u(0)+u(0)+u(26)+guid, u(second)]
            data = b''.join(record+b'\xab'*4 for record in objects)
            parts = data.split(b'\xab'*4)[:-1]
            self.assertEqual(len(parts)!=2 or ambiguous_split(parts,172,1),suffix>0)
            self.assertEqual(scan_objects(data,2,172,1),(objects,[0,32]))

    def test_model_batch_is_by_body(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)/'chi-vehicle-evidence3'
            folder.mkdir()
            cards = [dict(id=str(i),unit=i,source='u'+str(i),name='n'+str(i),
                          vehicle='v'+str(i),serializer_id=300+i) for i in range(20)]
            report=dict(ndf_sha256='a',china=dict(cards=cards))
            (folder/'representatives.json').write_text(json.dumps(list(range(300,320))))
            sample = dict(tick=1,entities=[dict(self.unit,object=i,name='Unit_RD_u'+str(i)) for i in range(20)])
            (folder/'chi-live-a.json').write_text(json.dumps(dict(ndf_sha256='a',samples=[sample])))
            (folder/'report.json').write_text(json.dumps(report))
            self.assertEqual(len(model_evidence(folder)),20)
            self.assertFalse(current_model_checks(Path(tmp),report))
            (folder/'verification.txt').touch()
            cards.append(dict(cards[0],id='extra',serializer_id=320,unit=20))
            (folder/'report.json').write_text(json.dumps(report))
            confirmed = current_model_checks(Path(tmp),report)
            self.assertEqual(len(confirmed),20)
            self.assertNotIn('extra',confirmed)
            self.assertFalse(current_model_checks(Path(tmp),dict(report,ndf_sha256='old')))
            cards.pop()
            cards[-1]['vehicle']=cards[0]['vehicle']
            (folder/'report.json').write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError,'20 distinct'):
                model_evidence(folder)

    def test_model_count_ignores_variants_and_showroom_parts(self):
        cards = [dict(name='J-20',mesh='J20R'),dict(name='J-20A',mesh='J20R'),
                 dict(name='J-10',mesh='J10',gear='GEAR10'),dict(name='Truck',truck='MV3'),
                 dict(name='FPV',armory_only=True,mesh='Display'),dict(name='Infantry'),
                 dict(name='PLZ-05',vehicle='PLZ05'),dict(name='PLZ-05 SMK',vehicle='PLZ05')]
        self.assertEqual(independent_models(cards),{'J20R':['J-20','J-20A'],'MV3':['Truck'],
                                                    'PLZ05':['PLZ-05','PLZ-05 SMK']})

    card = dict(id='L_a', unit=123, source='CHI_L_A', serializer_id=101, name='A')
    unit = dict(object=123, name='Unit_RD_CHI_L_A', position=[1.,2.,3.], hp=5.)

    def test_deduplicate(self):
        s = dict(tick=1, entities=[self.unit,self.unit])
        self.assertEqual(check([self.card],[('a',s),('b',s)]),[('a',1,101,'A',5.)])

    def test_not_spawned(self):
        for patch in (dict(object=9),dict(name='transport'),dict(hp=0),dict(hp=float('nan')),
                      dict(position=None),dict(position=[0,0,0]),dict(position=[0,0,float('inf')])):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                check([self.card],[('a',dict(tick=1,entities=[dict(self.unit,**patch)]))])

    def test_no_tick(self):
        with self.assertRaises(ValueError):
            check([self.card],[('a',dict(tick=0,entities=[self.unit]))])

    def test_partial_batch(self):
        other = dict(self.card,unit=12,id='L_b')
        with self.assertRaisesRegex(ValueError,'L_b'):
            check([self.card,other],[('a',dict(tick=1,entities=[self.unit]))])

    def test_capture_index(self):
        rows = [self.card, dict(self.card,id='b',serializer_id=102)]
        seen = [('z',11,102,'B',3.), ('a',4,101,'A',1.)]
        self.assertEqual(index_checks(rows,seen), {'L_a':('a',4,1.),'b':('z',11,3.)})
        with self.assertRaises(ValueError):
            index_checks(rows,[seen[0],seen[0]])

    def test_archive_fingerprint(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/'report.json').write_text(json.dumps(dict(ndf_sha256='a',china=dict(cards=[self.card]))))
            sample = dict(tick=1,entities=[self.unit])
            record = folder/'chi-live-example.json'
            record.write_text(json.dumps(dict(ndf_sha256='b',samples=[sample])))
            with self.assertRaisesRegex(ValueError,'Wrong NDF'):
                evidence(folder,1)
            record.write_text(json.dumps(dict(ndf_sha256='a',samples=[sample])))
            self.assertEqual(len(evidence(folder,1)[2]),1)

    def test_shared_pool_and_hidden_mount(self):
        lang = {b'A':'Card'.encode('utf-16le')}
        db = {1:dict(MountedWeaponDescriptorList=[dict(ref=i) for i in [2,2,3,4]]),
              2:dict(Ammunition=dict(ref=5)),
              3:dict(Ammunition=dict(ref=5),SalvoStockIndex=1,SalvoStockIndex_ForInterface=0),
              4:dict(Ammunition=dict(ref=5),SalvoStockIndex=2,SalvoStockIndex_ForInterface=-1),
              5:dict(Name='41',AffichageMunitionParSalve=4)}
        manager = dict(TurretDescriptorList=[dict(ref=1)],Salves=[2,1,3])
        self.assertEqual(slot_summary(manager, db.__getitem__, lang),
                         ('#0 Card ×8 / #1 Card ×4','#2 Card ×12'))
        self.assertEqual(slot_summary({}, db.__getitem__, lang), ('',''))
        db[3]['SalvoStockIndex'] = -1
        with self.assertRaises(ValueError):
            slot_summary(manager, db.__getitem__, lang)


if __name__=='__main__':
    unittest.main()
