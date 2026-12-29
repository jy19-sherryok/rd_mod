"use strict";
const $ = (id) => document.getElementById(id),
  board = $("board"),
  panel = $("panel");
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const uid = (prefix) => prefix + crypto.randomUUID().slice(0, 12);
const modes = {
  pick: "选择",
  cut: "切割",
  merge: "合并",
  link: "通路",
  airport: "机场",
  port: "港口",
  navalRefit: "海军修复点",
  seaAirport: "海上机场",
  group: "编制",
};
const icons = {
  pick: "M4 3l16 9-7 1 4 7-3 1-4-7-4 5z",
  cut: "M5 3v18M19 3v18M15 2L9 22",
  merge: "M3 5h6v14H3zM15 5h6v14h-6zM9 12h6",
  link: "M2 9v6h5V9zM17 9v6h5V9zM7 12h10",
  airport: "M12 2v20m-9-7 9-7 9 7m-14 6 5-3 5 3",
  navalRefit: "M10 2h4v5h5v4h-5v5h-4v-5H5V7h5zM2 20q3-3 5 0t5 0 5 0 5 0",
  seaAirport: "M12 2v14m-9-4 9-6 9 6m-19 8q3-3 5 0t5 0 5 0 5 0",
  port: "M12 8a3 3 0 1 1 .1 0M12 8v13M7 11h10M3 14q9 14 18 0M3 14l4 1m14-1-4 1",
  group: "M2 5h20v14H2zM2 5l20 14M2 19 22 5",
};
const tabs = {
  zones: "区块",
  groups: "编制",
  ai: "AI",
  shop: "购买",
  objectives: "目标",
  events: "事件",
  project: "项目",
};
const sides = { red: "红方 · 玩家", blue: "蓝方 · 电脑" },
  owners = { ...sides, neutral: "灰色 · 中立" },
  types = { land: "陆路", sea: "海路", coast: "海陆通路" };
let paintSide = "neutral";
const layers = {
  labels: "区名",
  links: "通路",
  sites: "设施",
  groups: "编制",
  scores: "分数",
  grid: "经纬网",
  coasts: "岛屿海岸线",
};
let visible = new Set(["labels", "links", "sites", "groups", "grid", "coasts"]);
let doc,
  revision,
  saved,
  zone,
  tab = "zones",
  item = "",
  mode = "pick",
  points = [],
  undo = [],
  redo = [],
  busy = false;
let zoom = 1,
  dx = 0,
  dy = 0,
  drag,
  timer;
const find = (k, id) => doc[k].find((r) => r.id === id),
  selected = () => find("zones", zone);
const dict = (k) => Object.fromEntries(doc[k].map((r) => [r.id, r.name]));
const path = (d) =>
  `<path d="${d}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>`;
const icon = (k) => `<svg width="17" height="17" viewBox="0 0 24 24">${path(icons[k])}</svg>`;
function button(action, text, args = "", css = "") {
  return `<button class="${css}" data-do="${action}" data-arg="${esc(args)}">${text}</button>`;
}
function toast(msg, error = false) {
  clearTimeout(timer);
  $("toast").textContent = msg;
  $("toast").hidden = false;
  $("toast").className = error ? "error" : "";
  timer = setTimeout(() => ($("toast").hidden = true), error ? 6000 : 2900);
}
async function request(action, body) {
  if (doc) document.body.inert = true;
  const r = await fetch(
    "/" + action,
    body
      ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
      : {},
  );
  const data = await r.json();
  if (!r.ok) throw Error(data.error || "操作失败");
  return data;
}
function snapshot() {
  return JSON.stringify(doc);
}
function remember() {
  undo.push(snapshot());
  if (undo.length > 60) undo.shift();
  redo = [];
}
function status() {
  const dirty = snapshot() !== saved;
  $("status").textContent = dirty ? "● 有未保存修改" : revision ? "✓ 已保存" : "本地模板";
  $("status").className = dirty ? "dirty" : "";
  for (const [id, stack] of [
    ["undo", undo],
    ["redo", redo],
  ])
    document.querySelector("[data-do=" + id + "]").disabled = !stack.length;
}
function restore(from, to) {
  if (!from.length) return;
  to.push(snapshot());
  doc = JSON.parse(from.pop());
  if ((tab === "ai" || tab === "groups") && (!item || find("groups", item))) {
    if (item) zone = current().zone;
    else if (!selected()) zone = doc.zones[0].id;
    if (mode === "aiZones") mode = "pick";
    render(true);
    return;
  }
  reset();
}
function reset() {
  if (!selected()) zone = doc.zones[0].id;
  mode = "pick";
  moving = "";
  points = [];
  tab = "zones";
  item = "";
  render();
}
function screen() {
  const w = board.clientWidth,
    h = board.clientHeight,
    aspect = (doc.worldWidth ?? doc.world) / doc.world,
    base = Math.min((w - 94) / aspect, h - 34),
    size = base * zoom,
    span = size * aspect;
  return { w, h, size, span, x: (w - span) / 2 + dx, y: (h - size) / 2 + dy, k: size / doc.world };
}
function changeZoom(f, u = board.clientWidth / 2, v = board.clientHeight / 2) {
  const before = zoom;
  zoom = Math.min(64, Math.max(0.55, zoom * f));
  dx += (u - board.clientWidth / 2 - dx) * (1 - zoom / before);
  dy += (v - board.clientHeight / 2 - dy) * (1 - zoom / before);
  draw();
}
function fit() {
  zoom = 1;
  dx = dy = 0;
  draw();
}
function local(e) {
  let r = board.getBoundingClientRect();
  return [e.clientX - r.left, e.clientY - r.top];
}
function world(e) {
  let { x, y, k } = screen(),
    [u, v] = local(e);
  return [(u - x) / k, (v - y) / k];
}
function locate(id) {
  const r = find("zones", id);
  if (!r) return;
  zone = id;
  const { k } = screen();
  dx = ((doc.worldWidth ?? doc.world) / 2 - r.center[0]) * k;
  dy = (doc.world / 2 - r.center[1]) * k;
}
const islandLabels = {
  Kinmen: [1, 1],
  Penghu: [-1, 1],
  Okinawa: [-1, -1],
  Miyako: [1, -1],
  Yaeyama: [-1, 1],
  Batanes: [1, -1],
  BatanesSouth: [1, 1],
  BatanesNorth: [1, -1],
  GreenIsland: [1, -1],
  Lanyu: [1, 1],
};
const cache = new WeakMap();
function outline(g) {
  if (!cache.has(g)) {
    const parts = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
    cache.set(
      g,
      parts
        .flat()
        .map((r) => "M" + r.map(([x, y]) => Math.round(x) + "," + Math.round(y)).join("L") + "Z")
        .join(""),
    );
  }
  return cache.get(g);
}
const access = {
  open: "双方可进入",
  redBlocked: "红方永久禁入",
  blueBlocked: "蓝方永久禁入",
  closed: "双方永久禁入",
};
const categories = {
  ground: "地面",
  helicopter: "直升机",
  fleet: "舰队",
  transportPlane: "运输机",
  amphibious: "两栖旅",
  swim: "两栖突击 · 车形登陆",
  airborne: "空降编制",
  air: "固定翼航空",
  transportShip: "运输船",
  other: "其他 / 自定义",
};
const groupSymbols = {
  ground: "M2 6h20v12H2zM3 7l18 10M3 17 21 7",
  helicopter: "M6 4h14M13 4v4M10 9h6q5 0 6 6H12l-3-4-7-1V7m12 8v4m5-4v4m-8 0h10",
  air: "M12 2q2 1 2 6l8 6v2l-8-3v5l3 2v1l-5-1-5 1v-1l3-2v-5l-8 3v-2l8-6q0-5 2-6z",
  fleet: "M2 13h20l-4 6H6zM6 13V9h11v4M10 9V6h4v3M12 6V3",
  swim: "M2 12 7 3H17L22 12 17 21H7ZM6 11H18V14H6ZM10 8H15V11M15 8H21",
  amphibious: "M2 11h19l-3 4H5zM6 11V7h8v4M14 8h8M2 19q2.5-3 5 0t5 0 5 0 5 0",
  other: "M12 3 21 12 12 21 3 12z",
};
function groupType(g) {
  if (g.category === "transportPlane" || (g.category === "airborne" && g.transport.initial === "loaded")) return "air";
  if (g.category === "transportShip") return "fleet";
  if (g.category === "airborne") return "ground";
  return g.category;
}
function groupIcon(g) {
  const type = groupType(g);
  return `<svg class="group-icon ${g.side}" viewBox="0 0 24 24" role="img" aria-label="${categories[g.category]}" data-type="${type}">
    <title>${categories[g.category]}</title>${path(groupSymbols[type])}</svg>`;
}
function groupMarker(g, count) {
  const type = groupType(g);
  const stroke = item === g.id ? "#ffce73" : "#fff";
  const fill = g.side === "red" ? "#b23f3c" : "#17659b";
  return `<g data-type="${type}" aria-label="${categories[g.category]}">
    <rect x="-14" y="-11" width="28" height="22" rx="4" fill="${fill}" stroke="${stroke}"
      stroke-width="${item === g.id ? 2.6 : 1.5}" ${g.arrival === "reserve" ? 'stroke-dasharray="4 2"' : ""}/>
    <g transform="translate(-11 -11) scale(.917)" color="white">${path(groupSymbols[type])}</g>
    ${count > 1 ? `<circle cx="13" cy="-10" r="8" fill="#0c1e26" stroke="${stroke}"/>
      <text x="13" y="-6.5" text-anchor="middle" font-size="10" fill="white">${count}</text>` : ""}</g>`;
}
const stats = [
  ["morale", "maxMorale", "士气"],
  ["ap", "maxAP", "行动力"],
  ["cohesion", "maxCohesion", "凝聚力"],
  ["health", "maxHealth", "生命值"],
];
const statKeys = [...stats.flatMap((a) => a.slice(0, 2)), "moveCost", "restCost", "minUnitPoints",
  "visionRange", "defaultVisibilityLevel"];
