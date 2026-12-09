"""The fixture was exported by retail 131544 after saving the SPECIAL deck."""
import base64
import unittest
from deck_code import decode


class DeckCodeTests(unittest.TestCase):
    def test_real_export_preserves_independent_transport_ids(self):
        result=decode('@SN8Ak9p7ye0+Ah3L2w==')
        self.assertEqual(result,dict(faction=1,country=4,coalition=13,
            specialization=7,era=2,cards=[
                dict(veterancy=2,unit=986,transport=990),
                dict(veterancy=2,unit=986,transport=992),
                dict(veterancy=1,unit=119),
                dict(veterancy=1,unit=987)]))

    def test_unpadded_export(self):
        self.assertEqual(decode('@SN8Ak9p7ye0+Ah3L2w'),decode('@SN8Ak9p7ye0+Ah3L2w=='))

    def test_truncated_record(self):
        with self.assertRaisesRegex(ValueError,'Truncated'):
            decode('@SN8Ak9p7')

    def test_nonzero_padding(self):
        payload=base64.b64decode('SN8Ak9p7ye0+Ah3L2w==')+b'\x01'
        with self.assertRaisesRegex(ValueError,'padding'):
            decode('@'+base64.b64encode(payload).decode())

    def test_invalid_input(self):
        for code in ('SN8Ak9p7','@???','@'):
            with self.subTest(code=code),self.assertRaises(ValueError):decode(code)


if __name__=='__main__':unittest.main()
