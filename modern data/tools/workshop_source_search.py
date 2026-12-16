"""只读Steam工坊搜索结果的公开元数据，不订阅、不下载工坊资产。"""
from concurrent.futures import ThreadPoolExecutor,as_completed
import html
import json
from pathlib import Path
import re
import urllib.parse
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
TARGET=ROOT/'model_audit/workshop_search.json'
QUERIES={
1286220:'J-20|J-35|J-36|J-50|F-47|YFQ-42|YFQ-44|FQ-44|GJ-11|WZ-8|WZ-7|BZK-005|KJ-600|KJ-3000|AG600|Z-18|Z-20|JARI|Sharp Claw|Type 054B|Type 056|F-15SE|B-21|XQ-58|Sea Hunter|P-8|MQ-4C|E-7|EA-37B|E-11A|RC-135|OA-1K|ScanEagle|RQ-20|Switchblade|Mark VI|Riverine|LCU|Constellation|Modern US Navy|US Naval Aviation|Modern PLAN|Modern PLAAF|Y-8/Y-9|CH-901'.split('|'),
1611600:'ZBD-03|ZBD-05|ZSD-89|PLZ-07|PLL-09|PHL-16|PHL-11|PCL-181|PCL-161|PCL-171|HQ-16|HQ-12|HQ-6|HQ-11|625E|VN20|AFT-09|AMPV|XM30|M1E3|Griffin|NMESIS|Enduring Shield|M992|LVSR|TLS|LRHW|Typhon|Death Or Dishonor|A World in Flames'.split('|')}

def search(app,term):
    url='https://steamcommunity.com/workshop/browse/?'+urllib.parse.urlencode(dict(appid=app,searchtext=term,browsesort='textsearch',section='items'))
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=30) as response:s=response.read().decode('utf-8')
        for _ in range(4):s=s.replace('\\"','"')
        rows=[];seen=set()
        for m in re.finditer(r'"publishedfileid"\s*:\s*"(\d+)"(.*?)(?="publishedfileid"|$)',s,re.S):
            body=m[2];title=re.search(r'"title"\s*:\s*"([^"]+)"',body)
            if not title or m[1] in seen:continue
            seen.add(m[1]);description=re.search(r'"short_description"\s*:\s*"([^"]*)"',body)
            rows.append(dict(id=m[1],title=html.unescape(title[1]),url='https://steamcommunity.com/sharedfiles/filedetails/?id='+m[1],description=html.unescape(description[1][:600]) if description else ''))
        return dict(appid=app,query=term,url=url,status='ok',results=rows[:30])
    except Exception as error:return dict(appid=app,query=term,url=url,status='error',error=str(error),results=[])

def main():
    previous=json.loads(TARGET.read_text(encoding='utf-8')) if TARGET.exists() else {'queries':[]}
    known={(r['appid'],r['query']):r for r in previous['queries'] if r['status']=='ok'}
    jobs=[(a,t) for a,terms in QUERIES.items() for t in terms]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for f in as_completed([pool.submit(search,a,t) for a,t in jobs if (a,t) not in known]):
            row=f.result();known[row['appid'],row['query']]=row
    rows=[known[j] for j in jobs]
    TARGET.write_text(json.dumps({'checked_date':'2026-12-11','queries':rows},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for r in rows:print(str(r['appid'])+' '+r['query']+' => '+' | '.join(x['title'] for x in r['results'][:4]))

if __name__=='__main__':main()
