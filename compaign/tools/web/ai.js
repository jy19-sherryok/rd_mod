"use strict";

// The editor records design intent. It never tries to simulate the game's AI.
let purchaseIndex = 0;
const aiGroupLabel = (g) =>
  (g.side === "blue" ? "蓝" : "红") + " · " + g.name + (g.arrival === "reserve" ? "（预备）" : "");
const zoneName = (id) => find("zones", id).name;
const stepZone = (s) => (s.kind === "zone" ? s.ref : find("groups", s.ref).zone);
const spawns = (g) => doc.events.filter((e) => e.action === "spawn" && e.group === g.id);

function aiOverview() {
  let html =
    heading("AI 计划", button("aiReserve", "＋ 蓝方预备", "", "primary")) +
    note("点击棋子或下方编制开始编排。虚线框表示预备，叠放的棋子可展开选择。");
  const timeline = doc.groups
    .flatMap((g) => [
      ...g.ai.purchases.map((p, i) => ({ g, i, turn: p.turn, zones: p.zones })),
      ...spawns(g).map((e) => ({ g, event: e, turn: e.turn, zones: [e.target] })),
    ])
    .sort((a, b) => a.turn - b.turn);
  if (timeline.length) {
    html += "<h3>预购与出场时间线</h3>";
    for (const { g, i, turn, zones, event } of timeline) {
      html += list(
        event ? "events" : "aiEditPurchase",
        event ? event.id : g.id + "/" + i,
        (event?.scriptRule && !turn ? "条件" : "T" + turn) + " · " + aiGroupLabel(g),
        event ? "事件" : "预购",
      );
      html += note(esc(zones.map(zoneName).join("、") + (event ? " · " + (event.scriptRule || event.name) : "")));
    }
  }
  for (const side of ["blue", "red"]) {
    const groups = doc.groups.filter((g) => g.side === side);
    html += `<hr><h3 class="${side}">${sides[side]} · ${groups.length}</h3>`;
    for (const g of groups)
      html += list(
        "ai",
        g.id,
        g.name,
        (g.arrival === "reserve" ? "预备" : "开局") +
          " · " +
          g.ai.targets.length +
          " 目标 · " +
          g.ai.purchases.length +
          " 预购",
      );
  }
  return html;
}

function aiSelect(key, text, values) {
  return (
    `<select aria-label="${text}" data-ai="${key}"><option value="">${text}</option>` +
    values.map(([id, name]) => `<option value="${esc(id)}">${esc(name)}</option>`).join("") +
    "</select>"
  );
}

