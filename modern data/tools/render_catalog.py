"""从独立名录生成Markdown。不依赖旧数值CSV，不产生游戏数据。"""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
LABELS={'LOG':'后勤与指挥','INF':'步兵','TNK':'坦克与突击炮','VHC':'车辆与无人系统','SUP':'支援','AA':'防空','HEL':'直升机','AIR':'空军','NAV':'海军','REC':'侦察','AIRBORNE':'空降'}


def main():
    data=json.loads((ROOT/'data/catalog_2030.json').read_text(encoding='utf-8'))
    lines=['# 2030 七方装备名录','','[台海战役索引](../compaign/story/README.md) 含编制、主表和模型缺口。⌖ 表示对地侦察≥Very Good。','',
           '| 国家 | 规划主表 | 备选 | 完整名录 |','|---|---:|---:|---:|']
    for code,nation in data['nations'].items():
        subset=[u for u in data['units'] if u['country']==code];main_rows=[u for u in subset if u['planning_roster']]
        lines.append(f'| [{nation["name"]}](rosters/{code}.md) | {len(main_rows)} | {len(subset)-len(main_rows)} | {len(subset)} |')
        out=[f'# {nation["name"]}：2030装备名录','',f'规划主表{len(main_rows)}，完整候选{len(subset)}。新条目可按编号在 Brainstorm 查询。','',
             '⌖ 表示对地侦察达到 Very Good。美国和台军的编制关联用于剧本选角。','']
        for branch,label in LABELS.items():
            if not any(u['branch']==branch for u in subset):continue
            out += [f'## {label}','','| 平台/角色 | 类别 | 平台类型 | 位置 | prototype | 说明 |','|---|---|---|---|---|---|']
            for u in subset:
                if u['branch']!=branch:continue
                note='；'.join(u.get('mechanism_tags',[])) or u.get('airframe_notes') or '；'.join(u.get('role_options',[]))
                campaign=u.get('campaign',{})
                if code in ('US','TW'):
                    note=' · '.join(filter(None,(campaign['formation'],campaign['role'],campaign['model'],campaign['donor'])))
                if code=='CHI':note='、'.join(u['live_names'])
                prefix=campaign.get('code','')+' ' if campaign else ''
                out.append(f'| {prefix}{u.get("display_name",u["name"])} | {u["class"]} | {u["domain"]} | {"主表" if u["planning_roster"] else "备选"} | {str(u["prototype"]).lower()} | {note} |')
            out.append('')
        (ROOT/'rosters'/f'{code}.md').write_text('\n'.join(out),encoding='utf-8')
    lines += ['','机器名录：[catalog_2030.json](data/catalog_2030.json)。无NDF或加载器写入。','',
              '原版规模参考来自本地131544审计：中国103、美国174、俄罗斯206。新增三方按一个国家约170–200条规划；数值与强度不由名录数量直接决定。','']
    (ROOT/'ROSTER_2030.md').write_text('\n'.join(lines),encoding='utf-8')

if __name__=='__main__':main()
