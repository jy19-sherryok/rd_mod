"""Build an offline, read-only atlas of the current campaign's tactical layouts."""

import base64
from io import BytesIO
import json
import math
from pathlib import Path

import numpy as np
import shapely as sh

import battle_preview as preview
import battle_surface
import entry_roads
import project
import tactical as t


def _terrain(m, size):
    # Use the same surface tiles and water levels as the campaign previews.
    w, h = (size * (1100 / max(size))).round().astype(int)
    image = battle_surface.overview(m["id"], int(w), int(h))
    out = BytesIO()
    image.save(out, format="WEBP", quality=86)
    return "data:image/webp;base64," + base64.b64encode(out.getvalue()).decode("ascii")


def _bearing(v):
    return math.degrees(math.atan2(v[0], -v[1])) % 360


def _zone(plan, z, zones, images):
    battle = z["battle"]
    m = t.maps()[battle["map"]]
    size = np.asarray(t.dimensions(m["root"]))
    if m["root"] not in images:
        images[m["root"]] = _terrain(m, size)
    spawns = entry_roads.exported(battle)
    cores = project.alamo_priorities(battle)
    priority = sorted(cores, key=cores.get)
    links = project.battle_links(plan, z["id"])
    origins = [s["xy"] for s in spawns if s["kind"] == "alamo"]
    centre = np.mean(origins, axis=0) if origins else None
    areas = []
    count = 0
    for a in battle["areas"]:
        items = [s for s in spawns if s["area"] == a["id"]]
        ring = a["polygon"]
        row = dict(name=a["name"], ring=ring, points=a["points"], arrows=[], markers=[])
        if a["id"] in cores:
            row["code"] = f"A{priority.index(a['id']) + 1}"
            row["name"] = "中央防区"
        elif a["link"]:
            count += 1
            n, other = links[a["link"]]
            link = plan["links"][n - 1]
            row.update(
                code=f"S{count}",
                name=preview.sector(zones[other]["name"]),
                other=other,
                road=n,
                swim=project.amphibious_edge(link),
            )
        else:
            row["code"] = f"P{len(areas) + 1}"
        for s in items:
            if s["kind"] in ("alamo", "start"):
                row["at"] = s["xy"]
            elif s["kind"] in project.CORRIDORS:
                tail = s.get("tail")
                if tail is None:
                    pos = np.array(s["xy"]) * size / 10000
                    tail = t.entry_tail(dict(Position=pos, Rotation=math.radians(s["angle"])), size)
                row["arrows"].append([s["kind"], tail, s["xy"]])
            else:
                row["markers"].append([s["kind"], s["xy"]])
        if "at" not in row:
            row["at"] = sh.maximum_inscribed_circle(sh.Polygon(ring), tolerance=5).coords[0]
        if "other" in row and centre is not None:
            link = plan["links"][row["road"] - 1]
            actual = _bearing((np.asarray(row["at"]) - centre) * size)
            desired = _bearing(np.subtract(link["xy"], z["center"]))
            row.update(actual=actual, desired=desired, delta=abs((actual - desired + 180) % 360 - 180))
        areas.append(row)
    polys = [sh.Polygon(a["ring"]) for a in areas]
    bounds = sh.union_all(polys).bounds
    coverage = 100 * (bounds[2] - bounds[0]) * (bounds[3] - bounds[1]) / 1e8
    return dict(
        id=z["id"],
        name=preview.sector(z["name"]),
        raw=z["name"],
        map=m.get("title") or m["path"],
        root=m["root"],
        kind=m["terrain"],
        ratio=size[0] / size[1],
        coverage=coverage,
        bounds=bounds,
        cores=len(cores),
        start=count,
        center=centre.tolist() if centre is not None else None,
        areas=areas,
    )


def render(plan, output_dir):
    """Return the path of a standalone report without changing the editor project."""
    images = {}
    zones = {z["id"]: z for z in plan["zones"]}
    records = [_zone(plan, z, zones, images) for z in zones.values() if z.get("battle")]
    by_id = {z["id"]: z["root"] for z in records}
    duplicate = [e for e in plan["links"] if e["a"] in by_id and by_id[e["a"]] == by_id.get(e["b"])]
    payload = json.dumps(
        dict(zones=records, images=images, duplicate=duplicate),
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )
    output = Path(output_dir) / "regional-atlas.html"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(HTML.replace("__ATLAS__", payload.replace("<", r"\u003c")), encoding="utf-8")
    return output