function aiView() {
  if (!item) return aiOverview();
  const g = current(),
    ai = g.ai;
  const groups = doc.groups.filter((other) => other.id !== item);
  const choices = groups.map((o) => [o.id, aiGroupLabel(o) + " · " + zoneName(o.zone)]);
  let html =
    heading("AI 行为", button("tab", "全部计划", "ai")) +
    `<div class="card"><strong class="${g.side}">${esc(aiGroupLabel(g))}</strong>` +
    note(esc(zoneName(g.zone)) + " · " + categories[g.category] + (g.arrival === "start" ? " · 开局" : "")) +
    (g.scriptOrder ? note(esc(g.scriptOrder)) : "") +
    row(button("groups", "编辑编制", item), button("locate", "定位", g.zone)) +
    "</div>" +
    heading(
      "目标序列 · " + ai.targets.length,
      mode === "aiTargets"
        ? button("cancel", "完成点选", "", "active")
        : button("aiDraw", "点图编排", "", "primary"),
    ) +
    note("青色为区块，金色为跟随。编号表示次序，虚线只连接目标。") +
    row(
      aiSelect("zone", "＋ 选择区块", Object.entries(dict("zones"))),
      aiSelect("follow", "＋ 跟随棋子", choices),
    );
  if (!ai.targets.length) html += note("暂无目标。可连续点击区块和棋子，重复点击保留每一步。");
  ai.targets.forEach((s, i) => {
    const follow = s.kind === "follow";
    const label = follow ? aiGroupLabel(find("groups", s.ref)) : zoneName(s.ref);
    const control = (action, title, glyph, disabled = false) =>
      `<button data-do="${action}" data-arg="${i}" title="${title}" aria-label="${title}" ${disabled ? "disabled" : ""}>${glyph}</button>`;
    html +=
      `<div class="step"><b class="${follow ? "gold" : ""}">${i + 1}</b>` +
      button("locate", `<small>${follow ? "跟随" : "区块"}</small>${esc(label)}`, stepZone(s), "step-name") +
      control("aiUp", "上移", "↑", i === 0) +
      control("aiDown", "下移", "↓", i === ai.targets.length - 1) +
      control("aiRepeat", "重复此步", "＋") +
      control("aiRemove", "移除目标", "×") +
      "</div>";
  });
  html +=
    `<label>目标列表模式 · ObjectivesListMode<input type="number" min="0" data-key="ai/mode" placeholder="留空沿用模板" value="${esc(ai.mode)}"></label>` +
    note("原版可见省略或填 1，具体效果未确认。相同目标可重复，不折算成回合。") +
    "<hr>" +
    heading("预定购买", button("aiBuy", "＋ 预购")) +
    note("出场区可多选。独立于商店解锁，按编制所属阵营记录。");
  const events = spawns(g);
  if (ai.purchases.length && (g.arrival === "start" || events.length))
    html += '<p class="gold">已有开局或事件出场安排，请核对是否需要重复出场。</p>';
  ai.purchases.forEach((p, i) => {
    const active = mode === "aiZones" && i === purchaseIndex;
    html +=
      `<div class="card purchase ${active ? "editing" : ""}">` +
      row(
        field(p, "turn", "预购回合", null, "ai/purchases/" + i + "/"),
        active ? button("cancel", "完成选区", "", "active") : button("aiPick", "地图选区", i),
        button("aiDrop", "删除", i, "danger"),
      ) +
      '<div class="chips">' +
      p.zones.map((z) => button("aiDropZone", esc(zoneName(z)) + " ×", i + "/" + z)).join("") +
      "</div>" +
      aiSelect(
        "buy/" + i,
        "＋ 添加出场区",
        Object.entries(dict("zones")).filter(([id]) => !p.zones.includes(id)),
      ) +
      "</div>";
  });
  html +=
    "<hr>" +
    heading("剧情出场", button("aiSpawn", "＋ 出场事件")) +
    note("按剧情条件直接出现，和按回合预购分开处理。");
  for (const event of events) html += list("events", event.id, event.name, event.scriptRule || "最早 T" + event.turn);
  for (const offer of doc.shop.filter((o) => o.group === g.id))
    html += list("shop", offer.id, offer.name, "购买菜单 · " + offer.price + " 点");
  return html;
}

function openAI(id, nextMode = "aiTargets") {
  tab = "ai";
  item = id;
  zone = current().zone;
  mode = nextMode;
  points = [];
  moving = "";
  render();
}

function aiAdd(kind, ref) {
  if (kind === "follow" && ref === item) throw Error("不能跟随自己");
  remember();
  current().ai.targets.push({ kind, ref });
  if (mode === "aiZones") mode = "pick";
  render(true);
  Array.from(panel.querySelectorAll(".step")).at(-1)?.scrollIntoView({ block: "nearest" });
}

function aiToggleZone(i, id) {
  const zones = current().ai.purchases[i].zones;
  const j = zones.indexOf(id);
  if (j >= 0 && zones.length === 1) throw Error("请先添加新区块，至少保留一个出场区");
  remember();
  if (j >= 0) zones.splice(j, 1);
  else zones.push(id);
  render(true);
}

function aiPlace(id, marker) {
  if (mode === "aiZones") {
    if (id) aiToggleZone(purchaseIndex, id);
    return;
  }
  const drawing = mode === "aiTargets";
  const group = find("groups", marker);
  if (!group) {
    if (drawing && id) aiAdd("zone", id);
    return;
  }
  const gs = doc.groups.filter((g) => g.zone === group.zone);
  if (gs.length === 1) {
    if (!drawing) openAI(group.id);
    else if (group.id === item) aiAdd("zone", group.zone);
    else aiAdd("follow", group.id);
    return;
  }
  const dialog = $("stack");
  dialog.innerHTML =
    heading(zoneName(group.zone), button("aiClose", "关闭")) +
    note(drawing ? "选择要跟随的编制，或只添加所在区块。" : "选择要编辑的编制。") +
    (drawing ? button("aiZone", "添加区块 · " + esc(zoneName(group.zone)), group.zone, "full") : "") +
    gs
      .filter((g) => !drawing || g.id !== item)
      .map((g) => list(drawing ? "aiFollow" : "ai", g.id, aiGroupLabel(g), categories[g.category]))
      .join("");
  dialog.showModal();
}

