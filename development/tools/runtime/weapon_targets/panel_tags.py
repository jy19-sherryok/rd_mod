"""Private strings for the native weapon trait cells and their hover text."""
from airborne_ew.build_data import token


TRAITS = {
    'LINK': ('Data link', 'This weapon shares targeting information through a data link.'),
    'TGS': ('Terminal guidance', 'If the target is lost, the munition can search once for a new target.'),
}


def keys(tag):
    return [token('weapon-panel/'+tag+'/'+part) for part in ('tag','title','hint')]


def labels():
    return {key:text.encode('utf-16le') for tag,help_text in TRAITS.items()
            for key,text in zip(keys(tag),(tag,*help_text),strict=True)}


def header():
    return ['inline constexpr std::uint64_t panel_'+tag.lower()+'[3]={'+
            ','.join(hex(int.from_bytes(k,'little'))+'ULL' for k in keys(tag))+'};'
            for tag in TRAITS]