function draw() {
  if (!doc) return;
  const { w, h, x, y, k, size, span } = screen();
  const pos = ([u, v]) => [x + u * k, y + v * k],
    move = (p) => `translate(${pos(p).join(" ")})`;
  let out = `<defs><pattern id="graticule" width="${span / 10}" height="${size / 10}" x="${x}" y="${y}" patternUnits="userSpaceOnUse"><path d="M0 ${size / 10}V0H${span / 10}" fill="none" stroke="#b5d3da" opacity=".17"/></pattern></defs>
 <rect x="${x}" y="${y}" width="${span}" height="${size}" fill="#123448" stroke="#7595a6"/>
 <g transform="translate(${x} ${y}) scale(${k})">`;
  const landColors = {
    red: ["#984d4c", "#904949", "#894548"],
    blue: ["#346d94", "#38749f", "#31658b"],
    neutral: ["#686c71", "#73777a", "#64676c"],
  };
  const seaColors = {
    red: ["#552f38", "#59333c", "#522c35"],
    blue: ["#173c51", "#16364b", "#193f54"],
    neutral: ["#3e434a", "#393f45", "#43484e"],
  };
  doc.zones.forEach((r, i) => {
    const fill = (r.terrain === "sea" ? seaColors : landColors)[r.side][i % 3];
    out += `<path class="zone" fill-rule="evenodd" fill="${fill}" d="${outline(r.geometry)}" data-zone="${r.id}"/>`;
    if (r.access !== "open") {
      const step = 14 / k,
        color = { redBlocked: "#7bcbff", blueBlocked: "#ff9687", closed: "#d1ddde" }[r.access];
      out += `<defs><pattern id="deny-${r.id}" patternUnits="userSpaceOnUse" width="${step}" height="${step}" patternTransform="rotate(45)"><rect width="${step * 0.22}" height="${step}" fill="${color}" opacity=".57"/></pattern></defs><path pointer-events="none" fill-rule="evenodd" fill="url(#deny-${r.id})" d="${outline(r.geometry)}"/>`;
    }
  });
  if (doc.islandWater && visible.has("coasts"))
    out += `<path id="island-water" d="${outline(doc.islandWater)}" pointer-events="none" fill-rule="evenodd" fill="#112f43" fill-opacity=".75" stroke="#91c8d4" stroke-width=".9" vector-effect="non-scaling-stroke"/>`;
  out += `<path d="${outline(selected().geometry)}" fill="#ffc05122" fill-rule="evenodd" stroke="#ffd182" stroke-width="2.3" vector-effect="non-scaling-stroke" pointer-events="none"/></g>`;
  if (visible.has("grid")) {
    out += `<rect x="${x}" y="${y}" width="${span}" height="${size}" fill="url(#graticule)" pointer-events="none"/>`;
    const [l, b, r, t] = doc.bounds;
    for (let i = 0; i <= 10; i += 2) {
      out += `<g fill="#7194a7" font-size="10" font-family="Consolas" pointer-events="none"><text x="${x + (span * i) / 10}" y="${y - 5}" text-anchor="middle">${(l + ((r - l) * i) / 10).toFixed(1)}°E</text><text x="${x + span + 6}" y="${y + (size * i) / 10 + 3}">${(t - ((t - b) * i) / 10).toFixed(1)}°N</text></g>`;
    }
  }
  const occupied = [];
  function reserve(a, b, r, s) {
    occupied.push([a - r, b - s, a + r, b + s]);
  }
  const symbols = [];
  function marker(r, xy, body) {
    const [u, v] = pos(xy);
    const radius = r.a ? Math.min(10, 5 * zoom) : r.arrival ? 16 : 11;
    reserve(u, v, radius, radius);
    symbols.push(
      `<g transform="${move(xy)}" class="mark" data-marker="${r.id}" pointer-events="${mode === "pick" || (mode === "aiTargets" && r.arrival) ? "all" : "none"}">${body}</g>`,
    );
  }
  if (visible.has("links"))
    for (const r of doc.links) {
      const zigzag = highCost(r);
      const shape = zigzag
        ? "M-12 -4L-17 0L-12 4M-17 0H-10L-6 -4L0 4L6 -4L10 0H17M12 -4L17 0L12 4"
        : "M-7 -3V3M7 -3V3M-7 0H7";
      marker(
        r,
        r.xy,
        `<g transform="scale(${Math.min(1, 0.52 * zoom)}) rotate(${(r.angle * 180) / Math.PI + 90})"><rect x="${zigzag ? -20 : -11}" y="-7" width="${zigzag ? 40 : 22}" height="14" fill="transparent"/><path d="${shape}" stroke-linejoin="round" fill="none" stroke="#0c1e26" stroke-width="6"/><path d="${shape}" fill="none" stroke-linejoin="round" stroke="${item === r.id ? "white" : r.ground ? "#ffc777" : r.kind === "sea" ? "#70c9fa" : "#80f3d6"}" stroke-width="2.5"/></g>`,
      );
    }
  if (visible.has("sites"))
    for (const s of doc.sites) {
      marker(
        s,
        s.xy,
        `<circle r="12" fill="#142330" stroke="${item === s.id ? "white" : "#efc280"}" stroke-width="1.7"/><g color="#ffda94" transform="translate(-9 -9) scale(.75)">${path(icons[s.kind])}</g>`,
      );
    }
  if (tab === "ai" && item) out += aiOverlay(pos, reserve);
  if (visible.has("groups") || tab === "ai")
    for (const r of doc.zones) {
      const gs = doc.groups.filter((g) => g.zone === r.id && (g.arrival === "start" || tab === "ai"));
      const stacks = new Map();
      for (const g of gs) {
        const key = [g.side, groupType(g), g.arrival].join("/");
        if (!stacks.has(key)) stacks.set(key, []);
        stacks.get(key).push(g);
      }
      Array.from(stacks.values()).forEach((stack, i) => {
        const g = stack.find((a) => a.id === item) || stack[0];
        const columns = Math.min(stacks.size, 3);
        const dx = (i % columns - (columns - 1) / 2) * 38;
        const dy = (Math.floor(i / columns) - (Math.ceil(stacks.size / columns) - 1) / 2) * 32;
        marker(g, [r.center[0] + dx / k, r.center[1] + dy / k], groupMarker(g, stack.length));
      });
    }
  if (visible.has("labels") || visible.has("scores")) {
    const priority = [selected(), ...doc.zones.filter((z) => z.id !== zone)];
    for (const r of priority) {
      const [u, v] = pos(r.center);
      if (u < 0 || v < 0 || u > w || v > h) continue;
      const name =
        (visible.has("labels") ? r.name.replace("海峡 ", "") : "") +
        (visible.has("scores") ? " " + r.score + "分" : "");
      const half = [...name].length * 6.5 + 3;
      const island = doc.islandWater && Object.hasOwn(islandLabels, r.source) && islandLabels[r.source];
      if (island && zoom < 4) {
        const [sx, sy] = island;
        const gap = 12 + 10 * zoom;
        const a = u + sx * (gap + half);
        const b = v + sy * gap;
        if (a - half > 0 && a + half < w && b > 10 && b < h - 10 &&
            !occupied.some(([x1,y1,x2,y2]) => a + half > x1 && a - half < x2 && b + 9 > y1 && b - 9 < y2)) {
          reserve(a, b, half, 9);
          out += `<path d="M${u} ${v}L${u + sx * gap} ${b}" stroke="#a6dce6" pointer-events="none"/><text class="maptext" x="${a}" y="${b + 4}">${esc(name)}</text>`;
          continue;
        }
      }
      for (const offset of [0, -23, 23, -39, 39]) {
        const b = v + offset;
        if (occupied.some(([x1, y1, x2, y2]) => u + half > x1 && u - half < x2 && b + 9 > y1 && b - 9 < y2))
          continue;
        reserve(u, b, half, 9);
        out += `<text class="maptext ${r.terrain === "sea" ? "sea" : ""}" x="${u}" y="${b + 4}">${esc(name)}</text>`;
        break;
      }
    }
  }
  out += symbols.join("");
  if (points.length) {
    out += `<polyline points="${points.map(pos).join(" ")}" fill="none" stroke="#ffc76b" stroke-width="3" pointer-events="none"/>`;
    for (const p of points)
      out += `<circle transform="${move(p)}" r="4" fill="white" stroke="#162735" pointer-events="none"/>`;
  }
  board.innerHTML = out;
  board.classList.toggle("drawing", mode !== "pick");
  $("scale").textContent = Math.round(zoom * 100) + "%";
  $("stats").textContent =
    `${doc.zones.length} 区块　${doc.links.length} 通路　${doc.sites.length} 设施　${doc.groups.length} 编制`;
}

