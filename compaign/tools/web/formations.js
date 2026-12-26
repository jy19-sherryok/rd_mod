"use strict";

// Name, branch, initial/max morale and cohesion, AP.
const designs = [
  ["重型合成旅主力", "ground", 8, 8, 5, 6, 2],
  ["中型合成旅", "ground", 7, 8, 4, 6, 3],
  ["轻型合成旅", "ground", 7, 8, 4, 5, 3],
  ["两栖重型突击旅", "amphibious", 8, 8, 5, 6, 3],
  ["轻型两栖突击旅", "amphibious", 7, 8, 4, 5, 3],
  ["特种空突旅", "helicopter", 8, 8, 3, 4, 5],
  ["空降旅", "airborne", 8, 8, 4, 5, 3],
  ["独立侦察部队", "ground", 7, 8, 1, 2, 5],
  ["独立陆航部队", "helicopter", 7, 8, 1, 2, 5],
  ["集团军属炮兵旅", "ground", 6, 8, 2, 3, 3],
  ["旅属拆分炮兵", "ground", 6, 6, 1, 1, 3],
  ["旅属拆分补给", "ground", 6, 6, 1, 1, 3],
  ["美军重型装甲旅", "ground", 8, 8, 5, 6, 2],
  ["美军陆战团", "amphibious", 8, 8, 4, 5, 3],
  ["台军常备装甲旅", "ground", 6, 8, 3, 5, 3],
  ["台军预备役旅", "ground", 3, 6, 1, 2, 3],
  ["航母战斗群", "fleet", 8, 8, 6, 8, 3],
  ["水面作战舰队", "fleet", 7, 8, 5, 6, 3],
  ["固定翼航空兵中队", "air", 6, 8, 0, 0, 7],
].map(([name, category, morale, maxMorale, cohesion, maxCohesion, ap], i) => ({
  id: i, name, category,
  stats: { category, morale, maxMorale, cohesion, maxCohesion, ap, maxAP: ap,
    visionRange: /炮兵|补给/.test(name) ? 0 : 1,
    defaultVisibilityLevel: /侦察|特种/.test(name) ? 0 : name === "航母战斗群" ? 2 : 1,
    health: 3, maxHealth: 3, moveCost: 2, restCost: 2, minUnitPoints: null, canSurviveWithoutUC: true },
}));

function dualEligible(g) {
  return ["ground", "helicopter", "amphibious", "swim"].includes(g.category);
}
function sharedTransport(g, mode) {
  const ap = mode === "none" ? "default" : "yes";
  Object.assign(g.transport, {mode, initial: "base", deck: "shared", returnGroup: "", transportTemplate: "",
    loadCost: null, unloadCost: null, loadAP: ap, unloadAP: ap, loadAlamo: "default", unloadAlamo: "default"});
}
function setTransportDefaults(g, reset = false) {
  if (g.category === "swim" || (g.transport.mode === "dual" && !dualEligible(g))) sharedTransport(g, "none");
  const sea = ["amphibious", "transportShip"].includes(g.category);
  const air = ["transportPlane", "airborne"].includes(g.category);
  if (sea || air || reset) {
    g.transport.mode = sea ? "sea" : air ? "air" : "none";
    g.transport.initial = ["transportShip", "transportPlane"].includes(g.category) ? "loaded" : "base";
    if (!sea && !air) g.transport.returnGroup = "";
  }
}

let catalog, cardIndex, modelIndex, cardChoices;
let filterCountry = "";
const normalizeSearch = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const countryName = (code) => catalog.countries[code] || code;
function cardName(id, transportId) {
  return [id, transportId].filter(Boolean).map((k) => cardIndex.get(k)?.name || "#" + k).join(" ＋ ");
}
function cardSelection(id, transportId) {
  return { unit: cardName(id, transportId), unitId: id, transportId: transportId || null };
}
function indexCatalog(data) {
  catalog = data;
  cardIndex = new Map(data.units.map((u) => [u.id, u]));
  modelIndex = new Map(data.models.map((u) => [u.id, u]));
  cardChoices = [];
  for (const u of data.units) {
    const append = (tid, campaign = false) => {
      const name = cardName(u.id, tid);
      const search = normalizeSearch([name, "#" + u.id, tid ? "#" + tid : "", u.country, countryName(u.country)].join(" "));
      cardChoices.push({ ...u, name, tid, campaign, search });
    };
    append(null);
    for (const tid of new Set(u.transports)) append(tid);
    for (const tid of u.campaignTransports || []) append(tid, true);
  }
  cardChoices.sort((a, b) => Number(b.playable) - Number(a.playable) ||
    a.search.localeCompare(b.search, "en", { numeric: true }));
  if (catalog.warning) toast(catalog.warning, true);
}

