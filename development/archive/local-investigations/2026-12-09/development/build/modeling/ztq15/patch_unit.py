"""Convert the cloned M8 AGS unit into the Chinese ZTQ-15."""

from pathlib import Path

path = Path(r'development/build/modeling/toolkit-workspace/mods/ztz99a_chi/source/units/XJU9_ZTQ15_CHI.unit.wsd')
text = path.read_text(encoding='utf8')

text = text.replace('@showroom "OTAN"', '@showroom "PACT"', 1)
text = text.replace("MotherCountry : t07 = 'US'", "MotherCountry : t07 = 'CHI'", 1)
text = text.replace('Nationalite : t02 = 2', 'Nationalite : t02 = 1', 1)
text = text.replace('$/UI/Components/CommonTexture_MotherCountryFlag_US',
                    '$/UI/Components/CommonTexture_MotherCountryFlag_CHI', 1)
text = text.replace('NameInMenuToken : t1d = tok e94daf3a935c0000',
                    'NameInMenuToken : t1d = tok 9a7c150000000001', 1)

# Drop the cloned US deck memberships; the Chinese deck is selected by country.
lines = [line for line in text.split('\n') if not line.startswith('@membership ')]
text = '\n'.join(lines)
path.write_text(text, encoding='utf8')
print('patched ZTQ-15 unit header')
