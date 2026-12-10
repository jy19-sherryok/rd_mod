from pathlib import Path
import re,struct,json,pefile,capstone
pe=pefile.PE(r'D:/SteamLibrary/steamapps/common/Wargame Red Dragon/WarGame3.exe')
data=pe.get_memory_mapped_image();base=pe.OPTIONAL_HEADER.ImageBase
def refs(addr):return [hex(base+m.start()) for m in re.finditer(re.escape(struct.pack('<I',addr)),data)]
rows=[]
for m in re.finditer(rb'[ -~]{3,250}\x00',data):
 s=m.group()[:-1].decode()
 if re.search(r'Factory|ShowRoomDeckSerializer|CategoryRecon|CategoryInfantry|UnitCategory|Categories|Categorie|RECON|Reco|Recon|Infanterie',s) and 'Property' not in s and 'TextureFactory' not in s and 'SurfaceFactory' not in s:
  rows.append({'string':s,'address':hex(base+m.start()),'refs':refs(base+m.start())})
Path(__file__).with_name('native.json').write_text(json.dumps(rows,indent=2))
print(json.dumps([r for r in rows if not r['string'].startswith('.?')],indent=2))
