// ランプの同じ部品のファイル（ModelBin）の中の、レンズどうしの重なりの順（2026-12-24）。
//
// レンズは深さを書かず、奥の色に自分の色を掛けて描く。外側のガラスが最後に描かれないと、内側のレンズの映り込みに外側の
// 色が掛からない（Car 368 の尾灯：赤いガラスの 1.5〜3 mm 内側にある透明な横の筋が後から描かれ、白い細い線に見えた）。
// 1 つのランプの部品は原点が同じなので、カメラからの距離の順では決まらない。ここで形から外・内を求め、内側から順に並べる。
//
// 外・内の決め方：車の前後（重ならなければ左右）の向きに格子の光線を通し、同じ光線の上で車の中心から遠い方を外とする。
// 光線の多くで同じ答えになる組だけを決め、入り組んだ組・重ならない組は決めない（今までの順のまま）。

const CELL = 0.002;          // 光線の間隔（m）
const SEPARATION = 0.0002;   // 外・内とみるずれの下限（m）。同じ面の組は決めない
const MIN_CELLS = 8;         // 重なる光線の数の下限
const MAJORITY = 0.9;        // 同じ答えになる光線の割合の下限
const MAX_CELLS = 4000000;   // 1 つの面の格子の上限（壊れた大きさの形で止まらないように）

// 光線の格子に、面のいちばん外（axis の向きに side を掛けた値の最大）を記録する。axis 2＝前後、0＝左右
function depthGrid(item, axis, side) {
  const p = item.positions;
  const index = item.indices;
  const u = axis === 2 ? 0 : 2;
  let u0 = Infinity, u1 = -Infinity, v0 = Infinity, v1 = -Infinity;
  for (let i = 0; i < p.length; i += 3) {
    u0 = Math.min(u0, p[i + u]); u1 = Math.max(u1, p[i + u]);
    v0 = Math.min(v0, p[i + 1]); v1 = Math.max(v1, p[i + 1]);
  }
  const iu = Math.ceil(u0 / CELL), iv = Math.ceil(v0 / CELL);
  const width = Math.floor(u1 / CELL) - iu + 1, height = Math.floor(v1 / CELL) - iv + 1;
  if (!(width > 0 && height > 0 && width * height <= MAX_CELLS)) return null;
  const depth = new Float32Array(width * height).fill(-Infinity);
  const count = index ? index.length : p.length / 3;
  for (let t = 0; t + 2 < count; t += 3) {
    const a = (index ? index[t] : t) * 3, b = (index ? index[t + 1] : t + 1) * 3, c = (index ? index[t + 2] : t + 2) * 3;
    const au = p[a + u], av = p[a + 1], bu = p[b + u] - au, bv = p[b + 1] - av, cu = p[c + u] - au, cv = p[c + 1] - av;
    const det = bu * cv - cu * bv;
    if (Math.abs(det) < 1e-12) continue;
    const i0 = Math.ceil((au + Math.min(0, bu, cu)) / CELL), i1 = Math.floor((au + Math.max(0, bu, cu)) / CELL);
    const j0 = Math.ceil((av + Math.min(0, bv, cv)) / CELL), j1 = Math.floor((av + Math.max(0, bv, cv)) / CELL);
    const az = p[a + axis], bz = p[b + axis] - az, cz = p[c + axis] - az;
    for (let j = j0; j <= j1; j += 1) {
      for (let i = i0; i <= i1; i += 1) {
        const x = i * CELL - au, y = j * CELL - av;
        const s = (x * cv - cu * y) / det, r = (bu * y - x * bv) / det;
        if (s < 0 || r < 0 || s + r > 1) continue;
        const cell = (j - iv) * width + (i - iu);
        const z = side * (az + s * bz + r * cz);
        if (z > depth[cell]) depth[cell] = z;
      }
    }
  }
  return {iu, iv, width, height, depth};
}

// 2 つの格子の比べ：1（a が外）・-1（b が外）・0（決められない）・null（重ならない）
function compareGrids(a, b) {
  if (!a || !b) return null;
  const i0 = Math.max(a.iu, b.iu), i1 = Math.min(a.iu + a.width, b.iu + b.width);
  const j0 = Math.max(a.iv, b.iv), j1 = Math.min(a.iv + a.height, b.iv + b.height);
  let over = 0, under = 0, total = 0;
  for (let j = j0; j < j1; j += 1) {
    for (let i = i0; i < i1; i += 1) {
      const da = a.depth[(j - a.iv) * a.width + i - a.iu], db = b.depth[(j - b.iv) * b.width + i - b.iu];
      if (da === -Infinity || db === -Infinity) continue;
      total += 1;
      if (da - db > SEPARATION) over += 1;
      else if (db - da > SEPARATION) under += 1;
    }
  }
  if (total < MIN_CELLS) return null;
  if (over >= MAJORITY * total) return 1;
  if (under >= MAJORITY * total) return -1;
  return 0;
}

function sideOf(item, axis) {
  let sum = 0;
  for (let i = axis; i < item.positions.length; i += 3) sum += item.positions[i];
  return sum < 0 ? -1 : 1;
}

// items：[{key, group, positions, indices}]（位置は車の座標、m。x＝左右・y＝上下・z＝前後で、原点は車の中央）。
// group（部品のファイル）が同じレンズどうしだけ比べる。
// 返す値：{layers: Map(key → 外側から数えた層。いちばん外は 0), depth: 層の番号の最大, relations: [{outer, inner}]}。
// 外・内が決まる相手のいないレンズは layers に入れない。
export function orderLampLenses(items) {
  const groups = new Map();
  for (const item of items) {
    if (!(item.positions?.length >= 9)) continue;
    if (!groups.has(item.group)) groups.set(item.group, []);
    groups.get(item.group).push(item);
  }
  const layers = new Map();
  const relations = [];
  let depth = 0;
  for (const members of groups.values()) {
    if (members.length < 2) continue;
    const sides = members.map(item => ({0: sideOf(item, 0), 2: sideOf(item, 2)}));
    const grids = members.map(() => ({}));
    const grid = (i, axis) => (grids[i][axis] === undefined
      ? (grids[i][axis] = depthGrid(members[i], axis, sides[i][axis])) : grids[i][axis]);
    const inside = members.map(() => []);   // 自分のすぐ内側・その奥のレンズ
    const outside = members.map(() => 0);
    for (let i = 0; i < members.length; i += 1) {
      for (let j = i + 1; j < members.length; j += 1) {
        let found = null;
        for (const axis of [2, 0]) {
          if (sides[i][axis] !== sides[j][axis]) continue;
          found = compareGrids(grid(i, axis), grid(j, axis));
          if (found !== null) break;
        }
        if (!found) continue;
        const [outer, inner] = found > 0 ? [i, j] : [j, i];
        inside[outer].push(inner);
        outside[inner] += 1;
        relations.push({outer: members[outer].key, inner: members[inner].key});
      }
    }
    // 外側から順に層の番号を付ける。輪になった組（場所で外・内が入れ替わる 3 つ以上の組）は決めない
    const layer = members.map(() => 0);
    const ready = members.map((_, i) => i).filter(i => outside[i] === 0);
    for (let head = 0; head < ready.length; head += 1) {
      const node = ready[head];
      if (layer[node] || inside[node].length) {
        layers.set(members[node].key, layer[node]);
        depth = Math.max(depth, layer[node]);
      }
      for (const inner of inside[node]) {
        layer[inner] = Math.max(layer[inner], layer[node] + 1);
        outside[inner] -= 1;
        if (outside[inner] === 0) ready.push(inner);
      }
    }
  }
  return {layers, depth, relations};
}