HTML = r"""<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>未竟之事 · 战区图册</title>
<style>
:root{color-scheme:dark;--line:#2c424b;--muted:#9cb1b6;--teal:#7be2c6;--amber:#ffd182;--violet:#d3baff;--blue:#70d9ff}
*{box-sizing:border-box}
body{margin:0;background:#0c171d;color:#e5eff0;font:14px/1.5 "Microsoft YaHei UI","PingFang SC",sans-serif;font-variant-numeric:tabular-nums}
button,input,select{font:inherit;color:inherit;background:#142832;border:1px solid var(--line);border-radius:6px;padding:6px 10px}
button,select,label{cursor:pointer}button:hover,button:focus-visible,select:focus-visible,input:focus{border-color:var(--teal);outline:none}
button:hover{background:#1f3c45}h1,h2,h3,p{margin:0}h1{font-size:20px;letter-spacing:2px}h2{font-size:26px}h3{font-size:15px}
header,.flex,.title,.toolbar,.key,.nav,.row,.line{display:flex;align-items:center;gap:9px}
header{padding:15px 23px;background:#11212a;border-bottom:1px solid var(--line);justify-content:space-between}
.tag{color:var(--teal);letter-spacing:2px;font-size:12px}small,.sub,.key,summary,p{color:var(--muted);font-size:12px}
#stats{display:flex;gap:24px;align-items:center}.stat b{font-size:18px;margin-right:6px}.stat{color:var(--muted)}.stat b{color:#eef4f5}
body{height:100dvh;display:flex;flex-direction:column}main{flex:1;display:grid;grid-template-columns:228px minmax(0,1fr) 306px;min-height:0}
aside,section{min-height:0;min-width:0}aside{padding:16px;background:#0f1e26}aside:first-child{border-right:1px solid var(--line);display:flex;flex-direction:column;gap:10px}
aside:last-child{overflow:auto;border-left:1px solid var(--line)}
*{scrollbar-color:#405d65 transparent;scrollbar-width:thin}
#zones{overflow:auto;min-height:0;padding-right:4px}.nav{border-color:transparent;width:100%;background:none;text-align:left;padding:8px 7px}
.nav.active{background:#193b3d;color:var(--teal);border-color:#38665f}
.nav i{font:12px monospace;color:var(--muted)}.nav span{margin-left:auto;color:var(--muted);font-size:11px}.nav:hover{background:#18323c}
section{display:flex;flex-direction:column;padding:17px 18px 12px;gap:12px}.title{justify-content:space-between;flex-wrap:wrap}
#place{line-height:1.35}#subtitle{margin-top:3px}.toolbar,.key,.flex{flex-wrap:wrap}
.toolbar{gap:6px}.toolbar button{font-size:13px}.toolbar label{font-size:12px;color:#cedde0;display:inline-flex;align-items:center}
input[type="checkbox"]{accent-color:var(--teal)}
#map{width:100%;height:100%;display:block;touch-action:none;cursor:grab}
#map:active{cursor:grabbing}
#stage{position:relative;flex:1;min-height:180px;overflow:hidden;border:1px solid var(--line);border-radius:9px;background-color:#071319;background-image:linear-gradient(#17283280 1px,transparent 1px),linear-gradient(90deg,#17283280 1px,transparent 1px);background-size:32px 32px}
svg text{font:700 13px "Segoe UI",sans-serif;pointer-events:none;text-anchor:middle;dominant-baseline:central}
svg [data-id]{cursor:pointer}.key{gap:14px}.key b{font-size:13px}.hint{margin-left:auto}.sub{line-height:1.7}
#peers{display:flex;align-items:center;gap:6px;flex-wrap:wrap}#peers button{padding:3px 7px;font-size:12px}
#rows{margin:12px 0}.row{width:100%;padding:10px 8px;border-radius:6px;border:1px solid var(--line);margin-bottom:6px;text-align:left;background:#122630}
.row strong{font-size:15px}.row div{flex:1}.row .badge{font:700 13px monospace;border:1px solid;border-radius:5px;padding:4px;width:32px;text-align:center}
.row.active{background:#203a41;border-color:var(--teal)}.line{justify-content:space-between;flex-wrap:wrap;gap:4px}
.kind{display:inline-block;padding:0 5px;font-size:12px;margin-right:3px;border:1px solid;border-radius:4px}
.ground{color:var(--amber)}.air{color:var(--violet)}.sea{color:var(--blue)}.teal{color:var(--teal)}
#summary{margin-top:7px}#more button{width:100%;color:var(--teal)}details{margin-top:14px;border-top:1px solid var(--line);padding-top:10px}
summary{cursor:pointer;font-size:13px}details p{margin-top:8px}
@media(max-width:1180px){main{grid-template-columns:190px minmax(0,1fr) 278px}aside,section{padding:12px}#stats{gap:12px}.hint{display:none}}
@media(max-width:930px){body{height:auto}header{flex-wrap:wrap}main{display:block}aside:first-child{display:grid;grid-template-columns:1fr 1fr}#zones{display:flex;grid-column:1/-1;gap:4px;overflow:auto;max-height:90px}.nav{width:auto;flex-shrink:0}.nav i,.nav span{display:none}#stage{height:56vh;flex:auto}#stats{flex-wrap:wrap}.title{gap:5px}h2{font-size:21px}}
</style>
<header>
<div class="flex"><h1>未竟之事</h1><span class="tag">战区图册</span></div>
<div id="stats"></div>
</header>
<main>
<aside>
<input type="search" id="search" placeholder="搜索地名或底图" aria-label="搜索战区">
<select id="filter" aria-label="筛选战区">
<option value="">全部战区</option><option value="amphibious">海陆两栖底图</option>
<option value="land">陆战底图</option><option value="sea">海战底图</option>
<option value="multi">多个中央防区</option><option value="shared">重复使用的底图</option>
<option value="conflict">相邻同底图</option>
</select><div id="zones"></div>
</aside>
<section>
<div class="title">
<div><h2 id="place"></h2><div id="subtitle" class="sub"></div></div>
<div class="flex"><button id="prev">‹ 上一处</button><button id="next">下一处 ›</button></div>
</div>
<div id="stage"><svg id="map" xmlns="http://www.w3.org/2000/svg" aria-label="战术底图和战役区划"></svg></div>
<div class="toolbar">
<button id="fit">全图</button><button id="focus">区划范围</button><button id="minus">−</button><button id="plus">＋</button>
<label><input id="arrows" type="checkbox" checked>增援箭头</label><label><input id="rays" type="checkbox">战略方向</label>
<label><input id="units" type="checkbox">指挥与补给</label>
</div>
<div class="key">
<b class="teal">S 通路</b><b class="air">A 核心</b><b class="ground">陆</b><b class="sea">海</b><b class="air">空</b>
<span class="hint">滚轮缩放 · 拖动平移 · 双击复位</span>
</div>
<div id="peers"></div>
</section>
<aside><h3>区域与通路</h3><div class="sub" id="summary"></div>
<div id="rows"></div><div id="more"></div>
<details><summary>图例与计算方法</summary>
<p>图册为离线快照。S 编号仅供图上查找，A 编号按中央优先级排序，P 为普通区域。增援箭头从圆点出发，区内尖端决定归属。黄色为陆路、蓝色为海路、紫色为空中。指与补分别代表初始指挥单位和补给基地。</p>
<p>方位角以上方为 0°，顺时针递增。战略方向从地块中心指向通路坐标，战术方向从所有 A 点的平均位置指向 S 点。偏差为两者的最小夹角，按实际地图长宽比计算。箭头朝向不参与偏差计算。</p>
<p>区划范围取所有区域外接矩形占整张底图的比例。相邻同底图按全部战略直连通路统计，每对地块只计一次。</p>
</details></aside>
</main>
<script type="application/json" id="data">__ATLAS__</script>
<script>
"use strict";
const $=id=>document.getElementById(id);
const {zones,images,duplicate}=JSON.parse($("data").textContent);
const colors={ground:"#ffd182",sea:"#70d9ff",air:"#d3baff",s:"#7be2c6",p:"#f1f3ea"};
const tags={ground:"陆",air:"空",sea:"海",land:"陆战",amphibious:"两栖"};
const esc=s=>String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const same=z=>zones.filter(v=>v.root===z.root && v!==z);
const conflicts=new Set(duplicate.flatMap(v=>[v.a,v.b]));
const accent=a=>a.code[0]==="A"?colors.air:a.code[0]==="P"?colors.p:colors.s;
const sum=k=>zones.reduce((n,z)=>n+z[k],0);
const title=a=>a.swim?"向"+a.name+"方向（两栖）":a.name;
const stats=[[zones.length,"战区"],[Object.keys(images).length,"底图"],[sum("start"),"通路入口"],[sum("cores"),"中央防区"],[duplicate.length,"相邻同图"]];
$("stats").innerHTML=stats.map(([n,k])=>'<span class="stat"><b>'+n+'</b>'+k+'</span>').join("");
let z,selection=-1,zoom=1,dx=0,dy=0,drag=null,visible=[];
const map=$("map"), stage=$("stage");
function filter(){
  const query=$("search").value.trim().toLowerCase(),kind=$("filter").value;
  visible=zones.filter(v=>[v.name,v.map,v.raw,v.root].join(" ").toLowerCase().includes(query) &&
      (!kind||kind===v.kind||kind==="multi"&&v.cores>1||kind==="shared"&&same(v).length||kind==="conflict"&&conflicts.has(v.id)));
  $("zones").innerHTML=visible.map(v=>'<button class="nav'+(v===z?' active':'')+'" data-zone="'+esc(v.id)+'"><i>'+
    String(zones.indexOf(v)+1).padStart(2,"0")+'</i>'+esc(v.name)+'<span>'+(v.cores>1?v.cores+" 核":v.kind==="sea"?"海战":tags[v.kind])+'</span></button>').join("")||
    '<p>没有匹配的战区</p>';
  $("prev").disabled=$("next").disabled=!visible.length;
}
function show(id){
  z=zones.find(v=>v.id===id)||zones[0];
  selection=-1;
  if(!visible.includes(z)) $("search").value=$("filter").value="";
  filter();
  const active=document.querySelector(".nav.active");
  if(active)active.scrollIntoView({block:"nearest",inline:"nearest"});
  $("place").textContent=z.name;
  $("subtitle").textContent=z.map+"　/　"+(z.kind==="sea"?"海战":tags[z.kind])+"底图　/　区划范围 "+z.coverage.toFixed(1)+"%";
  $("summary").textContent=z.areas.length+" 区　"+z.cores+" 个核心　"+z.start+" 处通路入口";
  $("peers").innerHTML='<small>同底图</small>'+ (same(z).map(v=>'<button data-zone="'+esc(v.id)+'">'+esc(v.name)+'</button>').join("")||"<small>仅此战区</small>");
  $("rows").innerHTML=z.areas.map((a,i)=>{
    const kinds=[...new Set(a.arrows.map(p=>p[0]))].map(k=>'<span class="kind '+k+'">'+tags[k]+'</span>').join("");
    const body=a.delta==null?"":'<div class="sub">战略 '+angle(a.desired)+'　战术 '+angle(a.actual)+'　偏差 '+a.delta.toFixed(1)+'°</div>';
    return '<button class="row" data-id="'+i+'"><span class="badge" style="color:'+accent(a)+'">'+a.code+'</span><div><div class="line"><strong>'+esc(title(a))+
      '</strong><small>+'+a.points+'</small></div><div class="line"><span>'+kinds+'</span><small>'+(a.road?'Link_'+a.road:'')+'</small></div>'+body+'</div></button>';
  }).join("");
  $("rows").parentElement.scrollTop=0;
  $("more").innerHTML="";
  $("filter").querySelector("option").textContent="全部战区 · "+zones.length;
  fit();
}
function angle(a){return Math.round(a)%360+"°"}
function frame(){
  const w=stage.clientWidth,h=stage.clientHeight;
  const k=Math.max(.01,Math.min((w-18)/z.ratio,h-18))*zoom;
  const a=k*z.ratio,b=k,x=w/2+dx-a/2,y=h/2+dy-b/2;
  return {a,b,x,y,screen:([u,v])=>[x+u*a/10000,y+v*b/10000]};
}
function fit(bounds){
  zoom=1;dx=dy=0;
  if(bounds){
    const [x,y,w,h]=bounds,f=frame();
    zoom=Math.max(1,Math.min(8,.84*stage.clientWidth*10000/((w-x)*f.a),.84*stage.clientHeight*10000/((h-y)*f.b)));
    dx=(.5-(x+w)/20000)*f.a*zoom;
    dy=(.5-(y+h)/20000)*f.b*zoom;
  }
  draw();
}
function scale(f,x=0,y=0){
  const old=zoom;
  zoom=Math.max(1,Math.min(10,old*f));
  dx=zoom===1?0:x+(dx-x)*zoom/old;
  dy=zoom===1?0:y+(dy-y)*zoom/old;
  draw();
}
function highlight(i,scroll=true){
  selection=selection===i?-1:i;
  const a=z.areas[selection];
  for(const row of $("rows").children)row.classList.toggle("active",+row.dataset.id===selection);
  if(a && scroll)$("rows").children[i].scrollIntoView({block:"nearest"});
  $("more").innerHTML=a&&a.other?'<button data-zone="'+esc(a.other)+'">查看 '+esc(a.name)+' →</button>':"";
  draw();
}
function line(p,q,color,width,attr=""){
  return '<path d="M'+p+'L'+q+'" stroke="'+color+'" stroke-width="'+width+'" fill="none" '+attr+'/>';
}
function dot(p,r,color,txt){
  return '<g transform="translate('+p+')"><circle r="'+r+'" fill="#0a1c23" stroke="'+color+'" stroke-width="2"/>'+
    '<text fill="'+color+'">'+txt+'</text></g>';
}
function arrow(p,q,color){
  let heading=Math.atan2(q[1]-p[1],q[0]-p[0])*180/Math.PI;
  return line(p,q,"#0c171e",5)+line(p,q,color,2.8)+
     '<circle cx="'+p[0]+'" cy="'+p[1]+'" r="4" stroke="'+color+'" fill="#081821" stroke-width="2"/>'+
     '<path transform="translate('+q+') rotate('+heading+')" d="M0 0L-12 -6L-10 0L-12 6Z" stroke="#0c171e" fill="'+color+'"/>';
}
function draw(){
  const {a,b,x,y,screen}=frame();
  let html='<image x="'+x+'" y="'+y+'" width="'+a+'" height="'+b+'" preserveAspectRatio="none" href="'+images[z.root]+'" opacity=".87"/>';
  const overlays=[],symbols=[],guides=[];
  for(const [i,ar] of z.areas.entries()){
    const c=accent(ar),at=screen(ar.at),active=i===selection;
    const open='<g data-id="'+i+'"><title>'+esc(title(ar))+'　+'+ar.points+'</title>';
    html+=open+'<polygon points="'+ar.ring.map(screen).join(" ")+'" fill="'+c+'" fill-opacity="'+(active?.4:.14)+'" stroke="'+
      (active?"white":c)+'" stroke-width="'+(active?3:1.7)+'"/></g>';
    if(ar.desired!=null&&($("rays").checked || active)){
      const org=screen(z.center),len=Math.hypot(at[0]-org[0],at[1]-org[1]);
      const r=ar.desired*Math.PI/180,target=[org[0]+len*Math.sin(r),org[1]-len*Math.cos(r)];
      guides.push(line(org,target,"#fff",1.6,'stroke-dasharray="6 4"')+
        '<circle cx="'+target[0]+'" cy="'+target[1]+'" r="4" fill="white"/>'+line(org,at,c,1.5));
    }
    let arrows="",marks="";
    if($("arrows").checked)for(const [k,start,end] of ar.arrows)arrows+=arrow(screen(start),screen(end),colors[k]);
    if($("units").checked)for(const [k,xy] of ar.markers)marks+=dot(screen(xy),10,colors.p,k==="command"?"指":"补");
    overlays.push(open+arrows+marks+"</g>");
    symbols.push(open+dot(at,active?16:13,active?"white":c,ar.code)+"</g>");
  }
  map.innerHTML=html+'<g pointer-events="none">'+guides.join("")+"</g>"+overlays.join("")+symbols.join("");
}
function pick(step){
  if(visible.length)show(visible[(visible.indexOf(z)+step+visible.length)%visible.length].id);
}
$("prev").onclick=()=>pick(-1); $("next").onclick=()=>pick(1);
for(const id of ["rays","arrows","units"])$(id).onchange=draw;
$("fit").onclick=()=>fit();$("focus").onclick=()=>fit(z.bounds);
$("minus").onclick=()=>scale(1/1.35);$("plus").onclick=()=>scale(1.35);
$("search").oninput=filter; $("filter").onchange=filter;
document.addEventListener("click",e=>{
  const item=e.target.closest("[data-zone]");
  if(item)show(item.dataset.zone);
  const row=e.target.closest(".row");
  if(row)highlight(+row.dataset.id,false);
});
map.onpointerdown=e=>{
  if(e.button!==0)return;
  drag={x:e.clientX,y:e.clientY,dx,dy,target:e.target.closest("[data-id]")};
  map.setPointerCapture(e.pointerId);
};
map.onpointermove=e=>{
  if(!drag)return;
  const x=e.clientX-drag.x,y=e.clientY-drag.y;
  if(!drag.moved && Math.hypot(x,y)<4)return;
  drag.moved=true;dx=drag.dx+x;dy=drag.dy+y;draw();
};
map.onpointerup=()=>{
  if(drag&&!drag.moved)highlight(drag.target?+drag.target.dataset.id:-1);
  drag=null;
};
map.onpointercancel=()=>drag=null;
map.onwheel=e=>{
  e.preventDefault();
  const rect=map.getBoundingClientRect();
  scale(Math.exp(-e.deltaY*.0018),e.clientX-rect.left-rect.width/2,e.clientY-rect.top-rect.height/2);
};
map.ondblclick=()=>fit();
show((zones.find(v=>v.name==="台北")||zones[0]).id);
new ResizeObserver(draw).observe(stage);
</script></html>
"""
