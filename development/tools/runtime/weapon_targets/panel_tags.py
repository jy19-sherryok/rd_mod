"""Private strings for the native weapon trait cells and their hover text."""
from airborne_ew.build_data import token


TRAITS = {
    'LINK': ('Data link', 'The munition provides vision to your team in flight or at the point of impact.'),
    'TGS': ('Terminal guidance', 'The munition can search its target area and attack a target on its own.'),
}


def keys(tag):
    return [token('weapon-panel/'+tag+'/'+part) for part in ('tag','title','hint')]


def labels():
    return {key:text.encode('utf-16le') for tag,help_text in TRAITS.items()
            for key,text in zip(keys(tag),(tag,*help_text),strict=True)}


def capabilities(db, report):
    """Resolve display traits from the final projectile, leaving simulation bits intact."""
    pcl = report['china'].get('pcl', {})
    profiles = {p['ammo'] for p in report['china']['link_air']}
    result = {}
    for row in report['ammo_tags']['ammo']:
        flags = set(row['tags'])
        if not flags.intersection({'OWN_VISION', 'AUTO_ACQUIRE', 'TGS'}):
            continue
        aid = row['id']
        impact = aid in pcl.get('link', ())
        observer = pcl['observer'] if impact else row.get('entity')
        modules = dict(db.read(observer)['Modules']) if observer is not None else {}
        eye = {'ScannerConfiguration', 'Scanner'} <= modules.keys() and (impact or 'Visibility' in modules)
        # Ground seekers and loitering rounds wait for observer registration
        # before the first search. Full Salvo can use team contacts directly.
        waits = aid in profiles or row.get('name') == 'LINK' or 'LOITERING' in flags
        link = 'OWN_VISION' in flags and eye
        tgs = bool(flags.intersection({'AUTO_ACQUIRE', 'TGS'})) and (not waits or eye)
        if link or tgs:
            result[aid] = (link, tgs)
    return result


def header(db, report):
    lines = ['inline constexpr std::uint64_t panel_'+tag.lower()+'[3]={'+
             ','.join(hex(int.from_bytes(k,'little'))+'ULL' for k in keys(tag))+'};'
             for tag in TRAITS]
    rows = capabilities(db, report)
    lines += ['struct PanelTraits {Guid guid;bool link,tgs;};',
              f'inline constexpr std::array<PanelTraits,{len(rows)}> panel_traits{{{{']
    for aid in sorted(rows, key=lambda i: db.read(i)['DescriptorId']):
        guid = ','.join(map(str, bytes.fromhex(db.read(aid)['DescriptorId'])))
        link, tgs = rows[aid]
        lines.append('PanelTraits{{{'+guid+'}},'+str(int(link))+','+str(int(tgs))+'},')
    return lines + ['}};']
