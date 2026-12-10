exec(open('development/build/air-command/probe_data.py').read().split('for name in a.entries:')[0])
for name in a.entries:
 if not re.search(r'gdconstanteoriginal|gameplay\\(services|world)|ia\\commonsingleton|logicmanagers',name):continue
 d=Editor(a.get(name)).db
 print(name,'classes',len(d.c),'objects',len(d.o))
 print('FIELDS',[(n,d.c[c]) for n,c in d.p if re.search(r'Air|Aero|Plane|Avion|Squad|Max.*(Count|Number|Pack|Unit)|Limit',n,re.I)])
 for i in range(len(d.o)):
  try:r=d.read(i)
  except (ValueError,IndexError,AssertionError):continue
  hits={k:v for k,v in r.items() if type(v) in (int,float) and v==9}
  if hits:print(i,d.cls(i),hits)
