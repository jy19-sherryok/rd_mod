"use strict";

// Only leaf templates own inventory. The combined view is a disposable copy.
function commandTree(templates) {
  const byId = new Map(templates.map(p => [p.id, p]));
  const children = new Map();
  for (const p of templates) {
    const key = p.parentId || "";
    if (!children.has(key)) children.set(key, []);
    children.get(key).push(p);
  }
  const direct = p => children.get(p?.id || "") || [];
  const cache = new Map();
  function combined(p) {
    if (!p.virtual) return p;
    if (cache.has(p)) return cache.get(p);
    const units = new Map(), planned = new Map();
    for (const sub of direct(p)) {
      const child = combined(sub);
      for (const u of child.units) {
        const key = [u.unitId, u.transportId, u.level, u.unit].join("|");
        if (!units.has(key)) units.set(key, { ...u, count: 0 });
        units.get(key).count += u.count;
      }
      for (const u of child.plannedUnits || []) {
        const key = [u.code, u.price, u.notes].join("|");
        if (!planned.has(key)) planned.set(key, { ...u, count: 0 });
        planned.get(key).count += u.count;
      }
    }
    const view = { ...p, units: [...units.values()], plannedUnits: [...planned.values()] };
    cache.set(p, view);
    return view;
  }
  return { byId, direct, combined };
}

function hullView(g) {
  const h = g.strategicHull;
  return h ? '<div class="card"><b class="gold">战略舰体 · ' + esc(h.name) + ' ×' + h.count +
    '</b><br><small>只作海军棋子，战术战斗仅带下列载荷。舰体不计入点值。</small></div>' : "";
}

function plannedView(g) {
  if (!g.plannedUnits?.length) return hullView(g);
  return hullView(g) + '<div class="card"><b class="gold">拟增单位 · 不计入兵牌总分</b>' +
    g.plannedUnits.map(u => `<p>${esc(u.name)} ×${u.count} · 暂估 ${u.price * u.count} 分<br>
      <small>${esc(u.notes)}</small></p>`).join("") + "</div>";
}

