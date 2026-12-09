"""Record checked candidate hashes after the native build, without installation."""
import json
from build_data import ROOT, digest

STAGE = ROOT/'development/build/missile'


def source_hashes():
    paths = []
    for folder in ('missile', 'fpv', 'smoke_self'):
        for path in (ROOT/'development/tools/runtime'/folder).iterdir():
            if path.suffix in ('.h', '.cpp', '.py', '.cmd'):
                paths.append(path)
    paths += [ROOT/'development/build/fpv/data/fpv_data.h', STAGE/'data/missile_data.h']
    return {str(p.relative_to(ROOT)):digest(p) for p in sorted(paths)}


def seal():
    report = json.loads((STAGE/'data/report.json').read_text(encoding='utf8'))
    manifest = {'ndf_sha256':digest(STAGE/'data/NDF_Win.dat'),
                'runtime_sha256':digest(STAGE/'runtime/smoke_capture.wrgp.dll'),
                'report_sha256':digest(STAGE/'data/report.json'), 'source_hashes':source_hashes()}
    assert manifest['ndf_sha256'] == report['ndf_sha256']
    (STAGE/'candidate.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    print('HJ-9 candidate sealed: NDF, runtime, report and source hashes')


if __name__ == '__main__':
    seal()