function tools() {
  $("tools").innerHTML = Object.entries(modes)
    .map(([k, v]) => button("mode", icon(k) + v, k, mode === k ? "active" : ""))
    .join("");
  $("tabs").innerHTML = Object.entries(tabs)
    .map(([k, v]) => button("tab", v, k, tab === k ? "active" : ""))
    .join("");
  const hints = {
    pick: "",
    cut: `在图上依次点出切线 · ${points.length} 点　${button("pop", "退一点")} ${button("cut", "确认切割", "", "primary")}`,
    merge: "点击相邻同地形区，保留当前名称、阵营和通行限制，分数相加",
    link: "点击相邻区添加地面和空中通路，选中后可关闭地面通行",
    airport: "点击陆区放置机场",
    navalRefit: "点击海区放置海军修复点",
    seaAirport: "点击海区放置运输机出生和驻扎用的机场",
    port: "点击陆区放置港口，建议选在海岸附近",
    group: "点击区块新建编制",
    aiTargets: "点区块添加地点，点棋子添加跟随 · 可重复",
    aiZones: "点区块添加或移除预购出场区 · 至少保留一个",
    paint: "连续点选区块设为" + owners[paintSide] + " · Esc 结束",
  };
  $("hint").innerHTML =
    hints[mode] +
    (mode !== "pick" ? "　" + button("cancel", tab === "ai" || mode === "paint" ? "完成" : "取消") : "");
}
const row = (...content) => '<div class="row">' + content.join("") + "</div>";
const note = (t) => '<p class="meta">' + t + "</p>";
const heading = (t, b = "") => `<div class="heading"><h2>${esc(t)}</h2>${b}</div>`;
const list = (action, id, name, info = "") => {
  const symbol = action === "groups" ? groupIcon(find("groups", id)) : "";
  return button(action, `${symbol}<span>${esc(name)}</span><small>${esc(info)}</small>`, id, "list");
};
function field(obj, key, label, choices = null, prefix = "") {
  const val = obj[key] ?? "",
    attr = `data-key="${prefix + key}"`;
  let html;
  if (choices === "text") html = `<textarea ${attr}>${esc(val)}</textarea>`;
  else if (choices)
    html = `<select ${attr}>${Object.entries(choices)
      .map(([k, v]) => `<option value="${esc(k)}" ${k === String(val) ? "selected" : ""}>${esc(v)}</option>`)
      .join("")}</select>`;
  else
    html = `<input ${attr} type="${typeof val === "number" ? "number" : "text"}" value="${esc(val)}" min="${key === "count" ? 1 : 0}">`;
  return `<label>${label}${html}</label>`;
}
function highCost(link) {
  return link.ground && link.kind === "land" && link.cost === 200;
}

