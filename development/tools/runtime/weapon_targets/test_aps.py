"""Regression: appearance maps have variable-length list keys."""
import struct
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from weapon_targets.aps import APSEditor


class AppearanceEncoding(unittest.TestCase):
    def test_mixed_event_key_lengths_preserve_reference_type(self):
        e=APSEditor.__new__(APSEditor);e.strings=['old','event','new','tir','1']
        pack=lambda *v:struct.pack('<'+'I'*len(v),*v)
        template=pack(18,1,17,2,7,0,7,1,9,0xaaaaaaaa,166)
        result=e.encode(template,[[['new','tir','1'],{'import':166}],[['old'],{'import':167}]])
        expected=pack(18,2,17,3,7,2,7,3,7,4,9,0xaaaaaaaa,166,
                      17,1,7,0,9,0xaaaaaaaa,167)
        self.assertEqual(result,expected)
        self.assertEqual(e.strings,['old','event','new','tir','1'])


if __name__=='__main__':unittest.main()
