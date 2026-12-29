"use strict";

function battleButton(z, links) {
  // Match project.battle_links before the server supplies the editor's exit list.
  const required = links.filter((l) => l.ground || l.kind === "sea" ||
    (l.kind === "coast" && z.terrain === "land"));
  const b = z.battle;
  const ready = required.filter((l) => b?.areas.some((a) => a.link === l.id &&
    b.spawns.some((s) => s.area === a.id && s.kind === "start"))).length;
  return button("battle", "内部战斗地图 · " + (b ? b.areas.length + " 区" : "沿用原图") +
    " · TO " + ready + "/" + required.length +
    (b ? " · 中央 " + b.spawns.filter((s) => s.kind === "alamo").length : ""), "", "full battle-open");
}

async function openBattle(z) {
  const dialog = $("battle");
  const { maps, defaults, exits, entryDistance, current } = await request("battle-maps", {
    current: z.battle?.map,
    zones: doc.zones.map(({ id, name, terrain }) => ({ id, name, terrain })), links: doc.links, zone: z.id,
  });
  const stock = defaults[z.id];
  const names = dict("zones"), routes = Object.keys(exits);
  const entry = (key) => {
    const [n,other] = exits[key], l = doc.links[n-1];
    return l.kind === "coast" && !l.ground ? "向"+names[other]+"方向（两栖）" : "TO "+names[other];
  };
  const kindNames = { start: "S 战略通路绑定点", ground: "陆 · 地面增援箭头", air: "空 · 空中增援箭头", sea: "海 · 海上增援箭头",
    alamo: "中央出生点 Alamo", command: "初始指挥单位", fob: "初始补给基地" };
  const symbols = { start: "S", ground: "陆", air: "空", sea: "海", alamo: "A", command: "指", fob: "补" };
  const sort = (m) => m.id === stock ? 0 : m.title ? 1 : m.terrain === z.terrain ? 2 : m.terrain === "other" ? 3 : 4;
  maps.sort((a, b) => sort(a) - sort(b) || a.path.localeCompare(b.path, "en", { numeric: true }));
  const byId = new Map(maps.map((m) => [m.id, m]));
  if (current) byId.set(current.id, current);
  if (!maps.length) throw Error("游戏目录中没有可用战术地图");
  const blank = (map) => ({ map, areas: [], spawns: [] });
  const base = z.battle || blank(stock || maps.find((m) => m.terrain === z.terrain)?.id || maps[0].id);
  let b = structuredClone(base);
  const orphaned = b.areas.filter((a) => a.link && !exits[a.link]);
  for (const a of orphaned) a.link = "";
  const initial = JSON.stringify(b);
  const history = [], future = [];
  let selectedArea = "", selectedSpawn = "", tool = "pick", binding = "", vertices = [], zoom = 1, pan = [0, 0];
  let turn = 0;
  let drag, origin, projected, pending = false;
  const inks = { ground:"#ffcc77", sea:"#57e2ee", air:"#e6d6ff" };
  const arrow = (kind) => Object.hasOwn(inks,kind);
  function tail(p) {
    if (p.tail) return p.tail;
    const a = p.angle*Math.PI/180;
    const dir = [Math.cos(a),Math.sin(a)];
    return byId.get(b.map).size.map((span,i)=>p.xy[i]-10000*entryDistance*dir[i]/span);
  }
  function bearing(p) {
    const [dx,dy] = byId.get(b.map).size.map((span,i)=>(p.xy[i]-p.tail[i])*span);
    p.angle = (Math.round(Math.atan2(dy,dx)*180/Math.PI)+360)%360;
  }
  const area = () => b.areas.find((a) => a.id === selectedArea);
  const spawn = () => b.spawns.find((s) => s.id === selectedSpawn);
  const label = (a) => a.link ? entry(a.link) : a.name;
  const pairs = (id) => b.spawns.filter((s) => s.area === id);
  const core = (id) => pairs(id).find((s) => s.kind === "alamo");
  const cores = () => b.spawns.filter((s) => s.kind === "alamo")
    .sort((a,c) => (a.alamoPriority ?? 0) - (c.alamoPriority ?? 0));
  function renumber(list) {
    list.forEach((s,i) => { s.alamoPriority = i; });
  }
  function conflict(a, kind, except) {
    if (kind !== "start" && kind !== "alamo") return "";
    if (kind === "alamo" && a.link) return "请先解除该区的战略出口绑定。";
    if (pairs(a.id).some((s) => s !== except && ["start","alamo"].includes(s.kind)))
      return "该区已有入口或中央出生点，请选中原点修改类型。";
    return "";
  }
  const unique = (prefix) => prefix + crypto.randomUUID().slice(0, 12);
  const action = (cmd, text, arg = "", cls = "") =>
    `<button type="button" class="${cls}" data-battle="${cmd}" data-value="${esc(arg)}">${esc(text)}</button>`;
  const options = (rows, current) => rows.map(([id, name]) =>
    `<option value="${esc(id)}" ${id === current ? "selected" : ""}>${esc(name)}</option>`).join("");
  dialog.innerHTML = `<div class="bt-head"><div><small>内部战斗地图</small><h2>${esc(z.name)}</h2></div>
    <div class="bt-map-select"><input id="bt-search" aria-label="搜索地图" placeholder="搜索原战区、地图名或编号">
    <select id="bt-map" aria-label="战术地图"></select></div>
    ${action("undo","撤销")}${action("redo","重做")}${action("cancel","取消")}
    ${action("apply","应用到地块","","primary")}</div>
    <div class="bt-links"><div id="bt-required"></div><div id="bt-routes"></div></div>
    <div class="bt-work"><div class="bt-main">
    <div class="bt-bar">${action("pick","选择 / 移动")}${action("draw","＋ 区域")}${action("spawn","＋ 出生点")}
    <select id="bt-kind" aria-label="新建出生点类型">${options(Object.entries(kindNames), "start")}</select>
    <span class="grow"></span>
    <div class="bt-turn" title="拖动或输入角度，也可按住 Alt 滚动鼠标滚轮。仅旋转编辑视角。">
      <input id="bt-turn" type="range" min="-180" max="180" step="0.1" value="0" aria-label="旋转地图">
      <input id="bt-degrees" type="number" step="any" value="0" aria-label="旋转角度">°
      ${action("north","回正")}</div>
    ${action("out","−")}${action("fit","全图")}${action("in","＋")}</div>
    <div id="bt-stage"><svg id="bt-canvas" xmlns="http://www.w3.org/2000/svg"></svg>
    <div id="bt-draw"></div></div><div id="bt-hint" role="status"></div></div>
    <div id="bt-panel"></div></div>`;
  const stage = $("bt-stage"), svg = $("bt-canvas"), panel = $("bt-panel"), type = $("bt-kind");
  const hint = (s, error = false) => {
    $("bt-hint").textContent = s;
    $("bt-hint").classList.toggle("gold", error);
  };
  function filterMaps() {
    const term = $("bt-search").value.toLowerCase().trim();
    const hits = maps.filter((m) => [m.title, m.english, m.path, m.root, m.source, m.id].join(" ").toLowerCase().includes(term));
    const opts = hits.map((m) => [m.id, (m.id === stock ? "默认 · " : "") +
      (m.title ? m.title + " / " + m.source + " / " + (m.english || m.root) : m.source + " / " + m.root + " / " + m.path)]);
    const selected = hits.some((m) => m.id === b.map) ? b.map : "";
    if (!selected) opts.unshift(["", !term && current?.id === b.map ?
      "当前沿用 · " + (current.title || current.path) : hits.length ? "请选择地图" : "没有匹配的地图"]);
    $("bt-map").innerHTML = options(opts, selected);
  }
  function record() {
    history.push(structuredClone(b));
    if (history.length > 60) history.shift();
    future.length = 0;
  }
  function resetTool(mode = "pick") {
    origin = null;
    projected = null;
    tool = mode;
    vertices = [];
    binding = "";
    drag = null;
  }
  function select(id = "", point = "") {
    resetTool();
    selectedArea = id;
    selectedSpawn = point;
  }
  function restore(from, to) {
    if (!from.length) return;
    to.push(b);
    b = from.pop();
    select();
    $("bt-search").value = "";
    refresh();
  }
  function exitsView() {
    let count = 0;
    $("bt-routes").innerHTML = routes.map((key) => {
      const a = b.areas.find((r) => r.link === key);
      const done = a && pairs(a.id).some((p) => p.kind === "start");
      if (done) count++;
      const [n] = exits[key], l = doc.links[n - 1];
      const state = !a ? "待画区" : done ? "已设置" : "待放出生点";
      const active = key === binding || key === area()?.link;
      return `<button data-battle="exit" data-value="${esc(key)}" class="${done ? "done" : ""} ${active ? "active" : ""}">
        <strong>${esc(entry(key))}</strong><small>Link_${n} · ${l.kind === "sea" ? "海" : l.ground ? "陆" : "两栖"} · ${state}</small></button>`;
    }).join("");
    $("bt-required").innerHTML = `<b>必设出口 ${count} / ${routes.length}</b>
      <small>${routes.length ? "每条所列通路各绑定一个区域和 S 点。海陆间的纯空中通路只在陆地一端设置两栖出口。"
      : "该地块没有战术出口，请设置中央出生点。"}</small>`;
    const complete = count === routes.length && (count || cores().length) &&
      !b.spawns.some((s) => s.kind === "start" && !b.areas.find((a) => a.id === s.area)?.link);
    dialog.querySelector('[data-battle="apply"]').textContent = complete ? "应用到地块" : "应用草稿";
  }
  function rotate([u,v], degrees) {
    const a = degrees*Math.PI/180, c = Math.cos(a), s = Math.sin(a);
    return [c*u-s*v,s*u+c*v];
  }
  function view() {
    const w = stage.clientWidth, h = stage.clientHeight;
    const span = rotate([1,0],turn).reduce((n,v)=>n+Math.abs(v),0);
    const k = Math.min(w - 18, h - 18) * zoom / (10000*span);
    return { w, h, k, x: w / 2 + pan[0] - 5000 * k, y: h / 2 + pan[1] - 5000 * k };
  }
  function setTurn(value) {
    if (!Number.isFinite(value) || drag) return;
    const old = turn, k = view().k;
    turn = Math.round((value%360)*10)/10;
    if (turn>180) turn-=360;
    if (turn< -180) turn+=360;
    const scale = view().k/k;
    pan = rotate(pan,turn-old).map(x=>x*scale);
    $("bt-turn").value = $("bt-degrees").value = turn.toFixed(1);
    draw();
  }
  function position(e) {
    const box = svg.getBoundingClientRect(), v = view();
    return rotate([e.clientX-box.left-v.w/2-pan[0],e.clientY-box.top-v.h/2-pan[1]],-turn)
      .map(x=>Math.round(5000+x/v.k));
  }
  function draw(cursor) {
    const { x, y, k } = view();
    const screen = ([u,v]) => {
      const [a,b] = rotate([u-5000,v-5000],turn);
      return [(a+5000)*k+x,(b+5000)*k+y];
    };
    const coords = (points) => points.map((p) => screen(p).join(",")).join(" ");
    let html = `<image x="${x}" y="${y}" width="${10000*k}" height="${10000*k}"
      transform="rotate(${turn} ${x+5000*k} ${y+5000*k})"
      href="/battle-preview/${esc(b.map)}" preserveAspectRatio="none" opacity=".84"/>`;
    for (const a of b.areas) {
      const active = a.id === selectedArea;
      const color = active ? "#ffd379" : a.link ? "#6bf3d3" : core(a.id) ? "#d8b5ff" : "#b8dcff";
      const n = a.polygon.length;
      const [u,v] = screen([0,1].map((i) => a.polygon.reduce((t,p) => t+p[i]/n,0)));
      const top = Math.min(...a.polygon.map((q) => screen(q)[1]));
      const yLabel = pairs(a.id).length && top > 24 ? top - 8 : v;
      html += `<polygon data-area="${a.id}" points="${coords(a.polygon)}" stroke="${color}" stroke-width="${active?3:1.7}"
        fill="${color}" fill-opacity="${active ? .26 : .15}"/>
        <path data-border="${a.id}" d="M${coords(a.polygon)}Z" stroke="transparent" stroke-width="8" fill="none" pointer-events="stroke"/>
        <text class="bt-label" x="${u}" y="${yLabel}" fill="${color}">${esc(label(a))} +${a.points}</text>`;
      if (active && tool === "pick") a.polygon.forEach((p,i) => {
        const [cx,cy]=screen(p);
        html += `<circle data-vertex="${i}" cx="${cx}" cy="${cy}" r="4.5" stroke="#101d27" fill="${color}"/>`;
      });
    }
    function route(kind, from, to, id) {
      const [x1,y1]=screen(from), [x2,y2]=screen(to);
      const turn=Math.atan2(y2-y1,x2-x1)*180/Math.PI;
      const active = id && id===selectedSpawn;
      const color = active ? "#fff" : inks[kind];
      const segment = `x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"`;
      return `<g ${id?'data-spawn="'+id+'"':'pointer-events="none"'} class="bt-arrow">
        <title>${kindNames[kind]} · 圆点为生成端，尖端绑定控制区</title>
        <line ${segment} stroke="#09171f" stroke-width="${active?6:4}"/>
        <line ${segment} stroke="${color}" stroke-width="${active?3.5:2.3}" ${kind==="air"?'':'stroke-dasharray="7 3"'}/>
        <line ${segment} stroke="transparent" stroke-width="9" data-part="body"/>
        <circle data-part="tail" cx="${x1}" cy="${y1}" r="${active?10:8}" fill="#0c2432" stroke="${color}" stroke-width="2"/>
        <text x="${x1}" y="${y1+3.5}" text-anchor="middle" font-size="10" fill="${color}">${symbols[kind]}</text>
        <path data-part="head" d="M0 0L-16 -7L-13 0L-16 7Z" transform="translate(${x2} ${y2}) rotate(${turn})"
          fill="${color}" stroke="#09171f" stroke-width="1"/>
        <circle data-part="head" cx="${x2}" cy="${y2}" r="6" fill="transparent"/>
        </g>`;
    }
    const priority = (p) => p.id === selectedSpawn ? 2 : ["start","alamo"].includes(p.kind) ? 1 : arrow(p.kind) ? -1 : 0;
    const order = cores();
    for (const p of [...b.spawns].sort((a,c) => priority(a) - priority(c))) {
      if (arrow(p.kind)) { html += route(p.kind,tail(p),p.xy,p.id); continue; }
      const [u,v]=screen(p.xy);
      const central = p.kind === "alamo";
      const mark = central ? "A" + (order.indexOf(p)+1) : symbols[p.kind];
      const color = p.id === selectedSpawn ? "#ffd379" : p.kind === "start" ? "#6bf3d3" : central ? "#d8b5ff" : "#fff";
      const compact = zoom < 2 && !priority(p) && pairs(p.area).length > 2;
      html += `<g data-spawn="${p.id}" transform="translate(${u} ${v}) scale(${compact ? 0.38 : 1})">
        <title>${kindNames[p.kind]} · ${p.angle}°</title>
        <circle r="${central?13:10}" fill="#0c2432" stroke="${color}" stroke-width="1.6"/>
        <path d="M10 -4L18 0L10 4Z" fill="${color}" transform="rotate(${p.angle+turn}) translate(${central?3:0} 0)"/>
        <text y="4" text-anchor="middle" font-size="11" fill="${color}">${mark}</text></g>`;
    }
    if (projected && !drag && selectedSpawn === projected.id) {
      const [tx,ty] = screen(projected.tail), [hx,hy] = screen(projected.xy);
      html += `<g pointer-events="none" stroke="#45ffab" stroke-width="2.5" fill="none">
        <line x1="${tx}" y1="${ty}" x2="${hx}" y2="${hy}"/>
        <circle cx="${tx}" cy="${ty}" r="12"/><circle cx="${hx}" cy="${hy}" r="5"/></g>`;
    }
    if (origin) html += route(type.value,origin,cursor || origin);
    if (vertices.length) {
      html += `<polyline points="${coords(cursor ? [...vertices,cursor] : vertices)}" fill="none"
        stroke="#ffd379" stroke-width="2.2" stroke-dasharray="5 3"/>`;
      vertices.forEach((p,i) => {
        const [u,v]=screen(p);
        html += `<circle data-corner="${i}" cx="${u}" cy="${v}" r="${i?4:7}" fill="#ffd379" stroke="#112431"/>`;
      });
    }
    svg.innerHTML = html;
  }

  function inspect() {
    const a = area(), s = spawn(), m = byId.get(b.map);
    const order = cores();
    let html = `<small>战术图 · ${maps.length} 张可选</small><h3>${esc(m?.title || m?.root || "本机未安装")}</h3>
      <small>${esc(m?.source || "")} · ${esc(m?.english || m?.path || b.map)}</small>
      ${z.terrain==="land" ? `<p class="meta">战役购买规则 · 海陆两栖${b.spawns.some(s=>s.kind==="sea")?"":" · 无海上增援箭头"}</p>` : ""}
      <div class="row">${action("import","载入原图布局")}${action("clear","清空布局")}</div>`;
    if (binding) {
      html += `<div class="card"><b>${esc(entry(binding))}</b><p>画新区域，或指定已有区域</p>
        <select id="bt-bind">${options([["","选择未绑定区域"],...b.areas.filter((q)=>!q.link && !core(q.id)).map((q)=>[q.id,q.name])],"")}</select></div>`;
    }
    if (a) {
      html += `<div class="card"><small>选中区域 · ${a.polygon.length} 个顶点</small>
        <label>区域名称<input id="bt-name" value="${esc(label(a))}" ${a.link?"readonly":""}></label>
        <label>对应战略出口<select id="bt-edge" ${core(a.id)?"disabled":""}>${options([["",core(a.id)?"中央防区 · 无方向":"普通区域"], ...routes.filter((r) =>
          !b.areas.some((p) => p !== a && p.link === r)).map((r)=>[r,entry(r)])],a.link)}</select></label>
        <label>区域加分<input id="bt-points" type="number" value="${a.points}" min="0" max="2147483647" step="1"></label>
        ${core(a.id) ? `<label>中央防区分配顺序<select id="bt-order">${options(order.map((p,i) =>
          [String(i), "A"+(i+1)+" · 第 "+(i+1)+" 顺位"]),String(order.indexOf(core(a.id))))}</select></label>` :
          !a.link && !pairs(a.id).some((p)=>p.kind==="start") ? action("central","＋ 设为中央防区","","full") : ""}
        <div class="row">${action("spawn","＋ 出生点")}${action("removeArea","删除区域","","danger")}</div></div>`;
      if (s) {
        html += `<div class="card"><label>出生点类型<select id="bt-spawn-kind">${options(Object.entries(kindNames),s.kind)}</select></label>
          ${arrow(s.kind) ? `<div class="meta">生成端　${tail(s).map(Math.round).join("，")}<br>到达端　${s.xy.map(Math.round).join("，")}<br>朝向　${s.angle}° · 拖动两端可修改</div>
          ${s.kind==="ground" && s.tail ? action("snap","预览道路吸附","","full") : ""}
          ${action("redraw","重画增援箭头","","full")}` :
          `<label>朝向（度）<input id="bt-angle" type="number" min="0" max="359" value="${s.angle}"></label>
          ${s.kind==="start"?'<p class="meta">S 将本区绑定到战略通路，决定开局部署区。购买单位从增援箭尾进入。</p>':""}`}
          ${action("removeSpawn","删除出生点","","danger full")}</div>`;
      }
      html += pairs(a.id).map((p) => action("chooseSpawn",kindNames[p.kind] + " · " + p.angle + "°", p.id,
        "list" + (p===s?" active":""))).join("");
    }
    html += `<section id="bt-cores"><h3>中央防区 · ${order.length}</h3>
      <p class="meta">每方最多分配一个，按顺序取用，与进入方向无关。增援走廊和指挥单位另设。</p>
      ${order.map((p,i) => action("locateCore","A"+(i+1)+"　"+label(b.areas.find((q)=>q.id===p.area))+
        "　·　"+(i===0?"优先":i===1?"双方均符合时":"后备"),p.id,"list"+(p.area===a?.id?" active":""))).join("")}
      ${order.length ? "" : '<p class="meta">选中未绑定出口的区域，可放置中央出生点。</p>'}</section>`;
    html += `<h3>区域 ${b.areas.length} · 出生点 ${b.spawns.length} · 合计 +${b.areas.reduce((n,q)=>n+q.points,0)}</h3>`;
    html += b.areas.map((q) => action("choose",label(q) + "　+" + q.points + "　·　" + pairs(q.id).length + " 点",
      q.id, "list" + (a===q?" active":""))).join("");
    html += `<p class="meta">拖动区内空白处可移动整区及所有标记。拖箭尾改生成位置，拖箭尖改到达位置。右键平移视图，滚轮缩放。</p>
      <p class="meta">应用后请保存项目。重新导出战役时同步实战和预览。</p>`;
    panel.innerHTML = html;
  }
  function refresh() {
    filterMaps();
    exitsView();
    inspect();
    draw();
    for (const key of ["pick","spawn","draw"])
      dialog.querySelector(`.bt-bar [data-battle="${key}"]`).classList.toggle("active",key === tool);
    $("bt-draw").innerHTML = tool === "draw" ? action("finish","完成区域 · " + vertices.length,"","primary") +
      action("back","退一点") + action("pick","取消绘制") : "";
    svg.style.cursor = tool === "pick" ? "default" : "crosshair";
    hint(tool === "draw" ? (binding ? entry(binding)+" · " : "")+"依次点击轮廓，点首点或按 Enter 闭合。区域不能重叠。" :
      (tool === "spawn" || tool === "redraw") && arrow(type.value) ? "从生成端向区内画箭头，可拖画或分两次点击。箭尾可在区外，箭尖必须在控制区内。" :
      tool === "spawn" ? "在" + (area()?label(area()):"已绘区域") + "内点击放置" + kindNames[type.value] + "。" :
      "拖区内空白处整体移动。S 绑定战略通路，A1、A2 为中央顺位。增援从圆点向箭尖进入。");
  }
  function focus(a) {
    const width = (i) => Math.max(...a.polygon.map((p)=>p[i])) - Math.min(...a.polygon.map((p)=>p[i]));
    zoom = Math.max(1, Math.min(4, 6800 / Math.max(width(0),width(1))));
    const v = view();
    pan = rotate([0,1].map((i) => (5000 - a.polygon.reduce((n,p) => n + p[i]/a.polygon.length,0)) * v.k),turn);
  }
  function scale(f, u = 0, v = 0) {
    const before = zoom;
    zoom = Math.max(1, Math.min(12,zoom * f));
    pan = zoom === 1 ? [0,0] : [u + (pan[0]-u)*zoom/before,v + (pan[1]-v)*zoom/before];
    draw();
  }
  async function valid(candidate) {
    await request("battle-check",{ battle: candidate });
  }
  function bindingTo(a,key) {
    if (key && core(a.id)) return hint("中央防区不能同时绑定战略出口。",true);
    record();
    a.link = key;
    if (key && !doc.links[exits[key][0]-1].ground && doc.links[exits[key][0]-1].kind === "coast")
      a.name = entry(key);
    select(a.id);
    refresh();
  }
  async function command(cmd, val) {
    const a = area(), s = spawn();
    switch(cmd) {
      case "undo":
        if (vertices.length) { vertices.pop(); break; }
        return restore(history,future);
      case "redo": return restore(future,history);
      case "in": return scale(1.35);
      case "out": return scale(1/1.35);
      case "fit": return scale(0);
      case "north": return setTurn(0);
      case "pick": resetTool(); break;
      case "choose": select(val); focus(area()); break;
      case "chooseSpawn": selectedSpawn = val; resetTool(); break;
      case "locateCore": select(b.spawns.find((p)=>p.id===val).area,val); focus(area()); break;
      case "central": type.value="alamo"; resetTool("spawn"); break;
      case "redraw": type.value=s.kind; resetTool("redraw"); break;
      case "snap": {
        resetTool();
        const result = await request("battle-check",{battle:b,previewRoads:true});
        projected = result.snapped[s.id];
        refresh();
        return hint(projected ? "绿圈表示导出时的道路生成端，绿线表示实际朝向。手绘位置保留。" :
          "无需调整或附近没有合适道路，导出时保留手绘位置。");
      }
      case "exit": {
        const existing = b.areas.find((q) => q.link === val);
        if (existing) {
          select(existing.id);
          focus(existing);
          if (!pairs(existing.id).some((p) => p.kind === "start")) { type.value = "start"; tool = "spawn"; }
        } else {
          select(); tool = "draw"; binding = val;
        }
        break;
      }
      case "draw": select(); tool = "draw"; break;
      case "back": vertices.pop(); break;
      case "finish": {
        if (vertices.length < 3) throw Error("请至少放置三个顶点");
        const q = {id:unique("a"), name:binding ? entry(binding) : "区域 " + (b.areas.length+1), polygon:vertices, points:0, link:binding};
        await valid({...b,areas:[...b.areas,q]});
        record();
        b.areas.push(q);
        select(q.id);
        if (q.link) { type.value="start"; tool="spawn"; }
        break;
      }
      case "spawn":
        if (!b.areas.length) throw Error("请先画出一个区域");
        resetTool("spawn");
        break;
      case "clear":
        if (!b.areas.length || !confirm("清空这张图的全部区域和出生点？可撤销。")) return;
        record(); b = blank(b.map); select(); break;
      case "removeArea":
        if (pairs(a.id).length && !confirm("同时移除此区域内的出生点？可撤销。")) return;
        record();
        if (core(a.id)) renumber(cores().filter((p)=>p.area !== a.id));
        b.spawns = b.spawns.filter((p) => p.area !== a.id);
        b.areas = b.areas.filter((p) => p !== a);
        select(); break;
      case "removeSpawn":
        record(); b.spawns = b.spawns.filter((p) => p !== s);
        if (s.kind === "alamo") renumber(cores());
        select(a.id); break;
      case "import": {
        if (b.areas.length && !confirm("用原图的区域、分数和出生点替换当前布局？可撤销。")) return;
        const { areas,spawns,skipped } = await request("battle-layout",{id:b.map});
        if (!areas.length) throw Error("这张原图没有可导入的指挥区，请直接绘制区域。");
        const loaded = { map:b.map, areas,spawns };
        await valid(loaded);
        record(); b = loaded; select(); scale(0); refresh();
        return hint("已读入原图。请在顶部将 TO 出口绑定到对应区域。原图 Link 编号仅供参考。" +
          (skipped ? " 未能匹配 " + skipped + " 个对象。" : ""),true);
      }
      case "cancel":
        if (JSON.stringify(b)!==initial || vertices.length)
          if (!confirm("放弃这次未应用的战术图编辑？")) return;
        dialog.close(); return;
      case "apply":
        if (vertices.length || origin) throw Error("请先完成或取消正在绘制的区域或箭头");
        await valid(b);
        remember();
        z.battle = b;
        dialog.close();
        render(true);
        toast("已应用到「"+z.name+"」，保存项目后保留。");
        return;
    }
    refresh();
    if (["choose","exit","finish","locateCore"].includes(cmd)) panel.scrollTop=0;
  }
  async function safely(work) {
    if (pending) return;
    pending = true;
    try { await work(); }
    catch (err) { hint(err.message,true); }
    finally { document.body.inert=false; pending=false; }
  }
  dialog.onclick = (e) => {
    const el = e.target.closest("[data-battle]");
    if (el) safely(()=>command(el.dataset.battle,el.dataset.value));
  };
  $("bt-search").oninput = filterMaps;
  $("bt-turn").oninput = (e) => setTurn(e.target.valueAsNumber);
  $("bt-degrees").onkeydown = (e) => { if (e.key === "Enter") e.target.blur(); };
  dialog.onchange = (e) => {
    const el = e.target, value = el.value, a = area(), s = spawn();
    if (el.id === "bt-search" || el.id === "bt-turn") return;
    if (el.id === "bt-degrees") return setTurn(el.valueAsNumber || 0);
    if (!el.validity.valid) { refresh(); hint("请填写有效整数。",true); return; }
    switch (el.id) {
      case "bt-map":
        if (!byId.has(value) || value === b.map) return;
        record();
        for (const p of b.spawns) if (arrow(p.kind) && !p.tail) p.tail = tail(p);
        b.map = value;
        for (const p of b.spawns) if (p.tail) bearing(p);
        select(); scale(0); break;
      case "bt-bind": if (value) return bindingTo(b.areas.find((q)=>q.id===value),binding); break;
      case "bt-edge": return bindingTo(a,value);
      case "bt-name": if (value.trim()) { record(); a.name = value.trim(); } break;
      case "bt-points": record(); a.points=Number(value); break;
      case "bt-angle": record(); s.angle=Number(value); break;
      case "bt-order": {
        const list = cores(), p = core(a.id);
        record(); list.splice(list.indexOf(p),1); list.splice(Number(value),0,p);
        renumber(list); break;
      }
      case "bt-spawn-kind": {
        const reason = conflict(a,value,s);
        if (reason) { el.value=s.kind; return hint(reason,true); }
        record();
        if (s.kind==="alamo" || value==="alamo") {
          const list=cores().filter((p)=>p!==s);
          delete s.alamoPriority;
          if (value==="alamo") list.push(s);
          renumber(list);
        }
        if (!arrow(value)) { delete s.tail; delete s.crossScale; }
        else if (!arrow(s.kind)) s.tail=tail(s);
        s.kind=value; resetTool(); break;
      }
      case "bt-kind": if (tool !== "draw" && b.areas.length) resetTool("spawn"); break;
      default: return;
    }
    refresh();
  };

  function hit(e) {
    return e.target.closest("[data-spawn],[data-area],[data-vertex],[data-corner],[data-border]")?.dataset || {};
  }
  function inside([x,y], ring) {
    let result = false;
    for (let i=0,j=ring.length-1;i<ring.length;j=i++) {
      const [ax,ay]=ring[i], [bx,by]=ring[j];
      if ((ay>y)!==(by>y) && x < (bx-ax)*(y-ay)/(by-ay)+ax) result=!result;
    }
    return result;
  }
  svg.oncontextmenu = (e)=>e.preventDefault();
  const shift = (xy,dx,dy) => [xy[0]+dx,xy[1]+dy];
  function placeArrow(to) {
    const a = area() || b.areas.find((q)=>inside(to,q.polygon));
    if (!a || !inside(to,a.polygon)) return hint("箭尖须落在目标区域内部，请重新指定尖端。",true);
    if (Math.hypot(to[0]-origin[0],to[1]-origin[1])<1) return hint("请画出有长度的箭头。",true);
    const s = tool==="redraw" ? {...spawn()} : {id:unique("s"),area:a.id,kind:type.value};
    s.tail=origin; s.xy=to; bearing(s);
    const next = tool==="redraw" ? b.spawns.map((p)=>p.id===s.id?s:p) : [...b.spawns,s];
    safely(async()=>{
      await valid({...b,spawns:next});
      record(); b.spawns=next; select(a.id,s.id); refresh(); panel.scrollTop=0;
    });
  }
  svg.onpointerdown = (e) => {
    if (pending || drag) return;
    const target = hit(e);
    const p = position(e);
    if (e.button !== 0 || (tool === "pick" && !Object.keys(target).length)) {
      drag={scroll:true,x:e.clientX,y:e.clientY,pan};
    } else if (tool === "draw") {
      if (target.corner === "0" && vertices.length >= 3) return safely(()=>command("finish"));
      if (p.some((v)=>v<0 || v>10000)) return hint("请在底图范围内绘制。",true);
      vertices.push(p);
      return refresh();
    } else if ((tool==="spawn" || tool==="redraw") && arrow(type.value)) {
      if (origin) return placeArrow(p);
      if (p.some((v)=>v<0 || v>10000)) return hint("请在底图上选择生成端，允许在区域外。",true);
      origin=p; drag={drawing:true,x:e.clientX,y:e.clientY};
      hint("将箭尖放在"+(area()?label(area()):"目标区域")+"内部。Esc 取消。");
      draw(p);
    } else if (tool === "spawn") {
      const a = area() || b.areas.find((q)=>inside(p,q.polygon));
      if (!a || !inside(p,a.polygon)) return hint("出生点需要放在选中区域内。",true);
      const reason = conflict(a,type.value);
      if (reason) return hint(reason,true);
      const s={id:unique("s"),area:a.id,kind:type.value,xy:p,angle:0};
      record();
      if (s.kind==="alamo") renumber([...cores(),s]);
      b.spawns.push(s); select(a.id,s.id); refresh(); panel.scrollTop=0; return;
    } else if (target.border) {
      select(target.border); refresh(); panel.scrollTop=0; return;
    } else {
      if (target.area) { select(target.area); panel.scrollTop=0; }
      if (target.spawn) select(b.spawns.find((s)=>s.id===target.spawn).area,target.spawn);
      drag={before:structuredClone(b),vertex:target.vertex,pt:target.spawn,part:e.target.dataset.part,
        region:target.area,from:p,x:e.clientX,y:e.clientY};
      refresh();
    }
    svg.setPointerCapture(e.pointerId);
  };
  svg.onpointermove = (e) => {
    if (!drag) { if (!pending && (vertices.length || origin)) draw(position(e)); return; }
    const x=e.clientX-drag.x, y=e.clientY-drag.y;
    if (drag.scroll) pan=[drag.pan[0]+x,drag.pan[1]+y];
    else if (drag.drawing) return draw(position(e));
    else if (drag.moved || Math.hypot(x,y)>3) {
      drag.moved=true;
      const p=position(e);
      const move = (xy) => shift(xy,p[0]-drag.from[0],p[1]-drag.from[1]);
      if (drag.region) {
        const old = drag.before.areas.find((a)=>a.id===drag.region);
        area().polygon=old.polygon.map(move);
        b.spawns.forEach((s,i)=>{
          if (s.area!==drag.region) return;
          const src=drag.before.spawns[i];
          s.xy=move(src.xy);
          if (src.tail) s.tail=move(src.tail);
        });
      } else if (drag.pt) {
        const s=spawn(), old=drag.before.spawns.find((q)=>q.id===drag.pt);
        if (arrow(s.kind)) {
          s.tail=drag.part==="head"?tail(old):move(tail(old));
          s.xy=drag.part==="tail"?old.xy:move(old.xy);
          bearing(s);
        } else s.xy=move(old.xy);
      } else area().polygon[Number(drag.vertex)]=p;
    }
    draw();
  };
  svg.onpointerup = (e) => {
    if (drag && !drag.scroll && !drag.drawing) svg.onpointermove(e);
    const previous=drag; drag=null;
    if (previous?.drawing) {
      if (Math.hypot(e.clientX-previous.x,e.clientY-previous.y)>3) placeArrow(position(e));
      return;
    }
    if (!previous || previous.scroll || !previous.moved) return;
    safely(async()=>{
      try { await valid(b); }
      catch (err) { b=previous.before; refresh(); throw err; }
      history.push(previous.before); future.length=0; refresh();
    });
  };
  svg.onpointercancel = () => {
    if (drag?.before) b=drag.before;
    if (drag?.drawing) origin=null;
    drag=null; refresh();
  };
  svg.onwheel = (e) => {
    e.preventDefault();
    if (drag) return;
    if (e.altKey) return setTurn(turn+Math.sign(e.deltaY)*(e.shiftKey?1:5));
    const rect = svg.getBoundingClientRect();
    scale(Math.exp(-e.deltaY*.0018), e.clientX-rect.left-rect.width/2, e.clientY-rect.top-rect.height/2);
  };
  dialog.onkeydown = (e) => {
    if (e.target.matches("input,select")) return;
    const key = e.key.toLowerCase();
    const cmd = key === "enter" && tool === "draw" ? "finish" : key === "backspace" && tool === "draw" ? "back" :
      e.ctrlKey && key === "z" ? "undo" : e.ctrlKey && key === "y" ? "redo" : "";
    if (cmd) { e.preventDefault(); safely(()=>command(cmd)); }
  };
  dialog.oncancel = (e) => {
    e.preventDefault();
    safely(()=>command(tool==="pick"?"cancel":"pick"));
  };
  const observer = new ResizeObserver(()=>draw());
  dialog.onclose = () => { observer.disconnect(); dialog.innerHTML=""; };
  dialog.showModal();
  observer.observe(stage);
  refresh();
  if (orphaned.length) hint("有 "+orphaned.length+" 个出口的通路已移除或改为仅空中，原轮廓已保留为普通区域。",true);
}
