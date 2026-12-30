"""Exercise the shipped reader with synthetic ESAV files, without opening the UI or Steam."""
from pathlib import Path
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_campaign_check as build


def words(*values):
    return struct.pack('<' + 'I' * len(values), *values)


def name(text):
    return words(len(text)) + text


def fixture(flags, *, wrong_type=False):
    guid = bytes.fromhex('52d5efb98b94491b9e65980973db1b04')

    def entry(key, values):
        return (words(26) + key + words(17, len(values)) +
                b''.join(words(2 if wrong_type else 1) + bytes([v]) for v in values))

    # An unrelated field contains the exact byte pattern for a completed campaign.
    decoy = entry(guid, [1]) + b'\xab' * 5
    obj = words(0, 0, 8, len(decoy)) + decoy
    if flags is not None:
        obj += words(1, 18, 1 + int(flags != 'absent')) + entry(bytes(16), [1])
        if flags != 'absent':
            obj += entry(guid, flags)
    obj += words(2, 17, 1, 9, 0xaaaaaaaa, 5, 0xabababab)
    sections = {
        b'OBJE': obj,
        b'CLAS': name(b'TPlayerProfileRTTIWargame'),
        b'PROP': b''.join(name(n) + words(0) for n in
                          (b'Text', b'SucceededStrategicCampaign', b'Other')),
    }
    data = b''
    toc = b'TOC0' + words(len(sections))
    for tag, body in sections.items():
        toc += struct.pack('<8sQQ', tag, 40 + len(data), len(body))
        data += body
    header = b'EUG0' + words(0) + b'CNDF' + words(128, 40 + len(data), 0, 40, 0)
    data += toc
    zip_ = zlib.compressobj()
    member = (header + words(40 + len(data), 0, len(data)) +
              zip_.compress(data) + zip_.flush(zlib.Z_SYNC_FLUSH))
    return b'ESAV' + struct.pack('>II', 1, 16 + len(member)) + words(len(member)) + member


@unittest.skipUnless(os.name == 'nt', 'Windows .NET Framework')
class CampaignProgressTest(unittest.TestCase):
    def test_reader(self):
        cases = {
            'complete': fixture([1]),
            'nonzero': fixture([2, 0]),
            'zero': fixture([0]),
            'second_only': fixture([0, 1]),
            'empty': fixture([]),
            'other_pack': fixture('absent'),
            'default': fixture(None),
            'corrupt': fixture([1])[:-1],
            'type': fixture([1], wrong_type=True),
        }
        build.BUILD.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=build.BUILD) as folder, patch.object(build, 'OUT', Path(folder)):
            exe = build.progress_check()
            for key, buf in cases.items():
                (exe.parent / (key + '.sample')).write_bytes(buf)
            script = r"""
$ErrorActionPreference='Stop'
$assembly=[Reflection.Assembly]::LoadFile((Resolve-Path 'Check-UB-Progress.exe').Path)
$check=$assembly.GetType('CampaignProgress').GetMethod('Check',[Reflection.BindingFlags]'Static,NonPublic')
foreach ($file in Get-ChildItem -Filter '*.sample' -File | Sort-Object Name) {
    $data=[IO.File]::ReadAllBytes($file.FullName)
    try { $result=$check.Invoke($null,(,$data)) }
    catch { $result='UNKNOWN' }
    Write-Output ($file.BaseName+'='+$result)
}
"""
            result = subprocess.check_output(
                ['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script],
                cwd=folder, text=True)
            expected = dict.fromkeys(cases, 'False')
            expected.update(nonzero='True', complete='True', corrupt='UNKNOWN', type='UNKNOWN')
            self.assertEqual(dict(line.split('=') for line in result.splitlines()), expected)


if __name__ == '__main__':
    unittest.main()