function routeModes(link) {
  return [link.ground && "地面", "空中", link.kind === "sea" && "海军"].filter(Boolean).join(" + ");
}
function zoneView() {
  const z = selected(),
    sites = doc.sites.filter((s) => s.zone === zone),
    links = doc.links.filter((l) => [l.a, l.b].includes(zone)),
    gs = doc.groups.filter((g) => g.zone === zone);
  let html =
    heading("区块属性", button("locate", "居中", zone)) +
    field({ zone }, "zone", "跳转区块", dict("zones")) +
    `<div class="kicker">${z.terrain === "sea" ? "SEA / 海域" : "LAND / 陆地"}　${z.id}　${esc(z.source)}</div>` +
    field(z, "name", "显示名称") +
    row(field(z, "side", "开局控制方", owners), field(z, "score", "区块分数")) +
    battleButton(z, links) +
    '<div class="paint">连续点选' +
    Object.entries({ red: "红", blue: "蓝", neutral: "灰" })
      .map(([key, name]) =>
        button(
          "paint",
          `<span class="${key}">●</span>${name}`,
          key,
          mode === "paint" && paintSide === key ? "active" : "",
        ),
      )
      .join("") +
    "</div>" +
    field(z, "access", "通行限制", access) +
    (z.access !== "open" ? note("斜纹颜色代表禁入方，灰色代表双方禁入。归属变化不解除限制。") : "") +
    "<hr>" +
    heading("区内编制", button("new", "＋ 添加", "groups")) +
    (gs.map((g) => list("groups", g.id, g.name, g.arrival === "start" ? "开局" : "预备")).join("") ||
      note("此区尚无编制")) +
    `<h3>设施 · ${sites.length}</h3>`;
  for (const s of sites)
    html += row(
      button("mark", icon(s.kind) + modes[s.kind], s.id, s.id === item ? "active" : ""),
      button("move", "移位", s.id),
      button("delete", "移除", "sites/" + s.id, "danger"),
    );
  if (!sites.length) html += note(z.terrain === "sea" ? "可放置海军修复点或海上机场" : "可放置机场或港口");
  html += `<h3>通路 · ${links.length}</h3>`;
  for (const l of links) {
    const other = l.a === zone ? l.b : l.a;
    const active = l.id === item;
    const title = esc(find("zones", other).name) + " · " + routeModes(l) + (highCost(l) ? " · ×2" : "");
    html += `<div class="row">${button("mark", title, l.id, active ? "active" : "")}<span style="flex:0 0 auto">${button("delete", "移除", "links/" + l.id, "danger")}</span></div>`;
    if (active)
      html += `<div class="card link-options">
        <div class="kicker">${types[l.kind]} · 双向${l.scaleY ? " · 跨海 Y × " + esc(String(l.scaleY)) : ""}</div>
        <label><input type="checkbox" data-key="link/ground" ${l.ground ? "checked" : ""}>地面通行</label>
        ${note(l.kind === "sea" ? "保留空中与海军通行。海区本身仍有地形限制。" :
          l.kind === "coast" && !l.ground ? "两栖突击棋子可沿空中通路进行战略移动。仅陆地一端绑定战术区域和 S 点，海区不设对应出口。" :
          l.ground ? "关闭地面通行后仍可从空中通过。" : "仅空中通行。游戏中无常驻箭头，编辑器保留绿色标记。")}
        <label>通路费用（LinkCost）<input data-key="link/cost" type="number" min="1" max="2147483647" step="1" value="${l.cost}"></label>
        ${note("陆地间的地面通路设为 200 时显示锯齿箭头。战役插件对单段直达移动扣除双倍行动力。其他数值不按比例换算。")}
      </div>`;
  }
  return (
    html +
    (links.length ? "" : note("用通路工具连接相邻区")) +
    note("先选择区块，再切割或合并。切割时，原编号、分数与编制归入较大区块。")
  );
}
function transportView(g) {
  const t = g.transport,
    f = (k, label, choices) => field(t, k, label, choices, "transport/");
  const auto = { default: "沿用模板", yes: "是", no: "否" };
  let html =
    "<h3>运输与形态转换</h3>" +
    f("mode", "转换方式", { none: "不转换", sea: "海运 · 港口类", air: "空运 · 机场类", ...(dualEligible(g) ? {dual:"海空联运 · 按落点选择"} : {}) });
  if (g.category === "swim") html += note("海面保持车形，可沿空中通路上岸，陆上走地面通路。默认不换乘。");
  if (t.mode === "dual") return html + note("本体出场。点击 EMBARK 后，在机场选本区上运输机，在港口选相邻海区上船。共享库存，继承剩余行动力。运输机只能在当前陆区降落。");
  if (g.category === "swim") return html + (t.mode === "air" ? note("在机场选本区登机，只在当前陆区降落。") :
    t.mode === "sea" ? note("在港口选择相邻海区登船。") : "");
  if (t.mode === "none") return html;
  const cost = (key, label) =>
    `<label>${label}<input type="number" min="0" data-key="transport/${key}" placeholder="沿用模板" value="${esc(t[key])}"></label>`;
  const returns = Object.fromEntries(
    doc.groups.filter((o) => o.id !== g.id && o.side === g.side).map((o) => [o.id, o.name]),
  );
  return (
    html +
    '<div class="card">' +
    f("initial", "出场形态", { base: "本体", loaded: t.mode === "sea" ? "已装船" : "已登机" }) +
    f("transportTemplate", "运输形态模板 ID（可留空）") +
    row(cost("loadCost", "装载消耗 · 行动力"), cost("unloadCost", "卸载消耗 · 行动力")) +
    row(f("loadAP", "装载保留行动力", auto), f("unloadAP", "卸载保留行动力", auto)) +
    f("returnGroup", "卸载后变为", { "": "原编制本体", ...returns }) +
    f("deck", "运输形态单位清单", { shared: "共用本体清单", separate: "使用运输模板清单" }) +
    "<details><summary>高级转换标记</summary>" +
    note("TakeAlamoAfterTransformation 的实机效果尚未确认。") +
    row(f("loadAlamo", "装载后 Alamo", auto), f("unloadAlamo", "卸载后 Alamo", auto)) +
    "</details></div>"
  );
}
function groupView(g) {
  const stat = (key, label) => {
    const inherited = catalog.inheritedVision?.[g.template]?.[key];
    const hint = inherited == null ? "沿用模板" : "继承 " + inherited;
    return `<label>${label}<input type="number" min="${key === "visionRange" ? -1 : 0}" data-key="${key}" placeholder="${hint}" value="${esc(g[key])}"></label>`;
  };
  return (
    field(g, "name", "编制名称") +
    row(
      field(g, "side", "阵营", sides),
      field(g, "arrival", "出场", { start: "开局在场", reserve: "预备 / 事件" }),
    ) +
    row(field(g, "zone", "所属区块", dict("zones")), field(g, "category", "编制大类", categories)) +
    formationOptions(g) +
    button("ai", `AI 行为 · ${g.ai.targets.length} 个目标 / ${g.ai.purchases.length} 条预购`, g.id, "full") +
    (g.day0Airlift && g.airliftStats
      ? "<h3>运输机出场</h3>" + note(esc(g.airliftStats.model) + "　行动力 " + g.airliftStats.ap + " / " +
          g.airliftStats.maxAP + "　每段消耗 " + g.airliftStats.moveCost + "　机场转场消耗 1") + "<h3>地面形态</h3>"
      : "<h3>开局状态</h3>") +
    stats.map(([base, max, label]) => row(stat(base, "开局" + label), stat(max, label + "上限"))).join("") +
    row(stat("moveCost", "移动消耗 · 行动力"), stat("restCost", "休整消耗 · 行动力")) +
    row(stat("visionRange", "战略视野范围"), stat("defaultVisibilityLevel", "默认可见等级")) +
    note("视野范围常用 1，侦察可用 2 或 3。部分航空编制用 -1。可见等级通常为 1，表示自身的默认可见状态。") +
    field(g, "canSurviveWithoutUC", "允许无指挥单位存续", { "": "沿用模板", true: "允许", false: "不允许" }) +
    note("留空沿用模板或游戏默认值。填 0 表示明确设为零。") +
    transportView(g) +
    plannedView(g) +
    rosterView(g) +
    field(g, "notes", "编制备注", "text")
  );
}
const conditions = {
  turn: "到达回合",
  control: "控制指定区块",
  all: "控制全图",
  score: "分数达到",
  complete: "完成另一目标",
  flag: "变量已设置",
  onMap: "编制在场",
  destroyed: "编制被移除",
  inZone: "编制进入区块",
};
const actions = {
  spawn: "编制出场",
  unlock: "开放购买",
  lock: "关闭购买",
  points: "增加分数",
  flag: "设置变量",
  message: "显示消息",
  win: "玩家胜利",
  lose: "玩家失败",
};
function ruleView(r) {
  const event = tab === "events",
    f = (k, l, o) => field(r, k, l, o),
    others = Object.fromEntries(doc.objectives.filter((x) => x.id !== r.id).map((x) => [x.id, x.name]));
  let html = f("name", event ? "事件名称" : "目标名称");
  if (event) html += row(f("turn", "最早回合"), f("order", "同回合顺序"));
  else
    html +=
      row(f("kind", "类别", { main: "主线", side: "支线" }), f("turn", "最早回合")) +
      f("parent", "前置目标", { "": "无", ...others });
  html += "<hr><h3>触发条件</h3>" + row(f("when", "条件", conditions), f("side", "关联方", sides));
  if (["onMap", "destroyed", "inZone"].includes(r.when))
    html += f("watch", "检查编制", { "": "请选择", ...dict("groups") });
  if (["control", "inZone"].includes(r.when)) html += f("zone", "目标区块", dict("zones"));
  if (r.when === "score") html += f("threshold", "所需分数");
  if (r.when === "complete") html += f("requires", "先完成", { "": "请选择", ...others });
  if (r.when === "flag") html += f("flag", "需要的变量");
  html += note("到达最早回合后，首次满足全部条件时触发一次。");
  const action = event ? r.action : r.result;
  html += event
    ? f("action", "执行动作", actions)
    : f("result", "达成效果", {
        none: "记录完成",
        win: "玩家胜利",
        lose: "玩家失败",
        points: "增加分数",
        flag: "设置变量",
      });
  if (action === "spawn")
    html +=
      f("group", "出场编制", {
        "": "请选择",
        ...Object.fromEntries(
          doc.groups.map((g) => [
            g.id,
            (g.side === "red" ? "红 · " : "蓝 · ") + g.name + (g.arrival === "start" ? "（开局已在场）" : ""),
          ]),
        ),
      }) +
      f("target", "出场区块", dict("zones")) +
      note("可在编制页将出场编制设为预备，避免开局重复。");
  if (action === "points") html += f(event ? "points" : "reward", "关联方增加分数");
  if (["unlock", "lock"].includes(action)) html += f("offer", "购买条目", { "": "请选择", ...dict("shop") });
  if (action === "flag") html += f("setFlag", "设置变量名");
  return html + f("notes", action === "message" ? "消息正文" : "说明 / 补充逻辑", "text");
}
function shopView() {
  const offer = find("shop", item);
  if (offer) {
    const f = (k, l, c) => field(offer, k, l, c),
      g = find("groups", offer.group);
    return (
      heading("购买条目", button("tab", "返回菜单", "shop")) +
      f("name", "菜单显示名称") +
      f("group", "关联编制", dict("groups")) +
      note(sides[g.side] + (g.arrival === "start" ? " · 此编制也会在开局出现" : " · 预备编制")) +
      row(f("category", "分类"), f("division", "上级编组")) +
      row(f("country", "国家代码"), f("order", "显示顺序")) +
      row(f("price", "价格 · 政治点"), f("stock", "可购份数")) +
      row(f("turn", "最早回合"), f("slot", "生产槽位 1–8")) +
      f("zone", "到达区块", dict("zones")) +
      (offer.zones ? note("全部出场点 · " + esc([...offer.zones.map(zoneName),
        ...[g.carrier, g.extraProducer].filter(Boolean).map(id => find("groups", id).name)].join("、"))) : "") +
      f("state", "初始状态", { open: "到期开放", locked: "等待事件解锁" }) +
      button("ai", "查看 AI 计划与预购", g.id, "full") +
      button("aiOffer", "按此回合与到达区添加预购", offer.id, "full") +
      note("在事件页选择开放购买或关闭购买，可创建临时购买窗口。") +
      row(button("offerEvent", "＋ 开放事件", "unlock"), button("offerEvent", "＋ 关闭事件", "lock")) +
      "<hr>" +
      row(button("clone", "复制"), button("delete", "删除条目", "shop/" + item, "danger"))
    );
  }
  let html =
    heading("购买菜单", button("new", "＋ 条目", "shop", "primary")) +
    row(
      field(doc.politicalPoints, "red", "红方初始政治点", null, "politicalPoints/"),
      field(doc.politicalPoints, "blue", "蓝方初始政治点", null, "politicalPoints/"),
    ) +
    note("左上角菜单预览 · 按所属编制区分阵营，按显示顺序排列。") +
    button("reserve", "＋ 新建预备编制", "", "full");
  for (const side of Object.keys(sides)) {
    const offers = doc.shop
      .filter((r) => find("groups", r.group).side === side)
      .sort((a, b) => a.order - b.order);
    html += "<hr><h3 class='" + side + "'>" + sides[side] + " · " + doc.politicalPoints[side] + " 点</h3>";
    if (!offers.length) html += note("暂无可购条目");
    for (const o of offers) {
      html +=
        list("shop", o.id, o.category + " / " + o.name, o.price + " 点 × " + o.stock) +
        note(
          esc(o.division) +
            "　T" +
            o.turn +
            " · " +
            (o.state === "locked" ? "等待解锁" : "到期开放") +
            " · " +
            esc(find("zones", o.zone).name),
        );
    }
  }
  return html;
}
function inspector() {
  if (tab === "ai") return aiView();
  if (tab === "shop") return shopView();
  if (tab === "zones") return zoneView();
  if (tab === "project")
    return (
      heading("战役项目") +
      field(doc, "title", "名称") +
      field(doc, "notes", "设计备注 / 特殊规则", "text") +
      "<hr><h3>本地工作区</h3>" +
      note("项目使用独立 JSON。保存时保留上一个磁盘版本。导入仅替换当前画布，可撤销。") +
      '<div class="card">campaign/projects/unfinished-business.json</div>' +
      button("check", "检查区划和引用", "", "full") +
      button("template", "载入初始模板", "", "full") +
      note("本工具不会读取正在运行的游戏或写入游戏目录。保存后可交给 Codex 处理。") +
      "<hr><h3>操作提示</h3>" +
      note("滚轮缩放，拖动平移，Esc 取消，Enter 确认切割。Ctrl+Z / Y 撤销和重做，Ctrl+S 保存。")
    );
  const r = find(tab, item);
  if (tab === "events" && r?.scriptRule) {
    const subject = r.group || (r.offer && find("shop", r.offer)?.group);
    return heading("已编排事件", button("tab", "返回列表", tab)) +
      "<h3>" + esc(r.name) + "</h3>" + note(esc(r.scriptRule)) +
      (r.message ? '<div class="card">' + esc(r.message) + "</div>" : "") +
      (r.watch ? button("groups", "查看触发编制", r.watch, "full") : "") +
      (subject ? row(button("groups", "查看编制", subject), button("ai", "查看目标", subject)) : "") +
      (r.offer ? button("shop", "查看购买条目", r.offer, "full") : "") +
      note("由战役脚本生成。互斥路线仅执行其中一条。");
  }
  if (r)
    return (
      (tab === "groups" ? scoreView(r) : "") +
      heading("编辑" + tabs[tab], (tab === "groups" ? button("formationSummary", "整理清单") : "") +
        button("tab", "返回列表", tab)) +
      (tab === "groups" ? `<div class="group-kind">${groupIcon(r)}${categories[r.category]}</div>` : "") +
      `<div class="kicker">${r.id}</div>` +
      (tab === "groups" ? groupView(r) : ruleView(r)) +
      "<hr>" +
      row(button("clone", "复制"), button("delete", "删除" + tabs[tab], tab + "/" + item, "danger"))
    );
  let html = heading(
    { groups: "双方编制", objectives: "主线与支线", events: "事件时间线" }[tab],
    button("new", "＋ 新建", tab, "primary"),
  );
  if (tab === "events")
    html += note("按回合、顺序升序执行，同序保留列表次序。用编制出场安排增援，用变量连接条件分支。");
  if (tab === "groups") {
    if (doc.formationTemplates.length)
      html += button("formationNew", "从模板新建 · " + doc.formationTemplates.length, "", "full");
    html += note("选中编制可编辑单位。预备编制由事件安排出场。");
  }
  if (tab === "objectives") html += note("可设置前置目标、主线与支线、分数奖励及战役胜负。");
  if (tab === "events" || tab === "groups")
    html += '<input type="search" id="rule-search" placeholder="筛选名称、条件、部队编号或目标" aria-label="筛选列表">';
  let listItems = doc[tab].slice();
  if (tab === "events") listItems.sort((a, b) => a.turn - b.turn || a.order - b.order);
  for (const o of listItems) {
    const info =
      tab === "groups"
        ? (o.side === "red" ? "红 · " : "蓝 · ") +
          (o.arrival === "start" ? find("zones", o.zone).name : "预备")
        : tab === "events"
          ? ({ settle: "战役结算", check: "结算判定" }[o.action] || actions[o.action])
          : o.kind === "main"
            ? "主线"
            : "支线";
    const prefix = tab !== "events" ? "" : o.scriptRule && !o.turn && o.when !== "turn" ? "条件 · " : `T${o.turn} / ${o.order}　`;
    html += list(tab, o.id, prefix + o.name, o.scriptRule || o.scriptOrder || info);
  }
  if (!listItems.length)
    html += '<div class="card">' + note("尚未设置" + tabs[tab] + "。点击「新建」开始设计。") + "</div>";
  return html;
}
function render(keep = false) {
  const scroll = panel.scrollTop;
  $("title").value = doc.title;
  tools();
  draw();
  panel.innerHTML = inspector();
  if (tab === "groups" && item) showPoints(current());
  panel.scrollTop = keep ? scroll : 0;
  status();
}
function current() {
  if (tab === "ai") return find("groups", item);
  return tab === "zones"
    ? selected()
    : tab === "project" || (tab === "shop" && !item)
      ? doc
      : find(tab, item);
}
function create(kind, preset = null) {
  const common = {
    id: uid(kind[0]),
    name: "新" + tabs[kind],
    side: selected().side === "neutral" ? "red" : selected().side,
    zone,
    notes: "",
  };
  if (kind === "shop") {
    const g =
      doc.groups.find((g) => g.arrival === "reserve" && !doc.shop.some((o) => o.group === g.id)) ||
      doc.groups[0];
    if (!g) throw Error("请先添加一个编制");
    remember();
    item = common.id;
    tab = kind;
    doc.shop.push({
      id: item,
      name: g.name,
      group: g.id,
      price: 10,
      stock: 1,
      category: "增援",
      division: "",
      country: "",
      turn: 0,
      slot: 1,
      order: doc.shop.length + 1,
      zone: g.zone,
      state: "open",
    });
    render();
    return;
  }
  const rule = {
    ...common,
    turn: 1,
    when: "turn",
    threshold: 1,
    requires: "",
    flag: "",
    setFlag: "",
    watch: "",
  };
  const obj =
    kind === "groups"
      ? {
          ...common,
          arrival: "start",
          template: "",
          units: [],
          ai: { mode: null, targets: [], purchases: [] },
          category: "ground",
          ...Object.fromEntries(statKeys.map((k) => [k, null])),
          visionRange: 1, defaultVisibilityLevel: 1,
          health: 3,
          maxHealth: 3,
          minUnitPercent: null,
          survivalBase: "total",
          canSurviveWithoutUC: true,
          appearance: null,
          transport: {
            mode: "none",
            initial: "base",
            loadCost: null,
            unloadCost: null,
            loadAP: "default",
            unloadAP: "default",
            loadAlamo: "default",
            unloadAlamo: "default",
            transportTemplate: "",
            returnGroup: "",
            deck: "shared",
          },
        }
      : kind === "objectives"
        ? { ...rule, parent: "", kind: "main", result: "none", reward: 0 }
        : {
            ...rule,
            side: "blue",
            order: doc.events.length + 1,
            action: "spawn",
            group:
              doc.groups.find((g) => g.side === "blue" && g.arrival === "reserve")?.id ||
              doc.groups.find((g) => g.side === "blue")?.id ||
              doc.groups[0]?.id ||
              "",
            target: zone,
            points: 0,
            offer: "",
          };
  if (kind === "groups" && preset) {
    Object.assign(obj, portableDesign(preset), { name: preset.name, side: preset.side });
  }
  remember();
  doc[kind].push(obj);
  tab = kind;
  item = obj.id;
  mode = "pick";
  points = [];
  render();
}

