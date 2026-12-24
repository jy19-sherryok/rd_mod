import * as T from './three.module.js';
import { drawCrossing } from './bridge.js';

const $ = (id) => document.getElementById(id),
  all = (selector) => [...document.querySelectorAll(selector)];
const clamp = (v, a, b) => Math.min(b, Math.max(a, v)),
  fmt = (n) => n.toLocaleString('zh-CN');
const round = (x) => Math.round(x * 100) / 100,
  distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const icon = {
  map: 'M2 5l7-3 6 3 7-3v17l-7 3-6-3-7 3z M9 2v17M15 5v17',
  arrow: 'M4 3l16 10-7 1-4 7z',
  mountain: 'M2 19L10 4l5 9 3-5 5 11z M7 10l3 2 2-3',
  road: 'M7 3L2 21M17 3l5 18M12 3v3m0 4v4m0 4v3',
  polygon: 'M3 3h5v5H3zM16 16h5v5h-5zM8 5h12v11M16 19H5V8M10 11h4v4h-4z',
  cut: 'M10 5L3 7v13l7-2M15 4l6-1v13l-6 2M12 2v4m0 4v4m0 4v4',
  undo: 'M9 4L3 10l6 6M3 10h11q7 0 7 9',
  redo: 'M15 4l6 6-6 6M21 10H10q-7 0-7 9',
  open: 'M3 18V5h7l2 3h8v3M2 20l3-9h17l-3 9z',
  save: 'M12 3v12m-5-5 5 5 5-5M3 16v5h18v-5',
  layers: 'M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
  sat: 'M3 4h18v16H3z M3 17l6-6 5 5 3-3 4 4M16 8h.3',
  fit: 'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6',
  top: 'M4 4h16v16H4zM4 12h16M12 4v16',
  plus: 'M12 4v16M4 12h16',
  minus: 'M4 12h16',
};
all('[data-icon]').forEach((el) =>
  el.insertAdjacentHTML(
    'afterbegin',
    `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${icon[el.dataset.icon]}"/></svg>`,
  ),
);
let timer;
function toast(msg, error = false) {
  const el = $('toast');
  el.textContent = msg;
  el.classList.toggle('error', error);
  el.style.display = 'block';
  clearTimeout(timer);
  timer = setTimeout(() => (el.style.display = 'none'), error ? 6000 : 3400);
}
const post = async (path, data) => {
  const r = await fetch('/' + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  const value = await r.json();
  if (!r.ok) throw Error(value.error || '写入失败');
  return value;
};
const loadImage = async (name) => {
  const im = new Image();
  im.src = name;
  await im.decode();
  return im;
};
const canvas = $('world'),
  stage = $('stage');
const overlay = document.createElement('canvas');
overlay.style = 'position:absolute;inset:0;width:100%;height:100%;pointer-events:none';
stage.insertBefore(overlay, $('labels'));
const pen = overlay.getContext('2d');
const mapCanvas = document.createElement('canvas'),
  paint = mapCanvas.getContext('2d');
const mini = document.createElement('canvas');
mini.width = 494;
mini.height = 358;
mini.className = 'mini';
let level,
  W,
  H,
  nx,
  ny,
  dx,
  dy,
  baseZ,
  z,
  crsFrame,
  land,
  sat,
  space,
  renderer,
  camera,
  ground,
  texture,
  houses,
  crossing;
let vw,
  vh,
  fitDist,
  dist,
  focus,
  yaw = 0,
  pitch = 0.48,
  relief = 4,
  satellite = false;
let tool = 'select',
  draft = [],
  selection = null,
  cell = 0,
  cursor = null,
  drag = null,
  liveStroke = null,
  busy = false;
let history = [],
  future = [],
  strokes = [],
  roads,
  blocks,
  baseline,
  lastSaved = '';
const brush = { mode: 'raise', radius: 300, amount: 20, target: 40 };
let width = 18;
const types = {
  motorway: '高速公路',
  trunk: '快速道路',
  primary: '主干道',
  secondary: '次干道',
  tertiary: '支路',
  custom: '自绘公路',
};
const titles = {
  select: '选择与浏览',
  height: '地形高度',
  road: '勾勒公路',
  block: '划定房区',
  cut: '分割驻扎区',
};
const keys = ['select', 'height', 'road', 'block', 'cut'];
const layers = ['roads', 'blocks'];
const ray = new T.Raycaster(),
  temp = new T.Vector3();
function sample(x, y) {
  const u = clamp(x / dx, 0, nx - 1),
    v = clamp(y / dy, 0, ny - 1),
    i = Math.min(nx - 2, Math.floor(u)),
    j = Math.min(ny - 2, Math.floor(v)),
    k = i + j * nx;
  const a = u - i,
    b = v - j;
  return (z[k] * (1 - a) + z[k + 1] * a) * (1 - b) + (z[k + nx] * (1 - a) + z[k + nx + 1] * a) * b;
}
function xyz(p, alt = 0) {
  return temp.set(p[0] - W / 2, sample(...p) * relief + alt, p[1] - H / 2);
}
function project(p) {
  const v = xyz(p).project(camera);
  return [((1 + v.x) * vw) / 2, ((1 - v.y) * vh) / 2, v.z];
}
function hit(x, y) {
  ray.setFromCamera({ x: (2 * x) / vw - 1, y: 1 - (2 * y) / vh }, camera);
  const p = ray.intersectObject(ground, false)[0]?.point;
  return p ? [clamp(round(p.x + W / 2), 0, W), clamp(round(p.z + H / 2), 0, H)] : null;
}
function eventPoint(e) {
  const r = canvas.getBoundingClientRect();
  return hit(e.clientX - r.left, e.clientY - r.top);
}
function initScene() {
  renderer = new T.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: true,
    powerPreference: 'high-performance',
  });
  renderer.setPixelRatio(Math.min(1.75, window.devicePixelRatio));
  space = new T.Scene();
  camera = new T.PerspectiveCamera(36, 1, 5, 180000);
  const geo = new T.PlaneGeometry(W, H, nx - 1, ny - 1);
  geo.rotateX(-Math.PI / 2);
  mapCanvas.width = 4096;
  mapCanvas.height = Math.round((4096 * H) / W);
  texture = new T.CanvasTexture(mapCanvas);
  texture.colorSpace = T.SRGBColorSpace;
  texture.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  ground = new T.Mesh(geo, new T.MeshLambertMaterial({ map: texture, side: T.DoubleSide }));
  space.add(ground);
  space.add(new T.HemisphereLight(0xf6faff, 0xb8b5a4, 1.95));
  const sun = new T.DirectionalLight(0xffefd7, 1.75);
  sun.position.set(-0.7, 1, -0.65);
  space.add(sun);
  focus = [W / 2, H / 2];
  resize(true);
  updateGround();
  drawMap();
  home();
  new ResizeObserver(() => resize(false)).observe(stage);
}
function updateGround() {
  const geo = ground.geometry,
    attrs = geo.attributes.position;
  for (let k = 0; k < z.length; k++) attrs.setY(k, z[k] * relief);
  attrs.needsUpdate = true;
  geo.computeVertexNormals();
  geo.computeBoundingSphere();
  if (level.toUTM && level.bridges?.length) {
    crossing = drawCrossing(space, crossing, level, sample, relief);
    crossing.visible = $('showRoads').checked;
  }
  drawHouses();
  render();
}
function area(pts) {
  return (
    Math.abs(
      pts.reduce((a, p, i) => {
        const q = pts[(i + 1) % pts.length];
        return a + p[0] * q[1] - p[1] * q[0];
      }, 0),
    ) / 2
  );
}
function inside(p, pts) {
  let good = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [x, y] = pts[i],
      [a, b] = pts[j];
    if (y > p[1] !== b > p[1] && p[0] < ((a - x) * (p[1] - y)) / (b - y) + x) good = !good;
  }
  return good;
}
const center = (pts) => [0, 1].map((i) => pts.reduce((s, p) => s + p[i], 0) / pts.length);
const cells = (b) => b.cells || [b.points];
function drawHouses() {
  if (houses) {
    space.remove(houses);
    houses.geometry.dispose();
    houses.material.dispose();
    houses.dispose();
    houses = null;
  }
  if (!$('showHouses').checked) return;
  const samples = [];
  for (const b of blocks.values()) {
    for (const pts of cells(b)) {
      const mid = center(pts),
        size = Math.sqrt(area(pts));
      // The stock pair shares a common local axis. Keep proxy roofs inside its diamond.
      if (!b.cells && baseline.blocks.get(b.id) === b) {
        const angle = Math.atan2(pts[0][1] - pts[3][1], pts[0][0] - pts[3][0]);
        for (const a of [-20, 20])
          for (const t of [-21, 21]) {
            samples.push([
              mid[0] + Math.cos(angle) * a - Math.sin(angle) * t,
              mid[1] + Math.sin(angle) * a + Math.cos(angle) * t,
              1,
              -angle,
            ]);
          }
        continue;
      }
      const xs = pts.map((p) => p[0]),
        ys = pts.map((p) => p[1]);
      const x1 = Math.min(...xs),
        x2 = Math.max(...xs),
        y1 = Math.min(...ys),
        y2 = Math.max(...ys);
      const interval = Math.max(44, Math.sqrt(((x2 - x1) * (y2 - y1)) / 160));
      const prev = samples.length;
      for (let x = x1 + interval * 0.5; x < x2; x += interval) {
        for (let y = y1 + interval * 0.5; y < y2; y += interval) {
          if (inside([x, y], pts)) samples.push([x, y, Math.min(1, size / 70)]);
        }
      }
      if (prev === samples.length && inside(mid, pts)) samples.push([...mid, Math.min(1, size / 45)]);
    }
  }
  houses = new T.InstancedMesh(new T.BoxGeometry(1, 1, 1), new T.MeshLambertMaterial(), samples.length);
  const obj = new T.Object3D(),
    c = new T.Color();
  samples.forEach(([x, y, scale, angle = 0.08], i) => {
    const h = (20 + (Math.floor(x * 13 + y * 31) % 57)) * scale;
    obj.scale.set(31 * scale, h + 7, 22 * scale);
    obj.position.copy(xyz([x, y], (h - 7) / 2));
    obj.rotation.y = angle;
    obj.updateMatrix();
    houses.setMatrixAt(i, obj.matrix);
    houses.setColorAt(
      i,
      c.set([0xc6b699, 0xe9d9bd, 0xc0c3bd, 0xd2cbbd, 0xa99784][Math.floor(x * 7 + y * 13) % 5]),
    );
  });
  space.add(houses);
}
function path(c, pts, close = false) {
  c.beginPath();
  pts.forEach((p, i) => (i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])));
  if (close) c.closePath();
}
function drawMap() {
  const s = mapCanvas.width / W;
  paint.setTransform(mapCanvas.width / W, 0, 0, mapCanvas.height / H, 0, 0);
  paint.drawImage(satellite ? sat : land, 0, 0, W, H);
  if (level.offshore && $('showSea').checked) {
    paint.beginPath();
    for (const ring of level.offshore.rings) {
      ring.forEach(([x, y], i) => (i ? paint.lineTo(x, y) : paint.moveTo(x, y)));
      paint.closePath();
    }
    paint.fillStyle = '#24cdd14d';
    paint.fill('evenodd');
    paint.strokeStyle = '#7aefe5';
    paint.lineWidth = 10;
    paint.stroke();
  }
  paint.lineJoin = paint.lineCap = 'round';
  if (crossing) crossing.visible = $('showRoads').checked;
  if ($('showRoads').checked) {
    for (const outline of [true, false])
      for (const r of roads.values()) {
        path(paint, r.points);
        paint.lineWidth = Math.max(1 / s, r.width) + (outline ? 5 : 0);
        paint.strokeStyle = outline
          ? '#493c3280'
          : r.kind === 'custom'
            ? '#fbb16c'
            : r.width >= 26
              ? '#f8da96'
              : '#f5edda';
        paint.stroke();
      }
    for (const deck of crossing ? [] : level.bridges || []) {
      path(paint, deck);
      paint.lineWidth = 32;
      paint.strokeStyle = '#38464a';
      paint.stroke();
      paint.lineWidth = 19;
      paint.strokeStyle = '#ffe7ad';
      paint.stroke();
    }
  }
  if ($('showBlocks').checked || ['cut', 'block'].includes(tool)) {
    for (const b of blocks.values())
      for (const pts of cells(b)) {
        path(paint, pts, true);
        paint.fillStyle = '#55ffd749';
        paint.fill();
        paint.lineWidth = 6;
        paint.strokeStyle = '#85ffdd';
        paint.stroke();
      }
  }
  texture.needsUpdate = true;
  drawHouses();
  render();
}
const labels = [
  ['五股', 65, 91],
  ['芦洲', 184, 83],
  ['士林', 373, 50],
  ['三重', 242, 180],
  ['大同', 329, 180],
  ['松山机场', 473, 144],
  ['汐止', 785, 181],
  ['中正', 359, 257],
  ['信义', 542, 265],
  ['南港', 679, 297],
  ['板桥', 150, 380],
  ['永和', 341, 385],
  ['大安', 441, 326],
  ['深坑', 703, 416],
  ['新店', 426, 510],
  ['碧潭', 418, 583],
  ['土城', 64, 549],
  ['淡水河', 299, 203],
  ['基隆河', 601, 194],
  ['新店溪', 277, 377],
];
function makeLabels() {
  for (const [name, x, y] of level.labels || labels) {
    const el = document.createElement('span');
    el.textContent = name;
    if (/[河溪]$/.test(name)) el.className = 'river';
    el.pos = level.labels ? [x, y] : [(W * x) / 842, (H * y) / 610];
    $('labels').appendChild(el);
  }
}
function updateLabels() {
  $('labels').hidden = !$('showLabels').checked;
  for (const el of $('labels').children) {
    const [x, y, d] = project(el.pos);
    el.hidden = d > 1 || d < -1 || dist < 2300;
    el.style.left = x + 'px';
    el.style.top = y + 'px';
  }
}
function drawMini() {
  if (!mini.isConnected) return;
  const ctx = mini.getContext('2d'),
    w = mini.width,
    h = mini.height;
  ctx.drawImage(land, 0, 0, w, h);
  ctx.fillStyle = '#0a171c55';
  ctx.fillRect(0, 0, w, h);
  ctx.strokeStyle = '#defff7';
  ctx.lineWidth = 2;
  const pts = [
    [0, 0],
    [vw, 0],
    [vw, vh],
    [0, vh],
  ].map(([x, y]) => {
    ray.setFromCamera({ x: (2 * x) / vw - 1, y: 1 - (2 * y) / vh }, camera);
    const t = -camera.position.y / Math.min(-0.001, ray.ray.direction.y);
    const p = ray.ray.at(t, temp);
    return [(p.x / W + 0.5) * w, (p.z / H + 0.5) * h];
  });
  path(ctx, pts, true);
  ctx.fillStyle = '#91ffda24';
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = '#85ffda';
  ctx.beginPath();
  ctx.arc((focus[0] * w) / W, (focus[1] * h) / H, 6, 0, 2 * Math.PI);
  ctx.fill();
}
function render() {
  if (!dist) return;
  const center = xyz(focus).clone();
  camera.up.set(-Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), -Math.cos(yaw) * Math.cos(pitch));
  camera.position
    .copy(center)
    .addScaledVector(
      new T.Vector3(Math.sin(yaw) * Math.sin(pitch), Math.cos(pitch), Math.cos(yaw) * Math.sin(pitch)),
      dist,
    );
  camera.lookAt(center);
  camera.updateMatrixWorld();
  renderer.render(space, camera);
  $('needle').style.transform = `rotate(${(level.north || 0) + (yaw * 180) / Math.PI}deg)`;
  const mpp = metresPerPixel(),
    tick = [5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000].filter((v) => v / mpp < 112).pop() || 5;
  $('scale').style.width = tick / mpp + 'px';
  $('scale').textContent = tick >= 1000 ? tick / 1000 + ' km' : tick + ' m';
  updateLabels();
  drawMini();
  overlayDraw();
}
function metresPerPixel() {
  return (2 * dist * Math.tan(Math.PI / 10)) / vh;
}
function resize(first) {
  vw = stage.clientWidth;
  vh = stage.clientHeight;
  if (!vw || !vh) return;
  camera.aspect = vw / vh;
  camera.updateProjectionMatrix();
  renderer.setSize(vw, vh, false);
  const r = renderer.getPixelRatio();
  overlay.width = vw * r;
  overlay.height = vh * r;
  pen.setTransform(r, 0, 0, r, 0, 0);
  fitDist = Math.max(H, W / camera.aspect) / (2 * Math.tan(Math.PI / 10));
  if (!first) render();
}
function home() {
  focus = [W / 2, H / 2];
  pitch = 0.48;
  yaw = 0;
  dist = fitDist * 1.205;
  render();
}
function zoom(factor, x = vw / 2, y = vh / 2) {
  const before = hit(x, y);
  dist = clamp(dist * factor, 200, fitDist * 2);
  render();
  const after = hit(x, y);
  if (before && after) {
    move(before[0] - after[0], before[1] - after[1]);
    render();
  }
}
function move(x, y) {
  focus = [clamp(focus[0] + x, 0, W), clamp(focus[1] + y, 0, H)];
}

