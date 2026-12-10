exec(open('development/build/air-command/probe_data.py').read().split('for name in a.entries:')[0])
d=Editor(a.get(MEMBER)).db
for i in range(len(d.o)):
 if d.cls(i)!='TUniteAuSolDescriptor':continue
 r=d.read(i)
 if r.get('Factory') not in (7,12):continue
 modules=dict(r['Modules'])
 if r.get('Factory')==12 and any('Aeroport' in x or 'Airplane' in x for x in modules):
  print(i,r.get('AliasName'),r.get('Factory'),r.get('MotherCountry'),r.get('NameInMenuToken'),r.get('UnitTypeTokens'),[(n,v) for n,v in modules.items() if any(s in n for s in ('Aeroport','Airplane','Company'))])
