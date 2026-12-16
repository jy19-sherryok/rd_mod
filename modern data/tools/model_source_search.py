"""只读公开模型目录检索；保存元数据，不下载模型。"""
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
import json
import urllib.parse
import urllib.request
import time

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'model_audit';OUT.mkdir(exist_ok=True)

TERMS='''ZTZ-100|ZTZ-99|ZTZ-96|ZTQ-15|ZTL-11|ZTD-05|ZBD-04|ZBD-05|ZBD-03|ZBL-09|ZSL-92|ZSD-89|PLZ-05|PLZ-05B|PLL-09|PLZ-89|PLL-05|PLZ-07|PHL-16|PHL-03|PHL-11|HQ-9|HQ-16|HQ-12|HQ-6|HQ-17|HQ-7|PGZ-09|PGZ-04|Z-10|Z-19|Z-20|Z-8|Mi-171|J-20|J-11|J-10|Su-35|J-16|J-15|H-6|GJ-11|WZ-8|WZ-7|JARI|Sharp Claw|Type 055|Type 052D|Type 052C|Type 054B|Type 054A|Type 056|ZBD-100|VN20|ZSL-10|Dongfeng Mengshi|AFT-10|AFT-09|AFT-8|PCL-181|PCL-161|PCL-171|PPZ-10|PCP-001|PHZ-89|HQ-16FE|HQ-11|Z-21|J-35|J-36|J-50|DF-17|CJ-1000|CJ-100|625E|KJ-500|KJ-3000|KJ-600|Y-9|Z-18|KQ-200|BZK-005|CH-802|CH-901|AG600|EQ2102|MV3 truck|SX2190|SX2300|M1A2|M2 Bradley|Stryker|M1117|JLTV|M-ATV|M109A7|M109A6|M270|HIMARS|Patriot|NASAMS|Avenger|M-SHORAD|C-RAM|AH-64E|AH-1Z|AH-6|UH-60|UH-1Y|UH-72|CH-47|CH-53K|F-22|F-35|F-15EX|F-15SE|F-16|F-18|EA-18G|A-10|AC-130|B-21|B-2|B-1B|B-52|MQ-9|MQ-1C|RQ-4|XQ-58|Sea Hunter|Ripsaw|Arleigh Burke|Zumwalt|Constellation frigate|LCS Freedom|LCS Independence|M1E3|AbramsX|Griffin 120|XM30|AMPV|ACV|MaxxPro|M1200 Armored Knight|M7 BFIST|M1064|NMESIS|Enduring Shield|V-22|F-47|YFQ-42|YFQ-44|Mark VI|Riverine Command Boat|LCAC|LCU 1700|FMTV|HEMTT|MTVR|M992|LVSR|HC-130|MH-60 DAP|HH-60W|OA-1K|EA-37B|RC-135|E-11A|E-7|E-2D|LRHW|MRC Typhon|MH-60R|P-8|MQ-4C|RQ-20|ScanEagle|Switchblade 300|Switchblade 600|TLS-BCT|MAFFS|PL-10|PL-15|PL-17|AIM-260|JAGM|CM-502KG|HJ-12|HJ-10|AKD-10|NSM|YJ-18|YJ-83|YJ-91|AGM-88|FPV drone'''.split('|')

TERMS += '''F47|Boeing F47|B21 Raider|XQ58 Valkyrie|WZ8|WZ7 Soaring Dragon|GJ11|Sharp Sword UAV|ZBD05|ZBD03|ZLC2000|ZSD89|Type 89 APC|ZSL10|VN20 IFV|CSK181|Mengshi|PCL181|PCL161|PCL171|PLZ07|PHL16|AR3 MLRS|HQ16|LY80|HQ12|KS1A|PGZ04|Type 95 SPAA|KJ500|KJ600|KJ3000|Shaanxi Y9|Z18 helicopter|BZK005|CH802|CH901|AVIC AG600|EQ 2102|FAW MV3|FQ44 Fury|YFQ44|YFQ42|Gambit drone|RQ20 Puma|Scan Eagle|Switchblade600|AMPV M1283|M1287|ACV amphibious|CH53K|UH72|EC145|H145 helicopter|HC130|HH60W|OA1K Sky Warden|Air Tractor AT802|Gulfstream G550|E11A|Global 6000|RC135 Rivet Joint|M1 E3|Griffin tank|Griffin 120mm|NMESIS launcher|IFPC Enduring|M992 artillery|Oshkosh LVSR|Mark VI boat|CB90|LCU1700|PL15|HJ12|AKD10|CM502|JAGM AGM179|YJ83|YJ18|NSM missile'''.split('|')

def search(term):
    url='https://api.sketchfab.com/v3/search?'+urllib.parse.urlencode(dict(type='models',q=term,downloadable='true',count=5))
    for attempt in range(3):
        try:
            request=urllib.request.Request(url,headers={'User-Agent':'Model-source-audit/1.0'})
            with urllib.request.urlopen(request,timeout=25) as response:body=json.load(response)
            results=[{k:m.get(k) for k in ['uid','name','viewerUrl','isDownloadable','license','publishedAt','vertexCount','faceCount']} for m in body.get('results',[])]
            return dict(query=term,url=url,results=results,status='ok')
        except Exception as error:
            if attempt<2:time.sleep(1+attempt)
            else:return dict(query=term,url=url,results=[],status='error',error=str(error))

def main():
    target=OUT/'sketchfab_search.json'
    old=json.loads(target.read_text(encoding='utf-8')) if target.exists() else {'queries':[]}
    known={r['query']:r for r in old['queries'] if r['status']=='ok'}
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures={pool.submit(search,t):t for t in TERMS if t not in known}
        for future in as_completed(futures):
            row=future.result();known[row['query']]=row
    rows=[known[t] for t in TERMS]
    target.write_text(json.dumps({'checked_date':'2026-12-11','provider':'Sketchfab public API; downloadable=true','queries':rows},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for r in rows:print(r['query']+' => '+(' | '.join(m['name'] for m in r['results']) or r['status']+': NONE'))

if __name__=='__main__':main()
