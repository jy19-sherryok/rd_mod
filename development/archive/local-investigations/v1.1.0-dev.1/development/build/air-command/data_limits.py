exec(open('development/build/air-command/probe_data.py').read().split('for name in a.entries:')[0])
d=Editor(a.get(MEMBER)).db
for n,c in d.p:
 if re.search(r'(Max|Limit|Capacity|Nombre|Number|Nb).*(Unit|Plane|Company|Companies|Air)|(?:Plane|Air|Airport).*(Max|Limit|Number|Nb|Capacity)',n,re.I):print(n,d.c[c])
for i in range(len(d.o)):
 cls=d.cls(i)
 if not re.search(r'Global|Game.*(Param|Const)|Param.*Game|Rule',cls,re.I):continue
 try:r=d.read(i)
 except ValueError:continue
 matches={k:v for k,v in r.items() if v==9 or re.search('Plane|Air|Max.*Unit|Limit',k,re.I)}
 if matches:print(i,cls,matches)