function segmentDist(p, a, b) {
  const dx = b[0] - a[0],
    dy = b[1] - a[1],
    t = clamp(((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy || 1), 0, 1);
  return distance(p, [a[0] + dx * t, a[1] + dy * t]);
}
function selectAt(p, onlyBlocks = false) {
  selection = null;
  cell = 0;
  if ($('showBlocks').checked || $('showHouses').checked || onlyBlocks)
    for (const b of [...blocks.values()].reverse())
      if (inside(p, b.points)) {
        selection = { layer: 'blocks', id: b.id };
        cell = Math.max(
          0,
          cells(b).findIndex((c) => inside(p, c)),
        );
        return;
      }
  if (onlyBlocks || !$('showRoads').checked) return;
  let best = Infinity;
  for (const r of roads.values()) {
    for (let i = 1; i < r.points.length; i++) {
      const d = segmentDist(p, r.points[i - 1], r.points[i]);
      if (d < best && d < r.width / 2 + metresPerPixel() * 5) {
        best = d;
        selection = { layer: 'roads', id: r.id };
      }
    }
  }
}
const table = (k) => (k === 'roads' ? roads : blocks);
const selected = () => (selection ? table(selection.layer).get(selection.id) : null);
function overlayDraw() {
  pen.clearRect(0, 0, vw, vh);
  pen.lineJoin = pen.lineCap = 'round';
  function outline(pts, color, line, fill = false) {
    const pixels = pts.map(project);
    path(pen, pixels, fill);
    if (fill) {
      pen.fillStyle = color + '33';
      pen.fill();
    }
    pen.strokeStyle = '#112427a0';
    pen.lineWidth = line + 2;
    pen.stroke();
    pen.lineWidth = line;
    pen.strokeStyle = color;
    pen.stroke();
  }
  const item = selected();
  if (item) {
    if (selection.layer === 'roads')
      outline(item.points, '#ffd580', Math.max(3, item.width / metresPerPixel()));
    else
      cells(item).forEach((c, i) =>
        outline(c, i === cell ? '#7bffdb' : '#fff5ce', i === cell ? 3 : 1.3, true),
      );
  }
  if (tool === 'height' && cursor) {
    const pts = [];
    for (let i = 0; i < 80; i++) {
      const a = (i * Math.PI) / 40;
      pts.push([cursor[0] + brush.radius * Math.cos(a), cursor[1] + brush.radius * Math.sin(a)]);
    }
    outline(pts, brush.mode === 'lower' ? '#ffa27d' : '#95ffe2', 1.6, true);
  }
  if (draft.length) {
    const q = cursor ? [...draft, cursor] : draft;
    if (tool === 'cut' && cursor && distance(draft[0], cursor) > 1) {
      const u = draft[0],
        d = distance(u, cursor);
      const ends = [-1, 1].map((n) => u.map((x, j) => x + ((cursor[j] - x) / d) * metresPerPixel() * 1200));
      pen.setLineDash([6, 5]);
      outline(ends, '#ffc879', 1.5);
      pen.setLineDash([]);
    }
    outline(
      q,
      tool === 'road' ? '#ffbd72' : '#8dffda',
      tool === 'road' ? Math.max(3, width / metresPerPixel()) : 2,
      tool === 'block' && q.length >= 3,
    );
    pen.fillStyle = 'white';
    for (const p of draft) {
      const [x, y] = project(p);
      pen.beginPath();
      pen.arc(x, y, 4, 0, 2 * Math.PI);
      pen.fill();
    }
  }
}
function dab(s, [x, y]) {
  const radius = s.radius,
    ix = Math.ceil((x - radius) / dx),
    iy = Math.ceil((y - radius) / dy),
    tmp = [];
  for (let j = Math.max(iy, 0); j <= Math.min(ny - 1, (y + radius) / dy); j++)
    for (let i = Math.max(ix, 0); i <= Math.min(nx - 1, (x + radius) / dx); i++) {
      const d = Math.hypot(i * dx - x, j * dy - y) / radius;
      if (d >= 1) continue;
      const k = i + j * nx,
        f = 1 - 3 * d * d + 2 * d * d * d;
      let delta = s.mode === 'lower' ? -s.amount : s.amount;
      if (s.mode === 'flatten') delta = ((s.target - z[k]) * s.amount) / 100;
      if (s.mode === 'smooth') {
        let sum = 0,
          count = 0;
        for (let a = Math.max(0, i - 1); a <= Math.min(nx - 1, i + 1); a++)
          for (let b = Math.max(0, j - 1); b <= Math.min(ny - 1, j + 1); b++) {
            sum += z[a + b * nx];
            count++;
          }
        delta = ((sum / count - z[k]) * s.amount) / 100;
      }
      tmp.push([k, clamp(z[k] + delta * f, 0, 1000)]);
    }
  for (const [k, v] of tmp) z[k] = v;
}
function strokePoint(p) {
  const s = liveStroke,
    prev = s.points.at(-1),
    step = Math.max(16, s.radius * 0.29);
  if (!prev) {
    s.points.push(p);
    dab(s, p);
  } else {
    const n = Math.floor(distance(prev, p) / step);
    if (!n) return;
    for (let i = 1; i <= n; i++) {
      const q = p.map((x, j) => round(prev[j] + ((x - prev[j]) * i) / n));
      s.points.push(q);
      dab(s, q);
    }
  }
  updateGround();
}
function replay() {
  z = baseZ.slice();
  for (const s of strokes) for (const p of s.points) dab(s, p);
  updateGround();
}
function getPatch() {
  const doc = { schema: 'rd.map-edits/1', baseId: level.id, frame: crsFrame, strokes };
  for (const k of layers) {
    const b = baseline[k],
      now = table(k);
    doc[k] = {
      remove: [...b.keys()].filter((id) => !now.has(id)),
      upsert: [...now.values()].filter((o) => b.get(o.id) !== o),
    };
  }
  return doc;
}
const changeCount = (part) => part.remove.length + part.upsert.length;
function status() {
  const doc = getPatch(),
    r = changeCount(doc.roads),
    b = changeCount(doc.blocks);
  $('undo').disabled = !history.length && !draft.length;
  $('redo').disabled = !future.length || !!draft.length;
  $('count').textContent = strokes.length + r + b;
  $('summary').textContent = `笔触 ${strokes.length}　公路 ${r}　房区 ${b}`;
  $('roadCount').textContent = fmt(roads.size);
  $('cellCount').textContent = fmt([...blocks.values()].reduce((s, b) => s + cells(b).length, 0));
  $('saved').textContent =
    JSON.stringify(doc) !== lastSaved
      ? '有未保存修改 · 导出至 edits/'
      : strokes.length + r + b
        ? '所有修改已保存'
        : '底图只读 · 修改保存至 edits/';
}
function record(op) {
  history.push(op);
  future = [];
  status();
}
function mutate(layer, id, after) {
  const target = table(layer),
    before = target.get(id);
  if (after) target.set(id, after);
  else target.delete(id);
  record({ layer, id, before, after });
  selection = after ? { layer, id } : null;
  cell = 0;
  draft = [];
  drawMap();
  panel();
}
function travel(back) {
  if (busy || drag) return;
  if (draft.length) {
    draft.pop();
    panel();
    overlayDraw();
    return;
  }
  const op = (back ? history : future).pop();
  if (!op) return;
  (back ? future : history).push(op);
  selection = null;
  if (op.stroke) {
    if (back) strokes.pop();
    else strokes.push(op.stroke);
    replay();
  } else {
    const value = back ? op.before : op.after;
    if (value) table(op.layer).set(op.id, value);
    else table(op.layer).delete(op.id);
    drawMap();
  }
  panel();
}
function uid() {
  return 'user-' + crypto.randomUUID();
}
async function run(fn) {
  if (busy) return;
  busy = true;
  try {
    await fn();
  } catch (e) {
    toast(e.message, true);
  } finally {
    busy = false;
  }
}
function finish() {
  if (tool === 'road' && draft.length >= 2) {
    const id = uid();
    mutate('roads', id, { id, kind: 'custom', width, points: draft });
    toast('公路已添加');
  } else if (tool === 'block' && draft.length >= 3) {
    run(async () => {
      const points = draft;
      await post('polygon', { points });
      const id = uid();
      mutate('blocks', id, { id, points });
      toast('房区已闭合，可切换到分割工具');
    });
  } else if (draft.length) toast(tool === 'road' ? '公路至少需要两点' : '房区至少需要三个顶点', true);
}
function clickPoint(p) {
  if (tool === 'select') {
    selectAt(p);
    panel();
    overlayDraw();
    return;
  }
  if (tool === 'cut') {
    const b = selected();
    if (!b) {
      selectAt(p, true);
      if (!selected()) toast('请先点选一个有边界的房区', true);
    } else if (!draft.length) draft = [p];
    else {
      run(async () => {
        const result = await post('split', { cells: cells(b), index: cell, line: [draft[0], p] });
        mutate('blocks', b.id, { ...b, cells: result.cells });
        selection = null;
        panel();
        overlayDraw();
        toast(`已分为 ${result.cells.length} 个驻扎区`);
      });
    }
  } else if (['road', 'block'].includes(tool)) {
    if (!draft.length) selection = null;
    if (tool === 'block' && draft.length > 2 && distance(project(p), project(draft[0])) < 8) {
      finish();
      return;
    }
    if (!draft.length || distance(p, draft.at(-1)) >= 1) draft.push(p);
  }
  panel();
  overlayDraw();
}
function setTool(next, restoring = false) {
  if ((busy && !restoring) || drag) return;
  if (draft.length && !restoring) {
    toast('请先完成绘制，或按 Esc 取消', true);
    return;
  }
  const showBefore = ['block', 'cut'].includes(tool);
  if (next !== 'select' && !(next === 'cut' && selection?.layer === 'blocks')) selection = null;
  tool = next;
  draft = [];
  for (const b of all('[data-tool]')) b.classList.toggle('on', b.dataset.tool === tool);
  canvas.style.cursor = tool === 'select' ? 'grab' : 'crosshair';
  if (tool === 'road' && !$('showRoads').checked) {
    $('showRoads').checked = true;
    drawMap();
  }
  if (showBefore !== ['block', 'cut'].includes(tool)) drawMap();
  panel();
  overlayDraw();
}
function cancel() {
  if (busy) return;
  if (draft.length) draft = [];
  else selection = null;
  panel();
  overlayDraw();
}
function bind(id, fn) {
  if ($(id)) $(id).onclick = fn;
}
const slider = (id, title, val, lo, hi, unit = ' m') =>
  `<div class="field">${title}<output id="${id}Out">${val}${unit}</output></div><input type="range" id="${id}" min="${lo}" max="${hi}" value="${val}">`;
function range(id, fn, unit = ' m') {
  if (!$(id)) return;
  $(id).oninput = (e) => {
    const n = +e.target.value;
    $(id + 'Out').textContent = n + unit;
    fn(n);
    overlayDraw();
  };
}
function panel() {
  const obj = selected(),
    isBlock = selection?.layer === 'blocks';
  let h = `<h2>${titles[tool]}</h2>`,
    tip = '';
  if (tool === 'select') {
    tip = '左键拖动平移　·　单击选择公路或房区';
    if (!obj) h += '<p>点击下方缩略图定位，或在地图上选择公路和房区查看属性。</p>';
    else if (isBlock) {
      h += `<p>房区面积　${fmt(Math.round(area(obj.points)))} m²<br>驻扎区　${cell + 1} / ${cells(obj).length}　·　${fmt(Math.round(area(cells(obj)[cell])))} m²</p><div class="row"><button id="toCut">分割选区</button><button class="danger" id="delete">删除房区</button></div>`;
      if (obj.cells) h += '<div class="row"><button id="merge">合并全部驻扎区</button></div>';
    } else {
      const len = obj.points.slice(1).reduce((s, p, i) => s + distance(p, obj.points[i]), 0);
      h +=
        `<p>${types[obj.kind] || '公路'}　·　${fmt(Math.round(len))} m</p>` +
        slider('roadSize', '路面宽度', obj.width, 4, 80) +
        '<div class="row"><button id="applyWidth">应用宽度</button><button class="danger" id="delete">删除公路</button></div>';
    }
  } else if (tool === 'height') {
    h +=
      '<div class="row">' +
      Object.entries({ raise: '抬高', lower: '降低', smooth: '平滑', flatten: '整平' })
        .map(([k, t]) => `<button data-mode="${k}" class="${k === brush.mode ? 'on' : ''}">${t}</button>`)
        .join('') +
      '</div>';
    const mix = ['flatten', 'smooth'].includes(brush.mode);
    h +=
      slider('radius', '笔刷半径', brush.radius, 60, 1200) +
      slider('amount', mix ? '混合强度' : '每次高度', brush.amount, 1, 100, mix ? '%' : ' m');
    if (brush.mode === 'flatten') h += slider('target', '目标海拔', brush.target, 0, 1000);
    tip = '左键涂抹　·　按住 Shift 点击取样整平高度';
  } else if (tool === 'cut') {
    h += obj
      ? `<p>已选第 ${cell + 1} 个驻扎区，共 ${cells(obj).length} 个。</p><p>点两次确定直线，切线会自动延伸至选区边缘。</p><div class="row"><button id="unselect">重选驻扎区</button></div>`
      : '<p>点击要分割的驻扎区，再用两点画出切线。房区外围保持不变。</p>';
    tip = !obj ? '选择一个驻扎区' : draft.length ? '点击确定切线终点　·　Esc 取消' : '点击设置切线起点';
  } else {
    const r = tool === 'road';
    if (r)
      h +=
        slider('width', '路面宽度', width, 4, 80) +
        '<div class="row">' +
        [8, 16, 24, 36].map((n) => `<button data-width="${n}">${n} m</button>`).join('') +
        '</div>';
    else h += '<p>沿房屋区域的外缘布点，点击首点闭合。一个房区可以包含多个驻扎区。</p>';
    h += `<div class="field">已放置顶点 <output>${draft.length}</output></div><div class="row"><button class="primary" id="finish" ${draft.length >= (r ? 2 : 3) ? '' : 'disabled'}>${r ? '完成公路' : '闭合房区'}</button><button id="cancel">取消</button></div>`;
    if (!r && obj && isBlock) h += '<div class="row"><button id="toCut">分割刚才的房区</button></div>';
    tip = '点击布点　·　Enter 完成　·　退格撤回一点　·　Esc 取消';
  }
  $('panel').innerHTML = h;
  $('tip').textContent = tip;
  if (tool === 'select' && !obj) {
    $('panel').appendChild(mini);
    drawMini();
  }
  bind('finish', finish);
  bind('cancel', cancel);
  bind('toCut', () => setTool('cut'));
  bind('unselect', () => {
    draft = [];
    cancel();
  });
  bind('delete', removeSelected);
  bind('merge', () => mutate('blocks', obj.id, { id: obj.id, points: obj.points }));
  bind('applyWidth', () => mutate('roads', obj.id, { ...obj, width: +$('roadSize').value }));
  range('roadSize', () => {});
  range('width', (n) => (width = n));
  for (const id of ['radius', 'amount', 'target'])
    range(
      id,
      (n) => (brush[id] = n),
      id === 'amount' && ['flatten', 'smooth'].includes(brush.mode) ? '%' : ' m',
    );
  all('[data-mode]').forEach(
    (b) =>
      (b.onclick = () => {
        brush.mode = b.dataset.mode;
        panel();
      }),
  );
  all('[data-width]').forEach(
    (b) =>
      (b.onclick = () => {
        width = +b.dataset.width;
        panel();
        overlayDraw();
      }),
  );
  status();
}
function removeSelected() {
  if (selection && !busy) mutate(selection.layer, selection.id, null);
}

function controls() {
  all('[data-tool]').forEach((b) => (b.onclick = () => setTool(b.dataset.tool)));
  mini.onclick = (e) => {
    const r = mini.getBoundingClientRect();
    focus = [(e.offsetX / r.width) * W, (e.offsetY / r.height) * H];
    dist = Math.min(dist, fitDist * 0.42);
    render();
  };
  bind('undo', () => travel(true));
  bind('redo', () => travel(false));
  bind('home', home);
  bind('north', () => {
    yaw = -((level.north || 0) * Math.PI) / 180;
    render();
  });
  bind('top', () => {
    pitch = yaw = 0;
    render();
  });
  bind('plus', () => zoom(0.72));
  bind('minus', () => zoom(1 / 0.72));
  for (const id of ['land', 'sat'])
    bind(id, () => {
      satellite = id === 'sat';
      $('land').classList.toggle('on', !satellite);
      $('sat').classList.toggle('on', satellite);
      drawMap();
    });
  for (const id of ['showBlocks', 'showHouses', 'showRoads', 'showLabels', 'showSea']) $(id).onchange = drawMap;
  $('reliefOut').textContent = relief + '×';
  range(
    'relief',
    (n) => {
      relief = n;
      updateGround();
    },
    '×',
  );
  canvas.oncontextmenu = (e) => e.preventDefault();
  canvas.addEventListener(
    'wheel',
    (e) => {
      e.preventDefault();
      if (!drag) zoom(Math.exp(clamp(e.deltaY, -240, 240) * 0.0016), e.offsetX, e.offsetY);
    },
    { passive: false },
  );
  canvas.onpointerdown = (e) => {
    if (busy || drag) return;
    e.preventDefault();
    cursor = eventPoint(e);
    if (e.shiftKey && tool === 'height' && cursor && e.button === 0) {
      brush.mode = 'flatten';
      brush.target = Math.round(sample(...cursor));
      panel();
      return;
    }
    canvas.setPointerCapture(e.pointerId);
    const mode =
      e.button === 2
        ? 'rotate'
        : e.button === 1 || tool === 'select'
          ? 'pan'
          : tool === 'height'
            ? 'brush'
            : 'draw';
    drag = {
      mode,
      start: [e.clientX, e.clientY],
      x: e.clientX,
      y: e.clientY,
      button: e.button,
      moved: false,
    };
    if (mode === 'brush' && cursor) {
      liveStroke = { ...brush, points: [] };
      strokePoint(cursor);
    }
  };
  canvas.onpointermove = (e) => {
    if (drag) {
      drag.moved ||= distance([e.clientX, e.clientY], drag.start) > 3;
      let u = e.clientX - drag.x,
        v = e.clientY - drag.y;
      drag.x = e.clientX;
      drag.y = e.clientY;
      if (drag.mode === 'rotate') {
        yaw -= u * 0.006;
        pitch = clamp(pitch - v * 0.006, 0, 1.19);
        render();
        return;
      }
      if (drag.mode === 'pan' && drag.moved) {
        const s = metresPerPixel(),
          c = Math.cos(yaw),
          a = Math.sin(yaw);
        v /= Math.cos(pitch);
        move((-u * c - v * a) * s, (u * a - v * c) * s);
        render();
        return;
      }
    }
    cursor = eventPoint(e);
    if (cursor) {
      if (liveStroke) strokePoint(cursor);
      $('pos').textContent = `X ${Math.round(cursor[0])}　Y ${Math.round(cursor[1])} m`;
      $('alt').textContent = `海拔 ${sample(...cursor).toFixed(1)} m`;
    } else {
      $('pos').textContent = 'X —　Y —';
      $('alt').textContent = '海拔 —';
    }
    overlayDraw();
  };
  canvas.onpointerleave = () => {
    if (!drag) {
      cursor = null;
      overlayDraw();
    }
  };
  function end(e) {
    if (!drag) return;
    const d = drag;
    drag = null;
    if (liveStroke) {
      strokes.push(liveStroke);
      record({ stroke: liveStroke });
      liveStroke = null;
    } else if (e.type === 'pointerup' && d.button === 0 && !d.moved && tool !== 'height') {
      const p = eventPoint(e);
      if (p) clickPoint(p);
    }
  }
  canvas.onpointerup = canvas.onpointercancel = canvas.onlostpointercapture = end;
  document.addEventListener('keydown', (e) => {
    if (busy || drag || e.target.type === 'file') return;
    if (e.ctrlKey || e.metaKey) {
      const k = e.key.toLowerCase();
      if (['z', 'y', 's'].includes(k)) {
        e.preventDefault();
        if (k === 's') save();
        else travel(k === 'z' && !e.shiftKey);
      }
      return;
    }
    if (e.key === 'Escape') cancel();
    if (e.key === 'Enter' && draft.length && tool !== 'cut') {
      e.preventDefault();
      finish();
    }
    if (e.key === 'Backspace' && draft.length) travel(true);
    if (e.key === 'Delete' && tool === 'select') removeSelected();
    if (keys[+e.key - 1]) setTool(keys[+e.key - 1]);
    if (e.key.toLowerCase() === 'f') home();
    if (e.key.toLowerCase() === 't') $('top').click();
  });
  bind('save', save);
  bind('load', () => {
    if (!busy) $('file').click();
  });
  $('file').onchange = () =>
    run(async () => {
      const file = $('file').files[0];
      if (!file) return;
      $('file').value = '';
      const doc = JSON.parse(await file.text());
      await post('validate', doc);
      if (
        (draft.length || JSON.stringify(getPatch()) !== lastSaved) &&
        !confirm('载入会替换当前未保存的修改，继续吗？')
      )
        return;
      const read = (k) => {
        const next = new Map(baseline[k]);
        doc[k].remove.forEach((id) => next.delete(id));
        doc[k].upsert.forEach((o) => next.set(o.id, o));
        return next;
      };
      roads = read('roads');
      blocks = read('blocks');
      strokes = doc.strokes;
      draft = [];
      history = [];
      future = [];
      selection = null;
      lastSaved = JSON.stringify(getPatch());
      replay();
      drawMap();
      setTool('select', true);
      toast('已载入修改文件');
    });
  window.onbeforeunload = (e) => {
    if (draft.length || liveStroke || JSON.stringify(getPatch()) !== lastSaved) {
      e.preventDefault();
      e.returnValue = true;
    }
  };
}
function save() {
  if (draft.length || drag) {
    toast('先完成当前绘制，或按 Esc 取消', true);
    return;
  }
  run(async () => {
    const doc = getPatch(),
      snapshot = JSON.stringify(doc);
    const result = await post('save', doc);
    lastSaved = snapshot;
    status();
    $('saved').textContent = result.path;
    toast('已保存至 ' + result.path);
  });
}
async function start() {
  const [m, h, l, s] = await Promise.all([
    fetch('/map.json').then((r) => r.json()),
    fetch('/terrain.f32').then((r) => r.arrayBuffer()),
    loadImage('/terrain.jpg'),
    loadImage('/satellite.jpg'),
  ]);
  level = m;
  $('mapName').textContent = m.name;
  document.title = m.name + ' · 战斗地图编辑器';
  if (level.offshore) {
    $('offshoreRow').hidden = false;
    $('seaArea').textContent = level.offshore.areaKm2.toFixed(1) + ' km²';
    $('imageYear').textContent = '2026';
    $('projection').textContent = 'UTM 50N · 图上 1 km ≈ 实地 ' + level.realMetresPerMapMetre + ' km';
  }
  land = l;
  sat = s;
  W = m.width;
  H = m.height;
  [nx, ny] = level.grid;
  dx = W / (nx - 1);
  dy = H / (ny - 1);
  baseZ = new Float32Array(h);
  z = baseZ.slice();
  if (z.length !== nx * ny) throw Error('高度网格尺寸错误');
  const keys = ['crs', 'origin', 'axes', 'width', 'height', 'grid'];
  if (level.toUTM) keys.push('toUTM', 'north', 'realMetresPerMapMetre');
  crsFrame = Object.fromEntries(keys.map((k) => [k, m[k]]));
  baseline = Object.fromEntries(layers.map((k) => [k, new Map(m[k].map((o) => [o.id, o]))]));
  roads = new Map(baseline.roads);
  blocks = new Map(baseline.blocks);
  lastSaved = JSON.stringify(getPatch());
  makeLabels();
  initScene();
  controls();
  setTool('select');
  $('loading').hidden = true;
}
start().catch((e) => {
  $('loading').textContent = '地图加载失败 · ' + e.message + '　请使用支持 WebGL 2 的浏览器。';
  console.error(e);
});
