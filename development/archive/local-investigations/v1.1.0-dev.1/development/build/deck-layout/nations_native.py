import pefile,re,struct
p=pefile.PE(r'D:/SteamLibrary/steamapps/common/Wargame Red Dragon/WarGame3.exe');im=p.get_memory_mapped_image();base=p.OPTIONAL_HEADER.ImageBase
for m in re.finditer(rb'[ -~]{3,180}\x00',im):
 s=m.group()[:-1].decode()
 if s in ('RUS','URSS','DC_URSS','DC_ALL_NB','ECountry','ECoalition') or any(x in s for x in ('MotherCountry','MapFactionToCountry','CountriesPACT','CountryName','ECountry','ECoalition','TCountry','TCountries')):
  refs=[hex(base+x.start()) for x in re.finditer(re.escape(struct.pack('<I',base+m.start())),im)]
  print(hex(base+m.start()),s,'refs',refs[:40])