function appearanceLabel(a) {
  if (!a) return "沿用编制模板";
  const model = (a.kind === "mesh" ? modelIndex : cardIndex).get(a.id);
  return (model?.name || a.name) + " · #" + a.id;
}
function formationOptions(g) {
  return (
    row(button("formationDesign", "设计模板", "", "primary"),
        button("formationStock", "二次朝战 · " + catalog.presets.length)) +
    row(button("formationSave", "保存为模板"),
        button("formationLibrary", "我的模板 · " + doc.formationTemplates.length)) +
    field(g, "template", "原版编制 ID（可留空）") +
    '<div class="card"><small>战略棋子外形</small><div class="model-title">' +
    esc(appearanceLabel(g.appearance)) + "</div>" +
    row(button("formationModel", "指定棋子外形"),
        g.appearance ? button("formationClear", "恢复默认") : "") + "</div>"
  );
}

// ProductionPrice[0] includes one paired transporter per main unit for deck
// pricing. The battle loss check itself counts only eligible main units.
function unitPoints(u) {
  let id = u.unitId;
  if (!id && u.unit) {
    const text = u.unit.trim();
    const match = text.match(/^#(\d+)(?:\s|$)|^(\d+)$/);
    if (match) id = Number(match[1] || match[2]);
    else {
      const hits = catalog.units.filter((x) => x.name.toLowerCase() === text.toLowerCase());
      if (hits.length === 1) id = hits[0].id;
    }
  }
  const main = cardIndex.get(id)?.price;
  const carrier = u.transportId ? cardIndex.get(u.transportId)?.price : 0;
  const price = main == null || carrier == null ? null : main + carrier;
  const valid = Number.isSafeInteger(u.count) && u.count > 0;
  return { main: valid && main != null ? main * u.count : null,
    total: valid && price != null ? price * u.count : null, price };
}

function formationPoints(g) {
  const inherited = !g.units.length && String(g.template || "").trim();
  const rows = inherited ? catalog.inherited?.[inherited]?.map(([unitId, transportId, amounts]) =>
    ({ unitId, transportId, count: amounts.reduce((a, b) => a + b, 0) })).filter((r) => r.count) : g.units;
  let total = 0, main = 0, unknown = 0, unknownMain = 0;
  for (const u of rows || []) {
    const cost = unitPoints(u);
    if (cost.total == null) unknown++;
    else total += cost.total;
    if (cost.main == null) unknownMain++;
    else main += cost.main;
  }
  const mainOnly = g.survivalBase === "main";
  const base = !rows || (mainOnly ? unknownMain : unknown) ? null : mainOnly ? main : total;
  return { main, total, inherited, unknown, unknownMain, base, missing: !rows };
}

function syncPoints(g, points = formationPoints(g)) {
  if (g.minUnitPercent != null) {
    // Ceil so a fractional minimum cannot be satisfied by rounding down.
    g.minUnitPoints = g.minUnitPercent === 0 ? 0 :
      points.base ? Math.ceil(Number((points.base * g.minUnitPercent / 100).toFixed(8))) : null;
  }
  return points;
}

function priceLabel(u) {
  const { price, total } = unitPoints(u);
  return total == null ? "未计价" : `单价 ${price} · 小计 ${total.toLocaleString("en-US")}`;
}

function scoreView(g) {
  return `<div class="formation-score">
    <div class="score-bar"><strong id="total-points"></strong><small id="main-points"></small></div>
    <div class="row">
      <label>最小允许存续分数<input type="number" min="0" max="2147483647" data-key="minUnitPoints" placeholder="沿用模板"></label>
      <label>最小允许存续百分比 (%)<input type="number" min="0" max="100" step="any" data-key="minUnitPercent" placeholder="0–100"></label>
    </div>
    <div class="score-bar"><select aria-label="存续百分比基数" data-key="survivalBase">
      <option value="total">按总分</option><option value="main" ${g.survivalBase === "main" ? "selected" : ""}>按主单位分</option>
    </select><small id="points-hint"></small></div></div>`;
}

function showPoints(g, editing = "") {
  const points = syncPoints(g);
  const { total, main, inherited, unknown, unknownMain, base, missing } = points;
  const ratio = g.minUnitPercent != null;
  const pct = ratio ? g.minUnitPercent :
    base && g.minUnitPoints != null ? Number((100 * g.minUnitPoints / base).toFixed(4)) : "";
  const fmt = (n) => n.toLocaleString("en-US");
  $("total-points").textContent = "棋子总分 " + (missing ? "—" : fmt(total) + (unknown ? " +" : ""));
  $("main-points").textContent = (inherited ? "继承 · " : "") + "主单位 " +
    (missing ? "—" : fmt(main) + (unknownMain ? " +" : ""));
  for (const [key, value] of [["minUnitPoints", g.minUnitPoints], ["minUnitPercent", pct]]) {
    if (editing !== key) panel.querySelector('[data-key="' + key + '"]').value = value ?? "";
  }
  const hint = $("points-hint");
  const over = g.minUnitPoints != null && !unknownMain && !missing && g.minUnitPoints > main;
  hint.textContent = missing ? "原版 ID 未匹配，暂无法换算" : unknown ? unknown + " 项未计价，合计不完整" :
    over ? "门槛超过主单位分" : !base ? "有分值后自动换算" :
    ratio ? "固定百分比 · 分数向上取整" : g.minUnitPoints != null ? "固定分数 · 比例随总分变化" : "战损判定只计主单位";
  hint.classList.toggle("gold", Boolean(unknown || missing || over));
}

function previewPoints(input) {
  const key = input.dataset.key;
  if (!key || tab !== "groups" || !item || busy) return;
  const g = structuredClone(current());
  if (key === "minUnitPoints" || key === "minUnitPercent") {
    if (!input.validity.valid) return;
    g.minUnitPercent = g.minUnitPoints = null;
    g[key] = input.value === "" ? null : Number(input.value);
  } else if (key === "template") g.template = input.value;
  else if (/^units\/\d+\/(count|unit)$/.test(key)) {
    const [, i, field] = key.split("/");
    const unit = g.units[i];
    unit[field] = field === "count" ? Number(input.value) : input.value;
    input.closest(".roster-card").querySelector(".unit-cost").textContent = priceLabel(unit);
  } else return;
  showPoints(g, key);
}

function editThreshold(input) {
  const key = input.dataset.key, g = current();
  if (!input.validity.valid) {
    toast(key === "minUnitPoints" ? "存续分数须为非负整数" : "请输入 0 到 100 之间的百分比", true);
    showPoints(g);
    return;
  }
  remember();
  g.minUnitPoints = g.minUnitPercent = null;
  g[key] = input.value === "" ? null : Number(input.value);
  showPoints(g);
  status();
}

const levels = { 0: "新兵", 1: "受训", 2: "熟练", 3: "老练", 4: "精英" };
const rosterOrder = ["后勤", "步兵", "火炮", "防空", "坦克", "侦察", "车辆", "直升机", "固定翼", "空运", "海军", "其他"];
let compactGroup = null;

function compactRoster(g) {
  const inherited = !g.units.length && String(g.template || "").trim();
  const units = inherited ? catalog.inherited?.[inherited]?.flatMap(([unitId, transportId, amounts]) =>
    amounts.flatMap((count, level) => count ? [{ unitId, transportId, count, level }] : [])) : g.units;
  if (!units) return note("未找到对应的原版编制，无法显示继承清单。");
  if (!units.length) return note("尚未添加单位。");
  // Keep original indices for editing. Sorting never rewrites the project or its templates.
  const sections = new Map(rosterOrder.map((name) => [name, []]));
  let count = 0;
  units.forEach((u, index) => {
    const card = cardIndex.get(u.unitId);
    const name = card && (!u.transportId || cardIndex.has(u.transportId))
      ? cardName(u.unitId, u.transportId) : u.unit || cardName(u.unitId, u.transportId) || "未命名单位";
    (sections.get(card?.category) || sections.get("其他")).push({ ...u, name, index });
    count += u.count;
  });
  let html = `<div class="roster-summary"><strong>${inherited ? "继承 · " : ""}${count} 个主单位</strong>
    <small>${inherited ? "模板只读" : "点选一行可编辑"}</small></div>`;
  const collator = new Intl.Collator("zh-CN", { numeric: true, sensitivity: "base" });
  for (const [name, rows] of sections) {
    if (!rows.length) continue;
    rows.sort((a, b) => collator.compare(a.name, b.name) || b.level - a.level);
    html += `<section class="roster-section"><h3>${name} · ${rows.reduce((n, u) => n + u.count, 0)}</h3>`;
    for (const u of rows) {
      const cost = unitPoints(u).total;
      const body = `<b>×${u.count}</b><span>${esc(u.name)}</span><small>${levels[u.level]}</small>
        <small>${cost == null ? "—" : cost.toLocaleString("en-US") + " 分"}</small>`;
      html += inherited ? `<div class="roster-line">${body}</div>` :
        button("formationEditLine", body, u.index, "roster-line");
    }
    html += "</section>";
  }
  return html;
}

function rosterView(g) {
  const compact = compactGroup === g.id;
  const tools = button("formationArrange", compact ? "展开编辑" : "整理") + button("unit", "＋ 单位", "", "primary");
  let html = '<hr><div class="roster-head">' + heading("单位清单" + (g.units.length ? " · " + g.units.length : ""),
    '<div class="roster-actions">' + tools + "</div>") + "</div>";
  if (compact) return html + compactRoster(g);
  html +=
    note("清单为空时沿用模板。主单位在前，配套载具或舰载机在后。") +
    button("formationManual", "手动填写单位", "", "full");
  g.units.forEach((u, i) => {
    const f = (key, label, opts) => field(u, key, label, opts, "units/" + i + "/");
    const known = u.unitId && cardIndex.has(u.unitId) && (!u.transportId || cardIndex.has(u.transportId));
    const title = u.unitId
      ? `<b>${esc(known ? cardName(u.unitId, u.transportId) : u.unit)}</b>
         <small class="unit-ref">${known ? esc(countryName(cardIndex.get(u.unitId).country)) : "目录未收录"}
         · #${esc(u.unitId)}${u.transportId ? " ＋ #" + esc(u.transportId) : ""}</small>`
      : f("unit", "自定义名称或编号");
    html += '<div class="card roster-card">' + title + '<small class="unit-cost">' + priceLabel(u) + '</small>' +
      row(f("count", "数量"), f("level", "经验", levels), button("unit", "更换", i),
          button("removeUnit", "移除", i, "danger")) + "</div>";
  });
  return html + (g.units.length ? button("unit", "＋ 继续添加单位", "", "full") : "");
}

function formationAction(action, arg) {
  switch (action) {
    case "formationSummary":
    case "formationArrange":
      compactGroup = action === "formationArrange" && compactGroup === item ? null : item;
      render(true);
      panel.querySelector(".roster-head").scrollIntoView({ block: "start" });
      break;
    case "formationEditLine": {
      compactGroup = null;
      render(true);
      const input = panel.querySelector(`[data-key="units/${arg}/count"]`);
      input.scrollIntoView({ block: "center" });
      input.focus({ preventScroll: true });
      input.select();
      break;
    }
    case "formationCommand": return commandLibrary(true);
    case "formationSave": return saveDesign();
    case "formationLibrary": return designLibrary(false);
    case "formationNew": return designLibrary(true);
    case "formationModel": return openPicker("model");
    case "formationStock": return openPicker("stock");
    case "formationDesign": return openPicker("design");
    case "formationClear":
      remember();
      current().appearance = null;
      render(true);
      break;
    case "formationManual":
      compactGroup = null;
      remember();
      current().units.push({ unit: "", count: 1, level: 1 });
      render(true);
      panel.querySelector('[data-key="units/' + (current().units.length - 1) + '/unit"]').focus();
      break;
  }
}

// Only standalone design data travels with a template. A deployment, AI and
// unload destination all refer to specific objects in the current scenario.
function portableDesign(g) {
  const keys = [...statKeys, "minUnitPercent", "survivalBase", "category", "canSurviveWithoutUC", "template", "appearance",
    "notes", "units", "transport", "plannedUnits", "strategicHull"];
  const copy = structuredClone(Object.fromEntries(keys.map((key) => [key, g[key]])));
  copy.transport.returnGroup = "";
  return copy;
}

function libraryDialog(title, content) {
  const dialog = $("library");
  dialog.innerHTML = heading(title, '<button id="library-close">关闭</button>') + content;
  $("library-close").onclick = () => dialog.close();
  dialog.showModal();
  return dialog;
}

function saveDesign() {
  const g = current();
  const dialog = libraryDialog("保存为模板",
    '<form id="design-form"><label>模板名称<input id="design-name" required maxlength="100" value="' +
    esc(g.name) + '"></label>' +
    note("保留单位、外形、编制大类、属性、运输设置、原版 ID 和备注。出场、AI 与卸载对象独立设置。") +
    '<label><input id="write-project" type="checkbox" checked> 同时保存整个项目到磁盘</label>' +
    '<p class="gold" id="design-notice"></p><button class="primary full" id="design-submit">保存模板</button></form>');
  const input = $("design-name"), templates = doc.formationTemplates;
  const existing = () => templates.find((p) => p.name.trim().toLowerCase() === input.value.trim().toLowerCase());
  const refresh = () => {
    $("design-submit").disabled = !input.value.trim();
    $("design-submit").textContent = existing() ? "更新同名模板" : "保存新模板";
    $("design-notice").textContent = existing() ? "同名模板将更新，已创建的棋子不受影响。" : "";
  };
  input.oninput = refresh;
  input.select();
  refresh();
  $("design-form").onsubmit = (e) => {
    e.preventDefault();
    const name = input.value.trim(), prev = existing();
    if (!name || busy) return;
    if (prev?.virtual) {
      $("design-notice").textContent = "虚拟上级由下属汇总。请另取模板名或修改下属。";
      return;
    }
    if (g.units.some((u) => !u.unit.trim())) {
      $("design-notice").textContent = "请先补全单位名称或移除空白条目。";
      return;
    }
    const write = $("write-project").checked;
    run(async () => {
      const design = { ...prev, ...portableDesign(g), id: prev?.id || uid("tpl"), side: g.side, name };
      const next = structuredClone(doc);
      if (prev) next.formationTemplates[templates.indexOf(prev)] = design;
      else next.formationTemplates.push(design);
      let data;
      try {
        data = await request(write ? "save" : "check", { project: next, revision });
      } catch (error) {
        $("design-notice").textContent = error.message;
        return;
      }
      remember();
      doc = next;
      if (write) {
        revision = data.revision;
        saved = snapshot();
      }
      dialog.close();
      render(true);
      toast(write ? "已保存模板和战役项目" : "模板已加入画布，保存项目后写入磁盘");
    });
  };
}

function designLibrary(createNew) {
  const templates = doc.formationTemplates;
  if (templates.some(p => p.virtual)) return commandLibrary(createNew);
  const dialog = libraryDialog(createNew ? "从模板新建" : "我的模板",
    note(createNew ? "在「" + esc(selected().name) + "」新建独立棋子，沿用模板阵营。" :
      "套用后替换编制属性、外形、运输设置、备注和单位。保留当前名称、阵营、出场与 AI。") +
    '<input type="search" id="library-query" placeholder="搜索模板" aria-label="搜索模板"><div id="saved-designs"></div>');
  const list = $("saved-designs");
  function refresh() {
    const q = normalizeSearch($("library-query").value.trim());
    list.innerHTML = templates.filter((p) => normalizeSearch(p.name).includes(q)).map((p) =>
      `<div class="choice"><div><strong>${esc(p.name)}</strong><small>${esc(sides[p.side])} · ${esc(categories[p.category])} · ${p.units.length} 项</small>
       <p>${esc(profileLine(p))}</p><small>外形 · ${esc(appearanceLabel(p.appearance))}</small></div>
       <button data-apply="${esc(p.id)}">${createNew ? "新建" : "套用"}</button>
       <button data-drop="${esc(p.id)}" class="danger">删除</button></div>`
    ).join("") || note(templates.length ? "没有匹配的模板。" : "在编制详情中点「保存为模板」即可加入这里。");
  }
  list.onclick = (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    const p = templates.find((t) => t.id === (b.dataset.apply || b.dataset.drop));
    if (!p) return;
    if (b.dataset.drop) {
      if (!confirm("删除模板「" + p.name + "」？已创建的棋子会保留。")) return;
      remember();
      templates.splice(templates.indexOf(p), 1);
      refresh();
      render(true);
      return;
    }
    dialog.close();
    if (createNew) create("groups", p);
    else {
      remember();
      Object.assign(current(), portableDesign(p));
      render(true);
      toast("已套用「" + p.name + "」，可继续编辑或撤销");
    }
  };
  $("library-query").oninput = refresh;
  refresh();
  $("library-query").focus();
}

function profileLine(s) {
  const value = (x) => x ?? "—";
  const pair = (a, b) => value(s[a]) + "/" + value(s[b]);
  const uc = s.canSurviveWithoutUC == null ? "继承" : s.canSurviveWithoutUC ? "允许" : "不允许";
  return stats.map(([a, b, title]) => title + " " + pair(a, b)).join("　") +
    "　视野 / 可见等级 " + pair("visionRange", "defaultVisibilityLevel") +
    " " + (["Invisible", "Spotted", "FullyRevealed"][s.defaultVisibilityLevel] || "") +
    "　移动 / 休整 " + pair("moveCost", "restCost") + "　存续 " + value(s.minUnitPoints) + "　无指挥 " + uc;
}

// A modal keeps the search, country and pagination independent of the saved project.
function openPicker(kind, replace = "") {
  const picker = $("picker"), g = current();
  const design = kind === "design", stock = kind === "stock", model = kind === "model";
  const title = { unit: replace === "" ? "添加单位" : "更换单位", model: "指定棋子外形", stock: "二次朝战模板", design: "套用设计模板" }[kind];
  const rows = design ? designs : stock ? catalog.presets : model ? [...catalog.models, ...cardChoices] : cardChoices;
  const option = (v, title) => `<option value="${esc(v)}">${esc(title)}</option>`;
  const codes = [...new Set(rows.map((o) => o.country))].filter(Boolean).sort();
  const countries = codes.map((c) => option(c, countryName(c) + " · " + c)).join("");
  const types = [...new Set(rows.map((o) => o.category))].filter(Boolean).sort();
  const category = types.map((c) => option(c, design ? categories[c] : c)).join("");
  const hint = design ? "套用大类、转换方式和开局属性。最低存续点值沿用模板，默认允许无指挥单位存续。"
    : stock ? "套用数值和存续规则。原版未写无指挥存续时保留当前选择。原版 ID、编制大类和外形保持不变。"
    : model ? "选中单个单位作为棋子外形，不改变单位清单。组合可分别选用主单位或载具。"
    : "按主单位国家筛选。可搜索主单位或载具的名称和编号。标注“战役”的组合来自二次朝战卡组。";
  picker.innerHTML = heading(title, '<button id="picker-close">关闭</button>') +
    '<div class="picker-filters"><input type="search" id="picker-query" aria-label="搜索" placeholder="搜索名称或编号">' +
    (countries ? '<select id="picker-country" aria-label="筛选国家"><option value="">全部国家</option>' + countries + "</select>" : "") +
    (category ? '<select id="picker-type" aria-label="筛选类型"><option value="">所有类型</option>' + category + "</select>" : "") +
    (design || stock ? "" : '<select id="picker-load" aria-label="装载方式"><option value="">全部组合</option><option value="loaded">仅装载组合</option><option value="solo">仅单体</option></select>') +
    "</div>" + note(hint) +
    (stock ? '<label><input type="checkbox" id="copy-roster"> 同时带入单位清单' +
      (g.units.length ? "（将替换当前清单）" : "") + "</label>" : "") +
    '<div id="picker-list"></div><div class="picker-footer"><small id="picker-count"></small>' +
    '<button id="picker-prev">上一页</button><button id="picker-next">下一页</button></div>';
  const query = $("picker-query"), country = $("picker-country"), type = $("picker-type"), load = $("picker-load");
  if (country && codes.includes(filterCountry)) country.value = filterCountry;
  const list = $("picker-list"), perPage = 60;
  let results, page = 0;

  function line(r, i) {
    const right = (label, secondary = false) =>
      `<button data-pick="${i}" data-secondary="${secondary}">${label}</button>`;
    let meta, extra = "", buttons;
    if (stock || design) {
      meta = design ? categories[r.category] : countryName(r.country) + " · #" + r.id +
        (r.fallback ? " · 原名缺失，按单位标识" : "");
      if (stock) extra = r.roster.map(([id, tid, levels]) => cardName(id, tid) + " ×" +
        levels.reduce((a, b) => a + b, 0)).join("、");
      buttons = right("套用");
    } else {
      const price = unitPoints({ unitId: r.id, transportId: r.tid, count: 1 }).price;
      meta = [countryName(r.country), r.category,
        model ? "" : price == null ? "未计价" : price + " 分",
        "#" + r.id + (r.tid ? " ＋ #" + r.tid : ""), r.campaign ? "战役" : "",
        r.playable === false ? "非组卡" : "",
        ...(r.tags || []).map((t) => ({ command: "指挥", reco1: "侦察 1", reco2: "侦察 2", reco3: "侦察 3" })[t]),
      ].filter(Boolean).join(" · ");
      buttons = model && r.tid ? right("选前者") + right("选后者", true) : right(kind === "unit" && replace === "" ? "添加" : "选用");
    }
    return `<div class="choice"><div><strong>${esc(r.name)}</strong> <small>${esc(meta)}</small>
      ${r.stats ? "<p>" + esc(profileLine(r.stats)) + "</p>" : ""}
      ${extra ? "<small>" + esc(extra) + "</small>" : ""}</div>${buttons}</div>`;
  }

  function show() {
    const start = page * perPage;
    list.innerHTML = results.slice(start, start + perPage).map(line).join("") || note("没有匹配项，请更换条件。");
    list.scrollTop = 0;
    $("picker-count").textContent = results.length
      ? `${start + 1}–${Math.min(start + perPage, results.length)} / ${results.length}` : "0 项";
    $("picker-prev").disabled = !page;
    $("picker-next").disabled = start + perPage >= results.length;
  }
  function filter() {
    const terms = normalizeSearch(query.value.trim()).split(/\s+/);
    results = rows.filter((r) => {
      if (country?.value && r.country !== country.value) return false;
      if (type?.value && r.category !== type.value) return false;
      if (load?.value && Boolean(r.tid) !== (load.value === "loaded")) return false;
      const text = r.search || normalizeSearch(r.name + " #" + r.id);
      return terms.every((s) => text.includes(s));
    });
    page = 0;
    show();
  }
  picker.oninput = (e) => {
    if (e.target.id === "copy-roster") return;
    if (e.target === country) filterCountry = country.value;
    filter();
  };
  $("picker-prev").onclick = () => { page--; show(); };
  $("picker-next").onclick = () => { page++; show(); };
  $("picker-close").onclick = () => picker.close();
  list.onclick = (e) => {
    const b = e.target.closest("[data-pick]");
    if (!b) return;
    const r = results[page * perPage + Number(b.dataset.pick)];
    remember();
    if (design || stock) {
      Object.assign(g, r.stats, { canSurviveWithoutUC: r.stats.canSurviveWithoutUC ?? g.canSurviveWithoutUC });
      g.minUnitPercent = null;
      if (design) setTransportDefaults(g, true);
      if (stock && $("copy-roster").checked) {
        g.units = r.roster.flatMap(([id, tid, levels]) =>
          levels.flatMap((count, level) => count ? [{ ...cardSelection(id, tid), count, level }] : []));
      }
    } else if (model) {
      const target = b.dataset.secondary === "true" ? cardIndex.get(r.tid) : r.mesh ? r : cardIndex.get(r.id);
      g.appearance = { kind: r.mesh ? "mesh" : "unit", id: target.id, name: target.name };
    } else {
      compactGroup = null;
      const choice = cardSelection(r.id, r.tid);
      if (replace === "") g.units.push({ ...choice, count: 1, level: 1 });
      else Object.assign(g.units[replace], choice);
    }
    picker.close();
    render(true);
    if (kind === "unit") panel.querySelectorAll(".roster-card")[replace === "" ? g.units.length - 1 : +replace]
      .scrollIntoView({ block: "nearest" });
    if (stock || design) toast("已套用「" + r.name + "」，可继续编辑或撤销");
  };
  filter();
  picker.showModal();
  query.focus();
}