function commandLibrary(createNew) {
  const dialog = $("command"), presets = doc.formationTemplates;
  let tree = commandTree(presets);
  const roots = () => [...tree.direct()].sort((a,b) => Number(!!b.virtual) - Number(!!a.virtual));
  let focus = roots()[0];
  const expanded = new Set([focus?.id]);
  const nations = { US: "美军", TW: "台军", CHI: "解放军", JAP: "日本自卫队", custom: "其他模板" };
  const fmt = n => n.toLocaleString("en-US");
  const sum = (rows, value) => rows.reduce((n,r) => n + value(r), 0);
  const count = rows => sum(rows, r => r.count);
  const price = p => {
    const s = formationPoints(p);
    return s.missing ? "—" : fmt(s.total) + (s.unknown ? " ＋ ?" : "");
  };
  dialog.innerHTML = heading("指挥序列", '<button id="cmd-close">关闭</button>') +
    '<div class="cmd-filters"><select aria-label="选择部队" id="cmd-nation"><option value="">全部部队</option>' +
    Object.entries(nations).map(([k,v]) => `<option value="${k}">${v}</option>`).join("") +
    '</select><input type="search" id="cmd-search" placeholder="搜索编制、兵牌、编号或拟增单位" aria-label="搜索指挥序列">' +
    '<label><input type="checkbox" id="cmd-plans"> 仅含拟增</label>' +
    '<label><input type="checkbox" id="cmd-ships"> 舰队与船团</label><button id="cmd-expand">全部展开</button></div>' +
    '<div class="cmd-grid"><div id="cmd-tree"></div><div id="cmd-detail"></div></div>' +
    '<div class="cmd-bottom"><small id="cmd-info"></small><small>修改数量后请保存项目。新建或套用只复制当前选择，不会连带生成下属。</small></div>';
  const pane = $("cmd-detail"), list = $("cmd-tree"), query = $("cmd-search");
  function trail(p) {
    const path = [];
    while (p) {
      path.unshift(p);
      p = tree.byId.get(p.parentId);
    }
    return path;
  }
  function detail() {
    if (!focus) {
      pane.innerHTML = note(presets.length ? "没有匹配结果。" : "请先在编制详情中保存模板。");
      return;
    }
    const view = tree.combined(focus), subs = tree.direct(focus), plans = view.plannedUnits || [];
    const path = trail(focus).map(p => `<button data-node="${p.id}">${esc(p.name)}</button>`).join(" › ");
    const rides = sum(view.units, u => u.transportId ? u.count : 0);
    const label = createNew ? "在" + selected().name + "新建" : "套用至" + current().name;
    const escorts = presets.filter(p => p.convoyId === focus.id);
    const related = focus.convoyId ? [tree.byId.get(focus.convoyId)] : escorts;
    const wings = focus.airWingId ? [tree.byId.get(focus.airWingId)] :
      presets.filter(p => p.airWingId === focus.id);
    const canDelete = !focus.virtual && !escorts.length && (!focus.parentId || tree.direct(tree.byId.get(focus.parentId)).length > 1);
    const amount = (u, i, type) => focus.virtual ? fmt(u.count) :
      `<input type="number" min="1" max="9999" value="${u.count}" data-index="${i}" data-bucket="${type}"
          aria-label="${esc(u.unit || u.name)}数量">`;
    pane.innerHTML = `<div class="cmd-path">${path}</div>
      <div class="heading"><h2>${esc(view.name)}</h2><small>${esc(view.id)}</small></div>
      <p class="cmd-label">${esc(nations[view.nation] || sides[view.side])}　·　${esc(view.role || categories[view.category])}　·　
      ${focus.virtual ? "虚拟上级 · " + subs.length + " 个直属编制" : "独立编制"}</p>
      <div class="cmd-stats"><span>主单位<b>${fmt(count(view.units))}</b></span><span>搭乘<b>${fmt(rides)}</b></span>
      <span>含载具点值<b>${price(view)}</b></span><span>拟增估分<b>${fmt(sum(plans,u => u.price*u.count))}</b></span></div>
      ${hullView(view)}
      ${related.length ? '<div class="cmd-path">独立' + (focus.convoyId ? '船团' : '舰队') + ' · ' +
        related.map(p => `<button data-node="${p.id}">${esc(p.name)}</button>`).join(" ") + '</div>' : ""}
      ${wings.length ? '<div class="cmd-path">' + (focus.airWingId ? '舰载机群' : '所属母舰') + ' · ' +
        wings.map(p => `<button data-node="${p.id}">${esc(p.name)}</button>`).join(" ") + '</div>' : ""}
      <p>${esc(view.notes)}</p><small>${esc(profileLine(view))}</small>
      <div class="cmd-actions"><button data-apply="${focus.id}" class="primary">${esc(label)}${focus.virtual ? " · 合为一棋" : ""}</button>
      ${canDelete ? '<button class="danger" data-drop="' + focus.id + '">删除模板</button>' : ""}</div>
      ${subs.length ? '<h3>直属编制</h3>' + subs.map(p => {
        const c = tree.combined(p);
        return `<button class="cmd-sub" data-node="${p.id}"><strong>${esc(p.name)}</strong>
          <small>${esc(p.role)} · ${count(c.units)} 个${c.plannedUnits?.length ? " · 有拟增" : ""}</small>
          <b>${price(c)} 分 ›</b></button>`;
      }).join("") : ""}
      ${plans.length ? '<h3 class="gold">拟增单位 · 单独估分</h3>' + plans.map((u,i) =>
        `<div class="cmd-line"><div><b>${esc(u.name)}</b><br><small>${esc(u.notes)}</small></div>
        <span>暂估 ${fmt(u.price)}</span>${amount(u,i,"plannedUnits")}<b>${fmt(u.price*u.count)}</b></div>`).join("") : ""}
      <h3>${focus.virtual ? "下属库存汇总 · 在下属中修改" : "兵牌库存 · 可修改数量"}</h3>
      <div class="cmd-line"><small>主单位 ＋ 载具</small><small>经验</small><small>数量</small><small>点值</small></div>
      ${view.units.map((u,i) => `<div class="cmd-line"><div>${esc(u.unit)}<br><small>${[u.unitId,u.transportId].filter(Boolean).join(" ＋ ")}</small></div>
        <span>${levels[u.level]}</span>${amount(u,i,"units")}<b>${fmt(unitPoints(u).total ?? "—")}</b></div>`).join("")}`;
  }
  function refresh() {
    const country = $("cmd-nation").value, words = normalizeSearch(query.value.trim()).split(/\s+/);
    const planned = $("cmd-plans").checked, visible = new Set(), matches = new Set();
    const ships = $("cmd-ships").checked;
    const convoys = new Set(presets.map(p => p.convoyId).filter(Boolean));
    const wings = new Set(presets.map(p => p.airWingId).filter(Boolean));
    const filtering = planned || ships || query.value.trim();
    for (const p of presets) {
      if (country && country !== (p.nation || "custom")) continue;
      if (planned && !p.plannedUnits?.length) continue;
      if (ships && p.category !== "fleet" && !convoys.has(p.id) && !trail(p).some(a => wings.has(a.id))) continue;
      const text = normalizeSearch([p.name, p.id, p.role, p.notes, p.strategicHull?.name, ...p.units.map(u =>
        [u.unit, u.unitId, u.transportId].join(" ")), ...(p.plannedUnits || []).map(u => u.code+" "+u.name)].join(" "));
      if (!words.every(w => text.includes(w))) continue;
      matches.add(p);
      for (const a of trail(p)) visible.add(a);
    }
    if (!visible.has(focus)) {
      focus = [...matches].sort((a,b) => Number(!!b.virtual)-Number(!!a.virtual))[0];
      for (const p of trail(focus)) if (p.virtual) expanded.add(p.id);
    }
    function branch(p, depth) {
      if (!visible.has(p)) return "";
      const open = filtering || expanded.has(p.id);
      return `<button class="cmd-node${p === focus ? " active" : ""}" data-node="${p.id}" style="padding-left:${10+depth*17}px" ${p.virtual ? 'aria-expanded="'+!!open+'"' : ""}>
        <span>${p.virtual ? open ? "▾" : "▸" : "·"}</span>${esc(p.name)}
        <small>${p.virtual ? tree.direct(p).length : p.plannedUnits?.length ? "拟增" : ""}</small></button>` +
        (open ? tree.direct(p).map(c => branch(c,depth+1)).join("") : "");
    }
    list.innerHTML = roots().map(p => branch(p,0)).join("") || note("无匹配");
    $("cmd-info").textContent = `匹配 ${matches.size} 项 · 全库 ${presets.filter(p=>p.virtual).length} 个虚拟上级`;
    $("cmd-expand").disabled = !!filtering;
    detail();
  }
  function filter() {
    focus = null;
    refresh();
    pane.scrollTop = list.scrollTop = 0;
  }
  query.oninput = filter;
  $("cmd-nation").onchange = $("cmd-plans").onchange = $("cmd-ships").onchange = filter;
  $("cmd-expand").onclick = e => {
    if (e.target.textContent === "全部展开") {
      for (const p of presets) if (p.virtual) expanded.add(p.id);
      e.target.textContent = "全部收起";
    } else {
      expanded.clear();
      focus = trail(focus)[0];
      e.target.textContent = "全部展开";
    }
    refresh();
  };
  dialog.onclick = e => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.id === "cmd-close") dialog.close();
    if (b.dataset.node) {
      const p = tree.byId.get(b.dataset.node);
      if (!list.contains(b)) {
        query.value = "";
        $("cmd-plans").checked = false;
        $("cmd-ships").checked = false;
      }
      for (const parent of trail(p).slice(0,-1)) expanded.add(parent.id);
      if (p.virtual && p === focus && list.contains(b) && expanded.has(p.id)) expanded.delete(p.id);
      else if (p.virtual) expanded.add(p.id);
      focus = p;
      refresh();
      list.querySelector(".active")?.scrollIntoView({block:"nearest"});
      pane.scrollTop = 0;
    }
    if (b.dataset.apply) {
      const snapshot = tree.combined(focus);
      dialog.close();
      if (createNew) create("groups",snapshot);
      else {
        remember();
        Object.assign(current(),portableDesign(snapshot));
        render(true);
      }
    }
    if (b.dataset.drop && confirm("删除模板「"+focus.name+"」？不影响已创建的棋子。")) {
      remember();
      presets.splice(presets.indexOf(focus),1);
      tree = commandTree(presets);
      refresh();
      render(true);
    }
  };
  pane.onchange = e => {
    const input = e.target;
    if (!input.dataset.bucket || focus.virtual) return;
    const line = focus[input.dataset.bucket][Number(input.dataset.index)];
    if (!input.value || !input.checkValidity()) { input.value = line.count; return; }
    remember();
    line.count = Number(input.value);
    syncPoints(focus);
    tree = commandTree(presets);
    // Preserve the focused input and adjacent buttons during a blur/change.
    const totals = pane.querySelectorAll(".cmd-stats b");
    totals[0].textContent = fmt(count(focus.units));
    totals[1].textContent = fmt(sum(focus.units, u => u.transportId ? u.count : 0));
    totals[2].textContent = price(focus);
    totals[3].textContent = fmt(sum(focus.plannedUnits || [], u => u.price*u.count));
    input.nextElementSibling.textContent = fmt(input.dataset.bucket === "units"
      ? unitPoints(line).total ?? "—" : line.price * line.count);
    status();
  };
  refresh();
  dialog.showModal();
  query.focus();
}
