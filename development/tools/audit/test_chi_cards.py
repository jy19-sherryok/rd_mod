import json
import struct
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from chi_cards import (appearance_status, check, current_model_checks, evidence, independent_models,
                       index_checks, model_evidence, model_history, slot_summary)


class SpawnCheck(unittest.TestCase):
    def test_rotary_body_count(self):
        data = json.loads((Path(__file__).resolve().parents[2]/'mod/china_cards.json').read_bytes())
        cards = [c for c in data['cards'] if c.get('rotary')]
        self.assertEqual(len(cards),16)
        self.assertEqual(len(independent_models(cards)),10)
        self.assertTrue(all(appearance_status(s).startswith('自建直升机') for s in cards))
        # Transport and supply entries share bodies but use different tabs.
        self.assertEqual(len({c['platform'] for c in cards}),12)
        for key in ('Z8L','Z20H'):
            self.assertEqual(sum(c['rotary']==key for c in cards),2)

    def test_aircraft_rows_keep_loadout_ids(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime'))
        try:
            from weapon_targets.china import loadout_rows, FIGHTERS, SUPPORT_AIR
        finally:
            sys.path.pop(0)
        data = json.loads((Path(__file__).resolve().parents[2]/'mod/china_cards.json').read_bytes())['cards']
        planes = [dict(s,domain='air',role='AIR',branch='AIR') for s in data if s.get('air')]
        batch = [s for s in planes if s.get('mesh') in (*FIGHTERS,*SUPPORT_AIR)]
        self.assertEqual(len(independent_models(batch)),20)
        self.assertTrue(all(appearance_status(s).startswith('自建机体') for s in batch))
        j16 = [s['id'] for s in sorted(planes,key=lambda s:s['price']) if s.get('mesh')=='J16']
        self.assertEqual(len(j16),7)
        self.assertIn(j16,loadout_rows(planes))
        examples = [dict(id=str(i),domain='heli',branch='HEL',role='HEL',platform='Z') for i in range(6)]
        examples[1].update(branch='NAV')
        examples[2].update(platform='ZA')
        examples[3].update(domain='ground')
        examples[4].update(role='FPV')
        self.assertEqual(loadout_rows(examples),[['0','5']])

    def test_row_sort_and_aa_classification(self):
        from unittest.mock import patch
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime'))
        try:
            from weapon_targets import card_rows
            from weapon_targets.china import loadout_rows
        finally:
            sys.path.pop(0)
        cards = [dict(id=name, name=name, platform=name, domain='heli', branch=tab,
                      role='HEL_ATK', price=price)
                 for name,tab,price in [('Z-20 AT','HEL',95),('Z-20 LOG','LOG',35),
                                        ('Z-20','HEL',25),('Z-20 AA','HEL',90)]]
        self.assertEqual(loadout_rows(cards), [['Z-20','Z-20 AA','Z-20 AT']])
        class DB:
            def read(self, uid):
                return dict(Factory=13, ProductionPrice=[{1:80,2:90,3:30,4:70,5:60,6:40}[uid]])
        def ammo(db,uid):
            a = dict(PorteeMaximaleHA=1, PorteeMaximaleTBA=int(uid!=4), Guidance=int(uid in (1,4,5)))
            if uid in (1,2,3,4):
                a['MissileDescriptor']={'ref':100}
            return [a]
        report = dict(china=dict(cards=[dict(unit=i,role='SHORAD') for i in range(1,7)]))
        with patch.object(card_rows,'weapons',ammo), patch.object(card_rows,'LOG',{}):
            self.assertEqual(card_rows.plan(DB(),report),dict(
                sam_helo=[3,2,1],sam_plane=[4],radar_gun=[5],ir_gun=[6]))

    def test_extra_station_gets_own_visibility_flag(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime'))
        try:
            from weapon_targets.china import store_visual
        finally:
            sys.path.pop(0)
        db = {1:dict(WeaponIndex=3,MissileIndex=1,Depiction={'ref':2}),
              2:dict(Selector={'ref':3}),3:dict(PhysicalProperty='tourelle3_missile_1')}

        class Mock:
            read = staticmethod(db.__getitem__)

        def own(i,part,**changes):
            db[part] = dict(db[i],**changes)
            return {'ref':part}

        for group,n in ((3,1),(3,5),(2,1)):
            ref = store_visual(Mock,own,1,group,n)
            entry = db[ref['ref']]
            selector = db[entry['Depiction']['ref']]['Selector']
            self.assertEqual(db[selector['ref']]['PhysicalProperty'],f'tourelle{group}_missile_{n}')
        self.assertEqual(db[3]['PhysicalProperty'],'tourelle3_missile_1')

    def test_closed_inventory_and_external_mounts(self):
        path = sys.path[:]
        try:
            sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime'))
            from weapon_targets.china import check_carriage
        finally:
            sys.path[:] = path

        def ref(n):
            return {'ref':n}

        class MockDB:
            def cls(self, i):
                return 'TModuleSelector'

            def read(self, i):
                return rows[i]

        rows = {1:dict(Default=ref(2)),2:dict(Connoisseur=ref(3)),
                3:dict(MeshDescriptor=ref(20),WeaponInfos=[ref(4)]),
                4:dict(WeaponIndex=1,Count=2),5:dict(Default=ref(6)),
                6:dict(Connoisseur=ref(7)),7:dict(MeshDescriptor=ref(20),WeaponInfos=[ref(4)]),
                8:dict(MeshDescriptor=ref(21)),
                9:dict(MissileCarriageConnoisseur=ref(3),Missiles=[ref(10),ref(11)]),
                10:dict(WeaponIndex=1,MissileIndex=1),11:dict(WeaponIndex=1,MissileIndex=2)}
        db = MockDB()
        mods = dict(MissileCarriage=ref(1))
        art = dict(DepictionAlternatives=[ref(8)])
        check_carriage(db,mods,art,b'',original=ref(5))
        rows[3]['MeshDescriptor'] = ref(21)
        with self.assertRaises(AssertionError):
            check_carriage(db,mods,art,b'',original=ref(5))
        art['SubDepictionGenerators'] = [ref(9)]
        check_carriage(db,mods,art,b'AA_1_1 AA_1_2')
        for invalid in (b'AA_1_1',b'AA_1_1_geometry AA_1_2'):
            with self.assertRaises(AssertionError):
                check_carriage(db,mods,art,invalid)
        rows[11]['MissileIndex'] = 1
        with self.assertRaises(AssertionError):
            check_carriage(db,mods,art,b'AA_1_1 AA_1_2')

    def test_mixed_batch_display_and_count(self):
        specs = json.loads((Path(__file__).resolve().parents[2]/'mod/china_cards.json').read_bytes())['cards']
        # The legacy list's offsets shifted when retired cards were removed.
        bodies = {'HQ9B','HQ9','HQ16B','HQ16A','HQ17','S400C','S300C','HQ16FE','HQ6A',
                  'HQ7B','PGZ04','HQ12','DF17','CJ1K','EWV'}
        ground = [s for s in specs if s.get('vehicle') in bodies]
        wings = [s for s in specs if s.get('mesh') in {'J36','JXDS','GJ11','WZ8','WZ7'}]
        self.assertEqual(len(wings),16)
        self.assertEqual(len(independent_models(ground+wings)),20)
        self.assertEqual(len({s['vehicle'] for s in ground}),15)
        for spec in wings:
            self.assertEqual(appearance_status(spec),f"自建机体 {spec['mesh']} 与独立 LG{spec['mesh']}")
        self.assertEqual({c['mesh'] for c in wings},{'J36','JXDS','GJ11','WZ8','WZ7'})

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
            revised = dict(report,ndf_sha256='new')
            self.assertEqual(model_history(Path(tmp),revised)['0'][0],'a')
            cards[0]['unit'] += 100
            self.assertNotIn('0',model_history(Path(tmp),revised))
            cards[0]['unit'] -= 100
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