let moving = "";
function updateField(input) {
  const key = input.dataset.key;
  if (!key || busy) return;
  if (key === "minUnitPoints" || key === "minUnitPercent") return editThreshold(input);
  if (tab === "zones" && key === "zone") {
    locate(input.value);
    reset();
    return;
  }
  const route = tab === "zones" && key.startsWith("link/");
  let obj = route ? { link: find("links", item) } : current();
  const keys = key.split("/"),
    last = keys.pop();
  for (const k of keys) obj = obj[k];
  let val = input.type === "checkbox" ? input.checked : input.value;
  if (key === "canSurviveWithoutUC") val = val === "" ? null : val === "true";
  const numeric =
    key === "ai/mode" || (tab === "groups" && [...statKeys, "loadCost", "unloadCost"].includes(last));
  if (numeric && val === "") val = null;
  else if (typeof obj[last] === "number" || numeric) {
    val = Number(val);
    if (input.value === "" || !Number.isSafeInteger(val) || val < Number(input.min) || val > 2147483647) {
      toast("请填写有效整数", true);
      input.value = obj[last];
      if (tab === "groups") previewPoints(input);
      return;
    }
  }
  if (obj[last] === val) return;
  remember();
  obj[last] = val;
  if (mode === "paint" && key === "side") paintSide = val;
  if (tab === "groups" && last === "category") setTransportDefaults(obj);
  if (key === "transport/mode" && (val === "dual" || current().category === "swim")) {
    sharedTransport(current(), val);
  } else if (key === "transport/mode" && val === "none") {
    obj.returnGroup = "";
    obj.initial = "base";
  }
  if (last === "when" && val !== "complete") obj.requires = "";
  if (last === "when" && !["onMap", "destroyed", "inZone"].includes(val)) obj.watch = "";
  if (last === "action" && val !== "spawn") obj.group = "";
  if (last === "action" && !["lock", "unlock"].includes(val)) obj.offer = "";
  if (tab === "groups" && last === "zone") zone = val;
  if (tab === "groups" && item) showPoints(current());
  if (input.tagName === "SELECT" || input.type === "checkbox") render(true);
  else {
    if (last === "title") $("title").value = val;
    if (tab === "zones" && last === "name")
      panel.querySelector("select").selectedOptions[0].textContent = val;
    if (tab === "shop" && !item) render(true);
    else {
      status();
      draw();
    }
  }
}
panel.oninput = (e) => {
  if (e.target.id !== "rule-search") return previewPoints(e.target);
  const query = e.target.value.trim().toLowerCase();
  for (const el of panel.querySelectorAll(".list")) {
    const v = find(tab, el.dataset.arg);
    const subject = tab === "groups" ? v : find("groups", v?.group || find("shop", v?.offer)?.group);
    const fields = [el.textContent, subject?.origin, v?.message, ...(subject?.ai?.targets || [])
      .filter(t => t.kind === "zone").map(t => zoneName(t.ref))];
    el.style.display = fields.join(" ").toLowerCase().includes(query) ? "" : "none";
  }
};
panel.onchange = (e) => (e.target.dataset.ai ? run(() => aiChange(e.target)) : updateField(e.target));
$("title").onchange = (e) => {
  if (!doc || busy || doc.title === e.target.value) return;
  remember();
  doc.title = e.target.value;
  render(true);
};
async function run(fn) {
  if (busy || !doc) return;
  busy = true;
  try {
    await fn();
  } catch (e) {
    toast(e.message, true);
  } finally {
    busy = false;
    document.body.inert = false;
  }
}
async function spatial(action, extra = {}) {
  const data = await request(action, { project: doc, id: zone, ...extra });
  remember();
  doc = data.project;
  zone = data.id;
  reset();
  if (action === "link") {
    item = doc.links.at(-1).id;
    visible.add("links");
    $("options").querySelector("[value=links]").checked = true;
    render();
    panel.querySelector(".link-options")?.scrollIntoView({ block: "nearest" });
  }
  toast(
    { cut: "已切开，当前选中新增区块", merge: "区块已合并，关联记录已更新", link: "已在公共边界放置通路" }[
      action
    ],
  );
}
function remove(arg) {
  if (arg.startsWith("groups/") && doc.groups.some((g) => g.transport.returnGroup === arg.split("/")[1]))
    throw Error("此编制仍是其他编制的卸载结果");
  const [kind, id] = arg.split("/");
  if (kind === "groups") {
    const owner = doc.groups.find((g) => g.ai.targets.some((s) => s.kind === "follow" && s.ref === id));
    if (owner) throw Error("此编制仍被「" + owner.name + "」的 AI 目标引用");
  }
  if (
    kind === "groups" &&
    [...doc.events, ...doc.objectives, ...doc.shop].some((e) => e.group === id || e.watch === id)
  )
    throw Error("此编制仍被购买项、事件或目标引用");
  if (kind === "shop" && doc.events.some((e) => e.offer === id)) throw Error("购买条目仍被事件引用");
  if (
    kind === "objectives" &&
    [...doc.objectives, ...doc.events].some((e) => e.parent === id || e.requires === id)
  )
    throw Error("此目标仍被其他目标或事件引用");
  remember();
  doc[kind] = doc[kind].filter((o) => o.id !== id);
  item = "";
  render();
}
function load(project) {
  remember();
  doc = project;
  zone = doc.zones[0].id;
  reset();
  fit();
  toast("已载入画布，保存后才更新磁盘项目");
}
async function act(action, arg) {
  if (action === "battle") return openBattle(selected());
  if (action.startsWith("ai")) return aiAction(action, arg);
  if (action.startsWith("formation")) return formationAction(action, arg);
  switch (action) {
    case "save": {
      const data = await request("save", { project: doc, revision });
      revision = data.revision;
      saved = snapshot();
      status();
      toast("已保存至本地 unfinished-business.json");
      break;
    }
    case "check":
      await request("check", { project: doc });
      toast("已通过区划、设施和引用检查");
      break;
    case "export": {
      await request("check", { project: doc });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([JSON.stringify(doc, null, 2)], { type: "application/json" }));
      a.download = (doc.title || "campaign").replace(/[^\p{L}\p{N}.-]+/gu, "-") + ".json";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 2000);
      break;
    }
    case "import":
      $("file").click();
      break;
    case "template":
      load(await request("template"));
      break;
    case "undo":
      if (points.length) {
        points.pop();
        tools();
        draw();
      } else restore(undo, redo);
      break;
    case "redo":
      restore(redo, undo);
      break;
    case "tab":
      tab = arg;
      mode = "pick";
      item = "";
      points = [];
      render();
      break;
    case "mode":
      tab = "zones";
      moving = "";
      mode = arg;
      points = [];
      item = "";
      render();
      break;
    case "paint":
      paintSide = arg;
      mode = "paint";
      item = moving = "";
      points = [];
      render(true);
      break;
    case "cancel":
      if (tab === "ai" && mode !== "pick") {
        mode = "pick";
        render(true);
        break;
      }
      reset();
      break;
    case "pop":
      points.pop();
      tools();
      draw();
      break;
    case "cut":
      await spatial("cut", { points });
      break;
    case "locate":
      locate(arg);
      draw();
      break;
    case "layers":
      $("options").hidden = !$("options").hidden;
      break;
    case "fit":
      fit();
      break;
    case "in":
      changeZoom(1.4);
      break;
    case "out":
      changeZoom(1 / 1.4);
      break;
    case "new":
      create(arg);
      break;
    case "reserve":
      create("groups");
      current().arrival = "reserve";
      render();
      break;
    case "shop":
      mode = "pick";
      tab = "shop";
      item = arg;
      render();
      break;
    case "offerEvent": {
      const offer = current();
      create("events");
      Object.assign(current(), {
        name: actions[arg] + " · " + offer.name,
        offer: offer.id,
        side: find("groups", offer.group).side,
        action: arg,
        group: "",
        turn: offer.turn,
      });
      render();
      break;
    }
    case "groups":
    case "objectives":
    case "events":
      tab = action;
      item = arg;
      mode = "pick";
      if (tab === "groups") zone = current().zone;
      render();
      break;
    case "mark":
      item = arg;
      render(true);
      panel.querySelector(".link-options")?.scrollIntoView({ block: "nearest" });
      break;
    case "move":
      moving = arg;
      mode = find("sites", arg).kind;
      tools();
      $("hint").prepend("移位 · ");
      break;
    case "delete":
      remove(arg);
      break;
    case "clone": {
      const copy = structuredClone(current());
      copy.id = uid(tab[0]);
      copy.name += " · 副本";
      remember();
      doc[tab].push(copy);
      item = copy.id;
      render();
      break;
    }
    case "unit":
      openPicker("unit", arg);
      break;
    case "removeUnit":
      remember();
      current().units.splice(Number(arg), 1);
      render(true);
      break;
  }
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-do]");
  if (b) run(() => act(b.dataset.do, b.dataset.arg));
});
$("file").onchange = (e) =>
  run(async () => {
    const f = e.target.files[0];
    e.target.value = "";
    if (!f) return;
    if (f.size > 16 * 1024 * 1024) throw Error("项目文件超过 16 MB");
    const data = await request("check", { project: JSON.parse(await f.text()) });
    load(data.project);
  });
