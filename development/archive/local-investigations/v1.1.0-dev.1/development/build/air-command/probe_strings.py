exec(open('development/build/air-command/probe_data.py').read().split('for name in a.entries:')[0])
from build_data import dictionary
import pefile,struct
for path in (p.parents[3]/'Data/WarGame/PC/116084/130278/ZZ_Win.dat',p.parents[3]/'Data/WarGame/PC/48574/ZZ_Win.dat'):
 loc=Edat(path)
 for n in loc.entries:
  if '\\dev\\' not in n or not n.endswith('.dic'):continue
  for t,txt in dictionary(loc.get(n)).items():
   s=txt.decode('utf-16le',errors='replace')
   if re.search(r'(air(port|craft|plane|field)|plane).*(full|limit|maximum|slot|space|nine|9)|(full|maximum|limit).*(air(port|craft|plane|field)|plane)',s,re.I):
    print(n,t.hex(),ascii(s))
pe=pefile.PE(str(p.parents[3]/'WarGame3.exe'));im=pe.get_memory_mapped_image();base=pe.OPTIONAL_HEADER.ImageBase
for m in re.finditer(rb'[ -~]{5,120}\x00',im):
 s=m.group()[:-1].decode()
 if re.search(r'Airport|AirPlane|Airplane|Aeroport',s) and not s.startswith('.?AV?'):
  if s.startswith('.?A') and not any(v in s for v in ('Menu@','Logic','TeamAirport')):continue
  refs=[hex(base+x.start()) for x in re.finditer(re.escape(struct.pack('<I',base+m.start())),im)]
  print(hex(base+m.start()),s,refs[:15])