function aiAction(action, arg) {
  $("stack").close();
  if (action === "aiClose") return;
  if (action === "ai") return openAI(arg);
  if (action === "aiReserve") {
    create("groups");
    Object.assign(current(), { side: "blue", arrival: "reserve" });
    render();
    return;
  }
  if (action === "aiFollow" || action === "aiZone")
    return aiAdd(action === "aiFollow" ? "follow" : "zone", arg);
  const [id, sub] = arg.split("/");
  const i = Number(id);
  if (action === "aiDropZone") return aiToggleZone(i, sub);
  if (action === "aiSpawn") {
    const g = current();
    create("events");
    Object.assign(current(), { group: g.id, side: g.side, target: g.zone, name: "出场 · " + g.name });
    render();
    return;
  }
  if (action === "aiOffer" || action === "aiBuy") {
    const offer = action === "aiOffer" ? find("shop", arg) : null;
    const g = offer ? find("groups", offer.group) : current();
    remember();
    purchaseIndex = g.ai.purchases.push({ turn: offer?.turn ?? 1, zones: [offer?.zone ?? g.zone] }) - 1;
    openAI(g.id, "aiZones");
  } else if (action === "aiEditPurchase" || action === "aiPick") {
    purchaseIndex = action === "aiPick" ? i : Number(sub);
    openAI(action === "aiPick" ? item : id, "aiZones");
  } else if (action === "aiDraw") {
    mode = "aiTargets";
    render(true);
  } else {
    const { targets, purchases } = current().ai;
    remember();
    if (action === "aiDrop") {
      purchases.splice(i, 1);
      mode = "pick";
    } else if (action === "aiRemove") targets.splice(i, 1);
    else if (action === "aiRepeat") targets.splice(i, 0, { ...targets[i] });
    else {
      const j = action === "aiUp" ? i - 1 : i + 1;
      [targets[i], targets[j]] = [targets[j], targets[i]];
    }
    render(true);
  }
  panel.querySelector(".purchase.editing")?.scrollIntoView({ block: "nearest" });
}

function aiChange(input) {
  const [kind, i] = input.dataset.ai.split("/");
  if (!input.value) return;
  if (kind === "buy") return aiToggleZone(Number(i), input.value);
  aiAdd(kind, input.value);
}

function aiOverlay(pos, reserve) {
  const g = current(),
    ai = g.ai;
  const buying = mode === "aiZones";
  const steps = buying ? ai.purchases[purchaseIndex].zones.map((ref) => ({ kind: "zone", ref })) : ai.targets;
  const pins = new Map();
  const xy = (id) => pos(find("zones", id).center);
  const path = [xy(g.zone)];
  steps.forEach((step, i) => {
    const id = stepZone(step);
    if (!pins.has(id)) pins.set(id, []);
    pins.get(id).push({ n: i + 1, follow: step.kind === "follow" });
    path.push(xy(id));
  });
  let out = '<g pointer-events="none" class="ai-route">';
  if (!buying && steps.length) {
    const coords = path.join(" ");
    out += `<polyline points="${coords}" fill="none" stroke="#0a1926aa" stroke-width="5"/>
      <polyline points="${coords}" fill="none" stroke="#98f4dd" stroke-dasharray="7 4" stroke-width="2"/>`;
  }
  for (const [id, entries] of pins) {
    const [x, y] = xy(id);
    const color = buying ? "#ffcf7e" : "#85f2de";
    const shown = entries.slice(0, 4).map((p) => ({ ...p, n: String(p.n) }));
    if (entries.length > 4) shown.push({ n: "+" + (entries.length - 4) });
    const width = shown.length * 25;
    reserve(x, y - 26, width / 2 + 4, 12);
    out += `<circle cx="${x}" cy="${y}" r="17" stroke="${color}" stroke-width="2" fill="${color}" fill-opacity=".12"/>`;
    shown.forEach(({ n, follow }, j) => {
      const u = x - width / 2 + j * 25,
        v = y - 37;
      out += `<rect x="${u}" y="${v}" width="24" height="21" rx="6" fill="${follow ? "#ffcf7e" : color}" stroke="#102337"/>
        <text x="${u + 12}" y="${v + 15}" font-size="12" text-anchor="middle" font-weight="700" fill="#0e2831">${n}</text>`;
    });
  }
  return out + "</g>";
}