window.addEventListener("keydown", (e) => {
  if (document.querySelector("dialog[open]")) return;
  let action;
  const editing = e.target.matches("input,textarea,select");
  if (e.ctrlKey || e.metaKey) {
    if (e.key.toLowerCase() === "s") {
      if (editing) e.target.blur();
      action = "save";
    } else if (!editing) action = { z: e.shiftKey ? "redo" : "undo", y: "redo" }[e.key.toLowerCase()];
  } else if (e.key === "Escape") {
    if (editing) e.target.blur();
    action = "cancel";
  } else if (!editing && mode === "cut" && e.key === "Enter") action = "cut";
  if (action) {
    e.preventDefault();
    run(() => act(action));
  }
});
async function place(id, marker, xy) {
  if (tab === "ai") return aiPlace(id, marker);
  if (mode === "cut") {
    if (!points.length || Math.hypot(points.at(-1)[0] - xy[0], points.at(-1)[1] - xy[1]) > 1) points.push(xy);
    tools();
    draw();
    return;
  }
  if (mode === "pick" && marker) {
    const g = find("groups", marker);
    if (g) return act("groups", marker);
    const s = find("sites", marker),
      l = find("links", marker);
    zone = s ? s.zone : l.a;
    tab = "zones";
    item = marker;
    render();
    (panel.querySelector(".link-options") || panel.querySelector(".active"))?.scrollIntoView({ block: "nearest" });
    return;
  }
  if (!id) return;
  if (mode === "paint") {
    zone = id;
    if (selected().side !== paintSide) {
      remember();
      selected().side = paintSide;
    }
    render(true);
    return;
  }
  if (mode === "merge" && zone !== id && selected().battle && find("zones", id).battle &&
      !confirm("两个地块都已设计内部战斗地图。合并只保留当前选中地块的布局，继续合并？")) return;
  if (mode === "merge" || mode === "link") return spatial(mode, { other: id, xy });
  if (mode === "group") {
    zone = id;
    create("groups");
    return;
  }
  const seaSite = mode === "navalRefit" || mode === "seaAirport";
  if (seaSite || mode === "port" || mode === "airport") {
    if (find("zones", id).terrain !== (seaSite ? "sea" : "land"))
      throw Error(seaSite ? "请选择海域区块" : "请选择陆地区块");
    const s = { id: moving || uid("s"), zone: id, kind: mode, xy };
    remember();
    if (moving) Object.assign(find("sites", moving), s);
    else doc.sites.push(s);
    moving = "";
    zone = id;
    item = s.id;
    mode = "pick";
    tab = "zones";
    visible.add("sites");
    $("options").querySelector("[value=sites]").checked = true;
    render();
    return;
  }
  zone = id;
  reset();
}
board.onpointerdown = (e) => {
  if (busy || !doc || e.button > 1) return;
  const marker = e.target.closest("[data-marker]")?.dataset.marker;
  drag = {
    x: e.clientX,
    y: e.clientY,
    dx,
    dy,
    id: e.target.dataset.zone,
    marker,
    xy: world(e),
    moved: false,
  };
  board.setPointerCapture(e.pointerId);
};
board.onpointermove = (e) => {
  if (!doc) return;
  if (drag) {
    const u = e.clientX - drag.x,
      v = e.clientY - drag.y;
    if (Math.hypot(u, v) > 4 || drag.moved) {
      drag.moved = true;
      dx = drag.dx + u;
      dy = drag.dy + v;
      board.classList.add("dragging");
      draw();
      $("tip").hidden = true;
    }
    return;
  }
  const [u, v] = local(e),
    [wx, wy] = world(e),
    [l, b, r, t] = doc.bounds;
  $("pos").textContent =
    `${(l + (wx / (doc.worldWidth ?? doc.world)) * (r - l)).toFixed(3)}°E　${(t - (wy / doc.world) * (t - b)).toFixed(3)}°N`;
  const mark = e.target.closest("[data-marker]")?.dataset.marker;
  const z = find("zones", e.target.dataset.zone),
    s = find("sites", mark),
    g = find("groups", mark),
    a = find("links", mark);
  const msg =
    (g && g.name + " · " + categories[g.category]) ||
    (s
      ? modes[s.kind] + " · " + find("zones", s.zone).name
      : a
        ? find("zones", a.a).name + " ↔ " + find("zones", a.b).name + " · " + routeModes(a)
        : z
          ? z.name +
            " · " +
            owners[z.side] +
            " · " +
            z.score +
            " 分" +
            (z.access === "open" ? "" : " · " + access[z.access])
          : "");
  $("tip").hidden = !msg;
  $("tip").textContent = msg;
  $("tip").style.left = Math.min(u + 16, board.clientWidth - $("tip").offsetWidth - 6) + "px";
  $("tip").style.top = Math.max(4, v - 46) + "px";
};
board.onpointerleave = () => {
  $("tip").hidden = true;
  $("pos").textContent = "滚轮缩放　拖动画布";
};
board.onpointerup = (e) => {
  const d = drag;
  drag = null;
  board.classList.remove("dragging");
  $("tip").hidden = true;
  if (d && !d.moved && e.button === 0) run(() => place(d.id, d.marker, d.xy));
};
board.onpointercancel = () => {
  drag = null;
  board.classList.remove("dragging");
};
board.addEventListener(
  "wheel",
  (e) => {
    e.preventDefault();
    if (doc) {
      $("tip").hidden = true;
      changeZoom(Math.exp(-e.deltaY * 0.0018), ...local(e));
    }
  },
  { passive: false },
);
$("options").innerHTML = Object.entries(layers)
  .map(
    ([k, v]) => `<label><input type="checkbox" value="${k}" ${visible.has(k) ? "checked" : ""}> ${v}</label>`,
  )
  .join("");
$("options").onchange = (e) => {
  const f = e.target;
  if (f.checked) visible.add(f.value);
  else visible.delete(f.value);
  draw();
};
new ResizeObserver(draw).observe(board);
window.onbeforeunload = (e) => {
  if (doc && snapshot() !== saved) {
    e.preventDefault();
    e.returnValue = "";
  }
};
request("open")
  .then((data) => {
    if (Array.isArray(data.catalog)) throw Error("服务版本已更新，请重新打开 RDCampaignEditor.cmd");
    doc = data.project;
    revision = data.revision;
    saved = snapshot();
    indexCatalog(data.catalog);
    zone = doc.zones.find((z) => z.source === "Fujian" || z.source === "350400")?.id || doc.zones[0].id;
    reset();
  })
  .catch((e) => {
    $("status").textContent = "载入失败";
    toast(e.message, true);
  });
