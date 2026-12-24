import * as T from './three.module.js';

// Editor schematic only. Native roads use the source deck path, never this mesh.
export function drawCrossing(space, old, level, sample, relief) {
  if (old) {
    space.remove(old);
    old.geometry.dispose();
    old.material.dispose();
    old.dispose();
  }
  const columns = [];
  const yAxis = new T.Vector3(0, 1, 0);
  const beam = (a, b, width, color, height = width) => {
    const axis = b.clone().sub(a);
    const matrix = new T.Matrix4().compose(
      a.clone().lerp(b, 0.5),
      new T.Quaternion().setFromUnitVectors(yAxis, axis.clone().normalize()),
      new T.Vector3(width, axis.length() + 0.3, height),
    );
    columns.push([matrix, color]);
  };
  for (const deck of level.bridges) {
    const main = level.id.startsWith('kinmen-');
    const path = new T.CurvePath();
    const points = deck.map(([x, y]) => new T.Vector3(x - level.width / 2, 0, y - level.height / 2));
    for (let i = 1; i < points.length; i++) path.add(new T.LineCurve3(points[i - 1], points[i]));
    const length = path.getLength();
    const west = sample(...deck[0]), east = sample(...deck[deck.length - 1]);
    function position(t, extra = 0) {
      const point = path.getPoint(t);
      const grade = west * (1 - t) + east * t;
      point.y = (grade + (main ? 9 : 2) * Math.sin(t * Math.PI) ** 2) * relief + 1 + extra;
      return point;
    }
    const n = Math.ceil(length / 18);
    const up = new T.Vector3(0, 1, 0);
    for (let i = 0; i < n; i++) {
      const a = position(i / n), b = position((i + 1) / n);
      const axis = b.clone().sub(a), run = axis.length();
      const side = axis.clone().cross(up).normalize();
      const orient = new T.Quaternion().setFromRotationMatrix(
        new T.Matrix4().makeBasis(side.clone().negate(), side.clone().cross(axis).normalize(), axis.normalize()),
      );
      for (const offset of [0, -10, 10]) {
        const mid = a.clone().lerp(b, 0.5).addScaledVector(side, offset);
        mid.y += offset ? 0.5 : -1.6;
        const dims = new T.Vector3(offset ? 1 : 21, offset ? 1.4 : 3, run + 0.5);
        columns.push([new T.Matrix4().compose(mid, orient, dims), offset ? 0xf5e9cc : 0x787e80]);
      }
    }
    for (let i = 1, piers = Math.ceil(length / 64); i < piers; i++) {
      const a = position(i / piers, -2);
      beam(a.clone().setY(-2), a, 6, 0xd4cdc3);
    }
    if (!main) continue;
    // Five pylons distinguish the central span at map zoom. Heights are illustrative.
    for (let j = -2; j <= 2; j++) {
      const t = 0.56 + j * 0.055;
      const h = 28 * relief;
      const top = position(t, h);
      beam(position(t, -3), top, 6, 0xfff2d6);
      for (const dir of [-1, 1]) {
        for (let i = 1; i <= 6; i++)
          beam(position(t, h * (0.57 + i * 0.07)), position(t + dir * i * 0.0044), 0.85, 0xffebbd);
      }
    }
  }
  const mesh = new T.InstancedMesh(new T.BoxGeometry(), new T.MeshLambertMaterial(), columns.length);
  columns.forEach(([matrix, color], i) => {
    mesh.setMatrixAt(i, matrix);
    mesh.setColorAt(i, new T.Color(color));
  });
  space.add(mesh);
  return mesh;
}
